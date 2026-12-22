"""Buddy on Discord: your direct messages, and @mentions in a server it's in.

A bot of your own: you make it on Discord's developer page and paste its token into
discord_token.txt (never into the chat, never logged, not in git). It answers whoever made
the bot: Discord says who that is, so there's nothing to pair. In a server you tag it, or write
in a channel named after it. In the servers you pick (config
`discord_servers`) your friends can @mention it too; everyone else's words never reach the
model. A friend (`guest`) can chat, and ask for pictures if you allow it (`discord_draw`).
Brain gives them no tools and tells them nothing about you, not even whether you're there.

A message goes to the brain like one typed in the app, into a chat of its own there, and is
marked `remote`. What that rules out is in Brain (REMOTE_NO): nothing that touches the
laptop, its screen, its clipboard or the buddy's camera, and nothing said out loud at home.
In a server, where others read along, your memory stays out of it too (`public`)."""

import asyncio
import io
import logging
import re
import threading
import time
from collections import deque
from pathlib import Path

import call
import first

log = logging.getLogger("brain")
JOIN = re.compile(r"^\W*(?:(?:hey|please|can you|come|and|now)[\s,]+)*(?:join(?: me| us)?|hop (?:in|on)|call me|come (?:in|here|talk))"
                  r"(?:,? (?:in|on|to|the|a|my|this|voice|vc|call|channel|chat|here|now|please))*\W*$", re.I)
LEAVE = re.compile(r"^\W*(?:(?:please|you can)\s+)*(?:leave|hang up|disconnect|get out)(?:,? (?:the|this|voice|vc|call|channel|chat|now|please))*\W*$", re.I)
TOKEN = re.compile(r"[\w-]{20,}\.[\w-]{5,}\.[\w-]{20,}")
HINT = ("Paste your Discord bot's token on the last line, save, and close this.\n"
        "It is like a password: whoever has it can be your bot. Don't share this file.\n\n")
BLANK = ("i can see you wrote something, but discord only shows me messages that tag me: start with @{name}. to skip that in here, "
         "switch on \"Message Content Intent\" for me on discord's developer page (under Bot), then restart my brain.")
HELP_ASK = re.compile(r"^\W*(?:/?help(?: me)?|commands|(?:show |post )?(?:the |your )?(?:guide|instructions|manual)|what can you do(?: here)?|how do(?:es)? (?:i|you|this|it)(?: \w+)? (?:work|use you|use this))\W*$", re.I)
GUIDE_ASK = re.compile(r"^\W*(?:show |post |pin )?(?:the |your )?(?:guide|instructions|manual)\W*$", re.I)
HELP = {
    "talk": "**Talk to me**\n{how} Ask me anything. I can look at pictures and text files you attach{voice}.",
    "draw": "**Pictures**\n`draw me a fox in the snow`. Takes up to a minute, and nothing rude.",
    "plot": "**Graphs**\n`plot sin(x)`, then `make it wider` or `add cos(x)`.",
    "sounds": "**Soundboard**\nWhile I'm in a voice channel: `play the airhorn`. `soundboard` lists them all.",
    "stop": "**Too much?**\n`stop` ends what I'm doing for you.",
    "note": "-# I run on a laptop at someone's home, so I'm only here while it's on. One question at a time, and I get things wrong sometimes.",
    "voice": "**Voice**\nJoin a voice channel and write `join`: we talk out loud. `leave` ends it.",
    "timers": "**Timers and focus**\n`set a timer for 10 minutes`, `start a focus session for 25 minutes`. I ping you when it's over.",
    "first": "**Me writing first**\n`message me first` and I'll write to you now and then. `stop messaging me` ends that.",
}
MOST = 2000              # letters in one message, Discord's limit
PHOTO_MB, VOICE_MB = 20, 15
GUEST_MOST, GUEST_S = 12, 600        # a friend's questions in 10 minutes: it's your laptop that answers


def plain_name(n):
    """A friend's name, fit for a prompt: they choose it themselves, so letters only, and short."""
    return " ".join(re.sub(r"[^\w .'-]", "", str(n or ""), flags=re.U).split())[:24].strip() or "a friend"


def pieces(text, most=MOST):
    """A long answer as several messages, cut at a line, a sentence or a space."""
    out, text = [], text.strip()
    while len(text) > most:
        at = max(text.rfind("\n", 0, most), text.rfind(". ", 0, most) + 1)
        if at < most // 2:
            at = text.rfind(" ", 0, most)
        at = at if at > 0 else most
        out.append(text[:at].strip())
        text = text[at:].strip()
    return [p for p in [*out, text] if p]


def as_jpeg(data):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    im.thumbnail((1024, 1024))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        back = Image.new("RGBA", im.size, "white")
        im = Image.alpha_composite(back, im)
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=88)
    return b.getvalue()


def voice_samples(ogg):
    """A Discord voice message (Opus in Ogg) as 16 kHz mono floats, with the decoder that
    comes with discord.py: no ffmpeg."""
    import numpy as np
    from discord import oggparse, opus
    dec, pcm = opus.Decoder(), []
    for i, packet in enumerate(oggparse.OggStream(io.BytesIO(ogg)).iter_packets()):
        if i > 1 and packet:                         # the first two are headers
            pcm.append(dec.decode(packet, fec=False))
    a = np.frombuffer(b"".join(pcm), "<i2").astype(np.float32).reshape(-1, 2).mean(axis=1) / 32768
    a = a[:len(a) // 3 * 3]
    k = np.sinc(np.arange(-24, 25) / 3) * np.hamming(49)      # nothing above 8 kHz folds back
    return np.convolve(a, k / k.sum(), "same")[::3].astype(np.float32) if len(a) else a


class Discord:
    def __init__(self, brain, folder, enabled, servers=lambda: []):
        """enabled(): whether it's switched on; servers(): the ids of those open to your friends."""
        self.brain, self.file, self.enabled = brain, Path(folder) / "discord_token.txt", enabled
        self.servers, self.asked, self.waiting = servers, {}, set()     # friends: when each asked, whose turn is open
        self.status, self.name, self.app_id, self.owner = "off", "", None, None
        self.wake = threading.Event()
        self.bad = None                  # a token Discord refused: not tried again
        self.whole = False               # Discord lets it read messages that don't tag it ("Message Content Intent")
        self.talked_at = 0.0             # when its owner last wrote to it here (time.time())
        self.hinted = set()              # channels where it said that it can't
        self.loop = self.client = self.turn = self.call = None        # call: call.Call, while it's in a voice channel

    # ---- on the settings page

    def token(self):
        try:
            m = TOKEN.search(self.file.read_text(encoding="utf-8-sig", errors="replace"))
            return m.group() if m else None
        except OSError:
            return None

    def token_file(self):
        """The file to paste it into, made if it isn't there."""
        if not self.file.exists():
            self.file.write_text(HINT, encoding="utf-8")
        return self.file

    def invite(self):
        # View channels, send messages, attach files, read history, and in voice channels join, speak and use the soundboard; pin its guide.
        return (f"https://discord.com/oauth2/authorize?client_id={self.app_id}&scope=bot&permissions={1024 | 2048 | 32768 | 65536 | 1 << 20 | 1 << 21 | 1 << 42 | 1 << 45 | 1 << 51}"
                if self.app_id else None)

    def state(self):
        guilds = list(self.client.guilds) if self.client and self.status == "connected" else []
        return {"status": self.status, "name": self.name, "token": bool(self.token()), "invite": bool(self.app_id),
                "servers": len(guilds), "whole": self.whole, "guilds": [[str(g.id), g.name] for g in guilds]}

    # ---- the connection

    def start(self):
        threading.Thread(target=self.run, name="discord", daemon=True).start()

    def run(self):
        while not self.brain.stopping.is_set():
            self.wake.clear()
            token = self.token() if self.enabled() else None
            if not self.enabled():
                self.status = "off"
            elif not token:
                self.status = "no token"
            elif token == self.bad:
                self.status = "wrong token"
            else:
                self.status = "connecting"
                try:
                    asyncio.run(self.session(token))
                    continue
                except ImportError:
                    self.status = "not installed"
                except Exception as e:
                    # by its class: never the message, in case it quotes the token
                    if type(e).__name__ == "LoginFailure":
                        self.bad, self.status = token, "wrong token"
                    else:
                        self.status = "can't reach Discord"
                    log.info("discord: %s (%s)", self.status, type(e).__name__)
                    if self.status != "wrong token":
                        self.wake.wait(30)
            self.wake.wait(3)

    async def session(self, token):
        import discord
        logging.getLogger("discord").setLevel(logging.ERROR)
        intents = discord.Intents.none()
        intents.guilds = intents.dm_messages = intents.guild_messages = intents.voice_states = True
        client = discord.Client(intents=intents, allowed_mentions=discord.AllowedMentions.none(), max_messages=None)
        self.client, self.loop, self.turn = client, asyncio.get_running_loop(), asyncio.Lock()

        @client.event
        async def setup_hook():
            app = await client.application_info()
            self.app_id = app.id
            self.owner = app.team.owner_id if app.team else app.owner.id
            # Without the "message content" permission, DMs and messages that tag it still come
            # whole; with it, it also answers in channels named after it (for_it). Asked for only
            # when it's switched on: refused, discord.py tried to connect again for ever.
            self.whole = bool(app.flags.gateway_message_content or app.flags.gateway_message_content_limited)
            client._connection._intents.message_content = self.whole

        @client.event
        async def on_ready():
            self.name, self.status = client.user.name, "connected"
            try:
                await client.change_presence(activity=discord.CustomActivity("write \"help\" to see what i can do"))
            except Exception:
                pass
            log.info("discord: connected, in %d servers%s", len(client.guilds), "" if self.whole else
                     "; sees only messages that tag it (Message Content Intent is off)")

        @client.event
        async def on_disconnect():
            if self.status == "connected":
                self.status = "connecting"

        @client.event
        async def on_resumed():
            self.status = "connected"

        @client.event
        async def on_message(m):
            try:
                await self.message(m)
            except Exception:
                log.exception("discord: a message failed")

        async def watch():
            while self.enabled() and not self.brain.stopping.is_set() and self.token() == token:
                await asyncio.sleep(1)
            await client.close()

        watcher = asyncio.create_task(watch())
        try:
            async with client:
                await client.start(token)
        finally:
            watcher.cancel()
            if self.call:
                self.call.over = True
                self.call.bridge and self.call.bridge.close()
            self.client, self.name, self.app_id = None, "", None

    # ---- messages

    async def message(self, m):
        """One message: to it, from its owner or a friend where that's allowed, or nothing."""
        me = self.client.user
        public, mine = m.guild is not None, m.author.id == self.owner
        if m.author.id == me.id or m.author.bot:
            return
        if not mine and not (public and str(m.guild.id) in self.servers()):
            return
        # Discord makes the bot a role of the same name, and "@Buddy" offers both: either is a tag.
        role = getattr(m.guild, "self_role", None) if public else None
        tag = role is not None and role in getattr(m, "role_mentions", ())
        if public and me not in m.mentions and not (tag and m.content):
            if not tag and not self.for_it(m):
                return
            if not (m.content or m.attachments):         # it came blank
                if mine and not self.whole and m.channel.id not in self.hinted:
                    self.hinted.add(m.channel.id)
                    await m.channel.send(BLANK.format(name=me.display_name))
                return
        text = re.sub(rf"<@!?{me.id}>" + (rf"|<@&{role.id}>" if role else ""), " ", m.content or "").strip()
        for u in m.mentions:
            text = re.sub(rf"<@!?{u.id}>", lambda _: "@" + plain_name(u.display_name), text)
        if mine:
            self.talked_at = time.time()
            first.answered()
        if not m.attachments and HELP_ASK.match(text):
            return await self.help(m, public, mine, guide=mine and public and bool(GUIDE_ASK.match(text)))
        if mine and not m.attachments and (first.OFF.match(text) or first.ON.match(text)):
            on = bool(first.ON.match(text))
            self.brain.choose_first(on)
            return await m.channel.send("okay, i'll write to you now and then, when you're away from the laptop." if on else
                                        "okay, i won't write first anymore.")
        if text.lower().strip("/!. ") == "stop" and not m.attachments:
            if not self.brain.stop_remote(None if mine else m.author.id):
                await m.channel.send("nothing to stop.")
            return
        if not m.attachments and self.call and await self.sound(m, text, mine):
            return
        if not m.attachments and (JOIN.match(text) or LEAVE.match(text)):
            return await self.voice(m, bool(JOIN.match(text)), mine)
        if mine:
            return await self.take(m, text, public, None)
        if m.author.id in self.waiting:
            await m.channel.send("one at a time! i'm still on your last one.")
            return
        if not self.allowed(m.author.id):
            await m.channel.send("that's a lot of questions. give me a few minutes!")
            return
        self.waiting.add(m.author.id)
        try:
            await self.take(m, text, public, plain_name(m.author.display_name))
        finally:
            self.waiting.discard(m.author.id)

    def guide(self, public, mine):
        """How to use it, for whoever asks: you in private, or everyone in a server."""
        me = self.name or "Buddy"
        how = ("Just write to me." if not public else f"Tag me: `@{me} why is the sky blue?`" + (
            f" In channels with \"{me.split()[0].lower()}\" or \"buddy\" in the name you don't need the tag." if self.whole else ""))
        drawing = self.brain.can_draw(not mine or public)
        keys = ["talk", *(["draw"] if drawing else []), "plot", "sounds", *(["voice", "timers", "first"] if mine and not public else []), "stop", "note"]
        head = f"## Hi, I'm {me}!\nA small desk creature with opinions. This is what I can do here:"
        return "\n\n".join([head, *(HELP[k].format(how=how, voice=", and listen to voice messages") if k == "talk" else HELP[k] for k in keys)])

    async def help(self, m, public, mine, guide):
        """guide: you asked for it in a server, for everyone: pinned if it may."""
        sent = await m.channel.send(self.guide(public, mine and not guide and not public))
        if guide and sent is not None:
            try:
                await sent.pin()
            except Exception as e:
                log.info("discord: couldn't pin the guide (%s)", type(e).__name__)

    def first(self, text):
        """Writes to its owner, privately, unasked. Called from the brain's thread; whether it was sent."""
        async def go():
            user = self.client.get_user(self.owner) or await self.client.fetch_user(self.owner)
            await user.send(text[:MOST])
        try:
            asyncio.run_coroutine_threadsafe(go(), self.loop).result(20)
            return True
        except Exception as e:
            log.info("discord: couldn't write to you (%s)", type(e).__name__)
            return False

    def for_it(self, m):
        """Whether an untagged message in a server is meant for it: in a channel named after it
        ("ask-buddy"), or the chat of the voice channel it's in; not when it's to someone else."""
        ch = m.channel
        ours = {"buddy", *re.findall(r"[a-z0-9]{3,}", (self.client.user.name or "").lower())} - {"bot", "the"}
        here = ours & set(re.findall(r"[a-z0-9]+", (getattr(ch, "name", "") or "").lower()))
        if not here and not (self.call and self.call.channel is not None and ch.id == getattr(self.call.channel, "id", None)):
            return False
        to = getattr(m, "reference", None) and getattr(m.reference, "resolved", None)
        return not m.mentions and (not to or getattr(getattr(to, "author", None), "id", None) == self.client.user.id)

    async def voice(self, m, join, mine):
        """"join" and "leave": live talk in the voice channel you're in (call.py)."""
        say = m.channel.send
        if not mine:
            return await say("only my human can call me into a voice channel.")
        if not join:
            if self.call:
                self.call.over = True
            else:
                await say("i'm not in a voice channel.")
            return
        if self.call:
            return await say("i'm already in one!")
        where = next((c for g in self.client.guilds for c in g.voice_channels if self.owner in c.voice_states), None)
        if not where:
            return await say("join a voice channel first, then tell me again.")
        if self.brain.live_talk.busy():
            return await say("live talk is already on at the laptop. stop it there first.")
        try:
            import voice_link  # noqa: F401  (davey and PyNaCl)
        except ImportError:
            return await say("my voice parts are missing: run  pip install -r requirements.txt  in the brain's folder.")
        public, loop = m.guild is not None, asyncio.get_running_loop()

        def ask(text):                       # said out loud, answered here in writing
            asyncio.run_coroutine_threadsafe(self.take(m, text, public, None, quote=False), loop)

        def tell(words):                     # may come after the call: a timer is up
            if not loop.is_closed():
                asyncio.run_coroutine_threadsafe(m.reply(words, mention_author=True), loop)
        self.call = call.Call(self.brain, self.owner, ask, tell)
        await say(f"coming to {where.name}! give me about half a minute to get my voice ready.")

        async def go():
            try:
                why = await self.call.run(where, self.client)
            except Exception as e:
                log.info("call: failed (%s)", type(e).__name__)
                why = "i couldn't join. may i connect and speak in that channel?"
            finally:
                self.call = None
            if why:
                await say(why)
        self.calling = asyncio.create_task(go())

    async def sound(self, m, text, mine):
        """The soundboard, during a call: whether the message was about it."""
        if call.SOUNDS_ASK.match(text):
            await m.channel.send("i can play: " + ", ".join(self.call.sounds) + ". say \"play\" and its name!" if self.call.sounds
                                 else "there's no soundboard here.")
            return True
        name = call.sound_ask(text, self.call.sounds)
        if not name:
            return False
        if not mine and not self.allowed(m.author.id):
            await m.channel.send("that's enough noise. give me a few minutes!")
            return True
        r = await self.call.play(name)
        if r == "ok":
            try:
                await m.add_reaction("\N{SPEAKER WITH THREE SOUND WAVES}")
            except Exception:
                pass                         # not allowed to react: it was heard
        else:
            await m.channel.send(r + ".")
        return True

    def allowed(self, user):
        """A friend's turn, counted: False when they've had enough for now."""
        now, asked = time.monotonic(), self.asked.setdefault(user, deque(maxlen=GUEST_MOST))
        if len(asked) == GUEST_MOST and now - asked[0] < GUEST_S:
            return False
        asked.append(now)
        return True

    async def take(self, m, text, public, guest, quote=True):
        """Reads what's attached, waits its turn, and asks."""
        photo = file = None
        for a in m.attachments[:4]:
            kind, size = (a.content_type or "").split(";")[0], a.size or 0
            try:
                if kind.startswith("audio/ogg") or a.filename.endswith(".ogg"):
                    if size > VOICE_MB * 1e6:
                        raise ValueError
                    said = await asyncio.to_thread(self.hear, await a.read())
                    if not said:
                        await m.channel.send("hm? i didn't catch that...")
                        return
                    text = f"{text} {said}".strip()
                elif kind.startswith("image/") and not photo:
                    if size > PHOTO_MB * 1e6:
                        raise ValueError
                    photo = await asyncio.to_thread(as_jpeg, await a.read())
                elif not file and size < 2e6 and not kind.startswith(("image/", "video/", "audio/")):
                    body = (await a.read()).decode("utf-8")
                    if "\0" in body or not body.strip():
                        raise ValueError
                    file = (a.filename[:80], body[:60_000])
                else:
                    raise ValueError
            except Exception as e:
                log.info("discord: couldn't read an attachment (%s, %s)", kind or "?", type(e).__name__)
                await m.channel.send("i can't read that one: pictures, text files and voice messages work.")
                return
        if not (text or photo or file):
            if public:
                text = "hey"                     # only its name
            else:
                return
        async with self.turn:                    # one at a time, in order
            await self.ask(m, text[:1500 if guest else 4000], photo, file, public, guest, quote)

    def hear(self, ogg):
        return self.brain.write_down(voice_samples(ogg), False)

    async def ask(self, m, text, photo, file, public, guest=None, quote=True):
        answered = asyncio.Event()
        loop = asyncio.get_running_loop()

        async def send(words, path, ping):
            """path: a picture's, or its bytes. ping: you're told, as with a timer that's up."""
            import discord
            try:
                parts = pieces(words)
                for i, p in enumerate(parts or [None]):
                    last = i == max(0, len(parts) - 1)
                    f = {"file": discord.File(io.BytesIO(path), "graph.png") if isinstance(path, bytes) else discord.File(path)} if path and last else {}
                    if public and (quote or ping) and (p or f) and i == 0:       # several may be talking: whose answer it is
                        f.update(reference=m.to_reference(fail_if_not_exists=False), mention_author=ping)
                    if p or f:
                        await m.channel.send(p, **f)
            except Exception as e:
                log.info("discord: couldn't send an answer (%s)", type(e).__name__)
            finally:
                answered.set()

        def done(words="", path=None, ping=False):
            """From the brain's threads; again for what comes later (a picture, the genius)."""
            if not loop.is_closed():
                asyncio.run_coroutine_threadsafe(send(words, path, ping), loop)

        key, title = ("discord", "Discord") if not public else (f"discord-{m.channel.id}", f"Discord: #{m.channel.name}")
        async with m.channel.typing():
            for _ in range(1200):                # you may be asking something at the laptop
                thread = self.brain.chat.side(key, title)      # each time: you may delete it meanwhile
                if self.brain.chat.ask(text, photo, file, thread=thread, via="discord", remote=True, public=public, done=done,
                                       user=m.author.id, guest=guest):
                    break
                await asyncio.sleep(0.5)
            else:
                await m.channel.send("i'm still busy with something else. ask me again later.")
                return
            try:
                await asyncio.wait_for(answered.wait(), 900)
            except asyncio.TimeoutError:
                await m.channel.send("that's taking too long. ask me again?")

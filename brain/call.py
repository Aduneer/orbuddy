"""Live talk in a Discord voice channel: the brain holds the call, live_talk.py the conversation.

They're two processes, joined by one local connection (`Bridge` here, `Phone` there): what you
say goes over as 16 kHz mono, what it says comes back as 48 kHz mono, 20 ms at a time. Live
talk runs with `--discord PORT`: nothing it remembers about you, nothing about your day, no
diary, nothing on the laptop, because others in the channel hear it. It only hears you
(voice_link.py never decodes anyone else).

What can't be said goes over the same line: a graph or a picture you ask for out loud is asked
again as text (`Q`), so it lands in the channel you wrote "join" in; timers (`C`) and soundboard
sounds (`S`) are done by the brain, which says how it went (`R`)."""

import asyncio
import hmac
import json
import logging
import re
import socket
import struct
import threading
import time
from collections import deque

log = logging.getLogger("brain")
TICK = 0.02
HEAR, SAY = 640, 1920            # bytes in 20 ms: 16 kHz in, 48 kHz out, 16-bit mono


# ---- the soundboard

# How people (and Whisper) say Discord's own sounds. A server's sounds go by their names.
SOUND_AS = {"badumtss": "badumtss rimshot drumroll badumts badumtish badumtss badumdum", "sadhorn": "sadhorn sadtrombone trombone sadtrumpet",
            "golfclap": "golfclap clap applause clapping slowclap", "airhorn": "airhorn horn foghorn",
            "cricket": "cricket crickets chirping", "quack": "quack duck quacking"}
PLAY = re.compile(r"^\W*(?:(?:hey|ok(?:ay)?|buddy|now|and|then|please|can you|could you|just)[\s,]+)*"
                  r"(?:play|hit|press|drop|do|make|give|use)\s+(?:(?:me|us|them|it)\s+)?(?:(?:with|the|a|an|some|that|your|my)\s+)*(.{2,40}?)"
                  r"(?:\s+(?:sound(?: effect)?|effect|noise|button))?(?:\s+(?:on|from) (?:the|your) soundboard)?"
                  r"(?:[\s,]+(?:please|now|again|for (?:me|us|them)|buddy))*\W*$", re.I)
SOUNDS_ASK = re.compile(r"^\W*(?:(?:list|show|what(?:'s| is| are)?(?: on)?|which)\s+)?(?:(?:me|the|your|you|have|got)\s+)*(?:soundboard|sounds)"
                        r"(?:\s+(?:do you have|have you got|are there|can you play))?\W*$", re.I)
JOKE = re.compile(r"\b(?:tell|give|got|know|hit|another|one more)\b.{0,25}\b(?:jokes?|pun)\b", re.I)


GRAPH = re.compile(r"\b(?:plot|graph|draw|show)\b(.*)", re.I | re.S)


def graph_ask(q):
    """A graph asked for out loud, as it would be written, or None. Speech recognition writes
    "sine" as "sign", and heard "now plot sine of x" as "in your plot sign of X"."""
    import plot
    q = re.sub(r"\b(co[- ]?)?sign\b", lambda m: ("co" if m[1] else "") + "sine", q, flags=re.I)
    if plot.CHAT_ASK.search(q):
        return q
    m = GRAPH.search(q)
    if not m or not re.match(r"plot|graph", m.group(), re.I) or re.search(r"\b(?:movie|film|book|story|novel|twist)\b", q, re.I):
        return None
    return "plot" + m.group(1) if re.search(rf"\b(?:{plot.MATHS})", m.group(1), re.I) else None


def tight(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def sound_ask(q, names):
    """"Play the airhorn": the one of `names` you mean, or None."""
    m = PLAY.match(q)
    if not m:
        return None
    want = tight(m.group(1))
    for n in names:
        if want in (tight(n), tight(n) + "s") or want in SOUND_AS.get(tight(n), "").split():
            return n
    return None


# ---- the line between the two

def pack(kind, data=b""):
    return kind + struct.pack(">H", len(data)) + data


def frames(sock):
    """(kind, data) from the other end, until it's gone."""
    f = sock.makefile("rb")
    while True:
        try:
            head = f.read(3)
            if len(head) < 3:
                return
            n = struct.unpack(">H", head[1:])[0]
            data = f.read(n)
            if len(data) < n:
                return
        except (OSError, ValueError):
            return
        yield head[:1], data


class Bridge:
    """The brain's end: one connection, from the live talk that knows the token."""

    def __init__(self, token, hear, say, hush, want=None, hello=None):
        """hear(): the next 20 ms of you; say(20 ms of it); hush(): it was interrupted;
        want(kind, text): something it can't do itself, returns how it went; hello(): what it's told first."""
        self.token, self.hear, self.say, self.hush, self.want, self.hello = token, hear, say, hush, want, hello
        self.lock = threading.Lock()         # one writer at a time: you, and what it's told
        self.srv = socket.create_server(("127.0.0.1", 0), backlog=1)
        self.port, self.sock, self.over = self.srv.getsockname()[1], None, threading.Event()
        threading.Thread(target=self.run, name="call bridge", daemon=True).start()

    def run(self):
        try:
            while not self.over.is_set():
                s, _ = self.srv.accept()
                s.settimeout(5)
                it = frames(s)
                kind, data = next(it, (b"", b""))
                if kind == b"T" and hmac.compare_digest(data, self.token.encode()):
                    break
                s.shutdown(socket.SHUT_RDWR)        # close() alone waits for `it` to be forgotten
                s.close()
            else:
                return
            s.settimeout(None)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.sock = s
            if self.hello:
                self.send(b"H", json.dumps(self.hello()))
            threading.Thread(target=self.feed, name="call ears", daemon=True).start()
            for kind, data in it:
                if kind == b"A":
                    self.say(data)
                elif kind == b"F":
                    self.hush()
                elif kind in (b"Q", b"C", b"S") and self.want:
                    threading.Thread(target=self.do, args=(kind, data.decode("utf-8", "replace")), daemon=True).start()
        except OSError:
            pass
        finally:
            self.close()

    def do(self, kind, text):
        try:
            r = self.want(kind.decode(), text)
        except Exception as e:
            log.info("call: %s failed (%s)", kind.decode(), type(e).__name__)
            r = "that didn't work"
        if kind != b"Q":
            self.send(b"R", r or "ok")

    def send(self, kind, text):
        try:
            with self.lock:
                self.sock.sendall(pack(kind, text.encode()[:60000]))
        except (OSError, AttributeError):
            pass

    def feed(self):
        """You, at the speed of the clock."""
        at = time.monotonic()
        try:
            while not self.over.is_set():
                d = pack(b"A", self.hear())
                with self.lock:
                    self.sock.sendall(d)
                at = max(at + TICK, time.monotonic() - 0.5)
                time.sleep(max(0.0, at - time.monotonic()))
        except OSError:
            self.close()

    def close(self):
        self.over.set()
        for s in (self.sock, self.srv):
            try:
                s and s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                s and s.close()
            except OSError:
                pass


class Mouth:
    """What it says, from the bridge into Discord's player. A player runs only while there's
    something to say: its ring would be lit all the time otherwise."""
    START, GAP = 4, 15               # 20 ms pieces waiting before it starts; silent ones before it stops

    def __init__(self, voice, source):
        self.voice, self.source = voice, source      # source: discord.AudioSource
        self.q, self.lock, self.dry = deque(), threading.Lock(), 0

    def say(self, data):
        self.q.append(data)
        if len(self.q) >= self.START:
            self.go()

    def go(self):
        with self.lock:
            if not self.voice.is_connected() or self.voice.is_playing():
                return
            self.dry = 0
            mouth = self

            class Src(self.source):
                def read(self):
                    return mouth.read()
            try:
                self.voice.play(Src())
            except Exception as e:
                log.info("call: couldn't speak (%s)", type(e).__name__)

    def read(self):
        import numpy as np
        try:
            d = self.q.popleft()
            self.dry = 0
        except IndexError:
            self.dry += 1
            return b"" if self.dry > self.GAP else bytes(SAY * 2)
        return np.repeat(np.frombuffer(d, "<i2"), 2).tobytes()          # both ears

    def hush(self):
        self.q.clear()


class Call:
    """One voice channel, one conversation with whoever made the bot."""

    def __init__(self, brain, owner, ask=None, tell=None):
        """ask(text): as if you had typed it where you wrote "join"; tell(text): posts it there."""
        self.brain, self.owner, self.ask, self.tell = brain, owner, ask, tell
        self.voice = self.bridge = self.channel = None
        self.sounds = {}
        self.over = False

    def there(self):
        return self.channel is not None and self.owner in self.channel.voice_states

    async def load_sounds(self, client):
        """The server's sounds and Discord's own, by name."""
        try:
            found = [*await client.fetch_soundboard_default_sounds(),
                     *[s for s in self.channel.guild.soundboard_sounds if s.available]]
            self.sounds = {s.name[:40]: s for s in found}
        except Exception as e:
            log.info("call: no soundboard (%s)", type(e).__name__)

    async def play(self, name):
        """One soundboard sound in the channel; "ok", or why not."""
        s = self.sounds.get(name)
        if not s or not self.voice:
            return "there's no such sound here"
        try:
            await self.channel.send_sound(s)
            log.info("call: played a sound")
            return "ok"
        except Exception as e:
            log.info("call: couldn't play a sound (%s)", type(e).__name__)
            return "i may not use the soundboard here" if type(e).__name__ == "Forbidden" else "discord wouldn't play it"

    def over_time(self, words):
        """A timer you set in here is up: written down, and said."""
        self.tell and self.tell(words)
        if not self.over and self.bridge:
            self.bridge.send(b"M", words)

    def want(self, kind, text):
        """From live talk (on a thread of the bridge's)."""
        if kind == "S":
            return asyncio.run_coroutine_threadsafe(self.play(text), self.loop).result(6)
        if kind == "C":
            if not re.match(r"(timer|focus|stop|goal|mute|scene|summary)\b[\w .,'-]*$", text):
                return "no such command"
            return self.brain.call_cmd(text, self.over_time)
        self.ask and self.ask(text)
        return "ok"

    async def run(self, channel, client=None):
        """Joins, and stays until you leave, live talk ends, or `over`."""
        import discord
        import numpy as np
        import voice_link
        self.channel, self.loop = channel, asyncio.get_running_loop()
        try:
            if client:
                await self.load_sounds(client)
            self.voice = v = await channel.connect(cls=voice_link.Voice, timeout=25, reconnect=True)
            v.listen(lambda user: user == self.owner)
            ear, mouth = v.ear(self.owner), Mouth(v, discord.AudioSource)
            live = self.brain.live_talk
            self.bridge = Bridge(live.token, lambda: (np.clip(ear.read(HEAR // 2), -1, 1) * 32767).astype("<i2").tobytes(),
                                 mouth.say, mouth.hush, self.want, lambda: {"sounds": list(self.sounds)})
            log.info("call: joined a voice channel")
            if not live.start(window=False, call=self.bridge.port):
                return live.error or "live talk is already on at the laptop. stop it there first."
            while not self.over and self.there() and live.busy() and v.is_connected():
                await asyncio.sleep(0.5)
            return live.error if not live.busy() else ""
        finally:
            await self.end()

    async def end(self):
        self.over = True
        if self.bridge:
            self.bridge.close()                     # live talk stops itself when the line goes
        v, self.voice = self.voice, None
        if v:
            log.info("call: over. packets %s, lost %s, odd %s", v.stats, {k: e.lost for k, e in v.ears.items()} and
                     sum(e.lost for e in v.ears.values()), v.odd)
            try:
                await v.disconnect(force=True)
            except Exception as e:
                log.info("call: leaving failed (%s)", type(e).__name__)

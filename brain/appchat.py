"""The conversation as the app shows it, and talking to it from the laptop.

`Chat` has the conversations (threads), one open at a time: what you type in the app or
to the pet, what you ask the ESP32 buddy, every answer and every thing it says unasked,
with pictures. The app and
the pet ask the brain straight through it, buddy or no buddy: through the buddy's own
chat (as it was until 2026-12-21) a question was 200 letters at most, an answer 400
bytes, and there was no room for a picture.

`Dictation` records the laptop's mic and writes it down with the brain's own Whisper,
for the mic button in the chat and under the pet."""

import json
import logging
import threading
import time
from pathlib import Path

log = logging.getLogger("brain")


class Chat:
    KEEP = 400               # messages kept in each thread
    PHOTOS = 24              # photos you attached or it took, kept in RAM only, never written to disk
    TITLE = 48

    def __init__(self, path=None, keep=lambda: True):
        """path: the folder they're saved in, a file each; keep(): whether they may be
        (Memory on). With Memory off nothing new is written; what's there stays until
        you delete it."""
        self.path, self.keep = Path(path) if path else None, keep
        self.lock = threading.RLock()
        self.threads = {}        # id: {"title", "at", "msgs"}, and "named" once you've named it
        self.cur = None
        self.photos = {}
        self.ask_ = None         # the question waiting for or getting its answer
        self.draft = ""          # the answer so far, while it's being written
        self.n = 0               # message ids, one count over all threads
        self.version = 0         # goes up with every change, so the page can ask for news only
        self.poke = lambda: None
        self.load()

    # ---- the threads

    def load(self):
        if self.path:
            old = self.path.with_name("chat.json")        # the single conversation it was until 2026-12-21
            for f in [*sorted(self.path.glob("*.json")), old]:
                try:
                    d = json.loads(f.read_text(encoding="utf-8"))
                    msgs = [m for m in d["msgs"] if isinstance(m, dict) and isinstance(m.get("id"), int)][-self.KEEP:]
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                if not msgs:
                    continue
                t = {"title": str(d.get("title") or ""), "at": int(d.get("at") or msgs[-1].get("at") or 0), "msgs": msgs}
                if d.get("named"):
                    t["named"] = True
                if d.get("from"):
                    t["from"] = str(d["from"])
                ident = f.stem if f != old else self.fresh_id()
                self.threads[ident] = t
                self.n = max(self.n, *(m["id"] for m in msgs))
                for m in msgs:                            # cut off by a quit
                    m.pop("asks", None), m.pop("going", None)
                    if m.pop("making", None):
                        m["text"] = m.get("text") or "(this picture was never finished)"
                    if m.pop("photo", None) and m.pop("saw", None):
                        m["text"] = "(a photo: those aren't kept)"
                if f == old:
                    t["title"] = self.title_of(t)
                    if self.save(ident):
                        old.unlink()                      # it's in the folder now
        here = [k for k, t in self.threads.items() if not t.get("from")]
        if here:
            self.cur = max(here, key=lambda k: self.threads[k]["at"])
        else:
            self.new()

    def side(self, key, title):
        """The chat that comes from somewhere else ("discord"), made if it isn't there: its id."""
        with self.lock:
            ident = next((k for k, t in self.threads.items() if t.get("from") == key), None)
            if not ident:
                ident = self.fresh_id()
                self.threads[ident] = {"title": title, "named": True, "from": key, "at": int(time.time()), "msgs": []}
            return ident

    def shared(self, ident):
        """Whether others read along in it: a Discord server's channel, or the ESP32's open page."""
        f = self.threads.get(ident, {}).get("from") or ""
        return f == "page" or f.startswith("discord-")

    def home(self):
        """Where your own things go: the open chat, or your newest if the open one is shared
        (what's said there is told to whoever asks there next)."""
        with self.lock:
            if not self.shared(self.cur):
                return self.cur
            mine = [k for k, t in self.threads.items() if not t.get("from")]
            if mine:
                return max(mine, key=lambda k: self.threads[k]["at"])
            ident = self.fresh_id()
            self.threads[ident] = {"title": "", "at": int(time.time()), "msgs": []}
            return ident

    def fresh_id(self):
        i = base = time.strftime("%Y%m%d-%H%M%S")
        k = 1
        while i in self.threads:
            k += 1
            i = f"{base}-{k}"
        return i

    @property
    def msgs(self):
        return self.threads[self.cur]["msgs"]

    def title_of(self, t):
        """Your first words in it."""
        first = next((m["text"] for m in t["msgs"] if m["you"] and m.get("text")), "")
        return first if len(first) <= self.TITLE else first[:self.TITLE].rsplit(" ", 1)[0].rstrip(" ,.") + "\u2026"

    def save(self, ident=None):
        """True once it's on disk."""
        ident = ident or self.cur
        t = self.threads.get(ident)
        if not self.path or not t or not self.keep():
            return False
        kept = [m for m in t["msgs"] if not m.get("unkept")]       # said while Memory was off: not later either
        if not kept:
            return False
        t = dict(t, msgs=kept)
        if t.pop("title_unkept", None) and not t.get("named"):
            t["title"] = self.title_of(t)
        try:
            self.path.mkdir(exist_ok=True)
            f = self.path / f"{ident}.json"
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(t, ensure_ascii=False, indent=0), encoding="utf-8")
            tmp.replace(f)
            return True
        except OSError as e:
            log.info("the chat wasn't saved: %s", e)
            return False

    def changed(self, ident=None):
        self.version += 1
        self.save(ident)

    def new(self):
        """An empty one, open. The one that's open if that's empty already."""
        with self.lock:
            if self.cur in self.threads and not self.msgs and not self.shared(self.cur):
                return
            self.cur = self.fresh_id()
            self.threads[self.cur] = {"title": "", "at": int(time.time()), "msgs": []}
            self.version += 1

    def open(self, ident):
        with self.lock:
            if ident not in self.threads:
                return False
            was, self.cur = self.cur, ident
            if was != ident and not self.threads.get(was, {}).get("from") and was in self.threads and not self.threads[was]["msgs"]:
                del self.threads[was]                     # nothing was said in it
            self.version += 1

    def rename(self, ident, title):
        with self.lock:
            t = self.threads.get(ident)
            title = " ".join(title.split())[:80]
            if not t:
                return False
            t["named"] = bool(title)
            t["title"] = title or self.title_of(t)
            self.changed(ident)

    def delete(self, ident):
        with self.lock:
            t = self.threads.pop(ident, None)
            if not t:
                return False
            for m in t["msgs"]:
                self.photos.pop(m["id"], None)
            if self.path:
                (self.path / f"{ident}.json").unlink(missing_ok=True)
            if self.cur == ident:
                if self.threads:
                    self.cur = max(self.threads, key=lambda k: self.threads[k]["at"])
                else:
                    self.new()
            self.version += 1

    def last_plot(self, ident):
        """The graph in the last few messages, for "make it wider"."""
        with self.lock:
            t = self.threads.get(ident)
            return next((m["plot"] for m in reversed(t["msgs"][-4:]) if m.get("plot")), None) if t else None

    def last_said(self, ident):
        with self.lock:
            t = self.threads.get(ident)
            return next((m["text"] for m in reversed(t["msgs"]) if not m["you"] and m.get("text")), "") if t else ""

    def pairs(self, n, thread=None, may_see=None):
        """The open thread's (or `thread`'s) last n (question, answer) pairs, for follow-ups.
        None from one that's been deleted: another's would be somebody else's. may_see(path): whether
        what it read there still counts."""
        with self.lock:
            out, q = [], None
            for m in self.threads.get(thread or self.cur, {"msgs": []})["msgs"]:
                if m.get("of") and may_see and not may_see(m["of"]):
                    q = None                 # read in a folder it may no longer see: neither the question nor its answer
                if m["you"]:
                    q = m.get("text") and (f"({m['who']}) " if m.get("who") else "") + m["text"]
                elif q and (m.get("text") or m.get("img")):
                    out.append((q, m.get("text") or "(you made them a picture)"))
                    q = None
                elif m.get("first") and m.get("text"):
                    out.append(("(nothing yet: you wrote to them first)", m["text"]))
            return out[-n:]

    # ---- the transcript

    def add(self, you, text, thread=None, **more):
        """A message, in the open thread or `thread`; more: photo (JPEG bytes), saw (the
        photo's one it took), cap (what of), plot (a graph, plot.read), copy (made to be
        copied), stopped (you cut it off), use (an app it's using, with steps, going and asks), file (its name), img (a picture's file name), making (a
        picture on its way), via ("buddy", "discord"), who (a friend's name), first (it wrote without being asked). Returns its id.
        In a chat deleted meanwhile it goes nowhere."""
        with self.lock:
            self.n += 1
            ident = thread or self.home()
            t = self.threads.get(ident)
            if t is None:
                return self.n
            m = {"id": self.n, "you": bool(you), "text": str(text or ""), "at": int(time.time())}
            photo = more.pop("photo", None)
            if photo:
                self.photos[self.n] = photo
                for old in sorted(self.photos)[:-self.PHOTOS]:
                    del self.photos[old]
                m["photo"] = True
            if self.path:                     # an answer goes with its question, also if Memory is on again by then
                q = None if you or more.get("first") else next((x for x in reversed(t["msgs"]) if x["you"]), None)
                if not self.keep() or q and q.get("unkept"):
                    m["unkept"] = True
            m.update({k: v for k, v in more.items() if v})
            t["msgs"] = (t["msgs"] + [m])[-self.KEEP:]
            t["at"] = m["at"]
            if not t["title"] and you:
                t["title"] = self.title_of(t)
                if m.get("unkept"):
                    t["title_unkept"] = True
            self.changed(ident)
            return self.n

    def update(self, ident, **more):
        with self.lock:
            for k_, t in self.threads.items():
                for m in t["msgs"]:
                    if m["id"] == ident:
                        m.update(more)
                        for k in [k for k, v in m.items() if v is None]:
                            del m[k]
                        self.changed(k_)
                        return

    def clear(self):
        """Empties the open one."""
        with self.lock:
            t = self.threads[self.cur]
            for m in t["msgs"]:
                self.photos.pop(m["id"], None)
            t["msgs"], self.draft = [], ""
            if not t.get("named"):
                t["title"] = ""
            if self.path:
                (self.path / f"{self.cur}.json").unlink(missing_ok=True)
            self.version += 1

    def heard(self, text, thread=None):
        """Something it said that isn't the answer to an app question."""
        self.add(False, text, thread=thread)

    # ---- asking

    def ask(self, text, photo=None, file=None, look=False, thread=None, via=None, remote=False, public=False, done=None,
            user=None, guest=None):
        """False while the last one is still being answered. file: (name, its text).
        From elsewhere (discord_bot.py): the thread it goes in, via, remote (not at the
        laptop), public (others read along), user (their id), guest (a friend's name), and done(text, a file's path) for the answer."""
        with self.lock:
            if self.ask_:
                return False
            text = " ".join(str(text or "").split())
            if not (text or photo or file or look):
                return False
            if thread and thread not in self.threads:
                return False                          # deleted while it waited: not into another one
            text = text or ("What is this?" if photo or look else "What's in this file?")
            if not thread:
                if self.shared(self.cur):             # typed at the laptop: yours, not theirs to read
                    self.new()
                thread = self.cur
            n = self.add(True, text, thread=thread, photo=photo, file=file and file[0], via=via, who=guest)
            self.ask_ = {"open": True, "id": f"app-{n}", "app": True, "text": text, "voice": False,
                         "look": bool(look), "photo": photo, "file": file, "thread": thread,
                         "remote": remote, "public": public, "done": done, "user": user, "guest": guest,
                         "unkept": not self.keep()}
            self.draft = ""
        self.poke()
        return True

    def pending(self):
        with self.lock:
            return dict(self.ask_) if self.ask_ else None

    def reply(self, ask_id, text):
        with self.lock:
            if not (self.ask_ and self.ask_["id"] == ask_id):
                return False
            thread, done = self.ask_["thread"], self.ask_["done"]
            self.ask_, self.draft = None, ""
            self.add(False, text, thread=thread)
            if done:
                done(text)
            return True

    def stop(self, ask_id=None):
        """You pressed Stop: the question's done with, what was written of its answer stays.
        Returns that, or None with nothing waiting. ask_id: only if it's that one."""
        with self.lock:
            if not self.ask_ or ask_id and self.ask_["id"] != ask_id:
                return None
            thread, text, done = self.ask_["thread"], self.draft, self.ask_["done"]
            self.ask_, self.draft = None, ""
            self.add(False, text, thread=thread, stopped=True)
            if done:
                done((text + "\n-# stopped").strip())
            return text

    def write(self, ask_id, text):
        """The answer to that question as far as it's written, shown while the rest comes. Not once
        another one waits: a late answer (the genius) goes on after its holding line, and Stop
        sends the draft to whoever asked."""
        with self.lock:
            if self.ask_ and self.ask_["id"] == ask_id:
                self.draft = text

    def view(self):
        with self.lock:
            here = bool(self.ask_) and self.ask_["thread"] == self.cur
            return {"msgs": list(self.msgs), "waiting": here, "elsewhere": bool(self.ask_) and not here,
                    "draft": self.draft if here else "", "v": self.version, "thread": self.cur,
                    "threads": [{"id": k, "title": t["title"], "at": t["at"]}
                                for k, t in sorted(self.threads.items(), key=lambda x: -x[1]["at"])
                                if t["msgs"] or k == self.cur]}


class Plain(Exception):
    """An error whose text is for you as it stands."""


class Dictation:
    """The mic button: records until you press it again or stop talking, showing the words
    as they come. `ears` transcribes (buddy_brain.Ears.hear_audio), `open_mic` opens the
    laptop's mic with a callback and returns the stream."""

    RATE = 16000
    PAUSE_S = 1.8            # this long without speech after some: you're done
    GIVE_UP_S = 8            # nothing said at all
    MAX_S = 90

    def __init__(self, ears, open_mic, close_mic):
        self.ears, self.open_mic, self.close_mic = ears, open_mic, close_mic
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.on = False
        self.busy = False        # writing down the final words
        self.words = ""
        self.error = ""
        self.level = 0.0
        self.stop_, self.cancelled = threading.Event(), False
        self.chunks, self.n = [], 0
        self.done = None

    def note(self):
        """What it's waiting for, to show meanwhile (the brain says)."""
        return ""

    def start(self, done=None):
        """done(text): called from its thread with the final words ("" for none)."""
        with self.lock:
            if self.on or self.busy:
                return False
            self.reset()
            self.on, self.done = True, done
        threading.Thread(target=self.run, name="dictation", daemon=True).start()
        return True

    def stop(self, cancel=False):
        self.cancelled = self.cancelled or cancel
        self.stop_.set()

    def state(self):
        return {"on": self.on, "busy": self.busy, "words": self.words, "level": round(self.level, 2),
                "error": self.error, "note": self.note()}

    def feed(self, block):
        """From PortAudio's thread: keep it, nothing slow."""
        self.chunks.append(block)
        self.n += len(block)

    def run(self):
        import numpy as np
        text, stream = "", None
        try:
            stream = self.open_mic(self.feed)
            t0 = time.monotonic()
            spoke_at, floor, seen, heard_n = None, None, 0, 0
            while not self.stop_.wait(0.1):
                now = time.monotonic()
                if now - t0 > self.MAX_S:
                    break
                got = self.chunks[seen:]
                seen += len(got)
                if got:
                    block = np.concatenate(got)
                    db = 20 * np.log10(float(np.sqrt(np.mean(np.square(block - block.mean())))) + 1e-9)
                    # The room's own noise, learnt as it goes: down at once, up slowly. A fixed
                    # threshold would call a noisy headset speech for ever.
                    floor = db if floor is None else min(db, floor + 0.15)
                    self.level = min(1.0, max(0.0, (db - floor) / 30))
                    if db > max(floor + 9, -58) and now - t0 > 0.3:
                        spoke_at = now
                if spoke_at and now - spoke_at > self.PAUSE_S:
                    break
                if not spoke_at and now - t0 > self.GIVE_UP_S:
                    break
                if spoke_at and self.n - heard_n > self.RATE * 1.2:
                    heard_n = self.n
                    self.words = self.ears(np.concatenate(self.chunks), True) or self.words
            self.close_mic(stream)
            stream = None
            self.on, self.busy, self.level = False, True, 0.0
            if spoke_at and not self.cancelled and self.chunks:
                text = self.ears(np.concatenate(self.chunks), False)
                self.words = text
        except Exception as e:
            log.exception("dictation failed")
            self.error = str(e) if isinstance(e, Plain) else f"the microphone didn't work: {e}"[:140]
        finally:
            if stream is not None:
                try:
                    self.close_mic(stream)
                except Exception:
                    pass
            self.on = self.busy = False
            self.chunks = []
            if self.done and not self.cancelled:
                self.done(text)

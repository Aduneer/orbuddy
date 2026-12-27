"""Live talk: a real-time conversation with the buddy's Winston on the laptop. While you
talk it writes down what you've said, guesses how your sentence ends and what it will
answer, and has that answer written and voiced before you stop; when the guess was right
the answer plays at once (0.35-0.7 s after your last word). It finishes your sentences
when it's sure, can be talked over, and shows all of it on its own page (live.html).

Started from the brain (tray, settings window, the dashboard's Live link), which frees
the graphics card for it first; or by hand. All local: Gemma 4 E4B on Bionic's bundled
llama-server.exe (its own process, not the Bionic app), Whisper base.en on the card,
Lewis (Kokoro, ../voice/kokoro_server.py) on the card. The
measurements behind each choice are in docs/LIVE-TALK.md.

  python live_talk.py                  live: laptop mic in (--mic), the brain's speaker out
  python live_talk.py --mic none       no microphone (silence): for testing the plumbing
  python live_talk.py --wav q.wav      offline: q.wav is fed in as if spoken; nothing
                                       plays, the reply is written to q.reply.wav
  add --no-guess to answer only after you stop (the old way), for comparison
"""
import argparse
import base64
import difflib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import types
import urllib.request
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import buddy_brain as bb  # noqa: E402  CONFIG, the voices, audio devices, MODES, LONG_ASK
import mathspeak as ms    # noqa: E402  LaTeX said as words
from jobs import tie_to_us  # noqa: E402  llama-server dies with us
import memory  # noqa: E402  the vault: remembered facts, the diary
import call  # noqa: E402  the sound of a Discord call
import hands  # noqa: E402  pressing an app's buttons
import laptop  # noqa: E402  media keys, volume, apps, the lock screen
import draw  # noqa: E402  pictures: Z-Image Turbo through sd-server
import engine  # noqa: E402  where llama-server and the models are
import tools  # noqa: E402  the calculator
import plot  # noqa: E402  graphs: what to ask the model, reading its formula

def model_file(name):
    return engine.find(name) or engine.LM_MODELS / name        # not there: said when it's needed


MODELS = {   # name: (file, extra llama-server args)
    "e2b": (model_file(bb.LIVE_FILES["e2b"]),
            # Gemma E2B's per-layer embedding table is only looked up: fine in RAM
            ["-ot", "per_layer_token_embd=CPU"]),
    # E4B: 5.3 GB file, but most of it is the per-layer table, which stays in RAM
    "e4b": (model_file(bb.LIVE_FILES["e4b"]),
            ["-ot", "per_layer_token_embd=CPU"]),
    # Unhinged's: E2B with its refusals taken out (the brain's UNHINGED), so it swears.
    "e2b-u": (model_file(draw.WRITER), ["-ot", "per_layer_token_embd=CPU"]),
}
HISTORY = []          # (what you said, what it answered), the last few turns
MEMORY_FILE = HERE / "live_memory.json"      # kept between runs; the page's Forget empties it
LIVE = [False]                          # offline tests neither read nor write it


OLD = []                          # in the file since before, not in mind: it started with Memory off


class Said(tuple):
    """An entry of HISTORY; kept: whether it goes in the file. Its own mark, since the same
    words can be said twice, once with Memory off."""
    kept = True


def note_said(you, it, since):
    """Into HISTORY. since: memory.since() from when it was said."""
    x = Said((you, it))
    x.kept = memory.still(bb.CONFIG, since)
    HISTORY.append(x)


def save_memory():
    if not LIVE[0]:
        return
    if not HISTORY:                      # Forget: gone, Memory on or off
        MEMORY_FILE.unlink(missing_ok=True)
        OLD.clear()
        return
    if not bb.CONFIG["memory"]:          # it lasts as long as the conversation, also if it's on again later (Said)
        return
    tmp = MEMORY_FILE.with_suffix(".tmp")       # whole or not at all, should it stop halfway
    tmp.write_text(json.dumps((OLD + [x for x in HISTORY if x.kept])[-60:], ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(MEMORY_FILE)


def load_memory():
    try:
        old = [Said(x) for x in json.loads(MEMORY_FILE.read_text(encoding="utf-8"))]
        if bb.CONFIG["memory"]:
            HISTORY[:] = old
        else:
            OLD[:] = old
    except (FileNotFoundError, ValueError):
        pass
os.environ["PATH"] = engine.path()   # cuBLAS for Whisper on the GPU too
PORT = 18089
RATE = 16000                 # what Whisper hears
OUT_RATE = 48000             # what Caramel speaks
FRAME = RATE // 50           # 20 ms frames for the speech detector


def bands(power, rate):
    """The sound's shape for the page: 12 bands, 90 Hz to 6 kHz, each a share of the
    loudest (the page brings its own loudness). The orb's outline moves with them."""
    f = np.fft.rfftfreq((len(power) - 1) * 2, 1 / rate)
    edges = np.geomspace(90, 6000, 13)
    p = [float(power[(f >= lo) & (f < hi)].sum()) for lo, hi in zip(edges, edges[1:])]
    m = max(p) or 1.0
    return [round((x / m) ** 0.5, 2) for x in p]

# Who it is: any of the brain's modes, word for word, plus how to talk out loud.
TALKING = ("\nYou are speaking out loud. Usually one or two short sentences; "
           "when they ask for more (a number of sentences, a story, a list, an explanation), give all of it, "
           "as many as they asked for. Plain sentences: no lists, emoji, stage directions or brackets. "
           "Write math in LaTeX between $ signs, like $x^2 + 1$: their screen shows it typeset "
           "and your voice reads it out.")
WHO = tuple(k for k in bb.MODES if k != "unhinged" or MODELS["e2b-u"][0].exists())     # your own personalities too


def character():
    # The remembered facts go here, in the part that stays the same turn after turn
    # (llama-server keeps it cached); a new fact changes it once.
    facts = memory.facts_block(bb.CONFIG) if bb.CONFIG["memory"] else ""
    who = (CTRL["who"] == "normal" and bb.CONFIG.get("character")) or bb.MODES[CTRL["who"]]["who"]
    return who + TALKING + "\n" + bb.abilities(live=True, away=bool(AWAY[0])) + (IN_CALL if AWAY[0] else "") + (f"\n\n{facts}" if facts else "")
SOUNDS = []                     # in a Discord call: the soundboard's names
AWAY_DRAW = [False]             # and whether pictures can be made at all
# In a Discord voice channel (--discord): the port of its sound (call.py), and what changes.
AWAY = [0]
IN_CALL = ("\nYou're in a voice channel on Discord: they talk to you from there, and others may be listening. Graphs and "
           "pictures go to the text channel, not here, and you can play sounds from the soundboard when they ask for one. "
           "You can't do anything on their laptop. You know nothing about their day, habits or plans: if it comes up, "
           "say so.")
MEMORY_CHARS = 12000   # past turns kept in the prompt (~3k tokens); the context is 8192
MEMORY_FROM = [0]      # the oldest turn still in it
GUESS_RULE = ('The user is still speaking. What they have said so far: "{heard}"\n'
              "Guess how their sentence ends. If it already sounds finished, keep it as it is.\n"
              "Reply with exactly two lines, nothing else:\n"
              "Q: <their whole sentence>\n"
              "A: <your answer to it>")

T0 = time.monotonic()

CTRL = {"voice": "caramel", "mute": False, "mic": True, "switching": "", "model": "", "caramel_ok": True, "caramel_why": "",
        "who": "winston", "kokoro_name": "Lewis", "step": None,      # step: what a switch is busy with, for the page
        "whos": [[k, bb.mode_title(k)] for k in WHO]}
MODEL_NAME = {"e2b": "Gemma 4 E2B", "e4b": "Gemma 4 E4B", "e2b-u": "Gemma 4 E2B uncensored"}
ENGINES = {}          # name: (the brain's voice object, whether we started it)
SPEAKER_IS = [""]     # one voice for whoever it is (--speaker); "" = each personality's own
LEWIS = {"voice": "bm_lewis", "finish": 0.6, "speed": 1.05}     # the brain's Winston mode on Kokoro


def kokoro_voice():
    """The Kokoro voice that speaks: yours (--speaker), else that of who it is."""
    m = bb.MODES[CTRL["who"]]
    v = LEWIS if CTRL["who"] == "winston" else {"voice": m["kokoro"], "finish": m.get("finish", 0.6), "speed": m.get("speed", 1.05)}
    return dict(v, voice=SPEAKER_IS[0]) if bb.voice_kind(SPEAKER_IS[0]) == "kokoro" else v


def kokoro_name(who):
    v = SPEAKER_IS[0] if bb.voice_kind(SPEAKER_IS[0]) == "kokoro" else "bm_lewis" if who == "winston" else bb.MODES[who]["kokoro"]
    return v.split("_")[1].capitalize()


def caramel_voice():
    return SPEAKER_IS[0] if bb.voice_kind(SPEAKER_IS[0]) == "caramel" else bb.MODES[CTRL["who"]]["caramel"]


def now():
    return time.monotonic() - T0


def say(msg):
    print(f"[{now():6.2f}] {msg}", flush=True)


# ------------------------------------------------------------------ the live page

VIEW_PORT = 47815
LISTENERS = []                 # one queue per open page


def emit(**e):
    for q in list(LISTENERS):
        q.put(e)


# Only the page we serve can change things; the brain, which started us, passes its own.
TOKEN = os.environ.get("LIVE_TALK_TOKEN") or os.urandom(12).hex()
PAGES = [0]                      # pages open now
OPENED = [False]                 # a page has been open
SEEN = [time.monotonic()]        # when a page was last open, or you last spoke
RUNNING = {"llama": None}        # what shutdown() stops


def shutdown(code=0):
    """Stops what it started (llama-server, the voice if it started it) and exits: the
    brain gets the graphics card back."""
    try:
        if RUNNING["llama"]:
            RUNNING["llama"].terminate()
        for v, ours in ENGINES.values():
            if ours:
                v.stop()
    finally:
        say("stopped")
        os._exit(code)


def idle_watch(limit):
    """No page open and nobody talking for `limit` s, or 45 s after the last page was
    closed (a reload reconnects in 1 s): stop, so the card isn't held for nothing (the
    brain stays out of the way while we run)."""
    while True:
        time.sleep(5)
        if PAGES[0] == 0 and now() - SEEN[0] > (45 if OPENED[0] else limit):
            say(f"no page and no talking for {limit:.0f} s: stopping")
            shutdown()


katex_file, KATEX_TYPES = bb.katex_file, bb.KATEX_TYPES


def serve_view():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            if (self.path != "/control" or self.headers.get("X-Token") != TOKEN
                    or self.headers.get("Host") != f"127.0.0.1:{VIEW_PORT}"):
                self.send_error(403)
                return
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            if isinstance(req.get("mute"), bool):
                CTRL["mute"] = req["mute"]
            if isinstance(req.get("mic"), bool):
                CTRL["mic"] = req["mic"]
            if isinstance(req.get("config"), dict) and not AWAY[0]:     # in a Discord call they stay off
                new = {k: v for k, v in req["config"].items() if k in bb.LIVE_SETTINGS and type(v) is type(bb.CONFIG[k]) and v != bb.CONFIG[k]}
                if "memory" in new:
                    memory.switched()
                bb.CONFIG.update(new)
                if new:
                    say(f"settings: {', '.join(new)}")
                    try:
                        PREFIX[:] = turn_prefix()
                    except OSError:
                        pass             # the model is still loading, or being swapped: done after that
            if req.get("forget") is True:
                memory.switched()                  # what's being answered right now neither
                HISTORY.clear()
                MEMORY_FROM[0] = 0
                save_memory()
                PREFIX[:] = turn_prefix()
                emit(type="forgot")
                emit(**memfill())
                say("forgot everything")
            if req.get("cancel") is True:
                say("Stop pressed")
                CANCEL.set()
                if BOARD_T and BOARD_T[0].is_alive():
                    BOARD[0] += 1                     # the drawing's stream sees it's stale and ends
                    emit(type="board", state="done", stopped=True, n=0, secs=0)
            if req.get("quit") is True:
                say("asked to stop")
                emit(type="state", state="ended")
                threading.Thread(target=shutdown, daemon=True).start()
            if req.get("voice") == "lewis" or (req.get("voice") == "caramel" and CTRL["caramel_ok"]):
                threading.Thread(target=switch_voice, args=(req["voice"],), daemon=True).start()
            if req.get("who") in WHO:
                threading.Thread(target=switch_voice, kwargs={"who": req["who"]}, daemon=True).start()
            if req.get("typing") is True or isinstance(req.get("typing"), str):
                HUSH[0] = now() + 3.0             # the page pings at most once a second while you type
            if isinstance(req.get("typing"), str):     # what's in the bar, once you pause typing
                type_ahead(" ".join(req["typing"].split())[:2000])
            if isinstance(req.get("text"), str) and req["text"].strip():
                text = " ".join(req["text"].split())[:2000]
                threading.Thread(target=type_in, args=(text,), daemon=True).start()
            say(f"controls: {CTRL}")
            emit(type="control", **CTRL)
            self.send_response(204)
            self.end_headers()

        def do_GET(self):
            if self.path == "/":
                body = (HERE / "live.html").read_bytes().replace(b"__TOKEN__", TOKEN.encode()).replace(
                    b"__HAT__", b"1" if bb.CONFIG["hat"] and bb.xmas.season() else b"")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/hat.png":
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.end_headers()
                self.wfile.write(bb.xmas.png(300))
            elif self.path.split("?")[0] == "/events":
                page = "bridge" not in self.path          # the brain's face bridge isn't a page
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                q = queue.Queue()
                q.put(dict(type="control", **CTRL))
                for you, it in HISTORY:
                    q.put({"type": "memory", "you": you, "it": it})
                q.put(memfill())
                if TOLD and now() - TOLD[0] < 15:
                    q.put({"type": "tell", "text": TOLD[1]})
                LISTENERS.append(q)
                if page:
                    PAGES[0] += 1
                    OPENED[0] = True
                    SEEN[0] = now()
                try:
                    while True:
                        self.wfile.write(b"data: " + json.dumps(q.get(), ensure_ascii=False).encode() + b"\n\n")
                        self.wfile.flush()
                except OSError:
                    pass
                finally:
                    LISTENERS.remove(q)
                    if page:
                        PAGES[0] -= 1
                        SEEN[0] = now()
            elif self.path == "/plot.js":
                self.send_response(200)
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write((HERE / "plot.js").read_bytes())
            elif self.path.startswith("/katex/") and (f := katex_file(self.path)):
                self.send_response(200)
                self.send_header("Content-Type", KATEX_TYPES[f.suffix])
                self.send_header("Cache-Control", "max-age=86400")
                self.end_headers()
                self.wfile.write(f.read_bytes())
            else:
                self.send_error(404)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", VIEW_PORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def norm(t):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", t.lower()).split())


def same_words(a, b):
    """Whether what you said is what it guessed from: word for word apart from case and
    punctuation, a word differing by a letter or two at most ("leg"/"legs"), numbers
    exactly. 0.85 alike over the whole sentence let "spike" stand for "spider", and it
    answered about spikes."""
    wa, wb = norm(a).split(), norm(b).split()
    if not wa or len(wa) != len(wb):
        return False
    return all(x == y or (not x.isdigit() and not y.isdigit()
                          and difflib.SequenceMatcher(None, x, y).ratio() >= 0.8) for x, y in zip(wa, wb))


# Words that don't change what's asked when they come after it: "How many legs does a
# spider" (its answer ready) then "...have?" (its answer not yet written).
FILLER = {"have", "has", "had", "is", "are", "was", "were", "be", "do", "does", "did", "please", "now",
          "then", "today", "again", "too", "it", "that", "this", "there", "me", "for", "really", "exactly"}


def said_then_some(final, before):
    """`final` is `before` (same_words) and then at most two FILLER words."""
    wf, wb = norm(final).split(), norm(before).split()
    tail = wf[len(wb):]
    return (len(wb) >= 3 and 0 < len(tail) <= 2 and all(w in FILLER for w in tail)
            and same_words(" ".join(wf[:len(wb)]), before))


# ------------------------------------------------------------------ the model

def start_llama(name):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1)
        return None
    except Exception:
        pass
    log = open(HERE / "live_llama.log", "wb")
    model, extra = MODELS[name]
    llama = engine.llama()
    if not llama:
        raise SystemExit("live talk needs llama.cpp: LM Studio's or your own (Settings, Answers)")
    # -t 2: everything but E4B's per-layer table is on the card; its default 8 CPU threads
    # spin while it works and slowed Kokoro, which renders Lewis on the same cores.
    # -np 4: guesses, two answers ahead and a plan (which tools) run side by side, 6144
    # tokens each (the memory is ~3k); at the end of a turn the answers not taken stop,
    # which frees a slot for a fresh one. With one slot the "you're done" guess waited
    # ~0.7 s behind an answer, and so did the end of your turn; with three, a plan
    # waited 0.8 s for a slot.
    p = subprocess.Popen([str(llama / engine.EXE), "-m", str(model), "--port", str(PORT),
                          "-ngl", "99", "-c", "24576", "-np", "4", "-t", "2", "--reasoning-budget", "0",
                          # its memory of the talk in 8 bits: 165 MB less of the card, as fast
                          *([] if bb.mac.MAC else ["-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0"]), *extra],
                         env=dict(os.environ, PATH=engine.path(server=True)), stdout=log, stderr=subprocess.STDOUT, creationflags=bb.NO_WINDOW)
    if not tie_to_us(p):
        say("couldn't tie llama-server to us: it may outlive a crash")
    for _ in range(120):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1) as r:
                if r.status == 200:
                    return p
        except Exception:
            time.sleep(0.5)
    raise SystemExit("llama-server didn't start (llama.log)")


def messages(last):
    """System, the remembered turns, your words. When the turns outgrow MEMORY_CHARS the
    oldest are dropped in one go, down to 60%: the start of the prompt then stays the
    same for many turns, so llama-server's cache keeps it (redoing 3k tokens costs ~1 s)."""
    size = lambda: sum(len(a) + len(b) for a, b in HISTORY[MEMORY_FROM[0]:])
    if size() > MEMORY_CHARS:
        while size() > MEMORY_CHARS * 0.6:
            MEMORY_FROM[0] += 1
    m = [{"role": "system", "content": character()}]
    for you, it in HISTORY[MEMORY_FROM[0]:]:
        m += [{"role": "user", "content": you}, {"role": "assistant", "content": it}]
    return m + [{"role": "user", "content": last}]


def memfill():
    """For the page: how full its memory is, and from which turn it still remembers."""
    used = sum(len(a) + len(b) for a, b in HISTORY[MEMORY_FROM[0]:])
    return {"type": "memfill", "fill": round(min(1.0, used / MEMORY_CHARS), 3), "since": MEMORY_FROM[0], "n": len(HISTORY)}


def post(path, body, timeout=30):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


CUT = "\u2063CUT\u2063"


def turn_prefix():
    """The model's own prompt text up to where your words go (system, history, the
    start of your turn), and the token ids that would end your turn there. Read off
    its chat template, so any model works: Gemma 4's "<|turn>user", Qwen's
    "<|im_start|>user", Gemma 3's "<start_of_turn>user"."""
    text = post("/apply-template", {"messages": messages(CUT)})["prompt"]
    before, after = text.split(CUT, 1)
    ends = {post("/tokenize", {"content": after, "parse_special": True})["tokens"][0]}
    for nl in ("\n", "\n\n"):
        ends |= set(post("/tokenize", {"content": nl})["tokens"][:1])
    return before, ends


def wants_long(q):
    """The brain's test for "they asked for more": a number of sentences, a story, a list..."""
    return bool(bb.LONG_ASK.search(q))


def clean(t):
    """For the voice and the page: no brackets (it read out its own "(you cut me off)"
    from the history), no markdown; math between $ signs kept as written (the page
    renders it, the voice says it: mathspeak)."""
    t, back = ms.held(t)
    t = re.sub(r"\*[^*\n]+? [^*\n]+?\*", " ", t)      # "*a quick wiggle*": an action, not to be read out
    t = re.sub(r"\*(?:blink|wiggle|giggle|nod|wink|bounce|wave|shrug|hop|spin|smile|grin|sigh|yawn)(?:s|es)?\*", " ", t, flags=re.I)
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]|\*+|#+|_{2,}", " ", t)
    return back(re.sub(r"\s+", " ", t).strip())


def ask(prompt, max_tokens, stale=lambda: False):
    """The whole answer, or None if stale() said a newer question replaced this one."""
    out = []
    for d in ask_stream(prompt, max_tokens, stale):
        out.append(d or "")
    return None if stale() else clean("".join(out))


def ask_stream(prompt, max_tokens, stale=lambda: False, note=""):
    """Yields the model's text as it comes, and None if it hit max_tokens; gives up
    (closing the connection, which stops llama-server too) as soon as stale(). `note`
    goes after your words for this answer only (what it's doing for you)."""
    body = {"messages": messages(prompt + note),
            "max_tokens": max_tokens, "temperature": 0.3, "stream": True, "cache_prompt": True,
            # --reasoning-budget 0 alone still let it write "Thinking Process: ..." as the answer
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        for line in r:
            if stale():
                return
            line = line.strip()
            if not line.startswith(b"data: ") or line == b"data: [DONE]":
                continue
            ch = json.loads(line[6:])["choices"][0]
            yield (ch.get("delta") or {}).get("content") or ""
            if ch.get("finish_reason") == "length":
                yield None


SENT_END = re.compile(r"[.!?\u2026][\"'\u201d\u2019]*\s")


class Pieces:
    """An answer streamed from the model, cut into sentences as they come: the voice
    starts on the first while the model writes the rest. Ten sentences used to be cut
    at 80 tokens, and the voice waited for all of them."""

    def __init__(self, prompt, stale=lambda: False, note=""):
        self.q, self.text, self.stale, self.note = queue.Queue(), "", stale, note
        self.long, self.t0, self.first_at, self.first = wants_long(prompt), now(), None, None
        self.done, self.stopped = threading.Event(), False
        threading.Thread(target=self.run, args=(prompt,), daemon=True).start()

    def run(self, prompt):
        buf, cut = "", False
        try:
            # read through self: a guess's answer gets a new stop test once the turn takes it
            for d in ask_stream(prompt, 480 if self.long else 120, lambda: self.stale(), self.note):
                if d is None:
                    cut = True
                    continue
                buf += d
                # a sentence ends at ". " outside math: "$y = 2. 5$" isn't two sentences
                while (end := next((m.end() for m in SENT_END.finditer(buf)
                                    if not ms.inside(buf[:m.end()])), None)):
                    self.put(buf[:end])
                    buf = buf[end:]
            self.stopped = self.stale()
            if buf.strip() and not (cut and self.text) and not self.stopped:   # cut off by the limit: dropped
                self.put(buf)
        except Exception as e:
            say(f"the answer failed: {e}")
        finally:
            self.q.put(None)
            self.done.set()

    def put(self, s):
        s = clean(s)
        if s and not self.text:
            self.first_at, self.first = now(), s
            say(f"first sentence written in {now() - self.t0:.2f} s")
        if s:
            self.text = (self.text + " " + s).strip()
            self.q.put(s)

    def __iter__(self):
        while (s := self.q.get()) is not None:
            yield s


# ------------------------------------------------------------------ doing things

# What it can do on the buddy: the brain's tools, without the camera (it needs the login
# and a second look) and the mode switch (the brain's), asked for as the buddy's own
# console commands. Gemma's tool calls were ~30 tokens, which took 0.6-1.2 s beside the
# guesses, two answers, Whisper and Kokoro (0.25 s alone); a command is 2-6 tokens and
# as right (16 of 17 test phrases). Not held by a grammar: llama.cpp checks one against
# Gemma's 262k-token vocabulary on the CPU each step, 0.1 s a token beside the rest.
# Anything that isn't a command is dropped instead.
PLAN = """You turn a message to a desk buddy into the buddy's commands. The commands, with example numbers and words:
timer 25 laundry = a 25-minute timer for the laundry (1 to 180 minutes; what it's for in 1 to 3 words, or nothing)
timer = they want a timer but didn't say for how long
timer off = cancel the timer that's running
focus 40 = a 40-minute focus (study) session (10 to 60 minutes)
stop = stop the focus session or break that's running
goal 6 = today's goal is 6 focus sessions (1 to 12)
mute 60 = no sounds from the buddy for 60 minutes; mute 0 turns its sounds back on
scene teleport = a trick: teleport, fly, nodoff, peek, whistle or sneeze
summary = today's summary on its screen{laptop}
Answer with only the commands the message asks for, with the message's own numbers and words, separated by "; ". If it asks for none of them (a question, chat, a feeling), answer just: none"""
LAPTOP_PLAN = """
music play = play, pause or resume the music or video on the laptop
music next = the next track or song; music previous = the one before
volume up 10 = the laptop's volume up 10 percent; volume down 10 = down
volume 30 = the laptop's volume set to 30 percent
volume mute = mute or unmute the laptop
open notepad = open an app on the laptop, one of: {apps}
lock = lock the laptop's screen"""
DRAW_PLAN = """
picture a cat on the moon = show them a picture: when they want to see something drawn, painted or imagined (not a plot or chart)"""


def plan_prompt():
    """PLAN with the laptop's commands when they're allowed (the same text turn after
    turn, so llama-server keeps it cached; the app list is read every 10 minutes)."""
    extra = DRAW_PLAN if bb.CONFIG["drawing"] and draw.ready() else ""
    if bb.CONFIG["laptop"]:
        extra += LAPTOP_PLAN.format(apps=", ".join(laptop.allowed_apps(bb.CONFIG)) or "none")
    return PLAN.format(laptop=extra)


# A trick named in your words wins over the model's pick, and a timer's label keeps only
# words you said: it copied the examples ("...for 25 minutes?" got "laundry", "Do the
# sneeze thing." got teleport).
SCENE_WORDS = {"teleport": r"teleport|vanish|disappear", "fly": r"\bfly|flies", "nodoff": r"doze|nod ?off|fall asleep",
               "peek": r"peek|hide", "whistle": r"whistl|tune", "sneeze": r"sneez"}
NOT_LABEL = {"minute", "minutes", "min", "mins", "hour", "hours", "label", "timer", "a", "an", "the", "for", "to"}
# Only words that could ask for one are planned ("How many minutes are in a day?" is,
# and comes back none).
TOOLISH = re.compile(r"\b(timer|remind|reminder|alarm|minutes?|mins?|hours?|focus|study|pomodoro|break|stop|"
                     r"cancel|goal|quiet|shh|mute|silence|sounds?|scene|trick|teleport|fly|sneeze|whistle|"
                     r"nap|summary|sessions?|"
                     r"music|song|track|play|pause|resume|skip|next|previous|volume|louder|quieter|softer|"
                     r"open|launch|lock|picture|image|draw|paint|sketch|imagine|visuali[sz]e|look like|looks like)\b", re.I)
ACT = [False]                    # live, it does them; offline tests only say what they'd do
BUDDY = bb.Buddy(bb.CONFIG["buddy"]) if bb.CONFIG["buddy"] else None    # None: no ESP32 buddy


USED = [None, -1e9]              # the app it pressed buttons in last, and when
TYPED_IN = [None, -1e9]          # the app it typed into last, and when: "now add bye there"
FAILED = []                      # [(when, what)]: what didn't work, told to the model with your next words
NEXT_WHO = [None]                # asked for out loud: it takes over once this answer is said


def who_ask(q):
    """"Switch to noir", "be winston", "become the detective": who, or None."""
    m = re.match(r"^\W*(?:(?:ok(?:ay)?|hey|buddy|now|please|can you|could you|and)[\s,]+)*(?:switch(?: over)?(?: to| into)?|change(?: to| into)|"
                 r"go(?: to| into)?|be|become|turn into|act like|talk like|let me talk to|i want(?: to talk to)?|bring back|get me)\s+(?:in |the |a )*"
                 rf"({bb.mode_re()})(?: mode| personality)?(?:,? (?:please|now|again|instead))*\W*$", q, re.I)
    who = bb.mode_words().get(m.group(1).lower()) if m else None
    return who if who in WHO and who != CTRL["who"] else None


def write_text(a):
    """The text to type: your very words, its last answer, what you copied, or written now."""
    what = a["what"]
    if bb.CONFIG["screen"] and bb.desktop.clip_ask(a["q"]) and not bb.desktop.CLIP_MAKE.search(what):
        kind, got = bb.desktop.clip_read()
        return got if kind == "text" else ""
    text = laptop.literal(what)
    if not text and re.fullmatch(r"(?:that|this|it|(?:your|the) (?:last )?answer|what you (?:just )?said)(?: down)?", what, re.I):
        text = HISTORY[-1][1] if HISTORY else ""
    if text:
        return text
    before = "".join(f"Earlier they said: {x}\nYou answered: {y}\n" for x, y in HISTORY[-2:])
    who = f"{bb.body_now()}\n{bb.MODES[CTRL['who']]['who']}" if re.search(r"\byou(?:r|rs)?\b", what, re.I) else ""
    for heat in (0.7, 1.0):
        d = post("/v1/chat/completions", {"messages": [{"role": "system", "content": laptop.COMPOSE.format(who=who)},
                                                       {"role": "user", "content": laptop.compose_ask(what, before)}],
                                          "max_tokens": 900, "temperature": heat,
                                          "chat_template_kwargs": {"enable_thinking": False}}, timeout=90)
        text = laptop.only_text(d["choices"][0]["message"].get("content") or "")
        if not laptop.only_echoed(what, text):
            return text
        before = ""
    return ""


def plan(q):
    """What q asks the buddy to do, as [(tool name, args)]. Does nothing yet, so it runs
    on a guess: the answer is written as if it's done, and it's done only if your final
    words are the guess's."""
    mem = memory.command(q, that=True) if bb.CONFIG["memory"] else None
    if mem and mem[0] == "that":  # "add that to memory": what you said just before, in your words
        return [("remember", {"fact": HISTORY[-1][0]})] if HISTORY else []
    if mem:                       # "remember that..." / "forget...": your words, not the model's call
        return [(mem[0], {"fact": mem[1]})]
    if bb.CONFIG["laptop"]:           # your own words again: it said it had typed, and hadn't (2026-12-21)
        app, at = TYPED_IN
        w = laptop.write_ask(bb.CONFIG, q, app if now() - at < 900 else None)
        if w:
            return [("write_in", {"app": w[0], "what": w[1], "go_on": w[2], "q": q})]
        u = hands.use_ask(bb.CONFIG, q, USED[0] if now() - USED[1] < 900 else None)
        if u:
            return [("use_app", {"app": u[0], "task": u[1]})]
    who = who_ask(q)
    if who:
        return [("be", {"who": who})]
    if bb.CONFIG["laptop"] and laptop.focus_ask(bb.CONFIG, q):
        return [("open_app", {"name": laptop.focus_ask(bb.CONFIG, q)})]
    if not TOOLISH.search(q) or AWAY[0] and (shown(q) or call.sound_ask(q, SOUNDS)):      # turn() does those
        return []
    body = {"messages": [{"role": "system", "content": plan_prompt()}, {"role": "user", "content": "Message: " + q}],
            "max_tokens": 24, "temperature": 0, "cache_prompt": True, "stop": ["\n"],
            "chat_template_kwargs": {"enable_thinking": False}}
    t = now()
    try:
        d = post("/v1/chat/completions", body, timeout=10)
        out = d["choices"][0]["message"].get("content") or ""
    except Exception as e:
        say(f"  deciding failed: {e}")
        return []
    tm = d.get("timings") or {}
    say(f"  decided in {now() - t:.2f} s ({tm.get('prompt_n')} tokens read in {tm.get('prompt_ms', 0) / 1000:.2f} s, "
        f"{tm.get('predicted_n')} written in {tm.get('predicted_ms', 0) / 1000:.2f} s): {out}")
    calls, said = [], set(norm(q).split())
    for c in out.lower().split(";"):
        w = re.sub(r"[^a-z0-9 ]", " ", c).split()
        if not w:
            continue
        n = int(w[1]) if len(w) > 1 and w[1].isdigit() else None
        if w[0] == "timer" and w[1:2] == ["off"]:
            calls.append(("cancel_timer", {}))
        elif w[0] == "timer" and n is not None:
            calls.append(("set_timer", {"minutes": n, "label": " ".join(x for x in w[2:5]
                                                                       if x in said and x not in NOT_LABEL and not x.isdigit())}))
        elif w[0] == "focus" and n is not None:
            calls.append(("start_focus", {"minutes": n}))
        elif w[0] == "stop":
            # "Stop, that's enough" is for it to be quiet: it ended the focus session (2026-12-22)
            if not re.search(r"\b(focus\w*|sessions?|stud\w+|pomodoro|breaks?|timer)\b", q, re.I):
                continue
            calls.append(("stop_focus", {}))
        elif w[0] == "goal" and n is not None:
            calls.append(("set_daily_goal", {"sessions": n}))
        elif w[0] == "mute" and n is not None:
            calls.append(("be_quiet", {"minutes": n}))
        elif w[0] == "scene" and len(w) > 1 and w[1] in bb.SCENES:
            named = [k for k, rx in SCENE_WORDS.items() if re.search(rx, q, re.I)]
            calls.append(("play_scene", {"name": named[0] if named else w[1]}))
        elif w[0] == "summary":
            calls.append(("show_summary", {}))
        elif w[0] == "picture" and calls and w[1:] == "a cat on the moon".split() and not {"cat", "moon"} & said:
            continue                   # the example itself, behind something else: "open the calculator" got a picture too
        elif w[0] == "picture" and draw.about(q):
            continue                   # they only talk about one
        elif w[0] == "picture" and len(w) > 1 and bb.CONFIG["drawing"]:
            calls.append(("draw_picture", {"what": q}))     # your words: the example got copied before
            drawer().warm()            # planned on a guess while you talk: loaded by the time you stop
        elif not bb.CONFIG["laptop"]:
            continue
        elif w[0] == "music" and len(w) > 1 and w[1] in ("play", "pause", "resume", "next", "previous"):
            calls.append(("laptop_media", {"action": w[1] if w[1] in ("next", "previous") else "play_pause"}))
        elif w[0] == "volume" and len(w) > 1:
            if w[1] == "mute":
                calls.append(("laptop_volume", {"change": "mute"}))
            elif w[1] in ("up", "down"):
                calls.append(("laptop_volume", {"change": w[1], "amount": int(w[2]) if w[2:3] and w[2].isdigit() else 10}))
            elif w[1].isdigit():
                calls.append(("laptop_volume", {"change": "set", "amount": int(w[1])}))
        elif w[0] == "open" and len(w) > 1:
            done = [c[1]["name"] for c in calls if c[0] == "open_app"]
            left = [n for n in laptop.apps_named(bb.CONFIG, q) if n not in done]     # one each, in the order you said them
            calls.append(("open_app", {"name": laptop.app_named(bb.CONFIG, " ".join(w[1:])) if laptop.app_named(bb.CONFIG, " ".join(w[1:])) in left
                                       else (left[0] if left else laptop.open_what(q) or " ".join(w[1:4]))}))
        elif w[0] == "lock" and re.search(r"\block", q, re.I):     # only when you said lock
            calls.append(("lock_screen", {}))
        # a bare "timer" (no length said) does nothing: the answer asks how long
    if any(c[0] == "start_focus" for c in calls):   # "focus for 40" sometimes came as stop + start (the brain)
        calls = [c for c in calls if c[0] != "stop_focus"]
    return calls


def label_of(a):
    lab = bb.cut(bb.ascii_only(bb.plain(str(a.get("label") or ""))).lower(), bb.LINE_MAX).rstrip(".")
    return lab if len(lab) >= 3 else ""     # "Can you set A timer..." made a timer for "a"


def doing(name, a):
    """A call in words, (for the answer, what the page shows)."""
    if name == "set_timer":
        m, lab = bb.clamp(a.get("minutes", 5), 1, 180), label_of(a)
        return f"set a {m}-minute timer" + (f" for {lab}" if lab else ""), ("timer", f"{m} min" + (f" \u00b7 {lab}" if lab else ""))
    if name == "cancel_timer":
        return "cancelled the timer", ("timer", "cancelled")
    if name == "start_focus":
        m = bb.clamp(a.get("minutes", 25), 10, 60)
        return f"started a {m}-minute focus session", ("focus", f"{m} min")
    if name == "stop_focus":
        return "stopped the focus session", ("focus", "stopped")
    if name == "set_daily_goal":
        n = bb.clamp(a.get("sessions", 4), 1, 12)
        return f"set today's goal to {n} focus sessions", ("goal", f"{n} sessions")
    if name == "be_quiet":
        m = bb.clamp(a.get("minutes", 60), 0, 600)
        return (f"muted the desk buddy's sounds for {m} minutes", ("quiet", f"{m} min")) if m else \
               ("turned the desk buddy's sounds back on", ("quiet", "sounds on"))
    if name == "play_scene":
        n = a.get("name") if a.get("name") in bb.SCENES else "teleport"
        return f"had the desk buddy do its {n} trick", ("scene", n)
    if name == "show_summary":
        return "put today's summary on the desk buddy's screen", ("summary", "today")
    if name == "draw_picture":
        return "started painting it on their whiteboard (it appears in a few seconds)", ("draw", "on the whiteboard")
    if name == "laptop_media":
        x = a.get("action")
        return ({"next": "skipped to the next track", "previous": "went back a track"}.get(x, "pressed play/pause")
                + " on the laptop", ("music", {"next": "next", "previous": "previous"}.get(x, "play / pause")))
    if name == "laptop_volume":
        c, n = a.get("change"), a.get("amount")
        if c == "mute":
            return "muted (or unmuted) the laptop", ("volume", "mute")
        if c == "set":
            return f"set the laptop's volume to {n}%", ("volume", f"{n}%")
        return f"turned the laptop's volume {c} by {n}%", ("volume", f"{c} {n}%")
    if name == "open_app":
        app = laptop.find_app(bb.CONFIG, a.get("name", ""))
        if not app:
            return (f"didn't open \"{a.get('name')}\": it isn't one of the apps you allowed", ("app", a.get("name", "")))
        return f"opened {app} on the laptop", ("app", app)
    if name == "write_in":
        return f"writing into {a['app']}", ("write", f"in {a['app']}")
    if name == "use_app":
        return f"using {a['app']}: {a['task']}", ("app", a["app"])
    if name == "be":
        return f"handing over to {bb.mode_title(a['who'])}", ("be", bb.mode_title(a["who"]))
    if name == "lock_screen":
        return "locked the laptop's screen", ("lock", "locked")
    if name == "remember":
        return f"saved to your memory: {a.get('fact', '')}", ("memory", "remembered")
    if name == "forget":
        return f"took out of your memory what matched: {a.get('fact', '')}", ("memory", "forgotten")
    return name, ("do", name)


TIME_TALK = re.compile(r"\b(time|clock|o'?clock|date|what day|which day|day is it|hour|late|early|tonight|"
                       r"morning|afternoon|evening|weekend)\b", re.I)
# the brain's DAY_TALK, narrower: its "day" put desk figures into "why is the sky blue during the day?"
DAY_TALK = re.compile(r"\b(my day|today|focus|stud(y|ied|ying)|sessions?|desk|streak|progress|stats|productive|"
                      r"how (am|was|did|have) i)\b", re.I)
STATE = {"at": -99.0, "st": None}


def buddy_state():
    """The buddy's /api/state, at most 10 s old (the weather, today's figures); None if
    it's out of reach."""
    if BUDDY and now() - STATE["at"] > 10:
        STATE["at"] = now()
        try:
            STATE["st"] = BUDDY.state()
        except Exception:
            STATE["st"] = None
    return STATE["st"]


def context_for(q):
    """What it knows that q is about: the time, the weather, today at the desk. Only
    when asked, as the brain does: given always, E2B worked desk time into every answer."""
    bits = []
    if TIME_TALK.search(q):
        bits.append(f"It is {time.strftime('%A %d %B, %H:%M')} now.")
    if not AWAY[0] and (bb.WEATHER_TALK.search(q) or DAY_TALK.search(q)):      # not where you live, nor your day
        st = buddy_state() or {}
        wx = st.get("weather", {})
        if bb.WEATHER_TALK.search(q) and wx.get("ok"):
            bits.append(f"The weather outside: {round(wx['temp'])}C, {wx['word']}, {wx['rain']}% chance of rain today.")
        t = st.get("today")
        if DAY_TALK.search(q) and t:
            bits.append(f"Their day so far, from the desk buddy: {t.get('sessions', 0)} of {st.get('goal', 4)} focus "
                        f"sessions done, {t.get('minutes', 0)} minutes focused, {bb.hm(t.get('desk', 0))} at the desk.")
        tm = st.get("timer", {})
        if tm.get("len"):
            bits.append(f"A timer is running: {tm.get('left', 0) // 60} min {tm.get('left', 0) % 60} s left.")
    return ("\n\n(What you know: " + " ".join(bits) + ")") if bits else ""


def shown(q):
    """In a Discord call: "graph" or "picture" when they plainly ask for one (it's made as text there)."""
    return "graph" if call.graph_ask(q) else "picture" if not draw.about(q) and any(
        draw.DRAW_ASK.search(x) for x in re.split(r"(?<=[.!?])\s+", q)) else None      # "Hello. Draw me a cat."


def note_for(calls, q=""):
    """What goes after your words for the answer: what it knows that they asked about,
    and what it has just done for them."""
    out = context_for(q) if q else ""
    if q and bb.CONFIG["memory"] and LIVE[0]:
        past = memory.context(bb.CONFIG, q, with_facts=False)     # the facts are in the system prompt
        if past:
            out += "\n\n" + past
    s = tools.sum_in(q) if q and not calls and bb.CONFIG["tool_calc"] == "on" else None
    if s:                         # it said 3849 times pi is "approximately 12090.53" (2026-12-22)
        out += (f"\n\n(You worked it out with your calculator: {s[0]} = {s[1]}. That's exact. Say this result, long decimals "
                "cut to two places; don't work it out yourself.)")
    if q and AWAY[0]:
        what = shown(q)
        if what:
            out += ("\n\n(You're making the graph right now: it appears in the text channel in a moment. Tell them so in one short "
                    "sentence, your own way; don't describe it.)" if what == "graph" else
                    "\n\n(You're starting on that picture; it isn't finished: it'll be in the text channel in about a minute. Tell them so in one "
                    "short sentence, your own way; don't describe it.)" if AWAY_DRAW[0] else
                    "\n\n(You can't make pictures: that's switched off. Say so in one short sentence.)")
        elif call.sound_ask(q, SOUNDS):
            out += (f"\n\n(You're playing the \"{call.sound_ask(q, SOUNDS)}\" sound from the soundboard right now. Say two or three words "
                    "that go with it; don't imitate the sound.)")
    elif q and wants_drawing(q) and not any(c[0] in ("write_in", "be") for c in calls or []):
        # "Their whiteboard is drawing it" got "It appears the drawing is rather elementary."
        out += ("\n\n(You are " + ("plotting" if plot.PLOT_ASK.search(q) else "drawing") + " it for them right now, "
                "on the whiteboard on their screen. Tell them so in one short sentence, your own way; don't "
                "describe shapes, code or coordinates.)")
    pics = [c for c in calls or [] if c[0] == "draw_picture"]
    if q and DREW and not pics and not AWAY[0] and not wants_drawing(q) and (now() - DREW[0] < 180 or now() - DREW[0] < 1200 and PICTURE_WORDS.search(q)):
        # asked about its own picture, it had no idea there was one (2026-12-27)
        out += (f"\n\n(On their whiteboard is the picture you {'are still painting' if DREW[2] else 'painted'} for them: {DREW[1]} "
                "If they talk about it, you know what's in it and that you made it; otherwise leave it be.)")
    for name, a in calls or []:
        if name == "write_in":
            no = laptop.no_typing(bb.CONFIG, a["app"])
            out += (f"\n\n(You wrote nothing: {no}. Tell them in one short sentence.)" if no else
                    f"\n\n(You're starting to type it into {a['app']} for them right now. Say so in a few words; don't say it's "
                    "done, and don't read the text out.)")
        elif name == "use_app":
            no = hands.no_using(bb.CONFIG, a["app"])
            out += (f"\n\n(You did nothing: {no}. Tell them in one short sentence.)" if no else
                    f"\n\n(You're starting on it in {a['app']} right now, pressing its buttons. Say only that you're on it, in a few "
                    "words: you'll tell them the result yourself in a moment. Don't guess it.)")
        elif name == "be":
            out += (f"\n\n(They want {bb.mode_title(a['who'])} instead of you: {bb.mode_title(a['who'])} takes over right after this. "
                    "Hand over in one short sentence, in character.)")
    failed = [x for at, x in FAILED if now() - at < 60]
    if failed and (LIVE[0] or AWAY[0]):
        out += "\n\n(What you tried just before did NOT work: " + "; ".join(failed) + ". Be honest about it if it comes up.)"
    if q and bb.CONFIG["laptop"] and not any(c[0] == "write_in" for c in calls or []):
        out += laptop.unwritten(bb.CONFIG, q)
    calls = [c for c in calls or [] if c[0] not in ("draw_picture", "write_in", "use_app", "be")]
    if pics:
        # "Done just now: started painting it" got "The image is now complete." while it was
        # still being made, and then "I am unable to generate visual images" (2026-12-21).
        out += ("\n\n(You've just started making the picture they asked for with your image model. It isn't "
                "finished: it appears on their whiteboard in about ten to twenty seconds. Tell them it's coming, "
                "in a few words; don't describe it or say it's done.)")
    if calls:
        out += ("\n\n(Done just now, on the desk buddy: " + "; ".join(doing(n, a)[0] for n, a in calls) +
                ". Say it's done in a few words, your own way; don't ask anything back.)")
    return out


def use_app(a):
    """Presses an app's buttons (hands.py), then says how it went."""
    if not bb.CONFIG["laptop"]:
        return False, "switched off in the settings"
    if hands.no_using(bb.CONFIG, a["app"]):
        return False, hands.no_using(bb.CONFIG, a["app"])
    bb.desktop.esc()
    since = memory.since(bb.CONFIG)

    def think(system, user):
        d = post("/v1/chat/completions", {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                                          "max_tokens": 220, "temperature": 0, "cache_prompt": True,
                                          "chat_template_kwargs": {"enable_thinking": False}}, timeout=60)
        return d["choices"][0]["message"].get("content") or ""

    def show(step, state):
        if state != "now":
            emit(type="did", items=[{"kind": "use", "text": step, "ok": state == "ok", "why": ""}])
    ok, what, _ = hands.use(bb.CONFIG, a["app"], a["task"], think, show=show,
                            confirm=lambda name: "that needs a yes, which only works in the chat",
                            stopped=lambda: "they stopped it" if bb.desktop.esc() or CANCEL.is_set() else "")
    USED[:] = [a["app"], now()]
    text = clean(what if ok else f"That didn't work in {a['app']}: {what}.")
    note_said(f"(in {a['app']}: {a['task']})", text, since)
    if SPEAKER[0]:
        end = now() + 20
        while (OUT["levels"] and now() - OUT["levels"][-1][0] < 0.8) and now() < end:
            time.sleep(0.1)                       # after what it's saying now
        tell(text, SPEAKER[0])
    return ok, what


def buddy_cmd(cmd):
    """To the buddy; in a Discord call through the brain, which also has timers without one,
    and tells you there when they're up."""
    return SPEAKER[0].want(b"C", cmd) if AWAY[0] else BUDDY.cmd(cmd)


def act(name, a):
    """Does one call on the buddy (its console); what happened."""
    if name == "draw_picture":
        return True, "on the whiteboard"            # turn() starts it, beside the answer
    if name == "be":
        NEXT_WHO[0] = a["who"]                      # turn() does it, once the answer is said
        return True, "after this answer"
    if name == "use_app":
        return use_app(a)
    if name == "write_in":
        if not bb.CONFIG["laptop"]:
            return False, "switched off in the settings"
        no = laptop.no_typing(bb.CONFIG, a["app"])
        text = "" if no else write_text(a)
        ok, r = laptop.write_in(bb.CONFIG, a["app"], text, a["go_on"]) if text else (False, no or "there was nothing to write")
        if ok:
            TYPED_IN[:] = [a["app"], now()]
        return ok, r
    if name in ("laptop_media", "laptop_volume", "open_app", "lock_screen"):
        if not bb.CONFIG["laptop"]:
            return False, "switched off in the settings"
        if name == "laptop_media":
            return laptop.media(str(a.get("action", "play_pause")))
        if name == "laptop_volume":
            return laptop.volume(str(a.get("change", "")), a.get("amount"))
        if name == "open_app":
            return laptop.open_app(bb.CONFIG, str(a.get("name", "")))
        return laptop.lock()
    if name in ("remember", "forget"):
        if not bb.CONFIG["memory"]:
            return False, "memory is switched off"
        r = (memory.remember if name == "remember" else memory.forget)(bb.CONFIG, str(a.get("fact", "")))
        return not r.startswith("nothing"), r
    if name in ("set_timer", "cancel_timer", "start_focus", "stop_focus", "set_daily_goal", "be_quiet",
                "play_scene", "show_summary") and BUDDY is None and not AWAY[0]:
        return False, "there's no buddy on the desk for that (timers work in the laptop's chat)"
    if name == "set_timer":
        lab = label_of(a)
        r = buddy_cmd(f"timer {bb.clamp(a.get('minutes', 5), 1, 180)} {lab}".strip())
        return r == "ok", r
    cmd = {"cancel_timer": "timer off", "stop_focus": "stop", "show_summary": "summary",
           "start_focus": f"focus {bb.clamp(a.get('minutes', 25), 10, 60)}",
           "set_daily_goal": f"goal {bb.clamp(a.get('sessions', 4), 1, 12)}",
           "be_quiet": (lambda m: f"mute {m}" if m else "mute off")(bb.clamp(a.get("minutes", 60), 0, 600)),
           "play_scene": "scene " + (a.get("name") if a.get("name") in bb.SCENES else "teleport")}.get(name)
    if cmd is None:
        return False, "no such tool"
    r = buddy_cmd(cmd)
    return not r.lower().startswith(("unknown", "error", "usage", "no ")) or name == "cancel_timer", r


def carry_out(calls):
    """At the turn, beside the voice: does the calls (live) and shows them on the page."""
    items = []
    FAILED.clear()
    for name, a in calls:
        words, (kind, text) = doing(name, a)
        if ACT[0]:
            try:
                ok, r = act(name, a)
            except Exception as e:
                ok, r = False, str(e)
        else:
            ok, r = True, "offline: not done"
        say(f"did: {words} -> {r}")
        if not ok:
            FAILED.append((now(), f"{words}: {r}"))
        items.append({"kind": kind, "text": text, "ok": ok, "why": "" if ok else bb.cut(str(r), 90)})
    emit(type="did", items=items)


# ------------------------------------------------------------------ the whiteboard

# Asked to draw something, it draws it on the page's whiteboard while it answers: SVG
# shapes streamed in one by one (the page checks each against a short list of shapes and
# attributes before it draws it), or, for a graph, the formula, which the page plots
# itself. Its own llama slot, started at the end of your turn; never holds the turn up.
DRAW_ASK = re.compile(r"\b(draw|drawing|sketch|doodle|paint|illustrate|whiteboard|diagram|plot|graph|"
                      r"picture of)\b", re.I)
DRAW = ('Draw this on their whiteboard: "{q}"\n'
        "Answer with only SVG shapes, one per line, for a picture 320 wide and 220 high (x from 0 to 320, y from 0 to 220, y grows "
        "downward). The board is already dark: no background, bright colours. Shapes: rect, circle, ellipse, "
        "line, polyline, polygon, path and text, with fill, stroke and stroke-width. What's behind first, the "
        "parts in their right places and sizes, 8 to 30 shapes, a simple picture anyone would recognise. "
        "Nothing else: no svg tag, no groups, no styles, no words around it.")
SHAPE = re.compile(r"<(rect|circle|ellipse|line|polyline|polygon|path)\b[^<>]*?(?:/>|>\s*</\1>)|"
                   r"<text\b[^<>]*>[^<]{0,80}</text>", re.S)
BOARD = [0]           # the drawing now; a newer one (or Stop) stops it
CANCEL = threading.Event()   # Stop on the page: this turn's answer, its voice, the drawing
BOARD_T = []          # its thread: an offline run waits for it before it ends


DRAWER = []          # the draw.Drawer, made on the first picture


def drawer():
    if not DRAWER:
        DRAWER.append(draw.Drawer(say, tie_to_us))
    return DRAWER[0]


def picture(q, stale):
    """A real picture on the whiteboard (Z-Image Turbo, 512x512: ~8 s beside E4B; 768
    took 21). sd-server can't be stopped mid-picture, so Stop only drops it."""
    t = now()
    drawer()
    # the uncensored E2B on the CPU writes it; live talk's own model if that's missing
    prompt = draw.make_prompt(q, (lambda p: (lambda w: ask(p, 90, stale) if w is None else w)(DRAWER[0].write(p)))
                              if bb.CONFIG["draw_rewrite"] else None)
    size, steps = draw.settings(bb.CONFIG, live=True)
    say(f"picture prompt ({now() - t:.1f} s): {prompt}")
    emit(type="board", note=prompt)
    DREW[:] = [now(), prompt, True]
    try:
        png = DRAWER[0].draw(prompt, size, steps)
    except Exception:
        DREW.clear()
        raise
    DREW[:] = [now(), prompt, False]
    if stale():
        return 0
    emit(type="board", img="data:image/png;base64," + base64.b64encode(png).decode())
    if LIVE[0]:
        try:
            draw.save(png, memory.vault(bb.CONFIG), draw.subject(q))
        except Exception as e:
            say(f"couldn't save the picture: {e}")
    return 1


DREW = []             # when it began its last picture, what's in it, and whether it's still painting
PICTURE_WORDS = re.compile(r"\b(draw\w*|drew|paint\w*|picture|image|sketch\w*|whiteboard|board|artist|art)\b", re.I)


def wants_drawing(q):
    return bool(DRAW_ASK.search(q)) and not draw.about(q)


def drawn_as_said(q):
    """A picture they're asking for is drawn from their own words: no guessing on. "Draw a
    cactus." paused, was finished with "wearing a tiny hat.", and got the hat (2026-12-27)."""
    return wants_drawing(q) or bool(PICTURED.search(q)) and not draw.about(q)


PICTURED = re.compile(r"\b(show me|imagine|visuali[sz]e|(?:a|an|another) (?:picture|image|painting))\b", re.I)


def whiteboard(q, as_picture=False):
    BOARD[0] += 1
    me = BOARD[0]
    stale = lambda: BOARD[0] != me
    graph = bool(plot.PLOT_ASK.search(q))
    if not graph and bb.CONFIG["drawing"] and draw.ready() and (as_picture or draw.DRAW_ASK.search(q)):
        emit(type="board", state="start", title=q, plot=False, picture=True)
        t, n = now(), 0
        try:
            n = picture(q, stale)
        except Exception as e:
            say(f"the picture failed: {e}")
        if not stale():
            emit(type="board", state="done", n=n, secs=round(now() - t, 1), plot=False, picture=True)
        return
    emit(type="board", state="start", title=q, plot=graph)
    t, n = now(), 0
    try:
        if graph:
            text = "".join(d or "" for d in ask_stream(plot.prompt(q, said=HISTORY[-1][1] if HISTORY else ""), 160, stale))
            items = plot.read(text)
            say(f"plot in {now() - t:.1f} s: {items or text[:120]}")
            if items:
                emit(type="board", plot=items)
            n = len(items)
        else:
            buf, at = "", 0
            for d in ask_stream(DRAW.format(q=q), 1400, stale):
                buf += d or ""
                while n < 60 and (m := SHAPE.search(buf, at)):
                    at = m.end()
                    n += 1
                    emit(type="board", el=m.group(0))
            plan = re.search(r"<!--(.*?)-->", buf, re.S)
            say(f"drew {n} shapes in {now() - t:.1f} s" + (f" (planned: {plan.group(1).strip()[:200]})" if plan else ""))
    except Exception as e:
        say(f"the whiteboard failed: {e}")
    if not stale():
        emit(type="board", state="done", n=n, secs=round(now() - t, 1), plot=graph)


# ------------------------------------------------------------------ hello

TOLD = []          # when it said hello, and what: a page opened just after gets it too
GREET = ("They have just opened a conversation with you. Greet them in one short sentence, in character, "
         "fitting the time of day; add a word on the weather or their day only if it's worth it. "
         "Don't ask anything back.")


def greeting():
    """What it says first: the time of day, and what the buddy knows, if anything."""
    st = {} if AWAY[0] else buddy_state() or {}
    h = time.localtime().tm_hour
    part = "night" if h < 5 else "morning" if h < 12 else "afternoon" if h < 17 else "evening"
    # the part of the day said outright (evening from 17:00): at 17:52 it said "good
    # evening" and "this afternoon" in one sentence
    bits = [f"It is {time.strftime('%A %H:%M')} now, {part}."]
    wx = st.get("weather", {})
    if wx.get("ok"):
        bits.append(f"Outside: {round(wx['temp'])}C, {wx['word']}.")
    t = st.get("today")
    if t:
        bits.append(f"Today: {t.get('sessions', 0)} of {st.get('goal', 4)} focus sessions done, "
                    f"{bb.hm(t.get('desk', 0))} at the desk.")
    tm = st.get("timer", {})
    if tm.get("len"):
        bits.append(f"A timer has {tm.get('left', 0) // 60} minutes left.")
    return ask((GREET if not AWAY[0] else re.sub(r"; add a word[^.]*", "; say nothing about the weather or their day", GREET)) + "\n\n(What you know: " + " ".join(bits) + ")", 50)


SPEAKER = [None]


def tell(text, speaker):
    """Says something unasked; your first word stops it, as with any answer."""
    if not text or CUR[0].started.is_set():
        return
    TOLD[:] = [now(), text]
    render = Render(text, lambda: CUR[0].started.is_set())
    stop = threading.Event()

    def watch():
        while not stop.is_set():
            if CUR[0].started.is_set():
                stop.set()
            time.sleep(0.02)
    threading.Thread(target=watch, daemon=True).start()
    emit(type="state", state="speaking")
    emit(type="tell", text=text)
    speaker.play(render, stop)
    stop.set()
    if not CUR[0].started.is_set():
        emit(type="state", state="listening")


def greeter(speaker):
    """Says hello once, when its page first opens: the Winston moment. Stops the moment
    you start talking, says nothing if you already are, and only shows it when muted."""
    seen = None
    while True:                              # a page open for a second (it fades in; a reload reconnects)
        seen = (seen or now()) if PAGES[0] or AWAY[0] else None      # in a call: once it's there
        if seen and now() - seen > 1.0:
            break
        time.sleep(0.1)
    if CUR[0].started.is_set():
        return
    text = greeting()
    if not text or CUR[0].started.is_set():
        return
    say(f"hello: {text}")
    tell(text, speaker)


# ------------------------------------------------------------------ the voice

class Render:
    """One answer's audio, filled in as it arrives, readable while it grows. `text` is a
    string, or Pieces: then each sentence is rendered as soon as the model has written it."""

    def __init__(self, text, stale=lambda: False, on_text=None, pre=False):
        self.src, self.on_text, self.pre = text, on_text, pre
        if not hasattr(self, "cancel"):
            self.cancel, self.answer = threading.Event(), False
        self.text = text if isinstance(text, str) else ""
        self.chunks, self.done = [], threading.Event()
        self.marks = []           # (first sample, piece): which words were said by sample n
        self.first_at = None
        self.engine = CTRL["voice"]
        self.rate = OUT_RATE if self.engine == "caramel" else 24000
        threading.Thread(target=self.run, args=(stale,), daemon=True).start()

    def samples(self):
        return sum(len(c) for c in self.chunks)

    def said(self, n):
        """The words played by sample n, roughly: whole pieces, then a share of the next."""
        out = []
        for i, (start, piece) in enumerate(self.marks):
            end = self.marks[i + 1][0] if i + 1 < len(self.marks) else self.samples()
            if n >= end:
                out.append(piece)
                continue
            w = piece.split()
            k = int(len(w) * (n - start) / max(1, end - start)) if n > start else 0
            if k:
                out.append(" ".join(w[:k]))
            break
        return " ".join(out)

    def run(self, stale):
        try:
            for piece in ([self.src] if isinstance(self.src, str) else self.src):
                if stale():
                    break
                if not isinstance(self.src, str):
                    self.text = (self.text + " " + piece).strip()
                    if self.on_text:
                        self.on_text(self.text)
                self.marks.append((self.samples(), piece))
                self.one(piece, stale)
        except Exception as e:
            say(f"the voice failed: {e}")
        finally:
            self.done.set()

    def one(self, text, stale):
        ahead = None if self.pre else (PRE.pop(text, None) or ACK.get(text))
        if ahead is not None and ahead.engine == self.engine and not ahead.cancel.is_set():
            say(f"rendered ahead: {text[:40]}")
            rest = getattr(ahead, "rest", "")
            i = 0                          # its audio, as it comes if it isn't done yet
            while not stale():
                while i < len(ahead.chunks):
                    self.rate = ahead.rate
                    self.chunks.append(ahead.chunks[i])
                    i += 1
                    if self.first_at is None:
                        self.first_at = now()
                if ahead.done.is_set() and i >= len(ahead.chunks):
                    if rest:                   # made ahead: only its first piece
                        self.fresh(rest, stale)
                    return
                time.sleep(0.005)
            return
        self.fresh(text, stale)

    def fresh(self, text, stale):
        if self.engine == "caramel":
            body = {"text": text, "style": "normal", "voice": caramel_voice(),
                    "steps": bb.CONFIG["voice_steps"]}
        else:
            body = dict(kokoro_voice(), text=text)
        # math said as words: Kokoro read "$\frac{dy}{dx}$" as "dollar frac d y d x"
        # Caramel stumbles over digits, so it gets those as words too (saying.py)
        body["text"] = bb.saying.words(ms.speakable(text)) if self.engine == "caramel" else ms.speakable(text)
        req = urllib.request.Request(ENGINES[self.engine][0].base + "/stream",
                                     json.dumps(body).encode(), {"Content-Type": "application/json"})
        t = now()
        engine = ENGINES[self.engine][0]
        try:
            self.stream(req, stale, t, STUCK if self.engine == "lewis" and FAST[0] else 60)
        except OSError as e:
            # On the card a sentence takes 0.2-1 s. Longer: the card is over-full, and neither
            # this nor Gemma moves again until something lets go of it (23 s, till you quit).
            # Not a timeout, and nobody there: he only went home.
            late = isinstance(getattr(e, "reason", e), TimeoutError)
            if self.engine != "lewis" or stale() or not rescue(engine, not late and not engine.alive()):
                raise
            if self.first_at is None:              # half said, it isn't said again
                self.stream(req, stale, now(), 60)

    def stream(self, req, stale, t, patience):
        with urllib.request.urlopen(req, timeout=patience) as r:
            self.rate = int(r.headers.get("X-Rate", self.rate))
            while not stale():
                b = r.read1(9600)
                if not b:
                    break
                if self.first_at is None:
                    self.first_at = now()
                    say(f"first sound rendered in {self.first_at - t:.2f} s ({self.engine})")
                self.chunks.append(np.frombuffer(b, "<i2").astype(np.float32) / 32768)

    def seconds(self):
        return sum(len(c) for c in self.chunks) / self.rate


STUCK = 5.0             # Lewis on the card, silent for this long: stuck
RESCUE = threading.Lock()


def rescue(stuck, gone=False):
    """Lewis off the graphics card and onto the processor, for the rest of this talk. True
    when he's there. Several lines can find him stuck at once: the first moves him.
    gone: he only went home (his server ends after voice_ttl_s of silence): back where he was."""
    with RESCUE:
        if ENGINES["lewis"][0] is not stuck:
            return True
        say("Lewis had gone to sleep: waking him" if gone else "Lewis is stuck: the graphics card is full. Moving him to the processor")
        port = bb.CONFIG["kokoro_port"]
        if gone:
            pass
        elif stuck.native:
            stuck.proc.kill()
        else:                                      # stuck, he doesn't hear /quit
            subprocess.run(bb.wsl_bash(f"pkill -9 -f '[k]okoro_server.py.*--port {port}'"), timeout=20,
                           stdin=subprocess.DEVNULL, capture_output=True, creationflags=bb.NO_WINDOW)
        for _ in range(40):
            if not stuck.alive():
                break
            time.sleep(0.1)
        if not gone:
            bb.CONFIG.update(kokoro_device="cpu", kokoro_in_wsl=not engine.kokoro())      # only in here
        v = bb.KokoroVoice()
        v.start()
        for _ in range(200):                       # wait_ready looks once a second
            if v.alive():
                break
            time.sleep(0.1)
        else:
            say("Lewis didn't come back")
            return False
        FAST[0] = FAST[0] and gone
        ENGINES["lewis"] = (v, True)
        say("Lewis is back" + ("" if gone else ", on the processor"))
        return True


PRE = {}      # text: Render, made ahead of time (Lewis only)

# Said straight away when you ask for something long, rendered once at start: the answer's
# first sentence takes Kokoro ~0.75 s on the CPU, and a butler acknowledges first.
ACKS_OF = {"winston": ["Certainly.", "Right away.", "Of course.", "With pleasure."],
           "unhinged": ["Hell yeah.", "Oh, for fuck's sake. Fine.", "Alright, alright.", "Shit, okay."]}
YOUR_ACKS = ["Sure.", "Okay.", "Alright.", "Got it."]
ACKS = list(ACKS_OF["winston"])
ACK = {}      # text: finished Render
ACK_LEAD = re.compile(r"^(certainly|of course|right away|with pleasure|absolutely|very well|gladly|indeed|"
                      r"hell yeah|alright|okay|ok|fine|shit|fuck)\b[^.!?]*[.!?]\s*", re.I)


def render_acks():
    for a in ACKS:
        r = Render(a, pre=True)
        r.done.wait()
        if r.chunks:
            ACK[a] = r


def with_ack(src):
    """The answer's sentences after an acknowledgement; its own "Certainly, sir." dropped."""
    ready = [a for a in ACKS if a in ACK and ACK[a].engine == CTRL["voice"]]
    if not ready:
        yield from src
        return
    ACKS.append(ACKS.pop(ACKS.index(ready[0])))       # another one next time
    yield ready[0]
    first = True
    for s in src:
        if first:
            first, s = False, ACK_LEAD.sub("", s).strip()
            if not s:
                continue
        yield s


def sentences(text):
    return [x for x in re.split(r"(?<=[.!?\u2026])\s+", text.strip()) if x]


def prerender(text, answer=False):
    """Renders a line Lewis will probably need (the end of your sentence once it's sure
    of it; the first sentence of its answer once you seem done), so it plays at once;
    Render.one picks it up. Lewis only: Caramel rendering ahead crowded the card. One at
    a time and only those: Kokoro takes one request at a time, and rendering every guess
    queued them in front of the real answer (6.7 s once)."""
    if CTRL["voice"] != "lewis" or not text or NO_PRE[0] or text in PRE:
        return
    if answer:
        # The two newest guesses' answers, no more: older ones' connections are dropped and
        # Kokoro stops at its next piece. Left to finish, a wrong guess's long sentence held
        # the right answer up 2.1 s; only the newest, a misheard "...on pe-" -> "peco?" left
        # the right "...on pizza?" to be made after the turn (1.55 s).
        live = [x for x in PRE.values() if x.answer and not x.done.is_set() and not x.cancel.is_set()]
        for x in live[:-1]:
            x.cancel.set()
    if sum(not x.done.is_set() and not x.cancel.is_set() for x in PRE.values()) > (2 if answer else 0):
        return                        # an answer may wait behind one other, no more
    say(f"  rendering ahead: {text}")
    x = Render.__new__(Render)
    x.cancel, x.answer = threading.Event(), answer
    # An answer's sentence: only Kokoro's first piece, the rest once it's really wanted.
    # Cancelled, Kokoro still finishes the piece it's on: a wrong guess's "designed to
    # assist with a considerable array of intellectual pursuits." held the right one 1.7 s.
    # On the graphics card the whole sentence: it takes ~0.15 s, and in one piece it keeps
    # one tone.
    head, x.rest = first_piece(text) if answer and not FAST[0] else (text, "")
    x.__init__(head, stale=x.cancel.is_set, pre=True)
    PRE[text] = x
    while len(PRE) > 12:
        PRE.pop(next(iter(PRE)))


NO_PRE = [False]

BREAKS = {"and", "but", "so", "because", "with", "while", "which", "that", "if", "when", "or", "to"}


def first_piece(text):
    """The voice server's first piece of a sentence (voice/kokoro_server.py pieces(), kept
    in step by hand: it can't be imported without loading Kokoro), and the rest."""
    if ms.MATH.search(text):
        return text, ""                        # not cut inside a formula
    words = text.split()
    cut = len(words)
    for m in re.finditer(r",\s+", text):          # a clause of 4+ words
        n = len(text[:m.start() + 1].split())
        if n >= 4:
            cut = n
            break
    if cut > 6:
        cut = next((i for i in range(3, 6) if words[i].lower() in BREAKS), 4)
    return " ".join(words[:cut]), " ".join(words[cut:])


def start_engine(name):
    v = bb.Voice() if name == "caramel" else bb.KokoroVoice()
    ours = not v.alive()
    v.start()
    ok = v.wait_ready(180)
    if ok:
        ENGINES[name] = (v, ours)
        if name == "lewis":
            try:
                with urllib.request.urlopen(v.base + "/health", timeout=2) as r:
                    FAST[0] = b"cuda" in r.read()
            except OSError:
                FAST[0] = False
            say(f"Lewis runs on the {'graphics card' if FAST[0] else 'CPU'}")
    return ok


FAST = [False]      # Kokoro on the graphics card: a sentence in ~0.1-0.2 s, not 0.4-0.8


LLM = ["e4b"]       # the model it started with: Lewis's. Caramel brings E2B instead.


def swap_llm(name):
    """Restarts llama-server with another model (the memory goes over as the prompt).
    Its old process ends first: E4B, Whisper and Caramel don't fit on the card together."""
    if RUNNING["llama"] is None:
        return False                          # someone else's llama-server: not ours to stop
    old = RUNNING["llama"]
    old.terminate()
    try:
        old.wait(15)
    except subprocess.TimeoutExpired:
        old.kill()
    for _ in range(40):                       # the port free again, or start_llama finds the old one
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=0.5)
            time.sleep(0.25)
        except Exception:
            break
    return True


def model_for(voice, who):
    """Unhinged is the uncensored E2B with either voice (it fits beside Caramel); Winston is
    the model it started with, but E2B with Caramel."""
    if who == "unhinged":
        return "e2b-u"
    base = LLM[0]
    if base == "e2b-u":
        base = "e4b" if MODELS["e4b"][0].exists() else "e2b"
    return "e2b" if voice == "caramel" and base == "e4b" else base


def switch_step(what, before=0.0, secs=0.0, total=0.0):
    """What a switch is doing now, and about how far it is: the page draws a ring from it."""
    CTRL["step"] = {"what": what, "before": round(before, 1), "secs": secs, "total": round(total, 1)} if what else None
    emit(type="control", **CTRL)


# How long each part of a switch takes, for the ring. A first guess, until this PC has timed its own.
SWAP_S = {"clear": 1.0, "caramel": 14.0, "lewis": 7.0, "e2b": 5.0, "e2b-u": 5.0, "e4b": 10.0}
TIMES_FILE = HERE / "live_times.json"        # the last few real times of each part, on this PC


def swap_times():
    """{part: its last few seconds}; anything odd in the file is left out."""
    try:
        d = json.loads(TIMES_FILE.read_text(encoding="utf-8"))
        d = {k: [float(x) for x in d[k] if 0 <= float(x) < 600][-5:] for k in SWAP_S if k in d}
        return {k: v for k, v in d.items() if v}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def swap_guess(part, times):
    """Seconds a part will take: the middle of its last times here (one slow start doesn't
    count for much). Never timed: the first guess, as much slower or faster as this PC was
    with the parts it did time."""
    if part in times:
        return float(np.median(times[part]))
    known = [k for k in times if k != "clear"]
    pace = sum(np.median(times[k]) for k in known) / sum(SWAP_S[k] for k in known) if known else 1.0
    return SWAP_S[part] * float(min(8.0, max(0.2, pace)))


def swap_timed(took):
    """Remembers what a finished switch took, part by part."""
    if not LIVE[0]:
        return
    times = swap_times()
    for part, secs in took.items():
        times[part] = (times.get(part, []) + [round(secs, 1)])[-5:]
    try:
        tmp = TIMES_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(times), encoding="utf-8")
        tmp.replace(TIMES_FILE)
    except OSError as e:
        say(f"couldn't keep the times: {e}")


def switch_voice(name=None, who=None):
    """From the page: a voice, or who it is. Lewis goes with E4B (the brighter one), Caramel
    with E2B: Caramel's 3.9 GB don't fit beside E4B and Whisper. Unhinged brings the
    uncensored E2B. A new model restarts llama-server (~10-20 s; it doesn't hear you
    meanwhile). The voice left is stopped if we started it."""
    name = name or CTRL["voice"]
    who = who or CTRL["who"]
    if (name == CTRL["voice"] and who == CTRL["who"]) or CTRL["switching"]:
        return
    CTRL["switching"] = name if name != CTRL["voice"] else who
    want = model_for(name, who)
    swap = MODEL_NAME[want] != CTRL["model"]
    times, took = swap_times(), {}
    voice_s = 0.0 if name in ENGINES and ENGINES[name][0].alive() else swap_guess(name, times)
    model_s = swap_guess(want, times) if swap else 0.0
    clear_s = swap_guess("clear", times) if voice_s or model_s else 0.5
    total = clear_s + voice_s + model_s
    says = "Caramel" if name == "caramel" else "Kokoro"
    switch_step("one moment", 0, clear_s, total)
    t = now()
    try:
        old = CTRL["voice"]
        if who != CTRL["who"]:
            CTRL["who"] = who
            CTRL["kokoro_name"] = kokoro_name(who)
            ACKS[:] = ACKS_OF.get(who, YOUR_ACKS)
            ACK.clear()                          # the old ones are in the old voice and words
            if not swap:
                PREFIX[:] = turn_prefix()        # the system prompt changed
        if swap:
            if not swap_llm(want):
                say("can't change the model: llama-server isn't ours")
                return
        # The card cleared before the new voice loads, with or without a new model: Kokoro on the
        # card beside Caramel left 240 MB of 6 GB, and an overfull card crawls (2026-12-22).
        if old != name and ENGINES.get(old, (None, False))[1]:
            ENGINES.pop(old)[0].stop()
        if (swap or old != name) and DRAWER and DRAWER[0].lock.acquire(False):     # not in the middle of a picture
            try:
                DRAWER[0].stop_sd()               # it keeps 165 MB for minutes; back in a second or two
            finally:
                DRAWER[0].lock.release()
        if voice_s or model_s:
            took["clear"] = now() - t
        if name not in ENGINES or not ENGINES[name][0].alive():
            switch_step(f"loading {says}, the voice", clear_s, voice_s, total)
            at = now()
            if start_engine(name):
                took[name] = now() - at
            else:
                say(f"{name} didn't start")
                name = old if old in ENGINES or start_engine(old) else name
        if swap:
            switch_step(f"loading {MODEL_NAME[want]}", clear_s + voice_s, model_s, total)
            at = now()
            RUNNING["llama"] = start_llama(want)
            CTRL["model"] = MODEL_NAME[want]
            PREFIX[:] = turn_prefix()
            ask("Say hi.", 4)                                # its first answer isn't the slow one
            took[want] = now() - at
        CTRL["voice"] = name
        swap_timed(took)
        say(f"voice: {name}, who: {CTRL['who']}, model: {CTRL['model']} ({now() - t:.1f} s)")
        if old != name and old in ENGINES and ENGINES[old][1]:
            ENGINES.pop(old)[0].stop()
        if name == "lewis" and not ACK:
            threading.Thread(target=render_acks, daemon=True).start()
    except (Exception, SystemExit) as e:              # start_llama gives up with SystemExit
        say(f"switching to {name} failed: {e}")
        if CTRL["voice"] not in ENGINES:              # it had made room already: back again
            try:
                start_engine(CTRL["voice"])
            except Exception as e:
                say(f"{CTRL['voice']} didn't come back: {e}")
    finally:
        CTRL["switching"] = ""
        switch_step("")


OUT = {"levels": [], "k": 0.5}    # what the speaker played lately (time, rms), the echo ratio


def out_level(back=0.3):
    """The loudest the speaker was over the last `back` seconds: what the mic may be
    hearing of it now (speaker-to-mic delay included)."""
    t = now()
    return max((v for at, v in OUT["levels"] if t - at < back), default=0.0)


class Speaker:
    """Plays a Render as it grows (callback stream) until it ends or `stop` is set;
    offline it just keeps the samples."""

    def __init__(self, offline):
        self.offline = offline
        self.played = []

    def play(self, render, stop=None):
        if self.offline:
            render.done.wait()
            self.played += render.chunks
            self.rate = render.rate
            self.played_n = render.samples()
            return True
        if CTRL["mute"]:                      # muted: the words on the page, no sound
            while not render.done.wait(0.05):
                if stop is not None and stop.is_set():
                    break
            self.played_n = render.samples()
            return not (stop is not None and stop.is_set())
        import sounddevice as sd
        pos = [0, 0]           # chunk, offset
        end = threading.Event()

        def cb(out, frames, t, status):
            if stop is not None and stop.is_set():
                out[:] = 0
                raise sd.CallbackStop
            got = 0
            while got < frames:
                if pos[0] >= len(render.chunks):
                    if render.done.is_set():
                        out[got:] = 0
                        raise sd.CallbackStop
                    out[got:] = 0      # not here yet: a gap rather than a stall
                    break
                c = render.chunks[pos[0]][pos[1]:]
                n = min(frames - got, len(c))
                out[got:got + n, 0] = c[:n]
                got += n
                pos[1] += n
                if pos[1] >= len(render.chunks[pos[0]]):
                    pos[0], pos[1] = pos[0] + 1, 0
            progress(got)
            v = float(np.sqrt(np.mean(out[:, 0] ** 2)))
            OUT["levels"] = [x for x in OUT["levels"] if now() - x[0] < 1.0] + [(now(), v)]
            b = bands(np.abs(np.fft.rfft(out[:, 0] * np.hanning(frames))) ** 2, render.rate) if v > 1e-4 else None
            emit(type="out", v=v, b=b)

        cnt = [0, 0.0]          # samples played, when the page last heard how far it got

        def progress(got):
            # the words said so far, ~8 times a second: the page lights them up
            cnt[0] += got
            if now() - cnt[1] > 0.12:
                cnt[1] = now()
                emit(type="spoken", n=len(render.said(cnt[0]).split()))

        dev = bb.output_device(bb.CONFIG["speaker"])
        while not render.chunks and not render.done.is_set():
            if stop is not None and stop.is_set():
                self.played_n = 0
                return False                  # you spoke before it had a sound: it isn't waited for
            time.sleep(0.005)                 # the rate comes with the first bytes
        with sd.OutputStream(samplerate=render.rate, channels=1, dtype="float32", device=dev,
                             callback=cb, blocksize=1024, finished_callback=end.set):
            end.wait()
        self.played_n = sum(len(c) for c in render.chunks[:pos[0]]) + pos[1]
        emit(type="spoken", n=len(render.said(self.played_n).split()))   # the last words too
        return not (stop is not None and stop.is_set())


class Phone(Speaker):
    """The speaker and the mic of a Discord call: both over the brain's connection (call.py)."""

    def __init__(self, port, heard):
        super().__init__(offline=False)
        import socket
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.sock.settimeout(None)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.sendall(call.pack(b"T", TOKEN.encode()))
        self.lock, self.one, self.back = threading.Lock(), threading.Lock(), queue.Queue()
        threading.Thread(target=self.listen, args=(heard,), daemon=True).start()

    def listen(self, heard):
        for kind, d in call.frames(self.sock):
            if kind == b"A":
                heard(np.frombuffer(d, "<i2").astype(np.float32) / 32768)
            elif kind == b"R":
                self.back.put(d.decode())
            elif kind == b"H":
                SOUNDS[:] = json.loads(d).get("sounds", [])
            elif kind == b"M":
                threading.Thread(target=self.told, args=(d.decode(),), daemon=True).start()
        say("the call is over")
        shutdown()

    def told(self, text):
        """A timer that's up: said once nobody's talking."""
        end = now() + 25
        while (CUR[0] is None or CUR[0].started.is_set() or self.talking) and now() < end:
            time.sleep(0.2)
        tell(text, self)

    talking = False

    def send(self, kind, data=b""):
        with self.lock:
            self.sock.sendall(call.pack(kind, data if isinstance(data, bytes) else data.encode()[:4000]))

    def want(self, kind, text):
        """Something only the brain can do, and how it went."""
        with self.one:
            while not self.back.empty():
                self.back.get()
            try:
                self.send(kind, text)
                return self.back.get(timeout=8)
            except (OSError, queue.Empty):
                return "error: no answer from the brain"

    def play(self, render, stop=None):
        """20 ms at a time, at the speed it's heard, so it knows how far it got when you cut in.
        Nothing goes into OUT: Discord takes its own echo out, so you needn't be louder than it."""
        if CTRL["mute"]:
            return super().play(render, stop)
        self.talking = True
        try:
            return self.speak(render, stop)
        finally:
            self.talking = False

    def speak(self, render, stop):
        while not render.chunks and not render.done.is_set():
            if stop is not None and stop.is_set():
                self.played_n = 0
                return False
            time.sleep(0.005)
        step, up = render.rate // 50, 48000 // render.rate
        buf, i, sent, at, told = np.zeros(0, np.float32), 0, 0, now(), 0.0
        last, whole = 0.0, True
        while True:
            if stop is not None and stop.is_set():
                whole = False
                self.send(b"F")
                break
            while len(buf) < step and i < len(render.chunks):
                buf, i = np.concatenate([buf, render.chunks[i]]), i + 1
            ended = render.done.is_set() and i >= len(render.chunks)
            if len(buf) < step and not ended:
                time.sleep(0.005)             # not here yet: a gap, and the clock starts again
                at = max(at, now())
                continue
            if not len(buf):
                break
            a, buf = buf[:step], buf[step:]
            sent += len(a)
            a = np.concatenate([a, np.zeros(step - len(a), np.float32)])
            x = np.interp(np.arange(1, step * up + 1) / up, np.arange(step + 1), np.concatenate([[last], a])) if up > 1 else a
            last = float(a[-1])
            self.send(b"A", (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
            v = float(np.sqrt(np.mean(a ** 2)))
            emit(type="out", v=v, b=None)
            if now() - told > 0.12:
                told = now()
                emit(type="spoken", n=len(render.said(sent).split()))
            at += 0.02
            time.sleep(max(0.0, at - now() - 0.06))        # 60 ms ahead: the line may hiccup
        self.played_n = sent
        emit(type="spoken", n=len(render.said(sent).split()))
        return whole


# ------------------------------------------------------------------ the ears

WHISPER = []
STT = ["base.en"]      # --stt; "parakeet" where Set up has brought it (main)
PAUSE = 0.35          # silence before it finishes your sentence for you


class Ears:
    """Collects the audio, finds where speech starts and stops, and keeps a live
    transcript going (Parakeet or Whisper over everything said so far, over and over)."""

    def __init__(self, hang, hang_done=0.3):
        sys.modules.setdefault("av", types.ModuleType("av"))
        if WHISPER:
            self.whisper = WHISPER[0]
            self.hang, self.hang_done = hang, hang_done
            self.reset()
            return
        # On the graphics card base.en takes 0.06 s a pass (0.76 s on the CPU), but beside
        # Caramel (3.9 GB) and Gemma the 6 GB card overflows: Whisper and Gemma running
        # at once then stalled for 30 s to forever. Without Caramel both ran in ~0.1 s.
        # Retested with Whisper int8 and a 2048 context: no stall with any model (Whisper
        # 0.11-0.17 s a pass beside Caramel). --stt-cpu for tiny.en on the CPU if it stalls.
        # Parakeet needs none of the card and hears better: on 12 lines in one voice, 4 of 147
        # words wrong against base.en's 12.
        self.whisper = None
        if STT[0] == "parakeet":
            try:
                bb.hearing.PARAKEET.start()
                self.whisper = bb.hearing.PARAKEET
            except OSError:
                pass
        if self.whisper is None:
            self.whisper = self.load_whisper()
        WHISPER.append(self.whisper)
        self.hang, self.hang_done = hang, hang_done
        self.reset()

    def load_whisper(self):
        if STT[0] == "parakeet":
            say("Parakeet isn't working (brain/ears.log): Whisper hears")
            STT[0] = "base.en"
        gpu = "--stt-cpu" not in sys.argv and not bb.mac.MAC
        return bb.whisper(STT[0] if gpu else "tiny.en", device="cuda" if gpu else "cpu",
                          compute_type="int8_float16" if gpu else "int8", cpu_threads=bb.mac.cores() if bb.mac.MAC else 8)

    def reset(self):
        self.audio = np.zeros(0, np.float32)
        self.t0 = None
        self.extra = 0.0          # more time to end your turn (a prediction is on its way)
        self.lock = threading.Lock()
        self.floor = None
        self.start = self.last_voice = None     # in samples
        self.recent = []                         # voice / not, the last 10 frames
        self.ended = threading.Event()
        self.paused = threading.Event()          # PAUSE s of silence since you last spoke
        self.started = threading.Event()
        self.heard, self.heard_upto = "", 0
        self.finished = ""       # a transcript the model thinks is a whole sentence
        self.changed = threading.Condition()
        self.typed, self.typed_at = "", None     # a turn typed on the page (type_in)

    def feed(self, a):
        if self.typed:
            return                 # a typed turn: nothing heard counts (it isn't "talking")
        if self.t0 is None:
            self.t0 = now() - len(a) / RATE        # when this turn's sample 0 was heard
        with self.lock:
            n0 = len(self.audio)
            self.audio = np.concatenate([self.audio, a])
        for i in range(n0 - n0 % FRAME, len(self.audio) - FRAME + 1, FRAME):
            f = self.audio[i:i + FRAME]
            rms = float(np.sqrt(np.mean(f ** 2))) + 1e-6
            self.floor = rms if self.floor is None else min(rms, self.floor * 1.002)
            # A mouse or key click is loud for 5-20 ms with much of it above 4 kHz; a voice
            # keeps most of its energy in 80-4000 Hz (a man's voice a lot below 250 Hz: a
            # 250 Hz floor lost most of the speech) and lasts. Speech starts after 6 voiced
            # frames of the last 10 (120 of 200 ms) and goes on while 2 of the last 3 are.
            spec = np.abs(np.fft.rfft(f * np.hanning(len(f)))) ** 2
            band = spec[int(80 * len(f) / RATE):int(4000 * len(f) / RATE)].sum() / (spec.sum() + 1e-12)
            # While Caramel plays, the mic hears it too: speech has to be louder than its
            # echo. The echo ratio (mic level / speaker level) is learnt as it plays:
            # quick to fall, slow to rise, so you talking over it doesn't teach it.
            spk = out_level()
            if spk > 0.01:
                ratio = rms / spk
                OUT["k"] = 0.9 * OUT["k"] + 0.1 * ratio if ratio < OUT["k"] else 0.995 * OUT["k"] + 0.005 * ratio
            thr = max(self.floor * 4, 0.004, 3.0 * OUT["k"] * spk)
            self.recent = (self.recent + [rms > thr and band > 0.5])[-10:]
            if i % (FRAME * 2) == 0:
                emit(type="level", v=rms, b=bands(spec, RATE))
            if sum(self.recent) >= 6 or (self.start is not None and sum(self.recent[-3:]) >= 2):
                if self.start is None:
                    self.start = max(0, i - RATE // 5)
                    SEEN[0] = now()
                    say("you started talking")
                    emit(type="state", state="talking")
                    self.started.set()
                self.last_voice = i + FRAME
                self.paused.clear()
            # Your turn ends after a pause: a short one when the model reads what you've said
            # as a finished sentence, a longer one when it expects more.
            elif (self.start is not None and not self.paused.is_set() and i - self.last_voice > PAUSE * RATE
                  and not self.ended.is_set()):
                self.paused.set()
            if (self.start is not None and not self.ended.is_set() and self.last_voice and i - self.last_voice >
                  (self.hang_done if self.finished and self.finished == self.heard else self.hang + self.extra) * RATE):
                self.ended.set()
                with self.changed:
                    self.changed.notify_all()

    def transcribe(self, upto):
        with self.lock:
            a = self.audio[self.start:upto].copy()
        if len(a) < RATE // 4:
            return ""
        top = float(np.percentile(np.abs(a), 99.9))
        if top > 1e-4:
            a = np.clip(a * min(0.5 / top, 40.0), -1, 1)
        if self.whisper is bb.hearing.PARAKEET:
            try:
                return bb.hearing.right(self.whisper.hear(a))
            except OSError:                       # it broke in the middle of a talk
                if WHISPER[0] is self.whisper:
                    WHISPER[0] = self.load_whisper()
                self.whisper = WHISPER[0]
        # One decode, of at most ~8 tokens a second of audio. A half-said count ("Can you
        # write five, six...") made Whisper loop; its default then decodes again at five
        # higher temperatures: one pass took 2.3 s and the final one 1.9 s.
        segs, _ = self.whisper.transcribe(a, language="en", beam_size=1, vad_filter=False,
                                          condition_on_previous_text=False, without_timestamps=True,
                                          temperature=0.0, max_new_tokens=min(400, int(len(a) / RATE * 8) + 12))
        return bb.hearing.right(" ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.6).strip())

    def follow(self):
        """The live transcript: a new pass as soon as the last one is done."""
        while not self.ended.is_set():
            if self.start is None or len(self.audio) - self.heard_upto < RATE // 5:
                time.sleep(0.03)
                continue
            upto = len(self.audio)
            if self.paused.is_set():
                # only up to your last word: after it the mic may be hearing Caramel
                upto = min(upto, self.last_voice + RATE // 4)
                if upto <= self.heard_upto:
                    time.sleep(0.03)
                    continue
            t = time.monotonic()
            text = self.transcribe(upto)
            took = time.monotonic() - t
            if os.environ.get("EARS_LOG"):
                say(f"    pass {took:.2f} s, {(upto - self.start) / RATE:.1f} s of sound: {text}")
            if self.ended.is_set():
                break
            if text and text != self.heard:
                self.heard, self.heard_upto = text, upto
                say(f"heard ({took:.2f} s pass): {text}")
                emit(type="heard", text=text)
                with self.changed:
                    self.changed.notify_all()
            else:
                self.heard_upto = upto


# ------------------------------------------------------------------ guessing

class Guesser:
    """On every new live transcript: ask the model how the sentence ends and what it
    answers, then start rendering that answer. A newer transcript drops the old guess."""

    def __init__(self, ears):
        self.ears = ears
        self.gen = 0
        self.best = None            # dict(based_on, q, pieces): the latest guess with an answer
        self.all = []               # every one this turn: a misheard later partial ("a spy")
                                    # mustn't throw away the right earlier one ("a spider")
        self.lock = threading.Lock()
        self.wants = []             # every guess worth an answer, oldest first

    want = None              # (gen, heard, q, you sounded finished): the newest guess worth an answer

    def answers(self):
        """Writes answers to plausible guesses, beside the guessing (llama-server's second
        slot), the newest next, each streamed so its first sentence is voiced as soon as
        it's written; the turn takes over the stream for what you said. A short one in
        progress is finished, not dropped for a newer guess: a misheard "Pineapple on
        Pete's?" once stopped the right "...pineapple on pizza?". A long one is stopped:
        it would hold the slot for seconds."""
        done, running = set(), [0]

        def one(gen, heard, q, fin):
            try:
                self.ahead(gen, heard, q, fin)
            finally:
                running[0] -= 1

        while not self.ears.ended.is_set():
            if not self.want_ev.wait(0.1):
                continue
            # Two at a time (llama-server's 2nd and 3rd slots): one at a time, a wrong
            # "Tell me a story." held up the right "Tell me a joke about cats." to the end.
            while running[0] >= 2 and not self.ears.ended.is_set():
                time.sleep(0.02)
            self.want_ev.clear()
            gen, heard, q, fin = self.want       # the newest, after any wait
            if q in done or self.ears.ended.is_set():
                continue
            done.add(q)
            running[0] += 1
            threading.Thread(target=one, args=(gen, heard, q, fin), daemon=True).start()

    def ahead(self, gen, heard, q, fin):
        long, t = wants_long(q), now()
        mine = {"gen": gen, "based_on": heard, "q": q}
        # Before the turn takes it, it stops once it's not one of the two newest guesses,
        # unless you sounded finished (and it's short): answers to early guesses ("Can you
        # set air" -> "conditioning?") took 1.8 s and slowed the guesses to 0.56 s. Not just
        # the newest: a misheard "pineapple on pe-" -> "peco?" stopped the right "...on
        # pizza?". Any not taken stops at the end of the turn (turn() swaps this test).
        keep = fin and not long
        n = len(norm(heard).split())
        # ...but not once you've said two words more: you didn't stop there. "Can you set
        # A? Time..." sounded finished, and its answer held a slot for 1.7 s while the one
        # for "...a timer for 25 minutes?" waited until after you'd stopped (2.3 s).
        moved_on = lambda: len(norm(self.ears.heard).split()) >= n + 2
        # In the list before it plans: a turn ending meanwhile waits for this plan rather
        # than making its own beside it (two plans at once took 0.8 s, not 0.25).
        mine.update(pieces=None, planned=threading.Event())
        with self.lock:
            self.all.append(mine)
        try:
            mine["calls"] = calls = plan(q)
            if calls:
                say(f"  planned for \"{q}\": {calls}")
            if moved_on():
                return
            p = Pieces(q, moved_on if keep else (lambda: q not in self.wants[-2:] or moved_on()), note_for(calls, q))
            mine["pieces"] = p
        finally:
            mine["planned"].set()
        with self.lock:
            self.best = mine
        say(f"  answering ahead{' (long)' if long else ''}: \"{q}\"")
        while not p.done.is_set() and not p.stopped:
            if p.first and not mine.get("shown") and not self.ears.ended.is_set() and self.want[2] == q:
                mine["shown"] = True          # the page shows it under your words: ready before you finish
                emit(type="ahead", q=q, text=p.first, fin=fin)
            if p.first and not mine.get("pre") and not self.ears.ended.is_set() and q in self.wants[-2:]:
                # its first words, ready to play, for the two newest guesses only (the answer
                # to a misheard "What are you?" once held Kokoro up while the right one waited)
                mine["pre"] = True
                prerender(p.first, answer=True)
            if self.ears.ended.is_set():
                break                     # the turn has taken it, or stopped it
            time.sleep(0.02)
        if p.done.is_set() and not p.stopped:
            say(f"  answer ready for \"{q}\" ({now() - t:.2f} s): {p.text}")

    def run(self):
        self.want_ev = threading.Event()
        threading.Thread(target=self.answers, daemon=True).start()
        seen = ""
        while not self.ears.ended.is_set():
            with self.ears.changed:
                # only wait if nothing came while it was guessing: a word heard then was
                # left for the 0.2 s timeout ("...about cats." guessed 0.2 s late)
                if self.ears.heard == seen:
                    self.ears.changed.wait(0.2)
            heard = self.ears.heard
            if heard == seen and self.fut and self.fut[0] == heard and not self.ears.ended.is_set():
                # nothing new to guess on: you paused, so show where your sentence could go.
                # Beside every guess these slowed the guesses from 0.22 s to 0.3-0.44 s.
                h, cont, top = self.fut
                self.fut = None
                items = futures(h, cont, top, lambda: self.ears.heard != h)
                if items and self.ears.heard == h:
                    emit(type="futures", heard=h, items=items)
                continue
            if heard == seen or self.ears.ended.is_set():
                continue
            seen = heard
            # One word isn't guessed on, but it has been seen: without that, this went round
            # without a pause until the second one, and slowed the pass that hears it to 0.5-1 s.
            if len(heard.split()) < 2:
                continue
            self.gen += 1
            # One at a time, in this thread: overlapping guesses, and rendering each one's
            # audio, had Whisper, Gemma and Caramel fighting over the 6 GB card (5.9 GB
            # used; one Whisper pass took 46 s instead of 0.06).
            self.guess(heard, self.gen)

    fut = None         # (heard, cont, top): the futures to show once you pause
    expect = None      # (what it had heard, what it predicted came next)
    pred = None        # the latest prediction

    def check(self, heard):
        """Was the predicted next word the one you said? Counted when the new
        transcript is the old one plus more words (Whisper sometimes rewrites)."""
        if not self.expect:
            return
        old, cont = self.expect
        o, h, c = norm(old).split(), norm(heard).split(), norm(cont).split()
        if c and len(h) > len(o) and h[:len(o)] == o:
            emit(type="check", ok=h[len(o)] == c[0], expected=c[0], actual=h[len(o)])

    def guess(self, heard, gen):
        """Gemma continues your words as raw text after its own "user turn" marker,
        not as a chat: asked as a chat, E2B echoed what it heard instead of guessing
        on. Its next tokens are the words you're most likely to say; when the most
        likely next token is the end of your turn (or a line break), you've finished."""
        t = now()
        # First one token: whether you're done is all in its odds, and that ends your
        # turn. Only if you're not, read on for the rest of your sentence (the prompt is
        # cached by then). Before, "...about cats." waited for all 8 tokens (0.4 s).
        cont, p_end, sure = continue_words(heard, 1)
        exact = drawn_as_said(heard)
        if exact:
            cont = ""
        elif p_end < 0.5:
            got = continue_words(heard, stop=lambda: self.ears.heard != heard)
            if got is None:
                say(f"  guess dropped after {now() - t:.2f} s: newer words")
                return
            cont, p_end, sure = got
        base = re.sub(r"[\s.,?!\u2026-]+$", "", heard)
        guess_q = heard if p_end >= 0.5 or exact else (base + cont if re.search(r"[?.!]$", cont) else None)
        self.pred = {"heard": heard, "cont": cont, "p_end": p_end, "q": None if exact and p_end < 0.5 else guess_q, "sure": sure}
        if p_end < 0.5 and guess_q and not exact and len(cont.split()) <= 8 and sure >= SURE[0] and self.ears.start is not None:
            prerender(cont.strip())           # the end of your sentence, in case you pause (not typed ones: never said)
        if p_end >= 0.5 and gen == self.gen:
            self.ears.finished = heard
        say(f"  predicted in {now() - t:.2f} s: {heard} \u2039{cont}\u203a  finished {p_end:.0%}, sure {sure:.0%}")
        emit(type="predict", heard=heard, cont=cont, p_end=p_end, top=[] if exact else LAST_TOP, sure=sure)
        self.fut = (heard, cont, list(LAST_TOP)) if p_end < 0.5 and LAST_TOP and not exact else None
        self.check(heard)
        self.expect = (heard, cont)
        # Only answers worth having: writing one takes E4B ~0.7 s, and meanwhile no new
        # guesses ("How many" -> "biscuits are in the box?", 1% sure, held them up 0.6 s).
        # A long answer streams anyway.
        # A long one only once you sound finished: it holds its slot for seconds.
        if guess_q is None or exact and len(heard.split()) < 3 or not (p_end >= 0.5 or exact or (sure >= SURE[0] and not wants_long(guess_q))):
            return
        self.want = (gen, heard, guess_q, p_end >= 0.5)
        if guess_q not in self.wants[-1:]:
            self.wants.append(guess_q)
        self.want_ev.set()


PREFIX = [None, set()]      # turn_prefix(), redone after each turn (the history changed)


def completion_stream(body, stop):
    """/completion streamed, gathered as one answer; None as soon as stop() (closing the
    connection stops llama-server too)."""
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/completion", json.dumps(dict(body, stream=True)).encode(),
                                 {"Content-Type": "application/json"})
    d = {"content": "", "completion_probabilities": []}
    with urllib.request.urlopen(req, timeout=30) as r:
        for line in r:
            if stop():
                return None
            line = line.strip()
            if not line.startswith(b"data: ") or line == b"data: [DONE]":
                continue
            ch = json.loads(line[6:])
            d["content"] += ch.get("content", "")
            d["completion_probabilities"] += ch.get("completion_probabilities") or []
            if ch.get("stop"):
                d["stop_type"] = ch.get("stop_type")
                break
    return d


def continue_words(heard, n=8, stop=None):
    prefix, ends = PREFIX
    # Whisper ends even half a sentence with "." or "?" ("Can you set A?"), which told the
    # model you were done; it then guessed nothing. Cut, and a "?" / "." next counts as
    # the end of your sentence instead.
    heard = re.sub(r"[\s.,?!\u2026-]+$", "", heard)
    # No stop string: stopping at "\n" also dropped the first token's probabilities, so
    # a finished sentence read as 0% finished. The text is cut at the line break here.
    # 8 tokens: only a whole ending ("...minutes?") is ever said or answered, and the long
    # ones were never sure enough anyway; each token is ~25 ms while Whisper shares the card.
    body = {"prompt": prefix + heard, "n_predict": n, "temperature": 0, "cache_prompt": True, "n_probs": 8}
    # Given a stop test, streamed and dropped once newer words come: with Kokoro on the
    # card too, a guess on old words ("How many legs does? A spider half.") took 0.69 s
    # and the turn's "finished" waited behind it (0.92 s of silence).
    d = completion_stream(body, stop) if stop else post("/completion", body)
    if d is None:
        return None
    probs = d.get("completion_probabilities") or []
    import math
    p_end, top = 0.0, []
    if probs:
        for x in probs[0]["top_logprobs"]:
            p = math.exp(x["logprob"])
            end = x["id"] in ends or x["token"].strip() in ("?", ".", "!")
            if end:
                p_end += p
            top.append({"tok": x["token"], "p": p, "end": end})
    if not probs and not d["content"].strip() and d.get("stop_type") == "eos":
        p_end = 1.0               # it ended your turn straight away
    # How sure it is of the whole ending, up to its "?" / ".": the chance of each word
    # multiplied. A pause got a wrong ending said out loud whenever the first word was
    # likely and the rest a guess; "timer for" -> "fifteen minutes" is a coin toss.
    lp, said = 0.0, ""
    for x in probs:
        tok = x.get("token", "")
        if "\n" in tok or "<" in tok:
            break
        lp += x.get("logprob", 0.0)
        said += tok
        if re.search(r"[?.!]\s*$", said):
            break
    LAST_TOP[:] = top[:5]
    return (d["content"].split("\n")[0].split("<")[0].rstrip(), min(1.0, p_end),
            math.exp(lp) if probs else 0.0)


LAST_TOP = []


def futures(heard, cont, top, stop=lambda: False):
    """Other ways your sentence could go: for the 2nd and 3rd likeliest next words, a few
    more words each (in the guesser's pauses). For
    the page: "timer for twenty minutes?" 62%, " reminder for tomorrow?" 21%..."""
    heard = re.sub(r"[\s.,?!\u2026-]+$", "", heard)
    out = []
    words = [t for t in top if not t["end"] and t["tok"].strip()]
    if words:
        out.append({"text": cont.strip(), "p": words[0]["p"]})
    for t in words[1:3]:
        if t["p"] < 0.04 or stop():
            break
        d = post("/completion", {"prompt": PREFIX[0] + heard + t["tok"], "n_predict": 4, "temperature": 0,
                                 "cache_prompt": True})
        more = d["content"].split("\n")[0].split("<")[0].rstrip()
        out.append({"text": (t["tok"] + more).strip(), "p": t["p"]})
    p_end = sum(t["p"] for t in top if t["end"])
    if p_end >= 0.04:
        out.append({"text": "", "p": p_end, "end": True})
    return out
SURE = [0.35]        # how sure of the ending before it says it for you (--sure)


# ------------------------------------------------------------------ one turn

CUR = [None]          # the Ears the mic feeds now
# Typing on the page (its chat bar): keystrokes are loud, short clicks, and a few in a
# row can pass for a syllable, so the mic is fed silence until 3 s after the last one.
HUSH = [0.0]
TYPE_LOCK = threading.Lock()


def type_in(text):
    """Your typed words as a turn: the Ears listening now end at once with them, as if
    you had just finished saying them. Setting `started` too stops an answer playing or
    a hello, exactly as talking over it does. The Ears of a turn that has just ended
    aren't swapped for the next ones until its words are read (a Whisper pass), so it
    waits for those rather than writing onto a finished turn."""
    with TYPE_LOCK:
        for _ in range(250):
            e = CUR[0]
            if e is not None and not e.ended.is_set():
                e.typed, e.typed_at = text, now()
                SEEN[0] = now()
                say(f"typed: {text}")
                emit(type="typed", text=text)
                e.started.set()
                e.ended.set()
                with e.changed:
                    e.changed.notify_all()
                return
            time.sleep(0.02)
        say(f"typed words dropped (no turn to take them): {text}")


def type_ahead(text):
    """What's in the chat bar so far, once you pause typing: the turn's guesser takes it
    as the live words, exactly as it takes Whisper's, so it guesses how you'll finish,
    plans (nothing runs on a guess) and writes the answer ahead. Newer text makes older
    guesses stale, as talking on does. Not while you're talking: the mic's words win.
    While an answer plays, the next turn's Ears keep it until that turn's guesser starts."""
    e = CUR[0]
    if e is None or e.ended.is_set() or e.typed or e.start is not None or text == e.heard:
        return
    e.heard = text
    with e.changed:
        e.changed.notify_all()


def turn(ears, speaker, guessing, finishing=True):
    """One exchange. While you talk it guesses; when you pause mid-sentence and it's
    sure how you'd go on, Caramel says the rest of your sentence (keep quiet and that
    becomes the question; carry on and it stops). Its answer can be talked over: the
    next turn is already listening while it speaks."""
    if DRAWER:
        DRAWER[0].idle_stop()        # its ~6.5 GB of RAM back after a few minutes without a picture
    guesser = Guesser(ears)
    threading.Thread(target=ears.follow, daemon=True).start()
    if guessing:
        threading.Thread(target=guesser.run, daemon=True).start()
    finished_for, filler = None, None       # what it said for you, and its player thread
    since = []                              # Memory as it was when you began, not while it waited for you
    while not ears.ended.wait(0.02):
        if not since and ears.started.is_set():
            since.append(memory.since(bb.CONFIG))
        pr = guesser.pred
        # Paused, but its prediction is for an older transcript: wait for the new one
        # (up to 0.5 s) before calling your turn over. "What is the capital of" ended
        # while "...of France?" was still being guessed.
        ears.extra = 0.5 if (finishing and guessing and ears.paused.is_set() and ears.heard
                             and (not pr or pr["heard"] != ears.heard)) else 0.0
        if (finishing and guessing and ears.paused.is_set() and pr and pr["heard"] == ears.heard
                and pr["p_end"] < 0.5 and pr["q"] and finished_for != ears.heard and len(pr["cont"].split()) <= 8
                and pr["sure"] >= SURE[0]):
            finished_for = ears.heard
            stop = threading.Event()
            r = Render(pr["cont"].strip())
            say(f"finishing your sentence ({len(r.chunks)} chunks ready): ...{pr['cont']} ({now() - (ears.t0 + ears.last_voice / RATE):.2f} s after your last word)")
            emit(type="finish", text=pr["cont"].strip())
            filler = (threading.Thread(target=speaker.play, args=(r, stop), daemon=True), stop, pr)
            filler[0].start()
        if filler and not ears.paused.is_set() and not filler[1].is_set():
            # You carried on talking: its ending was wrong, whether it's still saying it
            # or already done ("How many legs does" -> "you have.", then "a spider have?").
            filler[1].set()
            say("you carried on: stopped finishing your sentence")
            emit(type="barge")
    if not since:
        since.append(memory.since(bb.CONFIG))
    typed = ears.typed
    if typed and filler:
        filler[1].set()                       # finishing your sentence out loud: not wanted now
    # When your turn ended: your last word, or the moment you pressed Enter
    stopped_at = ears.typed_at if typed else ears.t0 + ears.last_voice / RATE
    t_end = now()
    say(f"you stopped ({t_end - stopped_at:.2f} s of silence)")
    emit(type="state", state="thinking")
    nxt = Ears(ears.hang, ears.hang_done)   # listens for you talking over the answer
    CUR[0] = nxt
    # What stops the answer: you talking over it, or Stop on the page (it once went on and
    # on about something it had misheard, with no way out but talking over it).
    CANCEL.clear()
    halt, over = threading.Event(), threading.Event()

    def watch():
        while not over.is_set():
            if nxt.started.is_set() or CANCEL.is_set():
                halt.set()
                return
            time.sleep(0.02)
    threading.Thread(target=watch, daemon=True).start()
    t = time.monotonic()
    # The live words do if they reach to within 0.15 s of your last voiced frame: a word
    # more would be longer. Turns end 0.34 s into your pause now, before the pass that
    # covers the pause, and redoing it cost 0.25 s ("...the Roman Empire?" both times).
    if typed:
        final = typed                         # your own words, exactly: nothing to transcribe
    elif ears.heard and ears.heard_upto >= ears.last_voice - int(0.15 * RATE):
        final = ears.heard
        say(f"final (from the last live pass, {(ears.last_voice - ears.heard_upto) / RATE:+.2f} s short): {final}")
    else:
        final = ears.transcribe(ears.last_voice)
        say(f"final ({time.monotonic() - t:.2f} s): {final}")
    accepted = bool(filler) and not filler[1].is_set() and not typed
    if accepted:
        final = filler[2]["q"]
        say(f"you let it finish: \"{final}\"")
    # A typed turn takes an answer written ahead only for the very sentence it guessed (or
    # that and a filler word or two), never one for the half you'd typed when it guessed:
    # you sent what you meant, not what it thought you'd go on to type. Otherwise it's
    # answered and planned afresh on your words.
    said = lambda x: ((same_words(final, x["q"]) or said_then_some(final, x["q"])) if typed else
                      (same_words(final, x["based_on"]) or same_words(final, x["q"]) or said_then_some(final, x["q"])))
    with guesser.lock:
        planning = [x for x in guesser.all if x["pieces"] is None and said(x)]
    for x in planning:                        # one for your words is still deciding what to do
        x["planned"].wait(1.5)
    g = guesser.best
    # Answers ahead are streams: one for what you said is taken over even half-written
    # (stopping it at the end of your turn once threw away the one it needed).
    with guesser.lock:
        match = [x for x in guesser.all if x["pieces"] is not None and said(x)
                 and not x["pieces"].stopped]          # a long one stopped half-written
        # the one taken (last): its first sentence written, the very words you said, the
        # one started first, in that order
        match.sort(key=lambda x: (x["pieces"].first is not None,
                                  same_words(final, x["based_on"]) or same_words(final, x["q"]), -x["pieces"].t0))
        for x in guesser.all:                 # answers ahead that won't be said: stopped
            if x["pieces"] is not None and not (match and x is match[-1]):
                x["pieces"].stale = lambda: True
    hit = bool(match)
    keep = match[-1]["pieces"].first if match else None
    for text, x in list(PRE.items()):         # what won't be said: Kokoro stops making it
        if text != keep and not x.done.is_set():
            x.cancel.set()
            PRE.pop(text, None)
    if match:
        g = match[-1]
    calls = g.get("calls", []) if hit else None
    if hit and calls and not (accepted or same_words(final, g["q"]) or said_then_some(final, g["q"])):
        # Its answer says it did what the guess asked for; you stopped before saying it all
        # ("Set a timer for" -> "...10 minutes?"). Decided again on your own words.
        again = plan(final)
        if again != calls:
            say(f"guess's plan {calls} isn't what you said ({again}): answered afresh")
            g["pieces"].stale = lambda: True
            hit, calls = False, again
    if hit and any(c[0] == "write_in" for c in calls or []):
        calls = plan(final) or calls                   # your exact words, not the guess's
    if hit:
        say(f"guess HIT (it guessed \"{g['q']}\" from \"{g['based_on']}\")")
        g["pieces"].stale = halt.is_set                # from now on, only talking over it (or Stop) stops it
        src = g["pieces"]
    else:
        if g:
            say(f"guess missed: \"{g['q']}\" (from \"{g['based_on']}\")")
        guesser.gen += 1
        if calls is None:
            calls = plan(final)
        src = Pieces(final, halt.is_set, note_for(calls, final))
    if calls:
        threading.Thread(target=carry_out, args=(calls,), daemon=True).start()
    if not AWAY[0] and (wants_drawing(final) and not any(c[0] in ("write_in", "be") for c in calls or []) or any(c[0] == "draw_picture" for c in calls or [])):
        BOARD_T[:] = [threading.Thread(target=whiteboard, args=(final, any(c[0] == "draw_picture" for c in calls or [])),
                                       daemon=True)]
        BOARD_T[0].start()
    if AWAY[0] and final:
        if shown(final) and (shown(final) != "picture" or AWAY_DRAW[0]):
            speaker.send(b"Q", call.graph_ask(final) or final)        # made as text, for the text channel
        elif call.sound_ask(final, SOUNDS):
            threading.Thread(target=speaker.want, args=(b"S", call.sound_ask(final, SOUNDS)), daemon=True).start()
    # asked for something long: "Certainly." at once, then the answer as it comes
    ack = wants_long(final) and not accepted
    render = Render(with_ack(src) if ack else src, halt.is_set,
                    lambda text: emit(type="answer_text", text=text))
    render.src_first = src
    if accepted:
        filler[0].join()                      # its finish first, then the answer
    decided = now()
    while not render.chunks and not render.done.is_set() and not halt.is_set():
        time.sleep(0.005)
    lag = now() - stopped_at
    # where the wait went, for the page: noticing you'd stopped, the words, the voice
    text_at = getattr(getattr(render, "src_first", render.src), "first_at", None) or decided
    phases = {"end": round(t_end - stopped_at, 2), "think": round(max(0.0, text_at - t_end), 2),
              "voice": round(max(0.0, now() - text_at), 2)}
    say(f"FIRST SOUND {lag:.2f} s after you stopped talking ({'guess' if hit else 'fresh answer'})")
    emit(type="state", state="speaking")
    emit(type="answer", text=render.text, lag=lag, hit=bool(hit), you=final, finished=bool(accepted), phases=phases)
    whole = speaker.play(render, halt)
    say(f"said: {render.text}")
    if whole and AWAY[0] and final and call.JOKE.search(final):       # a drummer for its jokes
        drums = next((n for n in SOUNDS if call.tight(n) == "badumtss"), None)
        if drums:
            threading.Thread(target=speaker.want, args=(b"S", drums), daemon=True).start()
    if not whole and CANCEL.is_set() and not nxt.started.is_set():
        say("stopped from the page")
        emit(type="cancelled")
        emit(type="state", state="listening")
    elif not whole:
        say("you talked over it: stopped")
        emit(type="barge")
    else:
        emit(type="state", state="listening")
    if final and render.text:
        # Cut short, it remembers only what it got to say. A "(you cut me off)" note here
        # was read out in later answers: it copies its own past answers.
        it = render.text if whole else (render.said(speaker.played_n) + "\u2026").strip()
        note_said(final, it, since[0])
        save_memory()
        if LIVE[0] and memory.still(bb.CONFIG, since[0]):
            try:
                memory.log(bb.CONFIG, final, it, "live talk")
            except Exception as e:
                say(f"diary: {e}")
        emit(type="memory", you=final, it=it)
        PREFIX[:] = turn_prefix()
        emit(**memfill())                    # after turn_prefix: that's where old turns get dropped
        # Have llama-server read the new prompt now, not when your next words come in.
        threading.Thread(target=post, args=("/completion", {"prompt": PREFIX[0], "n_predict": 1,
                                                            "cache_prompt": True}), daemon=True).start()
    over.set()
    if NEXT_WHO[0]:
        who, NEXT_WHO[0] = NEXT_WHO[0], None
        threading.Thread(target=switch_voice, kwargs={"who": who}, daemon=True).start()
    return {"final": final, "hit": bool(hit), "lag": lag, "answer": render.text, "finished": bool(accepted),
            "guess": g and g["q"], "guess_from": g and g["based_on"]}, nxt


T0_audio = [None]     # when sample 0 of the audio was heard, on the now() clock


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav")
    ap.add_argument("--no-guess", action="store_true")
    ap.add_argument("--mic", default="", help="part of the microphone's name; \"\" = Windows' default, none = silence")
    # E4B guesses much better ("Can you set a" -> "timer for twenty minutes?", where E2B
    # said "glass of water for the master") at 0.22 s a guess instead of 0.11.
    ap.add_argument("--llm", default="e4b", help=f"{', '.join(MODELS)}, or the path of any .gguf")
    ap.add_argument("--sure", type=float, default=0.35, help="how sure of your ending before saying it")
    ap.add_argument("--no-view", action="store_true", help="don't open the live page")
    ap.add_argument("--no-finish", action="store_true", help="don't finish your sentences out loud")
    ap.add_argument("--wait", type=float, default=0, help="offline: seconds before the WAV starts")
    ap.add_argument("--stt-cpu", action="store_true", help="Whisper tiny.en on the CPU, if the card stalls")
    ap.add_argument("--stt", default="", help="parakeet (on the processor; the default where Set up has brought it), or the Whisper model on the card")
    ap.add_argument("--hang", type=float, default=0.7, help="silence that ends your turn, s")
    ap.add_argument("--hang-done", type=float, default=0.3, help="the same once it sounds finished")
    # Lewis: Kokoro on the CPU. Caramel starts ~0.5 s sooner but holds 3.9 GB of the card,
    # and beside Whisper and Gemma it froze a turn for 36 s; Lewis never did.
    ap.add_argument("--voice", default="lewis", choices=["caramel", "lewis"])
    ap.add_argument("--speaker", default="", choices=["", *bb.KOKORO_VOICES, *bb.CARAMEL_VOICES], help="one voice, whoever it is; else each one's own")
    ap.add_argument("--who", default="winston", choices=WHO, help="who it is: unhinged brings the uncensored E2B")
    ap.add_argument("--no-prerender", action="store_true", help="Lewis: don't render likely lines ahead")
    ap.add_argument("--no-hello", action="store_true", help="don't greet you when the page opens")
    ap.add_argument("--muted", action="store_true", help="start with the voice muted (words on the page only)")
    ap.add_argument("--idle-exit", type=float, default=0, help="stop after this long with no page open "
                    "and nobody talking, s (the brain passes 600)")
    ap.add_argument("--discord", type=int, default=0, help="in a Discord call: the brain's port for its sound")
    args = ap.parse_args()
    if args.discord:
        # Others hear it: nothing about you, no diary, nothing on the laptop. Only in here:
        # the settings themselves stay as they are.
        AWAY[0] = args.discord
        ACT[0] = True                       # a timer, or another personality
        AWAY_DRAW[0] = bool(bb.CONFIG["drawing"] and draw.ready())
        bb.CONFIG.update(memory=False, laptop=False, screen=False, drawing=False)
    if args.llm not in MODELS:
        if not (args.llm.lower().endswith(".gguf") and Path(args.llm).exists()):
            raise SystemExit(f"no model {args.llm}")
        MODELS[args.llm] = (Path(args.llm), [])           # your own: it has to fit on the card
        MODEL_NAME[args.llm] = Path(args.llm).stem

    if not args.wav and not args.discord:
        LIVE[0] = True
        ACT[0] = True                       # offline tests never touch the buddy
        load_memory()                       # offline tests start with a clean slate
        if HISTORY:
            say(f"remembering {len(HISTORY)} turns from last time ({MEMORY_FILE.name})")
    args.stt = args.stt or ("parakeet" if bb.hearing.PARAKEET.there() and not args.stt_cpu else "base.en")
    say(f"starting the model, the voice ({args.voice}) and the ears ({args.stt})")
    SPEAKER_IS[0] = args.speaker
    CTRL["kokoro_name"] = kokoro_name(args.who)
    if args.who != "winston":
        CTRL["who"] = args.who
        ACKS[:] = ACKS_OF.get(args.who, YOUR_ACKS)
        if args.who == "unhinged":
            args.llm = "e2b-u"
    llama = RUNNING["llama"] = start_llama(args.llm)
    CTRL["voice"] = args.voice
    CTRL["model"] = MODEL_NAME.get(args.llm, args.llm)
    # E4B and Whisper take 4.6 of the card's 6 GB; Caramel needs 3.9 more: picking it
    # restarts llama-server with E2B (switch_voice), which only works on our own server.
    LLM[0] = args.llm
    if not bb.has_voice("caramel", ask=True):
        CTRL["caramel_ok"], CTRL["caramel_why"] = False, "Caramel isn't here yet: Set up in the settings gets it"
    elif args.llm == "e4b" and (llama is None or not MODELS["e2b"][0].exists()):
        CTRL["caramel_ok"], CTRL["caramel_why"] = False, "Caramel doesn't fit on the graphics card beside " + CTRL["model"]
    if args.voice == "caramel" and args.llm == "e4b":
        raise SystemExit("Caramel doesn't fit on the card beside E4B: add --llm e2b")
    SURE[0] = args.sure
    CTRL["mute"] = args.muted
    STT[0] = args.stt
    NO_PRE[0] = args.no_prerender
    v = threading.Thread(target=start_engine, args=(args.voice,))
    v.start()
    ears = Ears(args.hang, args.hang_done)
    v.join()
    if args.voice not in ENGINES:
        raise SystemExit("the voice didn't start (brain/voice.log, brain/kokoro.log)")
    PREFIX[:] = turn_prefix()
    ask("Say hi.", 4)                              # warm both up
    Render("Hi.").done.wait()
    if args.voice == "lewis":
        threading.Thread(target=render_acks, daemon=True).start()
    say("ready")
    serve_view()
    SEEN[0] = now()
    if args.idle_exit and not args.wav:
        threading.Thread(target=idle_watch, args=(args.idle_exit,), daemon=True).start()
    url = f"http://127.0.0.1:{VIEW_PORT}/"
    if not args.no_view and not args.wav:
        say(f"opening the live page in your browser: {url}")
        import webbrowser
        webbrowser.open(url)
    else:
        say(f"live page: {url}")
    q = queue.Queue()
    speaker = SPEAKER[0] = Phone(args.discord, q.put) if args.discord else Speaker(offline=bool(args.wav))
    if not args.wav and not args.no_hello:
        threading.Thread(target=greeter, args=(speaker,), daemon=True).start()
    try:
        if args.wav:
            with wave.open(args.wav) as w:
                assert w.getframerate() == RATE and w.getnchannels() == 1, "16 kHz mono please"
                a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
            a = np.concatenate([a, np.random.default_rng(0).normal(0, 0.0005, RATE * 3).astype(np.float32)])

            def feeder():
                time.sleep(args.wait)
                T0_audio[0] = now()
                step = RATE // 50
                for i in range(0, len(a), step):
                    CUR[0].feed(a[i:i + step])
                    time.sleep(max(0, T0_audio[0] + (i + step) / RATE - now()))
                    if CUR[0] is not ears:
                        return
            CUR[0] = ears
            threading.Thread(target=feeder, daemon=True).start()
            res, _ = turn(ears, speaker, not args.no_guess, not args.no_finish)
            out = Path(args.wav).with_suffix(".reply.wav")
            pcm = np.concatenate(speaker.played) if speaker.played else np.zeros(1, np.float32)
            with wave.open(str(out), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(getattr(speaker, "rate", OUT_RATE))
                w.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
            print("RESULT " + json.dumps(res, ensure_ascii=False), flush=True)
            if BOARD_T:
                BOARD_T[0].join(60)            # a drawing still going: finished first
                time.sleep(2)
        else:
            import contextlib
            import sounddevice as sd
            CUR[0] = ears
            if args.discord:
                say("mic: the Discord call")
                stream = contextlib.nullcontext()
            elif args.mic == "none":
                say("mic: none (silence)")

                def silence():
                    while True:
                        time.sleep(FRAME * 5 / RATE)
                        q.put(np.random.default_rng().normal(0, 0.0003, FRAME * 5).astype(np.float32))
                threading.Thread(target=silence, daemon=True).start()
                stream = contextlib.nullcontext()
            else:
                mics = [(i, d["name"]) for i, d in enumerate(sd.query_devices())
                        if d["max_input_channels"] > 0 and args.mic and args.mic.lower() in d["name"].lower()]
                mic = mics[0][0] if mics else None
                say(f"mic: {mics[0][1] if mics else 'the default one'}")
                stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", device=mic,
                                        blocksize=FRAME * 5, callback=lambda d, f, t, s: q.put(d[:, 0].copy()))
            with stream:
                T0_audio[0] = now()

                def pump():                      # the mic stays open: you can talk over it
                    while True:
                        d = q.get()
                        # mic off, or you're typing on the page: silence
                        CUR[0].feed(d if CTRL["mic"] and now() >= HUSH[0] else np.zeros_like(d))
                threading.Thread(target=pump, daemon=True).start()
                while True:
                    say("listening: say something (Ctrl+C to quit)")
                    if not ears.started.is_set():
                        emit(type="state", state="listening")
                    _, ears = turn(ears, speaker, not args.no_guess, not args.no_finish)
    except KeyboardInterrupt:
        pass
    finally:
        shutdown()


if __name__ == "__main__":
    main()

"""Kokoro-82M, the Quick preset's voice: a calm British voice with a light digital
finish. On the graphics card with --device cuda (set up by voice/kokoro_setup.sh --gpu;
E4B, Whisper and it took 5.2 of the 6 GB), else on the CPU.

Runs in WSL from its own environment (voice/kokoro_setup.sh puts it in ~/kokoro),
started by the brain. POST /stream {"text", "voice", "speed", "finish"} answers with
raw 16-bit mono PCM at 24 kHz (X-Rate header), one piece at a time: the first sentence
(on the CPU, clause) plays while the rest is made. First sound ~0.15-0.26 s on the card;
~0.4 s on the CPU, where a 4 s line takes ~1.5 s on 8 threads. GET /health ("ok cuda" or
"ok cpu"), POST /quit. It exits by itself after --ttl idle seconds. English only.
"""

import argparse
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
import onnxruntime as ort
from kokoro_onnx import Kokoro

ap = argparse.ArgumentParser()
ap.add_argument("--dir", default=str(Path.home() / "kokoro"))
ap.add_argument("--port", type=int, default=7862)
ap.add_argument("--ttl", type=int, default=600)
ap.add_argument("--threads", type=int, default=8)   # measured: 8 beat 4, 12 and 16
ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
args = ap.parse_args()

t0 = time.monotonic()
ort.set_default_logger_severity(3)     # on the card it warned about every convolution, every line
so = ort.SessionOptions()
so.intra_op_num_threads = args.threads
so.inter_op_num_threads = 1
d = Path(args.dir)


def session():
    """On the CPU the int8 model: ~0.13 s a line plus ~0.31 s a second of speech, the
    floor of every answer. On the graphics card (onnxruntime-gpu, kokoro_setup.sh --gpu)
    the fp32 one (fp16 was ~1.7x slower): ~0.15-0.26 s for a new sentence of any length,
    ~0.07 s for one it has made before (the convolutions are set up per audio length;
    no option or warm-up changed that). The CPU if CUDA won't load."""
    if args.device == "cuda" and (d / "kokoro-v1.0.onnx").exists():
        try:
            if hasattr(ort, "preload_dlls"):
                ort.preload_dlls()                 # CUDA and cuDNN from the venv's nvidia wheels
            so.intra_op_num_threads = 2            # only small steps stay on the CPU: 2 beat 1, 4 and 8
            s = ort.InferenceSession(str(d / "kokoro-v1.0.onnx"), so, providers=[
                # Its memory otherwise doubles in one go at a longer sentence (0.5 -> 1.1 GB; so ~0.8):
                # with the card nearly full, that froze Gemma and the voice for good.
                ("CUDAExecutionProvider", {"arena_extend_strategy": "kSameAsRequested", "cudnn_conv_algo_search": "DEFAULT", "cudnn_conv_use_max_workspace": "0"}),
                "CPUExecutionProvider"])
            if "CUDAExecutionProvider" in s.get_providers():
                return s, "cuda"
        except Exception as e:
            print(f"[kokoro] no CUDA ({e}): on the CPU", flush=True)
    return ort.InferenceSession(str(d / "kokoro-v1.0.int8.onnx"), so, providers=["CPUExecutionProvider"]), "cpu"


sess, DEVICE = session()
kokoro = Kokoro.from_session(sess, str(d / "voices-v1.0.bin"))
VOICES = set(kokoro.get_voices())
RATE = 24000
kokoro.create("Ready.", voice="bm_george", lang="en-gb")   # the first call is slow: not on you
last_used = time.monotonic()
print(f"[kokoro] ready in {time.monotonic() - t0:.1f} s on port {args.port}, on the {DEVICE}", flush=True)


def pieces(text):
    """Sentences, and clauses of 4+ words: each is made and sent on its own. On the
    graphics card whole sentences: one takes ~0.1-0.2 s, and cut into clauses (to start
    sooner on the CPU) each part got its own ending tone."""
    if DEVICE == "cuda":
        return [p for p in re.split(r"(?<=[.!?;:])\s+", text.strip()) if re.search(r"\w", p)]
    out = []
    for sent in re.split(r"(?<=[.!?;:])\s+", text.strip()):
        cur = ""
        for part in re.split(r"(?<=,)\s+", sent):
            cur = f"{cur} {part}".strip()
            if len(cur.split()) >= 4:
                out.append(cur)
                cur = ""
        if cur:
            if out and len(cur.split()) < 3 and not out[-1].endswith((".", "!", "?")):
                out[-1] += " " + cur
            else:
                out.append(cur)
    out = [p for p in out if re.search(r"\w", p)]
    # The first piece decides when you hear anything (~0.35 s per second of speech
    # to make): a long first sentence starts with its first few words, cut before
    # an "and", "but"... if there's one, else after four words.
    if out and len(out[0].split()) > 6:
        words = out[0].split()
        cut = next((i for i in range(3, 6) if words[i].lower() in BREAKS), 4)
        out[0:1] = [" ".join(words[:cut]), " ".join(words[cut:])]
    return out


BREAKS = {"and", "but", "so", "because", "with", "while", "which", "that", "if", "when", "or", "to"}


def finish(a, amount):
    """A light machine finish: a faint 2.5 ms and 7 ms echo (a metallic edge), a soft
    110 Hz shimmer, a little more presence, rounded peaks. 0 leaves it clean."""
    if amount <= 0:
        return a
    t = np.arange(len(a)) / RATE
    y = a * (1 - 0.07 * amount + 0.07 * amount * np.sin(2 * np.pi * 110 * t))
    out = y.copy()
    for ms, g in ((2.5, 0.25), (7.0, 0.12)):
        n = int(RATE * ms / 1000)
        out[n:] += g * amount * y[:-n]
    out = out + 0.3 * amount * np.diff(out, prepend=out[:1])
    return np.tanh(out * 1.2) / 1.2


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"     # the stream ends when the connection closes

    def _send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global last_used
        if self.path == "/health":
            last_used = time.monotonic()
            self._send(200, b"ok " + DEVICE.encode())      # where it runs: "ok cuda" or "ok cpu"
        else:
            self._send(404, b"not found")

    def do_POST(self):
        global last_used
        if self.headers.get("Origin"):      # a browser: some website asking, never Buddy
            self._send(403, b"not for websites")
            return
        last_used = time.monotonic()
        if self.path == "/quit":
            self._send(200, b"bye")
            threading.Thread(target=server.shutdown, daemon=True).start()
            return
        if self.path != "/stream":
            self._send(404, b"not found")
            return
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            text = str(req.get("text", "")).strip()[:3000]
            voice = str(req.get("voice", ""))
            voice = voice if voice in VOICES else "bm_george"
            speed = min(1.5, max(0.7, float(req.get("speed", 1.05))))
            amount = min(1.0, max(0.0, float(req.get("finish", 0.6))))
        except (ValueError, TypeError):
            self._send(400, b"bad request")
            return
        if not text:
            self._send(400, b"no text")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("X-Rate", str(RATE))
        self.end_headers()
        t, first, total = time.monotonic(), None, 0
        lang = "en-gb" if voice[:1] == "b" else "en-us"
        try:
            for p in pieces(text):
                a, _ = kokoro.create(p, voice=voice, speed=speed, lang=lang)
                a = finish(np.asarray(a, np.float64), amount)
                rms = float(np.sqrt(np.mean(a ** 2))) or 1e-9
                a = np.clip(a * min(4.0, 0.1 / rms), -0.9, 0.9)   # ~-20 dBFS, every piece alike
                self.wfile.write((a * 32767).astype("<i2").tobytes())
                self.wfile.flush()
                total += len(a)
                if first is None:
                    first = time.monotonic() - t
        except (BrokenPipeError, ConnectionResetError):
            pass
        last_used = time.monotonic()
        print(f"[kokoro] {voice}: {total / RATE:.1f} s in {time.monotonic() - t:.1f} s, first piece after "
              f"{first or 0:.2f} s: {text[:60]}", flush=True)

    def log_message(self, *a):
        pass


def idle_exit():
    while True:
        time.sleep(15)
        if time.monotonic() - last_used > args.ttl:
            print("[kokoro] idle, exiting", flush=True)
            server.shutdown()
            return


server = HTTPServer(("127.0.0.1", args.port), Handler)
threading.Thread(target=idle_exit, daemon=True).start()
server.serve_forever()

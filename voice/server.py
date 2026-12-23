"""The buddy's voice: Caramel-2 behind a tiny HTTP server, on the graphics card.

The brain (../brain/buddy_brain.py) starts this when it has something to say, and
plays what comes back on the laptop's speakers:

  POST /speak   {"text": "...", "style": "normal", "voice": "caramel-2-female"}
                -> 48 kHz mono WAV
  GET  /health  -> "ok" once the model is loaded
  POST /quit    -> exits now, freeing the GPU memory

It exits by itself after --ttl seconds without a request (default 10 minutes),
so the ~3.5 GB it holds on the GPU only stays taken while you're talking to it.

On Windows itself it runs our PyTorch version of Caramel (caramel_torch.py); Set up in
the app installs that:
  .venv\\Scripts\\python.exe -I server.py --torch %USERPROFILE%\\.buddy\\caramel
In WSL it runs Caramel's own code on MLX (setup.sh installs it):
  ~/caramel-2/.venv/bin/python -I server.py --caramel ~/caramel-2
"""

import argparse
import io
import json
import os
import queue
import sys
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--caramel", default=str(Path.home() / "caramel-2"))
ap.add_argument("--torch", help="a folder with weights/: PyTorch, on Windows")
ap.add_argument("--port", type=int, default=7861)
ap.add_argument("--ttl", type=int, default=600)
args = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # the log: Windows' own letters would trip over an emoji

caramel_dir = Path(args.torch or args.caramel).expanduser()
if args.torch:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
else:
    # MLX's CUDA build compiles some kernels at run time and needs CUDA's headers;
    # setup.sh gathers them from NVIDIA's pip packages into cuda-home.
    os.environ.setdefault("CUDA_HOME", str(caramel_dir / "cuda-home"))
    sys.path.insert(0, str(caramel_dir))

import numpy as np                  # noqa: E402  (after the path is set)

if args.torch:
    import torch                    # noqa: E402
    from caramel_torch import CaramelEngine   # noqa: E402

    def join(patches):
        return torch.cat(patches, 1)
else:
    import mlx.core as mx           # noqa: E402
    from caramel import CaramelEngine         # noqa: E402

    def join(patches):
        return mx.concatenate(patches, axis=1)

t = time.monotonic()
engine = CaramelEngine(caramel_dir / "weights")
warm, past = list(engine._patches("Hi there, nice to meet you.", "caramel-2-female", 697, 10, "normal", "cosine125_180")), {}
for n in range(0, len(warm), 2):      # gets the card going now, not on the first real line
    engine.vocoder.decode(join(warm[n:n + 2]), past)
print(f"[voice] ready in {time.monotonic() - t:.1f} s on port {args.port}", flush=True)

# MLX keeps its GPU stream per thread: Caramel works only on the thread it was
# loaded on. So that thread (this one, the main one) runs every line, one at a
# time, and the HTTP server's threads only pass jobs in and bytes out. Run on the
# request threads instead, new voices failed with "There is no Stream(gpu, 0) in
# current thread" (the male voice never spoke).
jobs = queue.Queue()
last_used = time.monotonic()
STYLES = {"normal", "thinking", "happy", "excited", "serious", "shout"}
stream_gain = {}                    # per voice and tone: the level the last streamed line needed


class Job:
    def __init__(self, kind, text, voice, style, steps=10):
        self.kind, self.text, self.voice, self.style, self.steps = kind, text, voice, style, steps
        self.out = queue.Queue()        # bytes, then None; or an exception
        self.cancel = False             # the laptop hung up


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global last_used
        if self.path == "/health":
            last_used = time.monotonic()
            self._send(200, b"ok")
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
            threading.Thread(target=lambda: (time.sleep(0.2), os._exit(0)), daemon=True).start()
            return
        if self.path not in ("/speak", "/stream"):
            self._send(404, b"not found")
            return
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            text = str(req.get("text", "")).strip()[:400]
            style = req.get("style", "normal") if req.get("style") in STYLES else "normal"
            voice = str(req.get("voice", "caramel-2-female"))
            if not text:
                raise ValueError("no text")
        except Exception as e:
            self._send(400, str(e).encode())
            return
        job = Job(self.path[1:], text, voice, style, int(req.get("steps", 10)))
        jobs.put(job)
        if job.kind == "speak":
            data = job.out.get()
            if isinstance(data, Exception):
                self._send(500, str(data).encode())
            else:
                self._send(200, data, "audio/wav")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("X-Rate", "48000")
        self.end_headers()
        try:
            while True:
                item = job.out.get()
                if item is None or isinstance(item, Exception):
                    break
                self.wfile.write(item)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            job.cancel = True                  # the laptop stopped listening

    def log_message(self, *a):
        pass


def speak(job):
    """The whole line at once, as a file."""
    real, job.out, job.steps = job.out, queue.Queue(), 16
    try:
        stream(job)
        pcm = b"".join(job.out.get() for _ in range(job.out.qsize()))
    finally:
        job.out = real
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm)
    job.out.put(f.getvalue())


def stream(job):
    """The line as it's spoken: raw 16-bit 48 kHz mono, sent in 320 ms pieces as
    Caramel makes them, so the laptop starts playing after ~0.35 s instead of
    waiting ~3 s for the whole file. 10 steps instead of /speak's 16: still
    ~1.7x faster than real time, with room for Gemma sharing the GPU.

    Caramel's own mastering needs the whole line; here a high-pass and a gain stand
    in for it. The gain starts from what this voice usually needs and leans on the
    line's own level as more of it is heard. It used to be the last line's alone,
    and Caramel's lines differ by up to 10 dB: one was shouted, the next mumbled."""
    from scipy import signal
    steps = max(4, min(16, job.steps))
    t = time.monotonic()
    sos = signal.butter(2, 72, btype="highpass", fs=48000, output="sos")
    zi = signal.sosfilt_zi(sos) * 0
    # 1.6: about what lines measured at (1.4-2.0) before there's a last line
    # Per tone too: after a shouted line, a calm one would have come out far too quiet.
    key = (job.voice, job.style)
    usual = stream_gain.get(key, stream_gain.get((job.voice, "normal"), 1.9))
    gain, total, state, pending, frames = None, 0, {}, [], []

    def out(chunk, last=False):
        nonlocal zi, total, gain
        y, zi = signal.sosfilt(sos, np.asarray(chunk, np.float64), zi=zi)
        n = len(y) // 960                       # 20 ms: only those with speech in them count
        frames.extend(np.mean(y[:n * 960].reshape(n, 960) ** 2, axis=1))
        peak = max(frames, default=0)
        loud = [f for f in frames if f > peak * 0.03]
        heard = len(loud) * 0.02
        own = min(6.0, max(0.7, 0.14 / (np.sqrt(np.mean(loud)) or 1e-9))) if peak > 1e-6 else usual
        to = float(np.exp((np.log(usual) * 0.4 + np.log(own) * heard) / (0.4 + heard)))
        ramp = np.linspace(gain or to, to, len(y))
        gain = to
        pcm = 0.86 * np.tanh(y * ramp / 0.86)   # rounds off a peak instead of clipping it
        if last:                                # it may stop within a breath: let it out, then a moment of nothing
            k = min(len(pcm), 960)
            pcm[len(pcm) - k:] *= np.linspace(1, 0, k)
            pcm = np.concatenate([pcm, np.zeros(5760)])
        job.out.put((pcm * 32767).astype("<i2").tobytes())
        total += len(pcm)

    for patch in engine._patches(job.text, job.voice, 697, steps, job.style, "cosine125_180"):
        if job.cancel:
            break
        # Sent once the next one's there: so the last is known as the last. Not the first pair, which is waited for.
        if len(pending) == 2:
            out(engine.vocoder.decode(join(pending), state))
            pending.clear()
        pending.append(patch)
    if pending and not job.cancel:
        out(engine.vocoder.decode(join(pending), state), last=True)
    if total > 48000 and gain:
        stream_gain[key] = float(np.exp(0.7 * np.log(usual) + 0.3 * np.log(gain)))
    print(f"[voice] streamed {total / 48000:.1f} s in {time.monotonic() - t:.1f} s, gain {gain or 0:.1f}, "
          f"{job.voice} {job.style}: {job.text[:60]}", flush=True)


def idle_exit():
    while True:
        time.sleep(15)
        if not jobs.unfinished_tasks and time.monotonic() - last_used > args.ttl:
            print("[voice] idle, exiting to free the GPU", flush=True)
            os._exit(0)


threading.Thread(target=idle_exit, daemon=True).start()
# Loopback only: WSL forwards Windows' localhost to it, and nothing else on the
# network can reach it.
threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever, daemon=True).start()
while True:
    job = jobs.get()
    try:
        (stream if job.kind == "stream" else speak)(job)
    except Exception as e:
        import traceback
        traceback.print_exc()
        job.out.put(e)
    finally:
        if job.kind == "stream":
            job.out.put(None)
        last_used = time.monotonic()
        jobs.task_done()

"""Buddy's own chat model: a llama-server of ours, for a PC without LM Studio, Bionic or
another model server (config `own_engine`; installer.py downloads what it needs). It loads
when you talk to it and goes after `chat_ttl_s`, like the others."""

import logging
import os
import re
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import engine
from jobs import tie_to_us

log = logging.getLogger("brain")
PORT = 18094
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
# The files that have a name of their own in the brain (MODELS); any other goes by its file's.
KEYS = {"gemma-4-e4b-it-q4_k_m.gguf": "google/gemma-4-e4b", "gemma-4-e2b-it-q4_k_m.gguf": "google/gemma-4-e2b"}
QUANT = re.compile(r"[-.](?:i\d-)?(?:AD-)?(?:I?Q\d\w*|BF16|F16|F32)$", re.I)


def eyes(f, files):
    """The mmproj that goes with a model (it reads pictures with it), else None."""
    near = [m for m in files if m.parent == f.parent and "mmproj" in m.name.lower()]
    base = QUANT.sub("", f.stem).lower()
    mine = [m for m in near if base in m.name.lower()]
    alone = sum(1 for m in files if m.parent == f.parent and "mmproj" not in m.name.lower()) == 1
    return mine[0] if mine else near[0] if alone and len(near) == 1 else None


class Crashed(RuntimeError):
    """llama-server ended by itself while loading a model that reads pictures."""


class Local:
    def __init__(self, uncensored="", log_dir=None):
        self.uncensored = uncensored       # the key of the uncensored E2B, whose file says so in its name
        self.log = Path(log_dir or Path(__file__).resolve().parent) / "engine.log"
        self.lock = threading.Lock()
        self.proc = None
        self.key = None                    # what's loaded
        self.used = 0.0
        self._files = (-1e9, {})

    def base(self):
        return f"http://127.0.0.1:{PORT}"

    def files(self, fresh=False):
        """key -> (file, its mmproj or None). Looked up at most every 10 s."""
        at, found = self._files
        if not fresh and time.monotonic() - at < 10:
            return found
        files, found = list(engine.models()), {}
        for f in files:
            n = f.name.lower()
            if "mmproj" in n or re.search(r"-0*([2-9]|[1-9]\d+)-of-\d+", n) or f.name == Path(str(engine.CONFIG.get("genius_model") or "")).name:
                continue
            key = KEYS.get(n) or (self.uncensored if self.uncensored and self.uncensored in n else f.stem)
            found.setdefault(key, (f, eyes(f, files)))
        self._files = (time.monotonic(), found)
        return found

    def known(self):
        return {k: {"vision": bool(m), "quant": (QUANT.search(f.stem) or [""])[0].strip("-.")}
                for k, (f, m) in self.files().items()}

    def alive(self):
        try:
            with urllib.request.urlopen(self.base() + "/health", timeout=2) as r:
                return r.status == 200
        except Exception:
            return False

    def loaded(self):
        return self.key if self.proc and self.proc.poll() is None else None

    def start(self, key, gpu="auto", context=4096):
        with self.lock:
            try:
                self._start(key, gpu, context)
            except Crashed:                     # some graphics chips can't do the part that sees; the processor can
                log.info("it ended while loading: once more, with the part that reads pictures on the processor")
                self._start(key, gpu, context, ["--no-mmproj-offload"])

    def _start(self, key, gpu, context, extra=()):
        if self.loaded() == key and self.alive():
            self.used = time.monotonic()
            return
        self._stop()
        llama, (f, sees) = engine.llama(), self.files(fresh=True).get(key, (None, None))
        if not llama or not f:
            raise RuntimeError("the model or llama.cpp isn't there any more: see Set up")
        # On the card llama.cpp itself puts as many layers there as fit.
        cmd = [str(llama / engine.EXE), "-m", str(f), "--host", "127.0.0.1", "--port", str(PORT), "-c", str(context),
               "-np", "1", "--jinja", "--reasoning-budget", "0"]
        if sees:
            cmd += ["--mmproj", str(sees)]
        if gpu == "off":
            cmd += ["--device", "none", "--no-mmproj-offload"]
        cmd += extra
        t = time.monotonic()
        log.info("loading %s (our own llama-server)", f.name)
        with open(self.log, "wb") as out:
            self.proc = subprocess.Popen(cmd, env=dict(os.environ, PATH=engine.path(server=True)), stdin=subprocess.DEVNULL,
                                         stdout=out, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        if not tie_to_us(self.proc):
            log.info("couldn't tie the model to us: it may outlive a crash")
        while self.proc.poll() is None and time.monotonic() - t < 180:
            if self.alive():
                self.key, self.used = key, time.monotonic()
                log.info("loaded in %.0f s", time.monotonic() - t)
                return
            time.sleep(0.3)
        crashed = self.proc.poll() is not None and sees and gpu != "off" and not extra
        self._stop()
        raise (Crashed if crashed else RuntimeError)("the model didn't start (engine.log)")

    def _stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = self.key = None

    def stop(self):
        with self.lock:
            if self.proc:
                self._stop()
                log.info("unloaded")

    def expire(self, ttl, busy=False):
        if self.loaded() and not busy and time.monotonic() - self.used > ttl:
            self.stop()

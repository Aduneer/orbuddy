"""Buddy's ears: Parakeet (../voice/parakeet_ears.py) in a program of its own, once Set up has
brought it (engine.parakeet()). Until then, for other languages than English, or when it
breaks, Whisper hears (buddy_brain.Ears, live_talk.Ears). Also the words it should know."""

import functools
import json
import logging
import os
import re
import struct
import subprocess
import threading
import time
from pathlib import Path

import engine
import jobs
import mac

log = logging.getLogger("brain")
HERE = Path(__file__).resolve().parent
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
START_S, PASS_S = 60, 30         # it's stopped when it takes longer: a pass is ~0.1-0.3 s
AGAIN_S = 600                    # broken: Whisper hears for so long


class Parakeet:
    """One for the whole program. It starts by itself at the first thing to hear."""

    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self.used = 0.0
        self.broke = -1e9

    def there(self):
        """Whether it's the one to ask."""
        return (engine.CONFIG.get("ears") != "whisper" and engine.parakeet() is not None
                and time.monotonic() - self.broke > AGAIN_S)

    def start(self):
        with self.lock:
            self._start()

    def hear(self, a):
        """16 kHz mono float32 -> what was said. OSError when it's broken: there() then says no for a while."""
        import numpy as np
        a = np.asarray(a, "<f4")
        with self.lock:
            self._start()
            d = self._ask(struct.pack("<I", len(a)) + a.tobytes(), PASS_S)
            self.used = time.monotonic()
            if "text" not in d:                   # out of memory, say: not silence, so Whisper gets it
                log.info("Parakeet couldn't (%s): Whisper hears for now", d.get("error"))
                self._end()
                self.broke = time.monotonic()
                raise OSError("Parakeet couldn't")
        return d["text"]

    def drop(self):
        with self.lock:
            if self.proc:
                self._end()
                log.info("ears unloaded (parakeet)")

    def expire(self, ttl):
        """From the brain's main loop: it doesn't wait for a pass."""
        if self.proc and time.monotonic() - self.used > ttl and not self.lock.locked():
            self.drop()

    def _start(self):
        if self.proc and self.proc.poll() is None:
            return
        exe = engine.parakeet()
        if exe is None:
            raise OSError("Parakeet isn't here")
        threads = mac.cores() if mac.MAC else min(8, max(2, (os.cpu_count() or 4) // 2))
        with open(HERE / "ears.log", "w", encoding="utf-8") as said:
            try:
                self.proc = subprocess.Popen(
                    [str(exe), "-I", str(HERE.parent / "voice" / "parakeet_ears.py"), "--dir", str(engine.OUR_PARAKEET), "--threads", str(threads)],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=said, creationflags=NO_WINDOW)
            except OSError:
                self.broke = time.monotonic()
                raise
        jobs.tie_to_us(self.proc)
        d = self._ask(b"", START_S)
        self.used = time.monotonic()
        log.info("ears loaded (parakeet) in %s s", d.get("ready"))

    def _ask(self, data, patience):
        late = threading.Timer(patience, self.proc.kill)
        late.daemon = True
        late.start()
        try:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
            if not line:
                raise OSError("it ended")
            return json.loads(line)
        except (OSError, ValueError) as e:
            self._end()
            self.broke = time.monotonic()
            log.info("Parakeet stopped (%s; ears.log): Whisper hears for now", e)
            raise OSError("Parakeet stopped") from e
        finally:
            late.cancel()

    def _end(self):
        p, self.proc = self.proc, None
        p.kill()
        p.wait(5)
        for f in (p.stdin, p.stdout):
            try:
                f.close()
            except OSError:
                pass


PARAKEET = Parakeet()


@functools.lru_cache(maxsize=2)
def _fixes(words):
    return [(re.compile(r"(?<![\w'])" + r"\s+".join(map(re.escape, heard.split())) + r"(?![\w'])", re.I), said)
            for heard, said in sorted(words, key=lambda w: -len(w[0])) if heard.strip()]


def right(text):
    """The words it keeps getting wrong, put right (config "heard_words")."""
    words = engine.CONFIG.get("heard_words")
    if not isinstance(words, dict):
        return text
    for pattern, said in _fixes(tuple((str(k), str(v)) for k, v in words.items())):
        text = pattern.sub(lambda m: said[:1].upper() + said[1:] if m[0][0].isupper() else said, text)
    return text

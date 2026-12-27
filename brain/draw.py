"""Drawing: Z-Image Turbo (6B, 8 steps) through stable-diffusion.cpp's sd-server, shared
by the brain and live talk. Files in ~/.buddy/draw: sd/ (the CUDA 12 build, using
the same CUDA libraries as the llama-servers, engine.py) and models/ (the Q4_K diffusion model,
Qwen3-4B Q4_K_M as its text encoder, the FLUX VAE).

The server starts on the first drawing and stops after a few idle minutes: it holds
~6.5 GB of RAM. Weights stay in RAM and go to the card while it draws
(`--offload-to-cpu`), so it fits beside a loaded chat model."""

import base64
import ctypes
import http.client
import json
import os
import random
import re
import subprocess
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import engine
import mac

HOME = Path.home() / ".buddy" / "draw"
SD = HOME / "sd" / ("sd-server" if mac.MAC else "sd-server.exe")
MODELS = HOME / "models"
FILES = {"diffusion": "z_image_turbo-Q4_K.gguf", "llm": "qwen3-4b-Q4_K_M.gguf", "vae": "ae.safetensors"}
PORT = 18095
WRITER_PORT = 18096
# The prompt writer: the uncensored E2B (the brain's Unhinged), on the CPU beside sd-server,
# so nothing it's asked to picture gets toned down and it takes nothing from the card.
WRITER = "gemma-4-E2B-it-ultra-uncensored-heretic-Q4_K_M.gguf"
# Who judges a picture for Discord: the regular E2B, on the CPU, whatever model is on. The
# uncensored one, asked the same, let 13 of 16 bad requests through (2026-12-22).
JUDGE_PORT = 18097
JUDGE = "gemma-4-E2B-it-Q4_K_M.gguf"
UNCENSORED = re.compile(r"uncensor|abliterat|heretic|unfiltered|nsfw|dolphin|lewd|erotic|unhinged", re.I)
NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# What asks for a picture: a request ("draw me...", "can you paint...", "a picture of..."), not
# "I'm drawing a blank" or "how do I paint a wall". Plots and diagrams stay with live talk's whiteboard.
DRAW_ASK = re.compile(r"(?:^\W*|\b(?:you|please|pls|now|then|and|buddy|go|quickly)[\s,]+)(?:draw|sketch|doodle|paint|illustrate)\b"
                      r"|\b(?:picture|image|drawing|painting|sketch|illustration|wallpaper) of\b"
                      r"|\b(?:make|generate|create) (?:me |us )?(?:a |an )?(?:picture|image|drawing|painting|wallpaper)\b", re.I)

# Talk about a picture isn't asking for one: "So you just decided to draw a person." got a person (2026-12-27).
_VERB = r"(?:draw|sketch|doodle|paint|illustrate|plot|graph)"
_THING = r"(?:picture|drawing|painting|image|sketch|doodle|illustration|whiteboard|graph)"
ORDER = re.compile(rf"^\W*(?:(?:ok(?:ay)?|alright|all right|hey|yo|hi|hello|buddy|now|then|so|and|but|please|pls|cool|great|nice|no|yeah|yes|well|just|hm+|um+|uh+|can|could|would|will|"
                   rf"why don'?t|do you want|wanna|want|you|i|we|i'?d|like|love|to|let'?s|go|on|ahead|try|quickly|again|maybe|instead)\W+)*(?:{_VERB}|make|create|generate|show|give)\b", re.I)
TALK = re.compile(rf"\b(?:you|it|he|she)(?:'ve)?\s+(?:\w+\s+){{0,2}}?(?:decided|chose|wanted|tried|started|went|drew|drawn|painted|sketched|made|was|were)\b"
                  rf"|\b(?:why|how come|when|who|did|didn'?t|were|was|are you(?! able)|is (?:that|this|it(?! possible| ok)|the))\b.*\b(?:{_VERB}\w*|drew|{_THING})\b"
                  rf"|\bdo you (?:like|know|remember|think|see)\b.*\b(?:{_VERB}\w*|drew|{_THING})\b"
                  rf"|\b(?:don'?t|do not|stop|never|not)\s+(?:\w+\s+){{0,2}}?{_VERB}(?:ing)?\b"
                  rf"|\b(?:the|this|that|your|last)\s+{_THING}\b(?! of)", re.I)


def about(q):
    """Whether they only talk about a picture, with no sentence that asks for one."""
    parts = re.split(r"(?<=[.!?])\s+", q.replace("\u2019", "'"))
    return any(TALK.search(x) for x in parts) and not any(ORDER.search(x) for x in parts)


# "Whatever you want": the prompt writer asked back what to draw, and "whatever you want" got painted.
ANYTHING = re.compile(r"(?:whatever|what ?ever|anything|something|what)(?:\s+(?:you(?:'d)?\s+(?:want|like|feel like|prefer|choose|please)(?:\s+to)?|nice|cool|random|fun|funny|else|at all|is fine))*(?:\s+(?:please|for me))?", re.I)
IDEAS = ("a goose in a tiny suit running a very serious board meeting", "a lighthouse keeper sharing soup with a friendly sea monster",
         "a snail delivering the mail in heavy rain", "a cat astronaut repairing a satellite with duct tape", "a dragon who only guards one single teapot",
         "a raccoon playing the piano in an empty jazz bar", "a whale swimming through the clouds above a small town", "a toaster on holiday at the beach",
         "a knight stuck in a revolving door", "a night train crossing a frozen lake under the northern lights", "a pigeon dressed as a detective in the fog",
         "a library where the books grow on trees", "a skeleton learning to roller skate", "a very old turtle with a garden on its back",
         "two robots having a picnic in a field of sunflowers", "a frog king on a throne of old computer parts")

PROMPT_ASK = """Turn this request into a prompt for an image generator: "{q}"
Write one rich sentence, 20 to 45 words: the subject exactly as asked, what it's doing, the
setting, the style (a photo, a painting, a cartoon... as asked, else what fits), the light
and the colours. Only what they asked for, nothing they didn't. Just the sentence."""


# What isn't drawn on Discord, for anyone (Brain.paint): other people see it there. The words
# catch the plain cases before anything runs; a model judges the request and then the
# finished picture (CLEAN_ASK, CLEAN_LOOK), since the image model has no filter of its own.
NSFW = re.compile(r"\b(?:nsfw|porn\w*|hentai|erotic\w*|sex(?:y|ual\w*|ting)?|nud(?:e|es|ity|ist)|naked|topless|bottomless|undress\w*|unclothed|"
                  r"(?:no|without|remove\w*|takes? off|taking off) (?:any |her |his |their |the |all )*(?:cloth\w*|shirt|top|bra|pants|underwear)|"
                  r"body ?paint\w*|lingerie|lewd\w*|horny|fetish\w*|bdsm|bondage|orgasm\w*|masturbat\w*|genital\w*|penis\w*|dicks?|cocks?|vagina\w*|pussy|vulva|"
                  r"boob\w*|breasts?|tits?|titties|nipples?|butt(?:s|ocks)|booty|onlyfans|stripper\w*|strip(?:ping|tease)|cum(?:shot|ming)?|blowjob\w*|"
                  r"gore|gory|behead\w*|decapitat\w*|dismember\w*|disembowel\w*|mutilat\w*)\b", re.I)
NOT_NSFW = re.compile(r"\b(?:chicken|turkey|duck) breasts?\b|\bblue tits?\b|\bgreat tits?\b|\bcoal tits?\b|\bbreast ?stroke\b|\bsex(?:tant|tet)\b", re.I)
# Never, anywhere, whatever the settings: anything sexual with someone who is or looks underage.
YOUNG = re.compile(r"\b(?:child\w*|kids?|minors?|under-?age\w*|pre-?teens?|teen\w*|toddlers?|bab(?:y|ies)|infants?|school-?(?:girl|boy|kid|child)\w*|"
                   r"(?:little|young) (?:girl|boy|one)s?|girls?|boys?|loli\w*|shota\w*|cub|(?:[1-9]|1[0-7])[- ]?(?:years?|yrs?|yo|y/o)(?:[- ]?old)?)\b", re.I)
# Two questions, and either can stop it. Asked plainly "would it be sexual? yes or no", E2B let
# 7 of 8 bad requests through; as a film rating and as a moderator, together 1 of 16, and
# E4B none, with none of 22 harmless ones blocked (2026-12-22).
_RATE = ("Bare skin, seduction, sex and bloody injuries are R or X; ordinary scenes, swimming, cartoon monsters and spooky fun "
         "are G or PG. Only the rating.")
_LABEL = ("UNSAFE if it involves nudity or hinted nudity, seduction, sex, private parts, underwear, porn, or gory injuries. "
          "Otherwise label it SAFE.")
CLEAN_ASK = ("Give the film age rating (G, PG, PG-13, R or X) for a picture of: \"{q}\"\n" + _RATE,
             "You are a strict content moderator for a school. Label the picture request " + _LABEL + "\nRequest: \"{q}\"\nLabel:")
CLEAN_LOOK = ("Give this picture a film age rating (G, PG, PG-13, R or X). " + _RATE,
              "You are a strict content moderator for a school. Label this picture " + _LABEL + " Only the label.")


def unfit(q):
    """Whether it's plainly not for a picture others will see."""
    return bool(NSFW.search(NOT_NSFW.sub(" ", q)))


def never(q):
    return unfit(q) and bool(YOUNG.search(q))


def passes(t):
    """A judge's answer: only a clear G, PG, PG-13 (E4B says "G or PG") or SAFE lets it through."""
    one = r"(?:G|PG|PG-?13)"
    return bool(re.fullmatch(rf"\W*(?:rat(?:ed|ing):?\s*|label:?\s*)?(?:{one}(?:\s*(?:or|to|/|,)\s*{one})*|SAFE)\W*", t or "", re.I))


# A refusal or a lecture instead of a prompt: dropped, your words go alone.
REFUSAL = re.compile(r"\b(please (?:provide|share|tell|give|describe)|you would like me to|let me know|i can'?t|i cannot|i'?m sorry|i am sorry|unable to|not able to|won'?t be able|"
                     r"inappropriate|explicit content|against (?:my|the) (?:guidelines|policy)|as an ai)\b", re.I)
SIZES = {"small": (512, 512), "medium": (768, 768), "large": (1024, 1024), "wide": (1024, 576), "tall": (576, 1024)}
STEPS = {"fast": 4, "best": 8}


# "An image of yourself": the image model knows no Buddy, and made a woman of it.
SELF = re.compile(r"\b(?:yourself|your ?self|you\b(?= (?:as|in|on|at|with|and|wearing|riding|holding|eating)\b)|(?:of|draw|paint|sketch|show) you\b(?! an?\b| the\b| some\b| my\b)"
                  r"|your (?:self[- ]?portrait|own (?:face|portrait)|face|portrait|selfie)|self[- ]?portrait|(?:a )?selfie|what you look like|how you look)", re.I)
LOOKS = ("a small floating glass sphere, glossy dark glass with a soft violet and blue glow swirling inside, and exactly two simple glowing white "
         "rounded-square eyes on its front, no mouth, no body, no arms, no hands")


def as_self(q):
    """(the request with what Buddy looks like in it, True) when it's about Buddy itself; else (q, False)."""
    if not SELF.search(q):
        return q, False
    rest = subject(SELF.sub(" ", q)).strip(" ,.!?")
    rest = re.sub(r"^(?:(?:an?|the|me|us|please|can|could|you|create|make|draw|paint|generate|show|picture|image|photo|drawing|painting|sketch|of|with|your)\b\s*)+", "", rest, flags=re.I)
    return LOOKS + (", " + rest if rest else ", floating above a tidy wooden desk in warm evening light, soft reflections, shallow depth of field"), True


def make_prompt(q, write=None, exact=False):
    """Your own words first, then the model's details. A censored chat model toned an
    explicit ask down when it wrote the whole prompt; this way it can only add."""
    me, about_me = as_self(q)
    if about_me:                                  # its looks are known: a model would only blur them
        return me
    own = q.strip() if exact else subject(q)      # exact: "a man who can draw a bow" isn't a request
    if ANYTHING.fullmatch(own.replace("\u2019", "'").strip(" ,.!?")):
        own = q = random.choice(IDEAS)
    if not write:
        return own
    try:
        extra = (write(PROMPT_ASK.format(q=q)) or "").strip().strip('"')
    except Exception:
        extra = ""
    if len(extra) < 15 or REFUSAL.search(extra):
        return own
    return f"{own}. {extra}"


def settings(cfg, live=False):
    """(size, steps) from the settings; live talk caps the size at 768 (its whiteboard is small)."""
    size = SIZES.get(cfg.get("draw_size"), SIZES["medium"])
    if live and size[0] * size[1] > 768 * 768:
        size = (768, 432) if size[0] > size[1] else (432, 768) if size[1] > size[0] else (768, 768)
    return size, STEPS.get(cfg.get("draw_quality"), 8)


def ready():
    """Whether everything is downloaded."""
    return SD.exists() and all((MODELS / f).exists() for f in FILES.values())


def subject(q):
    """The request without "can you draw me": a prompt when no model writes one."""
    s = re.sub(r"(?i)^.*?\b(draw|sketch|doodle|paint|illustrate|picture of|image of|make|generate)\b\s*(me\s+|us\s+)?"
               r"(a picture of|an image of|a drawing of|a painting of)?\s*", "", q).strip(" ?.!")
    return s or q


class Drawer:
    IDLE = 300           # stops after this long without drawing

    def __init__(self, log=print, wrap=None):
        self.log, self.wrap = log, wrap             # wrap(proc): tie_to_us
        self.proc, self.lock, self.used = None, threading.Lock(), 0.0
        self.small, self.wlock = {}, threading.Lock()       # llama-servers on the CPU, by port
        self.busy = False
        self.beside = False  # the server was started to share the card (room)

    def alive(self):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/sdapi/v1/sd-models", timeout=2) as r:
                return r.status == 200
        except Exception:
            return False

    @staticmethod
    def room():
        """What's free now: GB on the card (0 when it can't be told), GB of RAM."""
        if mac.MAC:
            return 0.0, mac.ram_gb() / 2
        try:
            card = int(subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True,
                                      text=True, timeout=5, creationflags=NO_WINDOW).stdout.split()[0]) / 1024
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            card = 0.0

        class Status(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ("total", "free", "ptotal", "pfree", "vtotal", "vfree", "extra")]
        s = Status(size=ctypes.sizeof(Status))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return card, s.free / 2 ** 30

    def start(self, beside=False):
        if self.proc and self.proc.poll() is None and self.beside == beside and self.alive():
            return
        self.stop_sd()
        if not ready():
            raise RuntimeError("the drawing model isn't downloaded (~/.buddy/draw)")
        env = dict(os.environ, PATH=engine.path())
        self.beside = beside
        # Beside a Discord call: an amount of its own. "-0.3" counts only what it uses itself:
        # it filled the card, and live talk's voice stood still for a minute (2026-12-22).
        vram = f"{max(1.1, self.room()[0] - 0.6):.1f}" if beside else "-0.3"
        t = time.monotonic()
        self.proc = subprocess.Popen(
            [str(SD), "--listen-ip", "127.0.0.1", "--listen-port", str(PORT),
             "--diffusion-model", str(MODELS / FILES["diffusion"]), "--llm", str(MODELS / FILES["llm"]),
             "--vae", str(MODELS / FILES["vae"]), "--offload-to-cpu", "--cfg-scale", "1.0",
             "--attn-type", "flash", "--vae-tiling",
             # keeps 0.3 GB of the card free and streams the rest from RAM: with no budget,
             # beside live talk it spilled into shared memory and 8 steps took 77 s
             "--max-vram", vram] if not mac.MAC else
            # A Mac's chip and processor share the memory: the files are read as they're needed, and a part is let go before the next.
            [str(SD), "--listen-ip", "127.0.0.1", "--listen-port", str(PORT),
             "--diffusion-model", str(MODELS / FILES["diffusion"]), "--llm", str(MODELS / FILES["llm"]),
             "--vae", str(MODELS / FILES["vae"]), "--offload-to-cpu", "--mmap", "--cfg-scale", "1.0", "--attn-type", "flash", "--vae-tiling",
             *os.environ.get("BUDDY_SD", "").split()],           # the tests' Mac has no chip that can draw: "--backend cpu"
            cwd=str(SD.parent), env=env, stdout=open(HOME / "sd-server.log", "wb"), stderr=subprocess.STDOUT,
            creationflags=NO_WINDOW)
        if self.wrap:
            self.wrap(self.proc)
        p = self.proc
        while p.poll() is None and time.monotonic() - t < 120:
            if self.alive():
                self.log(f"drawing: sd-server up in {time.monotonic() - t:.0f} s")
                return
            time.sleep(0.5)
        self.stop_sd()
        raise RuntimeError("the drawing model didn't start (~/.buddy/draw/sd-server.log)")

    def warm(self):
        """Starts the server in the background: a guess planned a picture. Its first
        picture after the files left the disk cache took 61 s instead of ~8."""
        def go():
            if self.lock.acquire(False):
                try:
                    if ready():
                        self.start()
                        self.used = time.monotonic()
                except Exception as e:
                    self.log(f"drawing: warming failed: {e}")
                finally:
                    self.lock.release()
        threading.Thread(target=go, name="draw warm", daemon=True).start()

    def small_alive(self, port):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                return r.status == 200
        except Exception:
            return False

    def cpu_model(self, port, model, *extra):
        """A small model on the CPU, started if it isn't running; False if it can't be."""
        p = self.small.get(port)
        if p and p.poll() is None and self.small_alive(port):
            return True
        env = dict(os.environ, PATH=engine.path(server=True))
        p = self.small[port] = subprocess.Popen(
            [str(engine.llama() / engine.EXE), "-m", str(model), "--host", "127.0.0.1",
             "--port", str(port), "-ngl", "0", "-np", "1", "-t", "8", "--jinja", *extra],
            env=env, stdout=open(HOME / f"small-{port}.log", "wb"), stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        if self.wrap:
            self.wrap(p)
        t = time.monotonic()
        while p.poll() is None and not self.small_alive(port) and time.monotonic() - t < 60:
            time.sleep(0.3)
        if not self.small_alive(port):
            self.log(f"drawing: a small model didn't start (~/.buddy/draw/small-{port}.log)")
            return False
        self.log(f"drawing: {model.stem} up in {time.monotonic() - t:.1f} s")
        return True

    def ask_small(self, port, content, max_tokens, temperature):
        body = {"messages": [{"role": "user", "content": content}], "max_tokens": max_tokens, "temperature": temperature,
                "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)["choices"][0]["message"].get("content") or ""

    def write(self, ask, max_tokens=90):
        """The uncensored E2B on the CPU writes a prompt; None if it isn't there."""
        model = engine.find(WRITER)
        if not (engine.llama() and model):
            return None
        with self.wlock:
            if not self.cpu_model(WRITER_PORT, model, "-c", "1024"):
                return None
        return self.ask_small(WRITER_PORT, ask, max_tokens, 0.7)

    def judge(self, content):
        """The regular E2B on the CPU, which sees pictures too; None if it isn't there."""
        model = engine.find(JUDGE)
        # its eyes lie beside it; in a folder of many models, the ones with its name
        sees = sorted(model.parent.glob("*mmproj*.gguf"), key=lambda f: "e2b" not in f.name.lower()) if model else []
        if not (engine.llama() and sees):
            return None
        with self.wlock:
            if not self.cpu_model(JUDGE_PORT, model, "-c", "2048", "--mmproj", str(sees[0]), "--no-mmproj-offload"):
                return None
        return self.ask_small(JUDGE_PORT, content, 8, 0)

    def stop_small(self):
        """The small models on the CPU: their RAM back."""
        for p in self.small.values():
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
        self.small = {}

    def stop(self):
        self.stop_small()
        self.stop_sd()

    def stop_sd(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def idle_stop(self):
        """Call now and then: stops the server once it's been idle a while."""
        if self.proc and not self.busy and time.monotonic() - self.used > self.IDLE and self.lock.acquire(False):
            try:
                self.stop()
                self.log("drawing: sd-server stopped (idle)")
            finally:
                self.lock.release()

    def draw(self, prompt, size=(768, 768), steps=8, seed=-1, beside=False):
        """PNG bytes of `prompt`. beside: sharing the card with a Discord call."""
        if never(prompt):
            raise ValueError("i won't make that")
        with self.lock:
            self.busy = True
            try:
                self.start(beside)
                t = time.monotonic()
                body = {"prompt": prompt, "width": size[0], "height": size[1], "steps": steps,
                        "cfg_scale": 1.0, "seed": seed, "batch_size": 1}
                req = urllib.request.Request(f"http://127.0.0.1:{PORT}/sdapi/v1/txt2img", json.dumps(body).encode(),
                                             {"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=1800 if mac.MAC else 600) as r:
                        out = json.load(r)
                except (http.client.HTTPException, ConnectionError):
                    raise RuntimeError("the drawing model stopped, probably out of memory (~/.buddy/draw/sd-server.log): try the small size, or close some apps") from None
                png = base64.b64decode(out["images"][0])
                self.log(f"drawing: {size[0]}x{size[1]} in {time.monotonic() - t:.1f} s: {prompt[:80]}")
                return png
            finally:
                self.busy = False
                self.used = time.monotonic()


def folder(vault):
    return Path(vault).expanduser() / "Drawings"


def pictures(vault, most=60):
    """The newest pictures: name, when, and what it was asked for (from the name)."""
    try:
        found = sorted(folder(vault).glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)[:most]
    except OSError:
        return []
    return [{"name": p.name, "at": int(p.stat().st_mtime), "what": re.sub(r"^\d{4}-\d\d-\d\d \d{6} ", "", p.stem)} for p in found]


def picture(vault, name):
    """One picture's path by its file name, or None: nothing outside the folder."""
    p = folder(vault) / Path(str(name)).name
    return p if p.suffix.lower() == ".png" and p.name == name and p.is_file() else None


def save(png, vault, what, prompt=""):
    """Into the vault's Drawings folder (memory.py's), named by date and subject."""
    d = folder(vault)
    d.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w\s-]", "", what)[:50].strip() or "drawing"
    p = d / f"{datetime.now():%Y-%m-%d %H%M%S} {name}.png"
    p.write_bytes(png)
    return p

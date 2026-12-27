"""Set up: downloads what Buddy needs to think and speak on its own, when you press the
button (the app's Set up page). Everything goes into ~/.buddy, nothing into Windows, and
every file is checked against the SHA-256 written here before it's used. A download that
stopped carries on where it was."""

import errno
import functools
import hashlib
import http.client
import logging
import os
import re
import shutil
import ssl
import subprocess
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import draw
import engine
import mac

log = logging.getLogger("brain")
HOME = engine.BUDDY
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
LLAMA = "https://github.com/ggml-org/llama.cpp/releases/download/b13605/"
GEMMA = "https://huggingface.co/lmstudio-community/gemma-4-E2B-it-GGUF/resolve/eed445ccfb8aef2e279df1a97e133baf06e443b4/"
KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"

# (address, file name, bytes, sha256)
CUDA = [(LLAMA + "llama-b13605-bin-win-cuda-12.4-x64.zip", "llama.zip", 407497747, "33a4e858402a7d79c99173c939a2081b569219c50b2ea4326e110fb3cba73bbb"),
        (LLAMA + "cudart-llama-bin-win-cuda-12.4-x64.zip", "cudart.zip", 391443627, "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6")]
VULKAN = [(LLAMA + "llama-b13605-bin-win-vulkan-x64.zip", "llama.zip", 31132342, "bd759724743a8cdcada1f6ba3fc907b1930265446ed9bf53bba328decd2670d4")]
METAL = [(LLAMA + "llama-b13605-bin-macos-arm64.tar.gz", "llama.tar.gz", 17895365, "30a66e73db2bfbfb44ffc71c63fe50e77c348ffb6105fd503ac898a34a06e294")]
GEMMA4 = "https://huggingface.co/lmstudio-community/gemma-4-E4B-it-GGUF/resolve/99210a71094c6aa8559f764e0cadedd7d89de94d/"
E2B = [(GEMMA + "gemma-4-E2B-it-Q4_K_M.gguf", "gemma-4-E2B-it-Q4_K_M.gguf", 3427880384, "71e6e8cb64a76da1a734fb8f6ba389d2784950d9902f5e87244fca0a15190c94"),
         (GEMMA + "mmproj-gemma-4-E2B-it-BF16.gguf", "mmproj-gemma-4-E2B-it-BF16.gguf", 986833248, "04125f8e2a1135824e48064c32157356704e6681a9f3af669af321a3c70c39d7")]
E4B = [(GEMMA4 + "gemma-4-E4B-it-Q4_K_M.gguf", "gemma-4-E4B-it-Q4_K_M.gguf", 5335291936, "0ffb122c8b6921f13cbc34186e052524d0b5803b17f4867b7197a561400b3770"),
       (GEMMA4 + "mmproj-gemma-4-E4B-it-BF16.gguf", "mmproj-gemma-4-E4B-it-BF16.gguf", 991551840, "bdfc4935857658dfdc8d1adebfa3897c2fec8b3323410f4f73ade36d6efa02be")]
MODELS = {"e2b": E2B, "e4b": E4B}
KEYS = {"e2b": "google/gemma-4-e2b", "e4b": "google/gemma-4-e4b"}
UV = ("https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip", "uv.zip", 15809813, "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f")
if mac.MAC:
    UV = ("https://github.com/astral-sh/uv/releases/download/0.14.0/uv-aarch64-apple-darwin.tar.gz", "uv.tar.gz", 14761448, "9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1")
VOICE = [(KOKORO + "kokoro-v1.0.int8.onnx", "kokoro-v1.0.int8.onnx", 92361271, "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb"),
         (KOKORO + "voices-v1.0.bin", "voices-v1.0.bin", 28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d")]
VOICE_PACKAGES = ["kokoro-onnx==0.6.1", "onnxruntime==1.32.0"]
PARAKEET = "https://huggingface.co/istupakov/parakeet-tdt-0.6b-v2-onnx/resolve/13288b36e8b7a7e90d46f10cae60d9c5ec7b1d45/"
HEARING = [(PARAKEET + n, n, size, sha) for n, size, sha in (
    ("config.json", 221, "eaab520009b972fb278a2ecdadb80661031aac7d14cda8b23b6a89eefe1ddd1c"),
    ("vocab.txt", 9384, "ec182b70dd42113aff6c5372c75cac58c952443eb22322f57bbd7f53977d497d"),
    ("decoder_joint-model.int8.onnx", 9716793, "097d6c656ab40d266b8030c369a4d836934cb7f3aaea7b8827a37784a1b6ee19"),
    ("encoder-model.int8.onnx", 636386400, "4aa078000b297e76b2620d1d07becfb1fd612971845fd3e27fcca35e9114d89d"))]
HEARING_PACKAGES = ["onnx-asr==0.13.0", "onnxruntime==1.32.0", "numpy==2.5.5"]
OWN_PYTHON = ("voice", "hearing", "caramel")        # the parts that bring one
PYTHON_MB = 90          # the voice's own Python and packages, which uv downloads itself
CARAMEL2 = "https://huggingface.co/naklecha/caramel-2/resolve/c9d3330b16626cbbf49339387c67386326aed792/"
CARAMEL = [(CARAMEL2 + n, n, size, sha) for n, size, sha in (
    ("LICENSE", 11358, "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"),
    ("NOTICE", 517, "fbcaaf333db910e44f017df16ef68cc35e75f0e822a4a09b4f06dd9e67404ce1"),
    ("config.json", 4171, "8e1d5c0363d9cc824d7ac4030c7e67234c4a518566d9ad15b9275b634d2b937e"),
    ("tokenizer.json", 3676772, "f8984687e4a92a3503d521396d454b7d68e9fdaab2a0288eb3536c7c1aa4bc20"),
    ("voices.safetensors", 1789343, "d7d9b56e15e1a2be6a4200cfae415a86f3c91ef6122a85a1a35ff747dd6f76f1"),
    ("vocoder.safetensors", 182957428, "ca9f684d651c06ce388a091300afac81675102c10a11b39f4454adc721fe1e73"),
    ("model.safetensors", 2201743416, "8b450164f911c252e4bf3c6814acc4baf7c1c77d9c991fa0c129da07a87ff08a"))]
# PyTorch is fetched here and unpacked into place, not by uv: that started 2.6 GB over after any hiccup.
TORCH = ("https://download.pytorch.org/whl/cu126/torch-2.14.1%2Bcu126-cp312-cp312-win_amd64.whl", "torch.zip", 2602768778,
         "97e3bc87ea74367518b740d912a7f5259c25a3c8115bf5916abee1d53ff115a4")
# The same for RTX 50 and newer, which the one above has no code for. Not for all: it dropped the GTX 10 and wants a newer driver.
TORCH_NEW = ("https://download.pytorch.org/whl/cu130/torch-2.14.1%2Bcu130-cp312-cp312-win_amd64.whl", "torch-cu130.zip", 1990608063,
             "0a09031e93632d14ef49553acd6211ece3ae9cdc0969a369b8c24e3cc4d15be9")
NEW_CARD, NEW_DRIVER = 10, 580          # its "compute capability" from there on; the oldest driver CUDA 13 runs on
TORCH_ROOM = 4300 << 20                 # unpacked, beside its zip
TORCH_SKIP = re.compile(r"torch/(?:include|test|share)/|.*\.lib$")      # for building with it, not for running it
CARAMEL_PACKAGES = ["safetensors==0.6.2", "tokenizers==0.22.2", "numpy==2.2.6", "scipy==1.15.3", "typing-extensions==4.16.0",
                    "sympy==1.14.0", "networkx==3.7", "jinja2==3.1.6", "fsspec==2026.9.0", "filelock==4.7.0", "setuptools==84.2.1"]
# On a Mac Caramel runs on what it was made for, Apple's MLX: Cloudy's own caramel.py, unchanged.
CARAMEL_MLX = ("https://raw.githubusercontent.com/naklecha/caramel-2/f44268ee688ffb1d857c65905e0e35a5e5dd30f8/caramel.py", "caramel.py", 41900,
               "d9950fcaf615df64dcf381fb87fc3a3ec9d662c6e0141121a87ee43009bae47b")
MLX_PACKAGES = ["mlx==0.32.5", "tokenizers==0.22.2", "numpy==2.2.6", "scipy==1.15.3", "soundfile==0.13.1", "pyloudnorm==0.2.0"]
MLX_MB = 160
CARAMEL_RAM = 15                        # GB, shared with the model on a Mac: 8 is too tight for both
HF = "https://huggingface.co/"
SD_ZIP = ("https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1277-43b13fd/sd-master-43b13fd-bin-win-cuda12-x64.zip", "sd.zip", 445938666,
          "8ea9b498a1b6817f079a72bcfa822f78b02f0235c9b9d9896f7cf6384cbd87e5")
if mac.MAC:             # says macOS 26, and runs on 15 as well
    SD_ZIP = ("https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1277-43b13fd/sd-master-43b13fd-bin-Darwin-macOS-26.7.3-arm64.zip", "sd.zip", 48777231,
              "6cd3befbbb5813612139b8606fddfe08c2c41b48513490f1f877c04be09e96eb")
# Named as draw.py looks for them. The VAE is FLUX.1-schnell's own file; its page wants an account.
PICTURES = [(HF + "leejet/Z-Image-Turbo-GGUF/resolve/c61c0e422dc8b541b7548cf33a4ef8302b0f8085/z_image_turbo-Q4_K.gguf",
             "z_image_turbo-Q4_K.gguf", 3864250304, "14b375ab4f226bc5378f68f37e899ef3c2242b8541e61e2bc1aff40976086fbd"),
            (HF + "unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
             "qwen3-4b-Q4_K_M.gguf", 2497281120, "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"),
            (HF + "Comfy-Org/z_image_turbo/resolve/6fc90a3b1b653e935a0d175e260736de25b84df5/split_files/vae/ae.safetensors",
             "ae.safetensors", 335304388, "afc8e28272cd15db3919bacdb6918ce9c1ed22e96cb12c4d5ed0fba823529e38")]
PICTURES_RAM = 15                       # GB: sd-server holds about 6.5 of it
NEEDS_NVIDIA = {"caramel": "Caramel needs", "pictures": "pictures need"}
CARAMEL_VRAM = 5.5                      # GB on the card: it takes about 3.5, beside the chat's model
# Room on the disk beyond the download itself. A zip lies beside what comes out of it (CUDA's
# libraries: twice the zip); uv keeps its downloads until the voice is in; and Windows wants some left.
UNZIPPED, PYTHON_ROOM, SPARE = 3, 600 << 20, 1 << 30
FULL = "the disk is full: make some room and press the button again, it carries on"


class Stopped(Exception):
    pass


def nvidia():
    """An NVIDIA card with its driver: then llama.cpp's CUDA build, else the one for any card."""
    return (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvcuda.dll").is_file()


@functools.cache
def generation():
    """(the newest NVIDIA card's compute capability, its driver's version), whole numbers; 0 where the driver doesn't say.
    Asked once: it can wake a sleeping card, and the window asks for the state all the time."""
    try:
        out = subprocess.run([str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvidia-smi.exe"),
                              "--query-gpu=compute_cap,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=10, creationflags=NO_WINDOW).stdout
        return max(tuple(int(x.strip().split(".")[0]) for x in line.split(",")) for line in out.splitlines() if line.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0, 0


def hardware():
    """The graphics card with the most memory of its own (as Windows' driver entries say), and the RAM, in GB."""
    if mac.MAC:
        return {"card": mac.chip(), "vram": 0, "ram": mac.ram_gb()}
    import ctypes
    import winreg
    card, vram = "", 0
    cls = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    for i in range(16):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{cls}\\{i:04d}") as k:
                name = str(winreg.QueryValueEx(k, "DriverDesc")[0])
                try:
                    mem = winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0]
                    mem = int.from_bytes(mem, "little") if isinstance(mem, bytes) else int(mem)     # some drivers write bytes
                except (OSError, TypeError, ValueError):
                    mem = 0
        except OSError:
            continue
        if mem > vram or not card:
            card, vram = name, mem

    class Mem(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
    m = Mem(size=ctypes.sizeof(Mem))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return {"card": card, "vram": round(vram / 2**30, 1), "ram": -int(-m.a // 2**30)}      # Windows keeps a little of the 16 for itself


def advice(hw):
    """(the model for that PC, why). Measured only on 6 GB and 16 GB of RAM; the rest follows from the files' sizes."""
    if mac.MAC:
        if hw["ram"] >= 23:
            return "e4b", "your Mac has the memory for the smarter one"
        return "e2b", ("it fits your Mac's memory well, so it's quick" if hw["ram"] >= 15 else "it's the small one" + ("; with 8 GB, close what you don't need meanwhile" if hw["ram"] < 12 else ""))
    if hw["vram"] >= 7.5:
        return "e4b", "your graphics card has room for the smarter one"
    if hw["vram"] >= 4.5:
        return "e2b", "it fits your graphics card whole, so it's quick"
    if hw["ram"] >= 7:
        return "e2b", "it will run mostly on the processor here, so answers take a while longer"
    return "e2b", "it's the smaller one, but this PC is short of memory for it: it may be slow or not start"


def move(a, b):
    """A rename that waits for a virus scanner still looking at what just arrived."""
    for i in range(20):
        try:
            return os.replace(a, b)
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.5)


def full(e):
    """Whether that error is a full disk."""
    return isinstance(e, OSError) and (getattr(e, "winerror", 0) in (39, 112) or e.errno == errno.ENOSPC)


def left(item, folder):
    """The bytes of that file still to download: a stopped download carries on where it was."""
    _, name, size, _ = item
    done, part = folder / name, folder / (name + ".part")
    if done.is_file() and done.stat().st_size == size:
        return 0
    have = part.stat().st_size if part.is_file() else 0
    return size - have if have <= size else size


def windows_certificates():
    """Windows' own check of a site's certificate. Python's knows only the roots already on the
    PC, and a new Windows fetches many of them when they're first needed. truststore comes with
    huggingface_hub; None without it."""
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return None


def fetch(item, folder, tell=lambda n: None, stop=lambda: False):
    """One file into `folder`, checked. tell(bytes): how many more there are now (less, if it starts over)."""
    url, name, size, sha = item
    done, part = folder / name, folder / (name + ".part")
    folder.mkdir(parents=True, exist_ok=True)
    if done.is_file() and done.stat().st_size == size:
        tell(size)
        return done                      # it only gets this name once it has been checked
    go, damaged, certs = 0, 0, None
    while go < 5:                        # in a row: one that got a good bit further starts the count again
        why = ""
        have = part.stat().st_size if part.is_file() else 0
        if have > size:
            part.unlink()
            have = 0
        told = have
        tell(have)
        try:
            if have < size:
                req = urllib.request.Request(url, headers={"User-Agent": "buddy", **({"Range": f"bytes={have}-"} if have else {})})
                with urllib.request.urlopen(req, timeout=30, context=certs) as r:
                    if have and r.status != 206:         # no carrying on there: from the start
                        tell(-have)
                        told = 0
                    with open(part, "ab" if told else "wb") as out:
                        while chunk := r.read(1 << 20):
                            if stop():
                                raise Stopped
                            out.write(chunk)
                            told += len(chunk)
                            tell(len(chunk))
            if part.stat().st_size == size:
                with open(part, "rb") as f:
                    whole = hashlib.file_digest(f, "sha256").hexdigest() == sha
                if whole:
                    move(part, done)
                    return done
                part.unlink()
                log.info("set up: %s arrived damaged, again", name)
                damaged += 1
                if damaged == 3:
                    raise RuntimeError(f"{name} keeps arriving damaged. Try again later, or on another connection")
            elif part.stat().st_size > size:
                part.unlink()
        except urllib.error.HTTPError as e:
            e.close()
            if e.code in (404, 410):
                raise RuntimeError(f"{name} isn't at its address any more") from e
            log.info("set up: %s: %s", name, e)
            why = f"{urllib.parse.urlsplit(url).hostname} answers with an error ({e.code}). Try again later: it carries on where it was"
        except (OSError, http.client.HTTPException) as e:
            if full(e):
                raise RuntimeError(FULL) from e
            log.info("set up: %s: %s", name, e)
            if isinstance(getattr(e, "reason", e), ssl.SSLCertVerificationError):
                certs = certs or windows_certificates()
                why = (f"the connection to {urllib.parse.urlsplit(url).hostname} can't be verified: is the PC's clock right? "
                       "An antivirus or a company network can be in between, too")
        tell(-told)
        go = 0 if told - have > 1 << 20 else go + 1
        for _ in range(4 * go):
            if stop():
                raise Stopped
            time.sleep(0.5)
    raise RuntimeError(why or "the download keeps failing: is the internet on? Pressing the button again carries on")


def unpack(zips, to, check=lambda folder: None):
    """All of them into one new folder, which takes `to`'s place once they're all in and `check` is happy."""
    new = to.with_name(to.name + ".new")
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    for z in zips:
        if z.name.endswith(".tar.gz"):
            with tarfile.open(z) as f:
                f.extractall(new, filter="data")
            inside = list(new.iterdir())
            if len(inside) == 1 and inside[0].is_dir():      # everything in one folder: that one is meant
                for i in inside[0].iterdir():
                    os.replace(i, new / i.name)
                inside[0].rmdir()
            continue
        with zipfile.ZipFile(z) as f:
            f.extractall(new)            # it drops ".." and drive letters itself
    check(new)
    shutil.rmtree(to, ignore_errors=True)
    if to.exists():
        raise RuntimeError("the old llama.cpp is still in use: quit Buddy, start it again and retry")
    move(new, to)


def run(cmd, env, stop, what):
    p = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    said = []
    reader = threading.Thread(target=lambda: said.extend(p.stdout), daemon=True)
    reader.start()
    end = time.monotonic() + 900
    while p.poll() is None:
        if stop() or time.monotonic() > end:
            p.kill()
            if stop():
                raise Stopped
            raise RuntimeError(f"{what} took too long")
        time.sleep(0.2)
    reader.join(2)
    if p.returncode:
        log.info("set up: %s: %s", what, "".join(said)[-1500:])
        raise RuntimeError(f"{what} didn't work (brain.log says why)")


class Installer:
    """The page's parts: `chat` (llama.cpp and Gemma, together Buddy's own engine), `voice` (Kokoro), `hearing` (Parakeet), `caramel` and `pictures`."""

    def __init__(self, chat_there, ready, voice_there=lambda: False, caramel_there=lambda: False):
        self.chat_there = chat_there       # () -> what answers already ("LM Studio"), else ""
        self.voice_there = voice_there     # () -> a better voice than Windows' speaks already (in WSL)
        self.caramel_there = caramel_there
        self.ready = ready                 # (part) when one is in
        self.thread = None
        self.halt = threading.Event()
        self.hw = hardware()
        self.model = advice(self.hw)[0]    # what's being fetched, or was picked last
        self.doing = self.error = ""
        self.done = self.total = 0
        self.speed = (0.0, 0)              # since when, and how much there was then
        self.lock = threading.Lock()

    def llama(self):
        return METAL if mac.MAC else CUDA if nvidia() else VULKAN

    def torch(self):
        """The PyTorch for that card."""
        cap = generation()[0]
        new = cap >= NEW_CARD if cap else re.search(r"RTX (PRO |50\d\d)", self.hw["card"])
        return TORCH_NEW if new else TORCH

    def need(self, part, model=None):
        """What that part still has to download, as fetch() items."""
        if part == "voice":
            return [] if engine.kokoro() else [i for i in (UV, *VOICE)]
        if part == "hearing":
            return [] if engine.parakeet() else [UV, *HEARING]
        if part == "caramel":
            return [] if engine.caramel() else [UV, *CARAMEL, CARAMEL_MLX if mac.MAC else self.torch()]
        if part == "pictures":
            return ([] if draw.SD.is_file() else [SD_ZIP] + ([] if engine.libs() or mac.MAC else CUDA[1:])) + [
                i for i in PICTURES if not (draw.MODELS / i[1]).is_file()]
        return ([] if engine.llama() else self.llama()) + [i for i in MODELS[model or self.model] if not engine.find(i[1])]

    def bytes(self, part, model=None):
        need = self.need(part, model)
        return sum(i[2] for i in need) + (PYTHON_MB << 20 if part in OWN_PYTHON and need else 0)

    def room(self, parts):
        """What has to be free on the disk: the rest of the downloads, and what's unpacked from them."""
        need = SPARE
        for p in parts:
            items = self.need(p)
            zips = [i for i in items if i[1].endswith((".zip", ".tar.gz"))]
            if p == "caramel" and items and not mac.MAC:
                need += sum(left(i, engine.OUR_CARAMEL / "weights") for i in CARAMEL) + left(self.torch(), HOME / "downloads") + TORCH_ROOM + PYTHON_ROOM
                continue
            rest = sum(left(i, {"voice": engine.OUR_KOKORO, "hearing": engine.OUR_PARAKEET, "caramel": engine.OUR_CARAMEL / "weights", "pictures": draw.MODELS}.get(p, engine.OUR_MODELS)) for i in items if i not in zips)
            # The zips are gone again before the model comes.
            need += sum(i[2] for i in zips) * UNZIPPED + max(sum(left(i, HOME / "downloads") for i in zips), rest)
            need += PYTHON_ROOM if p in OWN_PYTHON and items else 0
        return need

    def busy(self):
        return bool(self.thread and self.thread.is_alive())

    def state(self):
        there = self.chat_there()
        per = 0
        if self.busy() and self.speed[0] and time.monotonic() - self.speed[0] > 3:
            per = max(0, (self.done - self.speed[1]) / (time.monotonic() - self.speed[0]))
        return {"busy": self.busy(), "doing": self.doing, "error": self.error, "done": self.done, "total": self.total,
                "left_s": round((self.total - self.done) / per) if per > 1e4 and self.total > self.done else None,
                "chat": there, "voice": "ready" if engine.kokoro() or self.voice_there() else "", "nvidia": nvidia() or mac.MAC, "mac": mac.MAC,
                "caramel": "ready" if engine.caramel() or self.caramel_there() else "", "caramel_bytes": self.bytes("caramel"),
                "caramel_fits": self.hw["ram"] >= CARAMEL_RAM if mac.MAC else nvidia() and self.hw["vram"] >= CARAMEL_VRAM,
                "pictures": "ready" if draw.ready() else "", "pictures_bytes": self.bytes("pictures"),
                "pictures_fit": self.hw["ram"] >= PICTURES_RAM if mac.MAC else nvidia() and self.hw["vram"] >= CARAMEL_VRAM and self.hw["ram"] >= PICTURES_RAM,
                "hw": self.hw, "advice": advice(self.hw), "model": self.model,
                "chat_bytes": {m: self.bytes("chat", m) for m in MODELS}, "voice_bytes": self.bytes("voice"),
                "hearing": "ready" if engine.parakeet() else "", "hearing_bytes": self.bytes("hearing"),
                "english": engine.CONFIG.get("stt_language", "en") == "en"}

    def start(self, parts, model=None):
        with self.lock:
            if self.busy():
                return
            if model in MODELS:
                self.model = model
            for p in parts:
                if p in NEEDS_NVIDIA and not nvidia() and not mac.MAC:
                    raise ValueError(NEEDS_NVIDIA[p] + " an NVIDIA graphics card")
            parts = [p for p in ("chat", "voice", "hearing", "caramel", "pictures") if p in parts and self.need(p) or p == "chat" and p in parts and not self.chat_there()]
            if not parts:
                raise ValueError("that's all there already")
            room = self.room(parts)
            HOME.mkdir(parents=True, exist_ok=True)
            free = shutil.disk_usage(HOME).free
            if free < room:
                raise ValueError(f"that needs {room / 1e9:.1f} GB free on {HOME.drive or 'the disk'}, and there are {free / 1e9:.1f}")
            self.halt.clear()
            self.error, self.doing, self.done = "", "starting", 0
            self.total = sum(self.bytes(p) for p in parts)
            if "chat" in parts and "pictures" in parts and CUDA[1] in self.need("chat") and CUDA[1] in self.need("pictures"):
                self.total -= CUDA[1][2]           # the chat's engine brings it for both
            self.speed = (0.0, 0)
            self.thread = threading.Thread(target=self.work, args=(parts,), name="set up", daemon=True)
            self.thread.start()

    def stop(self):
        self.halt.set()

    def tell(self, n):
        self.done += n
        if not self.speed[0] or n < 0 or n > 2 << 20:     # what was there already isn't speed
            self.speed = (time.monotonic(), self.done)

    def get(self, item, folder, what):
        self.doing = what
        return fetch(item, folder, self.tell, self.halt.is_set)

    def work(self, parts):
        try:
            for p in parts:
                log.info("set up: %s", p)
                getattr(self, p)()
                self.ready(p)
                log.info("set up: %s is ready", p)
            self.doing = ""
        except Stopped:
            self.doing = ""
            log.info("set up: stopped")
        except Exception as e:
            log.exception("set up")
            self.doing, self.error = "", FULL if full(e) else str(e)

    def starts(self, folder):
        """Whether that llama-server runs here at all, before it counts as installed: with a DLL
        missing (Microsoft's C++ runtime) the page said it was ready, and no answer ever came."""
        if mac.MAC:
            try:
                return run([str(folder / engine.EXE), "--version"], dict(os.environ), self.halt.is_set, "llama.cpp's check")
            except (OSError, RuntimeError) as e:
                raise RuntimeError("llama.cpp doesn't start on this Mac: it needs an Apple chip (M1 or newer) and a recent macOS") from e
        import ctypes
        k32 = ctypes.windll.kernel32
        before = k32.SetErrorMode(1)           # no window from Windows about the DLL: the page says it
        try:
            run([str(folder / engine.EXE), "--version"], dict(os.environ), self.halt.is_set, "llama.cpp's check")
        except (OSError, RuntimeError) as e:
            log.info("set up: llama.cpp doesn't start: %s", e)
            raise RuntimeError("llama.cpp doesn't start on this PC. Often Microsoft's Visual C++ runtime is missing: install "
                               "https://aka.ms/vs/17/release/vc_redist.x64.exe and press the button again") from e
        finally:
            k32.SetErrorMode(before)

    def chat(self):
        zips = HOME / "downloads"
        if not engine.llama():
            got = [self.get(i, zips, "llama.cpp, the engine") for i in self.llama()]
            self.doing = "unpacking llama.cpp"
            unpack(got, engine.OUR_LLAMA, self.starts)
            shutil.rmtree(zips, ignore_errors=True)
        for i in MODELS[self.model]:
            if not engine.find(i[1]):
                self.get(i, engine.OUR_MODELS, f"Gemma 4 {self.model.upper()}, the model" if "mmproj" not in i[1] else "Gemma's eyes, for pictures")

    def voice(self):
        for i in VOICE:
            self.get(i, engine.OUR_KOKORO, "Kokoro, the voice")
        self.python(engine.OUR_KOKORO, VOICE_PACKAGES, "import kokoro_onnx")

    def hearing(self):
        for i in HEARING:
            self.get(i, engine.OUR_PARAKEET, "Parakeet, its ears")
        self.python(engine.OUR_PARAKEET, HEARING_PACKAGES, "import onnx_asr, onnxruntime", whose="its ears'")

    def caramel(self):
        if mac.MAC:
            for i in CARAMEL:
                self.get(i, engine.OUR_CARAMEL / "weights", "Caramel, the voice")
            self.get(CARAMEL_MLX, engine.OUR_CARAMEL, "Caramel, the voice")
            return self.python(engine.OUR_CARAMEL, MLX_PACKAGES, "import tokenizers, scipy.signal, soundfile, pyloudnorm, mlx.core as mx; mx.eval(mx.zeros(9) + 1)")
        build, driver = self.torch(), generation()[1]
        if build is TORCH_NEW and 0 < driver < NEW_DRIVER:         # before 4 GB, not after
            raise RuntimeError(f"Caramel needs a newer NVIDIA driver on this graphics card ({NEW_DRIVER} or later, this is {driver}). "
                               "Update it and press the button again; until then Kokoro speaks")
        for i in CARAMEL:
            self.get(i, engine.OUR_CARAMEL / "weights", "Caramel, the voice")
        z = self.get(build, HOME / "downloads", "PyTorch, which runs Caramel")

        def torch(site):
            with zipfile.ZipFile(z) as f:
                for n in f.infolist():
                    if self.halt.is_set():
                        raise Stopped
                    if not TORCH_SKIP.match(n.filename):
                        f.extract(n, site)
        try:
            self.python(engine.OUR_CARAMEL, CARAMEL_PACKAGES, "import tokenizers, scipy.signal, torch; "
                        "torch.zeros(9, device='cuda').to(torch.bfloat16).sum().item()", torch)
        except RuntimeError as e:
            if "check" in str(e):
                raise RuntimeError("Caramel doesn't start on this graphics card. Update NVIDIA's driver and press the button again; "
                                   "if it stays like this, Caramel doesn't work with this card yet, and Kokoro speaks") from e
            raise
        z.unlink(missing_ok=True)

    def pictures(self):
        zips = HOME / "downloads"
        if not draw.SD.is_file():
            got = [self.get(i, zips, "stable-diffusion.cpp, which draws") for i in self.need("pictures") if i[1].endswith(".zip")]
            self.doing = "unpacking stable-diffusion.cpp"
            unpack(got, draw.SD.parent)
            draw.SD.chmod(0o755)                       # a zip unpacked by Python forgets what's a program
            for z in got:
                z.unlink(missing_ok=True)
        for i in PICTURES:
            if not (draw.MODELS / i[1]).is_file():
                self.get(i, draw.MODELS, "Z-Image, the model for pictures")

    def python(self, to, packages, check, more=None, whose="the voice's"):
        """The voice's (or the ears') own Python in to/.venv, with its packages; `more` puts others beside them. Marked as ready once `check` runs."""
        zips, uv = HOME / "downloads", HOME / "uv" / ("uv" if mac.MAC else "uv.exe")
        z = self.get(UV, zips, f"{whose} Python")
        unpack([z], uv.parent)
        self.doing = f"setting up {whose.rstrip(chr(39)).removesuffix(chr(39) + 's')} (a minute or two)"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("UV_", "PYTHON", "VIRTUAL_ENV", "PIP_"))}
        env.update(UV_PYTHON_INSTALL_DIR=str(HOME / "python"), UV_CACHE_DIR=str(zips / "uv"), UV_NO_CONFIG="1",
                   UV_PYTHON_INSTALL_BIN="0", UV_PYTHON_INSTALL_REGISTRY="0")
        venv = to / ".venv"
        shutil.rmtree(venv, ignore_errors=True)
        run([str(uv), "venv", "-q", "--python", "3.12", "--managed-python", str(venv)], env, self.halt.is_set, f"{whose} Python")
        run([str(uv), "pip", "install", "-q", "--link-mode", "copy", "--python", str(engine.python_in(venv)), *packages],
            env, self.halt.is_set, f"{whose} packages")
        if more:
            more(venv / "Lib" / "site-packages")
        run([str(engine.python_in(venv)), "-I", "-c", check], env, self.halt.is_set, f"{whose} check")
        (to / engine.KOKORO_OK).write_text("\n".join(packages), encoding="utf-8")
        self.tell(PYTHON_MB << 20)
        z.unlink(missing_ok=True)                    # not the whole folder: half a llama.cpp may be waiting in it
        shutil.rmtree(zips / "uv", ignore_errors=True)

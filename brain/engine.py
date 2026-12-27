"""Where llama.cpp's llama-server and the model files are, for what runs a model itself:
live talk, the Genius and the small helpers behind pictures. Your own folders first (config
`llama_dir`, `models_dir`), then what Set up downloaded (~/.buddy, installer.py), else what
LM Studio or Bionic brought along."""

import os
import re
from pathlib import Path

import mac

CONFIG = {"llama_dir": "", "models_dir": ""}      # the brain puts its own here
BACKENDS = Path.home() / ".lmstudio" / "extensions" / "backends"
LM_MODELS = Path.home() / ".lmstudio" / "models"
BUDDY = Path.home() / ".buddy"
OUR_LLAMA, OUR_MODELS, OUR_KOKORO, OUR_CARAMEL = BUDDY / "llama", BUDDY / "models", BUDDY / "kokoro", BUDDY / "caramel"
OUR_PARAKEET = BUDDY / "parakeet"
KOKORO_OK = "ready.txt"       # written once the voice (or the ears) is all in
EXE = "llama-server" if mac.MAC else "llama-server.exe"
CUDA = "cublas64_12.dll"      # Whisper on the card needs CUDA 12's, whatever llama.cpp was built with


def newest(pattern, has):
    """LM Studio's newest bundled backend with that file in it: it keeps old versions beside new
    ones, and one it's still downloading, or a version without it, is no use."""
    def version(p):
        return [int(x) for x in re.findall(r"\d+", p.name.rsplit("-", 1)[-1])] or [0]
    return max((d for d in BACKENDS.glob(pattern) if (d / has).is_file()), key=version, default=None)


def own(key):
    v = str(CONFIG.get(key) or "").strip()
    return Path(v).expanduser() if v else None


def llama():
    """The folder with llama-server.exe; None if there isn't one."""
    d = own("llama_dir")
    for d in (d, OUR_LLAMA):
        if d and (d / EXE).is_file():
            return d
    if mac.MAC:
        return newest("llama.cpp-mac-arm64-*", EXE)
    return newest("llama.cpp-win-x86_64-nvidia-cuda12-avx2-*", EXE)


def libs():
    """The folder with CUDA 12's libraries, also for Whisper and sd-server; None if there isn't one."""
    d = own("llama_dir")
    for d in (d, OUR_LLAMA):
        if d and (d / CUDA).is_file():
            return d
    return newest("vendor/win-llama-cuda12-vendor-v*", CUDA)


def path(server=False):
    """PATH with CUDA's libraries in front, and llama-server's own folder for it alone: another
    program shouldn't pick up its ggml."""
    return os.pathsep.join([str(d) for d in (libs(), llama() if server else None) if d] + [os.environ.get("PATH", "")])


def models():
    """Every .gguf there is, yours first."""
    for d in (own("models_dir"), OUR_MODELS, LM_MODELS):
        if d and d.is_dir():
            yield from sorted(d.rglob("*.gguf"))


def find(name):
    """The path of that model file, wherever in those folders it is; None if it isn't there."""
    return next((f for f in models() if f.name.lower() == name.lower()), None)


def kokoro():
    """The Python of the Kokoro that Set up put on Windows itself; None: it's in WSL, or nowhere."""
    return voice_python(OUR_KOKORO)


def caramel():
    """The same for Caramel."""
    return voice_python(OUR_CARAMEL)


def parakeet():
    """The same for Parakeet, its ears."""
    return voice_python(OUR_PARAKEET)


def python_in(venv):
    return venv / "bin" / "python" if mac.MAC else venv / "Scripts" / "python.exe"


def voice_python(folder):
    exe = python_in(folder / ".venv")
    return exe if exe.is_file() and (folder / KOKORO_OK).is_file() else None


def folder_ok(key, value):
    """A folder typed into the settings, checked; "" is LM Studio's again. ValueError, for you to read."""
    v = str(value or "").strip().strip('"').strip()
    if not v:
        return ""
    d = Path(v).expanduser()
    if key == "llama_dir":
        if d.name.lower() == EXE:
            d = d.parent
        if not (d / EXE).is_file():
            raise ValueError(f"the folder with {EXE} in it")
    elif not d.is_dir():
        raise ValueError("a folder that's there")
    elif d.resolve() in (Path(d.resolve().anchor), Path.home().resolve()):
        raise ValueError("a folder just for models: searching all of that one would take too long")
    return str(d)

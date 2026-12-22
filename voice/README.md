# The buddy's voice

[Caramel-2](https://github.com/naklecha/caramel-2) (1.1B, Apache-2.0, English), the
text-to-speech model, running in WSL on the laptop's NVIDIA GPU. Caramel is built for
Apple's MLX on Macs; MLX's CUDA build runs it unchanged on an RTX 3060.

`server.py` is a small HTTP server on 127.0.0.1:7861 that the brain (`../brain/`)
starts through `wsl.exe` when it has something to say. It loads the model (~5 s, plus
~10 s compiling GPU code), turns text into a WAV, and quits after 10 minutes without a
request, so its ~3.5 GB of GPU memory comes back. The brain plays the WAV on the
laptop's speakers. Only this computer can reach it.

Nothing piles up: each clip is written to `/tmp` (Caramel only writes files), read
and deleted at once, and the brain plays it from memory.

## Setup, once

In WSL (tested on Arch, driver 621.47), with git and uv, from this folder:

```
bash setup.sh
```

It puts Caramel in `~/caramel-2`: about 2.4 GB of model and 4 GB of Python packages,
mostly CUDA libraries. MLX compiles some GPU code at run time and needs CUDA's header
files, which WSL doesn't have; the script gathers them from NVIDIA's pip packages into
`~/caramel-2/cuda-home`. Without that, it fails with "Can not find locations of CUDA
headers".

## Kokoro, the Fast preset's voice

Without WSL: **Set up** in the app installs Kokoro on Windows itself, on the processor (first sound after 0.47-0.69 s,
measured on the laptop below). This part is for the one in WSL, which can also use the graphics card.

`kokoro_setup.sh` puts Kokoro-82M (kokoro-onnx, the int8 model, ~160 MB) in `~/kokoro`
with its own Python 3.12; `kokoro_server.py` serves it on 127.0.0.1:7862, streaming a
sentence (on the CPU, a clause) at a time with a light machine finish (`finish`, 0 to
1). British male voices: George, Lewis, Daniel, Fable. The brain starts and stops it
like Caramel; its log is `brain/kokoro.log`.

On the graphics card (`--device cuda`, the brain's default `kokoro_device`) after
`kokoro_setup.sh --gpu` adds onnxruntime-gpu with its CUDA and cuDNN libraries and the
fp32 model (~2.5 GB in all): a new sentence of any length in 0.15-0.26 s, ~0.07 s for
one it has made before; fp16 was ~1.7x slower (many of its steps fell back to the CPU).
On the CPU (int8, 8 threads measured fastest): first sound ~0.3 s, a 4 s line in ~1.5 s.
Without the GPU packages it falls back to the CPU by itself.

## Measured (RTX 3060 Laptop)

| | |
|---|---|
| a 4 s sentence, model loaded | ~2.5 s |
| `/stream` (what the brain uses), 10 steps, Gemma loaded | first sound 0.7–1.0 s, 1.4x real time |
| the same at 7 steps | first sound 0.5 s, 2.4x real time |
| starting the server | ~16 s (26 s with Gemma already on the GPU) |
| GPU memory | ~3.5 GB |

It shares the GPU with Gemma: whichever loads second gets less of it, and both still
work. `/stream` sends raw 16-bit 48 kHz pieces as they're made; its volume is the last
line's (there's no whole line to measure yet). To try it by hand: `curl -X POST localhost:7861/speak -d '{"text":"hi!"}' -o hi.wav`
while the server runs.

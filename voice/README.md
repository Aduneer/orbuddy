# The buddy's voices

Two of them, each behind a small HTTP server that only this computer can reach. The brain (`../brain/`) starts one when
it has something to say and plays what comes back. After 10 minutes without a request it quits, and its memory is free again.

**Set up** in the app installs both on Windows itself. There's nothing to do here.

| | Kokoro-82M | Caramel-2 |
|---|---|---|
| sounds | natural, quick | the most natural, with feelings |
| runs on | the processor | an NVIDIA card, about 3 GB of its memory |
| download | 0.2 GB | 5.1 GB (half is PyTorch) |
| where | `.buddy\kokoro` in your user folder | `.buddy\caramel` |
| server | `kokoro_server.py`, port 7862 | `server.py`, port 7861 |
| log | `brain/kokoro.log` | `brain/voice.log` |

If Caramel doesn't start, Kokoro speaks for it, and if that isn't there either, a Windows voice.

## Caramel on Windows

[Caramel-2](https://github.com/naklecha/caramel-2) (1.1B, Apache 2.0, English) is by [Cloudy](https://cloudy.so), distilled
from VoxCPM2 by OpenBMB. Its own code is for Apple's MLX. `caramel_torch.py` is that code rewritten for PyTorch, so it needs
no Mac and no Linux: the same weights, and with the same noise the same words from the same voice (small differences in
rounding add up, so a line's pace can differ a little). Its licence and notice are in `caramel/`.

The slow part, imagining each 0.16 s of speech, is recorded once as a CUDA graph and then played back by the card as one job.
Handed over piece by piece it managed 0.7x real time; like this it's 3.5x.

Measured on a laptop's RTX 3060 (6 GB), at 10 steps:

| | Windows (PyTorch) | WSL (MLX) |
|---|---|---|
| first sound from `/stream` | 0.2 s | 0.7-1.0 s |
| speed | 3.5x real time | 1.4x, beside a chat model |
| starting the server | 10-12 s | 16 s |
| memory on the card | 2.9 GB | 3.5-3.9 GB |

Other cards are untested. RTX 50 cards and newer get a newer build of PyTorch from Set up (CUDA 13, driver 580 or later),
because the usual one has no code for them.

To try it by hand, while the server runs: `curl.exe -X POST localhost:7861/speak -d "{\"text\":\"hi!\"}" -o hi.wav`

## In WSL instead

For the original MLX version, or for Kokoro on the graphics card (a new sentence in 0.15-0.26 s instead of about 0.5 s).
What Set up installed comes first: delete `.buddy\caramel` or `.buddy\kokoro` to use the one in WSL.

1. In PowerShell as administrator: `wsl --install`, then restart. ([More on WSL](https://learn.microsoft.com/windows/wsl/install))
   Any distribution will do; the driver is the one in Windows.
2. In it, install [uv](https://docs.astral.sh/uv/getting-started/installation/), and git if it's missing.
3. From this folder (`C:\` is `/mnt/c/` there):

```
bash kokoro_setup.sh --gpu     # Kokoro on the graphics card (~2.5 GB) in ~/kokoro
bash setup.sh                  # Caramel-2 on MLX (~6.5 GB) in ~/caramel-2
```

Without `--gpu` Kokoro runs on the processor there too, and it falls back to that by itself. `setup.sh` also gathers CUDA's
header files into `~/caramel-2/cuda-home`: MLX compiles some code as it runs, and fails with "Can not find locations of CUDA
headers" without them. A distribution other than the default goes into `brain/config.json` as `wsl_distro`.

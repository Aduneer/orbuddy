#!/usr/bin/env bash
# Kokoro-82M, the Quick preset's voice, in WSL: its own environment in ~/kokoro
# (Python 3.12: kokoro-onnx doesn't support 3.14 yet), CPU only, so it leaves the
# graphics card to Gemma. Downloads ~160 MB: the int8 model (92 MB), the voices
# (28 MB) and the Python packages (~40 MB). English only.
# --gpu also puts it on the graphics card: onnxruntime-gpu with CUDA 12 and cuDNN 9 from
# pip (~2.5 GB) and the fp32 model (310 MB); the server then runs with --device cuda.
set -euo pipefail
gpu=0
[ "${1:-}" = "--gpu" ] && { gpu=1; shift; }
dir="${1:-$HOME/kokoro}"
mkdir -p "$dir"
cd "$dir"
uv=$(command -v uv || echo "$HOME/.local/bin/uv")
[ -x "$uv" ] || { echo "uv is missing: https://docs.astral.sh/uv/getting-started/installation/"; exit 1; }
command -v curl >/dev/null || { echo "curl is missing: install it with your distro's package manager"; exit 1; }
[ -x .venv/bin/python ] || "$uv" venv -q --python 3.12 .venv
"$uv" pip install -q --python .venv/bin/python kokoro-onnx
base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
files="kokoro-v1.0.int8.onnx voices-v1.0.bin"
if [ $gpu = 1 ]; then
  # onnxruntime and onnxruntime-gpu are the same module: only one may be installed
  "$uv" pip uninstall -q --python .venv/bin/python onnxruntime || true
  "$uv" pip install -q --python .venv/bin/python "onnxruntime-gpu[cuda,cudnn]"
  files="$files kokoro-v1.0.onnx"
fi
for f in $files; do
  [ -s "$f" ] || curl -fsSL -o "$f" "$base/$f"
done
.venv/bin/python -c 'import kokoro_onnx, onnxruntime as o; print("kokoro-onnx ready, onnxruntime", o.__version__, o.get_available_providers())'
du -sh "$dir"

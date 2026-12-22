#!/usr/bin/env bash
# Installs Caramel-2 (MLX) for the buddy's voice in WSL, on any distribution with an
# NVIDIA card. Set up in the app installs it on Windows without this. Needs git and
# uv. About 2.4 GB of model and 4 GB of Python packages, mostly CUDA libraries, in
# ~/caramel-2.
set -euo pipefail
for need in git uv; do
  command -v $need >/dev/null || { echo "$need is missing (uv: https://docs.astral.sh/uv/getting-started/installation/)"; exit 1; }
done
cd ~
[ -d caramel-2 ] || git clone https://github.com/naklecha/caramel-2.git
cd caramel-2
[ -x .venv/bin/python ] || uv venv --python 3.12 .venv
# Caramel is built for Apple's MLX; MLX's CUDA build runs it on an NVIDIA GPU.
uv pip install --python .venv/bin/python "mlx[cuda]==0.32.5" tokenizers==0.22.2 numpy==2.2.6 \
  scipy==1.15.3 soundfile==0.13.1 pyloudnorm==0.2.0 huggingface-hub==0.36.2 \
  "nvidia-cuda-runtime-cu12==12.9.*" "nvidia-cuda-cccl-cu12==12.9.*"
.venv/bin/hf download naklecha/caramel-2 config.json tokenizer.json model.safetensors \
  vocoder.safetensors voices.safetensors --local-dir weights
# MLX compiles some kernels at run time and looks for CUDA's headers under
# $CUDA_HOME/include. There's no CUDA toolkit in WSL, so gather the headers
# NVIDIA ships in its pip packages into one folder (server.py points at it).
SP=$(.venv/bin/python -c "import site; print(site.getsitepackages()[0])")
mkdir -p cuda-home/include
for d in cuda_runtime cuda_cccl cuda_nvrtc; do
  for f in "$SP"/nvidia/$d/include/*; do
    [ "$(basename "$f")" = "__init__.py" ] || ln -sfn "$f" cuda-home/include/
  done
done
echo "done. The brain starts voice/server.py with this Python when it needs it."

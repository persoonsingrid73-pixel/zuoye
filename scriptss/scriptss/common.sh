#!/usr/bin/env bash
set -euo pipefail

ROOT="/xs-train-nas/ys/Lavender/garbage/task3_3dgs_aigc"
ENV="$ROOT/.conda"
AIGC_ENV="$ROOT/.aigc"
TS_ENV="$ROOT/.threestudio"
GPU="${GPU:-0}"
GS_ITERS="${GS_ITERS:-7000}"
export ROOT ENV AIGC_ENV TS_ENV GPU GS_ITERS
export CUDA_VISIBLE_DEVICES="$GPU"
export CUDA_HOME="/usr/local/cuda-11.8"
export PATH="$TS_ENV/bin:$CUDA_HOME/bin:$ENV/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_HOME/lib64:${LD_LIBRARY_PATH:-}"
export HF_HOME="$ROOT/models/huggingface"
export TORCH_HOME="$ROOT/models/torch"
export XDG_CACHE_HOME="$ROOT/models/cache"
export U2NET_HOME="$ROOT/models/u2net"

mkdir -p "$ROOT/logs" "$HF_HOME" "$TORCH_HOME" "$XDG_CACHE_HOME" "$U2NET_HOME"

#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

GS="$ROOT/repos/gaussian-splatting"
cd "$GS"

train_scene() {
  local scene="$1" out="$2"
  if [[ -f "$out/point_cloud/iteration_${GS_ITERS}/point_cloud.ply" ]]; then
    return
  fi
  mkdir -p "$out"
  time "$ENV/bin/python" train.py \
    -s "$ROOT/data/processed/$scene" -m "$out" \
    -r 8 --eval --iterations "$GS_ITERS" --test_iterations "$GS_ITERS" \
    --save_iterations "$GS_ITERS" --quiet \
    2>&1 | tee "$ROOT/logs/3dgs_${scene}.log"
  "$ENV/bin/python" render.py -m "$out" --iteration "$GS_ITERS" --eval --skip_train \
    2>&1 | tee "$ROOT/logs/3dgs_${scene}_render.log"
  "$ENV/bin/python" metrics.py -m "$out" \
    2>&1 | tee "$ROOT/logs/3dgs_${scene}_metrics.log"
}

train_scene bonsai "$ROOT/outputs/asset_A/3dgs"
train_scene garden "$ROOT/outputs/background/3dgs"

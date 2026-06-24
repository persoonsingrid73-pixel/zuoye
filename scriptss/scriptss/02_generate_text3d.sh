#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

TS="$ROOT/repos/threestudio"
PROMPT="a small red wooden toy car, four wheels, isolated object"
SD_MODEL="stable-diffusion-v1-5/stable-diffusion-v1-5"
cd "$TS"

if [[ ! -f "$ROOT/outputs/asset_B/threestudio.done" && ! -f "$ROOT/outputs/asset_B/threestudio.failed" ]]; then
  started_at="$(date +%s)"
  if time "$TS_ENV/bin/python" launch.py \
    --config configs/dreamfusion-sd.yaml --train --gpu 0 \
    "system.prompt_processor.prompt=$PROMPT" \
    "system.prompt_processor.pretrained_model_name_or_path=$SD_MODEL" \
    "system.guidance.pretrained_model_name_or_path=$SD_MODEL" \
    "exp_root_dir=$ROOT/outputs/asset_B/threestudio" \
    trainer.max_steps=3000 trainer.val_check_interval=500 \
    data.batch_size=4 data.width=64 data.height=64 \
    2>&1 | tee "$ROOT/logs/threestudio_text3d.log"; then
    echo "$(($(date +%s) - started_at))" > "$ROOT/outputs/asset_B/threestudio_seconds.txt"
    date -u +%FT%TZ > "$ROOT/outputs/asset_B/threestudio.done"
  else
    # The Shap-E mesh remains a real text-generated fallback; keeping the
    # failure marker makes the degraded path explicit and restartable.
    date -u +%FT%TZ > "$ROOT/outputs/asset_B/threestudio.failed"
  fi
fi

ckpt="$(find "$ROOT/outputs/asset_B/threestudio" -name last.ckpt -printf '%T@ %p\n' \
  | sort -nr | head -n1 | cut -d' ' -f2-)"
trial=""
[[ -n "$ckpt" ]] && trial="$(dirname "$(dirname "$ckpt")")"
if [[ -n "$trial" ]]; then
  "$TS_ENV/bin/python" launch.py --config "$trial/configs/parsed.yaml" --export --gpu 0 \
    "resume=$ckpt" system.exporter_type=mesh-exporter \
    system.exporter.fmt=obj system.exporter.save_uv=false \
    system.geometry.isosurface_method=mc-cpu system.geometry.isosurface_resolution=192 \
    2>&1 | tee "$ROOT/logs/threestudio_export.log"
  find "$trial" -type f \( -name '*.obj' -o -name '*.mtl' -o -name '*.png' \) \
    -exec cp -f {} "$ROOT/outputs/asset_B/" \;
fi

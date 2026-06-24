#!/usr/bin/env bash
set -euo pipefail
ROOT="/xs-train-nas/ys/Lavender/garbage/task3_3dgs_aigc"

for stage in \
  00_prepare_data.sh \
  01_train_gaussians.sh \
  02b_generate_shap_e.py \
  02_generate_text3d.sh \
  03_generate_image3d.sh \
  04_build_scene.py \
  05_evaluate.py \
  export_report.py \
  06_make_manifest.sh; do
  echo "[$(date -u +%FT%TZ)] $stage"
  if [[ "$stage" == *.py ]]; then
    source "$ROOT/scripts/common.sh"
    if [[ "$stage" == "02b_generate_shap_e.py" ]]; then
      "$AIGC_ENV/bin/python" "$ROOT/scripts/$stage"
    else
      "$ENV/bin/python" "$ROOT/scripts/$stage"
    fi
  else
    bash "$ROOT/scripts/$stage"
  fi
done

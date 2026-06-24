#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

manifest="$ROOT/report/交付文件清单.txt"
checksums="$ROOT/report/关键产物_SHA256SUMS.txt"

{
  echo "生成时间（UTC）：$(date -u +%FT%TZ)"
  echo "项目根目录：$ROOT"
  echo
  for rel in \
    data/raw/garden.zip \
    data/raw/bonsai.zip \
    data/raw/single_image/rubber_duck_photo.jpg \
    outputs/asset_A/3dgs/point_cloud/iteration_${GS_ITERS}/point_cloud.ply \
    outputs/background/3dgs/point_cloud/iteration_${GS_ITERS}/point_cloud.ply \
    outputs/asset_B/shap_e_toy_car.glb \
    outputs/asset_C/rubber_duck_photo.obj \
    outputs/scene/final_scene.blend \
    outputs/scene/final_scene.mp4 \
    outputs/metrics/metrics.json \
    report/技术报告.pdf; do
    [[ -f "$ROOT/$rel" ]] && stat -c '%-12s %n' "$ROOT/$rel"
  done
  find "$ROOT/outputs/asset_B" -maxdepth 1 -type f -name '*.obj' -exec stat -c '%-12s %n' {} \;
} > "$manifest"

{
  cd "$ROOT"
  for rel in \
    outputs/asset_A/3dgs/point_cloud/iteration_${GS_ITERS}/point_cloud.ply \
    outputs/background/3dgs/point_cloud/iteration_${GS_ITERS}/point_cloud.ply \
    outputs/asset_B/shap_e_toy_car.glb \
    outputs/asset_C/rubber_duck_photo.obj \
    outputs/scene/final_scene.blend \
    outputs/scene/final_scene.mp4 \
    outputs/metrics/metrics.json \
    report/技术报告.pdf; do
    [[ -f "$rel" ]] && sha256sum "$rel"
  done
  find outputs/asset_B -maxdepth 1 -type f -name '*.obj' -print0 | sort -z | xargs -0 -r sha256sum
} > "$checksums"

echo "$manifest"
echo "$checksums"

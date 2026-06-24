#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

IM="$ROOT/repos/InstantMesh"
INPUT="$ROOT/data/raw/single_image/rubber_duck_photo.jpg"
cd "$IM"

if [[ ! -f "$ROOT/outputs/asset_C/instantmesh.done" ]]; then
  time "$AIGC_ENV/bin/python" run.py configs/instant-mesh-large.yaml "$INPUT" \
    --output_path "$ROOT/outputs/asset_C/instantmesh" --save_video --export_texmap \
    2>&1 | tee "$ROOT/logs/instantmesh.log"
  result="$ROOT/outputs/asset_C/instantmesh/instant-mesh-large"
  # Copy the mesh texture explicitly: the six-view contact sheet has the same
  # basename and must not accidentally satisfy the MTL's map_Kd reference.
  cp "$result/meshes/rubber_duck_photo.obj" "$ROOT/outputs/asset_C/"
  cp "$result/meshes/rubber_duck_photo.mtl" "$ROOT/outputs/asset_C/"
  cp "$result/meshes/rubber_duck_photo.png" "$ROOT/outputs/asset_C/"
  cp "$result/videos/rubber_duck_photo.mp4" "$ROOT/outputs/asset_C/"
  date -u +%FT%TZ > "$ROOT/outputs/asset_C/instantmesh.done"
fi

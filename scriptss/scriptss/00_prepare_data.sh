#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

cd "$ROOT"
for scene in garden bonsai; do
  if [[ ! -f "data/raw/$scene.zip" ]]; then
    wget -c -O "data/raw/$scene.zip" "https://storage.googleapis.com/gresearch/refraw360/$scene.zip"
  fi
  if [[ ! -d "data/processed/$scene/images" ]]; then
    mkdir -p "data/processed/$scene"
    unzip -q "data/raw/$scene.zip" -d "data/processed/$scene"
    # Google archives have changed their top-level layout across versions.
    nested="$(find "data/processed/$scene" -mindepth 1 -maxdepth 2 -type d -name images | head -n1 || true)"
    if [[ -n "$nested" && "$(dirname "$nested")" != "data/processed/$scene" ]]; then
      src="$(dirname "$nested")"
      cp -a "$src"/. "data/processed/$scene"/
      rm -rf "$src"
    fi
  fi
done

if [[ ! -x "third_party/blender/blender" ]]; then
  tar -xf third_party/blender-4.3.2-linux-x64.tar.xz -C third_party
  ln -sfn "$ROOT/third_party/blender-4.3.2-linux-x64" third_party/blender
fi

date -u +%FT%TZ > data/processed/.prepared

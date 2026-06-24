#!/usr/bin/env python3
from pathlib import Path
import os
import subprocess

ROOT = Path(os.environ.get("ROOT", Path(__file__).resolve().parents[1]))
ENV = Path(os.environ.get("ENV", ROOT / ".conda"))
iters = os.environ.get("GS_ITERS", "7000")

subprocess.run([
    str(ENV / "bin/python"), str(ROOT / "scripts/prepare_scene_assets.py"),
    "--root", str(ROOT), "--iteration", iters,
], check=True)
subprocess.run([
    str(ROOT / "third_party/blender/blender"), "--background", "--python",
    str(ROOT / "scripts/blender_build_scene.py"), "--", "--root", str(ROOT),
], check=True)


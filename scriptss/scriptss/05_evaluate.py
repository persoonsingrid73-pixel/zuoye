#!/usr/bin/env python3
from pathlib import Path
import json
import os
import re
import subprocess

import cv2
import numpy as np
from plyfile import PlyData
import trimesh

ROOT = Path(os.environ.get("ROOT", Path(__file__).resolve().parents[1]))
OUT = ROOT / "outputs/metrics"
OUT.mkdir(parents=True, exist_ok=True)


def gs_stats(path):
    v = PlyData.read(path)["vertex"]
    names = set(v.data.dtype.names)
    result = {"gaussians": len(v)}
    if "opacity" in names:
        opacity = 1 / (1 + np.exp(-np.asarray(v["opacity"], np.float64)))
        result.update(opacity_mean=float(opacity.mean()), opacity_p90=float(np.percentile(opacity, 90)))
    return result


def mesh_stats(path):
    scene = trimesh.load(path, force="scene", process=False)
    geoms = list(scene.geometry.values())
    return {
        "vertices": int(sum(len(g.vertices) for g in geoms)),
        "faces": int(sum(len(g.faces) for g in geoms)),
        "watertight_parts": int(sum(bool(g.is_watertight) for g in geoms)),
        "parts": len(geoms),
    }


def video_stats(path):
    cap = cv2.VideoCapture(str(path))
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return {"frames": frames, "fps": fps, "width": width, "height": height, "seconds": frames / fps if fps else 0}


def read_json_if(path):
    return json.loads(path.read_text()) if path.exists() else None


iters = int(os.environ.get("GS_ITERS", "7000"))
metrics = {
    "protocol": {
        "gs_iterations": iters,
        "seeds": {"scene_proxy": 7, "shap_e": 7, "threestudio": 0, "instantmesh": 42},
        "scene_video_fps": 24,
    },
    "asset_A": gs_stats(ROOT / f"outputs/asset_A/3dgs/point_cloud/iteration_{iters}/point_cloud.ply"),
    "background": gs_stats(ROOT / f"outputs/background/3dgs/point_cloud/iteration_{iters}/point_cloud.ply"),
    "asset_B": mesh_stats(ROOT / "outputs/scene/asset_B.glb"),
    "asset_B_shap_e": mesh_stats(ROOT / "outputs/asset_B/shap_e_toy_car.glb"),
    "asset_C": mesh_stats(ROOT / "outputs/scene/asset_C.glb"),
    "video": video_stats(ROOT / "outputs/scene/final_scene.mp4"),
    "source_metrics": {
        "bonsai_3dgs": read_json_if(ROOT / "outputs/asset_A/3dgs/results.json"),
        "garden_3dgs": read_json_if(ROOT / "outputs/background/3dgs/results.json"),
    },
}

ts_meshes = [
    p for p in (ROOT / "outputs/asset_B").glob("*.obj")
    if "shap_e" not in p.name.lower()
]
if ts_meshes:
    metrics["asset_B_threestudio"] = mesh_stats(max(ts_meshes, key=lambda p: p.stat().st_mtime))

# Pull wall-clock and peak RSS from /usr/bin/time logs when present.
for name in ["3dgs_bonsai", "3dgs_garden", "threestudio_text3d", "instantmesh"]:
    path = ROOT / f"logs/{name}.log"
    if not path.exists():
        continue
    text = path.read_text(errors="ignore")
    elapsed = re.findall(r"Elapsed \(wall clock\) time.*?:\s*([^\n]+)", text)
    if not elapsed:
        elapsed = re.findall(r"^real\s+([^\n]+)", text, flags=re.MULTILINE)
    rss = re.findall(r"Maximum resident set size \(kbytes\):\s*(\d+)", text)
    metrics.setdefault("runtime", {})[name] = {
        "elapsed": elapsed[-1].strip() if elapsed else None,
        "peak_rss_kb": int(rss[-1]) if rss else None,
    }

shap_e_time = ROOT / "outputs/asset_B/shap_e_seconds.txt"
if shap_e_time.exists():
    metrics.setdefault("runtime", {})["shap_e_text3d"] = {
        "elapsed_seconds": float(shap_e_time.read_text().strip()),
        "peak_rss_kb": None,
    }

ts_time = ROOT / "outputs/asset_B/threestudio_seconds.txt"
if ts_time.exists():
    metrics.setdefault("runtime", {}).setdefault("threestudio_text3d", {})["elapsed_seconds"] = float(ts_time.read_text().strip())

for key, log_name in [("3dgs_bonsai", "3dgs_bonsai.log"), ("3dgs_garden", "3dgs_garden.log")]:
    text = (ROOT / "logs" / log_name).read_text(errors="ignore")
    matches = re.findall(r"7000/7000 \[(\d+:\d+)<", text)
    if matches:
        metrics.setdefault("runtime", {}).setdefault(key, {})["optimization_elapsed"] = matches[-1]

(OUT / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2))
print(json.dumps(metrics, ensure_ascii=False, indent=2))

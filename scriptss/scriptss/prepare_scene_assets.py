#!/usr/bin/env python3
"""Convert 3DGS PLYs and generated meshes to compact Blender inputs."""
from pathlib import Path
import argparse
import json
import numpy as np
from plyfile import PlyData
import trimesh

C0 = 0.28209479177387814


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def gaussian_npz(src: Path, dst: Path, n: int, seed: int, layer: str):
    metadata = {}
    p = PlyData.read(src)["vertex"].data
    names = set(p.dtype.names)
    xyz = np.stack([p["x"], p["y"], p["z"]], axis=1).astype(np.float32)
    if {"f_dc_0", "f_dc_1", "f_dc_2"} <= names:
        rgb = np.stack([p[f"f_dc_{i}"] for i in range(3)], axis=1) * C0 + 0.5
    elif {"red", "green", "blue"} <= names:
        rgb = np.stack([p["red"], p["green"], p["blue"]], axis=1) / 255.0
    else:
        rgb = np.full_like(xyz, 0.6)
    rgb = np.clip(rgb, 0, 1).astype(np.float32)
    opacity = sigmoid(np.asarray(p["opacity"], np.float32)) if "opacity" in names else np.ones(len(xyz), np.float32)
    good = np.isfinite(xyz).all(1) & np.isfinite(rgb).all(1) & (opacity > 0.03)
    xyz, rgb, opacity = xyz[good], rgb[good], opacity[good]

    if layer == "bonsai":
        # Isolate the foreground asset in an actual held-out COLMAP camera,
        # then retain that camera frame as the local object frame.  This avoids
        # treating the bicycle, room walls and far background as part of A.
        camera = json.loads((src.parents[2] / "cameras.json").read_text())[0]
        rotation = np.asarray(camera["rotation"], np.float32)  # camera -> world
        position = np.asarray(camera["position"], np.float32)
        q = (xyz - position) @ rotation  # world -> camera, row-vector form
        u = camera["fx"] * q[:, 0] / q[:, 2] + camera["width"] * 0.5
        v = camera["fy"] * q[:, 1] / q[:, 2] + camera["height"] * 0.5
        foreground = (
            (q[:, 2] > 3.2) & (q[:, 2] < 7.0)
            & (u > 1100) & (u < 2250) & (v > 180) & (v < 1850)
        )
        metadata["foreground_isolation"] = {
            "camera": camera["img_name"],
            "pixel_box_full_resolution": [1100, 180, 2250, 1850],
            "camera_depth_range": [3.2, 7.0],
        }
        xyz, rgb, opacity, q = xyz[foreground], rgb[foreground], opacity[foreground], q[foreground]
        # Camera X is object horizontal, camera depth supplies true parallax,
        # and negative camera Y is physical up.
        xyz = np.stack([q[:, 0], q[:, 2], -q[:, 1]], axis=1)
    rng = np.random.default_rng(seed)
    if len(xyz) > n:
        prob = opacity / opacity.sum()
        idx = rng.choice(len(xyz), size=n, replace=False, p=prob)
        xyz, rgb, opacity = xyz[idx], rgb[idx], opacity[idx]

    # Robust centering and PCA alignment. A global similarity transform is the
    # explicit bridge between unrelated COLMAP coordinate frames.
    lo, hi = np.percentile(xyz, [2, 98], axis=0)
    keep = ((xyz >= lo) & (xyz <= hi)).all(1)
    core = xyz[keep]
    center = np.median(core, axis=0)
    if layer == "bonsai":
        vh = np.eye(3, dtype=np.float32)
    else:
        _, _, vh = np.linalg.svd(core[:: max(1, len(core)//50000)] - center, full_matrices=False)
    xyz = (xyz - center) @ vh.T
    scale = np.percentile(np.linalg.norm(xyz, axis=1), 96)
    xyz /= max(scale, 1e-6)
    if layer == "garden":
        xyz *= 9.0
    else:
        xyz *= 1.35
    # 4x4x4 RGB cube: 64 material bins retain scene color while keeping the
    # Blender graph tractable.
    color_bin = np.clip((rgb * 3.999).astype(np.uint8), 0, 3)
    color_bin = color_bin[:, 0] * 16 + color_bin[:, 1] * 4 + color_bin[:, 2]
    np.savez_compressed(dst, xyz=xyz.astype(np.float32), rgb=rgb, opacity=opacity, color_bin=color_bin)
    return {
        "source": str(src), "points": int(len(xyz)), "center": center.tolist(),
        "scale": float(scale), **metadata,
    }


def normalize_mesh(src: Path, dst: Path):
    loaded = trimesh.load(src, force="scene", process=False)
    scene = loaded if isinstance(loaded, trimesh.Scene) else trimesh.Scene(loaded)
    bounds = scene.bounds
    center = bounds.mean(axis=0)
    extent = float(np.max(bounds[1] - bounds[0]))
    tf = np.eye(4)
    tf[:3, 3] = -center
    scene.apply_transform(tf)
    scene.apply_scale(2.0 / max(extent, 1e-8))
    scene.export(dst)
    faces = sum(len(g.faces) for g in scene.geometry.values() if hasattr(g, "faces"))
    verts = sum(len(g.vertices) for g in scene.geometry.values() if hasattr(g, "vertices"))
    return {"source": str(src), "vertices": int(verts), "faces": int(faces)}


def latest(root: Path, patterns):
    out = []
    for pat in patterns:
        out.extend(root.rglob(pat))
    return max(out, key=lambda p: p.stat().st_mtime) if out else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--iteration", type=int, default=7000)
    args = ap.parse_args()
    root = args.root
    scene_dir = root / "outputs/scene"
    scene_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for key, rel, n in [
        ("garden", f"outputs/background/3dgs/point_cloud/iteration_{args.iteration}/point_cloud.ply", 100_000),
        ("bonsai", f"outputs/asset_A/3dgs/point_cloud/iteration_{args.iteration}/point_cloud.ply", 40_000),
    ]:
        manifest[key] = gaussian_npz(root / rel, scene_dir / f"{key}_points.npz", n, 7, key)

    b_root = root / "outputs/asset_B"
    b = latest(b_root / "threestudio", ["*.obj", "*.glb", "*.ply"])
    if b is None:
        b = latest(b_root, ["*.glb", "*.obj", "*.ply"])
    c = latest(root / "outputs/asset_C", ["*.obj", "*.glb", "*.ply"])
    if b is None or c is None:
        raise FileNotFoundError(f"missing generated mesh: B={b}, C={c}")
    manifest["asset_B"] = normalize_mesh(b, scene_dir / "asset_B.glb")
    manifest["asset_C"] = normalize_mesh(c, scene_dir / "asset_C.glb")
    (scene_dir / "asset_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

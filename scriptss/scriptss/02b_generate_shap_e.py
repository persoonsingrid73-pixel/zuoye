#!/usr/bin/env python3
"""Generate a deterministic text-to-3D baseline and a portable GLB.

The primary B result is threestudio/SDS. Shap-E is retained as an independently
generated fallback so scene construction is never blocked by an SDS run.
"""
from pathlib import Path
import os
import time

ROOT = Path(os.environ.get("ROOT", Path(__file__).resolve().parents[1]))
OUT = ROOT / "outputs/asset_B"
OUT.mkdir(parents=True, exist_ok=True)
ply_path = OUT / "shap_e_toy_car.ply"
glb_path = OUT / "shap_e_toy_car.glb"

if not ply_path.exists():
    import torch
    from shap_e.diffusion.gaussian_diffusion import diffusion_from_config
    from shap_e.diffusion.sample import sample_latents
    from shap_e.models.download import load_config, load_model
    from shap_e.util.notebooks import decode_latent_mesh

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.manual_seed(7)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(7)
    prompt = "a small red wooden toy car, four wheels, isolated object"
    cache = str(ROOT / "models/shap_e")
    start = time.time()
    xm = load_model("transmitter", device=device, cache_dir=cache)
    model = load_model("text300M", device=device, cache_dir=cache)
    diffusion = diffusion_from_config(load_config("diffusion", cache_dir=cache))
    latents = sample_latents(
        batch_size=1,
        model=model,
        diffusion=diffusion,
        guidance_scale=15.0,
        model_kwargs=dict(texts=[prompt]),
        progress=True,
        clip_denoised=True,
        use_fp16=True,
        use_karras=True,
        karras_steps=64,
        sigma_min=1e-3,
        sigma_max=160,
        s_churn=0,
    )
    mesh = decode_latent_mesh(xm, latents[0]).tri_mesh()
    with ply_path.open("wb") as f:
        mesh.write_ply(f)
    (OUT / "shap_e_seconds.txt").write_text(f"{time.time()-start:.3f}\n")

if not glb_path.exists():
    import trimesh
    scene = trimesh.load(ply_path, force="scene")
    scene.export(glb_path)

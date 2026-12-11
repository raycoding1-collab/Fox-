#!/usr/bin/env python3
"""Generate Option A White Fox 3D base meshes from the Gate 1 orthographic turnaround
using tencent/Hunyuan3D-2mv (hunyuan3d-dit-v2-mv-turbo) on CPU (GitHub Actions 16 GB RAM).

Takes 4 pixel-aligned orthographic turnaround views (front, back, left, mirrored-right),
cleanly masks out floor props (kabuto & katana), removes studio backdrop to RGBA, and
exports high-resolution sculpted .glb meshes (`fox_full_character_base.glb` and
`fox_head_hires_base.glb`) to build/fox_meshes/ for upload to GitHub Release `assets-fox-base-v1`.
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw
from hy3dgen.rembg import BackgroundRemover
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_fox_mesh_trellis import prepare_inputs  # noqa: E402  (clean-plate prop removal)


def _prepare_rgba_view(
    src: Path,
    dst: Path,
    rembg: BackgroundRemover,
    box_norm: tuple[float, float, float, float],
    mirror: bool = False,
    mask_rects_norm: list[tuple[float, float, float, float]] | None = None,
    size: int = 512,
) -> Image.Image:
    """Mask floor props to studio gray, crop, pad square, remove background -> clean RGBA."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    bg_pixel = im.getpixel((10, 10))

    if mask_rects_norm:
        draw = ImageDraw.Draw(im)
        for rx0, ry0, rx1, ry1 in mask_rects_norm:
            draw.rectangle(
                [int(rx0 * w), int(ry0 * h), int(rx1 * w), int(ry1 * h)],
                fill=bg_pixel,
            )

    x0, y0, x1, y1 = (
        int(box_norm[0] * w),
        int(box_norm[1] * h),
        int(box_norm[2] * w),
        int(box_norm[3] * h),
    )
    crop = im.crop((x0, y0, x1, y1))
    if mirror:
        crop = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    side = max(crop.size) + 64
    canvas = Image.new("RGB", (side, side), bg_pixel)
    canvas.paste(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    canvas = canvas.resize((size, size), Image.Resampling.LANCZOS)

    rgba = rembg(canvas)
    dst.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(dst)
    return rgba


def _generate_one(
    pipeline,
    rembg: BackgroundRemover,
    tdir: Path,
    out_dir: Path,
    mode: str,
    octree_res: int,
    steps: int,
    seed: int,
    num_chunks: int = 8000,
) -> dict:
    prep_dir = out_dir / f"inputs_{mode}"
    clean = prepare_inputs(tdir, out_dir / "clean_inputs")  # props painted out with a per-row clean plate
    if mode == "head_hires":
        img = _prepare_rgba_view(clean["head"], prep_dir / "head_closeup.png", rembg, (0.0, 0.0, 1.0, 1.0))
    else:
        img = _prepare_rgba_view(clean["front"], prep_dir / "front.png", rembg, (0.10, 0.08, 0.92, 0.92))

    t0 = time.monotonic()
    print(f"[{mode}] Running Hunyuan3D-2mini-turbo on CPU (steps={steps}, octree={octree_res}, seed={seed})...", flush=True)
    with torch.no_grad():
        mesh = pipeline(
            image=img,
            num_inference_steps=steps,
            octree_resolution=octree_res,
            num_chunks=num_chunks,
            generator=torch.manual_seed(seed),
            output_type="trimesh",
        )[0]
    elapsed = time.monotonic() - t0

    glb_path = out_dir / f"fox_{mode}_base.glb"
    mesh.export(str(glb_path))
    stats = {
        "mode": mode,
        "output_glb": glb_path.name,
        "size_mb": round(glb_path.stat().st_size / (1024 * 1024), 3),
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "watertight": bool(mesh.is_watertight),
        "bounds_min": [round(float(x), 4) for x in mesh.bounds[0]],
        "bounds_max": [round(float(x), 4) for x in mesh.bounds[1]],
        "elapsed_sec": round(elapsed, 2),
        "steps": steps,
        "octree_resolution": octree_res,
        "seed": seed,
    }
    print(f"[{mode}] DONE in {elapsed:.1f}s -> {glb_path} ({stats['vertices']} verts, {stats['faces']} faces, {stats['size_mb']} MB)", flush=True)
    gc.collect()
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="CPU Hunyuan3D-2mini-turbo fox base mesh generator")
    parser.add_argument("--turnaround-dir", default="qa/evidence/gate-1")
    parser.add_argument("--out-dir", default="build/fox_meshes")
    parser.add_argument("--modes", default="head_hires,full_character")
    parser.add_argument("--octree-res", type=int, default=224)
    parser.add_argument("--steps", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--subfolder", default="hunyuan3d-dit-v2-mini-turbo")
    parser.add_argument("--num-chunks", type=int, default=8000)
    parser.add_argument("--flashvdm", action="store_true", help="Enable FlashVDM (CUDA-oriented; empty volumes seen on CPU)")
    args = parser.parse_args()

    torch.set_num_threads(max(1, torch.get_num_threads()))
    dtype = torch.float32
    print(f"CPU threads={torch.get_num_threads()}, dtype={dtype}", flush=True)

    rembg = BackgroundRemover()
    print("Loading tencent/Hunyuan3D-2mini (hunyuan3d-dit-v2-mini-turbo)...", flush=True)
    pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        "tencent/Hunyuan3D-2mini",
        subfolder=args.subfolder,
        device="cpu",
        dtype=dtype,
        use_safetensors=True,
        variant="fp16",
    )
    if args.flashvdm:
        pipeline.enable_flashvdm(enabled=True, mc_algo="mc", replace_vae=True)
    pipeline.to("cpu", dtype)

    tdir = Path(args.turnaround_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "model": f"tencent/Hunyuan3D-2mini ({args.subfolder}{' + flashvdm' if args.flashvdm else ', standard VAE decode'})",
        "dtype": str(dtype),
        "meshes": [],
    }
    for mode in [m.strip() for m in args.modes.split(",") if m.strip()]:
        report["meshes"].append(
            _generate_one(pipeline, rembg, tdir, out_dir, mode, args.octree_res, args.steps, args.seed, args.num_chunks)
        )

    (out_dir / "generation_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("ALL MESHES COMPLETE:", json.dumps(report, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

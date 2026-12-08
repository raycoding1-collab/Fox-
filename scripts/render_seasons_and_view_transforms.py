#!/usr/bin/env python3
"""Render 4-season (Spring/Summer/Autumn/Winter) comparisons across AgX and ACES 2.0.

Used for:
  - Phase 1 Gate 1: Independent Layer C critic evaluation of AgX vs ACES 2.0 across all four seasons.
  - Phase 2 Gate 2: Visual verification of 4-season environment lighting, tree states, water, and lantern.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import bpy

SEASON_FRAMES = [
    ("spring", 288),
    ("summer", 1152),
    ("autumn", 2016),
    ("winter", 2880),
]


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render 4 seasons in AgX and/or ACES 2.0")
    parser.add_argument("--camera", default="qa_wide")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--transforms", default="AgX,ACES 2.0")
    parser.add_argument("--out-dir", required=True)
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    scene = bpy.context.scene
    tx_dir = (REPO_ROOT / "build" / "tx_cache").resolve()
    tx_dir.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.texture_cache_directory = str(tx_dir)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.denoising_prefilter = "ACCURATE"
    scene.render.use_overwrite = True
    scene.render.use_placeholder = False

    cam = bpy.data.objects.get(args.camera)
    if cam is None:
        raise RuntimeError(f"Camera not found: {args.camera}")
    scene.camera = cam

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    transforms = [t.strip() for t in args.transforms.split(",") if t.strip()]

    records = []
    for sname, frame in SEASON_FRAMES:
        scene.frame_set(frame)
        # Render Cycles once per season, then save display-referred PNGs through each view transform!
        # Since Cycles renders in scene-referred linear ACEScg, switching view_transform on Render Result
        # produces an exact, noise-matched apple-to-apple AgX vs ACES 2.0 comparison at 1x render cost!
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        elapsed = time.monotonic() - t0

        rr = bpy.data.images["Render Result"]

        # Save linear ACEScg EXR for Layer A checks
        exr_path = out_dir / f"{sname}_f{frame:04d}.exr"
        scene.render.image_settings.file_format = "OPEN_EXR"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "16"
        scene.render.image_settings.exr_codec = "ZIP"
        rr.save_render(filepath=str(exr_path), scene=scene)

        saved_pngs = {}
        for vt in transforms:
            slug = vt.lower().replace(" ", "_").replace(".", "_")
            scene.view_settings.view_transform = vt
            png_path = out_dir / f"{sname}_f{frame:04d}_{slug}.png"
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGB"
            scene.render.image_settings.color_depth = "16"
            rr.save_render(filepath=str(png_path), scene=scene)
            saved_pngs[vt] = png_path.name

        records.append({
            "season": sname,
            "frame": frame,
            "camera": args.camera,
            "elapsed_sec": round(elapsed, 2),
            "exr": exr_path.name,
            "pngs": saved_pngs,
        })
        print(f"Rendered {sname} (f{frame}) in {elapsed:.1f}s -> {saved_pngs}")

    (out_dir / "season_render_meta.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

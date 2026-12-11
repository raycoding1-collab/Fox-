#!/usr/bin/env python3
"""Headless QA camera render driver for Blender 5.2.5 LTS."""

import argparse
import json
import resource
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import bpy
from scene.config import QA_CAMERAS


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render QA cameras headless (EXR + PNG)")
    parser.add_argument("--cameras", default="all", help="'all' or comma-separated camera names")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--frame", type=int, default=1)
    parser.add_argument("--view-transform", default="AgX", choices=["AgX", "ACES 2.0"])
    parser.add_argument("--seed-offset", type=int, default=0)
    parser.add_argument("--skip-exr", action="store_true", help="Only write PNG output")
    parser.add_argument("--motion-blur", default="false", help="true/false: 180-degree shutter (final film setting)")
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
    scene.cycles.seed = args.seed_offset
    scene.view_settings.view_transform = args.view_transform
    scene.render.use_motion_blur = str(args.motion_blur).lower() in ("1", "true", "yes")
    scene.render.motion_blur_shutter = 0.5
    scene.render.motion_blur_position = "CENTER"
    scene.frame_set(args.frame)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cam_names = list(QA_CAMERAS.keys()) if args.cameras == "all" else [c.strip() for c in args.cameras.split(",") if c.strip()]
    results = []

    for cam_name in cam_names:
        cam_obj = bpy.data.objects.get(cam_name)
        if cam_obj is None or cam_obj.type != "CAMERA":
            raise RuntimeError(f"Camera not found in scene: {cam_name}")

        scene.camera = cam_obj
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        elapsed = time.monotonic() - t0

        render_result = bpy.data.images["Render Result"]
        stem = f"{cam_name}_f{args.frame:04d}"

        png_path = out_dir / f"{stem}.png"
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = "8"
        render_result.save_render(filepath=str(png_path), scene=scene)

        exr_path = None
        if not args.skip_exr:
            exr_path = out_dir / f"{stem}.exr"
            scene.render.image_settings.file_format = "OPEN_EXR"
            scene.render.image_settings.color_mode = "RGBA"
            scene.render.image_settings.color_depth = "16"
            scene.render.image_settings.exr_codec = "ZIP"
            render_result.save_render(filepath=str(exr_path), scene=scene)

        peak_rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
        results.append({
            "camera": cam_name,
            "frame": args.frame,
            "width": args.width,
            "height": args.height,
            "samples": args.samples,
            "view_transform": args.view_transform,
            "elapsed_sec": round(elapsed, 3),
            "peak_rss_mb": round(peak_rss_mb, 2),
            "png": png_path.name,
            "exr": exr_path.name if exr_path else None,
        })
        print(f"Rendered {cam_name} ({args.width}x{args.height} @ {args.samples} spp) in {elapsed:.2f}s | peak RSS {peak_rss_mb:.1f} MB")

    meta = {
        "blender_version": bpy.app.version_string,
        "working_space": bpy.data.colorspace.working_space,
        "view_transform": args.view_transform,
        "peak_rss_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 * 1024.0), 4),
        "renders": results,
    }
    meta_path = out_dir / "render_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Saved render metadata to {meta_path}")


if __name__ == "__main__":
    main()

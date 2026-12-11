#!/usr/bin/env python3
"""Resumable frame-chunk renderer for GitHub Actions render.yml rounds."""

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


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render a contiguous frame range resumably")
    parser.add_argument("--camera", default="qa_wide")
    parser.add_argument("--frame-start", type=int, required=True)
    parser.add_argument("--frame-end", type=int, required=True)
    parser.add_argument("--width", type=int, default=3840)
    parser.add_argument("--height", type=int, default=2160)
    parser.add_argument("--samples", type=int, default=128)
    parser.add_argument("--view-transform", default="AgX", choices=["AgX", "ACES 2.0"])
    parser.add_argument("--tile-size", type=int, default=1024)
    parser.add_argument("--exr-every", type=int, default=24, help="Also save linear EXR every Nth frame")
    parser.add_argument("--motion-blur", default="false",
                        help="true/false: physical 180-degree shutter motion blur (camera + objects)")
    parser.add_argument("--persistent-data", default="true",
                        help="true/false: keep static scene data between frames (faster contiguous chunks)")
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
    scene.cycles.use_animated_seed = True
    scene.cycles.tile_size = args.tile_size
    scene.view_settings.view_transform = args.view_transform

    # Physical shutter: 180-degree (0.5 frame) centred on the frame, like a cine camera at 24 fps / 1/48 s
    scene.render.use_motion_blur = str(args.motion_blur).lower() in ("1", "true", "yes")
    scene.render.motion_blur_shutter = 0.5
    scene.render.motion_blur_position = "CENTER"
    scene.render.use_persistent_data = str(args.persistent_data).lower() in ("1", "true", "yes")

    # Resumable safety settings (Section 5.4)
    scene.render.use_overwrite = False
    scene.render.use_placeholder = True

    cam_obj = bpy.data.objects.get(args.camera)
    if cam_obj is None:
        raise RuntimeError(f"Camera not found: {args.camera}")
    scene.camera = cam_obj

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    exr_dir = out_dir / "exr_stills"
    exr_dir.mkdir(parents=True, exist_ok=True)

    rendered = []
    skipped = []
    for frame in range(args.frame_start, args.frame_end + 1):
        png_path = out_dir / f"frame_{frame:05d}.png"
        if png_path.exists() and png_path.stat().st_size > 0:
            skipped.append(frame)
            continue

        # Create placeholder before rendering for crash-safe resumability
        png_path.touch()
        scene.frame_set(frame)
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        elapsed = time.monotonic() - t0

        rr = bpy.data.images["Render Result"]
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = "16"
        rr.save_render(filepath=str(png_path), scene=scene)

        if args.exr_every > 0 and ((frame - args.frame_start) % args.exr_every == 0):
            exr_path = exr_dir / f"frame_{frame:05d}.exr"
            scene.render.image_settings.file_format = "OPEN_EXR"
            scene.render.image_settings.color_mode = "RGBA"
            scene.render.image_settings.color_depth = "16"
            scene.render.image_settings.exr_codec = "ZIP"
            rr.save_render(filepath=str(exr_path), scene=scene)

        rendered.append({"frame": frame, "elapsed_sec": round(elapsed, 3)})
        print(f"Frame {frame:05d} rendered in {elapsed:.2f}s")

    peak_rss_gb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 * 1024.0), 4)
    meta = {
        "camera": args.camera,
        "frame_start": args.frame_start,
        "frame_end": args.frame_end,
        "width": args.width,
        "height": args.height,
        "samples": args.samples,
        "motion_blur": bool(scene.render.use_motion_blur),
        "persistent_data": bool(scene.render.use_persistent_data),
        "rendered_count": len(rendered),
        "skipped_count": len(skipped),
        "peak_rss_gb": peak_rss_gb,
        "frames": rendered,
    }
    (out_dir / "chunk_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Chunk complete: {len(rendered)} rendered, {len(skipped)} skipped | peak RSS {peak_rss_gb:.3f} GB")


if __name__ == "__main__":
    main()

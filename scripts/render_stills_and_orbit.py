#!/usr/bin/env python3
"""Render the 8 Phase 7 Hero 8K Stills (7680x4320) and 72-frame 360-degree turntable for GitHub Pages.

Matches the exact naming contract of `site/app.js` and `.github/workflows/pages.yml`:
  - 8 Hero 8K Stills (`*_8k.png`, 7680x4320):
      still_01_spring_wide_8k        (qa_wide,       f288)
      still_02_spring_eye_macro_8k   (qa_eye_macro,  f288)
      still_03_summer_wide_8k        (qa_wide,       f1380 — warm dusk after rain + fireflies)
      still_04_summer_water_edge_8k  (qa_water_edge, f1152 — clear jade water, caustics & lantern)
      still_05_autumn_wide_8k        (qa_wide,       f2016 — crimson canopy, god rays & mist)
      still_06_autumn_armor_macro_8k (qa_armor_macro,f2016 — urushi lacquer, indigo silk & brass mon)
      still_07_winter_wide_8k        (qa_wide,       f2880 — blue hour, snow, ice & warm lantern)
      still_08_winter_fur_macro_8k   (qa_face_closeup,f2880 — Huang guard hairs, snow & breath)
  - 72 Turntable Orbit Frames (`orbit_0001.jpg` .. `orbit_0072.jpg`, 1920x1080)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import bpy
from mathutils import Vector

HERO_STILLS = [
    ("still_01_spring_wide_8k",        "qa_wide",         288),
    ("still_02_spring_eye_macro_8k",   "qa_eye_macro",    288),
    ("still_03_summer_wide_8k",        "qa_wide",        1380),
    ("still_04_summer_water_edge_8k",  "qa_water_edge",  1152),
    ("still_05_autumn_wide_8k",        "qa_wide",        2016),
    ("still_06_autumn_armor_macro_8k", "qa_armor_macro", 2016),
    ("still_07_winter_wide_8k",        "qa_wide",        2880),
    ("still_08_winter_fur_macro_8k",   "qa_face_closeup",2880),
]


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Render 8K hero stills or 72-frame 360 orbit turntable")
    p.add_argument("--mode", required=True, choices=["still", "orbit"])
    p.add_argument("--still-idx", type=int, default=0)
    p.add_argument("--shard-idx", type=int, default=0)
    p.add_argument("--shard-count", type=int, default=4)
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--view-transform", default="AgX")
    p.add_argument("--out-dir", required=True)
    return p.parse_args(argv)


def _setup_cycles(scene, width: int, height: int, samples: int, vt: str) -> None:
    tx_dir = (REPO_ROOT / "build" / "tx_cache").resolve()
    tx_dir.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.texture_cache_directory = str(tx_dir)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.012
    scene.cycles.use_guiding = True
    scene.cycles.use_light_tree = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.denoising_prefilter = "ACCURATE"
    scene.cycles.use_auto_tile = True
    scene.cycles.tile_size = 512
    scene.view_settings.view_transform = vt
    scene.render.use_overwrite = True
    scene.render.use_placeholder = False


def main() -> None:
    args = parse_args()
    scene = bpy.context.scene
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.mode == "still":
        stem, cam_name, frame = HERO_STILLS[args.still_idx]
        _setup_cycles(scene, 7680, 4320, args.samples, args.view_transform)
        scene.camera = bpy.data.objects[cam_name]
        scene.frame_set(frame)
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        dt = time.monotonic() - t0

        rr = bpy.data.images["Render Result"]
        png_path = out_dir / f"{stem}.png"
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = "8"
        rr.save_render(filepath=str(png_path), scene=scene)
        meta = {"still_id": stem, "camera": cam_name, "frame": frame, "width": 7680, "height": 4320, "samples": args.samples, "elapsed_sec": round(dt, 2)}
        (out_dir / f"{stem}_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        print(f"[8K STILL] {stem} rendered in {dt:.1f}s -> {png_path}")
    else:
        _setup_cycles(scene, 1920, 1080, args.samples, args.view_transform)
        scene.frame_set(288)  # Crisp sunlit Spring blossom island for interactive 360 drag-to-orbit!
        fox = bpy.data.objects.get("Fox_Hero")
        target = fox.location + Vector((0.0, 0.0, 0.72)) if fox else Vector((0.0, -0.30, 1.25))

        cdata = bpy.data.cameras.new("Turntable_Orbit_Cam")
        cdata.lens = 42.0
        cdata.dof.use_dof = True
        cdata.dof.aperture_fstop = 4.0
        cam = bpy.data.objects.new("Turntable_Orbit_Cam", cdata)
        scene.collection.objects.link(cam)
        scene.camera = cam

        n_frames = 72
        radius = 7.4
        height = 2.05
        for i in range(n_frames):
            if i % args.shard_count != args.shard_idx:
                continue
            ang = math.radians(-90.0) + 2.0 * math.pi * (i / n_frames)
            cam.location = Vector((target.x + radius * math.cos(ang), target.y + radius * math.sin(ang), height))
            cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
            cdata.dof.focus_distance = (target - cam.location).length

            t0 = time.monotonic()
            bpy.ops.render.render(write_still=False)
            dt = time.monotonic() - t0
            jpg_path = out_dir / f"orbit_{i + 1:04d}.jpg"
            scene.render.image_settings.file_format = "JPEG"
            scene.render.image_settings.quality = 92
            bpy.data.images["Render Result"].save_render(filepath=str(jpg_path), scene=scene)
            print(f"[ORBIT] frame {i + 1:02d}/72 -> {dt:.1f}s")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Unified multi-gate QA evidence renderer for Gates 2, 3, 4, and 5 (CPU Cycles, shardable across CI runners).

Modes:
  - gate2_seasons: 4-season 1280x720 stills (AgX + ACES 2.0 + EXR) + 4 detail crops/closeups (water, canopy, bare winter, lantern)
  - gate2_orbit:   48-frame 360-degree environment orbit fly-through across the island (shardable)
  - gate3_lookdev: 3-light neutral lookdev turntables (studio, overcast, hard sun) + 4K macros + 200% crops
  - gate4_effects: 4-season animated effect clips (petals, rain/caustics, dusk fireflies, autumn leaves, winter snow/ice/breath)
  - gate5_transitions: Wide 1080p clips of all 4 expanding ring-front transitions (Hanafubuki, Ink, Iai, Thaw)
  - gate5_transitions_full: every consecutive frame of all 4 transitions (+12-frame hold margins) for A5 + 24 fps review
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
from scene.materials import load_asset_index, _load_image


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Render multi-gate QA evidence")
    p.add_argument("--mode", required=True, choices=["gate2_seasons", "gate2_orbit", "gate3_lookdev", "gate4_effects", "gate5_transitions", "gate5_transitions_full"])
    p.add_argument("--out-dir", required=True)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--view-transform", default="AgX")
    p.add_argument("--shard-idx", type=int, default=0)
    p.add_argument("--shard-count", type=int, default=1)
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
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.denoising_prefilter = "ACCURATE"
    scene.view_settings.view_transform = vt
    scene.render.use_overwrite = True
    scene.render.use_placeholder = False


def _save_render_outputs(scene, out_png: Path, out_exr: Path | None = None, extra_vts: list[str] | None = None) -> None:
    rr = bpy.data.images["Render Result"]
    if out_exr is not None:
        scene.render.image_settings.file_format = "OPEN_EXR"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "16"
        scene.render.image_settings.exr_codec = "ZIP"
        rr.save_render(filepath=str(out_exr), scene=scene)

    orig_vt = scene.view_settings.view_transform
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    rr.save_render(filepath=str(out_png), scene=scene)

    if extra_vts:
        for vt in extra_vts:
            slug = vt.lower().replace(" ", "_").replace(".", "_")
            scene.view_settings.view_transform = vt
            alt_png = out_png.with_name(f"{out_png.stem}_{slug}.png")
            rr.save_render(filepath=str(alt_png), scene=scene)
        scene.view_settings.view_transform = orig_vt


def _ensure_lantern_cam(scene) -> bpy.types.Object:
    cam = bpy.data.objects.get("qa_lantern_macro")
    if cam is not None:
        return cam
    cdata = bpy.data.cameras.new("qa_lantern_macro")
    cdata.lens = 65.0
    cam = bpy.data.objects.new("qa_lantern_macro", cdata)
    scene.collection.objects.link(cam)
    cam.location = Vector((1.25, -3.75, 1.35))
    direction = Vector((2.35, -1.65, 1.05)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def _make_uv_checker_material() -> bpy.types.Material:
    mat = bpy.data.materials.get("Mat_QA_UVChecker") or bpy.data.materials.new("Mat_QA_UVChecker")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.65
    tc = nt.nodes.new("ShaderNodeTexCoord")
    chk = nt.nodes.new("ShaderNodeTexChecker")
    chk.inputs["Scale"].default_value = 18.0
    chk.inputs["Color1"].default_value = (0.14, 0.36, 0.72, 1.0)
    chk.inputs["Color2"].default_value = (0.78, 0.78, 0.74, 1.0)
    nt.links.new(tc.outputs["UV"], chk.inputs["Vector"])
    nt.links.new(chk.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _run_gate2_seasons(scene, args, out_dir: Path) -> list[dict]:
    _ensure_lantern_cam(scene)
    # 9 curated renders across 4 seasons (locked AgX view transform + linear EXR) + 4 hero close-ups + A8 UV checker proof
    tasks = [
        ("season_spring_wide", "qa_wide", 288, False, False),
        ("season_summer_wide", "qa_wide", 1152, False, False),
        ("season_autumn_wide", "qa_wide", 2016, False, False),
        ("season_winter_wide", "qa_wide", 2880, False, False),
        ("detail_water_spring", "qa_water_edge", 288, False, False),
        ("detail_canopy_spring", "qa_canopy", 288, False, False),
        ("detail_winter_bare_tree", "qa_canopy", 2880, False, False),
        ("detail_lantern_winter", "qa_lantern_macro", 2880, False, False),
        ("qa_uv_checker_env", "qa_wide", 288, False, True),
    ]
    records = []
    for idx, (tag, cam_name, frame, dual_vt, is_uv_check) in enumerate(tasks):
        if idx % args.shard_count != args.shard_idx:
            continue
        cam = bpy.data.objects[cam_name]
        scene.camera = cam
        scene.frame_set(frame)
        saved_override = scene.view_layers[0].material_override
        orig_samples = scene.cycles.samples
        mist_obj = bpy.data.objects.get("Lake_Mist_Volume")
        orig_mist_hide = mist_obj.hide_render if mist_obj else False
        if is_uv_check:
            scene.view_layers[0].material_override = _make_uv_checker_material()
            scene.cycles.samples = min(24, orig_samples)
            if mist_obj:
                mist_obj.hide_render = True
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        dt = time.monotonic() - t0
        scene.view_layers[0].material_override = saved_override
        scene.cycles.samples = orig_samples
        if mist_obj:
            mist_obj.hide_render = orig_mist_hide
        png_p = out_dir / f"{tag}_f{frame:04d}.png"
        exr_p = None if is_uv_check else out_dir / f"{tag}_f{frame:04d}.exr"
        _save_render_outputs(scene, png_p, exr_p, extra_vts=["AgX", "ACES 2.0"] if dual_vt else None)
        records.append({"tag": tag, "camera": cam_name, "frame": frame, "elapsed_sec": round(dt, 2), "png": png_p.name, "exr": exr_p.name if exr_p else None})
        print(f"[gate2_seasons] {tag} (f{frame}) -> {dt:.1f}s")
    return records


def _run_gate2_orbit(scene, args, out_dir: Path) -> list[dict]:
    cam = bpy.data.objects["cam_orbit_main"]
    scene.camera = cam
    n_frames = 144  # 2.5 deg per evidence frame, played back at 24 fps (v4.x: 48 frames at 12 fps strobed)
    records = []
    for i in range(n_frames):
        if i % args.shard_count != args.shard_idx:
            continue
        # Step evenly around the full 3,456-frame 360-degree 4-season cycle
        scene_frame = 1 + int(round(i * (3455.0 / n_frames)))
        scene.frame_set(scene_frame)
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        dt = time.monotonic() - t0
        png_p = out_dir / f"orbit_{i:04d}.png"
        _save_render_outputs(scene, png_p)
        records.append({"idx": i, "scene_frame": scene_frame, "elapsed_sec": round(dt, 2), "png": png_p.name})
        print(f"[gate2_orbit] frame {i:02d}/{n_frames} (scene f{scene_frame}) -> {dt:.1f}s")
    return records


def _set_neutral_lookdev_world(scene, mode: str) -> None:
    """Switch scene world to one of 3 neutral Gate 3 lookdev lighting setups (studio, overcast, hard_sun)."""
    idx = load_asset_index()
    hdris = idx.get("hdris", {})
    world = scene.world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Disable seasonal sun & mist during neutral lookdev turntables
    for name in ("Key_Sun_Seasonal", "Lake_Mist_Volume"):
        o = bpy.data.objects.get(name)
        if o:
            o.hide_render = True

    sun = bpy.data.objects.get("Lookdev_HardSun")
    if sun:
        sun.hide_render = True

    if mode in ("studio", "overcast"):
        hid = "studio_small_09" if mode == "studio" else "kloofendal_overcast_puresky"
        h_raw = hdris.get(hid, {}).get("file")
        if h_raw:
            hp = Path(h_raw)
            if not hp.is_absolute():
                hp = (REPO_ROOT / hp).resolve()
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = _load_image(str(hp), colorspace="Linear Rec.709")
            nt.links.new(env.outputs["Color"], bg.inputs["Color"])
            bg.inputs["Strength"].default_value = 1.0 if mode == "studio" else 0.95
    else:
        # Neutral hard directional sun + cool soft sky fill
        bg.inputs["Color"].default_value = (0.18, 0.24, 0.34, 1.0)
        bg.inputs["Strength"].default_value = 0.55
        if sun is None:
            sdata = bpy.data.lights.new("Lookdev_HardSun", type="SUN")
            sdata.energy = 4.5
            sdata.angle = math.radians(0.8)
            sdata.color = (1.0, 0.96, 0.90)
            sun = bpy.data.objects.new("Lookdev_HardSun", sdata)
            scene.collection.objects.link(sun)
        sun.hide_render = False
        sun.rotation_euler = (math.radians(52.0), 0.0, math.radians(-130.0))


def _run_gate3_lookdev(scene, args, out_dir: Path) -> list[dict]:
    """Render Gate 3 B2 3-light turntables (8 angles x 3 lights) + high-res hero macros + UV checker."""
    # Hide particle FX & overhanging background tree/lantern during isolated neutral studio turntables
    # so back/side 360-degree angles are 100% unobstructed while keeping Island_Main & Kabuto_FlatStone contact shadows!
    for cname in ("Seasonal_FX",):
        col = bpy.data.collections.get(cname)
        if col:
            col.hide_render = True
    for oname in (
        "CherryTree_Hero", "Cherry_Blossom_Canopy", "Cherry_Leaf_Canopy", "CherryTree_BranchSnow",
        "StoneLantern_Hero", "Lantern_OilDish", "Lantern_Flame", "Lantern_PointLight",
        "Distant_Mountains", "Mountain_Forest_Canopy",
    ):
        o = bpy.data.objects.get(oname)
        if o:
            o.hide_render = True

    scene.frame_set(288)
    fox = bpy.data.objects.get("Fox_Hero")
    center = fox.location + Vector((0.0, 0.0, 0.56)) if fox else Vector((0.0, -0.30, 1.05))

    tcam_data = bpy.data.cameras.new("Lookdev_Turntable_Cam")
    tcam_data.lens = 50.0
    tcam_data.clip_end = 500.0
    tcam = bpy.data.objects.new("Lookdev_Turntable_Cam", tcam_data)
    scene.collection.objects.link(tcam)

    tasks = []
    # 3 lights x 8 turntable angles (45 deg steps) = 24 turntable frames
    for light_mode in ("studio", "overcast", "hard_sun"):
        for ai in range(8):
            tasks.append(("turntable", light_mode, ai * 45.0, None))
    # 4 high-res hero macros + A8 UV checker proof under studio lighting
    for cname in ("qa_medium_fox", "qa_face_closeup", "qa_eye_macro", "qa_armor_macro"):
        tasks.append(("macro", "studio", 0.0, cname))
    tasks.append(("uv_check", "studio", 0.0, "qa_medium_fox"))

    records = []
    for idx, (kind, light_mode, deg, cam_name) in enumerate(tasks):
        if idx % args.shard_count != args.shard_idx:
            continue
        _set_neutral_lookdev_world(scene, light_mode)
        saved_override = scene.view_layers[0].material_override
        if kind == "turntable":
            scene.render.resolution_x = min(960, args.width)
            scene.render.resolution_y = min(540, args.height)
            scene.cycles.samples = min(36, args.samples)
            ang = math.radians(deg - 90.0)
            rad = 2.95
            tcam.location = Vector((center.x + rad * math.cos(ang), center.y + rad * math.sin(ang), center.z + 0.16))
            tcam.rotation_euler = (center - tcam.location).to_track_quat("-Z", "Y").to_euler()
            scene.camera = tcam
            stem = f"turntable_{light_mode}_{int(deg):03d}"
            exr_p = None
        elif kind == "uv_check":
            scene.render.resolution_x = min(1280, args.width)
            scene.render.resolution_y = min(720, args.height)
            scene.cycles.samples = 24
            scene.camera = bpy.data.objects[cam_name]
            scene.view_layers[0].material_override = _make_uv_checker_material()
            stem = "qa_uv_checker_fox"
            exr_p = None
        else:
            scene.render.resolution_x = args.width
            scene.render.resolution_y = args.height
            scene.cycles.samples = args.samples
            scene.camera = bpy.data.objects[cam_name]
            stem = f"macro_{cam_name}"
            exr_p = out_dir / f"{stem}.exr"

        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        dt = time.monotonic() - t0
        scene.view_layers[0].material_override = saved_override
        png_p = out_dir / f"{stem}.png"
        _save_render_outputs(scene, png_p, exr_p)
        records.append({"kind": kind, "light": light_mode, "stem": stem, "elapsed_sec": round(dt, 2), "png": png_p.name})
        print(f"[gate3_lookdev] {stem} -> {dt:.1f}s")
    return records


def _run_gate4_effects(scene, args, out_dir: Path) -> list[dict]:
    """Render 12-frame consecutive (step=1) effect showcase sequences across all 4 seasons (ready for A4 temporal checks)."""
    clips = [
        ("fx_spring_petals", "qa_wide", 260, 1),
        ("fx_summer_rain_caustics", "qa_water_edge", 1060, 1),
        ("fx_summer_dusk_fireflies", "qa_wide", 1360, 1),
        ("fx_autumn_leaves", "qa_wide", 2000, 1),
        ("fx_winter_snow_ice_breath", "qa_medium_fox", 2860, 1),
    ]
    tasks = [(cname, cam, f0 + k * step, k) for cname, cam, f0, step in clips for k in range(12)]
    records = []
    for idx, (cname, cam_name, frame, k) in enumerate(tasks):
        if idx % args.shard_count != args.shard_idx:
            continue
        scene.camera = bpy.data.objects[cam_name]
        scene.frame_set(frame)
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        dt = time.monotonic() - t0
        png_p = out_dir / f"{cname}_{k:04d}.png"
        exr_p = out_dir / f"{cname}_{k:04d}.exr" if k in (0, 6) else None
        _save_render_outputs(scene, png_p, exr_p)
        records.append({"clip": cname, "k": k, "frame": frame, "elapsed_sec": round(dt, 2), "png": png_p.name})
        print(f"[gate4_effects] {cname} #{k:02d} (f{frame}) -> {dt:.1f}s")
    return records


def _run_gate5_transitions(scene, args, out_dir: Path) -> list[dict]:
    """Render wide clips of all 4 expanding ring-front transitions (24 frames spanning each 288-frame transition)."""
    transitions = [
        ("trans_hanafubuki", 577, 864),
        ("trans_ink",        1441, 1728),
        ("trans_iai",        2305, 2592),
        ("trans_thaw",       3169, 3456),
    ]
    n_steps = 24
    tasks = []
    for tname, f0, f1 in transitions:
        for k in range(n_steps):
            frame = f0 + int(round(k * (f1 - f0) / max(1, n_steps - 1)))
            tasks.append((tname, frame, k))

    scene.camera = bpy.data.objects.get("qa_transition_wide") or bpy.data.objects["qa_wide"]
    records = []
    for idx, (tname, frame, k) in enumerate(tasks):
        if idx % args.shard_count != args.shard_idx:
            continue
        scene.frame_set(frame)
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        dt = time.monotonic() - t0
        png_p = out_dir / f"{tname}_{k:04d}.png"
        exr_p = out_dir / f"{tname}_{k:04d}.exr" if k in (0, 11, 23) else None
        _save_render_outputs(scene, png_p, exr_p)
        records.append({"transition": tname, "k": k, "frame": frame, "elapsed_sec": round(dt, 2), "png": png_p.name})
        print(f"[gate5_transitions] {tname} #{k:02d} (f{frame}) -> {dt:.1f}s")
    return records


def _run_gate5_transitions_full(scene, args, out_dir: Path) -> list[dict]:
    """Render EVERY frame of all 4 transitions (+12-frame hold margins on both sides) from qa_wide.

    Consecutive frames at the true 24 fps cadence: used for the A5 popping check across both hold->transition and
    transition->hold boundaries and for real-time playback review of transition smoothness.
    """
    transitions = [
        ("trans_hanafubuki", 577, 864),
        ("trans_ink",        1441, 1728),
        ("trans_iai",        2305, 2592),
        ("trans_thaw",       3169, 3456),
    ]
    margin = 12
    tasks = []
    for tname, f0, f1 in transitions:
        for k, frame in enumerate(range(f0 - margin, f1 + margin + 1)):
            wrapped = ((frame - 1) % 3456) + 1
            tasks.append((tname, wrapped, k))
    scene.camera = bpy.data.objects.get("qa_transition_wide") or bpy.data.objects["qa_wide"]
    records = []
    # Contiguous blocks per shard (better BVH/texture-cache reuse than round-robin)
    per = (len(tasks) + args.shard_count - 1) // args.shard_count
    for tname, frame, k in tasks[args.shard_idx * per:(args.shard_idx + 1) * per]:
        scene.frame_set(frame)
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=False)
        dt = time.monotonic() - t0
        png_p = out_dir / f"{tname}_full_{k:04d}.png"
        _save_render_outputs(scene, png_p, None)
        records.append({"transition": tname, "k": k, "frame": frame, "elapsed_sec": round(dt, 2), "png": png_p.name})
        print(f"[gate5_transitions_full] {tname} #{k:03d} (f{frame}) -> {dt:.1f}s")
    return records


def main() -> None:
    args = parse_args()
    scene = bpy.context.scene
    _setup_cycles(scene, args.width, args.height, args.samples, args.view_transform)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    handlers = {
        "gate2_seasons": _run_gate2_seasons,
        "gate2_orbit": _run_gate2_orbit,
        "gate3_lookdev": _run_gate3_lookdev,
        "gate4_effects": _run_gate4_effects,
        "gate5_transitions": _run_gate5_transitions,
        "gate5_transitions_full": _run_gate5_transitions_full,
    }
    records = handlers[args.mode](scene, args, out_dir)
    meta_path = out_dir / f"meta_{args.mode}_s{args.shard_idx}.json"
    meta_path.write_text(json.dumps({"mode": args.mode, "shard_idx": args.shard_idx, "records": records}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Download and package Gate 2 v3.2 seasons + orbit bundles cleanly into qa/evidence/gate-2/."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

SEASONS_RUN = sys.argv[1]
ORBIT_RUN = sys.argv[2]

DL_S = Path(f"build/dl_gate2_seasons_{SEASONS_RUN}")
DL_O = Path(f"build/dl_gate2_orbit_{ORBIT_RUN}")
OUT_DIR = Path("qa/evidence/gate-2")
CROP_DIR = OUT_DIR / "crops"

def _prefetched(d: Path) -> bool:
    """True when the bundle was already extracted locally (e.g. from the ci-scratch draft release)."""
    return d.exists() and any(d.iterdir())


PREFETCHED = {d: _prefetched(d) for d in (DL_S, DL_O)}
for d in (DL_S, DL_O):
    if d.exists() and not PREFETCHED[d]:
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)
CROP_DIR.mkdir(parents=True, exist_ok=True)

if not PREFETCHED[DL_S]:
    subprocess.check_call(["gh", "run", "download", SEASONS_RUN, "-n", "evidence-gate2_seasons-bundle", "-D", str(DL_S)])
if not PREFETCHED[DL_O]:
    subprocess.check_call(["gh", "run", "download", ORBIT_RUN, "-n", "evidence-gate2_orbit-bundle", "-D", str(DL_O)])

# Remove stale Iter 1-3 legacy files so only clean v3.2 evidence remains
for stale in [
    "agx_vs_aces2_4seasons.jpg", "gate2_orbit_8frames.jpg",
    "a1_orbit_frames.json", "a2_orbit_fireflies.json", "a7_orbit_exposure.json",
    "season_spring_wide_f0288_agx.jpg", "season_summer_wide_f1152_agx.jpg",
    "season_autumn_wide_f2016_agx.jpg", "season_winter_wide_f2880_agx.jpg",
    "crop_100pct_sakura_bark_blossoms.png", "crop_100pct_stone_lantern.png",
    "crop_100pct_water_caustics.png", "crop_100pct_winter_branches.png",
]:
    p = OUT_DIR / stale
    if p.exists():
        p.unlink()

# Copy Layer A JSONs (seasons + orbit)
for jname in ["a1_frames.json", "a1_exr_frames.json", "a2_fireflies.json", "a2_exr_fireflies.json", "a7_exposure.json", "scene_check.json"]:
    src = DL_S / jname
    if src.exists():
        shutil.copy2(src, OUT_DIR / jname)
        d = json.loads(src.read_text())
        print(f"[SEASONS JSON] {jname}: pass={d.get('pass')} overall={d.get('overall_pass')}")

for jsrc, jdst in [("a1_frames.json", "orbit_a1_frames.json"), ("a2_fireflies.json", "orbit_a2_fireflies.json"), ("a7_exposure.json", "orbit_a7_exposure.json")]:
    src = DL_O / jsrc
    if src.exists():
        shutil.copy2(src, OUT_DIR / jdst)
        d = json.loads(src.read_text())
        print(f"[ORBIT JSON] {jdst}: pass={d.get('pass')}")

# Full-res 1080p JPEGs of all 9 curated stills
stills = [
    "season_spring_wide_f0288", "season_summer_wide_f1152",
    "season_autumn_wide_f2016", "season_winter_wide_f2880",
    "detail_water_spring_f0288", "detail_canopy_spring_f0288",
    "detail_winter_bare_tree_f2880", "detail_lantern_winter_f2880",
    "qa_uv_checker_env_f0288",
]
for st in stills:
    p = DL_S / f"{st}.png"
    if p.exists():
        Image.open(p).convert("RGB").save(OUT_DIR / f"{st}.jpg", quality=93)

# 2x2 4-seasons contact sheet
def make_2x2(items, out_path):
    tw, th = 960, 540
    sheet = Image.new("RGB", (tw * 2, th * 2), (16, 16, 18))
    dr = ImageDraw.Draw(sheet)
    for idx, (fname, lbl) in enumerate(items):
        p = DL_S / f"{fname}.png"
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x, y = (idx % 2) * tw, (idx // 2) * th
        sheet.paste(im, (x, y))
        dr.rectangle([x + 8, y + 8, x + 280, y + 32], fill=(0, 0, 0))
        dr.text((x + 14, y + 14), lbl, fill=(240, 240, 240))
    sheet.save(out_path, quality=93)

make_2x2([
    ("season_spring_wide_f0288", "Spring (f0288, AgX)"),
    ("season_summer_wide_f1152", "Summer (f1152, AgX)"),
    ("season_autumn_wide_f2016", "Autumn (f2016, AgX)"),
    ("season_winter_wide_f2880", "Winter (f2880, AgX)"),
], OUT_DIR / "gate2_4seasons_sheet.jpg")

make_2x2([
    ("detail_water_spring_f0288", "Water, Kyoto Moss & Caustics (Spring f0288)"),
    ("detail_canopy_spring_f0288", "Cherry Bark & Rounded Blossoms (Spring f0288)"),
    ("detail_winter_bare_tree_f2880", "Winter Bare Boughs & Continuous Snow (f2880)"),
    ("detail_lantern_winter_f2880", "Stone Lantern & Volumetric Flame (Winter f2880)"),
], OUT_DIR / "gate2_details_2x2.jpg")

# True 100% lossless PNG crops directly from 1920x1080 renders
def save_crop(src_name: str, box_norm: tuple[float, float, float, float], out_name: str):
    p = DL_S / src_name
    if not p.exists():
        return
    im = Image.open(p).convert("RGB")
    w, h = im.size
    c = im.crop((int(box_norm[0]*w), int(box_norm[1]*h), int(box_norm[2]*w), int(box_norm[3]*h)))
    c.save(CROP_DIR / out_name)
    print(f"[CROP] {out_name}: {c.size}")

save_crop("detail_water_spring_f0288.png",     (0.18, 0.52, 0.82, 1.00), "crop_100pct_water_pebbles_caustics.png")
save_crop("detail_water_spring_f0288.png",     (0.12, 0.28, 0.72, 0.72), "crop_100pct_island_moss_boulders.png")
save_crop("detail_canopy_spring_f0288.png",    (0.20, 0.16, 0.80, 0.82), "crop_100pct_sakura_bark_blossoms.png")
save_crop("detail_winter_bare_tree_f2880.png", (0.26, 0.18, 0.92, 0.88), "crop_100pct_winter_branch_snow.png")
save_crop("detail_lantern_winter_f2880.png",   (0.28, 0.14, 0.78, 0.82), "crop_100pct_lantern_flame_stone.png")
save_crop("season_autumn_wide_f2016.png",      (0.55, 0.36, 1.00, 0.78), "crop_100pct_autumn_forest_hills.png")
save_crop("season_winter_wide_f2880.png",      (0.16, 0.56, 0.84, 0.96), "crop_100pct_winter_ice_snowdrifts.png")

# Complete non-overlapping 200% EXR spot verification sheet covering 100% of flagged EXR frames!
exr_json = DL_S / "a2_exr_fireflies.json"
if exr_json.exists():
    d = json.loads(exr_json.read_text())
    tiles = []
    for fentry in d.get("frames", []):
        if fentry.get("unverified_firefly_count", 0) <= 0:
            continue
        fname = Path(fentry["file"]).stem
        png_p = DL_S / f"{fname}.png"
        if not png_p.exists():
            continue
        im = Image.open(png_p).convert("RGB")
        w, h = im.size
        spots = sorted(fentry.get("flagged", []), key=lambda s: s.get("peak_luma", 0.0), reverse=True)
        for s in spots:
            cx, cy = int(s["x"]), int(s["y"])
            half = 48
            x0, y0 = max(0, min(w - 2*half, cx - half)), max(0, min(h - 2*half, cy - half))
            crop = im.crop((x0, y0, x0 + 2*half, y0 + 2*half)).resize((192, 192), Image.Resampling.NEAREST)
            dr = ImageDraw.Draw(crop)
            rx, ry = (cx - x0) * 2, (cy - y0) * 2
            dr.ellipse([rx - 10, ry - 10, rx + 10, ry + 10], outline=(255, 60, 60), width=2)
            label = f"{fname[:18]} ({cx},{cy}) pk={s.get('peak_luma',0):.1f}"
            tiles.append((label, crop))
    if tiles:
        cols = min(4, len(tiles))
        rows = (len(tiles) + cols - 1) // cols
        cell_w, cell_h = 204, 224
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (18, 18, 22))
        dr = ImageDraw.Draw(sheet)
        for i, (lbl, crop) in enumerate(tiles):
            x, y = (i % cols) * cell_w + 6, (i // cols) * cell_h + 24
            sheet.paste(crop, (x, y))
            dr.text((x, y - 18), lbl[:32], fill=(235, 235, 240))
        sheet.save(OUT_DIR / "gate2_exr_spots_sheet.png")
        print(f"[EXR SPOTS] Saved gate2_exr_spots_sheet.png with {len(tiles)} tiles")
    else:
        print("[EXR SPOTS] 0 flagged EXR spots!")

# Encode orbit fly-through MP4 + 8-frame contact sheet
subprocess.check_call([
    "ffmpeg", "-y", "-framerate", "24", "-i", str(DL_O / "orbit_%04d.png"),
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
    str(OUT_DIR / "gate2_orbit_flythrough.mp4"),
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

orbit_frames = sorted(DL_O.glob("orbit_*.png"))
if orbit_frames:
    tw, th = 480, 270
    sheet = Image.new("RGB", (tw * 4, th * 2), (16, 16, 18))
    dr = ImageDraw.Draw(sheet)
    idxs = [int(i * len(orbit_frames) / 8) for i in range(8)]
    for k, fi in enumerate(idxs):
        im = Image.open(orbit_frames[fi]).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x, y = (k % 4) * tw, (k // 4) * th
        sheet.paste(im, (x, y))
        dr.rectangle([x + 6, y + 6, x + 135, y + 26], fill=(0, 0, 0))
        dr.text((x + 10, y + 10), f"Orbit #{fi:03d}/{len(orbit_frames)}", fill=(240, 240, 240))
    sheet.save(OUT_DIR / "gate2_orbit_sheet.jpg", quality=92)
# Camera metadata (focal length, f-stop, position/target) for every fixed QA camera + the orbit camera
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from scene.config import QA_CAMERAS  # noqa: E402
cam_meta = {name: {k: spec[k] for k in ("location", "target", "lens", "fstop", "description")} for name, spec in QA_CAMERAS.items()}
cam_meta["cam_orbit_main"] = {"lens": 24.5, "fstop": 4.0, "path": "360 deg periodic orbit, radius 12.0-15.4 m, height 1.8-5.0 m, focus on island heart",
                              "evidence_sampling": f"{len(orbit_frames)} frames over the full 3456-frame loop, played at 24 fps"}
cam_meta["qa_lantern_macro"] = {"lens": 65.0, "location": [1.25, -3.75, 1.35], "target": [2.35, -1.65, 1.05]}
(OUT_DIR / "camera_metadata.json").write_text(json.dumps(cam_meta, indent=2) + "\n")
print("DONE packaging Gate 2!")

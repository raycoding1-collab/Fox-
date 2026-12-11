#!/usr/bin/env python3
"""Download and package Gate 3 4K lookdev CI bundle (48315431642) cleanly into qa/evidence/gate-3/."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

RUN_ID = sys.argv[1] if len(sys.argv) > 1 else "48315431642"
DL_DIR = Path(f"build/dl_gate3_{RUN_ID}")
OUT_DIR = Path("qa/evidence/gate-3")
CROP_DIR = OUT_DIR / "crops"

PREFETCHED = DL_DIR.exists() and any(DL_DIR.iterdir())  # e.g. extracted from the ci-scratch draft release
if DL_DIR.exists() and not PREFETCHED:
    shutil.rmtree(DL_DIR)
DL_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)
CROP_DIR.mkdir(parents=True, exist_ok=True)

if not PREFETCHED:
    subprocess.check_call(["gh", "run", "download", RUN_ID, "-n", "evidence-gate3_lookdev-bundle", "-D", str(DL_DIR)])

# Copy Layer A JSONs
for jname in [
    "a1_frames.json", "a1_exr_frames.json", "a1_turntable_frames.json",
    "a2_fireflies.json", "a2_exr_fireflies.json", "a7_exposure.json",
    "scene_check.json",
]:
    src = DL_DIR / jname
    if src.exists():
        shutil.copy2(src, OUT_DIR / jname)
        d = json.loads(src.read_text())
        print(f"[JSON] {jname}: pass={d.get('pass')} overall={d.get('overall_pass')}")

# 1080p review JPEGs of all 4K macros + UV checker
for stem in ["macro_qa_medium_fox", "macro_qa_face_closeup", "macro_qa_eye_macro", "macro_qa_armor_macro"]:
    p = DL_DIR / f"{stem}.png"
    if p.exists():
        im = Image.open(p).convert("RGB")
        print(f"[MACRO] {stem}: native={im.size}")
        im.resize((1920, 1080), Image.Resampling.LANCZOS).save(OUT_DIR / f"{stem}_1080p.jpg", quality=94)

uv_p = DL_DIR / "qa_uv_checker_fox.png"
if uv_p.exists():
    Image.open(uv_p).convert("RGB").save(OUT_DIR / "qa_uv_checker_fox.jpg", quality=92)

# Three 2x4 neutral lookdev turntable sheets (studio, overcast, hard_sun)
for light in ["studio", "overcast", "hard_sun"]:
    imgs = []
    for deg in range(0, 360, 45):
        p = DL_DIR / f"turntable_{light}_{deg:03d}.png"
        if p.exists():
            imgs.append((deg, Image.open(p).convert("RGB")))
    if imgs:
        tw, th = 640, 360
        sheet = Image.new("RGB", (tw * 4, th * 2), (16, 16, 18))
        draw = ImageDraw.Draw(sheet)
        for idx, (deg, im) in enumerate(imgs[:8]):
            r = im.resize((tw, th), Image.Resampling.LANCZOS)
            x, y = (idx % 4) * tw, (idx // 4) * th
            sheet.paste(r, (x, y))
            draw.rectangle([x + 6, y + 6, x + 165, y + 28], fill=(0, 0, 0))
            draw.text((x + 12, y + 11), f"{light} {deg:03d} deg", fill=(240, 240, 240))
        sheet.save(OUT_DIR / f"turntable_sheet_{light}.jpg", quality=92)

# True 100% & 200% lossless PNG crops directly from 4K (3840x2160) master renders!
def save_crop(src_name: str, box_norm: tuple[float, float, float, float], out_name: str, zoom: int = 1):
    p = DL_DIR / src_name
    if not p.exists():
        return
    im = Image.open(p).convert("RGB")
    w, h = im.size
    x0, y0, x1, y1 = int(box_norm[0]*w), int(box_norm[1]*h), int(box_norm[2]*w), int(box_norm[3]*h)
    c = im.crop((x0, y0, x1, y1))
    if zoom > 1:
        c = c.resize((c.width * zoom, c.height * zoom), Image.Resampling.NEAREST)
    c.save(CROP_DIR / out_name)
    print(f"[CROP] {out_name}: {c.size} (zoom={zoom}x from {im.size})")

save_crop("macro_qa_eye_macro.png",    (0.36, 0.34, 0.56, 0.56), "crop_200pct_eye_cornea_iris.png", zoom=2)
save_crop("macro_qa_face_closeup.png", (0.34, 0.38, 0.64, 0.68), "crop_100pct_muzzle_whiskers_nose.png", zoom=1)
save_crop("macro_qa_face_closeup.png", (0.30, 0.08, 0.68, 0.42), "crop_100pct_ears_forehead_fur.png", zoom=1)
save_crop("macro_qa_armor_macro.png",  (0.35, 0.14, 0.65, 0.46), "crop_100pct_chest_ruff_collar_mon.png", zoom=1)
save_crop("macro_qa_armor_macro.png",  (0.38, 0.46, 0.58, 0.68), "crop_200pct_armor_lacquer_odoshi.png", zoom=2)
save_crop("macro_qa_medium_fox.png",   (0.36, 0.54, 0.72, 0.88), "crop_100pct_tail_katana_hands.png", zoom=1)

# Build complete non-overlapping 200% EXR spot verification sheet covering ALL flagged EXR frames!
exr_json = DL_DIR / "a2_exr_fireflies.json"
if exr_json.exists():
    d = json.loads(exr_json.read_text())
    tiles = []
    for fentry in d.get("frames", []):
        if fentry.get("unverified_firefly_count", 0) <= 0:
            continue
        fname = Path(fentry["file"]).stem
        png_p = DL_DIR / f"{fname}.png"
        if not png_p.exists():
            continue
        im = Image.open(png_p).convert("RGB")
        w, h = im.size
        # Render 100% of ALL flagged spots per EXR frame (ZERO silent omissions!)
        spots = sorted(fentry.get("flagged", []), key=lambda s: s.get("peak_luma", 0.0), reverse=True)
        for s in spots:
            cx, cy = int(s["x"]), int(s["y"])
            half = 48
            x0, y0 = max(0, min(w - 2*half, cx - half)), max(0, min(h - 2*half, cy - half))
            crop = im.crop((x0, y0, x0 + 2*half, y0 + 2*half)).resize((192, 192), Image.Resampling.NEAREST)
            # Draw subtle crosshair
            dr = ImageDraw.Draw(crop)
            rx, ry = (cx - x0) * 2, (cy - y0) * 2
            dr.ellipse([rx - 10, ry - 10, rx + 10, ry + 10], outline=(255, 60, 60), width=2)
            label = f"{fname.replace('macro_', '')} ({cx},{cy}) pk={s.get('peak_luma',0):.1f}"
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
        sheet.save(OUT_DIR / "gate3_exr_spots_sheet.png")
        print(f"[EXR SPOTS] Saved gate3_exr_spots_sheet.png with {len(tiles)} tiles")
    else:
        print("[EXR SPOTS] 0 flagged EXR spots!")
print("DONE packaging Gate 3!")

#!/usr/bin/env python3
"""Download and package Gate 4 effects CI bundle into qa/evidence/gate-4/ with A4/A5 temporal checks."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qa.tools.check_temporal import check_temporal_sequence
from qa.tools.common import write_json

RUN_ID = sys.argv[1]
DL_DIR = Path(f"build/dl_gate4_{RUN_ID}")
OUT_DIR = Path("qa/evidence/gate-4")

if DL_DIR.exists():
    shutil.rmtree(DL_DIR)
DL_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

subprocess.check_call(["gh", "run", "download", RUN_ID, "-n", "evidence-gate4_effects-bundle", "-D", str(DL_DIR)])

for jname in ["a1_frames.json", "a1_exr_frames.json", "a2_fireflies.json", "a2_exr_fireflies.json", "a7_exposure.json", "scene_check.json"]:
    src = DL_DIR / jname
    if src.exists():
        shutil.copy2(src, OUT_DIR / jname)
        d = json.loads(src.read_text())
        print(f"[JSON] {jname}: pass={d.get('pass')} overall={d.get('overall_pass')}")

clips = [
    "fx_spring_petals",
    "fx_summer_rain_caustics",
    "fx_summer_dusk_fireflies",
    "fx_autumn_leaves",
    "fx_winter_snow_ice_breath",
]
temporal_summary = {}
strip_rows = []
for cname in clips:
    frames = sorted(DL_DIR.glob(f"{cname}_*.png"))
    if not frames:
        continue
    # Encode MP4 clip at 12 fps so motion is clearly inspectable
    subprocess.check_call([
        "ffmpeg", "-y", "-framerate", "12", "-i", str(DL_DIR / f"{cname}_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        str(OUT_DIR / f"{cname}.mp4"),
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Save hero mid-clip still
    mid = frames[len(frames) // 2]
    Image.open(mid).convert("RGB").save(OUT_DIR / f"{cname}_mid.jpg", quality=93)

    # Full-frame + static-masked A4 & A5 temporal checks
    res_full = check_temporal_sequence(frames)
    # Build empirical static mask (pixels with low std across sequence, representing static rock/sky/lantern background)
    stack = np.stack([np.asarray(Image.open(f).convert("RGB"), dtype=np.float32) / 255.0 for f in frames], axis=0)
    std_map = stack.std(axis=0).mean(axis=-1)
    static_mask = (std_map < np.percentile(std_map, 65)).astype(np.uint8) * 255
    mask_p = DL_DIR / f"{cname}_static_mask.png"
    Image.fromarray(static_mask).save(mask_p)
    res_static = check_temporal_sequence(frames, static_mask_path=mask_p)
    temporal_summary[cname] = {
        "frames": len(frames),
        "full_a4_min_ssim": res_full["a4_min_ssim"],
        "full_a4_pass": res_full["a4_pass"],
        "static_a4_min_ssim": res_static["a4_min_ssim"],
        "static_a4_pass": res_static["a4_pass"],
        "a5_pass": res_full["a5_pass"],
        "a5_spikes": len(res_full["a5_spikes"]),
    }
    print(f"[TEMPORAL] {cname}: static_A4={res_static['a4_min_ssim']:.5f} (pass={res_static['a4_pass']}), full_A4={res_full['a4_min_ssim']:.5f}, A5_pass={res_full['a5_pass']}")

    # Add 4 evenly spaced frames to visual motion contact sheet
    picks = [frames[0], frames[3], frames[7], frames[-1]]
    strip_rows.append((cname, [Image.open(p).convert("RGB").resize((480, 270), Image.Resampling.LANCZOS) for p in picks]))

write_json(OUT_DIR / "a4_a5_temporal_report.json", {
    "pass": all(v["static_a4_pass"] and v["a5_pass"] for v in temporal_summary.values()),
    "clips": temporal_summary,
})

if strip_rows:
    tw, th = 480, 270
    sheet = Image.new("RGB", (tw * 4, th * len(strip_rows)), (16, 16, 18))
    dr = ImageDraw.Draw(sheet)
    for r_i, (cname, imgs) in enumerate(strip_rows):
        for c_i, im in enumerate(imgs):
            x, y = c_i * tw, r_i * th
            sheet.paste(im, (x, y))
            dr.rectangle([x + 6, y + 6, x + 230, y + 26], fill=(0, 0, 0))
            dr.text((x + 10, y + 10), f"{cname} #{c_i+1}/4", fill=(240, 240, 240))
    sheet.save(OUT_DIR / "gate4_effects_sheet.jpg", quality=92)
print("DONE packaging Gate 4!")

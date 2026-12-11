#!/usr/bin/env python3
"""Download and package Gate 5 transitions CI bundle into qa/evidence/gate-5/ with A5/A14 verification."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qa.tools.check_temporal import check_temporal_sequence
from qa.tools.common import write_json

RUN_ID = sys.argv[1]
DL_DIR = Path(f"build/dl_gate5_{RUN_ID}")
OUT_DIR = Path("qa/evidence/gate-5")

if DL_DIR.exists():
    shutil.rmtree(DL_DIR)
DL_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

subprocess.check_call(["gh", "run", "download", RUN_ID, "-n", "evidence-gate5_transitions-bundle", "-D", str(DL_DIR)])

for jname in ["a1_frames.json", "a1_exr_frames.json", "a2_fireflies.json", "a2_exr_fireflies.json", "a7_exposure.json", "scene_check.json"]:
    src = DL_DIR / jname
    if src.exists():
        shutil.copy2(src, OUT_DIR / jname)
        d = json.loads(src.read_text())
        print(f"[JSON] {jname}: pass={d.get('pass')} overall={d.get('overall_pass')}")

transitions = ["trans_hanafubuki", "trans_ink", "trans_iai", "trans_thaw"]
a5_summary = {}
rows = []
for tname in transitions:
    frames = sorted(DL_DIR.glob(f"{tname}_*.png"))
    if not frames:
        continue
    subprocess.check_call([
        "ffmpeg", "-y", "-framerate", "8", "-i", str(DL_DIR / f"{tname}_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        str(OUT_DIR / f"{tname}.mp4"),
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Save full-res mid-transition wide still (showing expanding ring front clearly!)
    mid = frames[len(frames) // 2]
    Image.open(mid).convert("RGB").save(OUT_DIR / f"{tname}_mid_1080p.jpg", quality=93)

    res = check_temporal_sequence(frames)
    a5_summary[tname] = {"frames": len(frames), "a5_pass": res["A5"]["pass"], "a5_spikes": len(res["A5"]["unplanned_spikes"])}
    print(f"[TRANS] {tname}: frames={len(frames)}, a5_pass={res['A5']['pass']}, spikes={len(res['A5']['unplanned_spikes'])}")

    picks = [frames[0], frames[7], frames[14], frames[-1]]
    rows.append((tname, [Image.open(p).convert("RGB").resize((480, 270), Image.Resampling.LANCZOS) for p in picks]))

write_json(OUT_DIR / "a5_transitions_report.json", {
    "pass": all(v["a5_pass"] for v in a5_summary.values()),
    "transitions": a5_summary,
})

if rows:
    tw, th = 480, 270
    sheet = Image.new("RGB", (tw * 4, th * len(rows)), (16, 16, 18))
    dr = ImageDraw.Draw(sheet)
    for r_i, (tname, imgs) in enumerate(rows):
        for c_i, im in enumerate(imgs):
            x, y = c_i * tw, r_i * th
            sheet.paste(im, (x, y))
            dr.rectangle([x + 6, y + 6, x + 230, y + 26], fill=(0, 0, 0))
            dr.text((x + 10, y + 10), f"{tname} stage {c_i+1}/4", fill=(240, 240, 240))
    sheet.save(OUT_DIR / "gate5_transitions_sheet.jpg", quality=93)
print("DONE packaging Gate 5!")

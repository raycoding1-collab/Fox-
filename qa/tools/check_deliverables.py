#!/usr/bin/env python3
"""Layer D — Deliverable verification checks (D1 master film encodes, D2 8x 8K hero stills)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qa.tools.check_exposure import check_exposure
from qa.tools.check_fireflies import check_fireflies
from qa.tools.check_frames import check_frames
from qa.tools.common import write_json


def _ffprobe_video(path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames",
        "-of", "json", str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)
    return data["streams"][0]


def check_d1_film(h265_path: Path, h264_path: Path, expected_frames: int = 3456) -> dict:
    s_hevc = _ffprobe_video(h265_path)
    s_h264 = _ffprobe_video(h264_path)

    hevc_ok = (
        s_hevc.get("codec_name") == "hevc"
        and "10" in s_hevc.get("pix_fmt", "")
        and int(s_hevc.get("width", 0)) == 3840
        and int(s_hevc.get("height", 0)) == 2160
        and s_hevc.get("r_frame_rate") in ("24/1", "24")
        and int(s_hevc.get("nb_read_frames", 0)) == expected_frames
    )
    h264_ok = (
        s_h264.get("codec_name") == "h264"
        and int(s_h264.get("width", 0)) == 3840
        and int(s_h264.get("height", 0)) == 2160
        and s_h264.get("r_frame_rate") in ("24/1", "24")
        and int(s_h264.get("nb_read_frames", 0)) == expected_frames
    )
    return {
        "check_id": "D1",
        "name": "Master film deliverables (H.265 10-bit + H.264)",
        "threshold": f"3840x2160 @ 24 fps, {expected_frames} frames, HEVC 10-bit + H.264",
        "h265": s_hevc,
        "h264": s_h264,
        "pass": hevc_ok and h264_ok,
    }


def check_d2_stills(still_paths: list[Path]) -> dict:
    a1 = check_frames(still_paths, expected_count=8, expected_width=7680, expected_height=4320)
    a2 = check_fireflies(still_paths)
    a7 = check_exposure(still_paths)
    return {
        "check_id": "D2",
        "name": "Eight 8K hero stills",
        "threshold": "8 stills at 7680x4320 passing A1, A2, and A7",
        "A1": a1,
        "A2": a2,
        "A7": a7,
        "pass": a1["pass"] and a2["pass"] and a7["pass"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Layer D deliverables (D1/D2)")
    parser.add_argument("--h265", default=None)
    parser.add_argument("--h264", default=None)
    parser.add_argument("--expected-frames", type=int, default=3456)
    parser.add_argument("--stills", nargs="*", default=[])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    checks = {}
    if args.h265 and args.h264:
        checks["D1"] = check_d1_film(Path(args.h265), Path(args.h264), expected_frames=args.expected_frames)
    if args.stills:
        checks["D2"] = check_d2_stills([Path(s) for s in args.stills])

    overall = bool(checks) and all(c["pass"] for c in checks.values())
    report = {"pass": overall, "checks": checks}
    write_json(args.output, report)
    for k, c in checks.items():
        print(f"[{k}] {'PASS' if c['pass'] else 'FAIL'} — {c['name']}")
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())

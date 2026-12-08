#!/usr/bin/env python3
"""Unified Layer A QA runner for local gates and GitHub Actions workflows."""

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


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Layer A QA checks on renders and .blend scene")
    parser.add_argument("--render-dir", required=True, help="Directory with rendered PNG and/or EXR frames")
    parser.add_argument("--expected-width", type=int, default=None)
    parser.add_argument("--expected-height", type=int, default=None)
    parser.add_argument("--expected-count", type=int, default=None)
    parser.add_argument("--blend", default=None, help="Optional .blend file for A8/A9/A10/A11/A14 scene checks")
    parser.add_argument("--blender", default="blender", help="Path to Blender 5.2.5 binary")
    parser.add_argument("--output", default=None, help="Consolidated JSON report output path")
    args = parser.parse_args()

    render_dir = Path(args.render_dir)
    png_files = sorted(render_dir.glob("*.png"))
    exr_files = sorted(render_dir.glob("*.exr"))
    all_images = png_files + exr_files

    if not png_files:
        print(f"ERROR: No PNG files found in {render_dir}", file=sys.stderr)
        return 1

    # A1: Frame integrity on all outputs (PNG + EXR)
    a1 = check_frames(
        all_images,
        expected_count=(args.expected_count * 2 if (args.expected_count and exr_files) else args.expected_count),
        expected_width=args.expected_width,
        expected_height=args.expected_height,
    )

    # A2: Stray bright pixels on EXR (preferred linear) or PNG fallback
    a2_targets = exr_files if exr_files else png_files
    a2 = check_fireflies(a2_targets, crop_dir=render_dir / "firefly_crops")

    # A7: Exposure & clipping on display-referred PNGs
    a7 = check_exposure(png_files)

    checks = {"A1": a1, "A2": a2, "A7": a7}

    # Optional A8/A9/A10/A11/A14 inside headless Blender
    if args.blend:
        scene_json = render_dir / "scene_check.json"
        cmd = [
            args.blender,
            "-b",
            str(args.blend),
            "-P",
            str(REPO_ROOT / "qa" / "tools" / "check_blender_scene.py"),
            "--",
            "--output",
            str(scene_json),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if not scene_json.exists():
            print("ERROR: Blender scene check failed to produce report:", res.stdout, res.stderr, file=sys.stderr)
            return 1
        scene_report = json.loads(scene_json.read_text(encoding="utf-8"))
        for k, v in scene_report["checks"].items():
            checks[k] = v

    # Optional A12 peak RAM check from render_meta.json if present
    meta_path = render_dir / "render_meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        peak_gb = float(meta.get("peak_rss_gb", 0.0))
        checks["A12_RAM"] = {
            "check_id": "A12",
            "name": "Peak RAM footprint",
            "threshold": "< 12.0 GB peak RSS per frame",
            "peak_rss_gb": peak_gb,
            "pass": peak_gb < 12.0,
        }

    overall_pass = all(c["pass"] for c in checks.values())
    report = {
        "render_dir": str(render_dir),
        "blend_file": args.blend,
        "pass": overall_pass,
        "checks": checks,
    }

    out_path = Path(args.output) if args.output else (render_dir / "qa_report.json")
    write_json(out_path, report)

    for cid, c in checks.items():
        print(f"[{cid}] {'PASS' if c['pass'] else 'FAIL'} — {c.get('name', cid)}")
    print(f"Overall QA Suite: {'PASS' if overall_pass else 'FAIL'} -> {out_path}")
    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())

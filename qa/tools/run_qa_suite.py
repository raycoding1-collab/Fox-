#!/usr/bin/env python3
"""Unified Layer A QA runner for local gates and GitHub Actions workflows."""

from __future__ import annotations

import argparse
import json
import os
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


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for root, _dirs, files in os.walk(path):
        for fname in files:
            fpath = Path(root) / fname
            try:
                if not fpath.is_symlink():
                    total += fpath.stat().st_size
            except OSError:
                pass
    return total


def check_a12_disk(paths: list[Path], max_gb: float = 10.0) -> dict:
    breakdown = {}
    total_bytes = 0
    for p in paths:
        sz = _dir_size_bytes(p)
        breakdown[str(p)] = round(sz / (1024.0**3), 4)
        total_bytes += sz
    total_gb = round(total_bytes / (1024.0**3), 4)
    return {
        "check_id": "A12_DISK",
        "name": "Disk footprint (Blender + scene + caches)",
        "threshold": f"< {max_gb:.1f} GB total footprint",
        "total_gb": total_gb,
        "max_gb": max_gb,
        "breakdown_gb": breakdown,
        "pass": total_gb < max_gb,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Layer A QA checks on renders and .blend scene")
    parser.add_argument("--render-dir", required=True, help="Directory with rendered PNG and/or EXR frames")
    parser.add_argument("--expected-width", type=int, default=None)
    parser.add_argument("--expected-height", type=int, default=None)
    parser.add_argument("--expected-count", type=int, default=None)
    parser.add_argument("--blend", default=None, help="Optional .blend file for A8/A9/A10/A11/A14 scene checks")
    parser.add_argument("--blender", default="blender", help="Path to Blender 5.2.5 binary")
    parser.add_argument("--disk-paths", nargs="*", default=None, help="Paths to sum for A12_DISK (< 10.0 GB)")
    parser.add_argument("--firefly-allowlist", default=None, help="Optional JSON of critic-verified physical highlights (A2)")
    parser.add_argument("--exclude-mask", default=None, help="Optional light-source exclusion mask for A7")
    parser.add_argument("--fur-mask", default=None, help="Optional white-fur mask for strict 0% A7 clipping")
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
    allow_map = json.loads(Path(args.firefly_allowlist).read_text(encoding="utf-8")) if args.firefly_allowlist else None
    a2 = check_fireflies(a2_targets, crop_dir=render_dir / "firefly_crops", allowlist_map=allow_map)

    # A7: Exposure & clipping on display-referred PNGs
    a7 = check_exposure(
        png_files,
        exclude_mask=Path(args.exclude_mask) if args.exclude_mask else None,
        fur_mask=Path(args.fur_mask) if args.fur_mask else None,
    )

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

    # Optional A12 peak RAM check from render_meta.json or chunk_meta.json if present
    meta_path = render_dir / "render_meta.json"
    if not meta_path.exists():
        meta_path = render_dir / "chunk_meta.json"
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

    # A12 Disk footprint check (Blender install + scene + caches < 10.0 GB)
    disk_paths = [Path(p) for p in args.disk_paths] if args.disk_paths else [Path(args.blender).resolve().parent, render_dir.parent]
    checks["A12_DISK"] = check_a12_disk(disk_paths, max_gb=10.0)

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

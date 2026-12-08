#!/usr/bin/env python3
"""A1 — Frame integrity check (existence, exact resolution, no NaN/Inf, not black)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from qa.tools.common import compute_luminance, load_image_float, write_json


def check_frame_file(
    path: Path,
    expected_width: int | None = None,
    expected_height: int | None = None,
    min_mean_luma: float = 0.001,
) -> dict:
    issues: list[str] = []
    if not path.exists():
        return {"file": str(path), "pass": False, "issues": ["File missing"]}
    if path.stat().st_size == 0:
        return {"file": str(path), "pass": False, "issues": ["Zero-byte placeholder file"]}

    try:
        arr, meta = load_image_float(path)
    except Exception as exc:
        return {"file": str(path), "pass": False, "issues": [f"Load error: {exc}"]}

    w, h = meta["width"], meta["height"]
    if expected_width is not None and w != expected_width:
        issues.append(f"Width mismatch: got {w}, expected {expected_width}")
    if expected_height is not None and h != expected_height:
        issues.append(f"Height mismatch: got {h}, expected {expected_height}")

    nan_count = int(np.isnan(arr).sum())
    inf_count = int(np.isinf(arr).sum())
    if nan_count > 0:
        issues.append(f"Contains {nan_count} NaN values")
    if inf_count > 0:
        issues.append(f"Contains {inf_count} Inf values")

    finite_arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    luma = compute_luminance(finite_arr, is_acescg=meta["is_exr"])
    mean_luma = float(np.mean(luma))
    max_luma = float(np.max(luma))
    if mean_luma <= min_mean_luma:
        issues.append(f"Black/near-black frame: mean_luma={mean_luma:.6f} <= {min_mean_luma}")

    return {
        "file": str(path),
        "width": w,
        "height": h,
        "channels": meta["channels"],
        "nan_count": nan_count,
        "inf_count": inf_count,
        "mean_luma": round(mean_luma, 6),
        "max_luma": round(max_luma, 6),
        "pass": len(issues) == 0,
        "issues": issues,
    }


def check_frames(
    paths: list[Path],
    expected_count: int | None = None,
    expected_width: int | None = None,
    expected_height: int | None = None,
) -> dict:
    results = [check_frame_file(p, expected_width, expected_height) for p in paths]
    passed = sum(1 for r in results if r["pass"])
    count_ok = True if expected_count is None else (len(paths) == expected_count)
    all_pass = count_ok and len(results) > 0 and passed == len(results)
    return {
        "check_id": "A1",
        "name": "Frame integrity",
        "threshold": "100% frames exist, exact resolution, 0 NaN/Inf, mean_luma > 0.001",
        "expected_count": expected_count,
        "checked_count": len(results),
        "passed_count": passed,
        "pass": all_pass,
        "frames": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="A1 Frame Integrity Check")
    parser.add_argument("files", nargs="+", help="Image files to check")
    parser.add_argument("--expected-width", type=int, default=None)
    parser.add_argument("--expected-height", type=int, default=None)
    parser.add_argument("--expected-count", type=int, default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    report = check_frames(
        [Path(f) for f in args.files],
        expected_count=args.expected_count,
        expected_width=args.expected_width,
        expected_height=args.expected_height,
    )
    if args.output:
        write_json(args.output, report)
    print(f"[A1] {'PASS' if report['pass'] else 'FAIL'} ({report['passed_count']}/{report['checked_count']} frames)")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

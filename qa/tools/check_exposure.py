#!/usr/bin/env python3
"""A7 — Exposure & clipping check on display-referred output."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from qa.tools.common import load_image_float, write_json


def check_exposure_file(
    path: Path,
    max_clipped_fraction: float = 0.001,  # 0.1%
    exclude_mask_path: Path | None = None,
    fur_mask_path: Path | None = None,
) -> dict:
    arr, meta = load_image_float(path)
    rgb = np.nan_to_num(arr[:, :, :3], nan=1.0, posinf=1.0, neginf=0.0)

    # Display-referred clipping threshold (>= 0.999 in any channel)
    clipped = np.any(rgb >= 0.999, axis=-1)

    if exclude_mask_path is not None:
        if not exclude_mask_path.exists():
            raise FileNotFoundError(f"Exclude mask not found: {exclude_mask_path}")
        m_arr, _ = load_image_float(exclude_mask_path)
        exclude = m_arr[:, :, 0] > 0.5
        eval_mask = ~exclude
    else:
        eval_mask = np.ones(clipped.shape, dtype=bool)

    eval_total = max(1, int(eval_mask.sum()))
    clipped_eval = int((clipped & eval_mask).sum())
    clipped_fraction = clipped_eval / eval_total
    overall_ok = clipped_fraction <= max_clipped_fraction

    fur_clipped_px = 0
    fur_ok = True
    if fur_mask_path is not None:
        if not fur_mask_path.exists():
            raise FileNotFoundError(f"Fur mask not found: {fur_mask_path}")
        f_arr, _ = load_image_float(fur_mask_path)
        fur_mask = (f_arr[:, :, 0] > 0.5) & eval_mask
        fur_clipped_px = int((clipped & fur_mask).sum())
        fur_ok = fur_clipped_px == 0

    return {
        "file": str(path),
        "clipped_pixels": clipped_eval,
        "evaluated_pixels": eval_total,
        "clipped_percent": round(clipped_fraction * 100.0, 5),
        "max_allowed_percent": round(max_clipped_fraction * 100.0, 5),
        "fur_clipped_pixels": fur_clipped_px,
        "pass": overall_ok and fur_ok,
    }


def check_exposure(
    paths: list[Path],
    exclude_mask: Path | None = None,
    fur_mask: Path | None = None,
) -> dict:
    results = [check_exposure_file(p, exclude_mask_path=exclude_mask, fur_mask_path=fur_mask) for p in paths]
    all_pass = len(results) > 0 and all(r["pass"] for r in results)
    return {
        "check_id": "A7",
        "name": "Exposure & clipping",
        "threshold": "<= 0.1% clipped pixels (excluding light sources/glints); 0% white fur clipping",
        "checked_count": len(results),
        "pass": all_pass,
        "frames": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="A7 Exposure & Clipping Check")
    parser.add_argument("files", nargs="+")
    parser.add_argument("--exclude-mask", default=None)
    parser.add_argument("--fur-mask", default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    report = check_exposure(
        [Path(f) for f in args.files],
        exclude_mask=Path(args.exclude_mask) if args.exclude_mask else None,
        fur_mask=Path(args.fur_mask) if args.fur_mask else None,
    )
    if args.output:
        write_json(args.output, report)
    print(f"[A7] {'PASS' if report['pass'] else 'FAIL'} ({len(report['frames'])} frames checked)")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

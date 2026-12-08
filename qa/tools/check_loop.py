#!/usr/bin/env python3
"""A6 — Loop seam continuity check (last frame N vs first frame 1 + motion continuity)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from qa.tools.common import compute_ssim_psnr, load_image_float, write_json


def check_loop_seam(
    first_path: Path,
    last_path: Path,
    second_path: Path | None = None,
    penultimate_path: Path | None = None,
    min_seam_ssim: float = 0.98,
    max_velocity_ratio: float = 2.5,
) -> dict:
    f1, m1 = load_image_float(first_path)
    fn, _ = load_image_float(last_path)
    is_exr = m1["is_exr"]

    seam_ssim, seam_psnr = compute_ssim_psnr(fn, f1, is_exr=is_exr)
    ssim_ok = seam_ssim >= min_seam_ssim

    motion_info = {"checked": False, "pass": True}
    if second_path is not None and penultimate_path is not None:
        f2, _ = load_image_float(second_path)
        fn_prev, _ = load_image_float(penultimate_path)
        d_prev = float(np.mean(np.abs(fn[:, :, :3] - fn_prev[:, :, :3])))
        d_seam = float(np.mean(np.abs(f1[:, :, :3] - fn[:, :, :3])))
        d_next = float(np.mean(np.abs(f2[:, :, :3] - f1[:, :, :3])))
        avg_neighbor = max(0.5 * (d_prev + d_next), 1e-4)
        ratio = d_seam / avg_neighbor
        motion_ok = ratio <= max_velocity_ratio
        motion_info = {
            "checked": True,
            "mae_prev": round(d_prev, 6),
            "mae_seam": round(d_seam, 6),
            "mae_next": round(d_next, 6),
            "seam_to_neighbor_ratio": round(ratio, 4),
            "max_allowed_ratio": max_velocity_ratio,
            "pass": motion_ok,
        }

    return {
        "check_id": "A6",
        "name": "Loop seam",
        "threshold": f"SSIM(N, 1) >= {min_seam_ssim} and smooth motion continuity across seam",
        "first_frame": str(first_path),
        "last_frame": str(last_path),
        "seam_ssim": round(seam_ssim, 6),
        "seam_psnr_db": round(seam_psnr, 3),
        "motion_continuity": motion_info,
        "pass": ssim_ok and motion_info["pass"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="A6 Loop Seam Check")
    parser.add_argument("--first", required=True)
    parser.add_argument("--last", required=True)
    parser.add_argument("--second", default=None)
    parser.add_argument("--penultimate", default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    report = check_loop_seam(
        Path(args.first),
        Path(args.last),
        second_path=Path(args.second) if args.second else None,
        penultimate_path=Path(args.penultimate) if args.penultimate else None,
    )
    if args.output:
        write_json(args.output, report)
    print(f"[A6] {'PASS' if report['pass'] else 'FAIL'} (seam SSIM={report['seam_ssim']:.5f})")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

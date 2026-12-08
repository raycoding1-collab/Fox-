#!/usr/bin/env python3
"""A3 (Sampling adequacy) & A13 (Reproducibility) SSIM comparison tool."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qa.tools.common import compute_ssim_psnr, load_image_float, write_json


def compare_images(
    test_path: Path,
    ref_path: Path,
    mode: str = "A3",
    crops: dict[str, list[int]] | None = None,
) -> dict:
    arr_test, meta_t = load_image_float(test_path)
    arr_ref, meta_r = load_image_float(ref_path)
    is_exr = meta_t["is_exr"] or meta_r["is_exr"]

    full_ssim, full_psnr = compute_ssim_psnr(arr_test, arr_ref, is_exr=is_exr)
    full_thresh = 0.995 if mode == "A13" else 0.98
    crop_thresh = 0.97

    crop_results = {}
    crops_ok = True
    if crops:
        for name, (x, y, w, h) in crops.items():
            sub_t = arr_test[y : y + h, x : x + w]
            sub_r = arr_ref[y : y + h, x : x + w]
            c_ssim, c_psnr = compute_ssim_psnr(sub_t, sub_r, is_exr=is_exr)
            c_pass = c_ssim >= crop_thresh
            crops_ok = crops_ok and c_pass
            crop_results[name] = {
                "roi": [x, y, w, h],
                "ssim": round(c_ssim, 6),
                "psnr_db": round(c_psnr, 3),
                "threshold": crop_thresh,
                "pass": c_pass,
            }

    full_pass = full_ssim >= full_thresh
    return {
        "check_id": mode,
        "name": "Reproducibility" if mode == "A13" else "Sampling adequacy",
        "test_file": str(test_path),
        "ref_file": str(ref_path),
        "full_ssim": round(full_ssim, 6),
        "full_psnr_db": round(full_psnr, 3),
        "full_threshold": full_thresh,
        "full_pass": full_pass,
        "crops": crop_results,
        "pass": full_pass and crops_ok,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="A3 Sampling Adequacy / A13 Reproducibility Check")
    parser.add_argument("--test", required=True)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--mode", choices=["A3", "A13"], default="A3")
    parser.add_argument("--crops", default=None, help="JSON dict of name -> [x, y, w, h]")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    crops = json.loads(args.crops) if args.crops else None
    report = compare_images(Path(args.test), Path(args.ref), mode=args.mode, crops=crops)
    if args.output:
        write_json(args.output, report)
    print(f"[{args.mode}] {'PASS' if report['pass'] else 'FAIL'} (SSIM={report['full_ssim']:.5f}, PSNR={report['full_psnr_db']:.2f} dB)")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

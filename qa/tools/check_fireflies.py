#!/usr/bin/env python3
"""A2 — Stray bright pixels (fireflies) check after denoising."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image
from skimage.measure import label

from qa.tools.common import compute_luminance, load_image_float, write_json


def _local_median_5x5(luma: np.ndarray) -> np.ndarray:
    padded = np.pad(luma, 2, mode="reflect")
    windows = sliding_window_view(padded, (5, 5))
    return np.median(windows, axis=(-2, -1))


def check_fireflies_file(
    path: Path,
    ratio_threshold: float = 10.0,
    max_cluster_px: int = 2,
    crop_dir: Path | None = None,
    verified_allowlist: list[dict] | None = None,
) -> dict:
    arr, meta = load_image_float(path)
    clean = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    is_exr = meta["is_exr"]
    luma = compute_luminance(clean, is_acescg=is_exr)
    med = _local_median_5x5(luma)

    abs_thresh = 2.0 if is_exr else 0.95
    floor = 0.02 if is_exr else 0.05
    bright_mask = (luma > abs_thresh) & (luma > ratio_threshold * np.maximum(med, floor))

    labeled = label(bright_mask, connectivity=2)
    n_labels = int(labeled.max())

    allow = verified_allowlist or []
    flagged = []
    verified_highlights = []

    h, w = luma.shape
    for lbl in range(1, n_labels + 1):
        ys, xs = np.where(labeled == lbl)
        if len(ys) > max_cluster_px:
            # Larger bright area (e.g., sun disc or broad specular highlight), not a single-pixel firefly
            continue
        cy, cx = int(round(float(np.mean(ys)))), int(round(float(np.mean(xs))))
        peak = float(np.max(luma[ys, xs]))
        local_m = float(np.median(med[ys, xs]))
        entry = {
            "x": cx,
            "y": cy,
            "cluster_px": int(len(ys)),
            "peak_luma": round(peak, 4),
            "local_median": round(local_m, 4),
            "ratio": round(peak / max(local_m, floor), 2),
        }

        is_allowed = any(abs(a["x"] - cx) <= 2 and abs(a["y"] - cy) <= 2 for a in allow)
        if is_allowed:
            verified_highlights.append(entry)
            continue

        if crop_dir is not None and len(flagged) < 100:
            crop_dir.mkdir(parents=True, exist_ok=True)
            r = 24
            y0, y1 = max(0, cy - r), min(h, cy + r)
            x0, x1 = max(0, cx - r), min(w, cx + r)
            patch = clean[y0:y1, x0:x1, :3]
            if is_exr:
                patch = np.clip(patch / (1.0 + np.maximum(patch, 0.0)), 0.0, 1.0)
            else:
                patch = np.clip(patch, 0.0, 1.0)
            img = Image.fromarray(np.round(patch * 255).astype(np.uint8), mode="RGB")
            img200 = img.resize((img.width * 2, img.height * 2), Image.Resampling.NEAREST)
            crop_name = f"{path.stem}_firefly_{cx}_{cy}_200pct.png"
            img200.save(crop_dir / crop_name)
            entry["crop_200pct"] = str(crop_dir / crop_name)

        flagged.append(entry)

    return {
        "file": str(path),
        "is_exr": is_exr,
        "unverified_firefly_count": len(flagged),
        "verified_highlight_count": len(verified_highlights),
        "flagged": flagged,
        "pass": len(flagged) == 0,
    }


def check_fireflies(
    paths: list[Path],
    crop_dir: Path | None = None,
    allowlist_map: dict[str, list[dict]] | None = None,
) -> dict:
    allow_map = allowlist_map or {}
    results = [
        check_fireflies_file(p, crop_dir=crop_dir, verified_allowlist=allow_map.get(p.name, []))
        for p in paths
    ]
    all_pass = len(results) > 0 and all(r["pass"] for r in results)
    return {
        "check_id": "A2",
        "name": "Stray bright pixels (fireflies)",
        "threshold": "0 unverified isolated bright pixels (>10x 5x5 local median)",
        "checked_count": len(results),
        "total_unverified_fireflies": sum(r["unverified_firefly_count"] for r in results),
        "pass": all_pass,
        "frames": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="A2 Stray Bright Pixels Check")
    parser.add_argument("files", nargs="+")
    parser.add_argument("--crop-dir", default=None)
    parser.add_argument("--allowlist", default=None, help="JSON mapping filename -> [{x,y}] critic-verified highlights")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    allow_map = json.loads(Path(args.allowlist).read_text(encoding="utf-8")) if args.allowlist else None
    report = check_fireflies(
        [Path(f) for f in args.files],
        crop_dir=Path(args.crop_dir) if args.crop_dir else None,
        allowlist_map=allow_map,
    )
    if args.output:
        write_json(args.output, report)
    print(f"[A2] {'PASS' if report['pass'] else 'FAIL'} (unverified fireflies: {report['total_unverified_fireflies']})")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

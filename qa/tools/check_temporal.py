#!/usr/bin/env python3
"""A4 (Temporal stability) & A5 (Popping) sequence verification tools."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from qa.tools.common import compute_ssim_psnr, load_image_float, write_json


def check_temporal_sequence(
    paths: list[Path],
    static_mask_path: Path | None = None,
    planned_events: list[int] | None = None,
    a4_min_ssim: float = 0.99,
    a5_spike_factor: float = 3.0,
    rolling_window: int = 11,
) -> dict:
    if len(paths) < 2:
        raise ValueError("Need at least 2 frames for temporal checks")

    mask = None
    if static_mask_path is not None and static_mask_path.exists():
        m_arr, _ = load_image_float(static_mask_path)
        mask = m_arr[:, :, 0] > 0.5

    prev_arr, prev_meta = load_image_float(paths[0])
    is_exr = prev_meta["is_exr"]

    pair_ssims: list[float] = []
    pair_deltas: list[float] = []
    pair_maes: list[float] = []
    pairs_info: list[dict] = []

    for idx in range(1, len(paths)):
        curr_arr, _ = load_image_float(paths[idx])
        a = prev_arr.copy()
        b = curr_arr.copy()
        if mask is not None:
            # Zero out non-static regions so A4 evaluates static-region stability only
            a[~mask] = 0.0
            b[~mask] = 0.0
        ssim_val, _ = compute_ssim_psnr(a, b, is_exr=is_exr)
        mae = float(np.mean(np.abs(a[:, :, :3] - b[:, :, :3])))
        delta = 1.0 - ssim_val
        pair_ssims.append(ssim_val)
        pair_deltas.append(delta)
        pair_maes.append(mae)
        pairs_info.append({
            "pair_index": idx,
            "frame_a": paths[idx - 1].name,
            "frame_b": paths[idx].name,
            "ssim": round(ssim_val, 6),
            "one_minus_ssim": round(delta, 6),
            "mae": round(mae, 6),
        })
        prev_arr = curr_arr

    min_ssim = float(min(pair_ssims))
    a4_pass = min_ssim >= a4_min_ssim

    # A5: rolling median spike detection on frame-to-frame difference
    planned = set(planned_events or [])
    half = rolling_window // 2
    n = len(pair_deltas)
    spikes = []
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        neighbors = [pair_deltas[j] for j in range(lo, hi) if j != i]
        med = float(np.median(neighbors)) if neighbors else float(pair_deltas[i])
        floor = 1e-4
        ratio = pair_deltas[i] / max(med, floor)
        if ratio > a5_spike_factor and pair_deltas[i] > 0.002:
            if (i + 1) not in planned:
                spikes.append({
                    "pair_index": i + 1,
                    "frame_b": pairs_info[i]["frame_b"],
                    "delta": round(pair_deltas[i], 6),
                    "rolling_median": round(med, 6),
                    "ratio": round(ratio, 3),
                })

    a5_pass = len(spikes) == 0
    return {
        "frame_count": len(paths),
        "A4": {
            "check_id": "A4",
            "name": "Temporal stability",
            "threshold": f"min consecutive SSIM >= {a4_min_ssim}",
            "min_ssim": round(min_ssim, 6),
            "mean_ssim": round(float(np.mean(pair_ssims)), 6),
            "pass": a4_pass,
        },
        "A5": {
            "check_id": "A5",
            "name": "Popping",
            "threshold": f"no delta spike > {a5_spike_factor}x rolling {rolling_window}-frame median",
            "unplanned_spikes": spikes,
            "pass": a5_pass,
        },
        "pass": a4_pass and a5_pass,
        "pairs": pairs_info,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="A4 Temporal Stability & A5 Popping Check")
    parser.add_argument("files", nargs="+", help="Ordered frame files")
    parser.add_argument("--static-mask", default=None)
    parser.add_argument("--planned-events", default=None, help="JSON list of 1-based pair indices allowed to spike")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    planned = json.loads(args.planned_events) if args.planned_events else None
    report = check_temporal_sequence(
        [Path(f) for f in args.files],
        static_mask_path=Path(args.static_mask) if args.static_mask else None,
        planned_events=planned,
    )
    if args.output:
        write_json(args.output, report)
    print(f"[A4] {'PASS' if report['A4']['pass'] else 'FAIL'} (min SSIM={report['A4']['min_ssim']:.5f})")
    print(f"[A5] {'PASS' if report['A5']['pass'] else 'FAIL'} (unplanned spikes={len(report['A5']['unplanned_spikes'])})")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

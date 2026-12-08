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
from skimage.metrics import structural_similarity as skimage_ssim

from qa.tools.common import _prepare_for_ssim, load_image_float, write_json


def _masked_ssim_and_mae(
    arr_a: np.ndarray,
    arr_b: np.ndarray,
    is_exr: bool,
    mask: np.ndarray | None,
) -> tuple[float, float]:
    """Compute SSIM strictly over mask pixels (using full=True map, never zero-filling) and L1 MAE."""
    a = _prepare_for_ssim(arr_a, is_exr)
    b = _prepare_for_ssim(arr_b, is_exr)
    min_dim = min(a.shape[0], a.shape[1])
    win_size = max(3, min(7, min_dim if min_dim % 2 == 1 else min_dim - 1))

    if mask is None:
        ssim_val = float(skimage_ssim(a, b, channel_axis=-1, data_range=1.0, win_size=win_size))
        mae = float(np.mean(np.abs(a - b)))
        return ssim_val, mae

    _, ssim_map = skimage_ssim(a, b, channel_axis=-1, data_range=1.0, win_size=win_size, full=True)
    if ssim_map.ndim == 3:
        ssim_map = ssim_map.mean(axis=-1)
    if not np.any(mask):
        raise ValueError("Static mask contains zero True pixels")
    ssim_val = float(np.mean(ssim_map[mask]))
    mae = float(np.mean(np.abs(a[mask] - b[mask])))
    return ssim_val, mae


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
    if static_mask_path is not None:
        if not static_mask_path.exists():
            raise FileNotFoundError(f"Static mask not found: {static_mask_path}")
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
        ssim_val, mae = _masked_ssim_and_mae(prev_arr, curr_arr, is_exr=is_exr, mask=mask)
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

    # A5: rolling 11-frame median spike detection on BOTH (1 - SSIM) and L1 MAE
    planned = set(planned_events or [])
    half = rolling_window // 2
    n = len(pair_deltas)
    spikes = []
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        nb_d = [pair_deltas[j] for j in range(lo, hi) if j != i]
        nb_m = [pair_maes[j] for j in range(lo, hi) if j != i]
        med_d = float(np.median(nb_d)) if nb_d else float(pair_deltas[i])
        med_m = float(np.median(nb_m)) if nb_m else float(pair_maes[i])

        ratio_d = pair_deltas[i] / max(med_d, 1e-4)
        ratio_m = pair_maes[i] / max(med_m, 1e-4)
        ssim_spike = (ratio_d > a5_spike_factor) and (pair_deltas[i] > 0.002)
        mae_spike = (ratio_m > a5_spike_factor) and (pair_maes[i] > 0.005)

        if (ssim_spike or mae_spike) and ((i + 1) not in planned):
            spikes.append({
                "pair_index": i + 1,
                "frame_b": pairs_info[i]["frame_b"],
                "delta_1_minus_ssim": round(pair_deltas[i], 6),
                "median_delta": round(med_d, 6),
                "ratio_ssim": round(ratio_d, 3),
                "mae": round(pair_maes[i], 6),
                "median_mae": round(med_m, 6),
                "ratio_mae": round(ratio_m, 3),
            })

    a5_pass = len(spikes) == 0
    return {
        "frame_count": len(paths),
        "static_mask_used": mask is not None,
        "A4": {
            "check_id": "A4",
            "name": "Temporal stability",
            "threshold": f"min consecutive SSIM >= {a4_min_ssim} (masked strictly over static pixels)",
            "min_ssim": round(min_ssim, 6),
            "mean_ssim": round(float(np.mean(pair_ssims)), 6),
            "pass": a4_pass,
        },
        "A5": {
            "check_id": "A5",
            "name": "Popping",
            "threshold": f"no (1 - SSIM) or L1 MAE spike > {a5_spike_factor}x rolling {rolling_window}-frame median",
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

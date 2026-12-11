#!/usr/bin/env python3
"""Prepare the Gate 1 turnaround views for Hero Fox v9 albedo projection (deterministic, no network).

Writes build/fox_meshes/inputs/: input_{front,3quarter,side,back,head}.png (floor props painted out with a per-row
clean plate), mask_{view}.png (figure silhouettes) and bboxes.json (figure bounding boxes for registration).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_fox_mesh_trellis import prepare_inputs  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "build" / "fox_meshes" / "inputs"


def main() -> int:
    prepare_inputs(REPO / "qa" / "evidence" / "gate-1", OUT)
    res = {}
    for v in ("front", "3quarter", "side", "back"):
        im = np.asarray(Image.open(OUT / f"input_{v}.png").convert("RGB")).astype(np.float32)
        w = im.shape[1]
        bg = np.median(np.concatenate([im[:, 2:14], im[:, w - 14:w - 2]], axis=1), axis=1, keepdims=True)
        mask = np.abs(im - bg).max(axis=2) > 18
        mask = ndi.binary_opening(mask, structure=np.ones((7, 7)))
        mask = ndi.binary_closing(mask, structure=np.ones((5, 5)))
        mask = ndi.binary_fill_holes(mask)
        lab, n = ndi.label(mask)
        sizes = ndi.sum(mask, lab, range(1, n + 1))
        big = np.isin(lab, [i + 1 for i, sz in enumerate(sizes) if sz > 0.02 * sizes.max()])
        ys, xs = np.nonzero(big)
        res[v] = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        Image.fromarray((big * 255).astype(np.uint8)).save(OUT / f"mask_{v}.png")
    (OUT / "bboxes.json").write_text(json.dumps(res, indent=1))
    print("[prepare_fox_v9_inputs]", res)
    return 0


if __name__ == "__main__":
    sys.exit(main())

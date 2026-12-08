"""Shared image I/O (OpenImageIO) and metric helpers for Layer A QA checks."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import OpenImageIO as oiio
from PIL import Image
from skimage.metrics import structural_similarity as skimage_ssim


def load_image_float(path: str | Path) -> tuple[np.ndarray, dict[str, Any]]:
    """Load an image (EXR, PNG, etc.) via OpenImageIO as float32 (H, W, C), preserving NaN/Inf."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Image not found: {p}")

    inp = oiio.ImageInput.open(str(p))
    if inp is None:
        raise RuntimeError(f"OpenImageIO failed to open {p}: {oiio.geterror()}")
    try:
        spec = inp.spec()
        pixels = inp.read_image(format=oiio.FLOAT)
        if pixels is None:
            raise RuntimeError(f"OpenImageIO failed to read pixels from {p}: {oiio.geterror()}")
        arr = np.asarray(pixels, dtype=np.float32)
        if arr.ndim == 2:
            arr = arr[:, :, np.newaxis]
        meta = {
            "width": int(spec.width),
            "height": int(spec.height),
            "channels": int(spec.nchannels),
            "format": str(spec.format),
            "is_exr": p.suffix.lower() == ".exr",
        }
        return arr, meta
    finally:
        inp.close()


def save_image_exr(path: str | Path, arr: np.ndarray) -> None:
    """Write float32 (H, W, C) array to half-float EXR via OpenImageIO."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    arr32 = np.ascontiguousarray(arr, dtype=np.float32)
    h, w, c = arr32.shape
    spec = oiio.ImageSpec(w, h, c, oiio.HALF)
    out = oiio.ImageOutput.create(str(p))
    if out is None:
        raise RuntimeError(f"OpenImageIO failed to create {p}: {oiio.geterror()}")
    try:
        out.open(str(p), spec)
        out.write_image(arr32)
    finally:
        out.close()


def save_image_png(path: str | Path, arr: np.ndarray) -> None:
    """Write [0, 1] float32 (H, W, 3+) array to 8-bit PNG."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rgb = np.clip(arr[:, :, :3], 0.0, 1.0)
    u8 = np.round(rgb * 255.0).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(str(p))


def compute_luminance(arr: np.ndarray, is_acescg: bool = False) -> np.ndarray:
    """Compute scalar luminance (H, W) from RGB(A) image."""
    if arr.shape[2] == 1:
        return arr[:, :, 0]
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    if is_acescg:
        return 0.2722287 * r + 0.6740818 * g + 0.0536895 * b
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _prepare_for_ssim(arr: np.ndarray, is_exr: bool) -> np.ndarray:
    rgb = np.nan_to_num(arr[:, :, :3], nan=0.0, posinf=1.0, neginf=0.0)
    if is_exr:
        # Smooth perceptual compression into [0, 1] so high-dynamic-range linear EXR compares sensibly
        rgb = np.maximum(rgb, 0.0)
        rgb = rgb / (1.0 + rgb)
    else:
        rgb = np.clip(rgb, 0.0, 1.0)
    return rgb.astype(np.float32)


def compute_ssim_psnr(
    arr_a: np.ndarray,
    arr_b: np.ndarray,
    is_exr: bool = False,
) -> tuple[float, float]:
    """Compute SSIM and PSNR between two identically sized RGB(A) images."""
    if arr_a.shape[:2] != arr_b.shape[:2]:
        raise ValueError(f"Shape mismatch: {arr_a.shape[:2]} vs {arr_b.shape[:2]}")
    a = _prepare_for_ssim(arr_a, is_exr)
    b = _prepare_for_ssim(arr_b, is_exr)
    min_dim = min(a.shape[0], a.shape[1])
    win_size = min(7, min_dim if min_dim % 2 == 1 else min_dim - 1)
    win_size = max(3, win_size)
    ssim_val = float(skimage_ssim(a, b, channel_axis=-1, data_range=1.0, win_size=win_size))
    mse = float(np.mean((a - b) ** 2))
    psnr_val = 99.0 if mse <= 1e-12 else float(10.0 * math.log10(1.0 / mse))
    return ssim_val, psnr_val


def write_json(path: str | Path, data: dict[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")

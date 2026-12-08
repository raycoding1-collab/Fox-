#!/usr/bin/env python3
"""Generate the Option A White Fox 3D base mesh via Hugging Face Spaces (tencent/Hunyuan3D-2.1).

Uses the approved Gate 1 orthographic turnaround views (front, back, left-profile, and
horizontally mirrored right-profile for bilateral skull/torso symmetry), cleanly painting
out the separate floor props (kabuto helmet & katana) with the studio backdrop color so
the generated mesh is strictly the seated fox character body + head + tail.

Heavy output (.glb) is saved to build/hf_base_mesh/ (gitignored) and published to a
versioned GitHub Release asset (`assets-fox-base-v1`) rather than committed to git.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw
from gradio_client import Client, handle_file


def _prepare_clean_crop(
    src: Path,
    dst: Path,
    box_norm: tuple[float, float, float, float],
    mirror: bool = False,
    mask_rects_norm: list[tuple[float, float, float, float]] | None = None,
) -> Path:
    """Mask out floor props, crop tightly around the fox, and pad to square on studio gray."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    bg_pixel = im.getpixel((10, 10))

    if mask_rects_norm:
        draw = ImageDraw.Draw(im)
        for rx0, ry0, rx1, ry1 in mask_rects_norm:
            draw.rectangle(
                [int(rx0 * w), int(ry0 * h), int(rx1 * w), int(ry1 * h)],
                fill=bg_pixel,
            )

    x0, y0, x1, y1 = (
        int(box_norm[0] * w),
        int(box_norm[1] * h),
        int(box_norm[2] * w),
        int(box_norm[3] * h),
    )
    crop = im.crop((x0, y0, x1, y1))
    if mirror:
        crop = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    side = max(crop.size) + 64
    canvas = Image.new("RGB", (side, side), bg_pixel)
    canvas.paste(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    dst.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst, quality=95)
    return dst


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate multi-view 3D fox base mesh on HF Hunyuan3D-2.1")
    parser.add_argument("--turnaround-dir", default="qa/evidence/gate-1")
    parser.add_argument("--out-dir", default="build/hf_base_mesh")
    parser.add_argument("--mode", choices=["full_character", "head_only"], default="full_character")
    parser.add_argument("--octree-res", type=int, default=384)
    parser.add_argument("--steps", type=int, default=35)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    token = os.environ.get("HF_TOKEN")
    if not token:
        print("ERROR: HF_TOKEN environment variable is not set.", file=sys.stderr)
        return 1

    tdir = Path(args.turnaround_dir)
    out_dir = Path(args.out_dir) / args.mode
    out_dir.mkdir(parents=True, exist_ok=True)
    prep_dir = out_dir / "inputs"

    if args.mode == "head_only":
        # Strictly matched vertical band (y=0.12..0.415) across orthographic turnaround views
        front = _prepare_clean_crop(tdir / "option_a_turnaround_front.jpg", prep_dir / "front.png", (0.28, 0.12, 0.72, 0.415))
        back = _prepare_clean_crop(tdir / "option_a_turnaround_back.jpg", prep_dir / "back.png", (0.28, 0.12, 0.72, 0.415))
        left = _prepare_clean_crop(tdir / "option_a_turnaround_side.jpg", prep_dir / "left.png", (0.26, 0.12, 0.70, 0.415))
        right = _prepare_clean_crop(tdir / "option_a_turnaround_side.jpg", prep_dir / "right.png", (0.26, 0.12, 0.70, 0.415), mirror=True)
    else:
        # Full seated fox silhouette with kabuto and katana cleanly masked out
        front = _prepare_clean_crop(
            tdir / "option_a_turnaround_front.jpg",
            prep_dir / "front.png",
            (0.21, 0.12, 0.90, 0.89),
            mask_rects_norm=[(0.0, 0.70, 0.27, 1.0), (0.60, 0.84, 1.0, 1.0)],
        )
        back = _prepare_clean_crop(
            tdir / "option_a_turnaround_back.jpg",
            prep_dir / "back.png",
            (0.10, 0.12, 0.79, 0.89),
            mask_rects_norm=[(0.0, 0.84, 0.40, 1.0), (0.72, 0.72, 1.0, 1.0)],
        )
        left = _prepare_clean_crop(
            tdir / "option_a_turnaround_side.jpg",
            prep_dir / "left.png",
            (0.23, 0.12, 0.96, 0.87),
            mask_rects_norm=[(0.0, 0.72, 0.27, 1.0), (0.25, 0.865, 1.0, 1.0)],
        )
        right = _prepare_clean_crop(
            tdir / "option_a_turnaround_side.jpg",
            prep_dir / "right.png",
            (0.23, 0.12, 0.96, 0.87),
            mirror=True,
            mask_rects_norm=[(0.0, 0.72, 0.27, 1.0), (0.25, 0.865, 1.0, 1.0)],
        )

    print(f"Connecting to tencent/Hunyuan3D-2.1 ({args.mode}, octree={args.octree_res}, steps={args.steps})...")
    client = Client("tencent/Hunyuan3D-2.1", token=token, headers={"Authorization": f"Bearer {token}"})
    result = client.predict(
        image=None,
        mv_image_front=handle_file(str(front)),
        mv_image_back=handle_file(str(back)),
        mv_image_left=handle_file(str(left)),
        mv_image_right=handle_file(str(right)),
        steps=args.steps,
        guidance_scale=5.5,
        seed=args.seed,
        octree_resolution=args.octree_res,
        check_box_rembg=True,
        num_chunks=20000,
        randomize_seed=False,
        api_name="/shape_generation",
    )

    glb_src = Path(result[0])
    mesh_stats = result[2]
    used_seed = result[3]
    glb_dst = out_dir / f"fox_{args.mode}_base.glb"
    shutil.copy2(glb_src, glb_dst)

    meta = {
        "space": "tencent/Hunyuan3D-2.1",
        "mode": args.mode,
        "octree_resolution": args.octree_res,
        "steps": args.steps,
        "seed": used_seed,
        "output_glb": str(glb_dst),
        "size_mb": round(glb_dst.stat().st_size / (1024 * 1024), 3),
        "mesh_stats": mesh_stats,
    }
    (out_dir / "generation_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print("SUCCESS:", json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

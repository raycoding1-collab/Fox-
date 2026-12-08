#!/usr/bin/env python3
"""Create a labeled contact sheet from rendered QA views (supplement to full-res crops)."""

from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble labeled QA contact sheet")
    parser.add_argument("images", nargs="+", help="Input PNG paths")
    parser.add_argument("--cols", type=int, default=3)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    paths = [Path(p) for p in args.images]
    imgs = [Image.open(p).convert("RGB") for p in paths]
    w, h = imgs[0].size
    cols = max(1, args.cols)
    rows = (len(imgs) + cols - 1) // cols
    label_h = 28

    sheet = Image.new("RGB", (cols * w, rows * (h + label_h)), (18, 18, 20))
    draw = ImageDraw.Draw(sheet)

    for idx, (p, im) in enumerate(zip(paths, imgs)):
        r, c = divmod(idx, cols)
        x0, y0 = c * w, r * (h + label_h)
        if im.size != (w, h):
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        sheet.paste(im, (x0, y0 + label_h))
        draw.text((x0 + 8, y0 + 7), p.stem, fill=(235, 235, 240))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"Saved contact sheet: {out} ({sheet.size[0]}x{sheet.size[1]})")


if __name__ == "__main__":
    main()

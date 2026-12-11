#!/usr/bin/env python3
"""Generate Hero Fox base meshes from the approved Gate 1 Option A turnaround with TRELLIS (MIT) Spaces.

Runs on a GitHub Actions runner (full network) through the public Gradio API of a TRELLIS Space
(anonymous ZeroGPU quota unless HF_TOKEN is set). Two products:

  * fox_full_character_base.glb - multi-view (front, 3/4, side, back) seated kitsune samurai,
    floor props (kabuto helmet, katana) painted out with the studio backdrop first.
  * fox_head_hires_base.glb     - single-view head + neck ruff from the face close-up.

Every attempt (space, endpoint signature, timing, error) is written to generation_report.json so a
failed quota/queue attempt is diagnosable without re-running. Inputs are prepared deterministically
(`--prepare-only` writes them without calling any Space, for local visual verification).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

from PIL import Image, ImageDraw

VIEWS = ("front", "3quarter", "side", "back")

# Floor props to paint out, in normalized image coordinates of each 864x1152 turnaround view.
# ("poly", [(x, y), ...]) polygons for the kabuto helmet + stone, ("line", (x0, y0), (x1, y1), width) for the katana.
PROP_MASKS = {
    "front": [
        ("poly", [(0.00, 0.735), (0.285, 0.735), (0.285, 0.925), (0.00, 0.925)]),
        ("line", (0.630, 0.914), (0.970, 0.816), 0.050),
    ],
    "3quarter": [
        ("poly", [(0.00, 0.735), (0.285, 0.735), (0.285, 0.925), (0.00, 0.925)]),
        ("line", (0.640, 0.914), (0.980, 0.816), 0.050),
    ],
    "side": [
        ("poly", [(0.04, 0.735), (0.300, 0.735), (0.300, 0.925), (0.04, 0.925)]),
        ("line", (0.310, 0.894), (0.950, 0.876), 0.042),
    ],
    "back": [
        ("line", (0.015, 0.826), (0.390, 0.930), 0.050),
        ("poly", [(0.705, 0.735), (0.985, 0.735), (0.985, 0.940), (0.705, 0.940)]),
    ],
}

# Head-only crop of the face close-up: ears to the chest ruff, with the sode/do-maru corners painted out.
HEAD_BOX = (0.04, 0.03, 0.96, 0.72)
HEAD_ARMOR_MASKS = [
    ("poly", [(0.00, 0.60), (0.24, 0.60), (0.30, 0.76), (0.00, 0.76)]),
    ("poly", [(0.76, 0.60), (1.00, 0.60), (1.00, 0.76), (0.70, 0.76)]),
]


def _px(pt, w, h):
    return (pt[0] * w, pt[1] * h)


def _clean_plate(im: Image.Image) -> Image.Image:
    """Per-row backdrop colour sampled from both image edges (the studio backdrop has a vertical gradient)."""
    w, h = im.size
    plate = Image.new("RGB", (w, h))
    px = im.load()
    pp = plate.load()
    for y in range(h):
        samples = [px[x, y] for x in list(range(2, 14)) + list(range(w - 14, w - 2))]
        samples.sort(key=lambda c: c[0] + c[1] + c[2])
        c = samples[len(samples) // 2]
        for x in range(w):
            pp[x, y] = c
    return plate


def _paint_out(im: Image.Image, specs) -> Image.Image:
    w, h = im.size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    for spec in specs:
        if spec[0] == "poly":
            draw.polygon([_px(p, w, h) for p in spec[1]], fill=255)
        else:
            _, p0, p1, width = spec
            draw.line([_px(p0, w, h), _px(p1, w, h)], fill=255, width=max(2, int(width * w)))
    return Image.composite(_clean_plate(im), im, mask)


def prepare_inputs(gate1_dir: Path, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    prepared: dict[str, Path] = {}
    for view in VIEWS:
        im = Image.open(gate1_dir / f"option_a_turnaround_{view}.jpg").convert("RGB")
        im = _paint_out(im, PROP_MASKS[view])
        dst = out_dir / f"input_{view}.png"
        im.save(dst)
        prepared[view] = dst

    face = Image.open(gate1_dir / "option_a_turnaround_face_closeup.jpg").convert("RGB")
    face = _paint_out(face, HEAD_ARMOR_MASKS)
    w, h = face.size
    crop = face.crop((int(HEAD_BOX[0] * w), int(HEAD_BOX[1] * h), int(HEAD_BOX[2] * w), int(HEAD_BOX[3] * h)))
    plate = _clean_plate(crop)
    side = max(crop.size) + 96
    bg = plate.getpixel((0, crop.size[1] // 2))
    canvas = Image.new("RGB", (side, side), bg)
    canvas.paste(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    dst = out_dir / "input_head.png"
    canvas.save(dst)
    prepared["head"] = dst
    return prepared


def _api_signature(client) -> dict:
    try:
        return client.view_api(print_info=False, return_format="dict")
    except Exception as exc:  # noqa: BLE001
        return {"error": repr(exc)}


def _pick(endpoints: dict, *names: str) -> str | None:
    for n in names:
        if n in endpoints:
            return n
    return None


def _first_file(result) -> str | None:
    """Return the first .glb path found anywhere in a (possibly nested) Gradio result."""
    stack = [result]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str) and cur.lower().endswith(".glb") and os.path.exists(cur):
            return cur
        if isinstance(cur, dict):
            stack.extend(cur.values())
        elif isinstance(cur, (list, tuple)):
            stack.extend(cur)
    return None


def run_trellis(space: str, images: list[Path], out_glb: Path, seed: int, report: dict) -> bool:
    from gradio_client import Client, handle_file

    attempt = {"space": space, "images": [p.name for p in images], "seed": seed, "t_start": time.time()}
    report["attempts"].append(attempt)
    try:
        token = os.environ.get("HF_TOKEN") or None
        client = Client(space, hf_token=token) if token else Client(space)
        api = _api_signature(client)
        named = api.get("named_endpoints", {}) if isinstance(api, dict) else {}
        attempt["endpoints"] = {k: [p.get("parameter_name") for p in v.get("parameters", [])] for k, v in named.items()}

        if "/start_session" in named:
            client.predict(api_name="/start_session")

        files = [handle_file(str(p)) for p in images]
        multi = len(files) > 1
        pre_single = _pick(named, "/preprocess_image")
        pre_multi = _pick(named, "/preprocess_images")
        processed_single = files[0]
        processed_multi = None
        if multi and pre_multi:
            processed_multi = client.predict(images=[{"image": f, "caption": None} for f in files], api_name=pre_multi)
        if pre_single:
            processed_single = client.predict(image=files[0], api_name=pre_single)

        gen = _pick(named, "/generate_and_extract_glb", "/image_to_3d", "/generate")
        if gen is None:
            raise RuntimeError(f"No generation endpoint among {sorted(named)}")
        params = {p.get("parameter_name"): p for p in named[gen].get("parameters", [])}
        kwargs = {}
        for name, spec in params.items():
            if name == "image":
                kwargs[name] = processed_single
            elif name == "multiimages":
                kwargs[name] = processed_multi if (multi and processed_multi is not None) else []
            elif name == "seed":
                kwargs[name] = seed
            elif name == "is_multiimage":
                kwargs[name] = bool(multi and processed_multi is not None)
            elif name == "multiimage_algo":
                kwargs[name] = "multidiffusion"
            elif name == "ss_sampling_steps" or name == "slat_sampling_steps":
                kwargs[name] = 25
            elif name == "ss_guidance_strength":
                kwargs[name] = 7.5
            elif name == "slat_guidance_strength":
                kwargs[name] = 3.0
            elif name == "mesh_simplify":
                kwargs[name] = 0.90
            elif name == "texture_size":
                kwargs[name] = 2048
            elif name == "randomize_seed":
                kwargs[name] = False
            elif spec.get("parameter_has_default"):
                continue
        attempt["call"] = {"endpoint": gen, "kwargs": {k: (v if isinstance(v, (int, float, str, bool)) else type(v).__name__) for k, v in kwargs.items()}}
        result = client.predict(api_name=gen, **kwargs)
        glb = _first_file(result)
        if glb is None and "/extract_glb" in named:
            ex_params = [p.get("parameter_name") for p in named["/extract_glb"].get("parameters", [])]
            ex_kwargs = {k: v for k, v in (("mesh_simplify", 0.90), ("texture_size", 2048)) if k in ex_params}
            glb = _first_file(client.predict(api_name="/extract_glb", **ex_kwargs))
        if glb is None:
            raise RuntimeError(f"No .glb in result: {repr(result)[:600]}")
        out_glb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(glb, out_glb)
        attempt.update({"ok": True, "glb_bytes": out_glb.stat().st_size, "t_sec": round(time.time() - attempt["t_start"], 1)})
        return True
    except Exception as exc:  # noqa: BLE001
        attempt.update({"ok": False, "error": repr(exc)[:1500], "trace": traceback.format_exc()[-2500:],
                        "t_sec": round(time.time() - attempt["t_start"], 1)})
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gate1-dir", default="qa/evidence/gate-1")
    ap.add_argument("--out-dir", default="build/fox_meshes")
    ap.add_argument("--spaces", default="trellis-community/TRELLIS,microsoft/TRELLIS.2,cpuai/TRELLIS-2")
    ap.add_argument("--products", default="full_character,head_hires")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--prepare-only", action="store_true")
    args = ap.parse_args()

    out = Path(args.out_dir)
    inputs = prepare_inputs(Path(args.gate1_dir), out / "inputs")
    if args.prepare_only:
        print(json.dumps({k: str(v) for k, v in inputs.items()}, indent=2))
        return 0

    report: dict = {"spaces": args.spaces.split(","), "attempts": [], "products": {}}
    ok_any = False
    for product in [p.strip() for p in args.products.split(",") if p.strip()]:
        if product == "full_character":
            imgs = [inputs[v] for v in VIEWS]
        else:
            imgs = [inputs["head"]]
        dst = out / f"fox_{product}_base.glb"
        for space in report["spaces"]:
            if run_trellis(space.strip(), imgs, dst, args.seed, report):
                report["products"][product] = {"space": space.strip(), "file": dst.name}
                ok_any = True
                break
            # Single-view fallback for the full character on the same space (some Spaces lack multi-image)
            if product == "full_character" and run_trellis(space.strip(), [inputs["front"]], dst, args.seed, report):
                report["products"][product] = {"space": space.strip(), "file": dst.name, "single_view": True}
                ok_any = True
                break
    (out / "generation_report.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps({k: v for k, v in report.items() if k != "attempts"}, indent=2))
    for a in report["attempts"]:
        print(a.get("space"), a.get("images"), "OK" if a.get("ok") else f"FAIL {a.get('error', '')[:300]}")
    return 0 if ok_any else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Layer D — Deliverable verification checks (D1 4:4:4 intermediate segments + master film encodes, D2 8x 8K hero stills)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qa.tools.check_exposure import check_exposure
from qa.tools.check_fireflies import check_fireflies
from qa.tools.check_frames import check_frames
from qa.tools.common import write_json

ALLOWED_INTERMEDIATE_PIX_FMTS = {"gbrp10le", "yuv444p10le"}
GITHUB_RELEASE_MAX_BYTES = 2 * 1024 * 1024 * 1024  # 2.0 GiB GitHub per-file release asset limit


def _ffprobe_video(path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames,color_space,color_primaries,color_transfer,color_range",
        "-of", "json", str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)
    return data["streams"][0]


def check_d1_segment(
    seg_path: Path,
    expected_width: int = 3840,
    expected_height: int = 2160,
    max_bytes: int = GITHUB_RELEASE_MAX_BYTES,
) -> dict:
    """Verify an intermediate chunk segment is lossless full-chroma 4:4:4 10-bit FFV1 and < 2 GB."""
    size_bytes = seg_path.stat().st_size if seg_path.exists() else -1
    stream = _ffprobe_video(seg_path)
    codec_ok = stream.get("codec_name") == "ffv1"
    chroma_ok = stream.get("pix_fmt") in ALLOWED_INTERMEDIATE_PIX_FMTS
    res_ok = int(stream.get("width", 0)) == expected_width and int(stream.get("height", 0)) == expected_height
    fps_ok = stream.get("r_frame_rate") in ("24/1", "24")
    size_ok = 0 < size_bytes < max_bytes
    ok = codec_ok and chroma_ok and res_ok and fps_ok and size_ok
    return {
        "file": str(seg_path),
        "size_bytes": size_bytes,
        "size_gb": round(size_bytes / (1024.0**3), 4),
        "max_gb": round(max_bytes / (1024.0**3), 4),
        "codec": stream.get("codec_name"),
        "pix_fmt": stream.get("pix_fmt"),
        "width": int(stream.get("width", 0)),
        "height": int(stream.get("height", 0)),
        "r_frame_rate": stream.get("r_frame_rate"),
        "nb_read_frames": int(stream.get("nb_read_frames", 0)),
        "full_chroma_444_ok": chroma_ok,
        "under_2gb_ok": size_ok,
        "pass": ok,
    }


def check_d1_segments(
    seg_paths: list[Path],
    expected_width: int = 3840,
    expected_height: int = 2160,
) -> dict:
    results = [check_d1_segment(p, expected_width=expected_width, expected_height=expected_height) for p in seg_paths]
    all_pass = len(results) > 0 and all(r["pass"] for r in results)
    return {
        "check_id": "D1_SEGMENTS",
        "name": "Full-chroma 4:4:4 10-bit FFV1 intermediate segments (< 2 GB each)",
        "threshold": f"codec=ffv1, pix_fmt in {sorted(ALLOWED_INTERMEDIATE_PIX_FMTS)}, {expected_width}x{expected_height} @ 24 fps, size < 2.0 GB",
        "checked_count": len(results),
        "total_frames": sum(r["nb_read_frames"] for r in results),
        "pass": all_pass,
        "segments": results,
    }


def check_d1_film(
    h265_path: Path,
    h264_path: Path,
    expected_frames: int = 3456,
    expected_width: int = 3840,
    expected_height: int = 2160,
) -> dict:
    s_hevc = _ffprobe_video(h265_path)
    s_h264 = _ffprobe_video(h264_path)

    def _bt709_ok(s: dict) -> bool:
        return (
            s.get("color_space") == "bt709"
            and s.get("color_primaries") == "bt709"
            and s.get("color_transfer") == "bt709"
            and s.get("color_range") == "tv"
        )

    hevc_ok = (
        s_hevc.get("codec_name") == "hevc"
        and "10" in s_hevc.get("pix_fmt", "")
        and int(s_hevc.get("width", 0)) == expected_width
        and int(s_hevc.get("height", 0)) == expected_height
        and s_hevc.get("r_frame_rate") in ("24/1", "24")
        and int(s_hevc.get("nb_read_frames", 0)) == expected_frames
        and _bt709_ok(s_hevc)
    )
    h264_ok = (
        s_h264.get("codec_name") == "h264"
        and int(s_h264.get("width", 0)) == expected_width
        and int(s_h264.get("height", 0)) == expected_height
        and s_h264.get("r_frame_rate") in ("24/1", "24")
        and int(s_h264.get("nb_read_frames", 0)) == expected_frames
        and _bt709_ok(s_h264)
    )
    return {
        "check_id": "D1",
        "name": "Master film deliverables (H.265 10-bit + H.264, BT.709)",
        "threshold": f"{expected_width}x{expected_height} @ 24 fps, {expected_frames} frames, HEVC 10-bit + H.264, BT.709 tv-range color signaling",
        "h265": s_hevc,
        "h264": s_h264,
        "pass": hevc_ok and h264_ok,
    }


def check_d2_stills(
    still_paths: list[Path],
    allowlist_map: dict | None = None,
    crop_dir: Path | None = None,
) -> dict:
    a1 = check_frames(still_paths, expected_count=8, expected_width=7680, expected_height=4320)
    a2 = check_fireflies(still_paths, crop_dir=crop_dir, allowlist_map=allowlist_map)
    a7 = check_exposure(still_paths)
    return {
        "check_id": "D2",
        "name": "Eight 8K hero stills",
        "threshold": "8 stills at 7680x4320 passing A1, A2, and A7",
        "A1": a1,
        "A2": a2,
        "A7": a7,
        "pass": a1["pass"] and a2["pass"] and a7["pass"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Layer D deliverables (D1 segments/film, D2 8K stills)")
    parser.add_argument("--segments", nargs="*", default=[])
    parser.add_argument("--seg-width", type=int, default=3840)
    parser.add_argument("--seg-height", type=int, default=2160)
    parser.add_argument("--h265", default=None)
    parser.add_argument("--h264", default=None)
    parser.add_argument("--film-width", type=int, default=3840)
    parser.add_argument("--film-height", type=int, default=2160)
    parser.add_argument("--expected-frames", type=int, default=3456)
    parser.add_argument("--stills", nargs="*", default=[])
    parser.add_argument("--firefly-allowlist", default=None)
    parser.add_argument("--crop-dir", default=None)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    checks = {}
    if args.segments:
        checks["D1_SEGMENTS"] = check_d1_segments(
            [Path(s) for s in args.segments],
            expected_width=args.seg_width,
            expected_height=args.seg_height,
        )
    if args.h265 and args.h264:
        checks["D1"] = check_d1_film(
            Path(args.h265),
            Path(args.h264),
            expected_frames=args.expected_frames,
            expected_width=args.film_width,
            expected_height=args.film_height,
        )
    if args.stills:
        allow_map = json.loads(Path(args.firefly_allowlist).read_text(encoding="utf-8")) if args.firefly_allowlist else None
        checks["D2"] = check_d2_stills(
            [Path(s) for s in args.stills],
            allowlist_map=allow_map,
            crop_dir=Path(args.crop_dir) if args.crop_dir else None,
        )

    overall = bool(checks) and all(c["pass"] for c in checks.values())
    report = {"pass": overall, "checks": checks}
    write_json(args.output, report)
    for k, c in checks.items():
        print(f"[{k}] {'PASS' if c['pass'] else 'FAIL'} — {c['name']}")
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())

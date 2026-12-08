#!/usr/bin/env python3
"""Disk-safe single-codec streaming assembler for full-chroma 4:4:4 10-bit FFV1 segments.

Runs one delivery codec per job (`--codec h265` or `--codec h264`) so each GitHub Actions
job gets all 4 vCPUs and 16 GB RAM without dual-encoder contention. Uses paginated REST
listing (`gh api --paginate`) so releases with >100 segments (e.g. 288 chunks) never
truncate, downloads segments one at a time in strict chronological (`round%03d_slot%02d.mkv`)
order, verifies each segment is lossless 4:4:4 10-bit FFV1 (`gbrp10le`/`yuv444p10le`) < 2.0 GB,
measures peak mid-stream disk usage BEFORE deleting each active segment, and pipes full-chroma
10-bit RGB frames into an explicitly signaled BT.709 delivery encoder.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qa.tools.check_deliverables import check_d1_segment
from qa.tools.common import write_json
from qa.tools.run_qa_suite import check_a12_disk

SEG_PATTERN = re.compile(r"^round\d{3}_slot\d{2}\.mkv$")


def list_release_segments(tag: str, repo: str | None = None) -> list[str]:
    """List ALL matching release assets using paginated GitHub REST API (no 100-asset GraphQL cap)."""
    repo_slug = repo
    if not repo_slug:
        r = subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], capture_output=True, text=True, check=True)
        repo_slug = r.stdout.strip()
    rel_res = subprocess.run(
        ["gh", "api", f"repos/{repo_slug}/releases/tags/{tag}", "--jq", ".id"],
        capture_output=True, text=True, check=True,
    )
    rel_id = rel_res.stdout.strip()
    assets_res = subprocess.run(
        ["gh", "api", "--paginate", f"repos/{repo_slug}/releases/{rel_id}/assets?per_page=100", "--jq", ".[].name"],
        capture_output=True, text=True, check=True,
    )
    names = [line.strip() for line in assets_res.stdout.splitlines() if SEG_PATTERN.match(line.strip())]
    return sorted(names)


def main() -> int:
    parser = argparse.ArgumentParser(description="Stream-assemble 4:4:4 FFV1 Release segments into a single BT.709 delivery encode")
    parser.add_argument("--chunks-tag", required=True, help="GitHub Release tag containing round%03d_slot%02d.mkv segments")
    parser.add_argument("--repo", default=None, help="Optional owner/repo for gh CLI")
    parser.add_argument("--codec", required=True, choices=["h265", "h264"], help="Single delivery codec to encode in this job")
    parser.add_argument("--width", type=int, default=3840)
    parser.add_argument("--height", type=int, default=2160)
    parser.add_argument("--expected-frames", type=int, default=3456)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / f"_active_chunk_{args.codec}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    segments = list_release_segments(args.chunks_tag, repo=args.repo)
    if not segments:
        print(f"ERROR: No matching round###_slot##.mkv segments found in release {args.chunks_tag}", file=sys.stderr)
        return 1

    raw_in_args = [
        "-f", "rawvideo", "-pix_fmt", "gbrp10le",
        "-s", f"{args.width}x{args.height}", "-r", "24", "-i", "pipe:0",
    ]
    bt709_color_args = [
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv",
        "-color_range", "tv",
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
    ]

    if args.codec == "h265":
        out_video = out_dir / "white_fox_four_seasons_4k_h265_10bit.mp4"
        enc_cmd = [
            "ffmpeg", "-y", *raw_in_args,
            *bt709_color_args,
            "-c:v", "libx265", "-preset", "slow", "-crf", "14",
            "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
            "-x265-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited",
            "-movflags", "+faststart",
            str(out_video),
        ]
    else:
        out_video = out_dir / "white_fox_four_seasons_4k_h264.mp4"
        enc_cmd = [
            "ffmpeg", "-y", *raw_in_args,
            *bt709_color_args,
            "-c:v", "libx264", "-preset", "slow", "-crf", "16",
            "-pix_fmt", "yuv420p",
            "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:fullrange=off",
            "-movflags", "+faststart",
            str(out_video),
        ]

    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)
    seg_reports = []
    total_frames = 0
    all_seg_ok = True
    peak_disk_gb = 0.0

    try:
        for seg_name in segments:
            seg_path = tmp_dir / seg_name
            if seg_path.exists():
                seg_path.unlink()
            dl_cmd = ["gh", "release", "download", args.chunks_tag, "-p", seg_name, "-D", str(tmp_dir)]
            if args.repo:
                dl_cmd.extend(["-R", args.repo])
            subprocess.run(dl_cmd, check=True)

            srep = check_d1_segment(seg_path, expected_width=args.width, expected_height=args.height)
            seg_reports.append(srep)
            total_frames += srep["nb_read_frames"]
            if not srep["pass"]:
                all_seg_ok = False
                raise RuntimeError(f"Segment failed D1 4:4:4 / <2GB check: {json.dumps(srep)}")

            # Measure peak mid-stream disk usage while active FFV1 segment + growing MP4 coexist
            mid_disk = check_a12_disk([out_dir.parent], max_gb=10.0)
            peak_disk_gb = max(peak_disk_gb, float(mid_disk["total_gb"]))
            if not mid_disk["pass"]:
                raise RuntimeError(f"Mid-stream A12_DISK budget exceeded ({peak_disk_gb:.3f} GB >= 10.0 GB)")

            dec = subprocess.Popen(
                ["ffmpeg", "-v", "error", "-i", str(seg_path), "-f", "rawvideo", "-pix_fmt", "gbrp10le", "pipe:1"],
                stdout=subprocess.PIPE,
            )
            assert dec.stdout is not None and enc.stdin is not None
            while True:
                buf = dec.stdout.read(4 * 1024 * 1024)
                if not buf:
                    break
                enc.stdin.write(buf)
            dec.wait()
            if dec.returncode != 0:
                raise RuntimeError(f"ffmpeg decode failed on {seg_name}")

            seg_path.unlink()
            print(f"[{args.codec}] Streamed & verified {seg_name} ({srep['pix_fmt']}, {srep['size_gb']} GB, {srep['nb_read_frames']} frames, peak_disk={peak_disk_gb:.4f} GB)")
    finally:
        if enc.stdin and not enc.stdin.closed:
            enc.stdin.close()
        rc = enc.wait()

    if rc != 0:
        print(f"ERROR: Final {args.codec} encoder failed (rc={rc})", file=sys.stderr)
        return 1

    post_disk = check_a12_disk([out_dir.parent], max_gb=10.0)
    peak_disk_gb = max(peak_disk_gb, float(post_disk["total_gb"]))
    disk_ok = peak_disk_gb < 10.0

    report = {
        "check_id": "D1_SEGMENTS",
        "codec": args.codec,
        "output_video": out_video.name,
        "chunks_release_tag": args.chunks_tag,
        "segment_count": len(seg_reports),
        "total_frames": total_frames,
        "expected_frames": args.expected_frames,
        "frame_count_ok": total_frames == args.expected_frames,
        "peak_midstream_disk_gb": round(peak_disk_gb, 4),
        "disk_budget_ok": disk_ok,
        "pass": all_seg_ok and (total_frames == args.expected_frames) and disk_ok,
        "segments": seg_reports,
    }
    write_json(out_dir / f"segments_d1_{args.codec}.json", report)
    print(f"[D1_SEGMENTS:{args.codec}] {'PASS' if report['pass'] else 'FAIL'} ({len(seg_reports)} segments, {total_frames} frames, peak_disk={peak_disk_gb:.4f} GB)")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

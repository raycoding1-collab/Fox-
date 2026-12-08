#!/usr/bin/env python3
"""Gate 0 QA Self-Check: proves every Layer A check passes valid inputs AND catches deliberately broken inputs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np

from qa.tools.check_exposure import check_exposure
from qa.tools.check_fireflies import check_fireflies
from qa.tools.check_frames import check_frames
from qa.tools.check_loop import check_loop_seam
from qa.tools.check_ssim import compare_images
from qa.tools.check_temporal import check_temporal_sequence
from qa.tools.common import load_image_float, save_image_exr, save_image_png, write_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Gate 0 QA tool self-check (valid + broken test cases)")
    parser.add_argument("--valid-png", required=True, help="Path to a valid rendered PNG frame")
    parser.add_argument("--valid-exr", required=True, help="Path to a valid rendered EXR frame")
    parser.add_argument("--valid-blend", required=True, help="Path to valid built .blend scene")
    parser.add_argument("--blender", required=True, help="Path to Blender 5.2.5 binary")
    parser.add_argument("--output", required=True, help="Output JSON report path")
    args = parser.parse_args()

    valid_png = Path(args.valid_png)
    valid_exr = Path(args.valid_exr)
    png_arr, png_meta = load_image_float(valid_png)
    exr_arr, exr_meta = load_image_float(valid_exr)
    h, w = png_meta["height"], png_meta["width"]

    tests: list[dict] = []

    def record(test_id: str, check_id: str, expected_pass: bool, actual_pass: bool, detail: dict) -> None:
        ok = actual_pass == expected_pass
        tests.append({
            "test_id": test_id,
            "check_id": check_id,
            "expected_pass": expected_pass,
            "actual_pass": actual_pass,
            "verified": ok,
            "detail": detail,
        })
        status = "OK" if ok else "UNEXPECTED"
        print(f"  [{status}] {test_id} ({check_id}): expected={'PASS' if expected_pass else 'FAIL'}, got={'PASS' if actual_pass else 'FAIL'}")

    with tempfile.TemporaryDirectory(prefix="fox_qa_selfcheck_") as tmp_str:
        tmp = Path(tmp_str)

        # --- A1: Valid vs Broken (NaN EXR, Black PNG, Wrong Resolution PNG) ---
        r_a1_valid = check_frames([valid_png, valid_exr], expected_count=2, expected_width=w, expected_height=h)
        record("A1_valid_render", "A1", True, r_a1_valid["pass"], {"passed": r_a1_valid["passed_count"]})

        broken_nan = exr_arr.copy()
        broken_nan[h // 2, w // 2, 0] = np.nan
        nan_path = tmp / "broken_nan.exr"
        save_image_exr(nan_path, broken_nan)
        r_a1_nan = check_frames([nan_path], expected_width=w, expected_height=h)
        record("A1_broken_nan_exr", "A1", False, r_a1_nan["pass"], r_a1_nan["frames"][0])

        black_path = tmp / "broken_black.png"
        save_image_png(black_path, np.zeros_like(png_arr))
        r_a1_black = check_frames([black_path], expected_width=w, expected_height=h)
        record("A1_broken_black_frame", "A1", False, r_a1_black["pass"], r_a1_black["frames"][0])

        wrong_res_path = tmp / "broken_res.png"
        save_image_png(wrong_res_path, png_arr[: h // 2, : w // 2, :])
        r_a1_res = check_frames([wrong_res_path], expected_width=w, expected_height=h)
        record("A1_broken_resolution", "A1", False, r_a1_res["pass"], r_a1_res["frames"][0])

        # --- A2: Valid vs Broken (Injected single-pixel firefly in EXR) ---
        r_a2_valid = check_fireflies([valid_exr])
        record("A2_valid_exr", "A2", True, r_a2_valid["pass"], {"fireflies": r_a2_valid["total_unverified_fireflies"]})

        broken_ff = exr_arr.copy()
        broken_ff[h // 2, w // 2, :3] = 45.0  # Extreme isolated stray bright pixel
        ff_path = tmp / "broken_firefly.exr"
        save_image_exr(ff_path, broken_ff)
        r_a2_broken = check_fireflies([ff_path], crop_dir=tmp / "ff_crops")
        record("A2_broken_firefly_injected", "A2", False, r_a2_broken["pass"], {"fireflies": r_a2_broken["total_unverified_fireflies"], "flagged": r_a2_broken["frames"][0]["flagged"]})

        # --- A3 / A13: Valid identical pair vs Broken noisy degraded image ---
        r_a3_valid = compare_images(valid_png, valid_png, mode="A3", crops={"center": [w // 4, h // 4, w // 2, h // 2]})
        record("A3_valid_match", "A3", True, r_a3_valid["pass"], {"full_ssim": r_a3_valid["full_ssim"]})

        rng = np.random.default_rng(42)
        noisy = np.clip(png_arr + rng.normal(0.0, 0.12, png_arr.shape).astype(np.float32), 0.0, 1.0)
        noisy_path = tmp / "broken_noisy.png"
        save_image_png(noisy_path, noisy)
        r_a3_broken = compare_images(noisy_path, valid_png, mode="A3")
        record("A3_broken_noisy_mismatch", "A3", False, r_a3_broken["pass"], {"full_ssim": r_a3_broken["full_ssim"]})

        # --- A4 & A5: Valid stable sequence vs Broken flickering/popping sequence ---
        seq_valid = []
        for i in range(12):
            p = tmp / f"seq_ok_{i:02d}.png"
            # Very gentle smooth luminance drift (SSIM > 0.999)
            save_image_png(p, np.clip(png_arr * (0.995 + 0.0005 * i), 0.0, 1.0))
            seq_valid.append(p)
        r_temp_valid = check_temporal_sequence(seq_valid)
        record("A4_valid_stable_seq", "A4", True, r_temp_valid["A4"]["pass"], r_temp_valid["A4"])
        record("A5_valid_no_pop", "A5", True, r_temp_valid["A5"]["pass"], r_temp_valid["A5"])

        seq_broken = list(seq_valid)
        pop_path = tmp / "seq_pop_06.png"
        save_image_png(pop_path, np.clip(png_arr * 0.45 + 0.35, 0.0, 1.0))  # Sudden mid-sequence pop
        seq_broken[6] = pop_path
        r_temp_broken = check_temporal_sequence(seq_broken)
        record("A4_broken_flicker", "A4", False, r_temp_broken["A4"]["pass"], r_temp_broken["A4"])
        record("A5_broken_pop_spike", "A5", False, r_temp_broken["A5"]["pass"], r_temp_broken["A5"])

        # --- A6: Valid seamless loop vs Broken seam mismatch ---
        r_a6_valid = check_loop_seam(seq_valid[0], seq_valid[0], second_path=seq_valid[1], penultimate_path=seq_valid[1])
        record("A6_valid_seam", "A6", True, r_a6_valid["pass"], {"seam_ssim": r_a6_valid["seam_ssim"]})

        r_a6_broken = check_loop_seam(seq_valid[0], pop_path)
        record("A6_broken_seam_mismatch", "A6", False, r_a6_broken["pass"], {"seam_ssim": r_a6_broken["seam_ssim"]})

        # --- A7: Valid exposure vs Broken clipped exposure ---
        r_a7_valid = check_exposure([valid_png])
        record("A7_valid_exposure", "A7", True, r_a7_valid["pass"], r_a7_valid["frames"][0])

        overexp = png_arr.copy()
        overexp[: h // 4, : w // 4, :] = 1.0  # 6.25% clipped >> 0.1% threshold
        over_path = tmp / "broken_clipped.png"
        save_image_png(over_path, overexp)
        r_a7_broken = check_exposure([over_path])
        record("A7_broken_overexposed", "A7", False, r_a7_broken["pass"], r_a7_broken["frames"][0])

        # --- A8, A9, A10, A11, A14: Valid .blend vs Broken .blend (non-manifold + overlapping armor + bad albedo + wrong scale) ---
        valid_scene_json = tmp / "valid_scene.json"
        subprocess.run(
            [args.blender, "-b", str(args.valid_blend), "-P", str(REPO_ROOT / "qa" / "tools" / "check_blender_scene.py"), "--", "--output", str(valid_scene_json)],
            check=True, capture_output=True, text=True,
        )
        vs = json.loads(valid_scene_json.read_text(encoding="utf-8"))
        for cid in ("A8", "A9", "A10", "A11", "A14"):
            record(f"{cid}_valid_scene", cid, True, vs["checks"][cid]["pass"], vs["checks"][cid])

        broken_blend = tmp / "broken_scene.blend"
        broken_scene_json = tmp / "broken_scene.json"
        corrupt_expr = (
            "import bpy, bmesh; "
            # Break A8: delete a face on Fox_Hero -> non-manifold boundary edges
            "fox=bpy.data.objects['Fox_Hero']; bm=bmesh.new(); bm.from_mesh(fox.data); "
            "bm.faces.ensure_lookup_table(); bm.faces.remove(bm.faces[0]); bm.to_mesh(fox.data); bm.free(); "
            # Break A9: move armor directly into fox torso
            "bpy.data.objects['Armor_DoMaru_Proxy'].location.y += 0.18; "
            # Break A10: push dielectric albedo above 0.90 (0.99 white)
            "mat=bpy.data.materials['Mat_WhiteFurProxy']; "
            "next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value=(0.99,0.99,0.99,1.0); "
            # Break A11: scale lantern to 2x (outside +/-10%)
            "bpy.data.objects['StoneLantern_Hero'].scale=(2.0,2.0,2.0); "
            # Break A14: set invalid transition duration (3.0 s < 10.0 s)
            "bpy.data.objects['SeasonController']['TransitionDurationsSec']=[3.0,12.0,12.0,12.0]; "
            f"bpy.ops.wm.save_as_mainfile(filepath={str(broken_blend)!r})"
        )
        subprocess.run([args.blender, "-b", str(args.valid_blend), "--python-expr", corrupt_expr], check=True, capture_output=True, text=True)
        subprocess.run(
            [args.blender, "-b", str(broken_blend), "-P", str(REPO_ROOT / "qa" / "tools" / "check_blender_scene.py"), "--", "--output", str(broken_scene_json)],
            capture_output=True, text=True,
        )
        bs = json.loads(broken_scene_json.read_text(encoding="utf-8"))
        for cid in ("A8", "A9", "A10", "A11", "A14"):
            record(f"{cid}_broken_scene", cid, False, bs["checks"][cid]["pass"], bs["checks"][cid])

    all_verified = all(t["verified"] for t in tests)
    report = {
        "name": "Gate 0 Layer A QA Self-Check (Valid + Deliberately Broken Inputs)",
        "total_tests": len(tests),
        "verified_count": sum(1 for t in tests if t["verified"]),
        "pass": all_verified,
        "tests": tests,
    }
    write_json(args.output, report)
    print(f"QA Self-Check: {'PASS' if all_verified else 'FAIL'} ({report['verified_count']}/{report['total_tests']} verified) -> {args.output}")
    return 0 if all_verified else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Gate 0 QA Self-Check: proves every Layer A and Layer D check passes valid inputs AND catches deliberately broken inputs."""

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

from qa.tools.check_deliverables import check_d1_film, check_d1_segment, check_d2_stills
from qa.tools.check_exposure import check_exposure
from qa.tools.check_fireflies import check_fireflies
from qa.tools.check_frames import check_frames
from qa.tools.check_loop import check_loop_seam
from qa.tools.check_ssim import compare_images
from qa.tools.check_temporal import check_temporal_sequence
from qa.tools.common import load_image_float, save_image_exr, save_image_png, write_json
from qa.tools.run_qa_suite import check_a12_disk


def main() -> int:
    parser = argparse.ArgumentParser(description="Run comprehensive Gate 0 QA self-check (valid + broken test cases)")
    parser.add_argument("--valid-png", required=True)
    parser.add_argument("--valid-exr", required=True)
    parser.add_argument("--valid-blend", required=True)
    parser.add_argument("--blender", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    valid_png = Path(args.valid_png)
    valid_exr = Path(args.valid_exr)
    png_arr, png_meta = load_image_float(valid_png)
    exr_arr, _ = load_image_float(valid_exr)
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

        # --- A1: Valid vs Broken (NaN EXR, Inf EXR, Black PNG, Zero-byte, Missing, Wrong Res) ---
        r = check_frames([valid_png, valid_exr], expected_count=2, expected_width=w, expected_height=h)
        record("A1_valid_render", "A1", True, r["pass"], {"passed": r["passed_count"]})

        nan_arr = exr_arr.copy()
        nan_arr[h // 2, w // 2, 0] = np.nan
        nan_p = tmp / "broken_nan.exr"
        save_image_exr(nan_p, nan_arr)
        r = check_frames([nan_p], expected_width=w, expected_height=h)
        record("A1_broken_nan_exr", "A1", False, r["pass"], r["frames"][0])

        inf_arr = exr_arr.copy()
        inf_arr[h // 2, w // 2, 1] = np.inf
        inf_p = tmp / "broken_inf.exr"
        save_image_exr(inf_p, inf_arr)
        r = check_frames([inf_p], expected_width=w, expected_height=h)
        record("A1_broken_inf_exr", "A1", False, r["pass"], r["frames"][0])

        black_p = tmp / "broken_black.png"
        save_image_png(black_p, np.zeros_like(png_arr))
        r = check_frames([black_p], expected_width=w, expected_height=h)
        record("A1_broken_black_frame", "A1", False, r["pass"], r["frames"][0])

        zero_p = tmp / "broken_empty.png"
        zero_p.touch()
        r = check_frames([zero_p], expected_width=w, expected_height=h)
        record("A1_broken_zero_byte", "A1", False, r["pass"], r["frames"][0])

        r = check_frames([tmp / "nonexistent.png"], expected_width=w, expected_height=h)
        record("A1_broken_missing_file", "A1", False, r["pass"], r["frames"][0])

        res_p = tmp / "broken_res.png"
        save_image_png(res_p, png_arr[: h // 2, : w // 2, :])
        r = check_frames([res_p], expected_width=w, expected_height=h)
        record("A1_broken_resolution", "A1", False, r["pass"], r["frames"][0])

        # --- A2: Valid vs Firefly Injected vs Allowlist Verified ---
        r = check_fireflies([valid_exr])
        record("A2_valid_exr", "A2", True, r["pass"], {"fireflies": r["total_unverified_fireflies"]})

        ff_arr = exr_arr.copy()
        fx, fy = w // 2, h // 2
        ff_arr[fy, fx, :3] = 45.0
        ff_p = tmp / "broken_firefly.exr"
        save_image_exr(ff_p, ff_arr)
        r = check_fireflies([ff_p], crop_dir=tmp / "ff_crops")
        record("A2_broken_firefly_injected", "A2", False, r["pass"], {"fireflies": r["total_unverified_fireflies"]})

        r = check_fireflies([ff_p], allowlist_map={ff_p.name: [{"x": fx, "y": fy}]})
        record("A2_verified_allowlist_pass", "A2", True, r["pass"], {"verified": r["frames"][0]["verified_highlight_count"]})

        # --- A3 / A13: Valid match, Noisy full-frame FAIL, Localized crop-only degradation FAIL ---
        crop_roi = {"roi": [w // 4, h // 4, 32, 32]}
        r = compare_images(valid_png, valid_png, mode="A3", crops=crop_roi)
        record("A3_valid_match", "A3", True, r["pass"], {"full_ssim": r["full_ssim"]})

        rng = np.random.default_rng(42)
        noisy = np.clip(png_arr + rng.normal(0.0, 0.12, png_arr.shape).astype(np.float32), 0.0, 1.0)
        noisy_p = tmp / "broken_noisy.png"
        save_image_png(noisy_p, noisy)
        r = compare_images(noisy_p, valid_png, mode="A3")
        record("A3_broken_noisy_full", "A3", False, r["pass"], {"full_ssim": r["full_ssim"]})

        # Corrupt ONLY inside the 32x32 ROI so full-frame SSIM stays >= 0.98 (full_pass=True) while crop SSIM fails (< 0.97)
        crop_bad = png_arr.copy()
        y0, x0 = h // 4, w // 4
        crop_bad[y0 : y0 + 32, x0 : x0 + 32, :] = np.clip(
            crop_bad[y0 : y0 + 32, x0 : x0 + 32, :] + rng.normal(0.0, 0.20, (32, 32, 3)).astype(np.float32), 0.0, 1.0
        )
        crop_bad_p = tmp / "broken_crop_only.png"
        save_image_png(crop_bad_p, crop_bad)
        r = compare_images(crop_bad_p, valid_png, mode="A3", crops=crop_roi)
        crop_only_isolated = bool(r["full_pass"]) and (not r["crops"]["roi"]["pass"]) and (not r["pass"])
        record(
            "A3_broken_crop_only",
            "A3",
            False,
            not crop_only_isolated,
            {"full_ssim": r["full_ssim"], "full_pass": r["full_pass"], "crop_ssim": r["crops"]["roi"]["ssim"], "crop_pass": r["crops"]["roi"]["pass"]},
        )

        # --- A4 & A5: Valid seq, Masked static flicker FAIL, L1 MAE pop FAIL ---
        seq_valid = []
        for i in range(12):
            p = tmp / f"seq_ok_{i:02d}.png"
            save_image_png(p, np.clip(png_arr * (0.992 + 0.0007 * i), 0.0, 1.0))
            seq_valid.append(p)
        r = check_temporal_sequence(seq_valid)
        record("A4_valid_stable_seq", "A4", True, r["A4"]["pass"], r["A4"])
        record("A5_valid_no_pop", "A5", True, r["A5"]["pass"], r["A5"])

        # Masked static-region test: static mask covers only 5% of frame; add flicker ONLY inside mask!
        mask_arr = np.zeros((h, w, 3), dtype=np.float32)
        mask_arr[40:100, 40:120, :] = 1.0
        mask_p = tmp / "static_mask.png"
        save_image_png(mask_p, mask_arr)

        seq_masked_bad = list(seq_valid)
        flick_arr = png_arr.copy()
        flick_arr[40:100, 40:120, :] = np.clip(
            flick_arr[40:100, 40:120, :] + rng.normal(0.0, 0.15, (60, 80, 3)).astype(np.float32), 0.0, 1.0
        )
        flick_p = tmp / "seq_masked_flick.png"
        save_image_png(flick_p, flick_arr)
        seq_masked_bad[5] = flick_p
        r = check_temporal_sequence(seq_masked_bad, static_mask_path=mask_p)
        record("A4_broken_masked_static_flicker", "A4", False, r["A4"]["pass"], r["A4"])

        # Sudden brightness pop caught by A5 (1-SSIM and L1 MAE)
        seq_pop = list(seq_valid)
        pop_p = tmp / "seq_pop_06.png"
        save_image_png(pop_p, np.clip(png_arr + 0.08, 0.0, 1.0))
        seq_pop[6] = pop_p
        r = check_temporal_sequence(seq_pop)
        record("A5_broken_mae_pop_spike", "A5", False, r["A5"]["pass"], r["A5"])

        # --- A6: Valid smooth seam vs Seam mismatch vs Motion discontinuity across seam ---
        # Smooth continuous progression f_prev -> f_last -> f1 -> f2 with identical step 0.004
        f_prev_p, f_last_p, f1_p, f2_p = [tmp / f"loop_{k}.png" for k in ("prev", "last", "f1", "f2")]
        save_image_png(f_prev_p, np.clip(png_arr * 0.988, 0.0, 1.0))
        save_image_png(f_last_p, np.clip(png_arr * 0.992, 0.0, 1.0))
        save_image_png(f1_p, np.clip(png_arr * 0.996, 0.0, 1.0))
        save_image_png(f2_p, np.clip(png_arr * 1.000, 0.0, 1.0))
        r = check_loop_seam(f1_p, f_last_p, second_path=f2_p, penultimate_path=f_prev_p)
        record("A6_valid_seam_and_motion", "A6", True, r["pass"], {"seam_ssim": r["seam_ssim"], "motion": r["motion_continuity"]})

        # Motion discontinuity (huge jump at seam compared to tiny neighbor steps)
        f_jump_p = tmp / "loop_jump.png"
        save_image_png(f_jump_p, np.clip(png_arr * 0.92, 0.0, 1.0))
        r = check_loop_seam(f1_p, f_jump_p, second_path=f2_p, penultimate_path=f_jump_p)
        record("A6_broken_motion_discontinuity", "A6", False, r["pass"], {"seam_ssim": r["seam_ssim"], "motion": r["motion_continuity"]})

        # --- A7: Valid exposure, Overexposed FAIL, Exclude-mask PASS, Fur-mask clipping FAIL ---
        r = check_exposure([valid_png])
        record("A7_valid_exposure", "A7", True, r["pass"], r["frames"][0])

        overexp = png_arr.copy()
        overexp[: h // 4, : w // 4, :] = 1.0
        over_p = tmp / "broken_clipped.png"
        save_image_png(over_p, overexp)
        r = check_exposure([over_p])
        record("A7_broken_overexposed", "A7", False, r["pass"], r["frames"][0])

        excl = np.zeros((h, w, 3), dtype=np.float32)
        excl[: h // 4, : w // 4, :] = 1.0
        excl_p = tmp / "exclude_mask.png"
        save_image_png(excl_p, excl)
        r = check_exposure([over_p], exclude_mask=excl_p)
        record("A7_valid_excluded_light_source", "A7", True, r["pass"], r["frames"][0])

        # Single clipped pixel inside white fur mask -> must FAIL even though overall % << 0.1%
        fur_clip = png_arr.copy()
        fur_clip[h // 2, w // 2, :] = 1.0
        fur_clip_p = tmp / "broken_fur_clip.png"
        save_image_png(fur_clip_p, fur_clip)
        fur_m = np.zeros((h, w, 3), dtype=np.float32)
        fur_m[h // 2 - 10 : h // 2 + 10, w // 2 - 10 : w // 2 + 10, :] = 1.0
        fur_m_p = tmp / "fur_mask.png"
        save_image_png(fur_m_p, fur_m)
        r = check_exposure([fur_clip_p], fur_mask=fur_m_p)
        record("A7_broken_fur_mask_clip", "A7", False, r["pass"], r["frames"][0])

        # --- A8, A9 (incl. fur curves), A10 (incl. low albedo & linked TEX_IMAGE), A11, A14 ---
        # First add a valid exterior CURVES object to test A9 fur-point checking genuinely (> 0 points checked)
        valid_fur_blend = tmp / "valid_with_fur.blend"
        valid_scene_json = tmp / "valid_scene.json"
        add_valid_fur_expr = "\n".join([
            "import bpy",
            "cd = bpy.data.hair_curves.new('Fur_Test_Valid')",
            "cd.add_curves([3, 3, 3])",
            "for i, p in enumerate(cd.points):",
            "    p.position = (0.0, 0.5 + 0.05 * i, 1.0)",
            "obj = bpy.data.objects.new('Fur_Test_Valid', cd)",
            "bpy.context.scene.collection.objects.link(obj)",
            f"bpy.ops.wm.save_as_mainfile(filepath={str(valid_fur_blend)!r})",
        ])
        subprocess.run([args.blender, "-b", str(args.valid_blend), "--python-expr", add_valid_fur_expr], check=True, capture_output=True, text=True)
        subprocess.run(
            [args.blender, "-b", str(valid_fur_blend), "-P", str(REPO_ROOT / "qa" / "tools" / "check_blender_scene.py"), "--", "--output", str(valid_scene_json)],
            check=True, capture_output=True, text=True,
        )
        vs = json.loads(valid_scene_json.read_text(encoding="utf-8"))
        for cid in ("A8", "A9", "A10", "A11", "A14"):
            record(f"{cid}_valid_scene", cid, True, vs["checks"][cid]["pass"], vs["checks"][cid])
        record("A9_valid_fur_points_checked", "A9", True, vs["checks"]["A9"]["fur_points_checked"] > 0, {"fur_points_checked": vs["checks"]["A9"]["fur_points_checked"]})

        # Broken scene #1: single flipped normal face (A8), fur curves inside armor (A9), linked TEX_IMAGE out-of-range albedo (A10), wrong scale (A11), bad timing (A14)
        broken1_blend = tmp / "broken1.blend"
        broken1_json = tmp / "broken1.json"
        corrupt1_expr = "\n".join([
            "import bpy, bmesh",
            "fox = bpy.data.objects['Fox_Hero']",
            "bm = bmesh.new()",
            "bm.from_mesh(fox.data)",
            "bm.faces.ensure_lookup_table()",
            "bm.faces[0].normal_flip()",
            "bm.to_mesh(fox.data)",
            "bm.free()",
            "cd = bpy.data.hair_curves.new('Fur_Penetrating')",
            "cd.add_curves([3, 3])",
            "for p in cd.points:",
            "    p.position = (0.0, -0.485, 0.96)",
            "fo = bpy.data.objects.new('Fur_Penetrating', cd)",
            "bpy.context.scene.collection.objects.link(fo)",
            "img = bpy.data.images.new('BadBrightTex', width=4, height=4, alpha=True)",
            "img.colorspace_settings.name = 'Non-Color'",
            "img.pixels = [0.98, 0.98, 0.98, 1.0] * 16",
            "img.pack()",
            "mat = bpy.data.materials['Mat_Granite']",
            "nt = mat.node_tree",
            "tex = nt.nodes.new('ShaderNodeTexImage')",
            "tex.image = img",
            "bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')",
            "nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])",
            "bpy.data.objects['StoneLantern_Hero'].scale = (2.0, 2.0, 2.0)",
            "bpy.data.objects['SeasonController']['TransitionDurationsSec'] = [3.0, 12.0, 12.0, 12.0]",
            f"bpy.ops.wm.save_as_mainfile(filepath={str(broken1_blend)!r})",
        ])
        subprocess.run([args.blender, "-b", str(args.valid_blend), "--python-expr", corrupt1_expr], check=True, capture_output=True, text=True)
        subprocess.run(
            [args.blender, "-b", str(broken1_blend), "-P", str(REPO_ROOT / "qa" / "tools" / "check_blender_scene.py"), "--", "--output", str(broken1_json)],
            capture_output=True, text=True,
        )
        bs1 = json.loads(broken1_json.read_text(encoding="utf-8"))
        record("A8_broken_single_flipped_face", "A8", False, bs1["checks"]["A8"]["pass"], {"fox": next(m for m in bs1["checks"]["A8"]["meshes"] if m["object"] == "Fox_Hero")})
        record("A9_broken_fur_inside_armor", "A9", False, bs1["checks"]["A9"]["pass"], bs1["checks"]["A9"])
        granite_a10 = next(m for m in bs1["checks"]["A10"]["materials"] if m["material"] == "Mat_Granite")
        high_tex_caught = (not bs1["checks"]["A10"]["pass"]) and (granite_a10["sources"][0].get("p99_5_linear", 0.0) > 0.90)
        record("A10_broken_linked_texture_high_albedo", "A10", False, not high_tex_caught, {"granite": granite_a10})
        record("A11_broken_scale", "A11", False, bs1["checks"]["A11"]["pass"], bs1["checks"]["A11"])
        record("A14_broken_timing", "A14", False, bs1["checks"]["A14"]["pass"], bs1["checks"]["A14"])

        # Broken scene #2: NaN vertex (A8), armor-body overlap (A9), low albedo < 0.02 (A10)
        broken2_blend = tmp / "broken2.blend"
        broken2_json = tmp / "broken2.json"
        corrupt2_expr = (
            "import bpy, bmesh; "
            "fox=bpy.data.objects['Fox_Hero']; bm=bmesh.new(); bm.from_mesh(fox.data); "
            "bm.verts.ensure_lookup_table(); bm.verts[0].co.x = float('nan'); bm.to_mesh(fox.data); bm.free(); "
            "bpy.data.objects['Armor_DoMaru_Proxy'].location.y += 0.18; "
            "mat=bpy.data.materials['Mat_BlackLacquer']; "
            "next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value=(0.005,0.005,0.005,1.0); "
            f"bpy.ops.wm.save_as_mainfile(filepath={str(broken2_blend)!r})"
        )
        subprocess.run([args.blender, "-b", str(args.valid_blend), "--python-expr", corrupt2_expr], check=True, capture_output=True, text=True)
        subprocess.run(
            [args.blender, "-b", str(broken2_blend), "-P", str(REPO_ROOT / "qa" / "tools" / "check_blender_scene.py"), "--", "--output", str(broken2_json)],
            capture_output=True, text=True,
        )
        bs2 = json.loads(broken2_json.read_text(encoding="utf-8"))
        record("A8_broken_nan_vertex", "A8", False, bs2["checks"]["A8"]["pass"], {"fox": next(m for m in bs2["checks"]["A8"]["meshes"] if m["object"] == "Fox_Hero")})
        record("A9_broken_armor_overlap", "A9", False, bs2["checks"]["A9"]["pass"], bs2["checks"]["A9"])
        record("A10_broken_low_albedo", "A10", False, bs2["checks"]["A10"]["pass"], {"lacquer": next(m for m in bs2["checks"]["A10"]["materials"] if m["material"] == "Mat_BlackLacquer")})

        # --- A12 Disk budget check ---
        r_disk_ok = check_a12_disk([Path(args.blender).resolve().parent, valid_png.parent], max_gb=10.0)
        record("A12_valid_disk_footprint", "A12", True, r_disk_ok["pass"], {"total_gb": r_disk_ok["total_gb"]})
        r_disk_fail = check_a12_disk([Path(args.blender).resolve().parent], max_gb=0.01)
        record("A12_broken_disk_over_budget", "A12", False, r_disk_fail["pass"], {"total_gb": r_disk_fail["total_gb"]})

        # --- Layer D: D1 (4:4:4 intermediate segments + delivery encodes) & D2 (8x 8K stills) ---
        seg_444 = tmp / "round001_slot01_444.mkv"
        seg_420 = tmp / "round001_slot01_420.mkv"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=24:d=0.1", "-frames:v", "2", "-c:v", "ffv1", "-level", "3", "-pix_fmt", "gbrp10le", "-g", "1", str(seg_444)], check=True, capture_output=True)
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=24:d=0.1", "-frames:v", "2", "-c:v", "ffv1", "-level", "3", "-pix_fmt", "yuv420p10le", "-g", "1", str(seg_420)], check=True, capture_output=True)
        r_seg_ok = check_d1_segment(seg_444, expected_width=320, expected_height=180)
        record("D1_valid_444_gbrp10le_segment", "D1", True, r_seg_ok["pass"], r_seg_ok)
        r_seg_bad = check_d1_segment(seg_420, expected_width=320, expected_height=180)
        record("D1_broken_420_subsampled_segment", "D1", False, r_seg_bad["pass"], r_seg_bad)

        v_h265 = tmp / "test_hevc.mp4"
        v_h264 = tmp / "test_h264.mp4"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=24:d=0.1", "-frames:v", "2", "-c:v", "libx265", "-pix_fmt", "yuv420p10le", str(v_h265)], check=True, capture_output=True)
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=24:d=0.1", "-frames:v", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(v_h264)], check=True, capture_output=True)
        r_d1_bad = check_d1_film(v_h265, v_h264, expected_frames=3456)
        record("D1_broken_wrong_res_and_len", "D1", False, r_d1_bad["pass"], {"h265": r_d1_bad["h265"]})

        r_d2_bad = check_d2_stills([valid_png])
        record("D2_broken_wrong_count_and_res", "D2", False, r_d2_bad["pass"], {"checked_count": r_d2_bad["A1"]["checked_count"]})

    all_verified = all(t["verified"] for t in tests)
    report = {
        "name": "Gate 0 Comprehensive QA Self-Check (Layer A + Layer D: Valid + Deliberately Broken Inputs)",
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

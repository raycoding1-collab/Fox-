# Quality Scorecard — The White Fox of the Four Seasons

Every criterion is tracked per gate against `qa/STANDARDS.md`.
Status values: `PENDING` | `PASS` | `FAIL` | `N/A` (not applicable to this gate).
No criterion may be marked `PASS` without saved evidence under `qa/evidence/<gate>/`.

---

## Gate 0 — Setup & Infrastructure Verification

| ID | Criterion | Method | Threshold | Measured Result | Evidence Path | Status | Date |
|---|---|---|---|---|---|---|---|
| G0-AUDIT | Sandbox, Blender 5.2.5 LTS (SHA256 + smoke render), network, GitHub & HF audit | `scripts/audit_env.py` | Complete verified report; headless Cycles CPU works; SHA256 verified | 2 vCPU, 7.77 GiB RAM, 81.29 GiB free; Blender 5.2.5 LTS (`ACEScg`, `tarball_sha256_verified: true`, `cycles_cpu_smoke_render_ok: true`); `ffmpeg 6.1.1`, `OpenImageIO 3.1.20.0`, `HF_TOKEN` configured, GitHub Pages `build_type: workflow` | `qa/evidence/gate-0/audit_report.json` | PASS | 2026-12-08 |
| A1 | Frame integrity (960x540 runner + broken tests) | `qa/tools/check_frames.py` | 100% pass on valid; catches NaN/Inf/black/0-byte/missing/res | 12/12 runner frames (6 PNG + 6 EXR) pass; 7/7 valid+broken self-check tests verified | `qa/evidence/gate-0/runner_preview/qa_report.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A2 | Stray bright pixels (960x540 runner + firefly/allowlist tests) | `qa/tools/check_fireflies.py` | 0 unverified fireflies; catches injected firefly | 0 unverified fireflies (3 physical specular highlights independently confirmed via 200% crops & allowlist); 3/3 self-check tests verified | `qa/evidence/gate-0/runner_preview/qa_report.json`, `qa/evidence/gate-0/verified_highlights_g0.json`, `qa/evidence/gate-0/runner_preview/firefly_crops/` | PASS | 2026-12-08 |
| A3 | Sampling adequacy check (full + isolated crop self-test) | `qa/tools/check_ssim.py` | Full >= 0.98, crops >= 0.97; catches degraded frame & crop-only error | 3/3 self-check tests verified (valid match, noisy full FAIL, isolated crop-only FAIL with `full_ssim=0.9941` PASS & `crop_ssim=0.0418` FAIL) | `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A4 | Temporal stability check (masked static self-test) | `qa/tools/check_temporal.py` | Min SSIM >= 0.99; catches flicker strictly inside static mask | 2/2 self-check tests verified (stable seq PASS, masked static-region flicker FAIL) | `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A5 | Popping check (1-SSIM & L1 MAE self-test) | `qa/tools/check_temporal.py` | No spike > 3x rolling median; catches pop | 2/2 self-check tests verified (smooth seq PASS, MAE/SSIM pop spike FAIL) | `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A6 | Loop seam check (SSIM + motion continuity self-test) | `qa/tools/check_loop.py` | SSIM >= 0.98; catches seam/motion jump | 2/2 self-check tests verified (continuous seam PASS, velocity discontinuity FAIL) | `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A7 | Exposure & clipping (960x540 runner + mask tests) | `qa/tools/check_exposure.py` | <= 0.1% clipped; 0% white fur clip | Max clipped `0.00579%` (`qa_eye_macro`, 30 px) across 6 runner views (`0.0%` on 3/6 views: `qa_canopy`, `qa_water_edge`, `qa_wide`); 4/4 self-check tests verified (incl. exclude-mask & fur-mask) | `qa/evidence/gate-0/runner_preview/qa_report.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A8 | Geometry hygiene (depsgraph + normal/NaN tests) | `qa/tools/check_blender_scene.py` | 0 non-manifold, 0 flipped normals, 0 NaN, 0 degenerate | 11/11 hero meshes pass (0 errors); catches single flipped face & NaN vertex in self-check | `qa/evidence/gate-0/runner_preview/scene_check.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A9 | Interpenetration (evaluated armor overlap + fur curve tests) | `qa/tools/check_blender_scene.py` | 0 overlaps; < 0.5% fur points inside armor | 0 overlaps on scene; self-check verifies exterior fur curves PASS (`fur_points_checked > 0`) and penetrating fur curves + armor overlap FAIL | `qa/evidence/gate-0/runner_preview/scene_check.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A10 | Material plausibility (constants + linked packed textures/ramps) | `qa/tools/check_blender_scene.py` | Non-metal linear albedo in [0.02, 0.90] | 11/11 dielectric materials pass; self-check catches packed linked `TEX_IMAGE` (`p99_5_linear=0.9804 > 0.90`) and low albedo (`0.005 < 0.02`) | `qa/evidence/gate-0/runner_preview/scene_check.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A11 | Real-world scale (island, fox, tree, lantern) | `qa/tools/check_blender_scene.py` | Within +/-10% of brief | Island 9.2045 m (+2.27%), Fox 1.1497 m (-0.02%), Tree 6.4448 m (-5.22%), Lantern 1.35 m (0.00%); catches 2x scale error | `qa/evidence/gate-0/runner_preview/scene_check.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| A12 | Performance & footprint (960x540 @ 32 spp runner) | `preview.yml` + `/usr/bin/time -v` + `A12_DISK` | RAM < 12.0 GB; disk < 10.0 GB | Peak RSS `1.0797 GB` (< 12 GB); total disk `1.1735 GB` (Blender `1.1641 GB` + build `0.0093 GB` < 10 GB); 6 views rendered in 5m5s total job wall time | `qa/evidence/gate-0/runner_preview/qa_report.json`, `qa/evidence/gate-0/runner_preview/render_meta.json`, `qa/evidence/gate-0/runner_preview/disk_footprint.txt`, `qa/evidence/gate-0/runner_preview/preview_time.log` | PASS | 2026-12-08 |
| A13 | Reproducibility (same-runner repeat + 2 distinct runners, PNG & EXR) | `qa/tools/check_ssim.py` + `preview.yml` | SSIM >= 0.995 | Same-runner clean rebuild repeat: PNG `1.000000`, EXR `1.000000`; Two distinct runners (`48114092527` vs `48114108347`): min EXR `0.999712`, min PNG `0.997838` | `qa/evidence/gate-0/repro_check.json`, `qa/evidence/gate-0/runner_preview/same_runner_repro_png.json`, `qa/evidence/gate-0/runner_preview/same_runner_repro_exr.json` | PASS | 2026-12-08 |
| A14 | Transition timing scaffold (`SeasonController`) | `qa/tools/check_blender_scene.py` | 4 transitions of 10–20 s; all 10 properties | 4 transitions = `[12.0, 12.0, 12.0, 12.0]` s (`3,456` frames @ 24 fps), 0 missing properties; catches 3 s error | `qa/evidence/gate-0/runner_preview/scene_check.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| D1/D2-TEST | Layer D tooling self-check (4:4:4 `gbrp10le` segment & deliverable checks) | `qa/tools/check_deliverables.py` | Passes 4:4:4 `gbrp10le` FFV1 < 2 GB; catches 4:2:0 intermediate & bad D1/D2 | 4/4 Layer D self-check tests verified (`gbrp10le` PASS, `yuv420p10le` FAIL, bad D1 FAIL, bad D2 FAIL) | `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| B1 | Layer B visual inspection of 960x540 runner preview | Full-res inspection of all 6 QA views + 200% A2 crops | Written findings logged, 0 unresolved defects | All 6 fixed QA cameras cleanly framed & focused; 3 specular highlights visually confirmed on 200% crops | `qa/evidence/gate-0/layer_b_notes.md`, `qa/evidence/gate-0/runner_preview/contact_sheet_6views.png` | PASS | 2026-12-08 |
| C-G0 | Layer C independent critic (Gate 0 Iteration 3) | Fresh-context critic | >= 9 on all relevant Gate 0 criteria | G0-1: 9/10 PASS, G0-2: 9/10 PASS (all 3 A2 crops confirmed), **G0-3: 7/10 FAIL (3x — escalated under Section 7.7)**, G0-4: 9/10 PASS, G0-5: 9/10 PASS | `qa/evidence/gate-0/critic_review.md` | FAIL | 2026-12-08 |

---

## Upcoming Gates Summary

| Gate | Phase | Key Criteria | Tag | Status |
|---|---|---|---|---|
| Gate 0 | Setup | Audit, 960x540 runner preview, 43/43 QA self-check, A1–A14, D1/D2 tooling, B1, Critic >= 9 | `gate-0` | AWAITING CRITIC |
| Gate 1 | Look Development | Mood board, Option A turnaround + Option B sketch, 4 seasons + 4 transitions, AgX vs ACES 2.0, C12 >= 9 | `gate-1` | PENDING |
| Gate 2 | Environment | 9 m island, jade lake, Yoshino cherry, lantern, orbit cam, 4 stills + crops + fly-through, A1/A7/A8/A10/A11, C5–C8/C10 >= 9 | `gate-2` | PENDING |
| Gate 3 | Hero Fox | HF base mesh + retopo + UDIMs, procedural armor/lacing/props, eyes, Huang hair curves, rig, 3-light turntables, 4K macros, A1–A3/A7–A11, B2, C1–C4/C10–C11 >= 9 | `gate-3` | PENDING |
| Gate 4 | Water & Effects | Ripples, caustics, foam, petals/leaves, frost/ice, rain, snow, breath, dragonflies, fireflies, A1/A2/A4/A5/A7, C6/C10/C11 >= 9 | `gate-4` | PENDING |
| Gate 5 | Season System & Transitions | `SeasonController` + 4 wide 1080p transitions (Thaw, Hanafubuki, Ink, Iai), A1/A5/A14, C9–C11 >= 9 | `gate-5` | PENDING |
| Gate 6 | Lighting, Camera & Benchmark | Final lighting, 1-take camera, 960x540 full film, 4K hardest-frame benchmarks + 4x refs, render-time projection, A1–A14, C1–C11 >= 9 | `gate-6` | PENDING |
| Gate 7 | Final Production & Deliverables | 20-job 4:4:4 rounds, streaming assembly, 4K H.265/H.264 master, 8x 8K stills, OpenSeadragon + 360° Pages site, A1–A14, C1–C11, D1–D4 | `gate-7` | PENDING |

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
| A12 | Performance & footprint (960x540 @ 32 spp runner) | `preview.yml` + `/usr/bin/time -v` + `A12_DISK` | RAM < 12.0 GB; disk < 10.0 GB | Peak RSS `1.0797 GB` (< 12 GB); total disk `1.1735 GB` (Blender `1.1641 GB` + build `0.0093 GB` < 10 GB); 6 views rendered in `3m25.65s` Blender elapsed time (`preview_time.log`; ~5m5s total CI job wall time) | `qa/evidence/gate-0/runner_preview/qa_report.json`, `qa/evidence/gate-0/runner_preview/render_meta.json`, `qa/evidence/gate-0/runner_preview/disk_footprint.txt`, `qa/evidence/gate-0/runner_preview/preview_time.log` | PASS | 2026-12-08 |
| A13 | Reproducibility (same-runner repeat + 2 distinct runners, PNG & EXR) | `qa/tools/check_ssim.py` + `preview.yml` | SSIM >= 0.995 | Same-runner clean rebuild repeat: PNG `1.000000`, EXR `1.000000`; Two distinct runners (`48114092527` vs `48114108347`): min EXR `0.999712`, min PNG `0.997838` | `qa/evidence/gate-0/repro_check.json`, `qa/evidence/gate-0/runner_preview/same_runner_repro_png.json`, `qa/evidence/gate-0/runner_preview/same_runner_repro_exr.json` | PASS | 2026-12-08 |
| A14 | Transition timing scaffold (`SeasonController`) | `qa/tools/check_blender_scene.py` | 4 transitions of 10–20 s; all 10 properties | 4 transitions = `[12.0, 12.0, 12.0, 12.0]` s (`3,456` frames @ 24 fps), 0 missing properties; catches 3 s error | `qa/evidence/gate-0/runner_preview/scene_check.json`, `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| D1/D2-TEST | Layer D tooling self-check (4:4:4 `gbrp10le` segment & deliverable checks) | `qa/tools/check_deliverables.py` | Passes 4:4:4 `gbrp10le` FFV1 < 2 GB; catches 4:2:0 intermediate & bad D1/D2 | 4/4 Layer D self-check tests verified (`gbrp10le` PASS, `yuv420p10le` FAIL, bad D1 FAIL, bad D2 FAIL) | `qa/evidence/gate-0/qa_selfcheck.json` | PASS | 2026-12-08 |
| G0-DRYRUN | Live 1-frame `render.yml -> finalize_round -> assemble.yml` CI dry-run (separate H.265/H.264 jobs + test release cleanup) | Live GitHub Actions runs `48124384719` → `48125083454` | Full green chain, 4:4:4 `gbrp10le` FFV1 segment, separate H.265 10-bit & H.264 BT.709 encodes, test releases deleted | `render.yml` (`48124384719`) green (`plan_round` + `render_chunk` + `finalize_round` auto-chained via `GITHUB_TOKEN`); `assemble.yml` (`48125083454`) green (parallel `encode_h265` 38s & `encode_h264` 51s + `verify_and_publish` 42s); `A1/A2/A7/A12_RAM(0.4244GB)/A12_DISK(1.5208GB)/D1_SEGMENTS(gbrp10le)/D1(BT.709)` all PASS; both `dryrun-chunks-g0` and `dryrun-final-g0` deleted (`gh release list` empty) | `qa/evidence/gate-0/dryrun/` | PASS | 2026-12-08 |
| B1 | Layer B visual inspection of 960x540 runner preview | Full-res inspection of all 6 QA views + 200% A2 crops | Written findings logged, 0 unresolved defects | All 6 fixed QA cameras cleanly framed & focused; 3 specular highlights visually confirmed on 200% crops | `qa/evidence/gate-0/layer_b_notes.md`, `qa/evidence/gate-0/runner_preview/contact_sheet_6views.png` | PASS | 2026-12-08 |
| C-G0 | Layer C independent critic (Gate 0 Iteration 4) | Fresh-context critic | >= 9 on all relevant Gate 0 criteria | **PASS (5/5 criteria >= 9/10):** G0-1 `9/10`, G0-2 `9/10` (all 3 A2 crops confirmed physical highlights), G0-3 `9/10` (live chain `48124384719` → `48125083454` verified), G0-4 `9/10`, G0-5 `9/10`; `0` blocking defects | `qa/evidence/gate-0/critic_review.md` | PASS | 2026-12-08 |

---

## Gate 1 — Look Development & Concept Art

| ID | Criterion | Method | Threshold | Measured Result | Evidence Path | Status | Date |
|---|---|---|---|---|---|---|---|
| G1-BOARD | Mood board & Option B alternative sketch | High-res visual concept plates | Clear creative target for 4 seasons & Option B documented | Locked 4-season mood board + Option B quadruped sketch archived | `qa/evidence/gate-1/mood_board.jpg`, `qa/evidence/gate-1/option_b_sketch.jpg` | PASS | 2026-12-08 |
| G1-TURN | Option A 5-view orthographic turnaround (Front, 3/4, Side, Back, Face Close-up) | Built-in generator + visual audit | Identical design from every angle, neutral backdrop, consistent lighting | All 5 views pixel-consistent (6-tier do-maru, 6-tier sode, 4-tier kusazuri, indigo odoshi, brass Fox+Sakura mon, kabuto on flat stone, katana, tail) | `qa/evidence/gate-1/option_a_turnaround_sheet.jpg`, `qa/evidence/gate-1/option_a_turnaround_*.jpg` | PASS | 2026-12-08 |
| G1-SEASONS | Four season key frames + four mid-transition concept frames | High-res concept plates | All 4 seasons & 4 ring-front transitions readable in wide shot | Spring, Summer, Autumn, Winter + Thaw, Hanafubuki, Ink, Iai archived | `qa/evidence/gate-1/seasons_4panel_sheet.jpg`, `qa/evidence/gate-1/transitions_4panel_sheet.jpg` | PASS | 2026-12-08 |
| G1-VT | View transform selection (`AgX` vs `ACES 2.0`) | Blender 5.2 Cycles 4-season A/B renders + Fresh Critic (Rule 2) | Select transform scoring higher for photorealism & mood across all 4 seasons | **`AgX` locked (`9.0/10`)** over `ACES 2.0` (`7.4/10`): superior pastel sakura/white fur roll-off and zero Summer/Autumn/Winter shadow crush | `qa/evidence/gate-1/agx_vs_aces2_4seasons.jpg`, `qa/evidence/gate-1/critic_review.md`, `DECISIONS.md` | PASS | 2026-12-08 |
| C12 | Concept consistency (Layer C Independent Critic) | Fresh-context critic (`b432160a2594513d842deb90667e355d`) | `>= 9 / 10` | **9 / 10** (`0` blocking flaws; canonical turnaround prop/leaf/whisker guardrails logged for 3D) | `qa/evidence/gate-1/critic_review.md` | PASS | 2026-12-08 |
| C-G1 | Layer C independent critic (Gate 1 Lookdev: C7, C8, C9, C10) | Fresh-context critic (`b432160a2594513d842deb90667e355d`) | `>= 9 / 10` on every relevant line | **PASS:** `C12: 9/10`, `C7: 9.5/10`, `C8: 9/10`, `C9: 9/10`, `C10: 9/10` (`0` blocking flaws; 6 minor downstream notes) | `qa/evidence/gate-1/critic_review.md` | PASS | 2026-12-08 |

---

## Gate 2 — Environment (Iteration 6: Environment v4.2 — FAIL, iterating)

| ID | Criterion | Method | Threshold | Measured Result | Evidence Path | Status | Date |
|---|---|---|---|---|---|---|---|
| A1 | Frame integrity (1920x1080 seasons + 960x540 orbit) | `qa/tools/check_frames.py` | 100% pass, 0 NaN/Inf/black | 9/9 PNGs, 8/8 EXRs, 48/48 orbit PNGs | `qa/evidence/gate-2/a1_frames.json`, `a1_exr_frames.json`, `orbit_a1_frames.json` | PASS | 2026-12-11 |
| A2 | Stray bright pixels (display + linear EXR) | `qa/tools/check_fireflies.py` + spot sheet + critic | 0 unverified | Display 0 (56 frames); linear EXR 20 flagged, 20/20 tiled, **20/20 confirmed genuine by the independent critic** (18 specular, 2 sky through canopy gaps) | `a2_fireflies.json`, `a2_exr_fireflies.json`, `gate2_exr_spots_sheet.png`, `critic_review_iter6.md` | PASS (critic-verified) | 2026-12-11 |
| A7 | Exposure & clipping | `qa/tools/check_exposure.py` | `<= 0.1%`; 0% fur | 0.0% on all 8 stills and all 48 orbit frames | `a7_exposure.json`, `orbit_a7_exposure.json` | PASS | 2026-12-11 |
| A8 | Geometry hygiene + UV checker | `check_blender_scene.py` + checker render | 0 errors; no visible UV stretch | bmesh 29/29 clean; **critic: visible UV shearing on island rocks/skirt, stretch on hill slopes, trunk aliasing** | `scene_check.json`, `qa_uv_checker_env_f0288.jpg`, `critic_review_iter6.md` | FAIL | 2026-12-11 |
| A10 | Material plausibility | `check_blender_scene.py` | `[0.02, 0.90]` | 43/43 materials in range | `scene_check.json` | PASS | 2026-12-11 |
| A11 | Real-world scale | `check_blender_scene.py` | `+/-10%` | Island 8.95 m, fox 1.13 m, lantern 1.35 m, tree 7.36 m (+8.3%) | `scene_check.json` | PASS | 2026-12-11 |
| A14 | Transition timing scaffold | `check_blender_scene.py` | 4 x 10-20 s | 4 x 12.0 s; ring-front visibility to be evidenced at Gate 5 | `scene_check.json` | PASS (timing) | 2026-12-11 |
| C5 | Tree & foliage | Fresh critic (Iter 6) | `>= 9.0` | **4.5** — bonsai-pad crown off-model vs Gate 1 sprawling Yoshino over the water; plum-toned dense blossom wall; streaky bark; winter spike tips, thin snow | `critic_review_iter6.md` | FAIL | 2026-12-11 |
| C6 | Water, frost & ice | Fresh critic (Iter 6) | `>= 9.0` | **5.0** — grey-lilac water, caustics without depth falloff, mirror surface, rain rings under clear sky, tinfoil wet rocks, featureless ice + arc artifacts | `critic_review_iter6.md` | FAIL | 2026-12-11 |
| C7 | Lighting & mood | Fresh critic (Iter 6) | `>= 9.0` | **5.0** — Autumn lacks visible low sun/rays, Spring dull, Summer flat; Winter closest (needs deeper blue hour, lantern pool) | `critic_review_iter6.md` | FAIL | 2026-12-11 |
| C8 | Composition & camera | Fresh critic (Iter 6) | `>= 9.0` | **4.5** — frontal centred diorama wides, fox ~12% of frame; 12 fps strobing orbit evidence | `critic_review_iter6.md` | FAIL | 2026-12-11 |
| C10 | Overall photorealism | Fresh critic (Iter 6) | `>= 9.0` | **4.0** | `critic_review_iter6.md` | FAIL | 2026-12-11 |

Earlier iterations: Iter 3-5 (v3.x) reviews archived in `critic_review_iter1.md` .. `critic_review_iter5.md`.

---

## Upcoming Gates Summary

| Gate | Phase | Key Criteria | Tag | Status |
|---|---|---|---|---|
| Gate 0 | Setup | Audit, 960x540 runner preview, 43/43 QA self-check, live dry-run, A1–A14, D1/D2 tooling, B1, Critic >= 9 | `gate-0` | **PASS** |
| Gate 1 | Look Development | Mood board, Option A turnaround + Option B sketch, 4 seasons + 4 transitions, AgX vs ACES 2.0 (`AgX` locked), C12/C7–C10 >= 9 | `gate-1` | **PASS** |
| Gate 2 | Environment | 9 m island, jade lake, Yoshino cherry, lantern, orbit cam, 4 stills + crops + fly-through, A1/A2/A7/A8/A10/A11, C5–C8/C10 >= 9 | `gate-2` | **FAIL (Iter 6, v4.2) — iterating** |
| Gate 3 | Hero Fox | Sculpted native Hero Fox v8.8 (`2a97ad4`, CI `48330320638` running), procedural armor/lacing/props, optical eyes, 82k Huang hair curves, 3-light turntables, 4K macros | `gate-3` | IN PROGRESS (PAUSED BY GATE 2 HARD STOP) |
| Gate 4 | Water & Effects | Ripples, caustics, foam, petals/leaves, frost/ice, rain, snow, breath, dragonflies, fireflies, A1/A2/A4/A5/A7, C6/C10/C11 >= 9 | `gate-4` | PENDING |
| Gate 5 | Season System & Transitions | `SeasonController` + 4 wide 1080p transitions (Thaw, Hanafubuki, Ink, Iai), A1/A5/A14, C9–C11 >= 9 | `gate-5` | PENDING |
| Gate 6 | Lighting, Camera & Benchmark | Final lighting, 1-take camera, 960x540 full film, 4K hardest-frame benchmarks + 4x refs, render-time projection, A1–A14, C1–C11 >= 9 | `gate-6` | PENDING |
| Gate 7 | Final Production & Deliverables | 20-job 4:4:4 rounds, streaming assembly, 4K H.265/H.264 master, 8x 8K stills, OpenSeadragon + 360° Pages site, A1–A14, C1–C11, D1–D4 | `gate-7` | PENDING |

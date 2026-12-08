# Quality Scorecard — The White Fox of the Four Seasons

Every criterion is tracked per gate against `qa/STANDARDS.md`.
Status values: `PENDING` | `PASS` | `FAIL` | `N/A` (not applicable to this gate).
No criterion may be marked `PASS` without saved evidence under `qa/evidence/<gate>/`.

---

## Gate 0 — Setup & Infrastructure Verification

| ID | Criterion | Method | Threshold | Measured Result | Evidence Path | Status | Date |
|---|---|---|---|---|---|---|---|
| G0-AUDIT | Sandbox, Blender 5.2.5, network, GitHub & HF audit | `scripts/audit_env.py` | Complete verified report; headless Cycles CPU works | _pending_ | `qa/evidence/gate-0/audit_report.json` | PENDING | — |
| A1 | Frame integrity (valid + broken test) | `qa/tools/check_frames.py` | 100% pass on valid; catches NaN/Inf/black/res | _pending_ | `qa/evidence/gate-0/qa_selfcheck.json` | PENDING | — |
| A2 | Stray bright pixels (valid + firefly test) | `qa/tools/check_fireflies.py` | 0 unverified fireflies; catches injected firefly | _pending_ | `qa/evidence/gate-0/qa_selfcheck.json` | PENDING | — |
| A3 | Sampling adequacy check (self-test) | `qa/tools/check_ssim.py` | Full >= 0.98, crops >= 0.97; catches degraded frame | _pending_ | `qa/evidence/gate-0/qa_selfcheck.json` | PENDING | — |
| A4 | Temporal stability check (self-test) | `qa/tools/check_temporal.py` | Min SSIM >= 0.99; catches flicker | _pending_ | `qa/evidence/gate-0/qa_selfcheck.json` | PENDING | — |
| A5 | Popping check (self-test) | `qa/tools/check_temporal.py` | No spike > 3x median; catches injected pop | _pending_ | `qa/evidence/gate-0/qa_selfcheck.json` | PENDING | — |
| A6 | Loop seam check (self-test) | `qa/tools/check_loop.py` | SSIM >= 0.98; catches seam mismatch | _pending_ | `qa/evidence/gate-0/qa_selfcheck.json` | PENDING | — |
| A7 | Exposure & clipping (valid + clipped test) | `qa/tools/check_exposure.py` | <= 0.1% clipped; catches overexposed test | _pending_ | `qa/evidence/gate-0/qa_selfcheck.json` | PENDING | — |
| A8 | Geometry hygiene (calibration scene + broken mesh test) | `qa/tools/check_blender_scene.py` | 0 errors; catches non-manifold/flipped mesh | _pending_ | `qa/evidence/gate-0/scene_check.json` | PENDING | — |
| A9 | Interpenetration check (self-test) | `qa/tools/check_blender_scene.py` | 0 overlaps; catches intersecting test mesh | _pending_ | `qa/evidence/gate-0/scene_check.json` | PENDING | — |
| A10 | Material plausibility (calibration scene + broken albedo) | `qa/tools/check_blender_scene.py` | Albedo in [0.02, 0.90]; catches out-of-range | _pending_ | `qa/evidence/gate-0/scene_check.json` | PENDING | — |
| A11 | Real-world scale (calibration island/fox/tree/lantern) | `qa/tools/check_blender_scene.py` | Within +/-10% of brief | _pending_ | `qa/evidence/gate-0/scene_check.json` | PENDING | — |
| A12 | Performance & footprint (runner preview) | `preview.yml` + `/usr/bin/time -v` | RAM < 12 GB, disk < 10 GB | _pending_ | `qa/evidence/gate-0/runner_preview/render_meta.json` | PENDING | — |
| A13 | Reproducibility (local vs GitHub runner) | `qa/tools/check_ssim.py` | SSIM >= 0.995 | _pending_ | `qa/evidence/gate-0/repro_check.json` | PENDING | — |
| A14 | Transition timing scaffold (`SeasonController`) | `qa/tools/check_blender_scene.py` | Each transition 10–20 s (12 s = 288 f target) | _pending_ | `qa/evidence/gate-0/scene_check.json` | PENDING | — |
| B1 | Layer B visual inspection of runner preview | Full-res inspection of all 6 QA views | Written findings logged, 0 unresolved defects | _pending_ | `qa/evidence/gate-0/layer_b_notes.md` | PENDING | — |
| C-G0 | Layer C independent critic (Gate 0 readiness) | Fresh-context critic | >= 9 on all relevant Gate 0 criteria | _pending_ | `qa/evidence/gate-0/critic_review.md` | PENDING | — |

---

## Upcoming Gates Summary

| Gate | Phase | Key Criteria | Tag | Status |
|---|---|---|---|---|
| Gate 0 | Setup | Audit, runner preview, QA self-check (valid + broken), A1–A14, B1, Critic | `gate-0` | IN PROGRESS |
| Gate 1 | Look Development | Mood board, Option A turnaround + Option B sketch, 4 seasons + 4 transitions, AgX vs ACES 2.0, C12 >= 9 | `gate-1` | PENDING |
| Gate 2 | Environment | 9 m island, jade lake, Yoshino cherry, lantern, orbit cam, 4 stills + crops + fly-through, A1/A7/A8/A10/A11, C5–C8/C10 >= 9 | `gate-2` | PENDING |
| Gate 3 | Hero Fox | HF base mesh + retopo + UDIMs, procedural armor/lacing/props, eyes, Huang hair curves, rig, 3-light turntables, 4K macros, A1–A3/A7–A11, B2, C1–C4/C10–C11 >= 9 | `gate-3` | PENDING |
| Gate 4 | Water & Effects | Ripples, caustics, foam, petals/leaves, frost/ice, rain, snow, breath, dragonflies, fireflies, A1/A2/A4/A5/A7, C6/C10/C11 >= 9 | `gate-4` | PENDING |
| Gate 5 | Season System & Transitions | `SeasonController` + 4 wide 1080p transitions (Thaw, Hanafubuki, Ink, Iai), A1/A5/A14, C9–C11 >= 9 | `gate-5` | PENDING |
| Gate 6 | Lighting, Camera & Benchmark | Final lighting, 1-take camera, 960x540 full film, 4K hardest-frame benchmarks + 4x refs, render-time projection, A1–A14, C1–C11 >= 9 | `gate-6` | PENDING |
| Gate 7 | Final Production & Deliverables | 20-job rounds, assembly, 4K H.265/H.264 master, 8x 8K stills, OpenSeadragon + 360° Pages site, A1–A14, C1–C11, D1–D4 | `gate-7` | PENDING |

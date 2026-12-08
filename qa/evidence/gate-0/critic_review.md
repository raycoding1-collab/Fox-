# Independent Layer C Critic Review — Gate 0 (Iteration 3)

**Verdict: FAIL (Escalated to Owner under Section 7.7 — G0-3 failed 3 consecutive iterations)**

## Rubric Scores

| Line | Dimension | Iter 1 | Iter 2 | Iter 3 | Threshold | Status |
|---|---|---|---|---|---|---|
| **G0-1** | Environment Audit & Reproducibility | 7/10 | 9/10 | **9/10** | >= 9/10 | PASS |
| **G0-2** | Layer A & D QA Suite Rigor & Self-Check | 6/10 | 8/10 | **9/10** | >= 9/10 | PASS |
| **G0-3** | CI/CD Pipeline & Runner Budget Readiness | 5/10 | 8/10 | **7/10** | >= 9/10 | **FAIL (3x)** |
| **G0-4** | Fixed QA Camera Framing & Calibration Scene Hygiene (C8-G0) | 6/10 | 9/10 | **9/10** | >= 9/10 | PASS |
| **G0-5** | Governance, Standards & Reference Completeness | 7/10 | 8/10 | **9/10** | >= 9/10 | PASS |

## Independent A2 200% Crop Confirmations
All 3 allowlisted spots in `qa/evidence/gate-0/verified_highlights_g0.json` were **CONFIRMED** as genuine physical specular highlights (0 unverified fireflies):
1. `qa_canopy_f0001_firefly_497_505_200pct.png` — smooth radial sun reflection on `Armor_DoMaru_Proxy`.
2. `qa_face_closeup_f0001_firefly_408_272_200pct.png` — circular corneal sun catchlight on `Fox_Eye_L`.
3. `qa_medium_fox_f0001_firefly_279_451_200pct.png` — continuous specular highlight along `Katana_Scabbard_Proxy`.

## Findings from Iteration 3
1. **[BLOCKING — G0-3]** `.github/workflows/render.yml` `plan_round` job runs `gh release view` / `gh release create` without `actions/checkout@v4` and without `GH_REPO: ${{ github.repository }}` (or `-R`), causing `gh` to fail immediately with `fatal: not a git repository`.
2. **[PHASE 7 BUDGET RISK — G0-3]** `scripts/stream_assemble.py` pipes concurrently to both 4K `libx265 -preset slow` and `libx264 -preset slow` on a single 4-vCPU runner, risking RAM contention and exceeding 350 min on 3,456 frames; sequential passes or separate jobs are safer.
3. **[BUG — G0-2]** `qa/tools/check_blender_scene.py` calls `bm.calc_volume(signed=True)` when `nan_verts > 0`, emitting bare `NaN` in `qa/evidence/gate-0/qa_selfcheck.json:945` (invalid RFC 8259 JSON).
4. **[EVIDENCE PRECISION — G0-5]** `qa/SCORECARD.md` cited `5m5s total job wall time` instead of `3m25.65s` render elapsed time recorded in `qa/evidence/gate-0/runner_preview/preview_time.log`, and `preview.yml` added `~/.cache/blender-downloads` to `--disk-paths` after the runner evidence artifact was captured.
5. **[MINOR CI CONSISTENCY — G0-3]** `bench.yml` omits `~/.cache/blender-downloads` from `check_a12_disk`, `render.yml` concurrent release upload retry lacks random jitter, and `pages.yml` does not fail if `STILLS_RELEASE_TAG` yields zero `*_8k.png` files.

# Quality Standards — The White Fox of the Four Seasons

Every criterion in this document is binding across the entire production.
Thresholds may be tightened; they may **never** be loosened without written owner approval.
**Evidence rule:** Nothing may be marked `PASS` without saved evidence under `qa/evidence/<gate>/` (renders, crops, clips, JSON reports). "Looks good" is not evidence.

---

## Layer A — Automated Technical Checks (`qa/tools/`, run locally and in CI)

| ID | Criterion | Measurement Method | Pass Threshold |
|---|---|---|---|
| **A1** | Frame integrity | `qa/tools/check_frames.py` (OpenImageIO + numpy): verify every expected frame exists, exact `WxH` resolution, zero `NaN`/`Inf` pixels, and non-black frame (mean linear luma > `0.001`) | `100%` of frames pass |
| **A2** | Stray bright pixels (fireflies) | `qa/tools/check_fireflies.py`: post-OIDN pixel detection where pixel luma > `10x` local `5x5` median AND isolated (`<= 2 px` footprint) above linear `2.0` (or display-referred `0.95`); exports coordinates + `200%` crops | `0` unverified fireflies (every flagged spot confirmed as a real specular/emissive highlight in Layer B/C critic review, otherwise fixed) |
| **A3** | Sampling adequacy | `qa/tools/check_ssim.py`: compare final-settings frame against a `4x`-sample reference render of the same frame on full image and `100%` crops of fur, eye, and water | Full-frame `SSIM >= 0.98`; fur, eye, and water crops `SSIM >= 0.97` |
| **A4** | Temporal stability | `qa/tools/check_temporal.py`: locked-camera 48-frame render per season, static regions masked; compute consecutive-frame SSIM across all 47 pairs | Min consecutive-frame `SSIM >= 0.99` |
| **A5** | Popping | `qa/tools/check_temporal.py`: rolling 11-frame median of frame-to-frame difference (`1 - SSIM` and L1 MAE) across sequence | No spike `> 3.0x` rolling median unless matched to a registered planned transition event |
| **A6** | Loop seam | `qa/tools/check_loop.py`: compare last frame (`N`) vs first frame (`1`) via SSIM, plus motion continuity check across `(N-1, N, 1, 2)` | `SSIM(N, 1) >= 0.98` and motion continues smoothly across the seam |
| **A7** | Exposure & clipping | `qa/tools/check_exposure.py`: display-referred output pixel fraction `>= 0.999` in any RGB channel (excluding masked light sources and specular glints), plus white-fur mask clipping check | `<= 0.1%` clipped overall; `0%` non-specular clipping on white fur |
| **A8** | Geometry hygiene | `qa/tools/check_blender_scene.py` (`bmesh` headless): inspect all hero meshes for non-manifold edges, flipped/inconsistent normals, and NaN/degenerate vertices, plus UV checker render | `0` non-manifold edges, `0` flipped normals, `0` NaN verts; no visible UV stretch |
| **A9** | Interpenetration | `qa/tools/check_blender_scene.py` (BVH overlap + curve point-in-mesh): check armor vs fox body overlap and fur strand points inside armor collider meshes | `0` armor-body overlaps; `< 0.5%` fur points inside armor, `0` visibly poking through |
| **A10** | Material plausibility | `qa/tools/check_blender_scene.py`: audit linear albedo / base-color values and textures of every non-metal (`Metallic < 0.5`) | Every non-metal linear albedo strictly in `[0.02, 0.90]` (snow `<= 0.90`) |
| **A11** | Real-world scale | `qa/tools/check_blender_scene.py`: world-unit (meter) bounding-box audit of island (`~9.0 m`), fox, cherry tree, and stone lantern | Within `+/-10%` of creative brief targets |
| **A12** | Performance & footprint | `bench.yml` + `/usr/bin/time -v` + `du`: peak RSS RAM per frame, total disk footprint (Blender + scene + caches), and average minutes/frame on GitHub Actions `ubuntu-latest` (4 CPU, 16 GB RAM, 14 GB SSD) | Peak RAM `< 12.0 GB`; total disk `< 10.0 GB`; frame time within Gate 6 approved budget |
| **A13** | Reproducibility | `qa/tools/check_ssim.py`: clean rebuild from scripts (`scene/build_scene.py`), render same frame twice and across two distinct runners | Cross-run & cross-runner `SSIM >= 0.995` |
| **A14** | Transition timing & readability | `qa/tools/check_blender_scene.py` + rendered wide checks: verify `SeasonController` transition durations and ring-front visibility in wide shots | Each transition `10.0–20.0 s` (`240–480` frames @ `24 fps`; starting target `12.0 s` / `288` frames); ring front clearly visible in a wide shot |

---

## Layer B — Full-Resolution Visual & Lookdev Inspection

| ID | Criterion | Method | Pass Threshold |
|---|---|---|---|
| **B1** | Full-resolution crop inspection | Inspect `100%` crops (`200%` for macro shots of eye, whiskers, fur, lacquer, water) side-by-side with approved concept art and real-world photos in `qa/REFERENCES.md` | Written inspection findings logged for all 6 fixed QA cameras; all findings fixed and full Layer A suite rerun |
| **B2** | Three-light lookdev turntables | Render `360°` turntables of hero fox and armor under 3 neutral lighting setups: studio HDRI, overcast sky, and hard directional sun (Gate 3) | Fur and materials hold up plausibly in all 3 lighting setups with no plastic sheen or unmotivated clipping |

---

## Layer C — Independent Critic Review

Every gate's evidence is reviewed by an independent critic running in a **fresh context** that sees **only** `qa/STANDARDS.md`, `qa/REFERENCES.md`, approved concept art, and `qa/evidence/<gate>/` — never builder notes, reasoning, or self-evaluations.

- Each relevant rubric line is scored `1–10` with a written rationale.
- The critic must identify at least **3 concrete flaws** per review (or explain in detail why none exist).
- **Pass threshold:** Score `>= 9/10` on every relevant rubric line **plus** `100%` PASS on all applicable Layer A checks. Scores may never be argued upward; only fixes and resubmission can change a score.

| ID | Rubric Dimension | Minimum Pass Score |
|---|---|---|
| **C1** | Fur realism (clumping, layering, parting, undercoat/guard hairs, translucency) | `>= 9 / 10` |
| **C2** | Eyes and face (refractive cornea, wet tear line, iris depth, nose pores, whiskers, lashes) | `>= 9 / 10` |
| **C3** | Anatomy and pose (natural seiza silhouette, balance, proportions, dignity) | `>= 9 / 10` |
| **C4** | Armor and cloth materials (aged urushi lacquer, worn edges, woven silk odoshi lacing, aged brass, coarse hitatare/hakama) | `>= 9 / 10` |
| **C5** | Tree and foliage (ancient sculptural Yoshino cherry, bare winter silhouette, roots, blossom/leaf density) | `>= 9 / 10` |
| **C6** | Water (jade-teal absorption, shallow shelf caustics/pebbles, ripples, frost/ice realism) | `>= 9 / 10` |
| **C7** | Lighting and mood per season (Spring, Summer, Autumn, Winter atmosphere and physical believability) | `>= 9 / 10` |
| **C8** | Composition and camera (continuous take pacing, focal lengths, DoF, framing of transitions) | `>= 9 / 10` |
| **C9** | Transition readability and beauty (clear ring-shaped season front, signature trigger events) | `>= 9 / 10` |
| **C10** | Overall photorealism (would a feature-film VFX supervisor accept this frame?) | `>= 9 / 10` |
| **C11** | Motion believability (scored from clips: breathing, blinks, ears, tail, head turn, iaido move / breath fallback, fur and foliage in wind, falling petals, leaves and snow) | `>= 9 / 10` |
| **C12** | Concept consistency (Gate 1: multi-view turnaround shows one identical design from every angle on a neutral background with consistent lighting) | `>= 9 / 10` |

---

## Layer D — Final Deliverables Verification

| ID | Deliverable Criterion | Verification Method | Pass Threshold |
|---|---|---|---|
| **D1** | Master film, 4:4:4 intermediates & delivery encodes | `ffprobe` + `check_deliverables.py` + `check_loop.py` on intermediate chunks and final GitHub Release artifacts | Intermediate segments: `FFV1` full-chroma 4:4:4 10-bit (`gbrp10le` or `yuv444p10le`), `< 2.0 GB` per segment file (chunks sized accordingly); final delivery encodes (`4:2:0` allowed only here): `3840x2160`, `24 fps`, exact approved loop length (starting target `144 s` / `3,456` frames), graded `H.265 10-bit` master + `H.264` copy, passing A1/A5/A6 |
| **D2** | Eight hero 8K stills | `check_frames.py`, `check_fireflies.py`, `check_exposure.py` on all 8 stills (2 per season, including eye, fur, armor, and water macros) | Exact `7680x4320`, `100%` PASS on A1, A2, and A7 |
| **D3** | Deep-zoom web viewer | OpenSeadragon DZI tile inspection + live GitHub Pages check at max zoom | Smooth pan/zoom resolving individual fur strands on the 8K stills |
| **D4** | 360° orbit web viewer | Live GitHub Pages test across desktop mouse drag and mobile touch viewport | Smooth drag-to-orbit playback across all pre-rendered turntable frames on desktop and mobile |

---

## Governance & Escalation Rules

1. **Full regression rule:** After fixing any defect, re-run the entire applicable Layer A suite across all 6 fixed QA cameras before resubmitting to Layer C.
2. **Three-iteration escalation:** If the same criterion fails 3 consecutive iterations, stop work on it immediately and report the root cause plus 2–3 zero-cost options to the owner.
3. **Zero spend & CC0 compliance:** Every external asset must be CC0 or self-made and logged with URL and license in `LICENSES.md`.
4. **Gate tags:** Only after all gate scorecard items pass, the Layer C critic scores `>= 9` on all relevant lines, and the owner approves the gate report, create an annotated git tag (`gate-0` through `gate-7`) on `main`.

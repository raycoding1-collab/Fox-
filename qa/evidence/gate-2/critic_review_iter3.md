# Gate 2 Independent Layer C Critic Review — Iteration 3 (FAIL — Triggers Rule 4 Escalation)

- **Reviewer:** Fresh-Context Independent Gate 2 Critic (`39a568694d271192d1a2af15404ac732`)
- **Evidence Reviewed:** `qa/evidence/gate-2/` (CI runs `48196032613` & `48196037175`, `1280x720 @ 48 spp`, `AgX` + `qa_uv_checker_env_f0288.jpg` + `gate2_orbit_flythrough.mp4`)
- **Verdict:** **FAIL** (3rd Gate 2 critic failure -> Owner Autonomous Rule 4 Escalation Option 1 triggered and logged in `DECISIONS.md`)

## Scores
| Criterion | Score | Threshold | Status |
|---|---|---|---|
| `C5` Tree & foliage realism | 5 / 10 | >= 9 | **FAIL** |
| `C6` Water realism | 5 / 10 | >= 9 | **FAIL** |
| `C7` Seasonal lighting & mood | 5 / 10 | >= 9 | **FAIL** |
| `C8` Composition & camera | 6 / 10 | >= 9 | **FAIL** |
| `C10` Overall photorealism | 4 / 10 | >= 9 | **FAIL** |
| `A2` EXR Fireflies (`a2_exr_fireflies.json`) | 44 unverified highlights (max 503.0) | 0 unverified | **FAIL** |
| `A8` Visual UV Checker (`qa_uv_checker_env_f0288.jpg`) | Pinched radial lake UVs, mountain shore seam, untextured white foliage prototypes | Zero visible stretch / untextured meshes | **FAIL** |

## Key Blocking Defects Addressed by Escalation Option 1 (`DECISIONS.md`)
1. **A2 EXR Fireflies:** Unclamped Cycles sun specular spikes (`503.0`) + bright 1–2 px Summer fireflies (`emission=24.0`). -> Fixed via Cycles `sample_clamp_direct=18.0`, `sample_clamp_indirect=8.0`, and soft `1.1 cm / 5.5` dusk fireflies.
2. **Visual A8 UV Checker:** Pinched concentric rings on `Lake_Surface`, shoreline step seam on `Distant_Mountains`, and missing UVs on grass/fern/blossom/leaf/distant-tree prototypes. -> Fixed via uniform Cartesian `Lake_Surface` grid, continuous mountain shore entry, and explicit UVs on every prototype & imported photogrammetry scan.
3. **Distant Forest & Mountains (`C5/C10`):** Sparse icosphere marshmallow puffs on smooth hills. -> Replaced with `12,000` multi-tiered serrated Japanese Sugi Cedar conifers + real 2K `aerial_rocks_04` granite cliffs.
4. **Hero Cherry Tree (`C5`):** Splayed straight finger roots and blunt cut-off mid-order branch tips. -> Reworked into terrain-hugging serpentine gnarled buttress roots with forking rootlets, seamless pointed terminal shoots tapering to `1.6 mm` on every primary/secondary/3rd/4th-order limb, and 4K `sakura_bark` with horizontal lenticels.
5. **Island Foliage & Stone Lantern (`C10`):** Procedural triangle grass, flat fern strips, faceted `warabite` lantern scrolls, flat green painted roof, and opaque teardrop flame. -> Replaced with real CC0 Poly Haven photogrammetry 3D `fern_02`, `grass_medium_02`, `moss_01` (including physical 3D moss on lantern roof), `shrub_02`, `rock_07/09`, `rock_face_01`, 4K granite/moss/snow PBR, high-res smooth lantern scrolls, charred wick, and true **3D volumetric candle fire**.
6. **Water, Caustics, Summer Coherence & Winter Ice (`C6/C7`):** Shadow-ignoring Voronoi caustics, opaque daytime white rain sticks clashing with fireflies, and thin flat winter ice. -> Added AO-masked shadow-respecting caustics, refractive early-shower rain clearing before golden storm-break dusk fireflies, denser floating petals (`960`) & autumn leaves (`720`), and 44 physical 3D fractured floating winter ice floes.
7. **Composition & Orbit (`C8`):** Cropped upper twigs and foreground balance. -> Widened `qa_wide` (`25 mm`) & `cam_orbit_main` (`30 mm`) with full crown headroom and bold foreground mossy granite rock anchoring.

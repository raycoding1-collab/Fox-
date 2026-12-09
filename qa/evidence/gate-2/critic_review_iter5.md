# Gate 2 (Environment) — Independent Layer C Critic Review (Iteration 5 / Escalation Option 2 of 2)

- **Reviewer Subagent ID:** `347e174fa3bd6f3c081ccedb604606aa`
- **Date:** 2026-12-09
- **Commit Reviewed:** `0358266` (Environment v3.2; CI runs `48324410425` & `48324416908`)
- **Reviewer Role:** Independent Feature-Film VFX Supervisor (Layer C Critic)
- **Basis of Review:** `qa/STANDARDS.md`, `qa/REFERENCES.md`, approved Gate 1 concept art (`seasons_4panel_sheet.jpg`, `mood_board.jpg`), and all Gate 2 Layer A JSON reports, contact sheets, UV checker, EXR spot sheet, and 100% crops.

---

## 1. Gate 2 Layer A Verification Summary

| Check | Status | Findings |
|---|---|---|
| **A1** (Frame integrity) | **PASS** | `a1_frames.json` (9/9 PNGs at 1920×1080), `a1_exr_frames.json` (8/8 linear EXRs at 1920×1080), and `orbit_a1_frames.json` (48/48 PNGs at 960×540) all pass with 0 NaN/Inf and valid mean luma. |
| **A2** (Fireflies — display + linear EXR) | **FAIL (Incomplete EXR Verification)** | Display PNGs (`a2_fireflies.json`, 8/8) and orbit PNGs (`orbit_a2_fireflies.json`, 48/48) pass with 0 flagged spots. However, `a2_exr_fireflies.json` flags **50** isolated bright pixels (`pass: false`), while `gate2_exr_spots_sheet.png` presents only **17** of those 50 spots. All 17 shown spots are confirmed genuine physical highlights/emissions (specular glints on fox armor plates/brass clasps, kabuto crescent *maedate*, katana *kojiri*, stone lantern flame, summer firefly particle, and a bright floating petal/glint in spring water). **33 of 50 flagged spots remain unverified**—including **5 unexplained 1-px spots inside the Spring blossom canopy** (`(1181,310)`, `(1053,378)`, `(1123,382)`, `(1320,518)`, `(1170,557)`, ratios `10.6x–23.5x`), 1 in Autumn lower-left water/shore (`(422,835)`), 2 more in Spring (`(887,738)`, `(1587,970)`), and 25 in Summer (17 of which did not even export a `crop_200pct` path). Under `STANDARDS.md` A2 (*"every flagged spot confirmed as a real specular/emissive highlight ... otherwise fixed"*), A2 linear EXR does not yet pass. |
| **A7** (Exposure & clipping) | **PASS** | `a7_exposure.json` (max `0.00584%` / 121 px on Autumn wide) and `orbit_a7_exposure.json` (max `0.00791%` / 41 px) are well below the `<= 0.1%` threshold, with `0` white-fur clipped pixels. |
| **A8** (Geometry hygiene + UV checker) | **PASS (with minor UV stretch noted)** | `scene_check.json`: 31/31 hero meshes pass with 0 non-manifold edges, 0 inconsistent/flipped normals, 0 NaN verts, 0 degenerate faces. Visual inspection of `qa_uv_checker_env_f0288.jpg` shows clean, uniform checkers on the lake, lantern, main island surface, and main trunk, **except** noticeable longitudinal UV stretching along the extending right-hand and lower-left primary cherry limbs and stretching on the vertical face of the shoreline boulder just below/right of the lantern. |
| **A10** (Material plausibility) | **PASS (artistic caveat on snow)** | `scene_check.json`: 40/40 materials pass within `[0.02, 0.90]` linear albedo. Note that `Mat_Snow3D` (`snow_02_Diffuse_4k`) caps at `p99.5_linear = 0.402`, which is legally in range but physically far too dark for fresh snow (real snow sits near `0.70–0.85` linear), directly causing the muddy grey snow look in Winter. |
| **A11** (Real-world scale) | **PASS** | `Island_Main` `8.95 m` (`0.58%` err), `Fox_Hero` `1.13 m` (`1.64%` err), `CherryTree_Hero` `7.25 m` (`6.67%` err), `StoneLantern_Hero` `1.35 m` (`0.0%` err)—all within `+/-10%`. |
| **A14** (Transition timing & SeasonController) | **PASS (controller audit)** | `scene_check.json` confirms all 10 `SeasonController` properties and four `12.0 s` transitions (`3456` frames total). (Wide-shot transition ring-front visibility is not included in Gate 2 stills and will need verification in Gate 4.) |

---

## 2. Gate 2 Layer C Rubric Scores (Pass Requires `>= 9.0` on Every Line)

### **C5 — Tree & Foliage: `6.0 / 10`**
* **Strengths:** The hero cherry tree's overall wide-shot spring and autumn crown volumes read attractively at distance, and the individual autumn leaves (`crop_100pct_autumn_forest_hills.png`, top-left) have clean pointed geometry and warm color variation.
* **Deficiencies:**
  1. **Low-poly toy/Play-Doh distant forest (`crop_100pct_autumn_forest_hills.png` & `gate2_4seasons_sheet.jpg`):** Across the lake, every distant deciduous tree reads as a chunky, faceted clay/broccoli clump stuck on a straight vertical stick over barren smooth hills, interspersed with uniform conical toy evergreens. Even in the wide 4-season sheet, the distant hillsides look distinctly game-engine/CG rather than the dense, layered, atmospherically blended mountain forests in `seasons_4panel_sheet.jpg`.
  2. **Flat, featureless cherry blossoms (`crop_100pct_sakura_bark_blossoms.png`):** At 100% resolution, the blossoms are matte, clay-like 5-lobed paper cutouts lacking stamens/anthers, flower centers/calyces, pedicels, buds, petal translucency/subsurface glow, or organic variation. In shadow they collapse into murky dusty-mauve polygonal clusters.
  3. **Bare winter branch hierarchy & muddy 3D branch snow (`crop_100pct_winter_branch_snow.png`, `gate2_details_2x2.jpg`):** The winter cherry tree jumps abruptly from thick lumpy boughs to sparse, smooth, unbranched wire-like Bezier twigs—lacking the intricate 4–5-order gnarled lacework of an ancient *Somei-yoshino* (compare Gate 1 Winter concept). The 3D snow on the boughs reads as dark grey-blue clay smears/strips with soft ripple artifacts rather than crisp, pillowy perched snow. Also note a strange dark blurred smudge on the far-right overhanging branch tip in `gate2_4seasons_sheet.jpg` (Winter panel).
  4. **Smooth bark & missing root moss (`crop_100pct_sakura_bark_blossoms.png`, `qa_uv_checker_env_f0288.jpg`):** Aside from painted-looking horizontal lenticels, the bark surface reads overly smooth and cylindrical with longitudinal UV stretch on the limbs, lacking deep ancient fissures, lichen, and mossy root integration.

### **C6 — Water: `7.0 / 10`**
* **Strengths:** The shallow spring shoreline (`crop_100pct_water_pebbles_caustics.png`) successfully shows clear jade-tinted water over submerged rounded river pebbles and a believable darkened wet-stone shoreline band with crisp specular transitions on the granite.
* **Deficiencies:**
  1. **Weak, murky caustics & gel-like shallow refraction (`crop_100pct_water_pebbles_caustics.png`):** Refractive caustic light webs on the submerged pebbles are barely legible—reading more like faint greenish algal mottling than focused sunlight caustics. Over the partially submerged rock shelf on the right, the thin water layer looks thick and milky-grey like poured resin rather than crystal-clear water.
  2. **Procedural-shader winter shore ice (`crop_100pct_winter_ice_snowdrifts.png`):** The frozen shore margin reads as a uniform translucent film with painted glowing cyan-white squiggly crack lines rather than physical frozen lake ice with real slab thickness, frosted snow-ice margins, trapped bubbles, and fractured edges meeting open dark water. There is also a noisy white specular glitter artifact along the underside of the rock directly below the stone lantern.
  3. **Uniform wide lake breakup (`gate2_4seasons_sheet.jpg`, `crop_100pct_autumn_forest_hills.png`):** Distant lake reflections (especially Autumn) are overly smooth vertical streaks lacking organic wind-gust patches and varied capillary/gravity wave breakup.

### **C7 — Lighting & Mood (Four Seasons + Stone Lantern): `6.8 / 10`**
* **Strengths:** Autumn (`season_autumn_wide_f2016`) delivers warm low-angle golden sunlight, pleasant water reflection, and warm atmospheric depth; the warm firelight bounce inside the stone lantern's chamber pillars (`crop_100pct_lantern_flame_stone.png`) is nicely colored.
* **Deficiencies:**
  1. **Summer misses the approved golden-dusk mood (`gate2_4seasons_sheet.jpg` top-right):** Compared to the approved Gate 1 Summer concept (*lush emerald foliage, dramatic sunbreak through storm clouds with warm crepuscular rays over the valley*), the render is gloomy, flat, muddy lavender-brown overcast with heavy dark shadows in the tree canopy and lifeless water.
  2. **Floating, disconnected lantern flame (`crop_100pct_lantern_flame_stone.png`):** The volumetric flame is a blurry glowing egg/oval visibly hovering in mid-air **above** the wick with a clear gap between wick tip and flame, lacking a teardrop flame shape and cool combustion base. Additionally, the lantern stone uses heavily veined `rock_boulder_cracked` textures that read like brown veined marble/mudstone rather than weathered carved Japanese granite (*ishi-dōrō*).
  3. **Artificial Winter sky & dark grey snow (`gate2_4seasons_sheet.jpg` bottom-right, `crop_100pct_winter_ice_snowdrifts.png`):** The Winter sky is a flat, overly saturated cobalt-teal gradient dotted with uniform soft white circles that read like a starfield rather than snowy blue-hour twilight clouds/haze. Because snow albedo tops out at `0.402` linear, the island snowdrifts look gloomy slate-grey instead of crisp blue-hour snow with warm amber firelight contrast.
  4. **Flat Spring morning light (`gate2_4seasons_sheet.jpg` top-left):** Feels cool and slightly overcast with stock puffy clouds and minimal delicate lake mist, lacking the radiant pastel morning translucency of the Gate 1 Spring concept.

### **C8 — Composition & Camera: `7.8 / 10`**
* **Strengths:** The wide seasonal camera cleanly contains the entire cherry crown without cropping, maintains good visual separation between tree, fox, and lantern, and the 360° orbit (`gate2_orbit_sheet.jpg`) demonstrates seamless full-surround terrain/lake continuity with zero horizon gaps.
* **Deficiencies:**
  1. **Centered "diorama island in a walled bowl" staging (`gate2_4seasons_sheet.jpg`):** Pulling straight back and centering the small round island against a uniform-height mountain wall running edge-to-edge loses the intimate asymmetric framing, dramatic right-side open lake vista, and multi-layered mountain depth of the approved Gate 1 concept (`seasons_4panel_sheet.jpg`). It imparts a subtle miniature/snowglobe scale cue.
  2. **Orbit camera crops the cherry crown (`gate2_orbit_sheet.jpg`):** All 8 sampled orbit panels (`#00`–`#42`) slice off the top of the cherry canopy.
  3. **Stray isolated moss cushion on island (`crop_100pct_island_moss_boulders.png`):** A single flat, bright-green pillow blob sits awkwardly isolated on bare rock right in front of the fox's mat, breaking the natural transition between granite, moss, and fern clumps.

### **C10 — Overall Photorealism: `6.5 / 10`**
* While the technical pipeline (ACEScg/AgX, clean geometry, real-world scale, foreground granite boulders and ferns) provides a strong foundation, a feature-film VFX supervisor cannot approve this environment for Gate 2. At both full-frame and 100% crop inspection, the low-poly blobby distant forest, flat paper-disc cherry blossoms, sparse wire-twig winter tree with muddy grey snow, floating egg-blob lantern flame, painted-crack winter ice, flat cobalt "starfield" winter sky, and gloomy overcast summer lighting immediately read as mid-stage CG rather than photorealistic feature-film environment plates.

---

## 3. Concrete Flaws (Blocking vs. Minor Polish)

### Blocking Defects (Must Fix Before Gate 2 Re-Submission)
1. **Low-poly blobby distant forest & barren mountain slopes (`crop_100pct_autumn_forest_hills.png`, `gate2_4seasons_sheet.jpg`):** Replace smooth clay-clump deciduous/conifer proxies with high-detail multi-species foliage cards/clusters, denser continuous canopy coverage, and layered distant mountain ridges with natural atmospheric haze.
2. **Flat, featureless cherry blossoms (`crop_100pct_sakura_bark_blossoms.png`):** Add true botanical flower detail (stamens/anthers, warm pinkish-crimson centers, buds, pedicels, subtle petal curvature/veining, and translucent/SSS backlighting so shaded clusters retain luminous depth).
3. **Sparse wire-twig bare winter silhouette & dark muddy 3D branch snow (`crop_100pct_winter_branch_snow.png`, `gate2_4seasons_sheet.jpg`):** Build proper 4–5-order recursive gnarled twig branching for the bare cherry silhouette; raise snow albedo into realistic linear range (`~0.72–0.85` within A10's `<= 0.90` ceiling) and sculpt crisp, pillowy upper-face snow accumulation with crystalline micro-roughness (and remove the dark blurred smudge on the far-right winter branch tip).
4. **Floating, disconnected lantern flame & non-granite lantern shading (`crop_100pct_lantern_flame_stone.png`):** Anchor a properly shaped teardrop volumetric flame directly onto the wick tip with a subtle blue combustion base, and switch lantern stone from heavily veined marble-like rock to fine-grained weathered mossy carved granite.
5. **Procedural-line winter shore ice & artificial cobalt "starfield" winter sky (`crop_100pct_winter_ice_snowdrifts.png`, `gate2_4seasons_sheet.jpg`):** Rebuild winter shore ice with physical thickness, frosted white snow-ice edges, realistic subsurface/refraction, and subtle layered cracks (fixing the noisy specular glint under the lantern boulder); replace the flat cobalt snow-dot sky with realistic overcast blue-hour twilight clouds, snow haze, and natural depth-varied falling snow.
6. **Summer lighting & mood mismatch (`gate2_4seasons_sheet.jpg` top-right):** Re-light Summer to match the approved Gate 1 concept—warm golden-dusk sunbreak through moody clouds, volumetric crepuscular rays across the valley, and sunlit rim highlights on emerald foliage and rippled water.
7. **Unverified A2 linear EXR bright spots (`a2_exr_fireflies.json` vs. `gate2_exr_spots_sheet.png`):** Inspect/verify or fix all 50 flagged linear EXR spots—specifically including the 5 unverified 1-px spots inside the Spring blossom canopy and the 25 missing Summer spots—so 100% of flagged spots are visually verified or eliminated.

### Minor Non-Blocking Polish Items
1. **Weak spring water caustics & milky shallow rock refraction (`crop_100pct_water_pebbles_caustics.png`):** Sharpen refractive caustic webs on submerged pebbles and clarify water transmission/IOR over the partially submerged rock shelf; add more organic wind-patch breakup across wide lake reflections.
2. **Cherry limb & boulder UV stretching (`qa_uv_checker_env_f0288.jpg`, `crop_100pct_sakura_bark_blossoms.png`):** Relax UVs along extending primary cherry limbs and the shoreline boulder beside the lantern, and deepen ancient bark fissuring + root moss.
3. **Stray moss cushion & wider composition/orbit framing (`crop_100pct_island_moss_boulders.png`, `gate2_orbit_sheet.jpg`, `gate2_4seasons_sheet.jpg`):** Remove/blend the isolated green moss blob in front of the fox; pull the 360° orbit camera back slightly (or widen focal length) so the cherry crown is never cropped during orbit; consider breaking up the uniform background mountain horizon height to recover the expansive asymmetric vista of Gate 1.

---

## **GATE 2 VERDICT: FAIL**

*(Fails Layer A2 linear EXR complete verification and falls below the `>= 9.0` Layer C threshold across all five Gate 2 rubric dimensions: C5 `6.0`, C6 `7.0`, C7 `6.8`, C8 `7.8`, C10 `6.5`.)*

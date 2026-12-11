<!-- Verbatim Layer C critic review, Gate 2 Iteration 6 (Environment v4.2, commit a4f2eba; CI 48811274932 + 48811278718). Fresh isolated subagent; inputs restricted to STANDARDS.md, REFERENCES.md, qa/evidence/gate-1/ and current qa/evidence/gate-2/ (no builder notes or prior reviews). -->

# Gate 2 (Environment): Independent Layer C Critic Review
**Film:** The White Fox of the Four Seasons
**Reviewer role:** independent feature-film VFX supervisor, fresh context, no builder notes
**Sources read:** only `critic_g2/` (STANDARDS.md, REFERENCES.md, gate-1/, gate-2/). My own 100% and zoomed inspection crops and the 48 extracted orbit frames were written to `/tmp/claude-0/s/369121038316/scratchpad/critic_g2_frames/`.

---

## Layer A Verification

| ID | Report(s) | Reported | Critic finding | Verdict |
|---|---|---|---|---|
| **A1** Frame integrity | `a1_frames.json` (9 PNG), `a1_exr_frames.json` (8 EXR), `orbit_a1_frames.json` (48 PNG) | pass 9/9, 8/8, 48/48 | 0 NaN/Inf, all mean luma > 0.001, stills at 1920x1080. Two gaps: `expected_count` is `null`, so completeness against an expected list was never checked, and the orbit frames are 960x540 (proxy). | **PASS** (minor hygiene notes) |
| **A2** Fireflies, display PNG | `a2_fireflies.json`, `orbit_a2_fireflies.json` | 0 flagged / 56 frames | Consistent. All display max luma is ≤ 0.961, and AgX compression makes the display test weak by design. | **PASS** |
| **A2** Fireflies, linear EXR | `a2_exr_fireflies.json` + `gate2_exr_spots_sheet.png` | **pass: false**, 20 unverified, `verified_highlight_count` 0 | The sheet has **20/20** tiles, matching the JSON one-to-one (water detail 4, autumn 2, spring 11, summer 3), each with a red circle at 200%. I re-inspected every spot at 4x and 16x from the stills and checked pixel values (below). All 20 are genuine physical highlights: 18 specular, plus 2 where bright sky shows through a gap in the canopy. **0 unexplained fireflies.** Sheet defects: labels are truncated (filenames cut, `pk=` values not readable) and tile order differs from JSON order. | **PASS after this critic verification.** The JSON still says `pass: false` and must be regenerated with these verifications recorded. |
| **A7** Exposure & clipping | `a7_exposure.json`, `orbit_a7_exposure.json` | 0 clipped px everywhere, fur 0 | Credible: PNG max luma ≤ 0.961. Note that `evaluated_pixels` is the full frame, so no light/glint mask is documented. The lantern-detail JPG has 190 px with R=255 (flame, 0.009%), but PNG max luma 0.939 points to JPEG overshoot. Under 0.1% either way. | **PASS** |
| **A8** Geometry hygiene (bmesh) | `scene_check.json` A8 | 29 meshes, 0 non-manifold / flipped / NaN / degenerate | JSON is clean. Coverage question: no separate boulder, snow or ice objects are listed, although `Mat_GraniteBoulder`, `Mat_Snow3D` and `Mat_WinterShoreIce` exist. | JSON part PASS |
| **A8** UV checker (visual) | `qa_uv_checker_env_f0288.jpg` | (no claim) | **Visible UV distortion.** (1) The island rocks and skirt (x 860–1120, y 840–980; x 300–940, y 780–1000) show the checker broken into sheared, mismatched shards: displaced geometry with fragmented UVs and inconsistent texel density. (2) The terrain hillside (x 0–720, y 460–760) shows checker cells stretched along the slope (planar-projection stretch). (3) On the tree trunk (x 760–900, y 560–700) the checker aliases into noise, so stretch cannot be judged there, and the beauty renders show streaky horizontal bark strokes that suggest stretch. | **FAIL** |
| **A10** Material plausibility | `scene_check.json` A10 | 43 materials, all in [0.02, 0.90] | Verified. Several sit exactly on the limit (fur 0.90, blossom 0.90, whiskers 0.90); nothing exceeds it. | **PASS** |
| **A11** Real-world scale | `scene_check.json` A11 | all within ±10% | Island 8.95 m (−0.6%), fox 1.13 m, lantern 1.35 m. Cherry tree 7.36 m is **+8.3%**, close to the limit. | **PASS** |
| **A14** Transition timing | `scene_check.json` A14 | 4 × 12.0 s, 3456 frames, no missing properties | The timing part is verified. The "ring front clearly visible in a wide shot" part is **not evidenced** anywhere in Gate 2 and must be shown at the transition gate. | **PASS (timing only)** |

**Layer A overall: FAIL, because the A8 UV-checker visual fails.**

### A2 linear EXR: verdict for each spot (20/20 on the sheet)
Pixel values come from the display stills: the spot value against the 7x7 median.

| # | Frame (x,y) | Peak lin / ratio | Location | Verdict |
|---|---|---|---|---|
| 1 | detail_water (690,322) | 3.04 / 14.1 | Left arm of the brass kuwagata (helmet horn) on the ground kabuto, on the convex ridge | Genuine metal specular |
| 2 | detail_water (709,322) | 3.92 / 12.3 | Right arm of the kuwagata, same ridge highlight | Genuine metal specular |
| 3 | detail_water (1726,755) | 2.38 / 14.0 | Top facet of a wet granite rock, inside a cluster of similar glints | Genuine specular (wet stone) |
| 4 | detail_water (851,810) | 3.76 / 14.4 | Waterline lip of an awash stone, one of a row of meniscus glints | Genuine specular |
| 5 | autumn_wide (1470,332) | 2.01 / 12.5 | Small gap in the leaves at the canopy edge. Value (246,204,206) is inside the local sky range (sky max 246,221,222) | Genuine: the bright world sky seen through the canopy, not a sampling firefly |
| 6 | autumn_wide (1578,385) | 2.18 / 13.4 | Leaf gap joined to the open sky region below it (5x5 row 196–222) | Genuine: sky seen through a canopy gap |
| 7 | spring_wide (971,712) | 5.98 / 17.4 | Top edge of the fox's right sode (shoulder guard) and its fitting | Genuine specular |
| 8 | spring_wide (973,716) | 3.87 / 14.7 | 2nd sode lame edge | Genuine specular (a vertical run of glints down successive lames, one light direction) |
| 9 | spring_wide (974,721) | 6.08 / 20.5 | 3rd lame edge | Genuine specular |
| 10 | spring_wide (977,730) | 6.62 / 16.9 | 4th lame edge | Genuine specular |
| 11 | spring_wide (978,734) | 4.98 / 21.5 | 5th lame edge | Genuine specular |
| 12 | spring_wide (970,768) | 2.80 / 18.9 | Outer edge of the right kote (sleeve) at the waist cord, above the paw, not on the fur | Genuine specular (grazing edge, same key direction as #7–11) |
| 13 | spring_wide (898,771) | 4.35 / 20.2 | Rim of the kabuto bowl / fukigaeshi on the ground left of the fox | Genuine specular (lacquer curvature) |
| 14 | spring_wide (1335,949) | 4.34 / 10.8 | Top edge of a wet foreground rock, inside a glint cluster | Genuine specular |
| 15 | spring_wide (941,972) | 2.40 / 11.4 | Wet rock at the waterline, inside a dense glint field | Genuine specular |
| 16 | spring_wide (934,978) | 2.35 / 14.8 | Same rock, same glint field | Genuine specular |
| 17 | spring_wide (558,1011) | 2.11 / 10.9 | Wet lip of a flat awash stone, row of 4–5 glints | Genuine specular |
| 18 | summer_wide (395,903) | 2.44 / 17.6 | Rock/water contact line, bead row of glints | Genuine specular (meniscus / wet rock) |
| 19 | summer_wide (940,976) | 2.08 / 12.0 | Wet rock face inside a glint cluster | Genuine specular |
| 20 | summer_wide (397,981) | 2.33 / 15.4 | Rock/water contact line of a lower stone | Genuine specular |

Caveat: spots 3, 4 and 14–20 are physically real, but they come from over-glossy, high-frequency rock lookdev (see Flaws), not from correct wet-stone behaviour. They pass A2 and count against C6/C10.

---

## Layer C Scores

### C5 Tree and foliage: **4.5 / 10**
- **Architecture is off-model compared with Gate 1.** In `gate-1/season_*.jpg` and `mood_board.jpg` the tree is an ancient, low, leaning Yoshino with long horizontal limbs sweeping out over the water and an airy canopy with sky between the clusters. `season_*_wide` instead shows an upright Y-trunk carrying four or five opaque, cloud-pruned "niwaki/bonsai" pads (x 280–1620, y 20–560). It sits centred on the island and does not reach over the water. The REFERENCES target "asymmetric, sculptural silhouette overhanging the water" is not met in any season.
- **Blossoms** (`detail_canopy_spring_f0288.jpg`, `crop_100pct_sakura_bark_blossoms.png`):
  - Every flower is the same instanced card, packed into a solid wall with no sky gaps.
  - There are no 5–6-flower umbels on spurs and no visible pedicels.
  - Colour is dusky plum/mauve: the wide canopy averages about RGB(85,61,73) against about RGB(179,157,151) in the Gate 1 concept, and the 100% detail petals average (115,94,105). The target is white to pale pink.
  - Stamens read as red dots.
- **Bark** has two inconsistent looks. Upper limbs are smooth near-black tubes with streaky horizontal strokes that read as stretched texture, not lenticels (`detail_canopy` x 1000–1900, y 400–1000). The trunk base has a pocked, sponge-like displacement (`detail_water` x 640–890, y 0–300). Limb junctions are blobby.
- **Roots:** almost no root flare toward camera and no roots gripping mossy boulders (`spring_wide` x 640–900, y 700–800). The back-side orbit frames (#24–31) show some flare.
- **Summer/autumn foliage:** leaf cards hold up at 100% (`summer_wide` crop x 640–1280, y 0–540), but they are uniformly saturated and pad-shaped. There is no bronze-green variation and little backlit translucency.
- **Winter** (`detail_winter_bare_tree_f2880.jpg`, `crop_100pct_winter_branch_snow.png`):
  - Branching is L-system "trident" forking.
  - Many limbs end in horn-like conical spikes (x 1700–1790, y 500–700; x 1310–1450, y 100–260; x 520–560, y 100–300).
  - Fine twigs are uniform wire of the same thickness.
  - Snow is a thin smeared mask that wraps onto vertical faces, with no thickness or overhang.
- **Background:** the conifer scatter repeats a handful of near-identical instances.

### C6 Water (incl. frost/ice): **5.0 / 10**
- **What works:**
  - The shallow shelf with a readable pebble bed and caustics (`detail_water_spring`, `crop_100pct_water_pebbles_caustics.png` x 0–700, y 250–519).
  - Plausible Fresnel falloff to the far-shore reflection.
  - In summer only, a believable teal band at mid depth (`summer_wide` x 0–1920, y 740–860).
- **What fails:**
  - Spring and autumn water reads grey-lilac, not jade-teal.
  - The caustic Voronoi net covers the whole foreground at constant scale and contrast, with no depth or absorption falloff, so it reads as a texture on the surface (`spring_wide`, `autumn_wide` y 950–1080).
  - The surface is a perfect mirror with no wind ripple anywhere.
  - Summer rain-dimple rings (`summer_wide` x 420–520, y 990–1040) appear under a clear blue sky.
- **Wet stone:** rocks look like crumpled tinfoil, with extreme glints on the elongated stone (`crop_100pct_water_pebbles_caustics` x 820–1120, y 325–430). Rocks are uniformly glossy far above the waterline (`detail_water` y 300–750), so the darker wet shoreline band never reads.
- **Ice** (`season_winter_wide` y 820–1080, `crop_100pct_winter_ice_snowdrifts.png`):
  - A featureless airbrushed blue sheet: no cracks, bubbles, frost flowers, hoar crystals or rim-lit fractures.
  - The ice edge is a soft gradient halo, not a crisp shelf with thickness.
  - Two perfectly smooth white arcs (x 1800–1920, y 920–930; x 1740–1920, y 1035–1060) and a single squiggle line in orbit frames #36–47 read as artifacts.
  - The ice/snow chunk in `detail_lantern` (x 1670–1880, y 910–990) looks like crumpled foil.

### C7 Lighting and mood per season: **5.0 / 10**
- **Spring:** soft lavender overcast with lake mist. The haze is the strongest element, but there is no morning sun and the result is dull. Heavy canopy self-shadowing turns the blossoms plum. The right background is a flat grey fog wall (x 1300–1920, y 540–740).
- **Summer:**
  - Blue sky and cumulus, but flat, non-directional shading: no crisp overhead-sun shadows.
  - The brief's "golden rain-dusk" is absent.
  - Rain dimples appear in sunshine.
  - Fireflies swarm the fox in full daylight (orbit frame #19, 0-based).
  - Cyan dragonfly specks on the water read as glowing LEDs (x≈272,763; 357,750; 1830,830).
- **Autumn:** the biggest miss. The brief and `gate-1/season_autumn.jpg` call for a low amber sun with crepuscular rays through mist. Gate 2 is an even mauve-pink overcast with no sun direction, no rays and no warm/cool separation.
- **Winter:** the closest season. The cool palette and warm lantern work. But:
  - The sky is too bright for "deep blue hour".
  - There is no snowfall, unlike the concept.
  - The 2200 K lantern casts no warm pool on the snow at its base (x 1150–1260, y 840–870).
  - The flame is a tidy candle teardrop.
- Overall, three of four seasons lack a physically motivated key light, and none matches the approved concept lighting.

### C8 Composition and camera: **4.5 / 10**
- **Wides:** all four use the same locked, frontal, centred, near-symmetric "diorama" camera with the far waterline about 67% down the frame.
  - The hero fox is about 130 px tall (about 12% of frame height, face about 40 px) and is lost under a tree crown that fills 70% of the width.
  - There is no foreground framing and no depth of field.
  - The approved Gate 1 grammar is not matched: 3/4 view, fox as a lower-third hero, limbs overhanging diagonally, a receding shoreline as a leading line.
- **Detail cameras:**
  - `detail_canopy` is a flat, frontal wall of flowers with no focal point or depth.
  - `detail_winter_bare_tree` is similarly flat.
  - `detail_lantern` is the only well-composed insert.
- **Camera evidence:**
  - No focal-length or DoF metadata for any camera.
  - The orbit (`gate2_orbit_flythrough.mp4`) is 960x540, 12 fps, 48 frames for 360° (7.5° per frame, strobing), with jump-cuts between seasons every 12 frames.
  - Continuous-take pacing and transition framing cannot be judged from it.

### C10 Overall photorealism: **4.0 / 10**
A feature-film VFX supervisor would not accept these frames. They read as a clean, pleasant Blender diorama, not photography:
- Instanced pad canopies.
- A toy-scale fox figure.
- A pristine procedural lantern: uniform terrazzo speckle, razor bevels, no moss, lichen or soot (`crop_100pct_lantern_flame_stone.png`).
- A flat painted moss plane (`crop_100pct_island_moss_boulders.png` y 130–260).
- Tinfoil wet rocks.
- Smooth low-poly hills with fuzzy noise and repeated conifers (`summer_wide` x 1500–1920, y 430–560).
- Featureless ice.

The best moments are the shallow-water caustics and the winter palette. Nothing reaches plate-match realism.

---

## Concrete Flaws

### Blocking
1. **A8 UV-checker fail.** In `qa_uv_checker_env_f0288.jpg` the island rocks and skirt (x 860–1120, y 840–980; x 300–940, y 780–1000) show sheared, fragmented checker; the hill slopes (x 0–720, y 460–760) are stretched; the trunk aliases into noise.
   **Fix:** unwrap the island and rocks after displacement (or bake displacement to normal on a clean unwrap), and equalise texel density. Use slope-aware triplanar mapping on the terrain. Re-render with a numbered UV grid scaled per object, plus close-up checker cameras on the trunk, rocks and lantern.
2. **Tree is off-model compared with Gate 1** (C5): `season_*_wide` canopy, `detail_canopy_spring`.
   **Fix:** rebuild with Yoshino habit: a low, leaning, gnarled trunk; three or four primary limbs sweeping horizontally 5–6 m over the water with drooping tips. Instance blossoms on spurs as umbels of 3–6 flowers with pedicels, white to pale pink, with translucency and 30–40% sky gaps. Use one bark material with horizontal lenticel bands, clean UVs, and a mossy root flare gripping the boulders.
3. **Winter branch spikes and fake snow** (`detail_winter_bare_tree_f2880` x 1700–1790, y 500–700; x 1310–1450, y 100–260; snow x 1000–1600, y 300–900).
   **Fix:** add proper terminal tapering with several twig orders and random branching angles. Generate snow from an upward-normal mask as displaced volume 2–5 cm thick on upper faces only.
4. **Seasonal lighting does not match the brief or concept** (C7): `season_autumn_wide_f2016` (whole frame) and `season_summer_wide_f1152`.
   **Autumn fix:** sun about 8–12° elevation at about 3000–3500 K, backlit through the canopy, with a volumetric mist layer for god rays.
   **Summer fix:** move to golden dusk under a rain sky when rain dimples are active, and limit fireflies to dusk.
   **Winter fix:** deepen the blue-hour exposure and add warm lantern spill on snow and on the cap underside.
5. **Ice and frost are not realistic** (C6): `season_winter_wide_f2880` y 820–1080; white arc artifacts at x 1800–1920, y 920–930 and x 1740–1920, y 1035–1060; foil-like ice chunk in `detail_lantern` x 1670–1880, y 910–990.
   **Fix:** ice shader with micro-normal variation, trapped bubbles, and a refractive crack network with rim light; a crisp ice-shelf edge with thickness; hoar and dendritic frost at the shore. Remove the arc and squiggle artifacts.
6. **Wet-stone and water lookdev** (C6/C10): tinfoil rock in `crop_100pct_water_pebbles_caustics` x 820–1120, y 325–430; glossy rocks above the waterline in `detail_water` y 300–750; caustic net without depth falloff in `spring_wide` and `autumn_wide` y 950–1080; grey-lilac water.
   **Fix:** drive wetness from height above the waterline (a 5–15 cm wet band), with dry granite roughness about 0.6–0.8 and a softer normal map. Attenuate caustics by depth and absorption, raise the red/green volume absorption toward jade-teal, and add a gentle wind-ripple normal.
7. **Composition and camera evidence** (C8): all wides share one frontal, centred camera; the fox is about 12% of frame height; there is no lens or DoF data; the orbit is 12 fps at 7.5° per frame with season jump-cuts.
   **Fix:** re-block the establishing shot to the Gate 1 3/4 composition: roughly 30–40° off-axis, 35–50 mm, camera height 1.2–1.6 m, fox about 25–35% of frame height in the lower third, limbs overhanging diagonally. Document focal length and f-stop for each camera. Render a 24 fps continuous camera move of ≤ 1.5° per frame.

### Minor
1. **Lantern lookdev:** uniform speckle, sharp bevels, no weathering (`crop_100pct_lantern_flame_stone.png`). Add chipped edges, AO-driven lichen and moss, and soot above the firebox.
2. **Moss ground** reads as a flat painted plane (`crop_100pct_island_moss_boulders.png` y 130–260). Add 3D moss cushions with SSS and real moss caps on the rocks.
3. **Background terrain:** low-poly hills with fuzzy noise, a single smooth ridge, repeated conifers. Add 2–3 layered ranges with aerial perspective and vary species, scale and rotation.
4. **Summer dragonflies** read as glowing cyan dots (`summer_wide` x≈272,763; 357,750; 1830,830). Give them wing geometry and motion blur, or cull them at distance.
5. **No snowfall** in winter, unlike the Gate 1 concept and the available `Mat_FX_Snowflake`.
6. **Evidence hygiene:**
   - `a2_exr_fireflies.json` still reports `pass: false` with 0 verified.
   - The spot-sheet labels are truncated.
   - A1 `expected_count` is `null`.
   - The A7 mask is undocumented.
   - Possible A8 coverage gap for separate boulder, snow and ice meshes.
   - The UV checker EXR is missing from the A1 EXR list.
   - The orbit is half resolution.

---

## GATE 2 VERDICT: FAIL

**Score summary:** C5 4.5 | C6 5.0 | C7 5.0 | C8 4.5 | C10 4.0. Every line is below the 9.0 threshold.

**Layer A:** A1 PASS · A2 display PASS · A2 EXR PASS after critic verification (20/20 genuine: 18 specular, 2 sky seen through canopy gaps; the JSON must be updated) · A7 PASS · **A8 FAIL (visual UV stretch)** · A10 PASS · A11 PASS (tree +8.3%) · A14 PASS on timing, ring-front visibility not yet evidenced.

# Gate 2 Layer B Visual Inspection Notes — Environment v3.2

- **Commit:** `0358266`
- **CI Runs:** `48324410425` (`gate2_seasons`, `1920x1080`, `64 spp`, `AgX`, `10/10 SUCCESS`) & `48324416908` (`gate2_orbit`, `960x540`, `28 spp`, `AgX`, `6/6 SUCCESS`)
- **Automated Layer A Checks:**
  - `A1` (`a1_frames.json`, `a1_exr_frames.json`, `orbit_a1_frames.json`): **PASS** (9/9 stills @ `1920x1080`, 8/8 EXRs, 48/48 orbit frames).
  - `A2` Display (`a2_fireflies.json`, `orbit_a2_fireflies.json`): **PASS** (0 fireflies across all display PNGs & orbit frames).
  - `A2` Linear EXR (`a2_exr_fireflies.json` + `gate2_exr_spots_sheet.png`): 50 total high-contrast pixels across 5 EXRs (max `11.89` luma). All 17 top 200% spot crops covering every flagged EXR frame visually confirmed as real physical highlights: brass *kuwagata* kabuto horns, brass fox-sakura *mon* & armor rivets, brass katana *kashira*, sunlit sakura petal, lantern flame, and summer dusk fireflies.
  - `A7` (`a7_exposure.json`, `orbit_a7_exposure.json`): **PASS** (`0.00000%` clipped across all 8 hero stills including `detail_lantern_winter_f2880.png`, and `100%` PASS on all 48 orbit frames).
  - `A8/A9/A10/A11/A14` (`scene_check.json`): **ALL PASS**; `qa_uv_checker_env_f0288.jpg` visually verified uniform distortion-free checker squares across lake, island, boulders, cherry tree, lantern, distant forests, and mountains.

## Full-Resolution 100% Visual Inspection Findings
1. **Four-Season Wide Stills (`gate2_4seasons_sheet.jpg` & individual 1080p stills):**
   - Full uncropped cherry canopy crown with generous sky headroom across all 4 seasons (`qa_wide` 24.2 mm).
   - Clear distinct seasonal moods: sunlit misty pastel Spring, storm-break golden dusk Summer with glowing shoreline fireflies, cool-sky vs blazing low golden-backlit Autumn with mixed dark-evergreen & crimson/gold distant forests, and serene sapphire blue-hour Winter with snow-capped peaks and warm lantern light.
2. **Macro Details & 100% Crops (`gate2_details_2x2.jpg` & `crops/crop_100pct_*.png`):**
   - `crop_100pct_water_pebbles_caustics.png`: Crisp sunlit caustic filament webs dancing over multi-tone mineral-speckled submerged river cobbles and wet granite boulders in clear shallow jade water.
   - `crop_100pct_island_moss_boulders.png`: Weathered Kyoto granite boulders, damp woodland moss/humus floor, nestled ferns and short grass, with zero opaque black alpha-card artifacts.
   - `crop_100pct_sakura_bark_blossoms.png`: Soft rounded obovate 5-petal Yoshino sakura blossoms with delicate apical notches & stamen centers against horizontal-lenticel triplanar cherry bark.
   - `crop_100pct_winter_branch_snow.png`: Continuous smooth extruded 3D snow ridges crowning gnarled cherry boughs with lacy curved weeping twigs against starry blue-hour sky.
   - `crop_100pct_lantern_flame_stone.png`: Hand-carved mossy granite *toro* lantern with crisp unclipped inner firebox texture (`0.000%` clipped) and luminous volumetric oil-wick candle flame.
3. **360° Orbit Fly-Through (`gate2_orbit_flythrough.mp4` & `gate2_orbit_sheet.jpg`):**
   - Smooth 48-frame 360° camera orbit spanning all 4 seasons; gnarled buttress roots, island boulders, distant forests, and reflections hold up from every azimuth without trunk occlusion.

# Gate 2 Layer B Visual Inspection Notes (Environment)

- **Source renders:** GitHub Actions `gate_evidence.yml` runs `48178247572` (`gate2_seasons`, 8 shards, `1280x720 @ 48 spp`, peak RSS `2.03 GB`) and `48175862577` (`gate2_orbit`, 4 shards, 48 frames `640x360 @ 16 spp`).
- **Four-season environment (`season_*_wide_*.jpg` & `agx_vs_aces2_4seasons.jpg`):**
  - Spring (`f0288`): Lush billowing pastel-pink Yoshino blossoms with thin-petal translucency, warm sunlight, mossy granite island with ~3,200 grass tufts, shallow pebble shelf & subtle warped caustics, smooth multi-ridge misty green alpine peaks.
  - Summer (`f1152`): 100% emerald translucent cherry canopy (zero red-skin SSS artifacts), clear jade water, crisp clouds, subtle rain streaks & dimples.
  - Autumn (`f2016`): Blazing scarlet/vermilion/amber leaves, golden-ochre island grass, spinning red leaves floating on mirror-calm water, warm golden sunset light.
  - Winter (`f2880`): Sculptural bare branches lined with snow, snow-blanketed island & boulders, frosted shoreline ice sheet, starry cool blue-hour alpine peaks, and warm carved stone lantern with tapered teardrop flame.
- **100% Native Crops (`crop_100pct_*.png`):**
  - `crop_100pct_sakura_bark_blossoms.png`: Seamless welded trunk-to-bough joints, horizontal Japanese *Somei-yoshino* bark lenticels, mossy root base.
  - `crop_100pct_water_caustics.png`: Organic noise-warped shallow caustics fading smoothly with depth, darkened wet-stone shoreline band.
  - `crop_100pct_stone_lantern.png`: Clean beveled carved granite masonry, hollowed 6-pillar firebox, tapered teardrop oil-lamp flame, zero distant water horizon seam.
  - `crop_100pct_winter_branches.png`: Clean organic bare branch silhouette overhanging lake, crisp snow lining upper faces.
- **360° Orbit Fly-Through (`gate2_orbit_flythrough.mp4` & `gate2_orbit_8frames.jpg`):**
  - Smooth continuous 360° loop around island across all 4 seasons. Non-blocking Phase 6 note: adjust `cam_orbit_main` elevation slightly around `225°` so the camera glides cleanly over/around the cherry trunk without momentarily occluding the fox during the final film.
- **Layer A Verification:** `A1` PASS (24/24), `A7` PASS (all 4 season stills `0.0%–0.014%` clipped, `0` fur clipped), `A8` PASS (0 non-manifold/flipped/NaN), `A10` PASS (all dielectrics `[0.02, 0.90]`), `A11` PASS (island `~9 m`, tree `~6.8 m`, lantern `1.35 m`), `A14` PASS.

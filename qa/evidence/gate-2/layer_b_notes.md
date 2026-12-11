# Gate 2 — Iter 7 Layer B notes (Environment v4.3c + Hero Fox v9, commit `9476ee8`)

Builder notes (NOT given to the Layer C critic). Evidence: CI `48865273213` (gate2_seasons, 1920x1080, 64 spp, AgX)
and `48865276931` (gate2_orbit, 960x540, 144 frames at 24 fps), packaged by `scripts/packaging/package_gate2_v32.py`.

| Check | Result |
|---|---|
| A1 | PASS (stills PNG + EXR, 144/144 orbit PNGs) |
| A2 display | PASS (0) |
| A2 linear EXR | 100 flagged, 100% tiled on `gate2_exr_spots_sheet.png`: Autumn wide 90 (sky through backlit leaf gaps in the crown, x 846-1899), Spring wide 5 (armour/kabuto glints), water detail 5 (brass crest + water glints). Persistence test vs an independent-seed re-render and a 4x-sample reference: see `a2_autumn_persistence.json`. |
| A7 | PASS |
| A8/A9/A10/A11/A14 | PASS (`scene_check.json`) |

Inspection: 4 seasons read coherently (pastel misty Spring, cumulus Summer, golden backlit Autumn, blue-hour Winter
with lit lantern); orbit continuous; crown never cropped. Watch items for the critic: Summer crown is a very
saturated dense green; Spring blossom umbels read slightly lavender in shade; Autumn foreground is in shadow.

# Gate 2 — Layer B Full-Resolution Inspection Notes (Environment v4.2, commit `a4f2eba`)

Builder notes (NOT given to the Layer C critic). Evidence: CI `48811274932` (gate2_seasons, 1920x1080, 64 spp, AgX)
and `48811278718` (gate2_orbit, 960x540, 28 spp, 48 frames), packaged by `scripts/packaging/package_gate2_v32.py`.

## Layer A (re-run on this evidence)
| Check | Result |
|---|---|
| A1 | PASS — 9/9 PNGs + 8/8 EXRs at 1920x1080, 48/48 orbit PNGs at 960x540 |
| A2 display | PASS — 0 flagged (8 stills, 48 orbit frames) |
| A2 linear EXR | 20 flagged spots, **20/20 tiled** on `gate2_exr_spots_sheet.png` (100%, uncapped). Builder reading: Spring wide armour sode/kabuto crest specular glints (8) and sun glints on wet shore rock/water (3); Summer wide sun glints on wet rock/water (3); Autumn wide bright sky pixels through leaf gaps (2); water detail brass kabuto crest (2) + water/rock glints (2). No unexplained isolated pixels found. Final confirmation is the critic's. |
| A7 | PASS — max 0.0% clipped (stills and all 48 orbit frames; v4.0 orbit frame 19 clipping fixed) |
| A8/A9/A10/A11/A14 | PASS (`scene_check.json`, CI shard 0) |

## Per-camera inspection (100% crops in `crops/`)
- **qa_wide (4 seasons):** Gate 1 lakeside framing (trunk/crown left, fox centre, lantern right, open bay right), whole crown in frame. One consistent sun per season (shadows agree with sky). Spring pastel dawn with soft lake mist; Summer midday cumulus with side key; Autumn low golden backlight and momiji hills; Winter overcast blue hour with snow-laden forest. Residual observations: summer crown shadow side reads dense/dark; a few smooth pasture-like clearings remain on the left near-range hill (Spring/Summer); finest winter twigs still read somewhat straight/spiky.
- **qa_water_edge (Spring):** clear jade shelf, legible caustics over pebbles, green moss carpets between granite (v4.1 flat "pancake" moss pads gone), granite now neutral grey with real relief.
- **qa_canopy (Spring / Winter):** blossom umbels with centres/anthers along the shoots, dark limbs visible through the crown; backlit limbs now keep some bark tone; branch snow ribbons crisp and white.
- **qa_lantern_macro (Winter):** fine salt-and-pepper carved granite (v4.0 crazy-paving gone), wick-anchored flame with blue base, warm interior bounce, snow on roof.
- **Orbit (48 frames over the 4-season cycle):** continuous 360-degree terrain/lake, crown never cropped, no exposure clipping; season changes across the orbit read coherently.

## Changes since the last critic-reviewed version (v3.2, Iter 5)
See commit history `6a62003`..`a4f2eba`: consistent seasonal sun/HDRI, forested rounded mountains with canopy shader, granite/lantern/bark/moss materials, recomposed `qa_wide`, Summer day-to-dusk arc, transition smoothness work.

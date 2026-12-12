# Asset & Tool License Ledger

This repository is public and ships **only** CC0, self-made, or freely redistributable open-source components. Every external asset or tool used in the pipeline is logged here before use.

## Software, Libraries & Build Tools (Installed at build/runtime — not committed to git)

| Name | Version | License | Source URL | Usage |
|---|---|---|---|---|
| Blender LTS | 5.2.5 | GPL-3.0-or-later | https://download.blender.org/release/Blender5.2/blender-5.2.5-linux-x64.tar.xz | Headless Cycles CPU scene build & rendering |
| FFmpeg | 6.1.x (Ubuntu 24.04) | LGPL/GPL | https://ffmpeg.org/ | Segment encoding, master assembly, `ffprobe` checks |
| OpenImageIO | 3.1.20.0 | Apache-2.0 | https://pypi.org/project/OpenImageIO/ | Linear EXR & PNG image verification |
| NumPy | 2.2.6 | BSD-3-Clause | https://pypi.org/project/numpy/ | Array statistics, median firefly & exposure checks |
| scikit-image | 0.25.2 | BSD-3-Clause | https://pypi.org/project/scikit-image/ | SSIM, connected-component labeling for A2/A3/A4/A6/A13 |
| Pillow | >= 11.0.0 | MIT-CMU | https://pypi.org/project/pillow/ | PNG crop export and labeled QA contact sheets |
| gradio_client | 2.7.2 | Apache-2.0 | https://pypi.org/project/gradio-client/ | Hugging Face Spaces API client (Phase 3 base mesh) |
| libvips (`libvips-tools`) | Ubuntu 24.04 | LGPL-2.1-or-later | https://www.libvips.org/ | DZI deep-zoom tile pyramid generation (`pages.yml`) |
| OpenSeadragon | 5.x (Pages build) | BSD-3-Clause | https://openseadragon.github.io/ | Deep-zoom 8K still web viewer |

## Scene Assets (CC0 or Self-Made Only)

| Asset ID | Category | License | Author / Source URL | Phase Added | Notes |
|---|---|---|---|---|---|
| `phase0-calibration-scene` | Scene scripts & geometric calibration blockout | CC0 / Self-made | This repository (`scene/build_scene.py`) | Phase 0 | Procedural scale-calibrated island, lake volume, stand-in fox, armor/katana/kabuto proxies, tree stand-in, stone lantern, `SeasonController`, and 6 fixed QA cameras |
| `phase1-concept-art` | Mood board, Option A 5-view turnaround, Option B sketch, 4 season key frames, 4 mid-transition frames | Self-made (project generated) | This repository (`qa/evidence/gate-1/`) | Phase 1 | Generated via built-in image generator per owner directive |
| `mossy_rock` | PBR Texture (4K) | CC0 1.0 Universal | https://polyhaven.com/a/mossy_rock | Phase 2 | Island terrain & mossy shoreline granite (downloaded at build time via `scripts/fetch_assets.py`) |
| `rock_boulder_cracked` | PBR Texture (4K) | CC0 1.0 Universal | https://polyhaven.com/a/rock_boulder_cracked | Phase 2 | Weathered granite boulders & stone *toro* lantern |
| `ganges_river_pebbles` | PBR Texture (2K) | CC0 1.0 Universal | https://polyhaven.com/a/ganges_river_pebbles | Phase 2 | Shallow lakebed shelf & shoreline pebbles |
| `sakura_bark` | PBR Texture (4K) | CC0 1.0 Universal | https://polyhaven.com/a/sakura_bark | Phase 2 | Ancient Yoshino cherry trunk, roots & gnarled branches |
| `snow_02` | PBR Texture (4K) | CC0 1.0 Universal | https://polyhaven.com/a/snow_02 | Phase 2 | Winter snow blanket & branch snow lining |
| `aerial_rocks_04` | PBR Texture (2K) | CC0 1.0 Universal | https://polyhaven.com/a/aerial_rocks_04 | Phase 2 (Esc. 1) | Alpine granite cliff faces on distant mountain ridges |
| `forest_ground_04` | PBR Texture (2K) | CC0 1.0 Universal | https://polyhaven.com/a/forest_ground_04 | Phase 2 (Esc. 1) | Natural forest duff & humus beneath hero cherry tree |
| `rock_moss_set_01` | 3D Model (2K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/rock_moss_set_01 | Phase 2 | Scanned mossy granite shoreline boulders |
| `rock_moss_set_02` | 3D Model (2K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/rock_moss_set_02 | Phase 2 | Scanned mossy granite hero island boulders |
| `rock_07` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/rock_07 | Phase 2 (Esc. 1) | Scanned angular weathered granite outcrop |
| `rock_09` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/rock_09 | Phase 2 (Esc. 1) | Scanned granite boulder for geological variety |
| `rock_face_01` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/rock_face_01 | Phase 2 (Esc. 1) | Scanned fractured cliff rock for foreground framing |
| `fern_02` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/fern_02 | Phase 2 (Esc. 1) | Scanned 3D woodland fern replacing procedural wedges |
| `grass_medium_01` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/grass_medium_01 | Phase 2 (Esc. 1) | Scanned 3D woodland grass tufts |
| `grass_medium_02` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/grass_medium_02 | Phase 2 (Esc. 1) | Scanned 3D fine island meadow grass tufts |
| `moss_01` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/moss_01 | Phase 2 (Esc. 1) | Scanned 3D plush moss cushions for rocks & stone lantern roof |
| `shrub_02` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/shrub_02 | Phase 2 (Esc. 1) | Scanned 3D island shoreline woodland shrub |
| `shrub_04` | 3D Model (1K glTF) | CC0 1.0 Universal | https://polyhaven.com/a/shrub_04 | Phase 2 (Esc. 1) | Scanned 3D woodland undergrowth shrub |
| `kloofendal_misty_morning_puresky` | HDRI (4K EXR) | CC0 1.0 Universal | https://polyhaven.com/a/kloofendal_misty_morning_puresky | Phase 1–2 | Spring morning haze environment lighting |
| `kloofendal_48d_partly_cloudy_puresky` | HDRI (4K EXR) | CC0 1.0 Universal | https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky | Phase 1–2 | Summer daylight/dusk environment lighting |
| `belfast_sunset_puresky` | HDRI (4K EXR) | CC0 1.0 Universal | https://polyhaven.com/a/belfast_sunset_puresky | Phase 1–2 | Autumn low golden sunset lighting |
| `kloppenheim_02_puresky` | HDRI (4K EXR) | CC0 1.0 Universal | https://polyhaven.com/a/kloppenheim_02_puresky | Phase 1–2 | Winter blue-hour / night sky lighting |
| `studio_small_09` | HDRI (2K EXR) | CC0 1.0 Universal | https://polyhaven.com/a/studio_small_09 | Phase 3 | Neutral studio lookdev turntable lighting |
| `kloofendal_overcast_puresky` | HDRI (2K EXR) | CC0 1.0 Universal | https://polyhaven.com/a/kloofendal_overcast_puresky | Phase 3 | Neutral overcast lookdev turntable lighting |


## Hero Fox v9 base mesh (generated, 2026-12-11) — accepted by the owner (2026-12-11)

| Asset | Source | License / terms | Notes |
|---|---|---|---|
| `fox_full_character_base.glb` (draft release `assets-fox-base-v2-std`, not committed) | Generated on a GitHub runner by `tencent/Hunyuan3D-2mini` (subfolder `hunyuan3d-dit-v2-mini`, CPU) from the project's own approved Gate 1 Option A front turnaround view | Model weights: **Tencent Hunyuan 3D 2.0 Community License** (not CC0/MIT; the license excludes use in the EU, UK and South Korea; outputs are generated by the licensee) | Input is self-made concept art; the output mesh is project-generated. Because the project rule is "CC0 / self-made assets only", the owner must confirm this model license is acceptable. MIT-licensed alternative: `gen_fox_mesh_trellis.yml` (TRELLIS / TRELLIS.2) once an `HF_TOKEN` repository secret exists. |
| Hero Fox v9 albedo / region textures (`build/assets/fox_v9/`, generated at build time) | Orthographic projection of the project's own Gate 1 turnaround concept views | Self-made | Deterministically regenerated by `scene/fox_v9.py`; not committed. |

## Soundtrack (self-made, 2026-12-12)

| Asset | Source | License / terms | Notes |
|---|---|---|---|
| Score + sound design (`white_fox_soundtrack.wav/.flac`, generated at assembly; not committed) | Synthesised entirely by `audio/soundtrack.py` (additive/modal instruments, FFT-shaped noise, synthetic convolution reverbs) | Self-made (project code); no samples or third-party recordings | Deterministic and loop-seamless at 144 s; mastered to -16 LUFS / <= -1 dBTP. `assemble.yml` muxes it (AAC 320 kb/s) into both delivery encodes and publishes the FLAC. |

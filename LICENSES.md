# Asset & Tool License Ledger

This repository is public and ships **only** CC0, self-made, or freely redistributable open-source components. Every external asset or tool used in the pipeline is logged here before use.

## Software & Extensions (Build / Runtime Tools — not committed to git)

| Name | Version | License | Source URL | Usage |
|---|---|---|---|---|
| Blender LTS | 5.2.5 | GPL-3.0-or-later | https://download.blender.org/release/Blender5.2/blender-5.2.5-linux-x64.tar.xz | Headless Cycles CPU scene build & rendering |
| FFmpeg | 6.1.x (Ubuntu 24.04) | LGPL/GPL | https://ffmpeg.org/ | Segment encoding, master assembly, SSIM/PSNR checks |
| OpenImageIO | 3.1.20.0 | Apache-2.0 | https://pypi.org/project/OpenImageIO/ | EXR/PNG linear image verification |
| OpenSeadragon | 5.x (CDN / vendored in Pages build) | New BSD (BSD-3-Clause) | https://openseadragon.github.io/ | Deep-zoom 8K still web viewer |

## Scene Assets (CC0 or Self-Made Only)

| Asset ID | Category | License | Author / Source URL | Phase Added | Notes |
|---|---|---|---|---|---|
| `phase0-calibration-scene` | Scene scripts & calibration geometry | CC0 / Self-made | This repository (`scene/build_scene.py`) | Phase 0 | Procedural calibration island, stand-in fox, tree, lantern, Macbeth/neutral targets |

*(Poly Haven CC0 rocks, moss, bark, HDRIs, and self-made procedural armor/props/foliage will be logged here as each asset is introduced in Phases 1–7.)*

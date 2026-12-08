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

*(Poly Haven CC0 rocks, moss, bark, HDRIs, and self-made procedural armor/props/foliage will be logged here as each asset is introduced in Phases 1–7.)*

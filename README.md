# The White Fox of the Four Seasons

A single-scene, hyper-real CG short film built deterministically from code in **Blender 5.2.5 LTS (Cycles CPU)** and rendered on **GitHub Actions** public runners at zero cost.

## Overview
- **Format:** Seamless loop, `3840x2160`, `24 fps` (starting target: `144 s` / `3,456` frames — `24 s` per season, `12 s` per ring-front transition; revisited after Phase 6 benchmarks).
- **Deliverables:**
  1. Graded `H.265 10-bit` master + `H.264` delivery copy (GitHub Releases).
  2. Eight hero stills at `7680x4320` (two per season, including macro shots of eye, fur, armor, and water).
  3. GitHub Pages interactive showcase featuring an OpenSeadragon deep-zoom viewer (resolving individual fur strands) and a desktop/mobile 360° drag-to-orbit viewer.
  4. Fully reproducible scene-as-code repository with automated QA (`qa/tools/`), standards (`qa/STANDARDS.md`), and gate scorecards (`qa/SCORECARD.md`).

## Quickstart (Local or CI)
```bash
# 1. Install pinned Blender 5.2.5 LTS (SHA256 verified)
bash scripts/install_blender.sh

# 2. Install Python QA dependencies
pip install -r requirements.txt

# 3. Build the scene deterministically from code
BLENDER_BIN="${BLENDER_BIN:-$HOME/.local/blender-5.2.5/blender}"
"$BLENDER_BIN" -b --factory-startup -P scene/build_scene.py -- --output build/scene.blend

# 4. Render the 6 fixed QA cameras
"$BLENDER_BIN" -b build/scene.blend -P scene/render_qa.py -- \
  --cameras all --width 960 --height 540 --samples 32 --frame 1 --out-dir build/qa_preview

# 5. Run automated Layer A QA checks
python3 qa/tools/run_qa_suite.py --render-dir build/qa_preview --blend build/scene.blend --blender "$BLENDER_BIN"
```

## Key Documents
- [`PLAN.md`](PLAN.md) — Production architecture, phases, risks, and zero-cost fallbacks.
- [`PROGRESS.md`](PROGRESS.md) — Chronological engineering log.
- [`LICENSES.md`](LICENSES.md) — Complete CC0 and self-made asset ledger.
- [`qa/STANDARDS.md`](qa/STANDARDS.md) — Binding quality thresholds (Layers A, B, C, and D).
- [`qa/SCORECARD.md`](qa/SCORECARD.md) — Per-gate pass/fail ledger with evidence paths.
- [`qa/REFERENCES.md`](qa/REFERENCES.md) — Real-world photographic and museum reference links.

# Production Plan — The White Fox of the Four Seasons

## 1. Architecture & Non-Negotiable Principles
1. **Scene as Code:** `scene/build_scene.py` deterministically constructs `build/scene.blend` from scratch. Large binary assets (base meshes, baked caches, final deliverables) live on GitHub Releases rather than git, keeping the repository well under `500 MB`.
2. **Frame-Pure Animation:** Every moving element (fur wind, foliage sway, analytic water ripple rings from a JSON event list, falling petal/leaf/snow trajectories, `SeasonController` properties) is a pure function of the frame number so any frame renders identically on any runner in isolation. Any unavoidable simulation is baked once via `bake.yml` and shipped as a versioned cache.
3. **Engine Consistency:** **Blender 5.2.5 LTS** (SHA256 `6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204`), Cycles CPU-only, `ACEScg` working space, view transform (`AgX` or `ACES 2.0`, decided at Gate 1), adaptive sampling, path guiding ON, light tree ON, OIDN (`RGB_ALBEDO_NORMAL`, `ACCURATE` prefilter), animated seed, 5.2 `.tx` texture cache, `1024 px` tiles (`512 px` fallback).
4. **Runner Budget:** Fits strictly inside GitHub Actions free public `ubuntu-latest` runners (`4 vCPUs`, `16 GB RAM`, `14 GB SSD`, `6 h` max per job, `20` parallel jobs per round): peak RAM `< 12.0 GB`, total Blender + scene + cache footprint `< 10.0 GB`.
5. **Loop Structure (Starting Target):** `144 s` = `3,456` frames at `24 fps` (revisited only after Phase 6 benchmark):
   - Spring hold: frames `1–576` (`24 s`)
   - Transition Spring → Summer (*Hanafubuki*): frames `577–864` (`12 s`)
   - Summer hold: frames `865–1440` (`24 s`)
   - Transition Summer → Autumn (*Ink*): frames `1441–1728` (`12 s`)
   - Autumn hold: frames `1729–2304` (`24 s`)
   - Transition Autumn → Winter (*Iai*): frames `2305–2592` (`12 s`)
   - Winter hold: frames `2593–3168` (`24 s`)
   - Transition Winter → Spring (*Thaw*): frames `3169–3456` (`12 s`), ending cleanly matched to frame `1`.

## 2. Phases & Quality Gates

| Phase | Scope | Gate Evidence & Approval Criteria | Tag |
|---|---|---|---|
| **Phase 0: Setup** | Env audit, repo skeleton, Blender 5.2.5 installer, 6 workflows, QA suite (`A1–A14`), `STANDARDS.md`, `SCORECARD.md`, `REFERENCES.md`, 6 fixed QA cameras, calibration blockout scene | Audit report, runner preview from `preview.yml`, QA self-check passing valid frames and catching deliberately broken frames, A13 local-vs-runner repro check, Layer B + Layer C critic >= 9 | `gate-0` |
| **Phase 1: Lookdev** | Mood board, Option A multi-view turnaround (front, side, back, 3/4, face close-up) + Option B sketch, 4 season key frames + 4 mid-transition frames, `AgX` vs `ACES 2.0` test | Owner picks fox design (A/B), view transform, and approved look frames; Layer C critic C12 >= 9 | `gate-1` |
| **Phase 2: Environment** | 9 m granite/moss/pebble island (Poly Haven CC0), shallow-shelf jade lake + caustics, ancient Yoshino cherry tree, procedural stone lantern, stand-in fox, continuous orbit camera, rough 4-season lighting | 4 season stills, 100% crops, low-res fly-through, Layer A + Layer B + Layer C >= 9 | `gate-2` |
| **Phase 3: Hero Fox** | Body/head base mesh via HF Spaces (`TRELLIS.2` / `Hunyuan3D-2.1`, <= 3 runs/day), retopo, UDIM UVs, seiza pose, procedural Edo do-maru armor + woven silk odoshi curves + katana + kabuto, 4K–8K UDIM textures, multi-part refractive eyes, grouped Huang 3D Hair Curves, rig + motion | 3-light neutral lookdev turntables (studio, overcast, hard sun), 4K macros + 200% crops (eye, whiskers, chest fur, lacing, lacquer), Layer A + B2 + Layer C >= 9 | `gate-3` |
| **Phase 4: Water & Effects** | Analytic ripple rings, MNEE/projected caustics, shoreline wetness & foam, floating petals/leaves, ice & frost growth, rain, snow, breath, dragonflies, fireflies | Short clip of every effect + Layer A + Layer C (C6/C10/C11) >= 9 | `gate-4` |
| **Phase 5: Season System** | Full `SeasonController`-driven shaders & Geometry Nodes for all 4 ring-front transitions (Thaw, Hanafubuki, Ink, Iai) | 1080p wide clip of each transition + A14 timing checks + Layer C (C9–C11) >= 9 | `gate-5` |
| **Phase 6: Lighting, Camera & Benchmark** | Final 4-season lighting, 1-take physical camera (DoF, motion blur), compositor grade, hardest-frame 4K benchmarks + 4x-sample references, optimization pass | Full `960x540` film preview, full-res benchmark frames + crops, A3/A12 measurements, render-time & rounds projection, Layer C >= 9 | `gate-6` |
| **Phase 7: Final Production** | 20-job resumable render rounds (`render.yml`), assembly & film checks (`assemble.yml`), 4K H.265 10-bit + H.264 release, 8x 8K stills, OpenSeadragon + 360° orbit GitHub Pages (`pages.yml`) | Complete `qa/SCORECARD.md` (A1–A14, B1–B2, C1–C11 >= 9, D1–D4 PASS), clean rebuild check | `gate-7` |

## 3. Risks & Zero-Cost Fallbacks

| Risk | Mitigation / Fallback |
|---|---|
| Sandbox smaller than runners (2 vCPU / 7.8 GiB RAM vs 4 vCPU / 16 GiB RAM) | Keep heavy renders, 4K benchmarks, and multi-frame tests on GitHub Actions; use sandbox for code, builds, lightweight checks, and reviews. |
| `modular_tree` extension issues under headless Blender 5.2 | Build custom deterministic Geometry Nodes Yoshino cherry generator with explicit sculptural trunk/branch control points and per-cluster season attributes. |
| AI 3D base mesh soft or asymmetric | Refine via Blender sculpting/retopology scripts or iterate next day's free HF ZeroGPU quota with tighter neutral-lit orthographic views. |
| White fur render time / RAM spikes | Distance- and frustum-based Geometry Nodes strand culling (full density in close-ups/macros, lean density in wides), `512 px` tile fallback, verified against A3 (`SSIM >= 0.97` fur crop) and A4 (`SSIM >= 0.99`). |
| MNEE caustics noisy or unstable | Switch shallow-shelf caustics to animated projected caustic texture aligned to ripple normals while keeping path guiding for bounce light. |
| Denoiser temporal flicker on fine fur | Increase shot-specific max samples or lower OIDN blend strength on fur passes; verify with A4 48-frame locked-camera test. |
| Iaido sword animation unconvincing | Switch Autumn → Winter trigger to the approved long exhale whose visible breath cloud expands into the freezing wind. |
| Runner disk space tight on heavy chunks | Enforce `< 10 GB` asset/cache footprint, generate `.tx` textures on demand, and stream chunks to FFV1 segments with 7-day artifact retention. |

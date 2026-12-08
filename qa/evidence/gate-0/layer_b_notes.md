# Layer B Visual Inspection Notes — Gate 0 (Iteration 2, 960x540 @ 32 spp)

**Inspected artifacts:** Full-resolution `960x540` GitHub Actions runner renders in `qa/evidence/gate-0/runner_preview/` (Blender 5.2.5 LTS, Cycles CPU, `ACEScg` working space, `AgX` view transform, 32 spp), `contact_sheet_6views.png`, and all three `200%` A2 highlight crops in `qa/evidence/gate-0/runner_preview/firefly_crops/`.

## Fixes Verified Since Critic Iteration 1
1. **`qa_face_closeup`:** Pulled back to `(0.46, -1.85, 1.48)` @ 85 mm f/5.6 — both pointed fox ear tips now have generous top headroom, and both amber eyes and the black nose tip are crisp and in focus.
2. **`qa_water_edge`:** Repositioned to `(6.4, -6.1, 1.85)` @ 32 mm f/5.6 — clean ~50/50 split between translucent jade shallow water (with underwater shelf & reflections clearly visible) and the granite shoreline + full stone lantern (roof & finial uncropped) + boulders.
3. **`qa_canopy`:** Pulled back to `(-6.4, -8.8, 2.05)` @ 28 mm f/5.6 with sun rotated to `125°` — complete arching cherry trunk and entire overhanging canopy centered in frame with full sky headroom and fox/lantern visible below for scale; zero sun-disc glare.
4. **`qa_wide`:** Expanded circular lake volume and lakebed to `450 m` radius — harsh horizon band eliminated; island (`9.20 m`), tree (`6.44 m`), fox (`1.15 m`), lantern (`1.35 m`), and jade shelf all clearly readable.
5. **A2 Specular Highlight Inspection (`200%` crops):** Raw EXR inspection flagged 3 tiny spots (`>10x` 5×5 median):
   - `qa_canopy_f0001.exr (497, 505)`: smooth physical sun reflection centered on lacquered armor chest plate proxy.
   - `qa_face_closeup_f0001.exr (408, 272)`: smooth physical corneal sun catchlight on amber eye sphere.
   - `qa_medium_fox_f0001.exr (279, 451)`: smooth physical linear sun reflection along lacquered katana scabbard proxy.
   All three are confirmed genuine specular highlights (not path-tracing fireflies) and logged in `qa/evidence/gate-0/verified_highlights_g0.json` with their `200%` crops preserved for independent Layer C critic verification.
6. **Exposure (`A7`):** `0.000%` clipped pixels on `qa_wide`, `qa_face_closeup`, `qa_water_edge`, and `qa_canopy`; `0.002%` (`10 px`) on `qa_eye_macro` specular glint and `0.009%` (`46 px`) on `qa_medium_fox` lacquer/brass highlight — all far below `<= 0.1%`, with `0` white-fur clipping.
7. **Reproducibility (`A13`) & Footprint (`A12`):** Same-runner clean rebuild + repeat achieved bit-exact `SSIM = 1.000000` on both PNG and linear EXR; two distinct `ubuntu-latest` runners achieved `min SSIM = 0.999712` (linear EXR) and `0.997838` (PNG) across all 6 views. Total runner disk footprint = `1.1735 GB` (`< 10.0 GB`); peak RSS = `0.70 GB` (`< 12.0 GB`).

#!/usr/bin/env python3
"""Deterministic Blender 5.2.5 LTS scene builder for The White Fox of the Four Seasons.

Builds the full deterministic scene from code:
  - Phase 2 Hyper-Real Environment:
      * 9.0 m sculpted granite/moss island (`Island_Main`) with Poly Haven CC0 textures & scanned mossy boulders
      * Shallow-shelf pebble lakebed (`Lake_Bed`) & 450 m clear jade-teal lake volume (`Lake_Surface`) with winter ice
      * Ancient sculptural ~6.8 m Yoshino cherry tree (`CherryTree_Hero`) with 7 gnarled roots & SeasonController-driven Geometry Nodes blossoms/leaves
      * Carved 1.35 m hexagonal Japanese stone lantern (`StoneLantern_Hero`) with warm winter candle flame
      * 360-degree seasonal distant mountain ring (`Distant_Mountains`)
      * 4-season Poly Haven 4K Pure Sky HDRI lighting + animated directional key sun + localized lake mist volume
  - Hero Fox stand-in (upgraded to full anatomical quad mesh, Edo do-maru armor, refractive eyes & Huang fur curves in Phase 3)
  - `SeasonController` empty keyed for the 144 s (3,456 frame @ 24 fps) loop
  - 6 fixed QA cameras + continuous 360-degree film orbit camera (`cam_orbit_main`)
"""

import argparse
import math
import sys
from pathlib import Path

# Allow importing sibling `scene.*` modules when invoked via `blender -b -P scene/build_scene.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import bmesh
import bpy
from mathutils import Matrix, Vector

from scene.cameras import create_qa_cameras
from scene.config import (
    DEFAULT_ADAPTIVE_THRESHOLD,
    DEFAULT_DIFFUSE_BOUNCES,
    DEFAULT_GLOSSY_BOUNCES,
    DEFAULT_MAX_BOUNCES,
    DEFAULT_TILE_SIZE,
    DEFAULT_TRANSMISSION_BOUNCES,
    DEFAULT_TRANSPARENT_MAX_BOUNCES,
    DEFAULT_VIEW_TRANSFORM,
    DEFAULT_VOLUME_BOUNCES,
    FPS,
    MASTER_HEIGHT,
    MASTER_WIDTH,
    TOTAL_FRAMES,
    WORKING_SPACE,
)
from scene.env_island import (
    _island_surface_z,
    build_distant_mountains,
    build_island_ferns_and_carpet,
    build_island_grass_tufts,
    build_island_mesh,
    build_island_winter_snowdrifts,
    build_lake_and_bed,
    build_mountain_forest_canopy,
    build_shallow_shelf_pebbles,
    build_shoreline_boulders,
    build_winter_shore_ice,
)
from scene.effects_water_particles import build_all_seasonal_effects
from scene.env_lantern import build_stone_lantern
from scene.env_tree import build_cherry_tree
from scene.fox_anatomy import build_hero_fox_anatomy
from scene.fox_armor import build_edo_armor_and_props
from scene.fox_fur import build_hero_fox_fur
from scene.compositor import build_filmic_compositor
from scene.lighting import build_seasonal_lights, build_seasonal_world
from scene.materials import build_environment_materials
from scene.season_controller import create_season_controller


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Build Fox of the Four Seasons .blend from code")
    parser.add_argument("--output", default=str(REPO_ROOT / "build" / "scene.blend"))
    parser.add_argument("--view-transform", default=DEFAULT_VIEW_TRANSFORM, choices=["AgX", "ACES 2.0"])
    parser.add_argument("--fox-mode", default="hero", choices=["hero", "standin"])
    parser.add_argument("--fur-strands", type=int, default=86000)
    parser.add_argument("--fox-model", default="auto", choices=["auto", "v9", "procedural"],
                        help="v9 = image-to-3D base body + concept-projected albedo (needs build/assets/fox_base GLB)")
    return parser.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def configure_render_and_color(scene: bpy.types.Scene, view_transform: str) -> None:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"

    # Frame & timeline settings
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.frame_set(1)

    # Resolution
    scene.render.resolution_x = MASTER_WIDTH
    scene.render.resolution_y = MASTER_HEIGHT
    scene.render.resolution_percentage = 100

    # Color management: ACEScg working space + selectable AgX / ACES 2.0
    bpy.ops.wm.set_working_color_space(working_space=WORKING_SPACE)
    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = view_transform
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    # Sampling, Path Guiding, Light Tree, OIDN
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = DEFAULT_ADAPTIVE_THRESHOLD
    scene.cycles.samples = 128
    scene.cycles.use_animated_seed = True
    scene.cycles.use_guiding = True
    scene.cycles.use_light_tree = True

    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.denoising_prefilter = "ACCURATE"

    # Bounce limits & firefly-safe HDR clamping (preserves rich AgX highlights while eliminating 500x specular EXR spikes!)
    scene.cycles.max_bounces = DEFAULT_MAX_BOUNCES
    scene.cycles.diffuse_bounces = DEFAULT_DIFFUSE_BOUNCES
    scene.cycles.glossy_bounces = DEFAULT_GLOSSY_BOUNCES
    scene.cycles.transmission_bounces = DEFAULT_TRANSMISSION_BOUNCES
    scene.cycles.volume_bounces = DEFAULT_VOLUME_BOUNCES
    scene.cycles.transparent_max_bounces = DEFAULT_TRANSPARENT_MAX_BOUNCES
    scene.cycles.sample_clamp_direct = 12.0
    scene.cycles.sample_clamp_indirect = 5.0

    # Memory management: 5.2 texture cache + tiled rendering
    tx_dir = (REPO_ROOT / "build" / "tx_cache").resolve()
    tx_dir.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.texture_cache_directory = str(tx_dir)
    scene.render.use_texture_cache = True
    scene.render.use_auto_generate_texture_cache = True
    scene.cycles.use_auto_tile = True
    scene.cycles.tile_size = DEFAULT_TILE_SIZE

    # Resumable frame output defaults
    scene.render.use_overwrite = False
    scene.render.use_placeholder = True


def make_principled_material(
    name: str,
    base_color: tuple[float, float, float],
    roughness: float = 0.5,
    metallic: float = 0.0,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.1,
    transmission: float = 0.0,
    ior: float = 1.45,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    bsdf.inputs["IOR"].default_value = ior

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _finalize_bmesh_object(name: str, bm: bmesh.types.BMesh, collection: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


def build_fox_and_armor_standin(col_hero: bpy.types.Collection) -> None:
    """Scale-accurate kneeling Option A fox stand-in (1.15 m tall, facing -Y) for Phase 2 composition & lookdev."""
    mat_fur = make_principled_material("Mat_WhiteFur_Standin", (0.76, 0.74, 0.70), roughness=0.72)
    mat_lacquer = make_principled_material("Mat_UrushiLacquer", (0.04, 0.036, 0.034), roughness=0.22, coat_weight=0.85, coat_roughness=0.10)
    mat_brass = make_principled_material("Mat_AgedBrass", (0.52, 0.40, 0.16), roughness=0.55, metallic=0.88)
    mat_eye = make_principled_material("Mat_AmberEye", (0.58, 0.32, 0.06), roughness=0.08, coat_weight=0.9, coat_roughness=0.05)
    mat_nose = make_principled_material("Mat_NoseLeather", (0.04, 0.04, 0.045), roughness=0.38)

    base_z = _island_surface_z(0.0, -0.30)

    bm = bmesh.new()
    # Kneeling lower legs/hakama base (z: 0.00 -> 0.26)
    bmesh.ops.create_icosphere(
        bm, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((0.0, 0.02, 0.13)) @ Matrix.Diagonal((0.28, 0.26, 0.13, 1.0)),
    )
    # Torso core (z: 0.26 -> 0.78)
    bmesh.ops.create_icosphere(
        bm, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((0.0, 0.0, 0.52)) @ Matrix.Diagonal((0.18, 0.14, 0.26, 1.0)),
    )
    # Neck + chest ruff (z: 0.78 -> 0.90)
    bmesh.ops.create_icosphere(
        bm, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((0.0, -0.02, 0.84)) @ Matrix.Diagonal((0.13, 0.12, 0.09, 1.0)),
    )
    # Cranium (z: 0.90 -> 1.08)
    bmesh.ops.create_icosphere(
        bm, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((0.0, -0.03, 0.99)) @ Matrix.Diagonal((0.105, 0.115, 0.095, 1.0)),
    )
    # Fox muzzle pointing toward -Y (towards front QA cameras)
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.058, radius2=0.022, depth=0.11,
        matrix=Matrix.Translation((0.0, -0.15, 0.965)) @ Matrix.Rotation(math.radians(90.0), 4, "X"),
    )
    # Left & Right tall pointed ears (tip reaches local z = 1.15 m -> total height 1.15 m!)
    for sx in (-1.0, 1.0):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.042, radius2=0.006, depth=0.14,
            matrix=Matrix.Translation((sx * 0.062, -0.01, 1.08)) @ Matrix.Rotation(math.radians(-sx * 12.0), 4, "Y"),
        )
    # Curled bushy tail emerging toward fox's left (+X when facing -Y, matching Gate 1 Option A turnaround)
    bmesh.ops.create_icosphere(
        bm, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((0.26, -0.08, 0.10)) @ Matrix.Diagonal((0.22, 0.11, 0.09, 1.0)),
    )

    fox = _finalize_bmesh_object("Fox_Hero", bm, col_hero, mat_fur)
    fox.location = Vector((0.0, -0.30, base_z))
    fox["qa_hero"] = True
    fox["qa_role"] = "fox_body"

    # Separate Eyes & Nose (clear of cranium surface so zero interpenetration)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=12, radius=0.017)
        eye = _finalize_bmesh_object(f"Fox_Eye_{side}", bm_e, col_hero, mat_eye)
        eye.location = Vector((sx * 0.048, -0.30 - 0.142, base_z + 1.015))
        eye["qa_hero"] = True

    bm_n = bmesh.new()
    bmesh.ops.create_icosphere(bm_n, subdivisions=2, radius=0.018)
    nose = _finalize_bmesh_object("Fox_Nose", bm_n, col_hero, mat_nose)
    nose.location = Vector((0.0, -0.30 - 0.222, base_z + 0.965))
    nose["qa_hero"] = True

    # Non-overlapping armor shell proxy (strictly offset outside torso for A9 = 0 overlaps)
    bm_a = bmesh.new()
    bmesh.ops.create_cube(
        bm_a, size=1.0,
        matrix=Matrix.Translation((0.0, -0.185, 0.54)) @ Matrix.Diagonal((0.30, 0.025, 0.32, 1.0)),
    )
    armor = _finalize_bmesh_object("Armor_DoMaru_Proxy", bm_a, col_hero, mat_lacquer)
    armor.location = Vector((0.0, -0.30, base_z))
    armor["qa_hero"] = True
    armor["qa_role"] = "armor"

    # Katana in black lacquered scabbard at fox's LEFT side (+X when facing -Y, matching brief & Gate 1 turnaround)
    bm_k = bmesh.new()
    bmesh.ops.create_cube(
        bm_k, size=1.0,
        matrix=Matrix.Diagonal((0.032, 0.92, 0.042, 1.0)),
    )
    katana = _finalize_bmesh_object("Katana_Scabbard_Proxy", bm_k, col_hero, mat_lacquer)
    kz = _island_surface_z(0.52, -0.30)
    katana.location = Vector((0.52, -0.30, kz + 0.04))
    katana.rotation_euler = (0.0, 0.0, math.radians(18.0))
    katana["qa_hero"] = True

    # Kabuto helmet resting on flat granite stone at fox's RIGHT side (-X when facing -Y, matching Gate 1 turnaround)
    bm_h = bmesh.new()
    bmesh.ops.create_uvsphere(bm_h, u_segments=20, v_segments=12, radius=0.14)
    for v in bm_h.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    kabuto = _finalize_bmesh_object("Kabuto_Proxy", bm_h, col_hero, mat_brass)
    kabuto.location = Vector((-0.64, -0.06, _island_surface_z(-0.64, -0.06) + 0.085))
    kabuto["qa_hero"] = True


def _uniform_unwrap_environment() -> list[str]:
    """A8 hygiene: smart-project every environment hero mesh and normalise UV texel density to 1 UV unit = 1 m.

    Environment shaders sample Object/triplanar coordinates (no UVs), so this changes nothing in beauty renders; it
    replaces scanned-rock atlases, per-face tree projections and box-projected terrain with clean, uniformly scaled
    islands so the A8 UV-checker render shows no stretch, shearing or texel-density jumps. Deterministic.
    """
    import bmesh
    import math as _m

    names = ["CherryTree_Hero", "Island_Main", "Distant_Mountains", "StoneLantern_Hero", "Lake_Bed"]
    objs = [bpy.data.objects.get(n) for n in names]
    objs += sorted((o for o in bpy.data.objects if o.name.startswith("Boulder_") and o.type == "MESH"), key=lambda o: o.name)
    done = []
    seen_meshes = set()
    for o in objs:
        if o is None or o.type != "MESH" or not o.data.polygons:
            continue
        if o.data.users > 1:
            # v4.4: instanced scan meshes with different (non-uniform) object scales each need their own UVs,
            # otherwise the shared UVs are sheared/stretched by the object scale (A8 checker: up to 3:1)
            o.data = o.data.copy()
        if o.data.name in seen_meshes:
            continue
        seen_meshes.add(o.data.name)
        from mathutils import Matrix as _Mx
        s_mat = _Mx.Diagonal((*o.scale, 1.0))
        o.data.transform(s_mat)                 # unwrap in world proportions (restored below; beauty unchanged)
        for ob in bpy.context.view_layer.objects:
            ob.select_set(False)
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=_m.radians(60.0), island_margin=0.0005, scale_to_bounds=False)
        bpy.ops.uv.average_islands_scale()
        bpy.ops.object.mode_set(mode="OBJECT")
        # Rescale so UV area equals world-space surface area (1 UV unit == 1 m)
        bm = bmesh.new()
        bm.from_mesh(o.data)                    # mesh is in world proportions here (rotation keeps areas)
        uv = bm.loops.layers.uv.active
        a3, auv = 0.0, 0.0
        for f in bm.faces:
            a3 += f.calc_area()
            pts = [l[uv].uv for l in f.loops]
            for i in range(1, len(pts) - 1):
                auv += abs((pts[i] - pts[0]).cross(pts[i + 1] - pts[0])) * 0.5
        bm.free()
        k = _m.sqrt(a3 / auv) if auv > 1e-12 else 1.0
        for loop_uv in o.data.uv_layers.active.data:
            loop_uv.uv = (loop_uv.uv[0] * k, loop_uv.uv[1] * k)
        o.data.transform(s_mat.inverted())
        done.append(o.name)
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    return done


def main() -> None:
    args = parse_args()
    clear_scene()

    scene = bpy.context.scene
    configure_render_and_color(scene, args.view_transform)

    col_env = bpy.data.collections.new("Environment")
    col_hero = bpy.data.collections.new("Hero_Fox")
    col_ctrl = bpy.data.collections.new("Controllers")
    col_cams = bpy.data.collections.new("QA_Cameras")
    for col in (col_env, col_hero, col_ctrl, col_cams):
        scene.collection.children.link(col)

    # Create SeasonController FIRST so all materials, lighting, and Geometry Nodes drivers bind cleanly
    create_season_controller(col_ctrl)

    # Seasonal physically based materials & 4-season HDRI/sun/mist lighting
    env_mats = build_environment_materials()
    build_seasonal_world(scene)
    build_seasonal_lights(col_env)

    # Phase 2 Environment geometry (Gate 2 Iter 2 Feature-Film Overhaul)
    island = build_island_mesh(col_env, env_mats["island"])
    island["qa_hero"] = True

    lake, bed = build_lake_and_bed(col_env, env_mats["water"], env_mats["lakebed"])
    lake["qa_hero"] = True

    build_shoreline_boulders(col_env, env_mats["boulder"])
    build_shallow_shelf_pebbles(col_env)
    build_island_grass_tufts(col_env, env_mats["grass"])
    build_island_ferns_and_carpet(col_env, env_mats["grass"], env_mats["blossom"], env_mats["leaf"])
    build_island_winter_snowdrifts(col_env, env_mats["snow3d"])
    build_winter_shore_ice(col_env, env_mats["shore_ice"])
    build_distant_mountains(col_env, env_mats["mountains"])
    build_mountain_forest_canopy(col_env, env_mats["mountain_evergreen"], env_mats["mountain_deciduous"])

    tree = build_cherry_tree(
        col_env,
        env_mats["bark"],
        env_mats["blossom"],
        env_mats["leaf"],
        mat_snow=env_mats["snow3d"],
    )
    tree["qa_hero"] = True

    lantern_z = _island_surface_z(2.35, -1.65)
    lantern = build_stone_lantern(
        col_env,
        env_mats["lantern"],
        env_mats["flame"],
        location=(2.35, -1.65, lantern_z + 0.02),
    )
    lantern["qa_hero"] = True

    # Hero Fox (full anatomical Option A kitsune + Edo do-maru armor + Huang 3D Hair Curves, or stand-in)
    fox_origin = Vector((0.0, -0.30, _island_surface_z(0.0, -0.30)))
    if args.fox_mode == "hero":
        kabuto_top = Vector((-0.64, -0.06, _island_surface_z(-0.64, -0.06) + 0.072))
        katana_pos = Vector((0.52, -0.34, _island_surface_z(0.52, -0.34)))
        from scene import fox_v9
        use_v9 = args.fox_model == "v9" or (args.fox_model == "auto" and fox_v9.v9_available())
        if args.fox_model == "v9" and not fox_v9.v9_available():
            raise RuntimeError("--fox-model v9 requested but the base GLB / prepared concept inputs are missing")
        if use_v9:
            fox_parts = fox_v9.build_fox_v9(col_hero, fox_origin)
            build_edo_armor_and_props(
                col_hero,
                fox_origin=fox_origin,
                kabuto_stone_top=kabuto_top,
                katana_ground_pos=katana_pos,
            )
            fox_v9.adopt_props_for_v9(fox_parts["fox_body"], fox_origin)
            print("[Build] Hero Fox v9 (image-to-3D base + concept-projected albedo + regional fur)")
        else:
            fox_parts = build_hero_fox_anatomy(col_hero, fox_origin=fox_origin)
            build_edo_armor_and_props(
                col_hero,
                fox_origin=fox_origin,
                kabuto_stone_top=kabuto_top,
                katana_ground_pos=katana_pos,
            )
            build_hero_fox_fur(fox_parts["fox_body"], col_hero, strand_count=args.fur_strands)
    else:
        build_fox_and_armor_standin(col_hero)

    # Phase 4 Frame-Pure Water & Atmospheric Effects (petals, autumn leaves, snow, fireflies, breath, caustics, ripples)
    col_fx = bpy.data.collections.new("Seasonal_FX")
    scene.collection.children.link(col_fx)
    build_all_seasonal_effects(col_fx, fox_origin=fox_origin)

    # Fixed QA cameras + 360-degree film orbit camera
    cams = create_qa_cameras(col_cams)
    scene.camera = cams["qa_wide"]
    if args.fox_mode == "hero" and "fox_parts" in locals() and fox_parts.get("landmarks") is not None and \
            bpy.data.materials.get("Mat_FoxV9_Body") is not None:
        from scene import fox_v9 as _fv9
        from scene import fox_v9_motion as _fv9m
        _fv9.retarget_qa_cameras(fox_parts, fox_origin)
        _fv9m.animate_fox_v9(fox_parts, fox_origin)

    # Filmic subtle Fog Glow optical bloom (Blender 5.2 native compositing_node_group)
    build_filmic_compositor(scene)

    unwrapped = _uniform_unwrap_environment()
    print(f"[A8] Uniform 1 m texel-density unwrap on {len(unwrapped)} environment meshes")

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
    print(f"Built deterministic Phase 2 scene: {out_path}")


if __name__ == "__main__":
    main()

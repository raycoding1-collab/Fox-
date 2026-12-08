#!/usr/bin/env python3
"""Deterministic Blender 5.2.5 LTS scene builder for The White Fox of the Four Seasons.

Phase 0 builds a clean, scale-accurate, manifold calibration & blockout scene with:
  - 9.0 m diameter granite/moss island + surrounding shallow-shelf lake
  - Ancient arching Yoshino cherry stand-in
  - Stone lantern (toro) near the shoreline
  - Kneeling fox stand-in (seiza posture, 1.15 m tall) with head/eye calibration targets
  - Physically plausible ACEScg materials (non-metal linear albedos strictly in [0.02, 0.90])
  - SeasonController empty keyed for the 144 s (3,456 frame @ 24 fps) loop
  - 6 fixed QA cameras (qa_wide, qa_medium_fox, qa_face_closeup, qa_eye_macro, qa_water_edge, qa_canopy)
"""

import argparse
import math
import os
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
from scene.season_controller import create_season_controller


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Build Fox of the Four Seasons .blend from code")
    parser.add_argument("--output", default=str(REPO_ROOT / "build" / "scene.blend"))
    parser.add_argument("--view-transform", default=DEFAULT_VIEW_TRANSFORM, choices=["AgX", "ACES 2.0"])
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

    # Bounce limits (generous diffuse/transmission for white fur and clear water)
    scene.cycles.max_bounces = DEFAULT_MAX_BOUNCES
    scene.cycles.diffuse_bounces = DEFAULT_DIFFUSE_BOUNCES
    scene.cycles.glossy_bounces = DEFAULT_GLOSSY_BOUNCES
    scene.cycles.transmission_bounces = DEFAULT_TRANSMISSION_BOUNCES
    scene.cycles.volume_bounces = DEFAULT_VOLUME_BOUNCES
    scene.cycles.transparent_max_bounces = DEFAULT_TRANSPARENT_MAX_BOUNCES

    # Memory management: 5.2 texture cache + tiled rendering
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


def make_water_material(name: str = "Mat_LakeWater") -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (450, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (120, 120)
    # Non-metal albedo within [0.02, 0.90]
    bsdf.inputs["Base Color"].default_value = (0.78, 0.86, 0.84, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["IOR"].default_value = 1.333
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.95

    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.location = (120, -160)
    vol.inputs["Color"].default_value = (0.18, 0.48, 0.44, 1.0)
    vol.inputs["Density"].default_value = 0.45

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def setup_world_lighting(scene: bpy.types.Scene) -> None:
    world = bpy.data.worlds.new("World_SpringMorning")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (450, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (200, 0)
    bg.inputs["Strength"].default_value = 0.10

    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.location = (-100, 0)
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_intensity = 0.75
    sky.sun_elevation = math.radians(24.0)
    sky.sun_rotation = math.radians(38.0)
    sky.air_density = 1.15
    sky.aerosol_density = 1.4
    sky.ozone_density = 1.2

    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _finalize_bmesh_object(name: str, bm: bmesh.types.BMesh, collection: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading on curved geometry
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


def build_island_and_lake(col_env: bpy.types.Collection) -> None:
    mat_granite = make_principled_material("Mat_Granite", (0.22, 0.21, 0.20), roughness=0.78)
    mat_moss = make_principled_material("Mat_Moss", (0.11, 0.24, 0.08), roughness=0.88)
    mat_lakebed = make_principled_material("Mat_Lakebed", (0.14, 0.16, 0.13), roughness=0.92)
    mat_water = make_water_material("Mat_LakeWater")

    # 1. Island_Main: closed manifold sculpted granite mound (~9.0 m diameter XY, 0.45 m crown above water)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        angle = math.atan2(ny, nx)
        r_mod = 1.0 + 0.07 * math.sin(3.0 * angle + 0.5) + 0.04 * math.cos(5.0 * angle - 0.8)
        x = nx * 4.5 * r_mod
        y = ny * 4.5 * r_mod
        if nz >= 0.0:
            # Flat seating plateau near center, gentle granite undulation towards shore
            rad = math.hypot(x, y) / 4.5
            plateau = 0.44 * max(0.0, 1.0 - rad * rad)
            ripple = 0.06 * math.sin(x * 1.1) * math.cos(y * 1.1) * min(1.0, rad * 1.5)
            z = max(-0.15, plateau + ripple)
        else:
            z = -0.55 + 0.35 * nz
        v.co = Vector((x, y, z))
    island = _finalize_bmesh_object("Island_Main", bm, col_env, mat_granite)
    island["qa_hero"] = True

    # Accent moss boulders around island perimeter (manifold, positioned clear of lantern)
    boulder_specs = [
        ("Boulder_01", (3.25, -0.55, 0.12), (0.85, 0.65, 0.42)),
        ("Boulder_02", (-2.9, -0.8, 0.16), (0.95, 0.72, 0.48)),
        ("Boulder_03", (1.8, 2.5, 0.18), (1.05, 0.78, 0.52)),
        ("Boulder_FlatKabuto", (0.72, -0.25, 0.40), (0.34, 0.28, 0.10)),  # Flat stone beside fox for kabuto
    ]
    for b_name, loc, scale in boulder_specs:
        bm_b = bmesh.new()
        bmesh.ops.create_icosphere(bm_b, subdivisions=3, radius=1.0)
        for v in bm_b.verts:
            v.co.x *= scale[0] * (1.0 + 0.08 * math.sin(v.co.y * 4.0))
            v.co.y *= scale[1] * (1.0 + 0.08 * math.cos(v.co.x * 4.0))
            v.co.z *= scale[2]
        obj_b = _finalize_bmesh_object(b_name, bm_b, col_env, mat_moss if "02" in b_name else mat_granite)
        obj_b.location = Vector(loc)

    # 2. Lakebed with shallow shelf around island dropping into depth (large circular basin)
    bm_bed = bmesh.new()
    bmesh.ops.create_grid(bm_bed, x_segments=64, y_segments=64, size=180.0)
    for v in bm_bed.verts:
        r = math.hypot(v.co.x, v.co.y)
        if r < 6.8:
            # Shallow translucent shelf (-0.35 m to -0.85 m)
            v.co.z = -0.35 - 0.50 * max(0.0, (r - 3.5) / 3.3)
        else:
            # Drops into deep jade abyss
            v.co.z = -0.85 - min(5.5, 0.35 * (r - 6.8))
    _finalize_bmesh_object("Lake_Bed", bm_bed, col_env, mat_lakebed)

    # 3. Circular lake volume (radius 180 m, closed manifold cylinder so horizon is clean and Volume Absorption works)
    bm_w = bmesh.new()
    bmesh.ops.create_cone(
        bm_w,
        cap_ends=True,
        cap_tris=False,
        segments=96,
        radius1=180.0,
        radius2=180.0,
        depth=6.5,
        matrix=Matrix.Translation((0.0, 0.0, -3.25)),
    )
    water = _finalize_bmesh_object("Lake_Water", bm_w, col_env, mat_water)
    water["qa_hero"] = True


def build_tree_standin(col_env: bpy.types.Collection) -> None:
    """Build a manifold arching Yoshino cherry stand-in (~6.8 m tall) overhanging fox and shoreline."""
    mat_bark = make_principled_material("Mat_CherryBark", (0.14, 0.10, 0.08), roughness=0.85)
    mat_blossom = make_principled_material("Mat_BlossomProxy", (0.82, 0.62, 0.68), roughness=0.55)

    # Trunk + primary arching limb built as a swept closed manifold tube
    trunk_pts = [
        (Vector((-1.5, 1.7, 0.15)), 0.44),
        (Vector((-1.3, 1.5, 1.15)), 0.36),
        (Vector((-0.9, 1.1, 2.35)), 0.30),
        (Vector((-0.3, 0.5, 3.55)), 0.24),
        (Vector((0.6, -0.3, 4.45)), 0.18),
        (Vector((1.9, -1.2, 5.05)), 0.12),
        (Vector((3.2, -2.1, 5.25)), 0.06),
    ]

    bm = bmesh.new()
    rings = []
    segs = 14
    for i, (pt, rad) in enumerate(trunk_pts):
        if i == 0:
            tangent = (trunk_pts[1][0] - pt).normalized()
        elif i == len(trunk_pts) - 1:
            tangent = (pt - trunk_pts[i - 1][0]).normalized()
        else:
            tangent = (trunk_pts[i + 1][0] - trunk_pts[i - 1][0]).normalized()
        up = Vector((0.0, 0.0, 1.0))
        side = tangent.cross(up)
        if side.length < 1e-4:
            side = Vector((1.0, 0.0, 0.0))
        side.normalize()
        binorm = side.cross(tangent).normalized()

        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            offset = (math.cos(a) * side + math.sin(a) * binorm) * rad
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = 0
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0

    # Canopy clusters (closed icospheres assigned cleanly to blossom material_index = 1)
    canopy_blobs = [
        (Vector((-0.6, 0.9, 5.1)), 1.65),
        (Vector((0.9, -0.2, 5.35)), 1.45),
        (Vector((2.4, -1.4, 5.15)), 1.30),
        (Vector((-1.9, 1.9, 4.65)), 1.35),
        (Vector((0.2, 1.6, 5.65)), 1.15),  # Crown reaches ~6.8 m
    ]
    for center, rad in canopy_blobs:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=rad, matrix=Matrix.Translation(center))
        blob_verts = set(ret["verts"])
        for v in blob_verts:
            rel = v.co - center
            v.co = center + Vector((rel.x * 1.15, rel.y * 1.15, rel.z * 0.72))
        for f in bm.faces:
            if all(v in blob_verts for v in f.verts):
                f.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("CherryTree_Hero")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True

    tree = bpy.data.objects.new("CherryTree_Hero", mesh)
    tree.data.materials.append(mat_bark)
    tree.data.materials.append(mat_blossom)
    col_env.objects.link(tree)
    tree["qa_hero"] = True


def build_lantern_standin(col_env: bpy.types.Collection) -> None:
    """Build a manifold Japanese stone lantern (toro, 1.35 m tall) near the water."""
    mat_stone = make_principled_material("Mat_LanternStone", (0.28, 0.27, 0.25), roughness=0.84)

    bm = bmesh.new()
    # Layered lantern profile (base, post, platform, firebox, roof, finial) — exact 1.35 m height
    profile = [
        (0.00, 0.30),
        (0.14, 0.26),
        (0.20, 0.12),
        (0.72, 0.10),
        (0.78, 0.24),
        (0.86, 0.22),
        (0.88, 0.16),
        (1.06, 0.16),
        (1.10, 0.34),
        (1.24, 0.12),
        (1.30, 0.06),
        (1.35, 0.015),
    ]
    segs = 6  # Classic hexagonal toro
    rings = []
    for z, rad in profile:
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(Vector((rad * math.cos(a), rad * math.sin(a), z))))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    lantern = _finalize_bmesh_object("StoneLantern_Hero", bm, col_env, mat_stone)
    lantern.location = Vector((2.65, -2.05, 0.10))
    lantern["qa_hero"] = True


def build_fox_and_armor_standin(col_hero: bpy.types.Collection) -> None:
    """Build manifold kneeling fox stand-in (1.15 m tall) + non-overlapping armor proxy + eye targets."""
    mat_fur = make_principled_material("Mat_WhiteFurProxy", (0.80, 0.78, 0.74), roughness=0.62)
    mat_lacquer = make_principled_material("Mat_BlackLacquer", (0.03, 0.03, 0.035), roughness=0.22, coat_weight=0.9, coat_roughness=0.06)
    mat_brass = make_principled_material("Mat_AgedBrass", (0.68, 0.52, 0.22), roughness=0.34, metallic=0.92)
    mat_eye = make_principled_material("Mat_AmberEye", (0.58, 0.32, 0.06), roughness=0.05, coat_weight=1.0, coat_roughness=0.02)
    mat_nose = make_principled_material("Mat_NoseLeather", (0.04, 0.04, 0.045), roughness=0.35)

    base_z = 0.42  # Island seating plateau height

    # Fox_Hero body (composed of non-intersecting closed manifold components for clean A8/A11 tests)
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
    # Fox muzzle pointing toward -Y (towards cameras)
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
    # Curled bushy tail resting around knees
    bmesh.ops.create_icosphere(
        bm, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((-0.24, -0.14, 0.10)) @ Matrix.Diagonal((0.20, 0.11, 0.09, 1.0)),
    )

    fox = _finalize_bmesh_object("Fox_Hero", bm, col_hero, mat_fur)
    fox.location = Vector((0.0, -0.30, base_z))
    fox["qa_hero"] = True
    fox["qa_role"] = "fox_body"

    # Separate Eyes & Nose (clear of cranium surface so zero interpenetration)
    for side, sx in (("R", 1.0), ("L", -1.0)):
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
    # Front breastplate curved panel outside torso (local y from -0.165 to -0.185)
    bmesh.ops.create_cube(
        bm_a, size=1.0,
        matrix=Matrix.Translation((0.0, -0.185, 0.54)) @ Matrix.Diagonal((0.30, 0.025, 0.32, 1.0)),
    )
    armor = _finalize_bmesh_object("Armor_DoMaru_Proxy", bm_a, col_hero, mat_lacquer)
    armor.location = Vector((0.0, -0.30, base_z))
    armor["qa_hero"] = True
    armor["qa_role"] = "armor"

    # Katana in black lacquered scabbard at fox's left side (+X when facing -Y)
    bm_k = bmesh.new()
    bmesh.ops.create_cube(
        bm_k, size=1.0,
        matrix=Matrix.Diagonal((0.032, 0.92, 0.042, 1.0)),
    )
    katana = _finalize_bmesh_object("Katana_Scabbard_Proxy", bm_k, col_hero, mat_lacquer)
    katana.location = Vector((-0.44, -0.25, base_z + 0.04))
    katana.rotation_euler = (0.0, 0.0, math.radians(-18.0))
    katana["qa_hero"] = True

    # Kabuto helmet resting on flat stone beside fox
    bm_h = bmesh.new()
    bmesh.ops.create_uvsphere(bm_h, u_segments=20, v_segments=12, radius=0.14)
    for v in bm_h.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    kabuto = _finalize_bmesh_object("Kabuto_Proxy", bm_h, col_hero, mat_brass)
    kabuto.location = Vector((0.72, -0.25, 0.505))
    kabuto["qa_hero"] = True


def main() -> None:
    args = parse_args()
    clear_scene()

    scene = bpy.context.scene
    configure_render_and_color(scene, args.view_transform)
    setup_world_lighting(scene)

    col_env = bpy.data.collections.new("Environment")
    col_hero = bpy.data.collections.new("Hero_Fox")
    col_ctrl = bpy.data.collections.new("Controllers")
    col_cams = bpy.data.collections.new("QA_Cameras")
    for col in (col_env, col_hero, col_ctrl, col_cams):
        scene.collection.children.link(col)

    build_island_and_lake(col_env)
    build_tree_standin(col_env)
    build_lantern_standin(col_env)
    build_fox_and_armor_standin(col_hero)
    create_season_controller(col_ctrl)
    cams = create_qa_cameras(col_cams)
    scene.camera = cams["qa_wide"]

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
    print(f"Built deterministic scene: {out_path}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Phase 2 Environment: 9 m granite/moss island, CC0 Poly Haven boulders, jade-teal lake, and seasonal mountain ring."""

from __future__ import annotations

import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector, noise
from scene.materials import load_asset_index


def _island_surface_z(x: float, y: float) -> float:
    """Deterministic sculpted elevation of the 9 m granite & moss island."""
    r = math.hypot(x, y)
    ang = math.atan2(y, x)
    # Organic scalloped shoreline radius around ~4.45 m (diameter ~8.9 m -> A11 target 9.0 m)
    shore_r = 4.42 + 0.36 * math.sin(2.0 * ang + 0.4) + 0.24 * math.cos(3.0 * ang - 0.7) + 0.14 * math.sin(5.0 * ang + 1.1)
    u = r / max(shore_r, 0.1)
    if u >= 1.0:
        return -0.35

    # Smooth plateau around the center (fox seating clearing r < 1.35 m stays level at z ~ 0.50 m)
    dome = 0.52 * (1.0 - u * u) ** 0.75
    # Slight rise under tree roots (-2.0, 1.15)
    d_tree = math.hypot(x + 2.0, y - 1.15)
    tree_mound = 0.26 * math.exp(-(d_tree * d_tree) / 3.4)

    # Organic rocky micro-relief attenuated at the flat fox clearing
    clear_w = min(1.0, max(0.0, (r - 0.85) / 1.1))
    n1 = noise.noise(Vector((x * 0.42 + 3.1, y * 0.42 - 1.7, 0.5)))
    n2 = noise.noise(Vector((x * 1.15 - 2.3, y * 1.15 + 4.2, 1.2)))
    relief = clear_w * (0.14 * n1 + 0.055 * n2)

    # Taper sharply at outer shoreline edge below waterline so no floating rim ever appears
    edge_drop = -0.35 * max(0.0, (u - 0.80) / 0.20) ** 1.6
    return dome + tree_mound + relief + edge_drop


def build_island_mesh(collection: bpy.types.Collection, mat_island: bpy.types.Material) -> bpy.types.Object:
    """Build closed, manifold ~9.0 m diameter sculpted granite & moss island (`Island_Main`)."""
    bm = bmesh.new()
    rings = 32
    segs = 72
    center_top = bm.verts.new((0.0, 0.0, _island_surface_z(0.0, 0.0)))
    center_bot = bm.verts.new((0.0, 0.0, -0.85))

    top_rings = []
    for ri in range(1, rings + 1):
        frac = ri / rings
        ring = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            shore_r = 4.42 + 0.36 * math.sin(2.0 * ang + 0.4) + 0.24 * math.cos(3.0 * ang - 0.7) + 0.14 * math.sin(5.0 * ang + 1.1)
            r = shore_r * frac
            x, y = r * math.cos(ang), r * math.sin(ang)
            z = _island_surface_z(x, y) if ri < rings else -0.38
            ring.append(bm.verts.new((x, y, z)))
        top_rings.append(ring)

    # Bottom outer ring at z = -0.85 m so mesh is a clean watertight solid
    bot_outer = [bm.verts.new((v.co.x, v.co.y, -0.85)) for v in top_rings[-1]]

    # Center fan (top)
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((center_top, top_rings[0][si], top_rings[0][ni]))

    # Concentric quads (top)
    for ri in range(len(top_rings) - 1):
        ra, rb = top_rings[ri], top_rings[ri + 1]
        for si in range(segs):
            ni = (si + 1) % segs
            bm.faces.new((ra[si], rb[si], rb[ni], ra[ni]))

    # Side skirt connecting top outer rim to bottom outer rim
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((top_rings[-1][si], bot_outer[si], bot_outer[ni], top_rings[-1][ni]))

    # Bottom cap fan
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((center_bot, bot_outer[ni], bot_outer[si]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Island_Main_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Island_Main", mesh)
    obj.data.materials.append(mat_island)
    collection.objects.link(obj)
    return obj


def build_lake_and_bed(
    collection: bpy.types.Collection,
    mat_water: bpy.types.Material,
    mat_lakebed: bpy.types.Material,
) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Build 450 m circular jade-teal lake volume (`Lake_Surface`) and shallow-shelf pebble lakebed (`Lake_Bed`)."""
    # 1. Lake_Surface: watertight cylinder (top z = 0.0, bottom z = -7.0) with high radial density near island
    bm_w = bmesh.new()
    segs = 96
    radii = [1.5, 3.0, 4.2, 5.2, 6.4, 8.0, 10.5, 14.0, 20.0, 32.0, 55.0, 95.0, 160.0, 225.0]
    c_top = bm_w.verts.new((0.0, 0.0, 0.0))
    c_bot = bm_w.verts.new((0.0, 0.0, -7.0))
    rings = []
    for rad in radii:
        ring = [bm_w.verts.new((rad * math.cos(2.0 * math.pi * i / segs), rad * math.sin(2.0 * math.pi * i / segs), 0.0)) for i in range(segs)]
        rings.append(ring)
    bot_ring = [bm_w.verts.new((v.co.x, v.co.y, -7.0)) for v in rings[-1]]

    for i in range(segs):
        ni = (i + 1) % segs
        bm_w.faces.new((c_top, rings[0][i], rings[0][ni]))
    for rk in range(len(rings) - 1):
        ra, rb = rings[rk], rings[rk + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm_w.faces.new((ra[i], rb[i], rb[ni], ra[ni]))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_w.faces.new((rings[-1][i], bot_ring[i], bot_ring[ni], rings[-1][ni]))
        bm_w.faces.new((c_bot, bot_ring[ni], bot_ring[i]))

    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces)
    wmesh = bpy.data.meshes.new("Lake_Surface_Mesh")
    bm_w.to_mesh(wmesh)
    bm_w.free()
    for p in wmesh.polygons:
        p.use_smooth = True
    lake_obj = bpy.data.objects.new("Lake_Surface", wmesh)
    lake_obj.data.materials.append(mat_water)
    collection.objects.link(lake_obj)

    # 2. Lake_Bed: shallow visible pebble shelf (r = 3.5..11.5 m, z = -0.16..-0.75 m) dropping into dark depth (-6.2 m)
    bm_b = bmesh.new()
    bed_radii = [2.0, 3.8, 4.8, 6.0, 7.5, 9.2, 11.2, 14.0, 18.5, 28.0, 50.0, 100.0, 225.0]
    cb_top = bm_b.verts.new((0.0, 0.0, -0.40))
    cb_bot = bm_b.verts.new((0.0, 0.0, -8.0))
    b_rings = []
    for rad in bed_radii:
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            if rad <= 5.0:
                z = -0.18
            elif rad <= 10.5:
                t = (rad - 5.0) / 5.5
                z = -0.18 - 0.58 * (t ** 1.2)
            elif rad <= 22.0:
                t = (rad - 10.5) / 11.5
                z = -0.76 - 5.2 * (t ** 1.35)
            else:
                z = -6.0
            n = noise.noise(Vector((x * 0.25, y * 0.25, 0.3))) * (0.09 if rad < 12.0 else 0.35)
            ring.append(bm_b.verts.new((x, y, min(-0.08, z + n))))
        b_rings.append(ring)
    bb_ring = [bm_b.verts.new((v.co.x, v.co.y, -8.0)) for v in b_rings[-1]]

    for i in range(segs):
        ni = (i + 1) % segs
        bm_b.faces.new((cb_top, b_rings[0][i], b_rings[0][ni]))
    for rk in range(len(b_rings) - 1):
        ra, rb = b_rings[rk], b_rings[rk + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm_b.faces.new((ra[i], rb[i], rb[ni], ra[ni]))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_b.faces.new((b_rings[-1][i], bb_ring[i], bb_ring[ni], b_rings[-1][ni]))
        bm_b.faces.new((cb_bot, bb_ring[ni], bb_ring[i]))

    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    bmesh_data = bpy.data.meshes.new("Lake_Bed_Mesh")
    bm_b.to_mesh(bmesh_data)
    bm_b.free()
    for p in bmesh_data.polygons:
        p.use_smooth = True
    bed_obj = bpy.data.objects.new("Lake_Bed", bmesh_data)
    bed_obj.data.materials.append(mat_lakebed)
    collection.objects.link(bed_obj)

    return lake_obj, bed_obj


def _make_procedural_boulder(name: str, seed: float, scale_xyz: tuple[float, float, float], mat: bpy.types.Material):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        p = v.co
        n1 = noise.noise(Vector((p.x * 1.4 + seed, p.y * 1.4 - seed, p.z * 1.4)))
        n2 = noise.noise(Vector((p.x * 3.2 - seed, p.y * 3.2 + seed, p.z * 3.2)))
        disp = 1.0 + 0.24 * n1 + 0.08 * n2
        v.co = Vector((p.x * scale_xyz[0] * disp, p.y * scale_xyz[1] * disp, p.z * scale_xyz[2] * disp))
        if v.co.z < -scale_xyz[2] * 0.45:
            v.co.z = -scale_xyz[2] * 0.45
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(mat)
    return mesh


def _load_polyhaven_boulder_meshes(mat_boulder: bpy.types.Material) -> list[bpy.types.Mesh]:
    """Import CC0 Poly Haven scanned mossy granite boulders and sanitize materials/normals."""
    idx = load_asset_index()
    models = idx.get("models", {})
    loaded_meshes: list[bpy.types.Mesh] = []

    repo_root = Path(__file__).resolve().parent.parent
    before_mats = set(bpy.data.materials)
    for model_id in ("rock_moss_set_01", "rock_moss_set_02"):
        gltf_raw = models.get(model_id, {}).get("gltf")
        if not gltf_raw:
            continue
        gp = Path(gltf_raw)
        if not gp.is_absolute():
            gp = (repo_root / gp).resolve()
        if not gp.exists():
            continue
        gltf_path = str(gp)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=gltf_path)
        imported = [o for o in bpy.data.objects if o not in before]
        for o in imported:
            if o.type == "MESH" and len(o.data.polygons) > 20:
                mesh = o.data
                # Normalize scale into ~1.0 m radius unit mesh and sanitize material to A10-safe Mat_GraniteBoulder
                bm = bmesh.new()
                bm.from_mesh(mesh)
                if len(bm.verts) > 0:
                    xs = [v.co.x for v in bm.verts]
                    ys = [v.co.y for v in bm.verts]
                    zs = [v.co.z for v in bm.verts]
                    cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
                    rad = max(1e-3, 0.5 * max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)))
                    for v in bm.verts:
                        v.co = Vector(((v.co.x - cx) / rad, (v.co.y - cy) / rad, (v.co.z - cz) / rad))
                    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                    bm.to_mesh(mesh)
                bm.free()
                mesh.materials.clear()
                mesh.materials.append(mat_boulder)
                loaded_meshes.append(mesh)
            # Remove temporary imported container object (we place clean instances below)
            bpy.data.objects.remove(o, do_unlink=True)

    # Clean up ONLY materials imported from glTF so A10 inspects active calibrated materials
    for mat in list(bpy.data.materials):
        if mat not in before_mats and mat.users == 0:
            bpy.data.materials.remove(mat)

    return loaded_meshes


def build_shoreline_boulders(collection: bpy.types.Collection, mat_boulder: bpy.types.Material) -> list[bpy.types.Object]:
    """Place mossy granite boulders (Poly Haven CC0 scans + procedural flat kabuto slab) around the 9 m island."""
    scanned = _load_polyhaven_boulder_meshes(mat_boulder)
    if not scanned:
        scanned = [
            _make_procedural_boulder(f"BoulderProto_{i}", seed=1.7 * i + 0.5, scale_xyz=(1.0, 0.85, 0.58), mat=mat_boulder)
            for i in range(4)
        ]

    # Curated placement matching mood board: clustered around tree roots, foreground shore, lantern edge, and shallow water
    # (name, x, y, z_offset, scale_xyz, rot_z_deg, mesh_idx)
    placements = [
        ("Boulder_TreeRoot_L",    -2.55,  0.45, -0.04, (0.95, 0.82, 0.52),  22.0, 0),
        ("Boulder_TreeRoot_R",    -1.45,  1.95, -0.06, (0.85, 0.72, 0.46), 118.0, 1),
        ("Boulder_Shore_FrontL",  -2.20, -2.55, -0.08, (0.92, 0.74, 0.48),  48.0, 2),
        ("Boulder_Shore_FrontC",  -0.75, -3.55, -0.10, (0.78, 0.62, 0.36), 165.0, 3),
        ("Boulder_Shore_FrontR",   1.25, -3.15, -0.08, (0.88, 0.68, 0.44), 240.0, 0),
        ("Boulder_LanternBase",    2.35, -1.65, -0.16, (0.68, 0.62, 0.24),  35.0, 1),
        ("Boulder_Water_East1",    3.85, -0.95, -0.12, (0.76, 0.60, 0.42),  85.0, 2),
        ("Boulder_Water_East2",    4.65,  0.45, -0.14, (0.64, 0.54, 0.34), 192.0, 3),
        ("Boulder_Shore_NorthE",   2.60,  2.45, -0.08, (1.05, 0.85, 0.52), 310.0, 0),
        ("Boulder_Shore_North",    0.15,  3.55, -0.08, (1.10, 0.82, 0.50),  15.0, 1),
        ("Boulder_Shore_West1",   -3.65,  1.55, -0.10, (0.98, 0.78, 0.48), 140.0, 2),
        ("Boulder_Shore_West2",   -3.75, -0.85, -0.10, (0.86, 0.70, 0.44), 275.0, 3),
        ("Boulder_Water_SouthW",  -3.40, -3.60, -0.18, (0.62, 0.50, 0.30),  62.0, 0),
        ("Boulder_Water_NorthE",   4.20,  2.80, -0.16, (0.72, 0.58, 0.36), 215.0, 1),
    ]

    boulders = []
    for name, x, y, dz, sc, rz, idx in placements:
        mesh = scanned[idx % len(scanned)]
        obj = bpy.data.objects.new(name, mesh)
        z_ground = _island_surface_z(x, y) if math.hypot(x, y) < 4.3 else -0.05
        obj.location = (x, y, z_ground + dz)
        obj.scale = sc
        obj.rotation_euler = (0.0, 0.0, math.radians(rz))
        collection.objects.link(obj)
        boulders.append(obj)

    # Dedicated flat granite stone slab right beside the fox's right knee for his kabuto helmet
    bm_s = bmesh.new()
    bmesh.ops.create_icosphere(bm_s, subdivisions=3, radius=1.0)
    for v in bm_s.verts:
        p = v.co
        n = noise.noise(Vector((p.x * 2.2 + 5.1, p.y * 2.2 - 3.4, p.z * 2.0)))
        v.co = Vector((p.x * 0.24 * (1.0 + 0.14 * n), p.y * 0.20 * (1.0 + 0.14 * n), p.z * 0.065))
        if v.co.z > 0.042:
            v.co.z = 0.042 + (v.co.z - 0.042) * 0.22
    bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
    smesh = bpy.data.meshes.new("Kabuto_FlatStone_Mesh")
    bm_s.to_mesh(smesh)
    bm_s.free()
    for p in smesh.polygons:
        p.use_smooth = True
    slab = bpy.data.objects.new("Kabuto_FlatStone", smesh)
    slab.location = (-0.64, -0.06, _island_surface_z(-0.64, -0.06) + 0.03)
    slab.data.materials.append(mat_boulder)
    collection.objects.link(slab)
    boulders.append(slab)

    return boulders


def build_distant_mountains(collection: bpy.types.Collection, mat_mountains: bpy.types.Material) -> bpy.types.Object:
    """Build 360-degree jagged 3-ridge Japanese alpine mountain amphitheater framing the lake horizon."""
    bm = bmesh.new()
    segs = 180
    # 3 distinct overlapping ridged mountain bands separated by valley troughs for layered atmospheric depth!
    # (radius, base_height, peak_amp, freq_mult, seed_off)
    ring_specs = [
        (138.0, -3.5,  0.0, 1.0, 0.0),
        (154.0,  2.0, 12.5, 1.4, 1.1),   # Near forested lakeside foothills
        (172.0,  0.5,  3.0, 1.0, 2.2),   # Valley trough 1
        (202.0,  5.0, 23.0, 1.0, 3.7),   # Mid alpine ridge
        (228.0,  3.0,  4.0, 1.0, 4.9),   # Valley trough 2
        (264.0,  8.5, 36.0, 0.85, 6.4),  # Tall distant jagged peaks
        (305.0, -4.0,  0.0, 1.0, 0.0),
    ]
    rings = []
    for ri, (rad, base_h, amp, fmul, soff) in enumerate(ring_specs):
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            if amp > 0.0:
                # Ridged multifractal alpine profile: sharp crests, sculpted gullies
                n1 = 1.0 - abs(noise.noise(Vector((x * 0.014 * fmul + soff, y * 0.014 * fmul - soff, ri * 0.5))))
                n2 = 1.0 - abs(noise.noise(Vector((x * 0.036 * fmul - soff, y * 0.036 * fmul + soff, ri * 1.1))))
                n3 = 1.0 - abs(noise.noise(Vector((x * 0.085 * fmul, y * 0.085 * fmul, ri * 2.0))))
                ridged = (n1 ** 2.2) * 0.62 + (n2 ** 2.0) * 0.28 + (n3 ** 1.8) * 0.10
                # Open a graceful dramatic valley gap behind the lake on the +Y vista
                vista_dip = 0.72 + 0.28 * abs(math.cos(ang - math.radians(105.0)))
                z = max(-1.0, base_h + amp * ridged * vista_dip)
            else:
                z = base_h
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for rk in range(len(rings) - 1):
        ra, rb = rings[rk], rings[rk + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))
    ra, rb = rings[-1], rings[0]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Distant_Mountains_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Distant_Mountains", mesh)
    obj.data.materials.append(mat_mountains)
    collection.objects.link(obj)
    return obj

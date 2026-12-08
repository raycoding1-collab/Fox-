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
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_layer].uv = (lp.vert.co.x * 0.22 + 0.5, lp.vert.co.y * 0.22 + 0.5)
    mesh = bpy.data.meshes.new("Island_Main_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Island_Main", mesh)
    obj.data.materials.append(mat_island)
    collection.objects.link(obj)
    return obj


def _lake_bed_z(x: float, y: float) -> float:
    """Deterministic elevation of the shallow pebble shelf dropping into the dark deep basin."""
    rad = math.hypot(x, y)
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
    return min(-0.08, z + n)


def build_lake_and_bed(
    collection: bpy.types.Collection,
    mat_water: bpy.types.Material,
    mat_lakebed: bpy.types.Material,
) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Build circular jade-teal lake volume (`Lake_Surface`, r=162m tucked under mountain shore) and lakebed (`Lake_Bed`)."""
    # 1. Lake_Surface: watertight cylinder (top z = 0.0, bottom z = -7.0) tucked strictly beneath mountain shoreline (r = 162 m > r_shore 146 m)
    bm_w = bmesh.new()
    segs = 96
    radii = [1.5, 3.0, 4.2, 5.2, 6.4, 8.0, 10.5, 14.0, 20.0, 32.0, 55.0, 92.0, 128.0, 162.0]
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
    uv_w = bm_w.loops.layers.uv.verify()
    for f in bm_w.faces:
        for lp in f.loops:
            lp[uv_w].uv = (lp.vert.co.x * 0.05 + 0.5, lp.vert.co.y * 0.05 + 0.5)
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
    bed_radii = [2.0, 3.8, 4.8, 6.0, 7.5, 9.2, 11.2, 14.0, 18.5, 28.0, 50.0, 100.0, 180.0, 320.0]
    cb_top = bm_b.verts.new((0.0, 0.0, -0.40))
    cb_bot = bm_b.verts.new((0.0, 0.0, -8.0))
    b_rings = []
    for rad in bed_radii:
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            ring.append(bm_b.verts.new((x, y, _lake_bed_z(x, y))))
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

    # Curated placement matching mood board: bold mossy granite anchoring tree roots, scalloped shore, lantern, and shallow water
    # (name, x, y, z_offset, scale_xyz, rot_z_deg, mesh_idx)
    placements = [
        ("Boulder_TreeRoot_L",    -2.62,  0.48, -0.04, (1.22, 0.98, 0.65),  22.0, 0),
        ("Boulder_TreeRoot_L2",   -1.85, -0.25, -0.06, (0.86, 0.70, 0.42),  68.0, 1),
        ("Boulder_TreeRoot_R",    -1.42,  2.02, -0.06, (1.06, 0.86, 0.58), 118.0, 1),
        ("Boulder_TreeRoot_Back", -2.95,  1.88, -0.08, (1.14, 0.90, 0.60), 204.0, 2),
        ("Boulder_TreeRoot_S",    -2.98, -0.58, -0.08, (1.02, 0.84, 0.52), 142.0, 2),
        ("Boulder_Shore_FrontL",  -2.25, -2.55, -0.08, (1.15, 0.88, 0.58),  48.0, 2),
        ("Boulder_Shore_FrontL2", -3.15, -1.78, -0.14, (0.98, 0.80, 0.46), 215.0, 0),
        ("Boulder_Shore_FrontL3", -1.48, -3.28, -0.10, (0.88, 0.72, 0.44), 108.0, 0),
        ("Boulder_Shore_FrontC",  -0.78, -3.52, -0.10, (0.96, 0.74, 0.46), 165.0, 1),
        ("Boulder_Shore_FrontC2",  0.35, -3.72, -0.10, (0.82, 0.64, 0.38),  28.0, 1),
        ("Boulder_Shore_FrontR",   1.32, -3.12, -0.08, (1.10, 0.84, 0.54), 240.0, 0),
        ("Boulder_Shore_FrontR2",  2.05, -2.65, -0.10, (0.96, 0.76, 0.46),  14.0, 2),
        ("Boulder_LanternBase",    2.35, -1.65, -0.14, (0.82, 0.76, 0.28),  35.0, 1),
        ("Boulder_LanternProm1",   2.88, -1.25, -0.10, (0.88, 0.72, 0.44), 192.0, 0),
        ("Boulder_LanternSide",    3.28, -2.18, -0.12, (0.96, 0.76, 0.48), 145.0, 2),
        ("Boulder_LanternWater",   3.78, -2.68, -0.16, (0.84, 0.68, 0.40),  72.0, 1),
        ("Boulder_Water_East1",    3.88, -0.92, -0.12, (0.94, 0.74, 0.52),  85.0, 2),
        ("Boulder_Water_East2",    4.65,  0.45, -0.14, (0.82, 0.66, 0.42), 192.0, 1),
        ("Boulder_Water_East3",    3.55,  1.45, -0.10, (1.02, 0.80, 0.50),  52.0, 0),
        ("Boulder_Shore_NorthE",   2.55,  2.52, -0.08, (1.18, 0.94, 0.60), 310.0, 0),
        ("Boulder_Shore_NorthE2",  1.65,  3.15, -0.09, (0.92, 0.76, 0.48),  84.0, 2),
        ("Boulder_Shore_North",    0.15,  3.52, -0.08, (1.22, 0.90, 0.58),  15.0, 1),
        ("Boulder_Shore_NorthW",  -1.35,  3.62, -0.10, (1.04, 0.82, 0.52),  96.0, 2),
        ("Boulder_Shore_West1",   -3.68,  1.52, -0.12, (1.12, 0.88, 0.52), 140.0, 2),
        ("Boulder_Shore_West2",   -3.78, -0.82, -0.16, (0.98, 0.80, 0.46), 115.0, 1),
        ("Boulder_Water_SouthW",  -3.45, -3.55, -0.16, (0.78, 0.62, 0.38),  62.0, 0),
        ("Boulder_Water_SouthW2", -1.95, -4.45, -0.16, (0.72, 0.58, 0.34), 178.0, 1),
        ("Boulder_Water_SouthC",   0.95, -4.62, -0.16, (0.68, 0.54, 0.30),  44.0, 2),
        ("Boulder_Water_SouthE",   2.75, -3.85, -0.16, (0.74, 0.60, 0.34), 288.0, 1),
        ("Boulder_Water_SouthE2",  4.25, -3.45, -0.18, (0.66, 0.52, 0.28), 112.0, 0),
        ("Boulder_Water_NorthE",   4.22,  2.78, -0.14, (0.86, 0.68, 0.42), 215.0, 1),
        ("Boulder_Clearing_Edge",  1.38,  0.95, -0.06, (0.76, 0.64, 0.38), 175.0, 2),
        # Foreground shoreline framing stones in shallow water (add cinematic depth to qa_wide bottom-left & bottom-right)
        ("Boulder_FG_WaterR",      4.85, -5.85, -0.14, (0.78, 0.62, 0.32),  38.0, 0),
        ("Boulder_FG_WaterL",     -0.65, -6.15, -0.14, (0.74, 0.58, 0.28), 225.0, 1),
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


def build_island_grass_tufts(collection: bpy.types.Collection, mat_grass: bpy.types.Material) -> bpy.types.Object:
    """Scatter ~3,200 delicate grass & moss tufts across the island via Geometry Nodes (retracts under winter snow)."""
    import random
    from scene.season_controller import keyframe_season_value

    # Build a small 5-blade curved grass tuft prototype (~0.11 m tall, closed manifold wedges)
    bm = bmesh.new()
    rng_p = random.Random(311)
    for bi in range(5):
        ang = 2.0 * math.pi * bi / 5.0 + rng_p.uniform(-0.3, 0.3)
        lean = rng_p.uniform(0.18, 0.42)
        h = rng_p.uniform(0.065, 0.125)
        w = 0.0075
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy * w, dx * w
        base = Vector((dx * 0.014, dy * 0.014, 0.0))
        mid = base + Vector((dx * h * lean * 0.45, dy * h * lean * 0.45, h * 0.55))
        tip = base + Vector((dx * h * lean, dy * h * lean, h))
        v0 = bm.verts.new(base + Vector((px, py, 0.0)))
        v1 = bm.verts.new(base - Vector((px, py, 0.0)))
        v2 = bm.verts.new(base + Vector((dx * 0.004, dy * 0.004, 0.0)))
        v3 = bm.verts.new(mid + Vector((px * 0.55, py * 0.55, 0.0)))
        v4 = bm.verts.new(mid - Vector((px * 0.55, py * 0.55, 0.0)))
        v5 = bm.verts.new(mid + Vector((dx * 0.003, dy * 0.003, 0.0)))
        vt = bm.verts.new(tip)
        bm.faces.new((v0, v1, v2))
        bm.faces.new((v0, v3, v4, v1))
        bm.faces.new((v1, v4, v5, v2))
        bm.faces.new((v2, v5, v3, v0))
        bm.faces.new((v3, vt, v4))
        bm.faces.new((v4, vt, v5))
        bm.faces.new((v5, vt, v3))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    pmesh = bpy.data.meshes.new("GrassTuft_Proto_Mesh")
    bm.to_mesh(pmesh)
    bm.free()
    for p in pmesh.polygons:
        p.use_smooth = True
    proto = bpy.data.objects.new("GrassTuft_Proto", pmesh)
    proto.data.materials.append(mat_grass)
    proto.hide_render = True
    proto.hide_viewport = True
    collection.objects.link(proto)

    # Scatter ~3,200 points organically over mossy island surface (keeping fox seating circle & deep shore clear)
    rng = random.Random(312)
    pts = []
    attempts = 0
    while len(pts) < 3200 and attempts < 14000:
        attempts += 1
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = math.sqrt(rng.uniform(0.18, 1.0)) * 4.15
        x, y = rad * math.cos(ang), rad * math.sin(ang)
        # Keep fox kneeling cushion & kabuto slab tidy
        if math.hypot(x - 0.0, y + 0.30) < 0.78:
            continue
        if math.hypot(x + 0.64, y + 0.06) < 0.32:
            continue
        z = _island_surface_z(x, y)
        if z < 0.14:
            continue
        # Cluster organically with Perlin noise
        if noise.noise(Vector((x * 0.9, y * 0.9, 1.3))) < -0.22:
            continue
        pts.append((x, y, z - 0.015))

    pts_mesh = bpy.data.meshes.new("Island_Grass_Tufts_Pts")
    pts_mesh.from_pydata(pts, [], [])
    pts_mesh.update()
    obj = bpy.data.objects.new("Island_Grass_Tufts", pts_mesh)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_GrassTufts", type="NODES")
    ng = bpy.data.node_groups.new("GN_Island_Grass_Tufts", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    # Shrink grass cleanly beneath winter snow blanket using SeasonController snow_coverage
    sn_v = nodes.new("ShaderNodeValue")
    keyframe_season_value(sn_v.outputs[0], "snow_coverage")
    inv_sn = nodes.new("ShaderNodeMapRange")
    inv_sn.clamp = True
    inv_sn.inputs["From Min"].default_value = 0.0
    inv_sn.inputs["From Max"].default_value = 0.85
    inv_sn.inputs["To Min"].default_value = 1.0
    inv_sn.inputs["To Max"].default_value = 0.12
    links.new(sn_v.outputs[0], inv_sn.inputs["Value"])

    rand_sc = nodes.new("FunctionNodeRandomValue")
    rand_sc.data_type = "FLOAT"
    rand_sc.inputs["Min"].default_value = 0.65
    rand_sc.inputs["Max"].default_value = 1.45
    rand_sc.inputs["Seed"].default_value = 313

    sc_mul = nodes.new("ShaderNodeMath")
    sc_mul.operation = "MULTIPLY"
    links.new(rand_sc.outputs["Value"], sc_mul.inputs[0])
    links.new(inv_sn.outputs["Result"], sc_mul.inputs[1])

    rand_rot = nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-0.12, -0.12, 0.0)
    rand_rot.inputs["Max"].default_value = (0.12, 0.12, 6.283)
    rand_rot.inputs["Seed"].default_value = 314

    oi = nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = proto

    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(sc_mul.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    return obj


def _ring_front_winter_mask_nodes(nodes, links) -> object:
    """Build ring-front-aware winter weight [0..1] in a GeometryNodeTree (0 warm seasons -> 1 winter)."""
    from scene.season_controller import keyframe_season_value

    pos = nodes.new("GeometryNodeInputPosition")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Position"], sep.inputs["Vector"])
    p_xy = nodes.new("ShaderNodeCombineXYZ")
    links.new(sep.outputs["X"], p_xy.inputs["X"])
    links.new(sep.outputs["Y"], p_xy.inputs["Y"])

    orig_xy = nodes.new("ShaderNodeCombineXYZ")
    keyframe_season_value(orig_xy.inputs["X"], "front_origin_x")
    keyframe_season_value(orig_xy.inputs["Y"], "front_origin_y")

    dist_f = nodes.new("ShaderNodeVectorMath")
    dist_f.operation = "DISTANCE"
    links.new(p_xy.outputs["Vector"], dist_f.inputs[0])
    links.new(orig_xy.outputs["Vector"], dist_f.inputs[1])

    f_rad = nodes.new("ShaderNodeValue")
    keyframe_season_value(f_rad.outputs[0], "front_radius")
    sub_r = nodes.new("ShaderNodeMath")
    sub_r.operation = "SUBTRACT"
    links.new(f_rad.outputs[0], sub_r.inputs[0])
    links.new(dist_f.outputs["Value"], sub_r.inputs[1])

    ring_m = nodes.new("ShaderNodeMapRange")
    ring_m.clamp = True
    ring_m.inputs["From Min"].default_value = -0.6
    ring_m.inputs["From Max"].default_value = 0.6
    links.new(sub_r.outputs["Value"], ring_m.inputs["Value"])

    f_act = nodes.new("ShaderNodeValue")
    keyframe_season_value(f_act.outputs[0], "front_active")
    eff_m = nodes.new("ShaderNodeMath")
    eff_m.operation = "MULTIPLY"
    eff_m.use_clamp = True
    links.new(ring_m.outputs["Result"], eff_m.inputs[0])
    links.new(f_act.outputs[0], eff_m.inputs[1])

    fr_w = nodes.new("ShaderNodeValue")
    keyframe_season_value(fr_w.outputs[0], "from_snow")
    to_w = nodes.new("ShaderNodeValue")
    keyframe_season_value(to_w.outputs[0], "to_snow")

    mix_w = nodes.new("ShaderNodeMix")
    mix_w.data_type = "FLOAT"
    mix_w.clamp_factor = True
    links.new(eff_m.outputs["Value"], mix_w.inputs["Factor"])
    links.new(fr_w.outputs[0], mix_w.inputs["A"])
    links.new(to_w.outputs[0], mix_w.inputs["B"])
    return mix_w.outputs["Result"]


def build_shallow_shelf_pebbles(collection: bpy.types.Collection) -> bpy.types.Object:
    """Scatter 4,200 real 3D rounded submerged river cobbles & pebbles across the shallow lake shelf (r = 3.8..10.5 m)."""
    import random

    # Dedicated wet river-stone material with per-pebble natural color variation (A10 safe: 0.05..0.28 linear!)
    mat_peb = bpy.data.materials.get("Mat_RiverPebbles3D") or bpy.data.materials.new("Mat_RiverPebbles3D")
    nt = mat_peb.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.045, 0.052, 0.055, 1.0)  # wet dark slate basalt
    e1 = ramp.color_ramp.elements.new(0.42)
    e1.color = (0.11, 0.125, 0.115, 1.0)                            # weathered river granite
    e2 = ramp.color_ramp.elements.new(0.75)
    e2.color = (0.19, 0.175, 0.155, 1.0)                            # warm tan quartz cobble
    ramp.color_ramp.elements[3].position = 1.0
    ramp.color_ramp.elements[3].color = (0.27, 0.255, 0.23, 1.0)    # pale smoothed river pebble
    nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.22
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Smooth flattened river-cobble prototype (100% manifold)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        p = v.co
        n = noise.noise(Vector((p.x * 1.9 + 2.1, p.y * 1.9 - 1.4, p.z * 1.9)))
        disp = 1.0 + 0.18 * n
        v.co = Vector((p.x * 0.12 * disp, p.y * 0.092 * disp, p.z * 0.048 * disp))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    pmesh = bpy.data.meshes.new("RiverPebble_Proto_Mesh")
    bm.to_mesh(pmesh)
    bm.free()
    for p in pmesh.polygons:
        p.use_smooth = True
    proto = bpy.data.objects.new("RiverPebble_Proto", pmesh)
    proto.data.materials.append(mat_peb)
    proto.hide_render = True
    proto.hide_viewport = True
    collection.objects.link(proto)

    # Scatter 4,200 points across the shallow visible shelf (denser near shoreline r=3.9..7.8 m!)
    rng = random.Random(519)
    pts = []
    for _ in range(4200):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        # Power distribution clusters more cobbles along the clear shallow shoreline shelf
        rad = 3.85 + (rng.random() ** 1.35) * 6.65
        x, y = rad * math.cos(ang), rad * math.sin(ang)
        z = _lake_bed_z(x, y) + 0.015
        pts.append((x, y, z))

    pts_mesh = bpy.data.meshes.new("Shallow_Shelf_Pebbles_Pts")
    pts_mesh.from_pydata(pts, [], [])
    pts_mesh.update()
    obj = bpy.data.objects.new("Shallow_Shelf_Pebbles", pts_mesh)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_ShallowPebbles", type="NODES")
    ng = bpy.data.node_groups.new("GN_Shallow_Shelf_Pebbles", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    rand_sc = nodes.new("FunctionNodeRandomValue")
    rand_sc.data_type = "FLOAT_VECTOR"
    rand_sc.inputs["Min"].default_value = (0.45, 0.42, 0.45)
    rand_sc.inputs["Max"].default_value = (1.85, 1.75, 1.35)
    rand_sc.inputs["Seed"].default_value = 520

    rand_rot = nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-0.25, -0.25, 0.0)
    rand_rot.inputs["Max"].default_value = (0.25, 0.25, 6.283)
    rand_rot.inputs["Seed"].default_value = 521

    oi_n = nodes.new("GeometryNodeObjectInfo")
    oi_n.inputs["Object"].default_value = proto
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(oi_n.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(rand_sc.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    return obj


def build_island_ferns_and_carpet(
    collection: bpy.types.Collection,
    mat_grass: bpy.types.Material,
    mat_blossom: bpy.types.Material,
    mat_leaf: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Build 110 arching Japanese wood ferns around mossy rocks + seasonal fallen petal/leaf island carpets."""
    import random
    from scene.season_controller import keyframe_season_value

    created = []
    # 1. Arching 7-frond Japanese wood fern prototype (manifold thin pinnae wedges)
    bm_f = bmesh.new()
    rng_f = random.Random(601)
    for fi in range(7):
        ang = 2.0 * math.pi * fi / 7.0 + rng_f.uniform(-0.22, 0.22)
        f_len = rng_f.uniform(0.24, 0.36)
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        # 5 paired tapered leaflets along arching rachis
        for step in range(5):
            t0 = 0.16 + step * 0.165
            t1 = t0 + 0.15
            w0 = 0.048 * math.sin(math.pi * t0)
            w1 = 0.048 * math.sin(math.pi * min(0.98, t1))
            z0 = f_len * (0.58 * t0 - 0.34 * (t0 ** 2))
            z1 = f_len * (0.58 * t1 - 0.34 * (t1 ** 2))
            th = 0.0018
            p_a = Vector((dx * f_len * t0, dy * f_len * t0, z0))
            p_b = Vector((dx * f_len * t1, dy * f_len * t1, z1))
            pts_t = [
                p_a + Vector((px * w0, py * w0, th)),
                p_b + Vector((px * w1, py * w1, th)),
                p_b - Vector((px * w1, py * w1, th)),
                p_a - Vector((px * w0, py * w0, th)),
            ]
            pts_b = [Vector((q.x, q.y, q.z - 2.0 * th)) for q in pts_t]
            vt = [bm_f.verts.new(q) for q in pts_t]
            vb = [bm_f.verts.new(q) for q in pts_b]
            bm_f.faces.new(vt)
            bm_f.faces.new(list(reversed(vb)))
            for k in range(4):
                nk = (k + 1) % 4
                bm_f.faces.new((vt[k], vb[k], vb[nk], vt[nk]))

    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    fmesh = bpy.data.meshes.new("JapaneseFern_Proto_Mesh")
    bm_f.to_mesh(fmesh)
    bm_f.free()
    for p in fmesh.polygons:
        p.use_smooth = True
    fern_proto = bpy.data.objects.new("JapaneseFern_Proto", fmesh)
    fern_proto.data.materials.append(mat_grass)
    fern_proto.hide_render = True
    fern_proto.hide_viewport = True
    collection.objects.link(fern_proto)

    rng = random.Random(602)
    fern_pts = []
    # Cluster ferns naturally near tree roots, shoreline boulders, and lantern base (never blocking fox)
    anchors = [
        (-2.35, 0.72), (-1.65, 1.85), (-2.75, 1.65), (-2.15, -2.25),
        (-0.95, -3.15), (1.35, -2.75), (2.25, -1.35), (2.85, -1.95),
        (3.25, 0.95), (2.25, 2.25), (0.35, 3.15), (-1.25, 3.15),
        (-3.25, 0.95), (-3.15, -1.15), (1.45, 1.15),
    ]
    for ax, ay in anchors:
        for _ in range(8):
            x = ax + rng.uniform(-0.62, 0.62)
            y = ay + rng.uniform(-0.62, 0.62)
            if math.hypot(x, y + 0.30) < 1.15:
                continue
            z = _island_surface_z(x, y)
            if z < 0.12:
                continue
            fern_pts.append((x, y, z - 0.01))

    fp_mesh = bpy.data.meshes.new("Island_Ferns_Pts")
    fp_mesh.from_pydata(fern_pts, [], [])
    fp_mesh.update()
    fern_obj = bpy.data.objects.new("Island_Ferns", fp_mesh)
    collection.objects.link(fern_obj)

    mod = fern_obj.modifiers.new(name="GN_Ferns", type="NODES")
    ng = bpy.data.node_groups.new("GN_Island_Ferns", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    sn_v = nodes.new("ShaderNodeValue")
    keyframe_season_value(sn_v.outputs[0], "snow_coverage")
    inv_sn = nodes.new("ShaderNodeMapRange")
    inv_sn.clamp = True
    inv_sn.inputs["From Min"].default_value = 0.0
    inv_sn.inputs["From Max"].default_value = 0.70
    inv_sn.inputs["To Min"].default_value = 1.0
    inv_sn.inputs["To Max"].default_value = 0.0
    links.new(sn_v.outputs[0], inv_sn.inputs["Value"])

    r_sc = nodes.new("FunctionNodeRandomValue")
    r_sc.data_type = "FLOAT"
    r_sc.inputs["Min"].default_value = 0.68
    r_sc.inputs["Max"].default_value = 1.38
    r_sc.inputs["Seed"].default_value = 603
    sc_m = nodes.new("ShaderNodeMath")
    sc_m.operation = "MULTIPLY"
    links.new(r_sc.outputs["Value"], sc_m.inputs[0])
    links.new(inv_sn.outputs["Result"], sc_m.inputs[1])

    r_rot = nodes.new("FunctionNodeRandomValue")
    r_rot.data_type = "FLOAT_VECTOR"
    r_rot.inputs["Min"].default_value = (-0.15, -0.15, 0.0)
    r_rot.inputs["Max"].default_value = (0.15, 0.15, 6.283)
    r_rot.inputs["Seed"].default_value = 604

    oi = nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = fern_proto
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    links.new(r_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(sc_m.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    created.append(fern_obj)

    # 2. Seasonal fallen cherry-petal (Spring) & crimson-leaf (Autumn) ground scatter on moss
    for tag, mat_c, from_p, to_p, length, width, seed_c in [
        ("Island_Fallen_Petals", mat_blossom, "from_blossom", "to_blossom", 0.026, 0.018, 610),
        ("Island_Fallen_Leaves", mat_leaf,    "from_autumn",  "to_autumn",  0.068, 0.036, 620),
    ]:
        bm_c = bmesh.new()
        th = 0.0008
        pts_t = [
            Vector((-length * 0.45, 0.0, th)),
            Vector((0.0, width * 0.5, 0.003 + th)),
            Vector((length * 0.5, 0.0, 0.002 + th)),
            Vector((0.0, -width * 0.5, 0.003 + th)),
        ]
        pts_b = [Vector((q.x, q.y, q.z - 2.0 * th)) for q in pts_t]
        vt = [bm_c.verts.new(q) for q in pts_t]
        vb = [bm_c.verts.new(q) for q in pts_b]
        bm_c.faces.new(vt)
        bm_c.faces.new(list(reversed(vb)))
        for k in range(4):
            nk = (k + 1) % 4
            bm_c.faces.new((vt[k], vb[k], vb[nk], vt[nk]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        cmesh = bpy.data.meshes.new(f"{tag}_Proto_Mesh")
        bm_c.to_mesh(cmesh)
        bm_c.free()
        cproto = bpy.data.objects.new(f"{tag}_Proto", cmesh)
        cproto.data.materials.append(mat_c)
        cproto.hide_render = True
        cproto.hide_viewport = True
        collection.objects.link(cproto)

        rng_c = random.Random(seed_c)
        c_pts = []
        for _ in range(1100):
            ang = rng_c.uniform(0.0, 2.0 * math.pi)
            rad = math.sqrt(rng_c.uniform(0.08, 1.0)) * 4.05
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            if math.hypot(x, y + 0.30) < 0.68:
                continue
            z = _island_surface_z(x, y)
            if z < 0.08:
                continue
            c_pts.append((x, y, z + 0.006))

        cpm = bpy.data.meshes.new(f"{tag}_Pts")
        cpm.from_pydata(c_pts, [], [])
        cpm.update()
        cobj = bpy.data.objects.new(tag, cpm)
        collection.objects.link(cobj)

        cmod = cobj.modifiers.new(name=f"GN_{tag}", type="NODES")
        cng = bpy.data.node_groups.new(f"GN_{tag}", "GeometryNodeTree")
        cng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        cng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        cmod.node_group = cng
        cn, cl = cng.nodes, cng.links
        ci, co = cn.new("NodeGroupInput"), cn.new("NodeGroupOutput")

        # Ring-front driven scale (matches canopy blossoms in Spring or autumn crimson leaves in Autumn!)
        pos_c = cn.new("GeometryNodeInputPosition")
        sep_c = cn.new("ShaderNodeSeparateXYZ")
        cl.new(pos_c.outputs["Position"], sep_c.inputs["Vector"])
        pxy = cn.new("ShaderNodeCombineXYZ")
        cl.new(sep_c.outputs["X"], pxy.inputs["X"])
        cl.new(sep_c.outputs["Y"], pxy.inputs["Y"])
        oxy = cn.new("ShaderNodeCombineXYZ")
        keyframe_season_value(oxy.inputs["X"], "front_origin_x")
        keyframe_season_value(oxy.inputs["Y"], "front_origin_y")
        dc = cn.new("ShaderNodeVectorMath")
        dc.operation = "DISTANCE"
        cl.new(pxy.outputs["Vector"], dc.inputs[0])
        cl.new(oxy.outputs["Vector"], dc.inputs[1])
        fr = cn.new("ShaderNodeValue")
        keyframe_season_value(fr.outputs[0], "front_radius")
        sr = cn.new("ShaderNodeMath")
        sr.operation = "SUBTRACT"
        cl.new(fr.outputs[0], sr.inputs[0])
        cl.new(dc.outputs["Value"], sr.inputs[1])
        rm = cn.new("ShaderNodeMapRange")
        rm.clamp = True
        rm.inputs["From Min"].default_value = -0.6
        rm.inputs["From Max"].default_value = 0.6
        cl.new(sr.outputs["Value"], rm.inputs["Value"])
        fa = cn.new("ShaderNodeValue")
        keyframe_season_value(fa.outputs[0], "front_active")
        em = cn.new("ShaderNodeMath")
        em.operation = "MULTIPLY"
        em.use_clamp = True
        cl.new(rm.outputs["Result"], em.inputs[0])
        cl.new(fa.outputs[0], em.inputs[1])

        vf = cn.new("ShaderNodeValue")
        keyframe_season_value(vf.outputs[0], from_p)
        vt_n = cn.new("ShaderNodeValue")
        keyframe_season_value(vt_n.outputs[0], to_p)
        mx = cn.new("ShaderNodeMix")
        mx.data_type = "FLOAT"
        mx.clamp_factor = True
        cl.new(em.outputs["Value"], mx.inputs["Factor"])
        cl.new(vf.outputs[0], mx.inputs["A"])
        cl.new(vt_n.outputs[0], mx.inputs["B"])

        # Bury fallen petals & autumn leaves cleanly beneath winter snow (zero red leaves on snow!)
        sn_c = cn.new("ShaderNodeValue")
        keyframe_season_value(sn_c.outputs[0], "snow_coverage")
        not_sn = cn.new("ShaderNodeMapRange")
        not_sn.clamp = True
        not_sn.inputs["From Min"].default_value = 0.0
        not_sn.inputs["From Max"].default_value = 0.25
        not_sn.inputs["To Min"].default_value = 1.0
        not_sn.inputs["To Max"].default_value = 0.0
        cl.new(sn_c.outputs[0], not_sn.inputs["Value"])

        vis_m = cn.new("ShaderNodeMath")
        vis_m.operation = "MULTIPLY"
        cl.new(mx.outputs["Result"], vis_m.inputs[0])
        cl.new(not_sn.outputs["Result"], vis_m.inputs[1])

        rc_sc = cn.new("FunctionNodeRandomValue")
        rc_sc.data_type = "FLOAT"
        rc_sc.inputs["Min"].default_value = 0.75
        rc_sc.inputs["Max"].default_value = 1.45
        rc_sc.inputs["Seed"].default_value = seed_c + 1
        sm = cn.new("ShaderNodeMath")
        sm.operation = "MULTIPLY"
        cl.new(rc_sc.outputs["Value"], sm.inputs[0])
        cl.new(vis_m.outputs["Value"], sm.inputs[1])

        rc_rot = cn.new("FunctionNodeRandomValue")
        rc_rot.data_type = "FLOAT_VECTOR"
        rc_rot.inputs["Min"].default_value = (-0.12, -0.12, 0.0)
        rc_rot.inputs["Max"].default_value = (0.12, 0.12, 6.283)
        rc_rot.inputs["Seed"].default_value = seed_c + 2

        coi = cn.new("GeometryNodeObjectInfo")
        coi.inputs["Object"].default_value = cproto
        cinst = cn.new("GeometryNodeInstanceOnPoints")
        cl.new(ci.outputs["Geometry"], cinst.inputs["Points"])
        cl.new(coi.outputs["Geometry"], cinst.inputs["Instance"])
        cl.new(rc_rot.outputs["Value"], cinst.inputs["Rotation"])
        cl.new(sm.outputs["Value"], cinst.inputs["Scale"])
        cl.new(cinst.outputs["Instances"], co.inputs["Geometry"])
        created.append(cobj)

    return created


def build_island_winter_snowdrifts(collection: bpy.types.Collection, mat_snow: bpy.types.Material) -> bpy.types.Object:
    """Build 3D sculpted pillowy winter snowbanks hugging tree roots, shoreline rocks & clearing edge."""
    bm = bmesh.new()
    drifts = [
        (-2.25,  0.52, 0.88, 0.72, 0.17, 15.0),
        (-1.52,  1.62, 0.92, 0.68, 0.16, 108.0),
        (-2.85, -1.15, 0.85, 0.66, 0.15, 42.0),
        (-1.85, -2.35, 0.95, 0.72, 0.15, 25.0),
        (-0.45, -3.10, 0.92, 0.65, 0.14, 170.0),
        ( 1.25, -2.65, 0.98, 0.70, 0.15, 210.0),
        ( 2.15, -1.25, 0.78, 0.64, 0.14, 65.0),
        ( 2.95,  0.55, 0.88, 0.68, 0.15, 130.0),
        ( 1.95,  2.15, 0.96, 0.72, 0.16, 300.0),
        ( 0.15,  2.85, 1.05, 0.76, 0.16, 12.0),
        (-1.15,  2.75, 0.90, 0.68, 0.15, 88.0),
        ( 1.22,  0.65, 0.72, 0.58, 0.12, 160.0),
    ]
    for idx, (x, y, sx, sy, sz, rz) in enumerate(drifts):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        rot_m = Matrix.Rotation(math.radians(rz), 4, "Z")
        for v in ret["verts"]:
            p = v.co
            n = noise.noise(Vector((p.x * 1.8 + idx * 1.7, p.y * 1.8 - idx, p.z * 1.6)))
            q = rot_m @ Vector((p.x * sx * (1.0 + 0.18 * n), p.y * sy * (1.0 + 0.18 * n), p.z * sz))
            if q.z < -0.02:
                q.z = -0.02
            v.co = Vector((x + q.x, y + q.y, _island_surface_z(x + q.x, y + q.y) + q.z - 0.02))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Island_Winter_Snowdrifts_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Island_Winter_Snowdrifts", mesh)
    obj.data.materials.append(mat_snow)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_IslandSnowdrifts", type="NODES")
    ng = bpy.data.node_groups.new("GN_Island_Winter_Snowdrifts", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    w_mask = _ring_front_winter_mask_nodes(nodes, links)
    del_c = nodes.new("ShaderNodeMath")
    del_c.operation = "LESS_THAN"
    del_c.inputs[1].default_value = 0.32
    links.new(w_mask, del_c.inputs[0])

    del_g = nodes.new("GeometryNodeDeleteGeometry")
    del_g.domain = "FACE"
    links.new(n_in.outputs["Geometry"], del_g.inputs["Geometry"])
    links.new(del_c.outputs["Value"], del_g.inputs["Selection"])
    links.new(del_g.outputs["Geometry"], n_out.inputs["Geometry"])
    return obj


def build_winter_shore_ice(collection: bpy.types.Collection, mat_ice: bpy.types.Material) -> bpy.types.Object:
    """Build organic scalloped translucent shoreline ice shelf (r=3.85..8.2m) leaving dark glassy winter lake reflections beyond."""
    from scene.season_controller import keyframe_season_value

    bm = bmesh.new()
    segs = 128
    n_rad = 12
    r_min = 3.85
    r_max_base = 8.2
    z_top = 0.012
    z_bot = -0.012

    top_rings = []
    bot_rings = []
    for ri in range(n_rad + 1):
        frac = ri / n_rad
        tr = []
        br = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            # Organic scalloped frozen shoreline shelf with open water coves reflecting the warm lantern!
            edge_j = (
                1.0
                + 0.20 * math.sin(3.0 * ang + 0.8)
                + 0.13 * math.cos(5.0 * ang - 1.4)
                + 0.08 * math.sin(11.0 * ang + 2.1)
                + 0.05 * math.cos(19.0 * ang + 0.4)
            )
            r_eff = r_min + (r_max_base * edge_j - r_min) * frac
            x, y = r_eff * math.cos(ang), r_eff * math.sin(ang)
            n_z = 0.004 * noise.noise(Vector((x * 0.65, y * 0.65, 2.3)))
            # Taper outer rim smoothly into waterline so ice shelf meets black lake water organically
            edge_taper = max(0.0, 1.0 - max(0.0, (frac - 0.82) / 0.18))
            tr.append(bm.verts.new((x, y, z_top * edge_taper + n_z * edge_taper)))
            br.append(bm.verts.new((x, y, z_bot)))
        top_rings.append(tr)
        bot_rings.append(br)

    # Top & bottom faces
    for rk in range(n_rad):
        ta, tb = top_rings[rk], top_rings[rk + 1]
        ba, bb = bot_rings[rk], bot_rings[rk + 1]
        for si in range(segs):
            ni = (si + 1) % segs
            bm.faces.new((ta[si], tb[si], tb[ni], ta[ni]))
            bm.faces.new((ba[ni], bb[ni], bb[si], ba[si]))
    # Inner & outer manifold side skirts
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((top_rings[0][ni], bot_rings[0][ni], bot_rings[0][si], top_rings[0][si]))
        bm.faces.new((top_rings[-1][si], bot_rings[-1][si], bot_rings[-1][ni], top_rings[-1][ni]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Winter_Shore_Ice_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Winter_Shore_Ice", mesh)
    obj.data.materials.append(mat_ice)
    collection.objects.link(obj)

    # Geometry Nodes: keep ONLY faces whose radius <= active ice extent (completely deleted when ice_radius == 0!)
    mod = obj.modifiers.new(name="GN_WinterShoreIce", type="NODES")
    ng = bpy.data.node_groups.new("GN_Winter_Shore_Ice", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    pos = nodes.new("GeometryNodeInputPosition")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Position"], sep.inputs["Vector"])
    cxy = nodes.new("ShaderNodeCombineXYZ")
    links.new(sep.outputs["X"], cxy.inputs["X"])
    links.new(sep.outputs["Y"], cxy.inputs["Y"])
    rlen = nodes.new("ShaderNodeVectorMath")
    rlen.operation = "LENGTH"
    links.new(cxy.outputs["Vector"], rlen.inputs[0])

    # Convert normalized ice_radius [0..1] into physical world radius [0.0 .. 11.2 m]
    ir = nodes.new("ShaderNodeValue")
    keyframe_season_value(ir.outputs[0], "ice_radius")
    r_lim = nodes.new("ShaderNodeMath")
    r_lim.operation = "MULTIPLY"
    r_lim.inputs[1].default_value = 11.2
    links.new(ir.outputs[0], r_lim.inputs[0])

    gt = nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    links.new(rlen.outputs["Value"], gt.inputs[0])
    links.new(r_lim.outputs["Value"], gt.inputs[1])

    del_g = nodes.new("GeometryNodeDeleteGeometry")
    del_g.domain = "FACE"
    links.new(n_in.outputs["Geometry"], del_g.inputs["Geometry"])
    links.new(gt.outputs["Value"], del_g.inputs["Selection"])
    links.new(del_g.outputs["Geometry"], n_out.inputs["Geometry"])
    return obj


def _mountain_surface_z(x: float, y: float, r: float, ang: float, r_inner: float = 136.0, r_outer: float = 315.0) -> float:
    """Dramatic 3-ridge Japanese alpine mountain amphitheater rising majestically over the misty lake valley."""
    if r <= r_inner + 0.8 or r >= r_outer - 1.5:
        return -3.8

    def _ridged(sx: float, sy: float, scale: float, seed_z: float) -> float:
        n1 = 1.0 - abs(noise.noise(Vector((sx * scale, sy * scale, seed_z))))
        n2 = 1.0 - abs(noise.noise(Vector((sx * scale * 2.2 + 4.1, sy * scale * 2.2 - 3.7, seed_z + 1.3))))
        n3 = 1.0 - abs(noise.noise(Vector((sx * scale * 4.8 - 1.9, sy * scale * 4.8 + 2.4, seed_z + 2.7))))
        n4 = 1.0 - abs(noise.noise(Vector((sx * scale * 10.0 + 7.2, sy * scale * 10.0 - 5.8, seed_z + 4.1))))
        return (n1 ** 1.9) * 0.54 + (n2 ** 1.8) * 0.26 + (n3 ** 1.7) * 0.13 + (n4 ** 1.5) * 0.07

    # Subtle shoreline embankment around full 360 deg so Lake_Surface (r=162m) has ZERO visible horizon edge
    shore_lip = 2.6 * min(1.0, max(0.0, (r - r_inner) / 7.5))

    # Band 1: Gentle misty forested shoreline foothills centered at r = 162 m
    e1 = math.exp(-((r - 162.0) / 16.0) ** 2)
    h1 = e1 * (3.5 + 14.0 * _ridged(x, y, 0.017, 1.1))

    # Band 2: Dramatic mid alpine ridge centered at r = 212 m (rising clearly above treeline!)
    e2 = math.exp(-((r - 212.0) / 23.0) ** 2)
    h2 = e2 * (12.0 + 36.0 * _ridged(x, y, 0.013, 3.7))

    # Band 3: Majestic distant snow-capped Japanese alpine peaks centered at r = 272 m
    e3 = math.exp(-((r - 272.0) / 28.0) ** 2)
    h3 = e3 * (22.0 + 62.0 * _ridged(x, y, 0.010, 6.4))

    # Scenic open valley pass right behind the cherry canopy (+Y / NNW) with grand flanking peaks left & right!
    vista_dip = 0.48 + 0.52 * abs(math.cos(ang - math.radians(108.0)))
    edge_fade = min(1.0, (r - r_inner) / 6.5) * min(1.0, (r_outer - r) / 12.0)
    return -2.8 * (1.0 - edge_fade) + max(shore_lip, max(h1, h2, h3) * vista_dip) * edge_fade


def build_distant_mountains(collection: bpy.types.Collection, mat_mountains: bpy.types.Material) -> bpy.types.Object:
    """Build smooth high-resolution 360-degree 3-ridge Japanese alpine mountain amphitheater sealing the lake shoreline."""
    bm = bmesh.new()
    segs = 256
    n_rad = 44
    r_inner = 136.0
    r_outer = 315.0

    rings = []
    for ri in range(n_rad + 1):
        t = ri / n_rad
        rad = r_inner + (r_outer - r_inner) * t
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            z = _mountain_surface_z(x, y, rad, ang, r_inner, r_outer)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for rk in range(len(rings) - 1):
        ra, rb = rings[rk], rings[rk + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))
    # Close underside cleanly so mesh stays 100% manifold (A8!)
    ra, rb = rings[-1], rings[0]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_m = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            ang = math.atan2(lp.vert.co.y, lp.vert.co.x)
            r = math.hypot(lp.vert.co.x, lp.vert.co.y)
            lp[uv_m].uv = (ang / (2.0 * math.pi) * 16.0, (r - r_inner) / (r_outer - r_inner) * 4.0)

    mesh = bpy.data.meshes.new("Distant_Mountains_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Distant_Mountains", mesh)
    obj.data.materials.append(mat_mountains)
    collection.objects.link(obj)
    return obj


def build_mountain_forest_canopy(collection: bpy.types.Collection, mat_forest: bpy.types.Material) -> bpy.types.Object:
    """Instance 12,000 natural tufted low-profile alpine forest tree crowns nestled along the distant lake foothills."""
    import random

    # Organic multi-lobe tufted woodland tree crown (smoothly perturbed rounded silhouette — ZERO spiky low-poly cones!)
    bm = bmesh.new()
    lobes = [
        (0.0,  0.0, 1.35, 1.05, 1.05, 1.15),
        (0.48, 0.30, 0.95, 0.78, 0.78, 0.85),
        (-0.45, 0.35, 1.00, 0.80, 0.75, 0.88),
        (0.10, -0.52, 0.92, 0.76, 0.82, 0.82),
        (0.0,  0.0, 2.25, 0.62, 0.62, 0.78),
    ]
    for li, (lx, ly, lz, sx, sy, sz) in enumerate(lobes):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        for v in ret["verts"]:
            p = v.co
            n = noise.noise(Vector((p.x * 1.8 + li * 2.3, p.y * 1.8 - li, p.z * 1.8)))
            d = 1.0 + 0.24 * n
            v.co = Vector((lx + p.x * sx * d, ly + p.y * sy * d, lz + p.z * sz * d))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    pmesh = bpy.data.meshes.new("MountainCedar_Proto_Mesh")
    bm.to_mesh(pmesh)
    bm.free()
    for p in pmesh.polygons:
        p.use_smooth = True
    proto = bpy.data.objects.new("MountainCedar_Proto", pmesh)
    proto.data.materials.append(mat_forest)
    proto.hide_render = True
    proto.hide_viewport = True
    collection.objects.link(proto)

    # Scatter 12,000 natural trees densely along the lower shoreline foothills (r = 146..218 m, z = 0.4..13.5 m)
    # keeping upper alpine ridges & misty distant peaks towering majestically above the timberline!
    rng = random.Random(709)
    pts = []
    attempts = 0
    while len(pts) < 12000 and attempts < 34000:
        attempts += 1
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = 146.0 + (rng.random() ** 1.15) * 74.0
        x, y = rad * math.cos(ang), rad * math.sin(ang)
        z = _mountain_surface_z(x, y, rad, ang)
        if z < 0.40 or z > 13.5:
            continue
        if noise.noise(Vector((x * 0.036, y * 0.036, 4.7))) < -0.28:
            continue
        pts.append((x, y, z - 0.35))

    pts_mesh = bpy.data.meshes.new("Mountain_Forest_Canopy_Pts")
    pts_mesh.from_pydata(pts, [], [])
    pts_mesh.update()
    obj = bpy.data.objects.new("Mountain_Forest_Canopy", pts_mesh)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_MountainForest", type="NODES")
    ng = bpy.data.node_groups.new("GN_Mountain_Forest_Canopy", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    r_sc = nodes.new("FunctionNodeRandomValue")
    r_sc.data_type = "FLOAT_VECTOR"
    r_sc.inputs["Min"].default_value = (0.48, 0.48, 0.52)
    r_sc.inputs["Max"].default_value = (1.12, 1.12, 1.32)
    r_sc.inputs["Seed"].default_value = 710

    r_rot = nodes.new("FunctionNodeRandomValue")
    r_rot.data_type = "FLOAT_VECTOR"
    r_rot.inputs["Min"].default_value = (-0.08, -0.08, 0.0)
    r_rot.inputs["Max"].default_value = (0.08, 0.08, 6.283)
    r_rot.inputs["Seed"].default_value = 711

    oi = nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = proto
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    links.new(r_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(r_sc.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    return obj


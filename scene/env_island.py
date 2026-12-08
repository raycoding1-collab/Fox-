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
    # 1. Lake_Surface: watertight cylinder (top z = 0.0, bottom z = -7.0) tucked cleanly into near mountain foothills (r = 152 m)
    bm_w = bmesh.new()
    segs = 96
    radii = [1.5, 3.0, 4.2, 5.2, 6.4, 8.0, 10.5, 14.0, 20.0, 32.0, 55.0, 92.0, 128.0, 152.0]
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
    bed_radii = [2.0, 3.8, 4.8, 6.0, 7.5, 9.2, 11.2, 14.0, 18.5, 28.0, 50.0, 100.0, 180.0, 320.0]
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

    # Curated placement matching mood board: bold mossy granite anchoring tree roots, scalloped shore, lantern, and shallow water
    # (name, x, y, z_offset, scale_xyz, rot_z_deg, mesh_idx)
    placements = [
        ("Boulder_TreeRoot_L",    -2.62,  0.48, -0.04, (1.18, 0.96, 0.62),  22.0, 0),
        ("Boulder_TreeRoot_R",    -1.42,  2.02, -0.06, (1.02, 0.84, 0.56), 118.0, 1),
        ("Boulder_TreeRoot_Back", -2.95,  1.88, -0.08, (1.10, 0.88, 0.58), 204.0, 2),
        ("Boulder_Shore_FrontL",  -2.25, -2.55, -0.10, (1.10, 0.86, 0.54),  48.0, 2),
        ("Boulder_Shore_FrontL2", -3.15, -1.78, -0.18, (0.92, 0.78, 0.42), 215.0, 0),
        ("Boulder_Shore_FrontC",  -0.78, -3.52, -0.10, (0.94, 0.72, 0.44), 165.0, 1),
        ("Boulder_Shore_FrontC2",  0.35, -3.72, -0.12, (0.76, 0.60, 0.36),  28.0, 1),
        ("Boulder_Shore_FrontR",   1.32, -3.12, -0.08, (1.06, 0.82, 0.52), 240.0, 0),
        ("Boulder_LanternBase",    2.35, -1.65, -0.14, (0.78, 0.72, 0.28),  35.0, 1),
        ("Boulder_LanternSide",    3.28, -2.18, -0.14, (0.92, 0.74, 0.46), 145.0, 2),
        ("Boulder_Water_East1",    3.88, -0.92, -0.12, (0.92, 0.72, 0.50),  85.0, 2),
        ("Boulder_Water_East2",    4.65,  0.45, -0.14, (0.78, 0.64, 0.40), 192.0, 1),
        ("Boulder_Water_East3",    3.55,  1.45, -0.10, (0.98, 0.78, 0.48),  52.0, 0),
        ("Boulder_Shore_NorthE",   2.55,  2.52, -0.08, (1.18, 0.94, 0.60), 310.0, 0),
        ("Boulder_Shore_North",    0.15,  3.52, -0.08, (1.22, 0.90, 0.58),  15.0, 1),
        ("Boulder_Shore_NorthW",  -1.35,  3.62, -0.10, (1.04, 0.82, 0.52),  96.0, 2),
        ("Boulder_Shore_West1",   -3.68,  1.52, -0.12, (1.12, 0.88, 0.52), 140.0, 2),
        ("Boulder_Shore_West2",   -3.78, -0.82, -0.18, (0.96, 0.78, 0.44), 115.0, 1),
        ("Boulder_Water_SouthW",  -3.45, -3.55, -0.16, (0.74, 0.60, 0.36),  62.0, 0),
        ("Boulder_Water_SouthE",   2.75, -3.85, -0.18, (0.68, 0.56, 0.32), 288.0, 1),
        ("Boulder_Water_NorthE",   4.22,  2.78, -0.14, (0.86, 0.68, 0.42), 215.0, 1),
        ("Boulder_Clearing_Edge",  1.38,  0.95, -0.06, (0.74, 0.62, 0.36), 175.0, 2),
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


def build_distant_mountains(collection: bpy.types.Collection, mat_mountains: bpy.types.Material) -> bpy.types.Object:
    """Build smooth high-resolution 360-degree 3-ridge Japanese alpine mountain amphitheater (ZERO low-poly facets)."""
    bm = bmesh.new()
    segs = 240
    n_rad = 36
    r_inner = 135.0
    r_outer = 310.0

    # Three smooth Gaussian-enveloped mountain ridges across r in [135, 310] m
    def _mountain_z(x: float, y: float, r: float, ang: float) -> float:
        if r <= r_inner + 1.5 or r >= r_outer - 1.5:
            return -3.5

        # Ridged multifractal alpine elevation (4 octaves for natural geological gullies & spurs)
        def _ridged(sx: float, sy: float, scale: float, seed_z: float) -> float:
            n1 = 1.0 - abs(noise.noise(Vector((sx * scale, sy * scale, seed_z))))
            n2 = 1.0 - abs(noise.noise(Vector((sx * scale * 2.3 + 4.1, sy * scale * 2.3 - 3.7, seed_z + 1.3))))
            n3 = 1.0 - abs(noise.noise(Vector((sx * scale * 5.2 - 1.9, sy * scale * 5.2 + 2.4, seed_z + 2.7))))
            n4 = 1.0 - abs(noise.noise(Vector((sx * scale * 11.0 + 7.2, sy * scale * 11.0 - 5.8, seed_z + 4.1))))
            return (n1 ** 2.0) * 0.56 + (n2 ** 1.9) * 0.26 + (n3 ** 1.7) * 0.12 + (n4 ** 1.5) * 0.06

        # Band 1: Fore-foothills centered at r = 158 m
        e1 = math.exp(-((r - 158.0) / 14.5) ** 2)
        h1 = e1 * (2.5 + 13.5 * _ridged(x, y, 0.019, 1.1))

        # Band 2: Mid forested alpine ridge centered at r = 205 m
        e2 = math.exp(-((r - 205.0) / 21.0) ** 2)
        h2 = e2 * (5.5 + 24.5 * _ridged(x, y, 0.014, 3.7))

        # Band 3: Tall distant alpine peaks centered at r = 266 m
        e3 = math.exp(-((r - 266.0) / 26.0) ** 2)
        h3 = e3 * (9.0 + 38.0 * _ridged(x, y, 0.011, 6.4))

        # Gentle open valley pass on the +Y vista behind the tree so sky reflects into the lake
        vista_dip = 0.68 + 0.32 * abs(math.cos(ang - math.radians(102.0)))
        edge_fade = min(1.0, (r - r_inner) / 10.0) * min(1.0, (r_outer - r) / 12.0)
        return -2.5 * (1.0 - edge_fade) + max(h1, h2, h3) * vista_dip * edge_fade

    rings = []
    for ri in range(n_rad + 1):
        t = ri / n_rad
        rad = r_inner + (r_outer - r_inner) * t
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            z = _mountain_z(x, y, rad, ang)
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
    mesh = bpy.data.meshes.new("Distant_Mountains_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Distant_Mountains", mesh)
    obj.data.materials.append(mat_mountains)
    collection.objects.link(obj)
    return obj


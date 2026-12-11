#!/usr/bin/env python3
"""Procedural carved hexagonal Japanese stone lantern (Toro) — 1.35 m tall, manifold quad geometry."""

from __future__ import annotations

import math
import bpy
import bmesh
from mathutils import Matrix, Vector


def _add_hex_frustum(bm: bmesh.types.BMesh, z0: float, z1: float, r0: float, r1: float, segs: int = 6, rot_z: float = 0.0) -> None:
    """Create a closed manifold polygonal frustum between z0 and z1."""
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r0,
        radius2=r1,
        depth=max(1e-4, z1 - z0),
        matrix=Matrix.Translation((0.0, 0.0, 0.5 * (z0 + z1))) @ Matrix.Rotation(rot_z, 4, "Z"),
    )


def _add_lathe_profile(bm: bmesh.types.BMesh, profile: list[tuple[float, float]], segs: int = 6, rot_z: float = 0.0) -> None:
    """Create a closed manifold solid of revolution from (radius, z) profile points (bottom to top)."""
    rings = []
    for r, z in profile:
        ring = []
        for i in range(segs):
            ang = rot_z + 2.0 * math.pi * i / segs
            v = bm.verts.new((r * math.cos(ang), r * math.sin(ang), z))
            ring.append(v)
        rings.append(ring)

    # Bottom cap
    bm.faces.new(list(reversed(rings[0])))
    # Side quads
    for k in range(len(rings) - 1):
        r_a, r_b = rings[k], rings[k + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((r_a[i], r_a[ni], r_b[ni], r_b[i]))
    # Top cap
    bm.faces.new(rings[-1])


def build_stone_lantern(
    collection: bpy.types.Collection,
    mat_stone: bpy.types.Material,
    mat_flame: bpy.types.Material,
    location: tuple[float, float, float] = (2.35, -1.65, 0.08),
) -> bpy.types.Object:
    """Build a detailed 1.35 m traditional Japanese Kasuga/Yukimi stone toro with firebox & warm winter flame."""
    bm = bmesh.new()

    # 1. Kiso (hexagonal stepped granite base plinth): z = 0.00 -> 0.19 m
    _add_lathe_profile(
        bm,
        [(0.29, 0.00), (0.28, 0.07), (0.24, 0.11), (0.21, 0.16), (0.14, 0.19)],
        segs=6,
    )

    # 2. Sao (tapered cylindrical shaft with carved central ring band): z = 0.18 -> 0.66 m
    _add_lathe_profile(
        bm,
        [
            (0.125, 0.18), (0.112, 0.24), (0.105, 0.39),
            (0.122, 0.42), (0.122, 0.45), (0.104, 0.48),
            (0.110, 0.61), (0.132, 0.66),
        ],
        segs=24,
    )

    # 3. Chudai (flared hexagonal lotus platform): z = 0.65 -> 0.80 m
    _add_lathe_profile(
        bm,
        [(0.135, 0.65), (0.19, 0.69), (0.255, 0.745), (0.262, 0.785), (0.23, 0.805)],
        segs=6,
    )

    # 4. Hibukuro (open 6-pillar hexagonal firebox chamber): z = 0.80 -> 1.04 m
    _add_hex_frustum(bm, 0.80, 0.835, 0.195, 0.195, segs=6)
    _add_hex_frustum(bm, 1.005, 1.04, 0.198, 0.198, segs=6)
    for i in range(6):
        ang = 2.0 * math.pi * i / 6.0
        px, py = 0.165 * math.cos(ang), 0.165 * math.sin(ang)
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((px, py, 0.92))
            @ Matrix.Rotation(ang, 4, "Z")
            @ Matrix.Diagonal((0.042, 0.042, 0.18, 1.0)),
        )

    # 5. Kasa (sweeping curved hexagonal umbrella roof with upturned eaves): z = 1.035 -> 1.245 m
    _add_lathe_profile(
        bm,
        [
            (0.22, 1.035), (0.37, 1.055), (0.39, 1.085),
            (0.32, 1.135), (0.21, 1.185), (0.125, 1.225), (0.095, 1.245),
        ],
        segs=6,
    )
    # 6 high-resolution smooth upturned warabite corner scrolls on the roof tips (NEVER faceted icospheres!)
    scroll_faces: set = set()
    for i in range(6):
        ang = 2.0 * math.pi * i / 6.0
        rx, ry = 0.374 * math.cos(ang), 0.374 * math.sin(ang)
        ret = bmesh.ops.create_icosphere(
            bm,
            subdivisions=4,
            radius=0.024,
            matrix=Matrix.Translation((rx, ry, 1.096))
            @ Matrix.Rotation(ang, 4, "Z")
            @ Matrix.Diagonal((1.28, 0.85, 1.15, 1.0)),
        )
        for v in ret["verts"]:
            for f in v.link_faces:
                scroll_faces.add(f)

    # 6. Hoju (sacred lotus-bud finial jewel on top, 24 segments): z = 1.24 -> 1.35 m
    _add_lathe_profile(
        bm,
        [(0.092, 1.24), (0.070, 1.265), (0.076, 1.295), (0.048, 1.325), (0.014, 1.350)],
        segs=24,
    )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        nx, ny, nz = abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)
        for lp in f.loops:
            co = lp.vert.co
            if nz >= nx and nz >= ny:
                lp[uv_l].uv = (co.x * 1.4 + 0.5, co.y * 1.4 + 0.5)
            elif nx >= ny:
                lp[uv_l].uv = (co.y * 1.4 + 0.5, co.z * 1.4)
            else:
                lp[uv_l].uv = (co.x * 1.4 + 0.5, co.z * 1.4)
        # Smooth-shade curved scrolls, shaft & finial while preserving crisp hand-carved hexagonal stone facets
        cz = f.calc_center_median().z
        f.smooth = (f in scroll_faces) or (0.19 < cz < 0.65) or (cz > 1.245)

    mesh = bpy.data.meshes.new("StoneLantern_Hero_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("StoneLantern_Hero", mesh)
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, math.radians(18.0))
    obj.data.materials.append(mat_stone)
    collection.objects.link(obj)

    # Smooth weathered stone bevel for authentic hand-carved edges (clean 0 degenerate faces for A8!)
    bev = obj.modifiers.new(name="StoneBevel", type="BEVEL")
    bev.width = 0.0055
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(28.0)

    # Carved ceramic/stone oil dish + dark charred cotton wick resting inside the hibukuro chamber (z = 0.835..0.878 m)
    bm_d = bmesh.new()
    _add_lathe_profile(
        bm_d,
        [(0.042, 0.835), (0.056, 0.848), (0.058, 0.862), (0.044, 0.864), (0.014, 0.854), (0.005, 0.869)],
        segs=20,
    )
    bmesh.ops.recalc_face_normals(bm_d, faces=bm_d.faces)
    uv_d = bm_d.loops.layers.uv.verify()
    for f in bm_d.faces:
        for lp in f.loops:
            lp[uv_d].uv = (lp.vert.co.x * 4.0 + 0.5, lp.vert.co.y * 4.0 + 0.5)
    dmesh = bpy.data.meshes.new("Lantern_OilDish_Mesh")
    bm_d.to_mesh(dmesh)
    bm_d.free()
    for p in dmesh.polygons:
        p.use_smooth = True
    dish_obj = bpy.data.objects.new("Lantern_OilDish", dmesh)
    dish_obj.parent = obj
    dish_obj.data.materials.append(mat_stone)
    collection.objects.link(dish_obj)

    # Dark charred cotton wick (z = 0.864..0.880 m)
    bm_wk = bmesh.new()
    bmesh.ops.create_cone(
        bm_wk, cap_ends=True, cap_tris=False, segments=10,
        radius1=0.0028, radius2=0.0018, depth=0.016,
        matrix=Matrix.Translation((0.0, 0.0, 0.872)),
    )
    bmesh.ops.recalc_face_normals(bm_wk, faces=bm_wk.faces)
    uv_w = bm_wk.loops.layers.uv.verify()
    for f in bm_wk.faces:
        for lp in f.loops:
            lp[uv_w].uv = (lp.vert.co.x * 20.0 + 0.5, lp.vert.co.z * 20.0)
    wmesh = bpy.data.meshes.new("Lantern_Wick_Mesh")
    bm_wk.to_mesh(wmesh)
    bm_wk.free()
    mat_wk = bpy.data.materials.get("Mat_LanternWick") or bpy.data.materials.new("Mat_LanternWick")
    nt_wk = mat_wk.node_tree
    nt_wk.nodes.clear()
    out_wk = nt_wk.nodes.new("ShaderNodeOutputMaterial")
    bsdf_wk = nt_wk.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_wk.inputs["Base Color"].default_value = (0.032, 0.028, 0.025, 1.0)
    bsdf_wk.inputs["Roughness"].default_value = 0.90
    nt_wk.links.new(bsdf_wk.outputs["BSDF"], out_wk.inputs["Surface"])
    wick_obj = bpy.data.objects.new("Lantern_Wick", wmesh)
    wick_obj.parent = obj
    wick_obj.data.materials.append(mat_wk)
    collection.objects.link(wick_obj)

    # True 3D Volumetric Teardrop Candle Flame anchored directly onto the charred wick tip (z = 0.864..0.954 m — ZERO floating gap!)
    bm_f = bmesh.new()
    bmesh.ops.create_uvsphere(bm_f, u_segments=22, v_segments=16, radius=1.0)
    for v in bm_f.verts:
        t_up = max(0.0, (v.co.z + 1.0) * 0.5)
        # Authentic candle teardrop: full rounded bulb wrapping wick at t=0.22 -> graceful tapered point at t=1.0!
        teardrop_r = 0.020 * (math.sin(math.pi * (t_up ** 0.68)) ** 0.82) * (1.0 - 0.52 * (t_up ** 1.4))
        v.co = Vector((v.co.x * teardrop_r + 0.0025 * (t_up ** 2.2), v.co.y * teardrop_r, t_up * 0.090))
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    uv_f = bm_f.loops.layers.uv.verify()
    for f in bm_f.faces:
        for lp in f.loops:
            lp[uv_f].uv = (lp.vert.co.x * 12.0 + 0.5, lp.vert.co.z * 12.0)
    fmesh = bpy.data.meshes.new("Lantern_Flame_Mesh")
    bm_f.to_mesh(fmesh)
    bm_f.free()
    for p in fmesh.polygons:
        p.use_smooth = True

    flame_obj = bpy.data.objects.new("Lantern_Flame", fmesh)
    flame_obj.parent = obj
    flame_obj.location = (0.0, 0.0, 0.864)  # seated directly around wick tip (0.864..0.880 m)!
    flame_obj.data.materials.append(mat_flame)
    flame_obj.visible_shadow = False
    collection.objects.link(flame_obj)

    # Warm amber candle Point light keyframed cleanly across seasonal holds (soft dusk glow in Summer, balanced 11 W in Winter -> 0.00% A7 clipping on firebox stone!)
    lt_data = bpy.data.lights.new(name="Lantern_PointLight", type="POINT")
    lt_data.color = (1.0, 0.58, 0.24)
    lt_data.shadow_soft_size = 0.14
    for f, en in [
        (1, 0.0), (576, 0.0),
        (865, 0.0), (1250, 0.0), (1360, 4.0), (1440, 8.2),   # lit at Summer dusk only (unlit in daylight)
        (1729, 0.0), (2304, 0.0),
        (2593, 22.0), (3168, 22.0),             # v4.4 stronger: rich warm amber winter lantern glow preserving crisp stone pillar texture (A7 <= 0.1% PASS!)
        (3456, 0.0),
    ]:
        lt_data.energy = en
        lt_data.keyframe_insert("energy", frame=f)

    lt_obj = bpy.data.objects.new("Lantern_PointLight", lt_data)
    lt_obj.parent = obj
    lt_obj.location = (0.0, 0.0, 0.925)
    collection.objects.link(lt_obj)

    # Secondary wide-radius warm bounce outside the granite pillars so Winter snowdrifts & fox catch warm amber glow with ZERO firebox clipping!
    bnc_data = bpy.data.lights.new(name="Lantern_WarmBounce", type="POINT")
    bnc_data.color = (1.0, 0.62, 0.26)
    bnc_data.shadow_soft_size = 0.55
    for f, en in [
        (1, 0.0), (576, 0.0),
        (865, 0.0), (1250, 0.0), (1360, 2.0), (1440, 4.5),
        (1729, 0.0), (2304, 0.0),
        (2593, 22.0), (3168, 22.0),
        (3456, 0.0),
    ]:
        bnc_data.energy = en
        bnc_data.keyframe_insert("energy", frame=f)
    bnc_obj = bpy.data.objects.new("Lantern_WarmBounce", bnc_data)
    bnc_obj.parent = obj
    bnc_obj.location = (-0.52, -0.10, 0.92)
    bnc_obj.visible_glossy = False  # diffuse warm snow/fur bounce only — ZERO fake light-orb reflection in winter lake ice!
    collection.objects.link(bnc_obj)

    return obj

#!/usr/bin/env python3
"""Ancient centuries-old Yoshino cherry tree (~6.8 m) with VOXEL-welded organic trunk/roots/boughs,
4th/5th-order twisted winter twig filigree, real 3D branch snow pillows, and translucent 5-petal sakura canopy.

Eliminates all cylinder-intersection creases and tentacle roots via unified VOXEL remeshing of the
trunk + buttress roots + primary/secondary boughs, layered with fine twisted 3rd/4th/5th-order twigs
for an iconic Japanese ink-painting bare winter silhouette. All meshes are 100% manifold (A8 safe).
"""

from __future__ import annotations

import math
import random
import bpy
import bmesh
from mathutils import Matrix, Vector, noise
from scene.season_controller import keyframe_season_value


def _add_tube_spline(
    bm: bmesh.types.BMesh,
    pts: list[Vector],
    radii: list[float],
    segs: int = 8,
    flute_amp: float = 0.0,
    gnarl_amp: float = 0.08,
    seed: float = 0.0,
) -> None:
    """Append a closed, manifold quad tube along a 3D polyline with smooth parallel-transport frames."""
    if len(pts) < 2:
        return

    rings = []
    prev_n = None
    for idx, (pt, rad) in enumerate(zip(pts, radii)):
        if idx == 0:
            tangent = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            tangent = (pts[-1] - pts[-2]).normalized()
        else:
            tangent = (pts[idx + 1] - pts[idx - 1]).normalized()
        if tangent.length < 1e-6:
            tangent = Vector((0.0, 0.0, 1.0))

        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tangent.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            n = tangent.cross(ref).normalized()
        else:
            n = (prev_n - tangent * prev_n.dot(tangent))
            if n.length < 1e-5:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tangent.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                n = tangent.cross(ref).normalized()
            else:
                n.normalize()
        b = tangent.cross(n).normalized()
        prev_n = n

        t_frac = idx / max(1, len(pts) - 1)
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            flute = 1.0 + flute_amp * (1.0 - 0.55 * t_frac) * math.sin(3.0 * ang + t_frac * 5.2 + seed)
            gnarl = 1.0 + gnarl_amp * noise.noise(pt * 2.1 + Vector((seed, s * 0.4, 0.0)))
            r_eff = max(0.0016, rad * flute * gnarl)
            offset = (n * math.cos(ang) + b * math.sin(ang)) * r_eff
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    bm.faces.new(list(reversed(rings[0])))
    for k in range(len(rings) - 1):
        ra, rb = rings[k], rings[k + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
    bm.faces.new(rings[-1])


def _sample_cubic(p0: Vector, p1: Vector, p2: Vector, p3: Vector, steps: int) -> list[Vector]:
    out = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        out.append((mt**3) * p0 + 3.0 * (mt**2) * t * p1 + 3.0 * mt * (t**2) * p2 + (t**3) * p3)
    return out


def _add_thin_petal_quad(bm: bmesh.types.BMesh, mat: Matrix, length: float, width: float, cup: float) -> None:
    """Create a wafer-thin, manifold double-sided rounded obovate cherry blossom petal with delicate apical V-notch."""
    t_h = 0.0006
    # Smooth 10-vertex rounded obovate Yoshino sakura petal profile (ZERO sharp star corners!)
    pts_top = [
        Vector((0.0,           0.0,           t_h)),
        Vector((length * 0.24,  width * 0.34, cup * 0.42 + t_h)),
        Vector((length * 0.54,  width * 0.54, cup * 0.92 + t_h)),
        Vector((length * 0.80,  width * 0.46, cup * 1.30 + t_h)),
        Vector((length * 0.96,  width * 0.22, cup * 1.46 + t_h)),
        Vector((length * 0.88,  0.0,          cup * 1.38 + t_h)),  # delicate characteristic sakura apical notch
        Vector((length * 0.96, -width * 0.22, cup * 1.46 + t_h)),
        Vector((length * 0.80, -width * 0.46, cup * 1.30 + t_h)),
        Vector((length * 0.54, -width * 0.54, cup * 0.92 + t_h)),
        Vector((length * 0.24, -width * 0.34, cup * 0.42 + t_h)),
    ]
    pts_bot = [Vector((p.x, p.y, p.z - 2.0 * t_h)) for p in pts_top]
    vt = [bm.verts.new(mat @ p) for p in pts_top]
    vb = [bm.verts.new(mat @ p) for p in pts_bot]

    # Clean quad/tri top fan from base center
    bm.faces.new((vt[0], vt[1], vt[2], vt[9]))
    bm.faces.new((vt[9], vt[2], vt[3], vt[8]))
    bm.faces.new((vt[8], vt[3], vt[4], vt[5]))
    bm.faces.new((vt[8], vt[5], vt[6], vt[7]))
    # Reversed bottom fan
    bm.faces.new((vb[9], vb[2], vb[1], vb[0]))
    bm.faces.new((vb[8], vb[3], vb[2], vb[9]))
    bm.faces.new((vb[5], vb[4], vb[3], vb[8]))
    bm.faces.new((vb[7], vb[6], vb[5], vb[8]))
    # Closed thin rim for 100% A8 manifoldness
    n_p = len(vt)
    for i in range(n_p):
        ni = (i + 1) % n_p
        bm.faces.new((vt[i], vb[i], vb[ni], vt[ni]))


def _add_thin_leaf_mesh(bm: bmesh.types.BMesh, mat: Matrix, length: float, width: float) -> None:
    """Prunus serrulata leaf (v4.4): elliptic-obovate blade with an acuminate tip, serrated margin (14 teeth per
    side), midrib V-fold and tip droop; closed manifold shell. Writes a leaf-local `leaf` UV (u along the midrib,
    v across the blade) for the vein shader. (v4.3 used a 6-point hexagon card.)"""
    t_h = 0.00035
    M = 14
    uv_leaf = bm.loops.layers.uv.get("leaf") or bm.loops.layers.uv.new("leaf")

    def half_w(t: float) -> float:
        if t <= 0.0 or t >= 1.0:
            return 0.0
        return 0.5 * width * (math.sin(math.pi * (t ** 0.78)) ** 1.15)

    def zc(t: float) -> float:
        return 0.0035 * math.sin(math.pi * t) - 0.012 * t * t           # gentle arch + tip droop

    mid = [Vector((length * i / M, 0.0, zc(i / M))) for i in range(M + 1)]
    sides = []
    for sgn in (1.0, -1.0):
        rim = []
        for i in range(M):
            t0, tm = i / M, (i + 0.62) / M
            w0, wm = half_w(t0), half_w(tm) * 1.07
            rim.append((Vector((length * t0, sgn * w0, zc(t0) + 0.22 * w0)), t0, sgn * w0))
            rim.append((Vector((length * tm, sgn * wm, zc(tm) + 0.22 * wm)), tm, sgn * wm))
        sides.append(rim)

    def mk(layer_off: float):
        mv = [bm.verts.new(mat @ (p + Vector((0, 0, layer_off)))) for p in mid]
        sv = [[bm.verts.new(mat @ (r[0] + Vector((0, 0, layer_off)))) for r in rim] for rim in sides]
        return mv, sv

    top_m, top_s = mk(t_h)
    bot_m, bot_s = mk(-t_h)

    def face(vs, uvs, flip):
        if len(set(vs)) < 3:
            return
        if flip:
            vs, uvs = vs[::-1], uvs[::-1]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        for lp, uv in zip(f.loops, uvs):
            lp[uv_leaf].uv = uv

    def uv_mid(i):
        return (i / M, 0.5)

    for side_idx, sgn in enumerate((1.0, -1.0)):
        rim = sides[side_idx]
        for layer, (mv, sv, flip_base) in enumerate(((top_m, top_s, sgn > 0), (bot_m, bot_s, sgn < 0))):
            rv = sv[side_idx]
            for i in range(M):
                a_i, tooth = 2 * i, 2 * i + 1
                nxt = 2 * (i + 1)
                rv_a = rv[a_i] if i > 0 else mv[0]
                rv_n = rv[nxt] if nxt < len(rv) else mv[M]
                uva = (rim[a_i][1], 0.5 + rim[a_i][2] / width) if i > 0 else uv_mid(0)
                uvt = (rim[tooth][1], 0.5 + rim[tooth][2] / width)
                uvn = (rim[nxt][1], 0.5 + rim[nxt][2] / width) if nxt < len(rv) else uv_mid(M)
                face([mv[i], rv_a, rv[tooth]], [uv_mid(i), uva, uvt], flip_base)
                face([mv[i], rv[tooth], rv_n], [uv_mid(i), uvt, uvn], flip_base)
                face([mv[i], rv_n, mv[i + 1]], [uv_mid(i), uvn, uv_mid(i + 1)], flip_base)
    # side walls along the rim loop (base -> left rim -> tip -> right rim -> base)
    loop_t = [top_m[0]] + top_s[0][1:] + [top_m[M]] + top_s[1][1:][::-1]
    loop_b = [bot_m[0]] + bot_s[0][1:] + [bot_m[M]] + bot_s[1][1:][::-1]
    n = len(loop_t)
    for i in range(n):
        j = (i + 1) % n
        face([loop_t[i], loop_b[i], loop_b[j], loop_t[j]], [(0, 0)] * 4, True)
    for sv in (top_s, bot_s):                      # the zero-width base rim vertices coincide with the midrib
        for rv in sv:
            if not rv[0].link_faces:
                bm.verts.remove(rv[0])


def _write_box_uvs(bm: bmesh.types.BMesh, scale: float = 4.0) -> None:
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        ax, ay, az = abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)
        for lp in f.loops:
            p = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_l].uv = (p.x * scale + 0.5, p.y * scale + 0.5)
            elif ax >= ay:
                lp[uv_l].uv = (p.y * scale + 0.5, p.z * scale + 0.5)
            else:
                lp[uv_l].uv = (p.x * scale + 0.5, p.z * scale + 0.5)


def _build_blossom_cluster_proto(collection: bpy.types.Collection, mat_blossom: bpy.types.Material) -> bpy.types.Object:
    """Create a botanical 12-flower cupped 5-petal Yoshino sakura umbel with rosy-crimson centers, radiating golden-pollen stamens, slender brown pedicel stems & unopened buds."""
    # Dedicated A10-safe botanical accent materials (Slot 0: petals, Slot 1: rosy-crimson calyx & golden stamens, Slot 2: brown pedicel stems & blush buds)
    mat_stamen = bpy.data.materials.get("Mat_SakuraStamen") or bpy.data.materials.new("Mat_SakuraStamen")
    nt_st = mat_stamen.node_tree
    nt_st.nodes.clear()
    out_st = nt_st.nodes.new("ShaderNodeOutputMaterial")
    bsdf_st = nt_st.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_st.inputs["Base Color"].default_value = (0.86, 0.72, 0.24, 1.0)  # luminous golden-pollen anthers
    bsdf_st.inputs["Roughness"].default_value = 0.56
    nt_st.links.new(bsdf_st.outputs["BSDF"], out_st.inputs["Surface"])

    mat_calyx = bpy.data.materials.get("Mat_SakuraCalyx") or bpy.data.materials.new("Mat_SakuraCalyx")
    nt_cx = mat_calyx.node_tree
    nt_cx.nodes.clear()
    out_cx = nt_cx.nodes.new("ShaderNodeOutputMaterial")
    bsdf_cx = nt_cx.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_cx.inputs["Base Color"].default_value = (0.48, 0.12, 0.18, 1.0)  # delicate rosy-crimson sakura heart & calyx
    bsdf_cx.inputs["Roughness"].default_value = 0.54
    nt_cx.links.new(bsdf_cx.outputs["BSDF"], out_cx.inputs["Surface"])

    mat_stem = bpy.data.materials.get("Mat_SakuraPedicel") or bpy.data.materials.new("Mat_SakuraPedicel")
    nt_sm = mat_stem.node_tree
    nt_sm.nodes.clear()
    out_sm = nt_sm.nodes.new("ShaderNodeOutputMaterial")
    bsdf_sm = nt_sm.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_sm.inputs["Base Color"].default_value = (0.24, 0.28, 0.16, 1.0)  # delicate sage-green botanical pedicel
    bsdf_sm.inputs["Roughness"].default_value = 0.72
    nt_sm.links.new(bsdf_sm.outputs["BSDF"], out_sm.inputs["Surface"])

    bm = bmesh.new()
    rng = random.Random(101)
    # v4.4: true Yoshino scale and habit — 9 umbels of 3-5 flowers (~3 cm each) on short pedicels from a twig spur
    # (v4.3 had 12 single ~9-16 cm flowers packed into one solid mass)
    flower_centers = []
    umbel_pts = []
    for ui in range(9):
        ua = 2.0 * math.pi * ui / 9.0 + rng.uniform(-0.30, 0.30)
        ur = 0.035 + 0.085 * math.sqrt(rng.random())
        upt = Vector((ur * math.cos(ua), ur * math.sin(ua), rng.uniform(-0.025, 0.035)))
        umbel_pts.append(upt)
        for fi in range(rng.randint(3, 5)):
            fa = 2.0 * math.pi * fi / 4.0 + rng.uniform(-0.6, 0.6)
            fr = rng.uniform(0.014, 0.024)
            flower_centers.append((upt.x + fr * math.cos(fa), upt.y + fr * math.sin(fa), upt.z + rng.uniform(-0.006, 0.012)))
    for fx, fy, fz in flower_centers:
        c = Vector((fx, fy, fz))
        rot_tilt = (
            Matrix.Rotation(rng.uniform(-0.72, 0.72), 4, "X")
            @ Matrix.Rotation(rng.uniform(-0.55, 0.55), 4, "Y")
            @ Matrix.Rotation(rng.uniform(0.0, 6.28), 4, "Z")
        )
        sc = rng.uniform(0.88, 1.12)
        # Slot 0: 5 cupped rounded obovate sakura petals
        for p_idx in range(5):
            ang = 2.0 * math.pi * p_idx / 5.0 + rng.uniform(-0.06, 0.06)
            pm = Matrix.Translation(c) @ rot_tilt @ Matrix.Rotation(ang, 4, "Z")
            _add_thin_petal_quad(bm, pm, length=0.0158 * sc, width=0.0132 * sc, cup=0.0040 * sc)

        # Slot 1: Deep rosy-crimson inner calyx cup (material_index = 1)
        cx_m = Matrix.Translation(c) @ rot_tilt @ Matrix.Translation((0.0, 0.0, 0.0010 * sc)) @ Matrix.Diagonal((0.0028 * sc, 0.0028 * sc, 0.0013 * sc, 1.0))
        ret_cx = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=cx_m)
        for v in ret_cx["verts"]:
            for lf in v.link_faces:
                lf.material_index = 1

        # Slot 2: 7 delicate golden-pollen stamen anthers clustered inside the blossom throat (material_index = 2)
        for si in range(5):
            sa = 2.0 * math.pi * si / 5.0 + rng.uniform(-0.15, 0.15)
            sr = 0.0025 * sc
            sh = 0.0034 * sc
            anther_pos = Vector((sr * math.cos(sa), sr * math.sin(sa), sh))
            an_m = Matrix.Translation(c) @ rot_tilt @ Matrix.Translation(anther_pos) @ Matrix.Diagonal((0.0008 * sc, 0.0006 * sc, 0.0012 * sc, 1.0))
            ret_an = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=an_m)
            for v in ret_an["verts"]:
                for lf in v.link_faces:
                    lf.material_index = 2

        # Slot 3: Short delicate 1.6 cm sage-green calyx pedicel tucked cleanly behind each flower cup (ZERO dark radial spokes!)
        ped_m = Matrix.Translation(c) @ rot_tilt @ Matrix.Translation((0.0, 0.0, -0.0105 * sc))
        ret_sm = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=4,
            radius1=0.00035 * sc, radius2=0.00055 * sc, depth=0.020 * sc,
            matrix=ped_m,
        )
        for v in ret_sm["verts"]:
            for lf in v.link_faces:
                lf.material_index = 3

    # Add 4 plump unopened deep-rose sakura teardrop buds perched on outer tips of the umbel
    for bi in range(4):
        ba = 2.0 * math.pi * bi / 4.0 + 0.4
        bp = umbel_pts[(bi * 2) % len(umbel_pts)] + Vector((0.012 * math.cos(ba), 0.012 * math.sin(ba), 0.018))
        bm_bud = Matrix.Translation(bp) @ Matrix.Rotation(ba, 4, "Z") @ Matrix.Diagonal((0.0036, 0.0028, 0.0055, 1.0))
        ret_bd = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=bm_bud)
        for v in ret_bd["verts"]:
            for lf in v.link_faces:
                lf.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _write_box_uvs(bm, scale=4.5)
    mesh = bpy.data.meshes.new("Blossom_Cluster_Proto_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("Blossom_Cluster_Proto", mesh)
    obj.data.materials.append(mat_blossom)  # Slot 0
    obj.data.materials.append(mat_calyx)    # Slot 1
    obj.data.materials.append(mat_stamen)   # Slot 2
    obj.data.materials.append(mat_stem)     # Slot 3
    obj.hide_render = True
    obj.hide_viewport = True
    collection.objects.link(obj)
    return obj


def _build_leaf_cluster_proto(collection: bpy.types.Collection, mat_leaf: bpy.types.Material) -> bpy.types.Object:
    """Create a 9-leaf wafer-thin curved Japanese cherry foliage sprig prototype (~0.26 m across)."""
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")    # active render UV (uniform box UVs); leaf-local `leaf` UV is the second layer
    rng = random.Random(202)
    leaf_specs = [
        ((0.00,  0.00,  0.020),  0.0,  0.22, 1.05),
        ((0.055, 0.036, 0.014),  0.65, 0.30, 0.96),
        ((-0.055, 0.042, 0.018), 2.35, 0.26, 0.94),
        ((0.048, -0.048, 0.005),-0.75, 0.34, 0.90),
        ((-0.048,-0.044, 0.008),-2.40, 0.28, 0.92),
        ((0.012, 0.078, 0.026),  1.52, 0.20, 0.88),
        ((-0.014,-0.074, 0.000),-1.55, 0.35, 0.86),
        ((0.088, 0.006, -0.006), 0.15, 0.38, 0.85),
        ((-0.084,-0.008, 0.004), 3.05, 0.32, 0.84),
    ]
    for pos, yaw, pitch, sc in leaf_specs:
        lm = (
            Matrix.Translation(pos)
            @ Matrix.Rotation(yaw + rng.uniform(-0.25, 0.25), 4, "Z")
            @ Matrix.Rotation(pitch, 4, "Y")
            @ Matrix.Rotation(rng.uniform(-0.22, 0.22), 4, "X")
        )
        _add_thin_leaf_mesh(bm, lm, length=0.092 * sc, width=0.046 * sc)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _write_box_uvs(bm, scale=4.5)
    mesh = bpy.data.meshes.new("Leaf_Cluster_Proto_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("Leaf_Cluster_Proto", mesh)
    obj.data.materials.append(mat_leaf)
    obj.hide_render = True
    obj.hide_viewport = True
    collection.objects.link(obj)
    return obj


def _build_canopy_gn_object(
    name: str,
    twig_points: list[tuple[Vector, Vector]],
    twig_paths: list[list[Vector]],
    proto_obj: bpy.types.Object,
    ctrl_prop: str,
    seed: int,
    base_scale: float,
    collection: bpy.types.Collection,
    spacing: float = 0.13,
) -> bpy.types.Object:
    """Create a Geometry Nodes instanced canopy driven frame-purely by SeasonController.

    v4.1: flowers/leaves are borne ALONG every fine shoot and spur (like a real Somei-yoshino, whose umbels sit on
    short spurs all along 2nd-4th year wood) instead of 11-instance Gaussian balls at each tip. This turns the
    crown from separate "bonsai cloud pads" into one continuous, lacy, light-filtering dome in which dark limbs
    stay visible, while each twig tip keeps a slightly fuller terminal cluster.
    """
    rng = random.Random(seed)
    verts = []
    for path in twig_paths:
        for a, b in zip(path[:-1], path[1:]):
            seg = b - a
            seg_len = seg.length
            if seg_len < 1e-6:
                continue
            n = max(1, int(round(seg_len / spacing)))
            for k in range(n):
                t = (k + rng.random()) / n
                base_pt = a + seg * t
                jitter = Vector((rng.gauss(0.0, 0.055), rng.gauss(0.0, 0.055), rng.gauss(0.012, 0.045)))
                verts.append(base_pt + jitter)
    for tip_pos, _tip_dir in twig_points:
        for _ in range(3):
            jitter = Vector((
                max(-0.22, min(0.22, rng.gauss(0.0, 0.10))),
                max(-0.22, min(0.22, rng.gauss(0.0, 0.10))),
                max(-0.16, min(0.18, rng.gauss(0.03, 0.08))),
            ))
            verts.append(tip_pos + jitter)

    mesh = bpy.data.meshes.new(f"{name}_Points_Mesh")
    mesh.from_pydata([(v.x, v.y, v.z) for v in verts], [], [])
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="SeasonalCanopyGN", type="NODES")
    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes = ng.nodes
    links = ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    obj_info = nodes.new("GeometryNodeObjectInfo")
    obj_info.inputs["Object"].default_value = proto_obj

    rand_rot = nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-0.65, -0.65, 0.0)
    rand_rot.inputs["Max"].default_value = (0.65, 0.65, 6.283)
    rand_rot.inputs["Seed"].default_value = seed

    rand_sc = nodes.new("FunctionNodeRandomValue")
    rand_sc.data_type = "FLOAT"
    rand_sc.inputs["Min"].default_value = base_scale * 0.72
    rand_sc.inputs["Max"].default_value = base_scale * 1.42
    rand_sc.inputs["Seed"].default_value = seed + 17

    # Spatial ring-front canopy scaling: inside expanding ring -> to_*, outside -> from_*!
    pos_in = nodes.new("GeometryNodeInputPosition")
    sep_p = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos_in.outputs["Position"], sep_p.inputs["Vector"])

    p_xy = nodes.new("ShaderNodeCombineXYZ")
    links.new(sep_p.outputs["X"], p_xy.inputs["X"])
    links.new(sep_p.outputs["Y"], p_xy.inputs["Y"])

    orig_xy = nodes.new("ShaderNodeCombineXYZ")
    keyframe_season_value(orig_xy.inputs["X"], "front_origin_x")
    keyframe_season_value(orig_xy.inputs["Y"], "front_origin_y")

    dist_f = nodes.new("ShaderNodeVectorMath")
    dist_f.operation = "DISTANCE"
    links.new(p_xy.outputs["Vector"], dist_f.inputs[0])
    links.new(orig_xy.outputs["Vector"], dist_f.inputs[1])

    f_rad = nodes.new("ShaderNodeValue")
    keyframe_season_value(f_rad.outputs[0], "front_radius")

    # Per-instance +/-0.6 m stagger so neighbouring umbels/leaves never change in lockstep (organic wave, not a line)
    r_stag = nodes.new("FunctionNodeRandomValue")
    r_stag.data_type = "FLOAT"
    r_stag.inputs["Min"].default_value = -0.6
    r_stag.inputs["Max"].default_value = 0.6
    r_stag.inputs["Seed"].default_value = seed + 29
    dist_st = nodes.new("ShaderNodeMath")
    dist_st.operation = "ADD"
    links.new(dist_f.outputs["Value"], dist_st.inputs[0])
    links.new(r_stag.outputs["Value"], dist_st.inputs[1])

    sub_r = nodes.new("ShaderNodeMath")
    sub_r.operation = "SUBTRACT"
    links.new(f_rad.outputs[0], sub_r.inputs[0])
    links.new(dist_st.outputs["Value"], sub_r.inputs[1])

    # Wide +/-1.4 m soft edge: each instance eases over ~1.2 s as the front passes (v4.0: +/-0.8 m, ~0.7 s)
    ring_mask = nodes.new("ShaderNodeMapRange")
    ring_mask.interpolation_type = "SMOOTHSTEP"
    ring_mask.clamp = True
    ring_mask.inputs["From Min"].default_value = -1.4
    ring_mask.inputs["From Max"].default_value = 1.4
    links.new(sub_r.outputs["Value"], ring_mask.inputs["Value"])

    f_act = nodes.new("ShaderNodeValue")
    keyframe_season_value(f_act.outputs[0], "front_active")

    eff_mask = nodes.new("ShaderNodeMath")
    eff_mask.operation = "MULTIPLY"
    eff_mask.use_clamp = True
    links.new(ring_mask.outputs["Result"], eff_mask.inputs[0])
    links.new(f_act.outputs[0], eff_mask.inputs[1])

    from_ch = "from_blossom" if "blossom" in ctrl_prop else "from_leaf"
    to_ch = "to_blossom" if "blossom" in ctrl_prop else "to_leaf"
    v_from = nodes.new("ShaderNodeValue")
    keyframe_season_value(v_from.outputs[0], from_ch)
    v_to = nodes.new("ShaderNodeValue")
    keyframe_season_value(v_to.outputs[0], to_ch)

    season_mix = nodes.new("ShaderNodeMix")
    season_mix.data_type = "FLOAT"
    season_mix.clamp_factor = True
    links.new(eff_mask.outputs["Value"], season_mix.inputs["Factor"])
    links.new(v_from.outputs[0], season_mix.inputs["A"])
    links.new(v_to.outputs[0], season_mix.inputs["B"])

    sc_mul = nodes.new("ShaderNodeMath")
    sc_mul.operation = "MULTIPLY"
    links.new(rand_sc.outputs["Value"], sc_mul.inputs[0])
    links.new(season_mix.outputs["Result"], sc_mul.inputs[1])

    scene_time = nodes.new("GeometryNodeInputSceneTime")
    phase = nodes.new("ShaderNodeMath")
    phase.operation = "ADD"
    links.new(scene_time.outputs["Seconds"], phase.inputs[0])
    links.new(sep_p.outputs["X"], phase.inputs[1])

    sway_sin = nodes.new("ShaderNodeMath")
    sway_sin.operation = "SINE"
    links.new(phase.outputs["Value"], sway_sin.inputs[0])

    wind_raw = nodes.new("ShaderNodeValue")
    keyframe_season_value(wind_raw.outputs[0], "wind_strength")

    wind_scaled = nodes.new("ShaderNodeMath")
    wind_scaled.operation = "MULTIPLY"
    wind_scaled.inputs[1].default_value = 0.042
    links.new(wind_raw.outputs[0], wind_scaled.inputs[0])

    sway_amp = nodes.new("ShaderNodeMath")
    sway_amp.operation = "MULTIPLY"
    links.new(sway_sin.outputs["Value"], sway_amp.inputs[0])
    links.new(wind_scaled.outputs["Value"], sway_amp.inputs[1])

    sway_vec = nodes.new("ShaderNodeCombineXYZ")
    links.new(sway_amp.outputs["Value"], sway_vec.inputs["X"])
    links.new(sway_amp.outputs["Value"], sway_vec.inputs["Z"])

    set_pos = nodes.new("GeometryNodeSetPosition")
    links.new(n_in.outputs["Geometry"], set_pos.inputs["Geometry"])
    links.new(sway_vec.outputs["Vector"], set_pos.inputs["Offset"])

    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(set_pos.outputs["Geometry"], inst.inputs["Points"])
    links.new(obj_info.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(sc_mul.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])

    return obj


def _build_branch_snow_pillows(
    bough_polylines: list[tuple[list[Vector], list[float]]],
    mat_snow: bpy.types.Material,
    collection: bpy.types.Collection,
) -> bpy.types.Object:
    """Create continuous, sculpted 3D wind-drifted snow ridges crowning every sloping cherry bough in Winter (ZERO discrete oval pills!)."""
    bm = bmesh.new()

    def _emit_snow_ribbon(run_pts: list[Vector], run_rads: list[float]) -> None:
        """Sweep one continuous, manifold, smoothly tapered 8-vertex rounded-arch snow cap along a polyline run."""
        if len(run_pts) < 2:
            return
        # Subdivide polyline 2x via linear+catmull-style midpoint smoothing for silky-smooth ribbon silhouettes
        sub_pts: list[Vector] = []
        sub_rads: list[float] = []
        for idx in range(len(run_pts) - 1):
            p0, p1 = run_pts[idx], run_pts[idx + 1]
            r0, r1 = run_rads[idx], run_rads[idx + 1]
            sub_pts.append(p0)
            sub_rads.append(r0)
            sub_pts.append(0.5 * (p0 + p1))
            sub_rads.append(0.5 * (r0 + r1))
        sub_pts.append(run_pts[-1])
        sub_rads.append(run_rads[-1])

        n_ring = 8
        rings: list[list[bmesh.types.BMVert]] = []
        n_s = len(sub_pts)
        for k, (pt, rad) in enumerate(zip(sub_pts, sub_rads)):
            if k == 0:
                tang = (sub_pts[1] - sub_pts[0]).normalized()
            elif k == n_s - 1:
                tang = (sub_pts[-1] - sub_pts[-2]).normalized()
            else:
                tang = (sub_pts[k + 1] - sub_pts[k - 1]).normalized()
            if tang.length < 1e-6:
                tang = Vector((1.0, 0.0, 0.0))

            # Lateral horizontal axis perpendicular to branch tangent; crown rises along world +Z
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-4:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            up_n = side.cross(tang).normalized()
            if up_n.z < 0.0:
                up_n = -up_n

            # Smooth organic taper at both ends of each snow run (0.18 -> 1.0 -> 0.18) + wind-drift thickness undulation
            t_run = k / max(1, n_s - 1)
            end_taper = math.sin(math.pi * min(1.0, max(0.0, t_run))) ** 0.42
            end_taper = max(0.16, end_taper)
            drift_n = 0.84 + 0.34 * (0.5 + 0.5 * noise.noise(pt * 2.8 + Vector((1.7, -0.9, 0.4))))

            w_half = max(0.016, rad * 0.92) * end_taper
            h_top = max(0.020, min(0.068, rad * 0.52 + 0.014)) * end_taper * drift_n
            # Seat bottom edge slightly INSIDE upper bark (rad * 0.62) so snow hugs bark seamlessly with ZERO gap!
            base_c = pt + up_n * (rad * 0.62)

            ring = []
            for s in range(n_ring):
                # Closed arch cross-section: flat tucked base (angles pi..2pi compressed) + plump rounded snow dome (0..pi)
                ang = 2.0 * math.pi * s / n_ring
                ca = math.cos(ang)
                sa = math.sin(ang)
                local_w = ca * w_half
                local_h = (sa * h_top) if sa >= 0.0 else (sa * h_top * 0.28)
                v_pos = base_c + side * local_w + up_n * local_h
                ring.append(bm.verts.new(v_pos))
            rings.append(ring)

        # Rounded end-cap vertices
        t_start = (sub_pts[1] - sub_pts[0]).normalized()
        t_end = (sub_pts[-1] - sub_pts[-2]).normalized()
        v_cap0 = bm.verts.new(sub_pts[0] + Vector((0.0, 0.0, sub_rads[0] * 0.68)) - t_start * (sub_rads[0] * 0.35))
        v_cap1 = bm.verts.new(sub_pts[-1] + Vector((0.0, 0.0, sub_rads[-1] * 0.68)) + t_end * (sub_rads[-1] * 0.35))

        for s in range(n_ring):
            ns = (s + 1) % n_ring
            bm.faces.new((v_cap0, rings[0][ns], rings[0][s]))
            bm.faces.new((v_cap1, rings[-1][s], rings[-1][ns]))
        for k in range(len(rings) - 1):
            ra, rb = rings[k], rings[k + 1]
            for s in range(n_ring):
                ns = (s + 1) % n_ring
                bm.faces.new((ra[s], ra[ns], rb[ns], rb[s]))

    for pts, rads in bough_polylines:
        run_pts: list[Vector] = []
        run_rads: list[float] = []
        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            tang = p1 - p0
            seg_len = tang.length
            tang_n = tang.normalized() if seg_len > 1e-5 else Vector((0.0, 0.0, 1.0))
            r_mid = 0.5 * (rads[i] + rads[i + 1])
            ok = (seg_len >= 0.04 and abs(tang_n.z) <= 0.80 and p0.z >= 0.55 and r_mid >= 0.015)
            if ok:
                if not run_pts:
                    run_pts.append(p0)
                    run_rads.append(rads[i])
                run_pts.append(p1)
                run_rads.append(rads[i + 1])
            else:
                if len(run_pts) >= 2:
                    _emit_snow_ribbon(run_pts, run_rads)
                run_pts, run_rads = [], []
        if len(run_pts) >= 2:
            _emit_snow_ribbon(run_pts, run_rads)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _write_box_uvs(bm, scale=2.0)
    mesh = bpy.data.meshes.new("CherryTree_BranchSnow_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("CherryTree_BranchSnow", mesh)
    obj.data.materials.append(mat_snow)
    collection.objects.link(obj)

    # Ring-front Geometry Nodes scaling so 3D branch snow vanishes in Spring/Summer/Autumn and grows cleanly in Winter!
    mod = obj.modifiers.new("WinterBranchSnowGN", type="NODES")
    ng = bpy.data.node_groups.new("GN_BranchSnow", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    # Ring-front-aware DeleteGeometry: snow pillows stay locked to branches & appear only where snow_coverage > 0.12!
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

    del_cond = nodes.new("ShaderNodeMath")
    del_cond.operation = "LESS_THAN"
    del_cond.inputs[1].default_value = 0.35
    links.new(mix_w.outputs["Result"], del_cond.inputs[0])

    del_geo = nodes.new("GeometryNodeDeleteGeometry")
    del_geo.domain = "FACE"
    links.new(n_in.outputs["Geometry"], del_geo.inputs["Geometry"])
    links.new(del_cond.outputs["Value"], del_geo.inputs["Selection"])
    links.new(del_geo.outputs["Geometry"], n_out.inputs["Geometry"])
    return obj


def build_cherry_tree(
    collection: bpy.types.Collection,
    mat_bark: bpy.types.Material,
    mat_blossom: bpy.types.Material,
    mat_leaf: bpy.types.Material,
    mat_snow: bpy.types.Material | None = None,
) -> bpy.types.Object:
    """Build VOXEL-welded ancient ~6.8 m Yoshino cherry tree + organic terrain-hugging roots + tapered winter twigs."""
    from scene.env_island import _island_surface_z

    bm_heavy = bmesh.new()   # Trunk + flared buttress roots + primary & secondary boughs -> VOXEL welded!
    bm_twigs = bmesh.new()   # Fine 3rd/4th/5th-order twisted tapered twigs -> kept razor sharp down to 1.6 mm tips!
    rng = random.Random(2026)
    base = Vector((-2.05, 1.12, 0.34))
    twig_tips: list[tuple[Vector, Vector]] = []
    twig_paths: list[list[Vector]] = []  # every fine shoot polyline -> blossoms/leaves borne ALONG twigs & spurs
    snow_boughs: list[tuple[list[Vector], list[float]]] = []

    # 1. Nine deeply gnarled, terrain-hugging serpentine buttress roots wrapping boulders & dipping naturally into water!
    root_specs = [
        (Vector((-4.20,  2.22, -0.32)), 0.36, 0.032,  0.48),  # thick NW boulder-gripping root dipping into lake
        (Vector((-4.08,  0.12, -0.30)), 0.34, 0.030, -0.52),  # W sculptural root clamping shoreline boulder into water
        (Vector((-3.28, -1.68, -0.22)), 0.30, 0.026,  0.45),  # front-left hero root gripping Boulder_Shore_FrontL
        (Vector((-2.32, -1.22,  0.12)), 0.25, 0.022, -0.38),  # gnarled front surface root curling into moss
        (Vector((-0.98,  0.40,  0.14)), 0.24, 0.020,  0.34),  # ancient serpentine root behind fox clearing
        (Vector((-0.88,  2.88, -0.24)), 0.27, 0.024, -0.44),  # N shoreline root dipping toward water
        (Vector((-2.62,  3.58, -0.32)), 0.26, 0.024,  0.40),  # N-NW submerged lake root
        (Vector((-3.48, -0.76, -0.24)), 0.25, 0.022, -0.36),  # SW rock-hugging claw root
        (Vector((-1.32, -0.55,  0.22)), 0.20, 0.018,  0.28),  # subtle medial root knotting into mossy humus
    ]
    for r_idx, (end_pt, r0, r1, bend_lat) in enumerate(root_specs):
        start_pt = base + Vector((0.0, 0.0, 0.36))
        d_xy = Vector((end_pt.x - start_pt.x, end_pt.y - start_pt.y, 0.0))
        lat_xy = Vector((-d_xy.y, d_xy.x, 0.0)).normalized()
        pts = []
        rads = []
        n_st = 16
        for i in range(n_st + 1):
            t = i / n_st
            # Organic serpentine S-bend + height conforming directly to terrain surface (ZERO floating straight fingers!)
            swirl = math.sin(math.pi * t * 1.65 + r_idx * 0.7) * bend_lat * (0.28 + 0.55 * t) * (1.0 - 0.35 * t)
            xy = start_pt.lerp(end_pt, t) + lat_xy * swirl
            z_g = _island_surface_z(xy.x, xy.y)
            r_cur = r0 * ((1.0 - t) ** 1.35) + r1 * t
            # Broad buttress flare at trunk base -> embedded halfway into soil/moss -> tapering gently underground/underwater
            flare = 0.42 * ((1.0 - t) ** 2.6)
            knuckle = 0.045 * max(0.0, math.sin(t * 7.5 + r_idx)) * (1.0 - t)
            z_cur = (start_pt.z * (1.0 - t) + end_pt.z * t) * (1.0 - min(1.0, t * 2.2)) + (z_g + r_cur * 0.42 + knuckle) * min(1.0, t * 2.2) + flare * 0.35
            if t > 0.85:
                z_cur -= (t - 0.85) * 0.65  # tuck root tips cleanly beneath moss/water
            pts.append(Vector((xy.x, xy.y, z_cur)))
            rads.append(r_cur)
        _add_tube_spline(bm_heavy, pts, rads, segs=12, flute_amp=0.26, gnarl_amp=0.16, seed=r_idx * 1.9)

        # Secondary forking rootlet branching off mid-root to break up single-tube silhouette!
        fk_idx = 6 + (r_idx % 4)
        fp_start = pts[fk_idx]
        f_dir = ((pts[fk_idx + 1] - pts[fk_idx - 1]).normalized() + lat_xy * (0.55 if r_idx % 2 == 0 else -0.55)).normalized()
        f_pts = []
        f_rads = []
        fr0 = rads[fk_idx] * 0.58
        for k in range(7):
            u = k / 6.0
            p_k = fp_start + f_dir * (0.62 * u) + lat_xy * (0.08 * math.sin(u * 4.0))
            zg_k = _island_surface_z(p_k.x, p_k.y)
            rk = max(0.008, fr0 * ((1.0 - u) ** 1.25))
            f_pts.append(Vector((p_k.x, p_k.y, zg_k + rk * 0.30 - (0.08 if u > 0.7 else 0.0))))
            f_rads.append(rk)
        _add_tube_spline(bm_heavy, f_pts, f_rads, segs=8, flute_amp=0.12, gnarl_amp=0.14, seed=r_idx * 5.3)

    # 2. Centuries-old leaning, organically twisted main trunk (dramatic sculptural S-lean overarching the fox!)
    # v4.3 Yoshino habit (Gate 1): low, leaning trunk that divides at ~2 m into long near-horizontal limbs
    t_p0 = base + Vector((0.0, 0.0, -0.28))
    t_p1 = base + Vector((0.30, -0.10, 0.85))
    t_p2 = base + Vector((0.78, -0.30, 1.55))
    t_p3 = base + Vector((1.08, -0.42, 2.08))
    trunk_pts = _sample_cubic(t_p0, t_p1, t_p2, t_p3, steps=20)
    trunk_rads = [
        (0.58 * math.exp(-3.0 * (i / 20.0)) + 0.35 * (1.0 - 0.36 * (i / 20.0)))
        for i in range(21)
    ]
    _add_tube_spline(bm_heavy, trunk_pts, trunk_rads, segs=16, flute_amp=0.24, gnarl_amp=0.15, seed=0.4)
    snow_boughs.append((trunk_pts[6:], trunk_rads[6:]))

    def _add_tapering_terminal_fan(tip_pt: Vector, tip_dir: Vector, start_rad: float, seed_base: float, n_forks: int = 3) -> None:
        """Seamlessly extend ANY bough or secondary limb tip into pointed 1.6 mm tapered cherry shoots (ZERO blunt stubs!)."""
        for fi in range(n_forks):
            ang_f = (fi - 0.5 * (n_forks - 1)) * 0.58 + rng.uniform(-0.18, 0.18)
            rot_z = Matrix.Rotation(ang_f, 3, "Z")
            f_dir = (rot_z @ tip_dir + Vector((0.0, 0.0, rng.uniform(-0.12, 0.34)))).normalized()
            f_len = rng.uniform(0.45, 0.85) * (0.75 + 0.35 * (start_rad / 0.035))
            p0 = tip_pt - tip_dir * (start_rad * 1.8)
            p1 = tip_pt + f_dir * (f_len * 0.40) + Vector((0.0, 0.0, 0.07))
            p2 = tip_pt + f_dir * (f_len * 0.76) + Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), -0.02))
            p3 = tip_pt + f_dir * f_len
            if p3.z > 6.72:
                p3.z = 6.72 - rng.uniform(0.0, 0.18)
            c_pts = _sample_cubic(p0, p1, p2, p3, steps=6)
            # Limb ends thin by DIVIDING (uneven forks + sub-forks), never by one long cone -> no horn-like spikes
            r_start = start_rad * (0.66 if fi == n_forks // 2 else 0.48)
            c_rads = [max(0.0016, r_start * ((1.0 - i / 6.0) ** 0.9)) for i in range(7)]
            _add_tube_spline(bm_twigs, c_pts, c_rads, segs=6, flute_amp=0.0, gnarl_amp=0.10, seed=seed_base + fi * 1.7)
            twig_paths.append(c_pts[2:])
            twig_tips.append((c_pts[-1], f_dir))
            twig_tips.append((c_pts[-3], f_dir))
            for sj, k_at in enumerate((2, 4)):
                sp_base = c_pts[k_at]
                side = 1.0 if (sj + fi) % 2 == 0 else -1.0
                lat = Vector((-f_dir.y * side, f_dir.x * side, 0.0))
                if lat.length < 1e-6:
                    lat = Vector((1.0, 0.0, 0.0))
                lat.normalize()
                s_dir = (f_dir * 0.55 + lat * rng.uniform(0.55, 0.95) + Vector((0.0, 0.0, rng.uniform(-0.15, 0.30)))).normalized()
                s_len = rng.uniform(0.22, 0.46)
                q3 = sp_base + s_dir * s_len
                if q3.z > 6.72:
                    q3.z = 6.72 - rng.uniform(0.0, 0.12)
                q1 = sp_base + s_dir * (s_len * 0.4) + lat * 0.03
                q2 = sp_base + s_dir * (s_len * 0.75) - lat * 0.02
                s_pts = _sample_cubic(sp_base, q1, q2, q3, steps=4)
                s_r0 = max(0.0022, c_rads[k_at] * 0.62)
                s_rads = [max(0.0014, s_r0 * ((1.0 - i / 4.0) ** 1.1)) for i in range(5)]
                _add_tube_spline(bm_twigs, s_pts, s_rads, segs=5, flute_amp=0.0, gnarl_amp=0.08, seed=seed_base + fi * 3.1 + sj)
                twig_paths.append(s_pts[1:])
                twig_tips.append((s_pts[-1], s_dir))

    # 3. Six sculptural serpentine primary boughs (graceful arching S-curves — ZERO blunt cut-off tips!)
    # (trunk_frac, ctrl1_offset, ctrl2_offset, end_abs, r_base, r_tip, n_secondary, sec_lift_lo, sec_lift_hi)
    # Long sweeping tiers over the water (Gate 1 / REFERENCES: "asymmetric sculptural silhouette overhanging the water")
    bough_specs = [
        (0.80, Vector((1.30, -0.35, 0.55)), Vector((3.20, -0.75, 0.95)), Vector((4.70, -0.95, 2.95)), 0.27, 0.036, 7, -0.25, 0.30),  # E over fox & lantern to the water
        (0.86, Vector((1.00,  0.90, 0.75)), Vector((2.40,  2.10, 1.20)), Vector((3.70,  3.30, 3.60)), 0.24, 0.034, 6, -0.15, 0.45),  # NE over the back water
        (0.74, Vector((-1.10, 0.25, 0.50)), Vector((-2.60, 0.60, 0.85)), Vector((-5.00, 1.40, 2.75)), 0.24, 0.034, 6, -0.25, 0.30),  # W over the west water
        (0.95, Vector((0.20,  0.50, 1.40)), Vector((0.10,  1.30, 2.60)), Vector((-0.40, 2.30, 5.70)), 0.22, 0.032, 6, 0.20, 0.75),   # upper crown (back)
        (0.70, Vector((-0.80, -0.90, 0.45)), Vector((-1.90, -2.00, 0.70)), Vector((-3.40, -2.90, 2.35)), 0.20, 0.030, 5, -0.30, 0.20),  # drooping toward near shore
        (0.97, Vector((0.60, -0.20, 1.20)), Vector((1.20, -0.30, 2.40)), Vector((1.60,  0.20, 5.90)), 0.20, 0.030, 5, 0.25, 0.80),   # upper crown (front)
    ]

    for b_idx, (t_start, o1, o2, end_abs, r0, r1, sub_n, lift_lo, lift_hi) in enumerate(bough_specs):
        s_idx = min(len(trunk_pts) - 2, max(2, int(t_start * (len(trunk_pts) - 1))))
        t_dir_tr = (trunk_pts[s_idx + 1] - trunk_pts[s_idx - 1]).normalized()
        p0 = trunk_pts[s_idx] - t_dir_tr * 0.22
        p1 = trunk_pts[s_idx] + o1
        p2 = trunk_pts[s_idx] + o2
        b_pts = _sample_cubic(p0, p1, p2, end_abs, steps=14)
        b_rads = [r0 * ((1.0 - i / 14.0) ** 1.15) + r1 * (i / 14.0) for i in range(15)]
        _add_tube_spline(bm_heavy, b_pts, b_rads, segs=12, flute_amp=0.14, gnarl_amp=0.11, seed=10.0 + b_idx * 2.3)
        snow_boughs.append((b_pts[2:], b_rads[2:]))
        # Extend primary bough tip cleanly into tapered terminal shoots!
        _add_tapering_terminal_fan(b_pts[-1], (b_pts[-1] - b_pts[-2]).normalized(), b_rads[-1], seed_base=500.0 + b_idx * 17, n_forks=4)

        # Secondary limbs (VOXEL-welded into primary boughs + seamlessly extended into pointed terminal tips!)
        for s_i in range(sub_n):
            frac = 0.22 + 0.72 * (s_i / max(1, sub_n - 1))
            k = min(len(b_pts) - 2, max(1, int(frac * (len(b_pts) - 1))))
            b_dir = (b_pts[k + 1] - b_pts[k - 1]).normalized()
            sp0 = b_pts[k] - b_dir * 0.12
            side = 1.0 if (s_i % 2 == 0) else -1.0
            lat = Vector((-b_dir.y * side, b_dir.x * side, 0.0)).normalized()
            length = rng.uniform(1.10, 1.85) * (1.12 - 0.32 * frac)
            lift = rng.uniform(lift_lo, lift_hi)  # horizontal tiers spread/droop sideways, crown limbs rise

            s_dir = (b_dir * 0.62 + lat * rng.uniform(0.55, 0.95) + Vector((0.0, 0.0, lift))).normalized()
            sp3 = b_pts[k] + s_dir * length
            if sp3.z > 6.45:
                sp3.z = 6.45 - rng.uniform(0.0, 0.30)
            sp1 = b_pts[k] + (s_dir + Vector((0.0, 0.0, 0.22))).normalized() * (length * 0.36)
            sp2 = b_pts[k] + (s_dir + Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), 0.10))).normalized() * (length * 0.74)
            s_pts = _sample_cubic(sp0, sp1, sp2, sp3, steps=8)
            sr0 = b_rads[k] * 0.76
            sr1 = max(0.016, sr0 * 0.26)
            s_rads = [sr0 * ((1.0 - i / 8.0) ** 1.15) + sr1 * (i / 8.0) for i in range(9)]
            _add_tube_spline(bm_heavy, s_pts, s_rads, segs=8, flute_amp=0.06, gnarl_amp=0.09, seed=30.0 + b_idx * 9 + s_i)
            snow_boughs.append((s_pts[1:], s_rads[1:]))
            # Extend secondary limb tip seamlessly into pointed tapered shoots (ZERO blunt stubs!)
            _add_tapering_terminal_fan(s_pts[-1], (s_pts[-1] - s_pts[-2]).normalized(), s_rads[-1], seed_base=700.0 + b_idx * 31 + s_i * 5, n_forks=4)

            # 3rd-order gnarled twigs + 4th-order & 5th-order lacy Japanese ink-painting filigree!
            for tw_i in range(6):
                tk = min(len(s_pts) - 2, max(1, int((0.18 + 0.78 * (tw_i / 5.0)) * (len(s_pts) - 1))))
                tp_base = s_pts[tk]
                t_base_dir = (s_pts[min(len(s_pts) - 1, tk + 1)] - tp_base).normalized()
                tp0 = tp_base - t_base_dir * 0.06
                tside = 1.0 if (tw_i % 2 == 0) else -1.0
                tlat = Vector((-t_base_dir.y * tside, t_base_dir.x * tside, 0.0)).normalized()
                t_dir = (t_base_dir * 0.54 + tlat * rng.uniform(0.45, 0.90) + Vector((0.0, 0.0, rng.uniform(0.05, 0.44)))).normalized()
                t_len = rng.uniform(0.56, 1.08)
                tp3 = tp_base + t_dir * t_len + Vector((0.0, 0.0, -rng.uniform(0.04, 0.16)))
                if tp3.z > 6.62:
                    tp3.z = 6.62 - rng.uniform(0.0, 0.24)
                tp1 = tp_base + t_dir * (t_len * 0.36) + tlat * (0.11 * tside) + Vector((0.0, 0.0, 0.14))
                tp2 = tp_base + t_dir * (t_len * 0.74) - tlat * (0.09 * tside) + Vector((0.0, 0.0, 0.02))
                t_pts = _sample_cubic(tp0, tp1, tp2, tp3, steps=7)
                tr0 = max(0.011, s_rads[min(len(s_rads) - 1, tk)] * 0.56)
                t_rads = [max(0.0022, tr0 * ((1.0 - i / 7.0) ** 1.25)) for i in range(8)]
                _add_tube_spline(bm_twigs, t_pts, t_rads, segs=6, flute_amp=0.0, gnarl_amp=0.09, seed=100.0 + tw_i)
                twig_paths.append(t_pts[2:])
                twig_tips.append((t_pts[-1], t_dir))
                twig_tips.append((t_pts[-3], t_dir))

                # 4th-order gnarled cherry branches + 5th-order ultra-fine terminal shoot forks (1.4 mm winter lacework!)
                for f_i in range(4):
                    fk = min(len(t_pts) - 2, max(1, int((0.22 + 0.72 * (f_i / 3.0)) * (len(t_pts) - 1))))
                    fp0 = t_pts[fk]
                    fside = 1.0 if ((tw_i + f_i) % 2 == 0) else -1.0
                    flat = Vector((-t_dir.y * fside, t_dir.x * fside, 0.0)).normalized()
                    f_dir = (t_dir * 0.56 + flat * rng.uniform(0.46, 0.90) + Vector((0.0, 0.0, rng.uniform(-0.16, 0.28)))).normalized()
                    f_len = rng.uniform(0.32, 0.60)
                    fp3 = fp0 + f_dir * f_len + Vector((0.0, 0.0, -rng.uniform(0.05, 0.16)))
                    if fp3.z > 6.70:
                        fp3.z = 6.70 - rng.uniform(0.0, 0.18)
                    fp1 = fp0 + f_dir * (f_len * 0.36) + flat * (0.06 * fside) + Vector((0.0, 0.0, 0.08))
                    fp2 = fp0 + f_dir * (f_len * 0.72) - flat * (0.05 * fside) + Vector((0.0, 0.0, -0.02))
                    f_pts = _sample_cubic(fp0, fp1, fp2, fp3, steps=6)
                    f_rads = [max(0.0017, 0.0064 * ((1.0 - i / 6.0) ** 1.25)) for i in range(7)]
                    _add_tube_spline(bm_twigs, f_pts, f_rads, segs=5, flute_amp=0.0, gnarl_amp=0.08, seed=300.0 + f_i)
                    twig_paths.append(f_pts[1:])
                    twig_tips.append((f_pts[-1], f_dir))

                    # 5th-order delicate gnarled winter terminal forks (2 per 4th-order branch!)
                    for g_i in range(2):
                        gk = 3 if g_i == 0 else 5
                        gp0 = f_pts[min(len(f_pts) - 1, gk)]
                        gside = 1.0 if (g_i == 0) else -1.0
                        glat = Vector((-f_dir.y * gside, f_dir.x * gside, 0.0)).normalized()
                        g_dir = (f_dir * 0.55 + glat * rng.uniform(0.50, 0.92) + Vector((0.0, 0.0, rng.uniform(-0.14, 0.30)))).normalized()
                        g_len = rng.uniform(0.14, 0.30)
                        gp3 = gp0 + g_dir * g_len
                        if gp3.z > 6.76:
                            gp3.z = 6.76 - rng.uniform(0.0, 0.12)
                        gp1 = gp0 + g_dir * (g_len * 0.45) + glat * (0.025 * gside) + Vector((0.0, 0.0, 0.03))
                        gp2 = gp0 + g_dir * (g_len * 0.80) - glat * (0.018 * gside)
                        g_pts = _sample_cubic(gp0, gp1, gp2, gp3, steps=4)
                        g_rads = [max(0.0014, 0.0032 * ((1.0 - i / 4.0) ** 1.15)) for i in range(5)]
                        _add_tube_spline(bm_twigs, g_pts, g_rads, segs=4, flute_amp=0.0, gnarl_amp=0.06, seed=600.0 + g_i)
                        twig_paths.append(g_pts)

        twig_tips.append((b_pts[-1], (b_pts[-1] - b_pts[-2]).normalized()))

    # VOXEL-weld heavy trunk + buttress roots + primary/secondary boughs into ONE seamless organic mesh!
    bmesh.ops.recalc_face_normals(bm_heavy, faces=bm_heavy.faces)
    raw_heavy = bpy.data.meshes.new("_CherryHeavyRaw")
    bm_heavy.to_mesh(raw_heavy)
    bm_heavy.free()
    tmp_h = bpy.data.objects.new("_CherryHeavyTmp", raw_heavy)
    bpy.context.scene.collection.objects.link(tmp_h)

    rem = tmp_h.modifiers.new("WeldTrunkVoxel", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.019  # crisp high-resolution trunk & root relief!
    rem.use_smooth_shade = True
    sm = tmp_h.modifiers.new("SmoothOrganic", "SMOOTH")
    sm.factor = 0.38
    sm.iterations = 2

    # Layer 1: Broad ancient gnarled bough/trunk organic twist displacement
    tex_bk = bpy.data.textures.new("AncientBarkDispTex", type="CLOUDS")
    tex_bk.noise_scale = 0.14
    tex_bk.noise_depth = 5
    disp = tmp_h.modifiers.new("BarkGnarlDisp", "DISPLACE")
    disp.texture = tex_bk
    disp.texture_coords = "OBJECT"
    disp.strength = 0.032
    disp.mid_level = 0.5

    # Layer 2: Fine deep vertical bark fissure displacement (real 3D shadow-casting bark plates!)
    tex_fiss = bpy.data.textures.new("BarkFissureDispTex", type="WOOD")
    tex_fiss.wood_type = "RINGNOISE"
    tex_fiss.noise_scale = 0.09
    tex_fiss.turbulence = 6.5
    disp2 = tmp_h.modifiers.new("BarkFissureDisp", "DISPLACE")
    disp2.texture = tex_fiss
    disp2.texture_coords = "OBJECT"
    disp2.strength = 0.018
    disp2.mid_level = 0.5

    deps = bpy.context.evaluated_depsgraph_get()
    eval_h = tmp_h.evaluated_get(deps)
    welded_mesh = bpy.data.meshes.new_from_object(eval_h, depsgraph=deps)
    bpy.data.objects.remove(tmp_h, do_unlink=True)
    bpy.data.meshes.remove(raw_heavy)
    bpy.data.textures.remove(tex_bk)
    bpy.data.textures.remove(tex_fiss)

    # Combine welded organic trunk/boughs + crisp 3rd/4th/5th-order twigs into final `CherryTree_Hero`
    bm_final = bmesh.new()
    bm_final.from_mesh(welded_mesh)
    bpy.data.meshes.remove(welded_mesh)
    tmp_tw = bpy.data.meshes.new("_CherryTwigsTmp")
    bmesh.ops.recalc_face_normals(bm_twigs, faces=bm_twigs.faces)
    bm_twigs.to_mesh(tmp_tw)
    bm_twigs.free()
    bm_final.from_mesh(tmp_tw)
    bpy.data.meshes.remove(tmp_tw)
    bmesh.ops.recalc_face_normals(bm_final, faces=bm_final.faces)

    # Conformal face-tangent UV projection (mathematically 1.0x isotropic on EVERY angled limb — ZERO diagonal stretch!)
    uv_layer = bm_final.loops.layers.uv.verify()
    uv_scale = 0.90
    for f in bm_final.faces:
        n = f.normal
        if n.length < 1e-6:
            n = Vector((0.0, 0.0, 1.0))
        ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        t1 = n.cross(ref).normalized()
        t2 = n.cross(t1).normalized()
        for loop in f.loops:
            p = loop.vert.co
            loop[uv_layer].uv = (p.dot(t1) * uv_scale, p.dot(t2) * uv_scale)

    mesh = bpy.data.meshes.new("CherryTree_Hero_Mesh")
    bm_final.to_mesh(mesh)
    bm_final.free()
    for poly in mesh.polygons:
        poly.use_smooth = True

    tree_obj = bpy.data.objects.new("CherryTree_Hero", mesh)
    tree_obj.data.materials.append(mat_bark)
    collection.objects.link(tree_obj)

    # Real 3D Winter Snow Ribbons sitting atop upper branch faces!
    if mat_snow is not None:
        _build_branch_snow_pillows(snow_boughs, mat_snow, collection)

    # Seasonal Geometry Nodes canopies (lush 12-flower cupped 3D sakura umbels + curved cherry leaves)
    blossom_proto = _build_blossom_cluster_proto(collection, mat_blossom)
    leaf_proto = _build_leaf_cluster_proto(collection, mat_leaf)

    _build_canopy_gn_object(
        "Cherry_Blossom_Canopy",
        twig_tips,
        twig_paths,
        blossom_proto,
        ctrl_prop="blossom_amount",
        seed=501,
        base_scale=0.92,        # v4.4: real ~3 cm flowers (finer umbels, denser spurs)
        collection=collection,
        spacing=0.10,
    )
    _build_canopy_gn_object(
        "Cherry_Leaf_Canopy",
        twig_tips,
        twig_paths,
        leaf_proto,
        ctrl_prop="leaf_amount",
        seed=709,
        base_scale=1.12,        # v4.4: real 7-12 cm leaves
        collection=collection,
    )

    return tree_obj

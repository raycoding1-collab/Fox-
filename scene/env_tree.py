#!/usr/bin/env python3
"""Ancient sculptural Yoshino cherry tree (~6.8 m) with roots gripping boulders/water & seasonal Geometry Nodes canopy.

Built deterministically as clean manifold quad-tube splines so:
- The bare winter silhouette looks centuries old and sculptural on its own.
- Geometry hygiene (A8) passes with 0 non-manifold edges and 0 flipped normals.
- Spring blossoms, Summer emerald leaves, Autumn crimson foliage, and Winter bare snow-lined
  branches are driven frame-purely by `SeasonController` with zero popping.
"""

from __future__ import annotations

import math
import random
import bpy
import bmesh
from mathutils import Matrix, Vector, noise


def _add_tube_spline(
    bm: bmesh.types.BMesh,
    pts: list[Vector],
    radii: list[float],
    segs: int = 8,
    flute_amp: float = 0.0,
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
            # Organic ancient trunk bark fluting & gnarl near base
            flute = 1.0 + flute_amp * (1.0 - 0.55 * t_frac) * math.sin(4.0 * ang + t_frac * 6.5 + seed)
            gnarl = 1.0 + 0.13 * noise.noise(pt * 1.85 + Vector((seed, s * 0.35, 0.0)))
            r_eff = max(0.005, rad * flute * gnarl)
            offset = (n * math.cos(ang) + b * math.sin(ang)) * r_eff
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    # Cap start
    bm.faces.new(list(reversed(rings[0])))
    # Quad strip along tube
    for k in range(len(rings) - 1):
        ra, rb = rings[k], rings[k + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
    # Cap end
    bm.faces.new(rings[-1])


def _sample_cubic(p0: Vector, p1: Vector, p2: Vector, p3: Vector, steps: int) -> list[Vector]:
    out = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        pt = (mt**3) * p0 + 3.0 * (mt**2) * t * p1 + 3.0 * mt * (t**2) * p2 + (t**3) * p3
        out.append(pt)
    return out


def _build_blossom_cluster_proto(collection: bpy.types.Collection, mat_blossom: bpy.types.Material) -> bpy.types.Object:
    """Create a 5-flower sculptural Yoshino cherry blossom cluster prototype (~0.16 m across)."""
    bm = bmesh.new()
    rng = random.Random(101)
    # 7 five-petal blossoms arranged organically in a small spray
    flower_centers = [
        (0.0, 0.0, 0.03),
        (0.055, 0.03, 0.01),
        (-0.052, 0.035, 0.015),
        (0.025, -0.055, 0.005),
        (-0.045, -0.04, 0.02),
        (0.075, -0.015, -0.01),
        (-0.015, 0.068, 0.025),
    ]
    for fx, fy, fz in flower_centers:
        c = Vector((fx, fy, fz))
        rot_tilt = Matrix.Rotation(rng.uniform(-0.55, 0.55), 4, "X") @ Matrix.Rotation(rng.uniform(0.0, 6.28), 4, "Z")
        for p_idx in range(5):
            ang = 2.0 * math.pi * p_idx / 5.0
            pm = Matrix.Translation(c) @ rot_tilt @ Matrix.Rotation(ang, 4, "Z")
            # Closed thin convex petal diamond (manifold thin double-sided pyramid/wedge)
            bmesh.ops.create_icosphere(
                bm,
                subdivisions=1,
                radius=1.0,
                matrix=pm @ Matrix.Translation((0.024, 0.0, 0.004)) @ Matrix.Diagonal((0.024, 0.016, 0.0035, 1.0)),
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Blossom_Cluster_Proto_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("Blossom_Cluster_Proto", mesh)
    obj.data.materials.append(mat_blossom)
    obj.hide_render = True
    obj.hide_viewport = True
    collection.objects.link(obj)
    return obj


def _build_leaf_cluster_proto(collection: bpy.types.Collection, mat_leaf: bpy.types.Material) -> bpy.types.Object:
    """Create a 7-leaf Japanese cherry foliage sprig prototype (~0.24 m across)."""
    bm = bmesh.new()
    rng = random.Random(202)
    leaf_specs = [
        ((0.0, 0.0, 0.02), 0.0, 0.25, 1.0),
        ((0.065, 0.04, 0.01), 0.7, 0.32, 0.95),
        ((-0.065, 0.045, 0.015), 2.3, 0.28, 0.92),
        ((0.055, -0.055, 0.00), -0.8, 0.35, 0.88),
        ((-0.055, -0.05, 0.005), -2.4, 0.30, 0.90),
        ((0.01, 0.085, 0.025), 1.55, 0.22, 0.85),
        ((-0.01, -0.08, -0.005), -1.55, 0.38, 0.85),
    ]
    for pos, yaw, pitch, sc in leaf_specs:
        lm = (
            Matrix.Translation(pos)
            @ Matrix.Rotation(yaw + rng.uniform(-0.2, 0.2), 4, "Z")
            @ Matrix.Rotation(pitch, 4, "Y")
            @ Matrix.Diagonal((0.055 * sc, 0.026 * sc, 0.003, 1.0))
        )
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=lm)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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
    proto_obj: bpy.types.Object,
    ctrl_prop: str,
    seed: int,
    base_scale: float,
    collection: bpy.types.Collection,
) -> bpy.types.Object:
    """Create a Geometry Nodes instanced canopy driven frame-purely by SeasonController."""
    rng = random.Random(seed)
    verts = []
    for tip_pos, tip_dir in twig_points:
        # Lush billowing cloud tightly anchored to real twigs (zero detached floating tufts!)
        for _ in range(14):
            jitter = Vector((
                max(-0.34, min(0.34, rng.gauss(0.0, 0.19))),
                max(-0.34, min(0.34, rng.gauss(0.0, 0.19))),
                max(-0.22, min(0.28, rng.gauss(0.05, 0.14))),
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
    n_in.location = (-800, 0)
    n_out = nodes.new("NodeGroupOutput")
    n_out.location = (600, 0)

    obj_info = nodes.new("GeometryNodeObjectInfo")
    obj_info.location = (-500, -240)
    obj_info.inputs["Object"].default_value = proto_obj

    rand_rot = nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-0.5, -0.5, 0.0)
    rand_rot.inputs["Max"].default_value = (0.5, 0.5, 6.283)
    rand_rot.inputs["Seed"].default_value = seed
    rand_rot.location = (-500, -40)

    rand_sc = nodes.new("FunctionNodeRandomValue")
    rand_sc.data_type = "FLOAT"
    rand_sc.inputs["Min"].default_value = base_scale * 0.78
    rand_sc.inputs["Max"].default_value = base_scale * 1.48
    rand_sc.inputs["Seed"].default_value = seed + 17
    rand_sc.location = (-500, 180)

    from scene.season_controller import keyframe_season_value

    # Spatial ring-front canopy scaling: inside expanding ring -> to_*, outside -> from_*!
    pos_in = nodes.new("GeometryNodeInputPosition")
    pos_in.location = (-800, 560)
    sep_p = nodes.new("ShaderNodeSeparateXYZ")
    sep_p.location = (-620, 560)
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

    sub_r = nodes.new("ShaderNodeMath")
    sub_r.operation = "SUBTRACT"
    links.new(f_rad.outputs[0], sub_r.inputs[0])
    links.new(dist_f.outputs["Value"], sub_r.inputs[1])

    ring_mask = nodes.new("ShaderNodeMapRange")
    ring_mask.interpolation_type = "SMOOTHSTEP"
    ring_mask.clamp = True
    ring_mask.inputs["From Min"].default_value = -0.8
    ring_mask.inputs["From Max"].default_value = 0.8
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
    sc_mul.location = (-220, 220)
    links.new(rand_sc.outputs["Value"], sc_mul.inputs[0])
    links.new(season_mix.outputs["Result"], sc_mul.inputs[1])

    scene_time = nodes.new("GeometryNodeInputSceneTime")
    scene_time.location = (-500, 520)

    phase = nodes.new("ShaderNodeMath")
    phase.operation = "ADD"
    phase.location = (-140, 560)
    links.new(scene_time.outputs["Seconds"], phase.inputs[0])
    links.new(sep_p.outputs["X"], phase.inputs[1])

    sway_sin = nodes.new("ShaderNodeMath")
    sway_sin.operation = "SINE"
    sway_sin.location = (40, 560)
    links.new(phase.outputs["Value"], sway_sin.inputs[0])

    wind_raw = nodes.new("ShaderNodeValue")
    wind_raw.location = (-140, 400)
    keyframe_season_value(wind_raw.outputs[0], "wind_strength")

    wind_scaled = nodes.new("ShaderNodeMath")
    wind_scaled.operation = "MULTIPLY"
    wind_scaled.inputs[1].default_value = 0.045
    wind_scaled.location = (40, 400)
    links.new(wind_raw.outputs[0], wind_scaled.inputs[0])

    sway_amp = nodes.new("ShaderNodeMath")
    sway_amp.operation = "MULTIPLY"
    sway_amp.location = (220, 500)
    links.new(sway_sin.outputs["Value"], sway_amp.inputs[0])
    links.new(wind_scaled.outputs["Value"], sway_amp.inputs[1])

    sway_vec = nodes.new("ShaderNodeCombineXYZ")
    sway_vec.location = (380, 500)
    links.new(sway_amp.outputs["Value"], sway_vec.inputs["X"])
    links.new(sway_amp.outputs["Value"], sway_vec.inputs["Z"])

    set_pos = nodes.new("GeometryNodeSetPosition")
    set_pos.location = (-80, 20)
    links.new(n_in.outputs["Geometry"], set_pos.inputs["Geometry"])
    links.new(sway_vec.outputs["Vector"], set_pos.inputs["Offset"])

    inst = nodes.new("GeometryNodeInstanceOnPoints")
    inst.location = (240, 20)
    links.new(set_pos.outputs["Geometry"], inst.inputs["Points"])
    links.new(obj_info.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(sc_mul.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])

    return obj


def build_cherry_tree(
    collection: bpy.types.Collection,
    mat_bark: bpy.types.Material,
    mat_blossom: bpy.types.Material,
    mat_leaf: bpy.types.Material,
) -> bpy.types.Object:
    """Build ancient ~6.8 m Yoshino cherry tree (`CherryTree_Hero`) + seasonal Geometry Nodes canopy."""
    bm = bmesh.new()
    rng = random.Random(2026)
    base = Vector((-2.05, 1.15, 0.36))
    twig_tips: list[tuple[Vector, Vector]] = []

    # 1. Seven thick gnarled buttress roots gripping island boulders & dipping into the shallow lake
    root_targets = [
        (Vector((-3.85,  2.35, -0.18)), 0.24, 0.045),  # dips into NW water edge
        (Vector((-3.75,  0.25, -0.15)), 0.23, 0.040),  # dips into W water edge
        (Vector((-2.65, -1.20,  0.16)), 0.21, 0.035),  # grips front-left mossy boulders
        (Vector((-0.95,  0.35,  0.28)), 0.20, 0.032),  # snakes behind fox clearing
        (Vector((-0.85,  2.85,  0.04)), 0.22, 0.042),  # reaches toward N shoreline
        (Vector((-2.35,  3.55, -0.22)), 0.20, 0.038),  # dips into N lake edge
        (Vector((-1.40,  1.65,  0.22)), 0.18, 0.030),  # grips rear boulder
    ]
    for r_idx, (end_pt, r0, r1) in enumerate(root_targets):
        start_pt = base + Vector((0.0, 0.0, 0.45))
        mid1 = start_pt.lerp(end_pt, 0.33) + Vector((0.0, 0.0, 0.24))
        mid2 = start_pt.lerp(end_pt, 0.68) + Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), 0.10))
        pts = _sample_cubic(start_pt, mid1, mid2, end_pt, steps=10)
        rads = [r0 * (1.0 - t) ** 0.8 + r1 * t for t in [i / 10.0 for i in range(11)]]
        _add_tube_spline(bm, pts, rads, segs=8, flute_amp=0.18, seed=r_idx * 1.7)

    # 2. Centuries-old leaning, arching sculptural main trunk (leaning right & slightly forward over the fox!)
    t_p0 = base + Vector((0.0, 0.0, -0.18))
    t_p1 = base + Vector((0.35, -0.10, 1.05))
    t_p2 = base + Vector((1.05, -0.35, 2.05))
    t_p3 = base + Vector((1.72, -0.58, 2.95))  # crown fork extending cleanly inside bough collar
    trunk_pts = _sample_cubic(t_p0, t_p1, t_p2, t_p3, steps=18)
    trunk_rads = [0.48 * (1.0 - 0.50 * (i / 18.0)) ** 0.88 for i in range(19)]
    _add_tube_spline(bm, trunk_pts, trunk_rads, segs=16, flute_amp=0.22, seed=0.4)

    # 3. Five sculptural primary boughs anchored deep inside the main trunk fork (ZERO subsurf seam gaps!)
    # (start_t_on_trunk, p1_off, p2_off, end_pt, r_start, r_end, sub_count)
    bough_specs = [
        # Hero overarching lakeward bough — sweeps low and dramatically across fox out over jade water
        (0.84, Vector((1.25, -0.25, 0.78)), Vector((2.65, -0.40, 0.62)), Vector((4.25, -0.55, 3.05)), 0.25, 0.044, 6),
        # High dramatic central arching crown bough — sets ~6.75 m total height (A11 target 6.8 m)
        (0.88, Vector((0.70,  0.15, 1.38)), Vector((1.95, -0.10, 2.65)), Vector((3.20, -0.35, 6.20)), 0.23, 0.038, 6),
        # Upper-left sculptural counter-balance bough
        (0.78, Vector((-0.85,  0.45, 1.18)), Vector((-1.95,  0.75, 2.25)), Vector((-3.25,  1.05, 5.75)), 0.22, 0.036, 5),
        # Rear-north arching bough framing the mountain vista
        (0.82, Vector((0.35,  1.15, 1.08)), Vector((1.10,  2.35, 1.85)), Vector((1.95,  3.55, 4.95)), 0.20, 0.034, 5),
        # Front-left low dramatic branch framing foreground shoreline
        (0.68, Vector((-0.65, -0.95, 0.78)), Vector((-1.55, -1.95, 1.25)), Vector((-2.45, -2.85, 3.65)), 0.19, 0.032, 4),
    ]

    for b_idx, (t_start, o1, o2, end_abs, r0, r1, sub_n) in enumerate(bough_specs):
        s_idx = min(len(trunk_pts) - 2, max(1, int(t_start * (len(trunk_pts) - 1))))
        # Embed start point cleanly 18 cm backward along trunk centerline so collar welds seamlessly!
        t_dir_tr = (trunk_pts[s_idx + 1] - trunk_pts[s_idx - 1]).normalized()
        p0 = trunk_pts[s_idx] - t_dir_tr * 0.18
        p1 = trunk_pts[s_idx] + o1
        p2 = trunk_pts[s_idx] + o2
        b_pts = _sample_cubic(p0, p1, p2, end_abs, steps=14)
        b_rads = [r0 * (1.0 - i / 14.0) + r1 * (i / 14.0) for i in range(15)]
        _add_tube_spline(bm, b_pts, b_rads, segs=12, flute_amp=0.14, seed=10.0 + b_idx * 2.3)

        # Secondary limbs branching organically off each primary bough (also embedded 10cm inside bough!)
        for s_i in range(sub_n):
            frac = 0.26 + 0.68 * (s_i / max(1, sub_n - 1))
            k = min(len(b_pts) - 2, max(1, int(frac * (len(b_pts) - 1))))
            b_dir = (b_pts[k + 1] - b_pts[k - 1]).normalized()
            sp0 = b_pts[k] - b_dir * 0.10
            side = 1.0 if (s_i % 2 == 0) else -1.0
            lat = Vector((-b_dir.y * side, b_dir.x * side, 0.0)).normalized()
            length = rng.uniform(1.15, 1.95) * (1.15 - 0.35 * frac)
            lift = rng.uniform(0.32, 0.88) if (b_idx != 0 or s_i < 3) else rng.uniform(0.05, 0.42)

            s_dir = (b_dir * 0.65 + lat * rng.uniform(0.55, 0.95) + Vector((0.0, 0.0, lift))).normalized()
            sp3 = b_pts[k] + s_dir * length
            if sp3.z > 6.72:
                sp3.z = 6.72 - rng.uniform(0.0, 0.25)
            sp1 = b_pts[k] + (s_dir + Vector((0.0, 0.0, 0.22))).normalized() * (length * 0.35)
            sp2 = b_pts[k] + (s_dir + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 0.12))).normalized() * (length * 0.72)
            s_pts = _sample_cubic(sp0, sp1, sp2, sp3, steps=8)
            sr0 = b_rads[k] * 0.76
            sr1 = max(0.015, sr0 * 0.24)
            s_rads = [sr0 * (1.0 - i / 8.0) + sr1 * (i / 8.0) for i in range(9)]
            _add_tube_spline(bm, s_pts, s_rads, segs=8, flute_amp=0.07, seed=30.0 + b_idx * 9 + s_i)

            twig_tips.append((s_pts[-1], (s_pts[-1] - s_pts[-2]).normalized()))
            twig_tips.append((s_pts[-3], (s_pts[-3] - s_pts[-4]).normalized()))

            # Tertiary fine gnarled twigs for lacy Japanese cherry silhouette
            for tw_i in range(3):
                tk = 3 + tw_i * 2
                tp_base = s_pts[min(len(s_pts) - 2, tk)]
                t_base_dir = (s_pts[min(len(s_pts) - 1, tk + 1)] - tp_base).normalized()
                tp0 = tp_base - t_base_dir * 0.05
                tside = 1.0 if (tw_i % 2 == 0) else -1.0
                tlat = Vector((-t_base_dir.y * tside, t_base_dir.x * tside, 0.0)).normalized()
                t_dir = (t_base_dir * 0.55 + tlat * rng.uniform(0.45, 0.85) + Vector((0.0, 0.0, rng.uniform(0.15, 0.55)))).normalized()
                t_len = rng.uniform(0.55, 0.98)
                tp3 = tp_base + t_dir * t_len
                if tp3.z > 6.76:
                    tp3.z = 6.76 - rng.uniform(0.0, 0.18)
                tp1 = tp_base + t_dir * (t_len * 0.45) + Vector((0.0, 0.0, 0.08))
                tp2 = tp_base + t_dir * (t_len * 0.78) + Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0.04))
                t_pts = _sample_cubic(tp0, tp1, tp2, tp3, steps=5)
                tr0 = s_rads[min(len(s_rads) - 1, tk)] * 0.72
                t_rads = [max(0.007, tr0 * (1.0 - 0.72 * (i / 5.0))) for i in range(6)]
                _add_tube_spline(bm, t_pts, t_rads, segs=6, flute_amp=0.0, seed=100.0 + tw_i)
                twig_tips.append((t_pts[-1], t_dir))
                twig_tips.append((t_pts[-2], t_dir))
                twig_tips.append((t_pts[-3], t_dir))

        # Add terminal twigs on primary bough tip
        twig_tips.append((b_pts[-1], (b_pts[-1] - b_pts[-2]).normalized()))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("CherryTree_Hero_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True

    tree_obj = bpy.data.objects.new("CherryTree_Hero", mesh)
    tree_obj.data.materials.append(mat_bark)
    sub = tree_obj.modifiers.new(name="SmoothBarkSubsurf", type="SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    collection.objects.link(tree_obj)

    # Seasonal Geometry Nodes canopies (Spring blossoms + Summer/Autumn leaves)
    blossom_proto = _build_blossom_cluster_proto(collection, mat_blossom)
    leaf_proto = _build_leaf_cluster_proto(collection, mat_leaf)

    _build_canopy_gn_object(
        "Cherry_Blossom_Canopy",
        twig_tips,
        blossom_proto,
        ctrl_prop="blossom_amount",
        seed=501,
        base_scale=1.35,
        collection=collection,
    )
    _build_canopy_gn_object(
        "Cherry_Leaf_Canopy",
        twig_tips,
        leaf_proto,
        ctrl_prop="leaf_amount",
        seed=709,
        base_scale=1.45,
        collection=collection,
    )

    return tree_obj

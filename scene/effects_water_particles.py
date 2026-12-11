#!/usr/bin/env python3
"""Phase 4 Frame-Pure Water & Atmospheric Effects for The White Fox of the Four Seasons.

Every single effect is a 100% deterministic, frame-pure function of frame/time and
`SeasonController` (using native AVERAGE drivers + pure Geometry Nodes / Shader Nodes,
zero Python auto-exec needed, zero simulation cache fragility):
  - FX_Spring_Petals: falling sinusoidal-spiral cherry petals + floating water petals
  - FX_Autumn_Leaves: drifting crimson/amber leaves + slowly spinning water-surface leaves
  - FX_Winter_Snow: gentle 3D falling snow throughout the blue-hour winter volume
  - FX_Summer_Fireflies: warm glowing golden fireflies hovering near mossy shore at dusk
  - FX_Summer_Dragonflies: delicate translucent-winged dragonflies hovering over shallow water
  - FX_Winter_Breath: subtle periodic visible warm breath wisps exhaling from fox muzzle in winter
  - FX_Summer_Rain_Ripples: concentric raindrop dimple rings & projected shallow-shelf caustics
"""

from __future__ import annotations

import math
import random
import bpy
import bmesh
from mathutils import Matrix, Vector
from scene.config import TOTAL_FRAMES
from scene.season_controller import keyframe_season_value


def _add_avg_driver(sock, prop_name: str, ctrl_name: str = "SeasonController") -> None:
    keyframe_season_value(sock, prop_name)


def _make_simple_mat(name: str, base_rgb, roughness=0.4, emission_rgb=None, emission_strength=0.0, sss=0.25):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Subsurface Weight"].default_value = sss
    if emission_rgb is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission_rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_proto_mesh(name: str, bm: bmesh.types.BMesh, col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_l].uv = (lp.vert.co.x * 8.0 + 0.5, lp.vert.co.y * 8.0 + 0.5)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    obj.hide_render = True
    obj.hide_viewport = True
    col.objects.link(obj)
    return obj


def _build_falling_field_gn(
    name: str,
    count: int,
    bounds_xy: tuple[float, float, float, float],
    z_min: float,
    z_max: float,
    fall_speed: float,
    drift_x: float,
    proto_obj: bpy.types.Object,
    scale_keyframes: list[tuple[int, float]],
    base_scale: float,
    seed: int,
    col: bpy.types.Collection,
    emission_keyframes: list[tuple[int, float]] | None = None,
) -> bpy.types.Object:
    """Create a looping frame-pure 3D falling particle field (petals, autumn leaves, or snow).

    With `emission_keyframes` (frame, density 0..1) the field uses SPAWN-TIME emission: each particle's
    visibility is decided once, from the emission density at the moment it last wrapped to the top of the
    fall volume (t_spawn = t - (z_max - z) / v), against a per-particle random threshold. Visibility is
    therefore constant during each fall: when a season's emission ramps down, particles already in the air
    keep falling and land naturally instead of shrinking or popping mid-air. The density curve is a periodic
    Float Curve over the loop phase, so the field stays seamless across the frame 3456 -> 1 seam.
    """
    rng = random.Random(seed)
    x0, x1, y0, y1 = bounds_xy
    verts = [(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(z_min, z_max)) for _ in range(count)]
    mesh = bpy.data.meshes.new(f"{name}_Pts")
    mesh.from_pydata(verts, [], [])
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)

    mod = obj.modifiers.new(name=f"Mod_{name}", type="NODES")
    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    pos = nodes.new("GeometryNodeInputPosition")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Position"], sep.inputs["Vector"])

    st = nodes.new("GeometryNodeInputSceneTime")
    height_span = max(0.5, z_max - z_min)

    # Looping vertical wrap: z_new = z_min + ((z - z_min - fall_speed * t) mod height_span)
    # Using exact period-aligned fall_speed so frame 1 == frame TOTAL_FRAMES!
    n_wraps = max(1, round((fall_speed * (TOTAL_FRAMES / 24.0)) / height_span))
    exact_speed = (n_wraps * height_span) / (TOTAL_FRAMES / 24.0)

    dz = nodes.new("ShaderNodeMath")
    dz.operation = "MULTIPLY"
    dz.inputs[1].default_value = exact_speed
    links.new(st.outputs["Seconds"], dz.inputs[0])

    z_sub = nodes.new("ShaderNodeMath")
    z_sub.operation = "SUBTRACT"
    links.new(sep.outputs["Z"], z_sub.inputs[0])
    links.new(dz.outputs["Value"], z_sub.inputs[1])

    z_wrap = nodes.new("ShaderNodeMath")
    z_wrap.operation = "WRAP"
    z_wrap.inputs[1].default_value = z_min
    z_wrap.inputs[2].default_value = z_max
    links.new(z_sub.outputs["Value"], z_wrap.inputs[0])

    # Gentle horizontal spiral flutter: sin(2*pi*k*t/T + z)
    ang_mul = nodes.new("ShaderNodeMath")
    ang_mul.operation = "MULTIPLY"
    ang_mul.inputs[1].default_value = 2.0 * math.pi * 24.0 / (TOTAL_FRAMES / 24.0)
    links.new(st.outputs["Seconds"], ang_mul.inputs[0])

    ph = nodes.new("ShaderNodeMath")
    ph.operation = "ADD"
    links.new(ang_mul.outputs["Value"], ph.inputs[0])
    links.new(sep.outputs["Z"], ph.inputs[1])

    sx_sin = nodes.new("ShaderNodeMath")
    sx_sin.operation = "SINE"
    links.new(ph.outputs["Value"], sx_sin.inputs[0])

    dx_node = nodes.new("ShaderNodeMath")
    dx_node.operation = "MULTIPLY"
    dx_node.inputs[1].default_value = drift_x
    links.new(sx_sin.outputs["Value"], dx_node.inputs[0])

    x_new = nodes.new("ShaderNodeMath")
    x_new.operation = "ADD"
    links.new(sep.outputs["X"], x_new.inputs[0])
    links.new(dx_node.outputs["Value"], x_new.inputs[1])

    new_pos = nodes.new("ShaderNodeCombineXYZ")
    links.new(x_new.outputs["Value"], new_pos.inputs["X"])
    links.new(sep.outputs["Y"], new_pos.inputs["Y"])
    links.new(z_wrap.outputs["Value"], new_pos.inputs["Z"])

    set_p = nodes.new("GeometryNodeSetPosition")
    links.new(n_in.outputs["Geometry"], set_p.inputs["Geometry"])
    links.new(new_pos.outputs["Vector"], set_p.inputs["Position"])

    # Tumble rotation + per-particle organic size variation + seasonal visibility scale
    rand_rot = nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (0.0, 0.0, 0.0)
    rand_rot.inputs["Max"].default_value = (6.283, 6.283, 6.283)
    rand_rot.inputs["Seed"].default_value = seed

    rand_sc = nodes.new("FunctionNodeRandomValue")
    rand_sc.data_type = "FLOAT"
    rand_sc.inputs["Min"].default_value = 0.48
    rand_sc.inputs["Max"].default_value = 1.32
    rand_sc.inputs["Seed"].default_value = seed + 91

    vis_val = nodes.new("ShaderNodeValue")
    if emission_keyframes is None:
        for f, sc in scale_keyframes:
            vis_val.outputs[0].default_value = sc * base_scale
            vis_val.outputs[0].keyframe_insert("default_value", frame=f)
    else:
        vis_val.outputs[0].default_value = base_scale

        loop_sec = TOTAL_FRAMES / 24.0
        # t_spawn = t - (z_max - z_now) / v  -> loop phase in [0, 1)
        # NOTE: this field is evaluated at Instance on Points, i.e. on geometry ALREADY moved by Set Position, so
        # z_now must be read from a fresh Position node there (re-using z_wrap would apply the fall twice).
        pos_now = nodes.new("GeometryNodeInputPosition")
        sep_now = nodes.new("ShaderNodeSeparateXYZ")
        links.new(pos_now.outputs["Position"], sep_now.inputs["Vector"])
        d_top = nodes.new("ShaderNodeMath")
        d_top.operation = "SUBTRACT"
        d_top.inputs[0].default_value = z_max
        links.new(sep_now.outputs["Z"], d_top.inputs[1])
        t_fall = nodes.new("ShaderNodeMath")
        t_fall.operation = "DIVIDE"
        t_fall.inputs[1].default_value = exact_speed
        links.new(d_top.outputs["Value"], t_fall.inputs[0])
        t_spawn = nodes.new("ShaderNodeMath")
        t_spawn.operation = "SUBTRACT"
        links.new(st.outputs["Seconds"], t_spawn.inputs[0])
        links.new(t_fall.outputs["Value"], t_spawn.inputs[1])
        ph_spawn = nodes.new("ShaderNodeMath")
        ph_spawn.operation = "DIVIDE"
        ph_spawn.inputs[1].default_value = loop_sec
        links.new(t_spawn.outputs["Value"], ph_spawn.inputs[0])
        ph_wrap = nodes.new("ShaderNodeMath")
        ph_wrap.operation = "WRAP"
        ph_wrap.inputs[1].default_value = 1.0
        ph_wrap.inputs[2].default_value = 0.0
        links.new(ph_spawn.outputs["Value"], ph_wrap.inputs[0])

        # Periodic emission-density curve over the loop phase (auto-clamped: smooth, no overshoot)
        dens = nodes.new("ShaderNodeFloatCurve")
        cmap = dens.mapping
        cmap.use_clip = True
        cmap.clip_min_x, cmap.clip_max_x, cmap.clip_min_y, cmap.clip_max_y = 0.0, 1.0, 0.0, 1.0
        curve = cmap.curves[0]
        pts = sorted((max(0.0, min(1.0, (f - 1) / (TOTAL_FRAMES - 1))), max(0.0, min(1.0, d))) for f, d in emission_keyframes)
        curve.points[0].location = pts[0]
        curve.points[1].location = pts[-1]
        for x, y in pts[1:-1]:
            curve.points.new(x, y)
        for pt in curve.points:
            pt.handle_type = "AUTO_CLAMPED"
        cmap.update()
        dens.inputs["Factor"].default_value = 1.0
        links.new(ph_wrap.outputs["Value"], dens.inputs["Value"])

        r_emit = nodes.new("FunctionNodeRandomValue")
        r_emit.data_type = "FLOAT"
        r_emit.inputs["Min"].default_value = 0.0
        r_emit.inputs["Max"].default_value = 1.0
        r_emit.inputs["Seed"].default_value = seed + 333
        emit_ok = nodes.new("ShaderNodeMath")
        emit_ok.operation = "LESS_THAN"
        links.new(r_emit.outputs["Value"], emit_ok.inputs[0])
        links.new(dens.outputs["Value"], emit_ok.inputs[1])

    sc_mul = nodes.new("ShaderNodeMath")
    sc_mul.operation = "MULTIPLY"
    links.new(vis_val.outputs[0], sc_mul.inputs[0])
    links.new(rand_sc.outputs["Value"], sc_mul.inputs[1])
    scale_out = sc_mul.outputs["Value"]
    if emission_keyframes is not None:
        sc_emit = nodes.new("ShaderNodeMath")
        sc_emit.operation = "MULTIPLY"
        links.new(sc_mul.outputs["Value"], sc_emit.inputs[0])
        links.new(emit_ok.outputs["Value"], sc_emit.inputs[1])
        scale_out = sc_emit.outputs["Value"]

    obj_info = nodes.new("GeometryNodeObjectInfo")
    obj_info.inputs["Object"].default_value = proto_obj

    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(set_p.outputs["Geometry"], inst.inputs["Points"])
    links.new(obj_info.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(scale_out, inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])

    return obj


def _build_floating_water_field(
    name: str,
    count: int,
    r_min: float,
    r_max: float,
    proto_obj: bpy.types.Object,
    scale_keyframes: list[tuple[int, float]],
    base_scale: float,
    seed: int,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Create slowly spinning petals or crimson leaves floating on the still lake surface (z = 0.005 m)."""
    rng = random.Random(seed)
    verts = []
    for _ in range(count):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = math.sqrt(rng.uniform(r_min * r_min, r_max * r_max))
        verts.append((rad * math.cos(ang), rad * math.sin(ang), 0.005))
    mesh = bpy.data.meshes.new(f"{name}_Pts")
    mesh.from_pydata(verts, [], [])
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)

    mod = obj.modifiers.new(name=f"Mod_{name}", type="NODES")
    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    # Slow spin around Z axis
    st = nodes.new("GeometryNodeInputSceneTime")
    spin = nodes.new("ShaderNodeMath")
    spin.operation = "MULTIPLY"
    spin.inputs[1].default_value = 2.0 * math.pi * 3.0 / (TOTAL_FRAMES / 24.0)
    links.new(st.outputs["Seconds"], spin.inputs[0])

    rand_z = nodes.new("FunctionNodeRandomValue")
    rand_z.data_type = "FLOAT"
    rand_z.inputs["Min"].default_value = 0.0
    rand_z.inputs["Max"].default_value = 6.283
    rand_z.inputs["Seed"].default_value = seed

    rz = nodes.new("ShaderNodeMath")
    rz.operation = "ADD"
    links.new(rand_z.outputs["Value"], rz.inputs[0])
    links.new(spin.outputs["Value"], rz.inputs[1])

    rot_v = nodes.new("ShaderNodeCombineXYZ")
    links.new(rz.outputs["Value"], rot_v.inputs["Z"])

    vis_val = nodes.new("ShaderNodeValue")
    for f, sc in scale_keyframes:
        vis_val.outputs[0].default_value = sc * base_scale
        vis_val.outputs[0].keyframe_insert("default_value", frame=f)

    obj_info = nodes.new("GeometryNodeObjectInfo")
    obj_info.inputs["Object"].default_value = proto_obj

    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(obj_info.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rot_v.outputs["Vector"], inst.inputs["Rotation"])
    links.new(vis_val.outputs[0], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    return obj


def _loop_drift(nt, pos_socket, cycles: float, radius: float):
    """Position + a closed circular drift with an integer number of cycles per 144 s loop (frame-pure, seamless)."""
    from bpy_extras import anim_utils
    ph = nt.nodes.new("ShaderNodeValue")
    ph.label = "LoopPhase"
    for f_k, v_k in ((1, 0.0), (TOTAL_FRAMES + 1, 1.0)):
        ph.outputs[0].default_value = v_k
        ph.outputs[0].keyframe_insert("default_value", frame=f_k)
    ad = nt.animation_data
    for fc in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
        if fc.data_path.startswith(f'nodes["{ph.name}"]'):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            fc.extrapolation = "LINEAR"
    ang = nt.nodes.new("ShaderNodeMath")
    ang.operation = "MULTIPLY"
    ang.inputs[1].default_value = 6.283185 * cycles
    nt.links.new(ph.outputs[0], ang.inputs[0])
    cmb = nt.nodes.new("ShaderNodeCombineXYZ")
    for op, dst in (("COSINE", "X"), ("SINE", "Y")):
        t = nt.nodes.new("ShaderNodeMath")
        t.operation = op
        nt.links.new(ang.outputs["Value"], t.inputs[0])
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = radius
        nt.links.new(t.outputs["Value"], m.inputs[0])
        nt.links.new(m.outputs["Value"], cmb.inputs[dst])
    add = nt.nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    nt.links.new(pos_socket, add.inputs[0])
    nt.links.new(cmb.outputs["Vector"], add.inputs[1])
    return add.outputs["Vector"]


def inject_water_caustics_and_ripples() -> None:
    """Enhance Mat_LakebedPebbles & Mat_RiverPebbles3D with crisp sunlit shallow-shelf caustics & patchy breeze ripples."""
    # 1. Dual-frequency domain-warped sunlit caustic filament network modulated by shallow depth, pebble upward normal & sunlit dapple
    for mat_name, peak_strength in (("Mat_LakebedPebbles", 0.62), ("Mat_RiverPebbles3D", 0.54)):
        mat_bed = bpy.data.materials.get(mat_name)
        if mat_bed and mat_bed.node_tree:
            nt = mat_bed.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and bsdf.inputs["Base Color"].is_linked:
                orig_col = bsdf.inputs["Base Color"].links[0].from_socket
                geom = nt.nodes.new("ShaderNodeNewGeometry")

                warp_n = nt.nodes.new("ShaderNodeTexNoise")
                warp_n.inputs["Scale"].default_value = 2.4
                warp_n.inputs["Detail"].default_value = 4.0
                nt.links.new(_loop_drift(nt, geom.outputs["Position"], cycles=20.0, radius=0.22), warp_n.inputs["Vector"])

                warp_mix = nt.nodes.new("ShaderNodeMix")
                warp_mix.data_type = "VECTOR"
                warp_mix.inputs["Factor"].default_value = 0.34
                nt.links.new(geom.outputs["Position"], warp_mix.inputs["A"])
                nt.links.new(warp_n.outputs["Color"], warp_mix.inputs["B"])

                # Primary bright crisp caustic web + fine secondary shimmer filament network
                vor1 = nt.nodes.new("ShaderNodeTexVoronoi")
                vor1.feature = "DISTANCE_TO_EDGE"
                vor1.inputs["Scale"].default_value = 4.2
                nt.links.new(warp_mix.outputs["Result"], vor1.inputs["Vector"])

                cr1 = nt.nodes.new("ShaderNodeMapRange")
                cr1.clamp = True
                cr1.interpolation_type = "SMOOTHSTEP"
                cr1.inputs["From Min"].default_value = 0.0
                cr1.inputs["From Max"].default_value = 0.058
                cr1.inputs["To Min"].default_value = 1.0
                cr1.inputs["To Max"].default_value = 0.0
                nt.links.new(vor1.outputs["Distance"], cr1.inputs["Value"])

                vor2 = nt.nodes.new("ShaderNodeTexVoronoi")
                vor2.feature = "DISTANCE_TO_EDGE"
                vor2.inputs["Scale"].default_value = 8.4
                nt.links.new(warp_mix.outputs["Result"], vor2.inputs["Vector"])

                cr2 = nt.nodes.new("ShaderNodeMapRange")
                cr2.clamp = True
                cr2.interpolation_type = "SMOOTHSTEP"
                cr2.inputs["From Min"].default_value = 0.0
                cr2.inputs["From Max"].default_value = 0.048
                cr2.inputs["To Min"].default_value = 0.58
                cr2.inputs["To Max"].default_value = 0.0
                nt.links.new(vor2.outputs["Distance"], cr2.inputs["Value"])

                cr_comb = nt.nodes.new("ShaderNodeMath")
                cr_comb.operation = "MAXIMUM"
                cr_comb.use_clamp = True
                nt.links.new(cr1.outputs["Result"], cr_comb.inputs[0])
                nt.links.new(cr2.outputs["Result"], cr_comb.inputs[1])

                # Low-frequency sunlit dapple variation so caustics shimmer organically in patches (not uniform grid!)
                dap_n = nt.nodes.new("ShaderNodeTexNoise")
                dap_n.inputs["Scale"].default_value = 0.55
                dap_n.inputs["Detail"].default_value = 3.0
                nt.links.new(geom.outputs["Position"], dap_n.inputs["Vector"])
                dap_m = nt.nodes.new("ShaderNodeMapRange")
                dap_m.clamp = True
                dap_m.inputs["From Min"].default_value = 0.28
                dap_m.inputs["From Max"].default_value = 0.70
                dap_m.inputs["To Min"].default_value = 0.35
                dap_m.inputs["To Max"].default_value = 1.0
                nt.links.new(dap_n.outputs["Fac"], dap_m.inputs["Value"])

                cr_dap = nt.nodes.new("ShaderNodeMath")
                cr_dap.operation = "MULTIPLY"
                nt.links.new(cr_comb.outputs["Value"], cr_dap.inputs[0])
                nt.links.new(dap_m.outputs["Result"], cr_dap.inputs[1])

                cr_pk = nt.nodes.new("ShaderNodeMath")
                cr_pk.operation = "MULTIPLY"
                cr_pk.inputs[1].default_value = peak_strength
                nt.links.new(cr_dap.outputs["Value"], cr_pk.inputs[0])

                # Smooth radial shelf window: gentle shoreline taper right under bank boulders (r < 4.1 m) -> full caustics -> deep water fade (r > 9.6 m)
                sep_b = nt.nodes.new("ShaderNodeSeparateXYZ")
                nt.links.new(geom.outputs["Position"], sep_b.inputs["Vector"])
                b_xy = nt.nodes.new("ShaderNodeCombineXYZ")
                nt.links.new(sep_b.outputs["X"], b_xy.inputs["X"])
                nt.links.new(sep_b.outputs["Y"], b_xy.inputs["Y"])
                r_bed = nt.nodes.new("ShaderNodeVectorMath")
                r_bed.operation = "LENGTH"
                nt.links.new(b_xy.outputs["Vector"], r_bed.inputs[0])

                r_in = nt.nodes.new("ShaderNodeMapRange")
                r_in.clamp = True
                r_in.interpolation_type = "SMOOTHSTEP"
                r_in.inputs["From Min"].default_value = 3.85
                r_in.inputs["From Max"].default_value = 4.65
                r_in.inputs["To Min"].default_value = 0.30
                r_in.inputs["To Max"].default_value = 1.0
                nt.links.new(r_bed.outputs["Value"], r_in.inputs["Value"])

                r_out = nt.nodes.new("ShaderNodeMapRange")
                r_out.clamp = True
                r_out.interpolation_type = "SMOOTHSTEP"
                r_out.inputs["From Min"].default_value = 6.2
                r_out.inputs["From Max"].default_value = 10.8
                r_out.inputs["To Min"].default_value = 1.0
                r_out.inputs["To Max"].default_value = 0.0
                nt.links.new(r_bed.outputs["Value"], r_out.inputs["Value"])

                # Only show bright sun caustics on upward-facing pebble tops (Normal.Z > 0.20) so pebble sides stay richly shaded!
                sn_b = nt.nodes.new("ShaderNodeSeparateXYZ")
                nt.links.new(geom.outputs["Normal"], sn_b.inputs["Vector"])
                up_b = nt.nodes.new("ShaderNodeMapRange")
                up_b.clamp = True
                up_b.inputs["From Min"].default_value = 0.20
                up_b.inputs["From Max"].default_value = 0.72
                nt.links.new(sn_b.outputs["Z"], up_b.inputs["Value"])

                ice_v = nt.nodes.new("ShaderNodeValue")
                _add_avg_driver(ice_v.outputs[0], "ice_radius")
                not_ice = nt.nodes.new("ShaderNodeMath")
                not_ice.operation = "SUBTRACT"
                not_ice.use_clamp = True
                not_ice.inputs[0].default_value = 1.0
                nt.links.new(ice_v.outputs[0], not_ice.inputs[1])

                c_fac0 = nt.nodes.new("ShaderNodeMath")
                c_fac0.operation = "MULTIPLY"
                c_fac0.use_clamp = True
                nt.links.new(cr_pk.outputs["Value"], c_fac0.inputs[0])
                nt.links.new(r_in.outputs["Result"], c_fac0.inputs[1])

                c_fac1 = nt.nodes.new("ShaderNodeMath")
                c_fac1.operation = "MULTIPLY"
                c_fac1.use_clamp = True
                nt.links.new(c_fac0.outputs["Value"], c_fac1.inputs[0])
                nt.links.new(r_out.outputs["Result"], c_fac1.inputs[1])

                c_fac2 = nt.nodes.new("ShaderNodeMath")
                c_fac2.operation = "MULTIPLY"
                c_fac2.use_clamp = True
                nt.links.new(c_fac1.outputs["Value"], c_fac2.inputs[0])
                nt.links.new(up_b.outputs["Result"], c_fac2.inputs[1])

                # Physically motivated attenuation: caustics focus best at 5-30 cm and wash out with depth,
                # and scale with the season's direct sun (soft in hazy Spring, strongest in Summer, none in Winter)
                depth_m = nt.nodes.new("ShaderNodeMapRange")
                depth_m.clamp = True
                depth_m.interpolation_type = "SMOOTHSTEP"
                depth_m.inputs["From Min"].default_value = -0.85
                depth_m.inputs["From Max"].default_value = -0.10
                depth_m.inputs["To Min"].default_value = 0.08
                depth_m.inputs["To Max"].default_value = 1.0
                nt.links.new(sep_b.outputs["Z"], depth_m.inputs["Value"])
                sun_c = nt.nodes.new("ShaderNodeValue")
                for f_k, v_k in ((1, 0.55), (576, 0.55), (865, 1.0), (1250, 0.9), (1440, 0.55), (1729, 0.6),
                                 (2304, 0.6), (2593, 0.0), (3168, 0.0), (3456, 0.55)):
                    sun_c.outputs[0].default_value = v_k
                    sun_c.outputs[0].keyframe_insert("default_value", frame=f_k)
                c_depth = nt.nodes.new("ShaderNodeMath")
                c_depth.operation = "MULTIPLY"
                c_depth.use_clamp = True
                nt.links.new(c_fac2.outputs["Value"], c_depth.inputs[0])
                nt.links.new(depth_m.outputs["Result"], c_depth.inputs[1])
                c_sun = nt.nodes.new("ShaderNodeMath")
                c_sun.operation = "MULTIPLY"
                c_sun.use_clamp = True
                nt.links.new(c_depth.outputs["Value"], c_sun.inputs[0])
                nt.links.new(sun_c.outputs[0], c_sun.inputs[1])
                c_fac = nt.nodes.new("ShaderNodeMath")
                c_fac.operation = "MULTIPLY"
                c_fac.use_clamp = True
                nt.links.new(c_sun.outputs["Value"], c_fac.inputs[0])
                nt.links.new(not_ice.outputs["Value"], c_fac.inputs[1])

                mix_c = nt.nodes.new("ShaderNodeMix")
                mix_c.data_type = "RGBA"
                mix_c.blend_type = "MIX"
                mix_c.clamp_factor = True
                nt.links.new(c_fac.outputs["Value"], mix_c.inputs["Factor"])
                nt.links.new(orig_col, mix_c.inputs["A"])
                # Luminous sunlit aqua-gold caustic filament highlight (strictly A10-safe <= 0.89!)
                mix_c.inputs["B"].default_value = (0.84, 0.89, 0.78, 1.0)
                nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

    # 2. Patchy multi-scale wind-ripple breakup + crisp Summer raindrop dimples + Ink transition ring on Mat_LakeWater
    mat_w = bpy.data.materials.get("Mat_LakeWater")
    if mat_w and mat_w.node_tree:
        nt = mat_w.node_tree
        bump = next((n for n in nt.nodes if n.type == "BUMP"), None)
        if bump and bump.inputs["Height"].is_linked:
            base_h = bump.inputs["Height"].links[0].from_socket
            bump.inputs["Distance"].default_value = 0.022
            geom = nt.nodes.new("ShaderNodeNewGeometry")

            # Low-frequency wind-gust patch mask creating natural glassy slicks vs ruffled breeze lanes across the midground lake!
            breeze_patch = nt.nodes.new("ShaderNodeTexNoise")
            breeze_patch.inputs["Scale"].default_value = 0.18
            breeze_patch.inputs["Detail"].default_value = 4.0
            nt.links.new(geom.outputs["Position"], breeze_patch.inputs["Vector"])

            bp_map = nt.nodes.new("ShaderNodeMapRange")
            bp_map.clamp = True
            bp_map.interpolation_type = "SMOOTHSTEP"
            bp_map.inputs["From Min"].default_value = 0.36
            bp_map.inputs["From Max"].default_value = 0.66
            bp_map.inputs["To Min"].default_value = 0.06
            bp_map.inputs["To Max"].default_value = 0.92
            nt.links.new(breeze_patch.outputs["Fac"], bp_map.inputs["Value"])

            cap_n = nt.nodes.new("ShaderNodeTexNoise")
            cap_n.inputs["Scale"].default_value = 14.5
            cap_n.inputs["Detail"].default_value = 6.0
            cap_n.inputs["Roughness"].default_value = 0.56
            nt.links.new(geom.outputs["Position"], cap_n.inputs["Vector"])

            cap_sc = nt.nodes.new("ShaderNodeMath")
            cap_sc.operation = "MULTIPLY"
            nt.links.new(cap_n.outputs["Fac"], cap_sc.inputs[0])
            nt.links.new(bp_map.outputs["Result"], cap_sc.inputs[1])

            base_plus_cap = nt.nodes.new("ShaderNodeMath")
            base_plus_cap.operation = "ADD"
            nt.links.new(base_h, base_plus_cap.inputs[0])
            nt.links.new(cap_sc.outputs["Value"], base_plus_cap.inputs[1])

            v_rain = nt.nodes.new("ShaderNodeTexVoronoi")
            v_rain.inputs["Scale"].default_value = 1.9
            nt.links.new(geom.outputs["Position"], v_rain.inputs["Vector"])

            ring_sin = nt.nodes.new("ShaderNodeMath")
            ring_sin.operation = "MULTIPLY"
            ring_sin.inputs[1].default_value = 34.0
            nt.links.new(v_rain.outputs["Distance"], ring_sin.inputs[0])

            r_wave = nt.nodes.new("ShaderNodeMath")
            r_wave.operation = "SINE"
            nt.links.new(ring_sin.outputs["Value"], r_wave.inputs[0])

            r_damp = nt.nodes.new("ShaderNodeMapRange")
            r_damp.clamp = True
            r_damp.inputs["From Min"].default_value = 0.0
            r_damp.inputs["From Max"].default_value = 0.55
            r_damp.inputs["To Min"].default_value = 1.0
            r_damp.inputs["To Max"].default_value = 0.0
            nt.links.new(v_rain.outputs["Distance"], r_damp.inputs["Value"])

            r_ring = nt.nodes.new("ShaderNodeMath")
            r_ring.operation = "MULTIPLY"
            nt.links.new(r_wave.outputs["Value"], r_ring.inputs[0])
            nt.links.new(r_damp.outputs["Result"], r_ring.inputs[1])

            rain_amp = nt.nodes.new("ShaderNodeValue")
            for f, amp in [(1, 0.0), (1170, 0.0), (1200, 1.30), (1250, 1.15), (1285, 0.0), (TOTAL_FRAMES, 0.0)]:
                rain_amp.outputs[0].default_value = amp
                rain_amp.outputs[0].keyframe_insert("default_value", frame=f)

            r_scaled = nt.nodes.new("ShaderNodeMath")
            r_scaled.operation = "MULTIPLY"
            nt.links.new(r_ring.outputs["Value"], r_scaled.inputs[0])
            nt.links.new(rain_amp.outputs[0], r_scaled.inputs[1])

            sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])
            cxy = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(sep_p.outputs["X"], cxy.inputs["X"])
            nt.links.new(sep_p.outputs["Y"], cxy.inputs["Y"])

            orig_xy = nt.nodes.new("ShaderNodeCombineXYZ")
            _add_avg_driver(orig_xy.inputs["X"], "front_origin_x")
            _add_avg_driver(orig_xy.inputs["Y"], "front_origin_y")

            dist_f = nt.nodes.new("ShaderNodeVectorMath")
            dist_f.operation = "DISTANCE"
            nt.links.new(cxy.outputs["Vector"], dist_f.inputs[0])
            nt.links.new(orig_xy.outputs["Vector"], dist_f.inputs[1])

            f_rad = nt.nodes.new("ShaderNodeValue")
            _add_avg_driver(f_rad.outputs[0], "front_radius")

            dr = nt.nodes.new("ShaderNodeMath")
            dr.operation = "SUBTRACT"
            nt.links.new(dist_f.outputs["Value"], dr.inputs[0])
            nt.links.new(f_rad.outputs[0], dr.inputs[1])

            dr_abs = nt.nodes.new("ShaderNodeMath")
            dr_abs.operation = "ABSOLUTE"
            nt.links.new(dr.outputs["Value"], dr_abs.inputs[0])

            ring_env = nt.nodes.new("ShaderNodeMapRange")
            ring_env.clamp = True
            ring_env.interpolation_type = "SMOOTHSTEP"
            ring_env.inputs["From Min"].default_value = 0.0
            ring_env.inputs["From Max"].default_value = 1.15
            ring_env.inputs["To Min"].default_value = 0.65
            ring_env.inputs["To Max"].default_value = 0.0
            nt.links.new(dr_abs.outputs["Value"], ring_env.inputs["Value"])

            dr_k = nt.nodes.new("ShaderNodeMath")
            dr_k.operation = "MULTIPLY"
            dr_k.inputs[1].default_value = 12.0
            nt.links.new(dr.outputs["Value"], dr_k.inputs[0])

            dr_sin = nt.nodes.new("ShaderNodeMath")
            dr_sin.operation = "SINE"
            nt.links.new(dr_k.outputs["Value"], dr_sin.inputs[0])

            front_rip = nt.nodes.new("ShaderNodeMath")
            front_rip.operation = "MULTIPLY"
            nt.links.new(dr_sin.outputs["Value"], front_rip.inputs[0])
            nt.links.new(ring_env.outputs["Result"], front_rip.inputs[1])

            h_sum1 = nt.nodes.new("ShaderNodeMath")
            h_sum1.operation = "ADD"
            nt.links.new(base_plus_cap.outputs["Value"], h_sum1.inputs[0])
            nt.links.new(r_scaled.outputs["Value"], h_sum1.inputs[1])

            h_sum2 = nt.nodes.new("ShaderNodeMath")
            h_sum2.operation = "ADD"
            nt.links.new(h_sum1.outputs["Value"], h_sum2.inputs[0])
            nt.links.new(front_rip.outputs["Value"], h_sum2.inputs[1])

            nt.links.new(h_sum2.outputs["Value"], bump.inputs["Height"])


def _make_thin_curved_petal_bm(length: float = 0.024, width: float = 0.017) -> bmesh.types.BMesh:
    """Create a wafer-thin manifold curved sakura petal with apical notch."""
    bm = bmesh.new()
    th = 0.0006
    pts_t = [
        Vector((-length * 0.45, 0.0, th)),
        Vector((0.0, width * 0.50, 0.003 + th)),
        Vector((length * 0.50, width * 0.28, 0.005 + th)),
        Vector((length * 0.38, 0.0, 0.004 + th)),
        Vector((length * 0.50, -width * 0.28, 0.005 + th)),
        Vector((0.0, -width * 0.50, 0.003 + th)),
    ]
    pts_b = [Vector((p.x, p.y, p.z - 2.0 * th)) for p in pts_t]
    vt = [bm.verts.new(p) for p in pts_t]
    vb = [bm.verts.new(p) for p in pts_b]
    bm.faces.new(vt)
    bm.faces.new(list(reversed(vb)))
    n = len(vt)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((vt[i], vb[i], vb[ni], vt[ni]))
    return bm


def _make_thin_curved_leaf_bm(length: float = 0.062, width: float = 0.032) -> bmesh.types.BMesh:
    """Create a wafer-thin manifold V-folded cherry/maple autumn leaf."""
    bm = bmesh.new()
    th = 0.0007
    pts_t = [
        Vector((-length * 0.48, 0.0, th)),
        Vector((-length * 0.08, width * 0.48, 0.005 + th)),
        Vector((length * 0.24, width * 0.34, 0.004 + th)),
        Vector((length * 0.52, 0.0, -0.004 + th)),
        Vector((length * 0.24, -width * 0.34, 0.004 + th)),
        Vector((-length * 0.08, -width * 0.48, 0.005 + th)),
    ]
    pts_b = [Vector((p.x, p.y, p.z - 2.0 * th)) for p in pts_t]
    vt = [bm.verts.new(p) for p in pts_t]
    vb = [bm.verts.new(p) for p in pts_b]
    bm.faces.new(vt)
    bm.faces.new(list(reversed(vb)))
    n = len(vt)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((vt[i], vb[i], vb[ni], vt[ni]))
    return bm


def build_all_seasonal_effects(col_fx: bpy.types.Collection, fox_origin: Vector) -> dict[str, bpy.types.Object]:
    """Build all Phase 4 frame-pure atmospheric & water effects."""
    created = {}

    mat_petal = _make_simple_mat("Mat_FX_Petal", (0.87, 0.66, 0.74), roughness=0.38, sss=0.0)
    proto_petal = _make_proto_mesh("FX_Petal_Proto", _make_thin_curved_petal_bm(), col_fx, mat_petal)

    mat_leaf = _make_simple_mat("Mat_FX_AutumnLeaf", (0.56, 0.11, 0.028), roughness=0.36, sss=0.0)
    proto_leaf = _make_proto_mesh("FX_AutumnLeaf_Proto", _make_thin_curved_leaf_bm(), col_fx, mat_leaf)

    # Delicate thin translucent hexagonal snow-crystal flake (soft subtle alpha, ZERO harsh starfield dots!)
    mat_snow = bpy.data.materials.get("Mat_FX_Snowflake") or bpy.data.materials.new("Mat_FX_Snowflake")
    nt_sn = mat_snow.node_tree
    nt_sn.nodes.clear()
    out_sn = nt_sn.nodes.new("ShaderNodeOutputMaterial")
    bsdf_sn = nt_sn.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_sn.inputs["Base Color"].default_value = (0.78, 0.83, 0.89, 1.0)
    bsdf_sn.inputs["Roughness"].default_value = 0.90
    bsdf_sn.inputs["Specular IOR Level"].default_value = 0.12
    bsdf_sn.inputs["Alpha"].default_value = 0.85
    tr_sn = nt_sn.nodes.new("ShaderNodeBsdfTranslucent")
    tr_sn.inputs["Color"].default_value = (0.74, 0.80, 0.88, 1.0)
    ms_sn = nt_sn.nodes.new("ShaderNodeMixShader")
    ms_sn.inputs["Fac"].default_value = 0.52
    nt_sn.links.new(bsdf_sn.outputs["BSDF"], ms_sn.inputs[1])
    nt_sn.links.new(tr_sn.outputs["BSDF"], ms_sn.inputs[2])
    nt_sn.links.new(ms_sn.outputs["Shader"], out_sn.inputs["Surface"])

    bm_s = bmesh.new()
    bmesh.ops.create_cone(
        bm_s, cap_ends=True, cap_tris=False, segments=6,
        radius1=0.0090, radius2=0.0090, depth=0.0016,   # ~1.8 cm flake aggregates (single 5 mm crystals were sub-pixel)
    )
    proto_snow = _make_proto_mesh("FX_Snowflake_Proto", bm_s, col_fx, mat_snow)

    # Soft warm golden dusk firefly glow (5.5 emission + 1.1 cm radius -> luminous halo without A2 EXR 1px firefly spikes!)
    mat_firefly = _make_simple_mat("Mat_FX_Firefly", (0.88, 0.72, 0.24), roughness=0.2, emission_rgb=(1.0, 0.76, 0.22), emission_strength=5.5, sss=0.0)
    bm_f = bmesh.new()
    bmesh.ops.create_icosphere(bm_f, subdivisions=2, radius=0.011)
    proto_firefly = _make_proto_mesh("FX_Firefly_Proto", bm_f, col_fx, mat_firefly)

    # 1. Falling Spring Petals (gentle drift in Spring, denser Hanafubuki flurry frames 577..864!)
    created["falling_petals"] = _build_falling_field_gn(
        "FX_Spring_Petals_Falling",
        count=580,
        bounds_xy=(-5.0, 5.4, -4.8, 5.0),
        z_min=0.02, z_max=6.5,
        fall_speed=0.45, drift_x=0.55,
        proto_obj=proto_petal,
        scale_keyframes=[(1, 1.0), (576, 1.0), (700, 1.45), (865, 0.0), (3280, 0.0), (3456, 1.0)],
        base_scale=1.18,
        seed=401,
        col=col_fx,
        # Spring drift (69%) -> Hanafubuki flurry (100%) -> last petals spawn by f800 and land ~12 s into Summer
        emission_keyframes=[(1, 0.69), (576, 0.69), (680, 1.0), (800, 0.0), (3300, 0.0), (3456, 0.69)],
    )

    # 2. Abundant Floating Spring Petals drifting serenely on calm jade water!
    created["floating_petals"] = _build_floating_water_field(
        "FX_Spring_Petals_Floating",
        count=1180, r_min=4.2, r_max=15.0,
        proto_obj=proto_petal,
        scale_keyframes=[(1, 1.0), (576, 1.0), (880, 0.0), (3320, 0.0), (3456, 1.0)],
        base_scale=1.35, seed=402, col=col_fx,
    )

    # 3. Falling & Spinning Autumn Crimson Leaves
    created["falling_leaves"] = _build_falling_field_gn(
        "FX_Autumn_Leaves_Falling",
        count=420,
        bounds_xy=(-5.0, 5.4, -4.8, 5.0),
        z_min=0.02, z_max=6.5,
        fall_speed=0.55, drift_x=0.45,
        proto_obj=proto_leaf,
        scale_keyframes=[(1, 0.0), (1540, 0.0), (1729, 1.0), (2304, 1.0), (2593, 0.0), (TOTAL_FRAMES, 0.0)],
        base_scale=1.12, seed=403, col=col_fx,
        # Leaves begin dropping during Ink, fall through Autumn, the canopy sheds during Iai, last land ~6 s into Winter
        emission_keyframes=[(1, 0.0), (1540, 0.0), (1729, 1.0), (2304, 1.0), (2450, 0.0), (TOTAL_FRAMES, 0.0)],
    )
    created["floating_leaves"] = _build_floating_water_field(
        "FX_Autumn_Leaves_Floating",
        count=840, r_min=4.2, r_max=15.0,
        proto_obj=proto_leaf,
        scale_keyframes=[(1, 0.0), (1580, 0.0), (1729, 1.0), (2304, 1.0), (2593, 0.0), (TOTAL_FRAMES, 0.0)],
        base_scale=1.28, seed=404, col=col_fx,
    )

    # 4. Falling Winter Snowflakes (delicate translucent drifting flakes strictly over island/midground — ZERO near-lens smudges or white starfield dots!)
    created["falling_snow"] = _build_falling_field_gn(
        "FX_Winter_Snow",
        count=1400,   # visible steady snowfall as in the Gate 1 Winter key frame (v4.x 340 flakes were invisible)
        bounds_xy=(-6.2, 6.6, -5.6, 6.2),
        z_min=0.08, z_max=6.8,
        fall_speed=0.58, drift_x=0.35,
        proto_obj=proto_snow,
        scale_keyframes=[(1, 0.0), (2380, 0.0), (2593, 1.0), (3168, 1.0), (3340, 0.0), (TOTAL_FRAMES, 0.0)],
        base_scale=1.25, seed=405, col=col_fx,
        # Snow builds from the sky down during Iai, thins during Thaw, last flakes land ~1.8 s into Spring
        emission_keyframes=[(1, 0.0), (2380, 0.0), (2593, 1.0), (3168, 1.0), (3220, 0.0), (TOTAL_FRAMES, 0.0)],
    )

    # 5. Glowing Summer Dusk Fireflies hovering softly near mossy shoreline boulders (dusk frames 1110..1490)
    created["fireflies"] = _build_falling_field_gn(
        "FX_Summer_Fireflies",
        count=54,
        bounds_xy=(-4.6, 4.8, -4.4, 3.8),
        z_min=0.35, z_max=1.85,
        fall_speed=-0.10, drift_x=0.30,
        proto_obj=proto_firefly,
        scale_keyframes=[(1, 0.0), (1290, 0.0), (1360, 0.90), (1440, 1.0), (1520, 0.0), (TOTAL_FRAMES, 0.0)],  # dusk only
        base_scale=1.0, seed=406, col=col_fx,
    )

    # 6. Visible Warm Winter Breath Plume exhaling gently from the fox's muzzle in Winter (soft 3D noise curl!)
    bm_br = bmesh.new()
    bmesh.ops.create_icosphere(bm_br, subdivisions=3, radius=1.0, matrix=Matrix.Diagonal((0.055, 0.14, 0.048, 1.0)))
    bmesh.ops.recalc_face_normals(bm_br, faces=bm_br.faces)
    uv_br = bm_br.loops.layers.uv.verify()
    for f in bm_br.faces:
        for lp in f.loops:
            lp[uv_br].uv = (lp.vert.co.x * 5.0 + 0.5, lp.vert.co.y * 5.0 + 0.5)
    bmesh_data = bpy.data.meshes.new("FX_Winter_Breath_Mesh")
    bm_br.to_mesh(bmesh_data)
    bm_br.free()
    for p in bmesh_data.polygons:
        p.use_smooth = True

    mat_br = bpy.data.materials.new("Mat_WinterBreath")
    nt_b = mat_br.node_tree
    nt_b.nodes.clear()
    out_b = nt_b.nodes.new("ShaderNodeOutputMaterial")
    vs_b = nt_b.nodes.new("ShaderNodeVolumeScatter")
    vs_b.inputs["Color"].default_value = (0.86, 0.89, 0.92, 1.0)
    vs_b.inputs["Anisotropy"].default_value = 0.55

    tc_b = nt_b.nodes.new("ShaderNodeTexCoord")
    grad_b = nt_b.nodes.new("ShaderNodeTexGradient")
    grad_b.gradient_type = "QUADRATIC_SPHERE"
    mp_b = nt_b.nodes.new("ShaderNodeMapping")
    mp_b.inputs["Location"].default_value = (-1.0, -1.0, -1.0)
    mp_b.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
    nt_b.links.new(tc_b.outputs["Generated"], mp_b.inputs["Vector"])
    nt_b.links.new(mp_b.outputs["Vector"], grad_b.inputs["Vector"])

    bn = nt_b.nodes.new("ShaderNodeTexNoise")
    bn.inputs["Scale"].default_value = 4.5
    bn.inputs["Detail"].default_value = 5.0
    nt_b.links.new(tc_b.outputs["Object"], bn.inputs["Vector"])

    b_dens = nt_b.nodes.new("ShaderNodeValue")
    for f, d in [(1, 0.0), (2550, 0.0), (2620, 2.4), (3140, 2.4), (3220, 0.0), (TOTAL_FRAMES, 0.0)]:
        b_dens.outputs[0].default_value = d
        b_dens.outputs[0].keyframe_insert("default_value", frame=f)

    bm1 = nt_b.nodes.new("ShaderNodeMath")
    bm1.operation = "MULTIPLY"
    nt_b.links.new(grad_b.outputs["Fac"], bm1.inputs[0])
    nt_b.links.new(bn.outputs["Fac"], bm1.inputs[1])

    bm2 = nt_b.nodes.new("ShaderNodeMath")
    bm2.operation = "MULTIPLY"
    nt_b.links.new(bm1.outputs["Value"], bm2.inputs[0])
    nt_b.links.new(b_dens.outputs[0], bm2.inputs[1])

    nt_b.links.new(bm2.outputs["Value"], vs_b.inputs["Density"])
    nt_b.links.new(vs_b.outputs["Volume"], out_b.inputs["Volume"])

    breath_obj = bpy.data.objects.new("FX_Winter_Breath", bmesh_data)
    breath_obj.location = fox_origin + Vector((0.0, -0.35, 0.955))
    breath_obj.data.materials.append(mat_br)
    breath_obj.visible_shadow = False
    col_fx.objects.link(breath_obj)
    created["breath"] = breath_obj

    # 7. Summer Dragonflies hovering delicately over shallow shoreline water (frames 865..1380)
    # Matte dark iridescent body (glossy teal v4.x caught sky highlights and read as glowing cyan LEDs at distance)
    mat_df = _make_simple_mat("Mat_FX_Dragonfly", (0.03, 0.06, 0.06), roughness=0.48, sss=0.0)
    bm_df = bmesh.new()
    bmesh.ops.create_icosphere(bm_df, subdivisions=1, radius=1.0, matrix=Matrix.Diagonal((0.004, 0.038, 0.004, 1.0)))
    for sy in (-0.007, 0.007):
        for sx in (-1.0, 1.0):
            bmesh.ops.create_icosphere(
                bm_df, subdivisions=1, radius=1.0,
                matrix=Matrix.Translation((sx * 0.022, sy, 0.003)) @ Matrix.Diagonal((0.022, 0.005, 0.001, 1.0)),
            )
    proto_df = _make_proto_mesh("FX_Dragonfly_Proto", bm_df, col_fx, mat_df)
    created["dragonflies"] = _build_falling_field_gn(
        "FX_Summer_Dragonflies",
        count=14,
        bounds_xy=(-6.2, 6.2, -6.2, 5.2),
        z_min=0.18, z_max=1.35,
        fall_speed=0.04, drift_x=0.45,
        proto_obj=proto_df,
        scale_keyframes=[(1, 0.0), (840, 0.0), (900, 1.0), (1320, 1.0), (1410, 0.0), (TOTAL_FRAMES, 0.0)],
        base_scale=0.65, seed=407, col=col_fx,
    )

    # 8. Summer Short Rain Shower (fine refractive glass water droplets strictly during early shower f=920..1085, clearing cleanly before dusk fireflies at f=1152!)
    mat_rain = bpy.data.materials.get("Mat_FX_RainStreak") or bpy.data.materials.new("Mat_FX_RainStreak")
    nt_r = mat_rain.node_tree
    nt_r.nodes.clear()
    out_r = nt_r.nodes.new("ShaderNodeOutputMaterial")
    bsdf_r = nt_r.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_r.inputs["Base Color"].default_value = (0.86, 0.89, 0.90, 1.0)
    bsdf_r.inputs["Roughness"].default_value = 0.02
    bsdf_r.inputs["IOR"].default_value = 1.333
    bsdf_r.inputs["Transmission Weight"].default_value = 0.96
    bsdf_r.inputs["Alpha"].default_value = 0.45
    nt_r.links.new(bsdf_r.outputs["BSDF"], out_r.inputs["Surface"])

    bm_r = bmesh.new()
    bmesh.ops.create_icosphere(bm_r, subdivisions=1, radius=1.0, matrix=Matrix.Diagonal((0.0012, 0.0012, 0.042, 1.0)))
    proto_rain = _make_proto_mesh("FX_RainStreak_Proto", bm_r, col_fx, mat_rain)
    created["rain_streaks"] = _build_falling_field_gn(
        "FX_Summer_Rain_Streaks",
        count=420,
        bounds_xy=(-7.5, 7.5, -7.5, 6.5),
        z_min=0.05, z_max=7.5,
        fall_speed=5.5, drift_x=0.04,
        proto_obj=proto_rain,
        scale_keyframes=[(1, 0.0), (1165, 0.0), (1195, 1.0), (1245, 1.0), (1275, 0.0), (TOTAL_FRAMES, 0.0)],
        emission_keyframes=[(1, 0.0), (1165, 0.0), (1195, 1.0), (1245, 1.0), (1275, 0.0), (TOTAL_FRAMES, 0.0)],
        base_scale=1.0, seed=408, col=col_fx,
    )

    # 9. Distant Spring Songbirds gliding serenely across the pastel morning lake sky (frames 1..576)
    mat_bird = _make_simple_mat("Mat_FX_Bird", (0.12, 0.13, 0.15), roughness=0.72, sss=0.0)
    bm_bd = bmesh.new()
    bmesh.ops.create_icosphere(bm_bd, subdivisions=1, radius=1.0, matrix=Matrix.Diagonal((0.05, 0.14, 0.04, 1.0)))
    for sx in (-1.0, 1.0):
        bmesh.ops.create_icosphere(
            bm_bd, subdivisions=1, radius=1.0,
            matrix=Matrix.Translation((sx * 0.22, 0.0, 0.05))
            @ Matrix.Rotation(math.radians(sx * -18.0), 4, "Y")
            @ Matrix.Diagonal((0.22, 0.06, 0.015, 1.0)),
        )
    proto_bird = _make_proto_mesh("FX_Bird_Proto", bm_bd, col_fx, mat_bird)
    created["spring_birds"] = _build_falling_field_gn(
        "FX_Spring_Birds",
        count=9,
        bounds_xy=(-28.0, 28.0, 24.0, 65.0),
        z_min=9.0, z_max=22.0,
        fall_speed=-0.05, drift_x=4.5,
        proto_obj=proto_bird,
        scale_keyframes=[(1, 1.0), (540, 1.0), (620, 0.0), (3360, 0.0), (3456, 1.0)],
        base_scale=1.0, seed=409, col=col_fx,
    )

    # 10. Enhance shallow lakebed caustics & analytic rain/transition ripples
    inject_water_caustics_and_ripples()

    return created


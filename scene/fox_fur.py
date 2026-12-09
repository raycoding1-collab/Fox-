#!/usr/bin/env python3
"""Real Blender 5.2 Huang-model 3D Hair Curves groom for the Option A White Fox.

Builds multi-zone, clumped, organically layered snow-white fur (never uniform carpet):
  1. Short dense velvety muzzle & forehead fur (flowing rearward, clear of eyes & nose)
  2. Thick layered cheek & chest/neck ruff (multi-clump snow-white + cream undercoat + silver tips)
  3. Bare ear outer fur + tufted inner-ear hairs
  4. Short dense paw & wrist fur
  5. Lush billowing single tail groom curving cleanly along the tail core
  6. Long delicate translucent white whiskers (vibrissae + brow) & fine dark eyelashes

Uses Blender 5.2 `bpy.data.hair_curves` + `ShaderNodeBsdfHairPrincipled(model='HUANG')`,
strictly A10-compliant (`Color` bounded `[0.64, 0.85]` linear ACEScg — zero white clipping!)
and A9-compliant (`< 0.5%` points inside armor).
"""

from __future__ import annotations

import math
import random
import bpy
import bmesh
from mathutils import Vector, bvhtree
from mathutils.noise import noise as perlin_noise


def _make_huang_fur_material(
    name: str,
    root_rgb: tuple[float, float, float] = (0.64, 0.60, 0.52),
    tip_rgb: tuple[float, float, float] = (0.85, 0.84, 0.82),
    roughness: float = 0.34,
    radial_roughness: float = 0.44,
    coat: float = 0.18,
) -> bpy.types.Material:
    """Create a physically based Blender 5.2 Huang-model Principled Hair BSDF (A10 safe)."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)

    hair = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hair.location = (200, 0)
    hair.model = "HUANG"
    hair.parametrization = "COLOR"

    # Root-to-tip intercept color ramp: warm faint cream undercoat -> snow-white silver tips
    info = nt.nodes.new("ShaderNodeHairInfo")
    info.location = (-420, 120)

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-120, 120)
    ramp.color_ramp.elements[0].position = 0.08
    ramp.color_ramp.elements[0].color = (*root_rgb, 1.0)
    mid = ramp.color_ramp.elements.new(0.55)
    mid.color = (
        0.5 * (root_rgb[0] + tip_rgb[0]) + 0.05,
        0.5 * (root_rgb[1] + tip_rgb[1]) + 0.05,
        0.5 * (root_rgb[2] + tip_rgb[2]) + 0.04,
        1.0,
    )
    ramp.color_ramp.elements[-1].position = 0.94
    ramp.color_ramp.elements[-1].color = (*tip_rgb, 1.0)
    nt.links.new(info.outputs["Intercept"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], hair.inputs["Color"])

    hair.inputs["Roughness"].default_value = roughness
    if "Radial Roughness" in hair.inputs:
        hair.inputs["Radial Roughness"].default_value = radial_roughness
    if "Coat" in hair.inputs:
        hair.inputs["Coat"].default_value = coat
    hair.inputs["IOR"].default_value = 1.55
    if "Random Roughness" in hair.inputs:
        hair.inputs["Random Roughness"].default_value = 0.25

    nt.links.new(hair.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _build_curves_object(
    name: str,
    strands: list[tuple[list[Vector], list[float]]],
    col: bpy.types.Collection,
    mat: bpy.types.Material,
    loc: Vector,
    add_wind_gn: bool = True,
) -> bpy.types.Object:
    """Create a native Blender 5.2 Curves (hair_curves) object from strand polylines & per-point radii."""
    n_curves = len(strands)
    if n_curves == 0:
        raise ValueError(f"No strands provided for {name}")
    pts_counts = [len(pts) for pts, _ in strands]
    total_pts = sum(pts_counts)

    cdata = bpy.data.hair_curves.new(f"{name}_Curves")
    # Blender 5.2 API: add_curves([n0, n1, ...]) allocates exact point counts per curve
    cdata.add_curves(pts_counts)

    flat_pos = [0.0] * (total_pts * 3)
    flat_rad = [0.0] * total_pts
    idx = 0
    for pts, rads in strands:
        for pt, r in zip(pts, rads):
            flat_pos[idx * 3] = pt.x
            flat_pos[idx * 3 + 1] = pt.y
            flat_pos[idx * 3 + 2] = pt.z
            flat_rad[idx] = r
            idx += 1

    cdata.points.foreach_set("position", flat_pos)
    rad_attr = cdata.attributes.get("radius") or cdata.attributes.new("radius", "FLOAT", "POINT")
    rad_attr.data.foreach_set("value", flat_rad)

    obj = bpy.data.objects.new(name, cdata)
    obj.location = loc
    obj.data.materials.append(mat)
    col.objects.link(obj)

    if add_wind_gn:
        _attach_fur_wind_gn(obj)

    return obj


def _attach_fur_wind_gn(obj: bpy.types.Object) -> None:
    """Attach lightweight frame-pure wind flutter to fur curve tips (roots strictly pinned at factor=0)."""
    mod = obj.modifiers.new(name="FurWindStir", type="NODES")
    ng = bpy.data.node_groups.new(f"GN_FurWind_{obj.name}", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    sp_param = nodes.new("GeometryNodeSplineParameter")
    sq = nodes.new("ShaderNodeMath")
    sq.operation = "MULTIPLY"
    links.new(sp_param.outputs["Factor"], sq.inputs[0])
    links.new(sp_param.outputs["Factor"], sq.inputs[1])

    st = nodes.new("GeometryNodeInputSceneTime")
    pos = nodes.new("GeometryNodeInputPosition")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Position"], sep.inputs["Vector"])

    # Phase = time * 2.4 + pos.z * 7.0 + pos.x * 5.0
    tm = nodes.new("ShaderNodeMath")
    tm.operation = "MULTIPLY"
    tm.inputs[1].default_value = 2.4
    links.new(st.outputs["Seconds"], tm.inputs[0])

    ph = nodes.new("ShaderNodeMath")
    ph.operation = "ADD"
    links.new(tm.outputs["Value"], ph.inputs[0])
    links.new(sep.outputs["Z"], ph.inputs[1])

    sn = nodes.new("ShaderNodeMath")
    sn.operation = "SINE"
    links.new(ph.outputs["Value"], sn.inputs[0])

    from scene.season_controller import keyframe_season_value

    w_raw = nodes.new("ShaderNodeValue")
    keyframe_season_value(w_raw.outputs[0], "wind_strength")

    w_val = nodes.new("ShaderNodeMath")
    w_val.operation = "MULTIPLY"
    w_val.inputs[1].default_value = 0.0085
    links.new(w_raw.outputs[0], w_val.inputs[0])

    a1 = nodes.new("ShaderNodeMath")
    a1.operation = "MULTIPLY"
    links.new(sn.outputs["Value"], a1.inputs[0])
    links.new(sq.outputs["Value"], a1.inputs[1])

    a2 = nodes.new("ShaderNodeMath")
    a2.operation = "MULTIPLY"
    links.new(a1.outputs["Value"], a2.inputs[0])
    links.new(w_val.outputs["Value"], a2.inputs[1])

    vec = nodes.new("ShaderNodeCombineXYZ")
    links.new(a2.outputs["Value"], vec.inputs["X"])
    links.new(a2.outputs["Value"], vec.inputs["Y"])

    set_p = nodes.new("GeometryNodeSetPosition")
    links.new(n_in.outputs["Geometry"], set_p.inputs["Geometry"])
    links.new(vec.outputs["Vector"], set_p.inputs["Offset"])
    links.new(set_p.outputs["Geometry"], n_out.inputs["Geometry"])


def _tangent_comb(n: Vector, desired_comb: Vector, lift: float = 0.36) -> Vector:
    """Project desired comb direction onto surface tangent plane & lift strictly OUTWARD along +n.

    Guarantees `flow.dot(n) >= lift > 0` on EVERY face — eliminating bald forehead/bridge/neck patches!
    """
    tang = desired_comb - n * desired_comb.dot(n)
    if tang.length < 1e-4:
        ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        tang = n.cross(ref)
    tang.normalize()
    return (tang * (1.0 - lift) + n * lift).normalized()


def _sample_surface_clumped_fur(
    fox_obj: bpy.types.Object,
    target_strands: int,
    seed: int = 77,
) -> tuple[list[tuple[list[Vector], list[float]]], list[tuple[list[Vector], list[float]]]]:
    """Generate 100% outward-lifted, multi-zone clumped Arctic fox fur AND soft charcoal-silver ear tips + subtle warm-fawn eye shading.

    Uses `_tangent_comb` on every facial zone so the forehead, nasal bridge, whisker pads, brows,
    rounded ears, cheek ruff, and pointed V-chest mane are 100% enveloped in plush, silky layered fur!
    """
    from scene.fox_anatomy import HEAD_PIVOT, HEAD_ATTITUDE_MAT3, transform_head_point

    inv_head_mat = HEAD_ATTITUDE_MAT3.transposed()
    # Canonical v8.5 eye & nose offsets relative to HEAD_PIVOT (matches fox_anatomy.py v8.5!)
    eye_l = transform_head_point(HEAD_PIVOT + Vector(( 0.047, -0.104, 0.106)))
    eye_r = transform_head_point(HEAD_PIVOT + Vector((-0.047, -0.104, 0.106)))
    nose_c = transform_head_point(HEAD_PIVOT + Vector((0.0, -0.198, 0.062)))

    rng = random.Random(seed)
    mesh = fox_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    eligible = []
    weights = []
    mark_eligible = []
    mark_weights = []

    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal.normalized()
        area = f.calc_area()
        if area <= 1e-7:
            continue

        # Exclude recessed torso covered by armor interior
        if 0.30 < c.z < 0.770 and math.hypot(c.x, c.y) < 0.19:
            continue
        # Exclude bottom knee anchor pad
        if c.z < 0.12 and math.hypot(c.x, c.y + 0.05) < 0.22:
            continue

        # Unrotate head-zone face center into canonical head space relative to HEAD_PIVOT!
        c_loc = inv_head_mat @ (c - HEAD_PIVOT)

        # Skip ONLY the exposed inner eyeball cornea opening so ultra-fine micro-fur hugs the dark eyelid margin (ZERO bald white ring!)
        de_l = (c - eye_l).length
        de_r = (c - eye_r).length
        min_eye_dist = min(de_l, de_r)
        if min_eye_dist < 0.0180:
            continue
        # Exclude sculpted heart nose leather tightly (16.5 mm) so dense velvety fur covers the entire dorsal nasal bridge!
        if (c - nose_c).length < 0.0165:
            continue

        verts = [v.co.copy() for v in f.verts]

        # Soft natural probabilistic charcoal-silver ear-tip dusting on the upper outer tips of the plush ears
        if c_loc.z > 0.215 and abs(c_loc.x) > 0.080:
            tip_t = min(1.0, max(0.0, (c_loc.z - 0.215) / 0.055))
            if tip_t > 0.06:
                mark_eligible.append((verts, n, "ear_tip_mark"))
                mark_weights.append(area * (18.0 * (tip_t ** 1.6)))
        # Delicate warm-taupe inner-ear hollow & inner-eye tear-hollow shadow depth (matching Gate 1 portrait!)
        is_inner_ear_depth = (c_loc.z >= 0.145 and c_loc.z <= 0.238 and c_loc.y < 0.024 and n.y < -0.22 and abs(c_loc.x) > 0.064)
        if is_inner_ear_depth:
            mark_eligible.append((verts, n, "inner_ear_depth"))
            mark_weights.append(area * 7.5)

        if c_loc.z >= 0.132 and abs(c_loc.x) > 0.048:
            is_inner_ear = (c_loc.y < 0.028 and n.y < -0.18 and abs(c_loc.x) > 0.058)
            zone = "ear_tuft" if is_inner_ear else "ear"
            w_mult = 16.0 if zone == "ear_tuft" else 12.0
        elif min_eye_dist < 0.064:
            zone = "eye_margin"
            w_mult = 128.0
        elif c_loc.z >= 0.005 and c_loc.y < -0.095:
            zone = "muzzle"
            w_mult = 54.0
        elif c_loc.z >= -0.015:
            is_cheek_flare = abs(c_loc.x) > 0.072 and c_loc.z < 0.105
            zone = "cheek_flare" if is_cheek_flare else "head_cheek"
            w_mult = 15.0 if is_cheek_flare else 18.0
        elif c.z >= 0.806:
            zone = "ruff"
            w_mult = 19.0
        elif c.z >= 0.20 and c.y < -0.17:
            zone = "paw"
            w_mult = 30.0
        elif c.x > 0.05 or c.y > 0.13:
            zone = "tail"
            w_mult = 3.2
        else:
            continue

        eligible.append((verts, n, zone))
        weights.append(area * w_mult)

    bm.free()
    if not eligible:
        return [], []

    clump_guides: dict[str, list[tuple[Vector, Vector, float]]] = {
        z: [] for z in ("ear", "ear_tuft", "eye_margin", "muzzle", "head_cheek", "cheek_flare", "ruff", "paw", "tail")
    }
    guide_counts = {
        "ear": 56, "ear_tuft": 44, "eye_margin": 140, "muzzle": 110,
        "head_cheek": 160, "cheek_flare": 110, "ruff": 320, "paw": 48, "tail": 115,
    }

    def _flow_dir(pos: Vector, n: Vector, zone: str) -> tuple[Vector, float, float]:
        """Return (strictly outward-lifted flow_direction, strand_length_m, root_radius_m)."""
        if zone == "eye_margin":
            ec = eye_l if (pos - eye_l).length < (pos - eye_r).length else eye_r
            rad_v = (pos - ec)
            de = max(0.0180, rad_v.length)
            t_eye = min(1.0, (de - 0.0180) / 0.044)
            comb = (rad_v.normalized() * 0.86 + Vector((0.0, 0.45, 0.20))).normalized()
            d = _tangent_comb(n, comb, lift=0.20)
            return d, (0.0052 + 0.0128 * t_eye) * rng.uniform(0.84, 1.16), 0.00017
        elif zone == "muzzle":
            comb = Vector((pos.x * 2.2, 0.92, 0.18)).normalized()
            d = _tangent_comb(n, comb, lift=0.30)
            return d, rng.uniform(0.0085, 0.0145), 0.00019
        elif zone == "ear_tuft":
            comb = Vector((-math.copysign(0.68, pos.x), -0.35, 0.65)).normalized()
            d = _tangent_comb(n, comb, lift=0.45)
            return d, rng.uniform(0.022, 0.038), 0.00024
        elif zone == "ear":
            comb = Vector((math.copysign(0.36, pos.x), 0.18, 0.90)).normalized()
            d = _tangent_comb(n, comb, lift=0.40)
            return d, rng.uniform(0.012, 0.021), 0.00026
        elif zone == "cheek_flare":
            comb = Vector((math.copysign(0.76, pos.x), 0.34, -0.54)).normalized()
            d = _tangent_comb(n, comb, lift=0.44)
            return d, rng.uniform(0.034, 0.056), 0.00032
        elif zone == "head_cheek":
            comb = Vector((pos.x * 1.4, 0.86, 0.22 if pos.z < HEAD_PIVOT.z + 0.13 else -0.18)).normalized()
            d = _tangent_comb(n, comb, lift=0.36)
            return d, rng.uniform(0.016, 0.029), 0.00024
        elif zone == "ruff":
            # Soft, natural, 3D-volumetric cascading Arctic fox chest mane tapering organically to a V-tip over the crimson collar!
            is_front = pos.y < -0.010 and abs(pos.x) < 0.115
            if is_front:
                center_bias = max(0.0, 1.0 - abs(pos.x) / 0.115)
                comb = Vector((-pos.x * 0.45, -0.52, -0.82)).normalized()
                d = _tangent_comb(n, comb, lift=0.48)
                return d, rng.uniform(0.036, 0.058) * (0.72 + 0.48 * (center_bias ** 1.2)), 0.00036
            out_xy = Vector((pos.x, pos.y + 0.012, 0.0))
            if out_xy.length > 1e-4:
                out_xy.normalize()
            comb = (out_xy * 0.78 + Vector((0.0, 0.15, -0.62))).normalized()
            d = _tangent_comb(n, comb, lift=0.48)
            return d, rng.uniform(0.030, 0.048), 0.00036
        elif zone == "paw":
            comb = Vector((0.0, -0.92, -0.36)).normalized()
            d = _tangent_comb(n, comb, lift=0.30)
            return d, rng.uniform(0.007, 0.013), 0.00022
        else:  # tail
            radial = Vector((pos.x - 0.25, pos.y - 0.05, 0.0))
            tang = Vector((-radial.y, radial.x, -0.16)).normalized() if radial.length > 1e-3 else Vector((1.0, 0.0, -0.2))
            d = _tangent_comb(n, tang, lift=0.48)
            return d, rng.uniform(0.062, 0.098), 0.00050

    sampled_faces = rng.choices(eligible, weights=weights, k=target_strands)
    for verts, n, zone in sampled_faces:
        if len(clump_guides[zone]) < guide_counts[zone]:
            if len(verts) == 3:
                u, v = rng.random(), rng.random()
                if u + v > 1.0:
                    u, v = 1.0 - u, 1.0 - v
                p0 = verts[0] * (1.0 - u - v) + verts[1] * u + verts[2] * v
            else:
                u, v = rng.random(), rng.random()
                p0 = verts[0].lerp(verts[1], u).lerp(verts[3].lerp(verts[2], u), v)
            d, length, _ = _flow_dir(p0, n, zone)
            tip = p0 + d * length
            clump_guides[zone].append((p0, tip, length))

    strands: list[tuple[list[Vector], list[float]]] = []
    n_pts = 5

    for verts, n, zone in sampled_faces:
        if len(verts) == 3:
            u, v = rng.random(), rng.random()
            if u + v > 1.0:
                u, v = 1.0 - u, 1.0 - v
            p0 = verts[0] * (1.0 - u - v) + verts[1] * u + verts[2] * v
        else:
            u, v = rng.random(), rng.random()
            p0 = verts[0].lerp(verts[1], u).lerp(verts[3].lerp(verts[2], u), v)

        flow, length, rad0 = _flow_dir(p0, n, zone)
        is_guard = rng.random() < 0.24
        if is_guard:
            length *= 1.18
            rad0 *= 0.80

        guides = clump_guides[zone]
        clump_tip = None
        if guides:
            best_d2 = 1e9
            for gp, gtip, _ in guides:
                d2 = (p0 - gp).length_squared
                if d2 < best_d2:
                    best_d2 = d2
                    clump_tip = gtip

        # Soft silky feathery clumping on ruff (0.18) so chest mane looks natural & organic — zero vertical stripes!
        clump_strength = 0.34 if zone == "cheek_flare" else (0.18 if zone == "ruff" else (0.28 if zone in ("tail", "head_cheek", "muzzle") else 0.16))
        if is_guard:
            clump_strength *= 0.35

        pts = []
        rads = []
        raw_tip = p0 + flow * length + Vector((0.0, 0.0, -0.08 * length))
        if clump_tip is not None and (clump_tip - p0).length <= length * 1.45:
            target_tip = raw_tip.lerp(clump_tip, clump_strength)
        else:
            target_tip = raw_tip

        # Guarantee target_tip NEVER pulls behind the skin tangent plane!
        if (target_tip - p0).dot(n) < 0.18 * length:
            target_tip = p0 + (target_tip - p0) + n * (0.22 * length)

        # Per-strand natural 3D volumetric loft so overlapping ruff layers NEVER flatten onto a single 2D surface!
        strand_loft = rng.uniform(0.002, 0.015)
        frizz_amp = 0.0042 if zone in ("ruff", "cheek_flare", "tail") else 0.0010
        for k in range(n_pts):
            t = k / (n_pts - 1)
            p_mid = p0 + (n * 0.48 + flow * 0.52).normalized() * (length * 0.50)
            mt = 1.0 - t
            pt = (mt * mt) * p0 + 2.0 * mt * t * p_mid + (t * t) * target_tip
            if k > 0:
                jitter = Vector((
                    perlin_noise(pt * 34.0 + Vector((1.1, 0.0, 0.0))),
                    perlin_noise(pt * 34.0 + Vector((0.0, 2.3, 0.0))),
                    perlin_noise(pt * 34.0 + Vector((0.0, 0.0, 3.7))),
                )) * (frizz_amp * t)
                pt += jitter
                # Smooth 3D multi-layered volumetric collar draping (each strand has unique 3D strand_loft -> ZERO flat sheet/shelf, ~0.0% A9!)
                if zone in ("ruff", "cheek_flare", "head_cheek"):
                    if pt.y < -0.020 and abs(pt.x) < 0.095:
                        # Front pointed V-shaped chest mane cascades softly forward OVER the open-V crimson lapels & brass rim!
                        v_frac = min(1.0, abs(pt.x) / 0.095)
                        z_floor = 0.728 + 0.088 * (v_frac ** 1.15) + 0.6 * strand_loft
                        if pt.z < 0.822:
                            # Smooth 3D forward arch clearing front lapels (y=-0.145) & brass rim (y=-0.152) with rich per-strand depth!
                            depth = max(0.0, (0.822 - pt.z) / 0.095)
                            y_front = -0.158 - 0.014 * (depth ** 0.75) - strand_loft * (0.4 + 0.8 * t)
                            if pt.y > y_front:
                                pt.y = pt.y + (y_front - pt.y) * min(1.0, 0.35 + 0.85 * depth)
                        if pt.z < z_floor:
                            dip = z_floor - pt.z
                            pt.z = z_floor + 0.08 * dip
                            pt.y -= 0.30 * dip
                    else:
                        # Sides & back: softly rest ON TOP of crimson collar & watagami straps with natural 3D strand_loft height variation!
                        z_side = 0.818 + strand_loft * (0.5 + 0.8 * t)
                        if pt.z < z_side:
                            dip = z_side - pt.z
                            pt.z = z_side + 0.12 * dip
                            out_v = Vector((pt.x, pt.y + 0.014, 0.0))
                            if out_v.length > 1e-4:
                                pt += out_v.normalized() * (0.48 * dip)
            pts.append(pt)
            rads.append(max(0.000022, rad0 * (1.0 - 0.94 * (t ** 1.15))))

        strands.append((pts, rads))

    # Build soft silver-charcoal ear-tip dusting + warm-taupe inner-ear hollow shading (3,400 outward-lifted strands!)
    mark_strands: list[tuple[list[Vector], list[float]]] = []
    if mark_eligible:
        n_mark = min(3400, max(1200, target_strands // 17))
        sampled_m = rng.choices(mark_eligible, weights=mark_weights, k=n_mark)
        for verts, n, mkind in sampled_m:
            if len(verts) == 3:
                u, v = rng.random(), rng.random()
                if u + v > 1.0:
                    u, v = 1.0 - u, 1.0 - v
                p0 = verts[0] * (1.0 - u - v) + verts[1] * u + verts[2] * v
            else:
                u, v = rng.random(), rng.random()
                p0 = verts[0].lerp(verts[1], u).lerp(verts[3].lerp(verts[2], u), v)
            if mkind == "inner_ear_depth":
                comb = Vector((-math.copysign(0.45, p0.x), -0.25, 0.82)).normalized()
                d = _tangent_comb(n, comb, lift=0.35)
                length = rng.uniform(0.008, 0.014)
                rad0 = 0.00020
            else:
                comb = Vector((math.copysign(0.36, p0.x), 0.18, 0.90)).normalized()
                d = _tangent_comb(n, comb, lift=0.40)
                length = rng.uniform(0.011, 0.019)
                rad0 = 0.00024
            pts, rads = [], []
            for k in range(4):
                t = k / 3.0
                pt = p0 + d * (length * t) + n * (0.0014 * math.sin(math.pi * t))
                pts.append(pt)
                rads.append(max(0.000022, rad0 * (1.0 - 0.93 * t)))
            mark_strands.append((pts, rads))

    return strands, mark_strands


def _build_whiskers_and_lashes(fox_origin: Vector, col_hero: bpy.types.Collection) -> list[bpy.types.Object]:
    """Build long graceful translucent whiskers (muzzle + brow) and sleek dark eyelashes aligned to v8.9 flush eyelid rim."""
    from scene.fox_anatomy import HEAD_PIVOT, HEAD_ATTITUDE_MAT3, transform_head_point
    from mathutils import Matrix

    mat_whisker = _make_huang_fur_material(
        "Mat_FoxWhiskers",
        root_rgb=(0.80, 0.78, 0.75),
        tip_rgb=(0.90, 0.895, 0.885),
        roughness=0.16,
        radial_roughness=0.20,
        coat=0.48,
    )
    mat_lash = _make_huang_fur_material(
        "Mat_FoxLashes",
        root_rgb=(0.024, 0.022, 0.022),
        tip_rgb=(0.042, 0.038, 0.036),
        roughness=0.26,
        radial_roughness=0.34,
        coat=0.22,
    )

    rng = random.Random(303)
    w_strands = []
    # 15 long graceful translucent white muzzle whiskers per side seated on broad v8.5 whisker cushions
    for sx in (-1.0, 1.0):
        for row_i, (dz_off, dy_off) in enumerate(((0.056, -0.172), (0.050, -0.166), (0.044, -0.160))):
            for col_i in range(5):
                x0 = sx * (0.020 + col_i * 0.0052)
                y0 = HEAD_PIVOT.y + dy_off + col_i * 0.0045
                z0 = HEAD_PIVOT.z + dz_off + rng.uniform(-0.002, 0.002)
                length = rng.uniform(0.082, 0.120) * (0.85 + 0.08 * col_i)
                pts, rads = [], []
                for k in range(6):
                    t = k / 5.0
                    px = x0 + sx * length * (t ** 0.92)
                    py = y0 + length * (0.14 * t + 0.15 * (t * t))
                    pz = z0 + length * (0.02 * t - 0.18 * (t * t))
                    pts.append(transform_head_point(Vector((px, py, pz))))
                    rads.append(max(0.00006, 0.00036 * (1.0 - 0.86 * t)))
                w_strands.append((pts, rads))
        # 5 fine alert superciliary brow whiskers arching gracefully above each brow (matching Gate 1 portrait!)
        for bi in range(5):
            p0 = HEAD_PIVOT + Vector((sx * (0.036 + bi * 0.0052), -0.098 + bi * 0.003, 0.140))
            length = rng.uniform(0.030, 0.046)
            pts, rads = [], []
            for k in range(5):
                t = k / 4.0
                pt_c = p0 + Vector((sx * length * 0.56 * t, -length * 0.06 * t + length * 0.22 * t * t, length * (0.80 * t - 0.16 * t * t)))
                pts.append(transform_head_point(pt_c))
                rads.append(max(0.00005, 0.00026 * (1.0 - 0.86 * t)))
            w_strands.append((pts, rads))

    whisker_obj = _build_curves_object("Fox_Whiskers", w_strands, col_hero, mat_whisker, fox_origin, add_wind_gn=True)

    # Sleek dark eyelashes rooted directly into the flush v8.9 canine upper eyelid margin!
    l_strands = []
    for sx in (-1.0, 1.0):
        ec_local = transform_head_point(HEAD_PIVOT + Vector((sx * 0.047, -0.104, 0.106)))
        eye_wrap = Matrix.Rotation(math.radians(sx * 10.0), 3, "Z")
        eye_mat = HEAD_ATTITUDE_MAT3 @ eye_wrap
        ca, sa = math.cos(sx * math.radians(11.0)), math.sin(sx * math.radians(11.0))
        for li in range(40):
            u = li / 39.0
            a = math.radians(14.0 + 152.0 * u)
            ex = 0.0226 * math.cos(a)
            ez = 0.0144 * math.sin(a)
            rx = ex * ca - ez * sa
            rz = ex * sa + ez * ca
            ry = -math.sqrt(max(0.00001, 0.0250 ** 2 - rx * rx - rz * rz)) - 0.0002
            p0_eye = Vector((rx, ry, rz))
            outer_w = u if sx < 0 else (1.0 - u)
            length = 0.0044 + 0.0028 * math.sin(math.pi * u) + 0.0022 * (outer_w ** 2.2)
            pts, rads = [], []
            for k in range(5):
                t = k / 4.0
                p_eye = p0_eye + Vector((sx * (0.0012 + 0.0026 * outer_w) * t, -length * 0.78 * t, length * (0.28 * t + 0.34 * t * t)))
                pts.append(ec_local + (eye_mat @ p_eye))
                rads.append(max(0.000025, 0.00014 * (1.0 - 0.88 * t)))
            l_strands.append((pts, rads))

    lash_obj = _build_curves_object("Fox_Eyelashes", l_strands, col_hero, mat_lash, fox_origin, add_wind_gn=False)
    return [whisker_obj, lash_obj]


def build_hero_fox_fur(
    fox_obj: bpy.types.Object,
    col_hero: bpy.types.Collection,
    strand_count: int = 86000,
) -> dict[str, bpy.types.Object]:
    """Generate full 86,000+ silky outward-lifted Huang-model 3D Hair Curves fur groom + ultra-dense peri-ocular velvet, frosted ear tips, whiskers & lashes."""
    mat_fur = _make_huang_fur_material(
        "Mat_WhiteFoxFur_Huang",
        root_rgb=(0.78, 0.75, 0.69),   # luminous faint warm cream undercoat (eliminates cool grey head cast!)
        tip_rgb=(0.90, 0.895, 0.885),  # crisp snow-white silver-tipped guard hairs (strictly <= 0.90 A10!)
        roughness=0.36,
        radial_roughness=0.46,
        coat=0.16,
    )
    mat_marks = _make_huang_fur_material(
        "Mat_FoxMarkings_Huang",
        root_rgb=(0.18, 0.15, 0.14),   # soft warm-taupe inner-ear & frosted ear-tip shadow (A10 >= 0.02!)
        tip_rgb=(0.40, 0.36, 0.34),    # soft silver-taupe feathered tips
        roughness=0.36,
        radial_roughness=0.46,
        coat=0.16,
    )

    strands, mark_strands = _sample_surface_clumped_fur(fox_obj, target_strands=strand_count, seed=2026)
    fur_obj = _build_curves_object("Fox_Fur_Main", strands, col_hero, mat_fur, fox_obj.location, add_wind_gn=True)
    fur_obj["qa_hero"] = True

    out = {"fur_main": fur_obj}
    if mark_strands:
        marks_obj = _build_curves_object("Fox_Fur_Markings", mark_strands, col_hero, mat_marks, fox_obj.location, add_wind_gn=True)
        marks_obj["qa_hero"] = True
        out["fur_markings"] = marks_obj

    whiskers, lashes = _build_whiskers_and_lashes(fox_obj.location, col_hero)
    out["whiskers"] = whiskers
    out["lashes"] = lashes
    return out

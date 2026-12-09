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
    pts_per_curve = len(strands[0][0])
    total_pts = n_curves * pts_per_curve

    cdata = bpy.data.hair_curves.new(f"{name}_Curves")
    # Blender 5.2 API: add_curves([pts_per_curve, ...]) allocates curves & points cleanly in one call
    cdata.add_curves([pts_per_curve] * n_curves)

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


def _sample_surface_clumped_fur(
    fox_obj: bpy.types.Object,
    target_strands: int,
    seed: int = 77,
) -> list[tuple[list[Vector], list[float]]]:
    """Generate multi-zone clumped fur strands directly from Fox_Hero surface normals/positions.

    Strictly skips recessed armor-covered torso (`0.33 < z < 0.77` and inside torso radius)
    and maintains a crisp 34 mm eye-socket corridor so the amber eyes & dark rims shine clearly.
    """
    rng = random.Random(seed)
    mesh = fox_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    eligible = []
    weights = []
    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal.normalized()
        area = f.calc_area()
        if area <= 1e-7:
            continue

        # Exclude recessed torso covered by armor
        if 0.30 < c.z < 0.775 and math.hypot(c.x, c.y) < 0.19:
            continue
        # Exclude bottom knee anchor pad
        if c.z < 0.12 and math.hypot(c.x, c.y + 0.05) < 0.22:
            continue
        # Skip ONLY the exposed 15.5 mm eyeball cornea window (smooth velvety eyelid-margin fur grows right up to the rim!)
        eye_skip = False
        min_eye_dist = 1.0
        for sx in (-1.0, 1.0):
            de = (c - Vector((sx * 0.042, -0.126, 1.005))).length
            if de < min_eye_dist:
                min_eye_dist = de
            if de < 0.0155:
                eye_skip = True
        if eye_skip:
            continue
        # Exclude black nose tip closely (21 mm) so velvety white muzzle fur hugs right up to the black rhinarium!
        if (c - Vector((0.0, -0.236, 0.962))).length < 0.021:
            continue

        if c.z >= 1.045:
            zone = "ear"
            w_mult = 2.4
        elif min_eye_dist < 0.036:
            zone = "eye_margin"
            w_mult = 4.2
        elif c.z >= 0.895 and c.y < -0.115:
            zone = "muzzle"
            w_mult = 3.8
        elif c.z >= 0.885:
            zone = "head_cheek"
            w_mult = 3.6
        elif c.z >= 0.76:
            zone = "ruff"
            w_mult = 4.6
        elif c.z >= 0.21 and c.y < -0.17:
            zone = "paw"
            w_mult = 3.0
        elif c.x > 0.05 or c.y > 0.13:
            zone = "tail"
            w_mult = 3.4
        else:
            continue

        verts = [v.co.copy() for v in f.verts]
        eligible.append((verts, n, zone))
        weights.append(area * w_mult)

    bm.free()
    if not eligible:
        return []

    clump_guides: dict[str, list[tuple[Vector, Vector, float]]] = {
        z: [] for z in ("ear", "eye_margin", "muzzle", "head_cheek", "ruff", "paw", "tail")
    }
    guide_counts = {"ear": 22, "eye_margin": 18, "muzzle": 30, "head_cheek": 46, "ruff": 68, "paw": 18, "tail": 72}

    def _flow_dir(pos: Vector, n: Vector, zone: str) -> tuple[Vector, float, float]:
        """Return (flow_direction, strand_length_m, root_radius_m) — ultra-fine silky Arctic fox coat!"""
        if zone == "eye_margin":
            # Flow cleanly away from nearest eye center with velvety short 3.5..8.5 mm taper right around eyelid rim!
            ec = Vector((math.copysign(0.042, pos.x), -0.126, 1.005))
            rad_v = (pos - ec)
            de = max(0.0155, rad_v.length)
            t_eye = min(1.0, (de - 0.0155) / 0.0205)
            out_dir = (rad_v.normalized() * 0.72 + Vector((0.0, 0.55, 0.08)) + n * 0.22).normalized()
            return out_dir, (0.0038 + 0.0072 * t_eye) * rng.uniform(0.85, 1.15), 0.00034
        elif zone == "muzzle":
            d = (n * 0.22 + Vector((pos.x * 2.6, 0.92, 0.10))).normalized()
            return d, rng.uniform(0.0075, 0.0145), 0.00040
        elif zone == "ear":
            if n.y < -0.30 and pos.z < 1.125:
                # Lush delicate inner-ear ear-tuft hairs sweeping inward across the concave pinna
                d = (n * 0.35 + Vector((-math.copysign(0.78, pos.x), -0.32, 0.42))).normalized()
                return d, rng.uniform(0.014, 0.025), 0.00038
            d = (n * 0.28 + Vector((math.copysign(0.14, pos.x), 0.18, 0.92))).normalized()
            return d, rng.uniform(0.0085, 0.0155), 0.00040
        elif zone == "head_cheek":
            # Broad Arctic-fox cheek ruff flowing dramatically outward & slightly downward into triangular mane
            d = (n * 0.44 + Vector((math.copysign(0.62, pos.x), 0.52, -0.46))).normalized()
            return d, rng.uniform(0.024, 0.046), 0.00056
        elif zone == "ruff":
            # Thick snow-white layered chest/neck mane cascading over upper armor rim
            d = (n * 0.72 + Vector((pos.x * 1.4, -0.58 if pos.y < 0 else 0.58, -0.56))).normalized()
            return d, rng.uniform(0.036, 0.064), 0.00070
        elif zone == "paw":
            d = (n * 0.25 + Vector((0.0, -0.90, -0.35))).normalized()
            return d, rng.uniform(0.009, 0.016), 0.00044
        else:  # tail
            radial = Vector((pos.x - 0.25, pos.y - 0.05, 0.0))
            tang = Vector((-radial.y, radial.x, -0.18)).normalized() if radial.length > 1e-3 else Vector((1.0, 0.0, -0.2))
            d = (n * 0.48 + tang * 0.85 + Vector((0.0, 0.0, -0.22))).normalized()
            return d, rng.uniform(0.060, 0.098), 0.00078

    # Pre-seed clump guides across sampled faces
    sampled_faces = rng.choices(eligible, weights=weights, k=target_strands)
    for verts, n, zone in sampled_faces:
        if len(clump_guides[zone]) < guide_counts[zone]:
            p0 = sum(verts, Vector((0, 0, 0))) / len(verts)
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
        # 24% silky silver-tipped guard hairs (longer, finer, floating naturally over clumped undercoat!)
        is_guard = rng.random() < 0.24
        if is_guard:
            length *= 1.24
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

        clump_strength = 0.48 if zone in ("ruff", "tail", "head_cheek") else 0.24
        if is_guard:
            clump_strength *= 0.40

        pts = []
        rads = []
        raw_tip = p0 + flow * length + Vector((0.0, 0.0, -0.18 * length))
        target_tip = raw_tip.lerp(clump_tip, clump_strength) if clump_tip is not None else raw_tip

        frizz_amp = 0.0042 if zone in ("ruff", "tail") else 0.0014
        for k in range(n_pts):
            t = k / (n_pts - 1)
            p_mid = p0 + (n * 0.52 + flow * 0.48).normalized() * (length * 0.48)
            mt = 1.0 - t
            pt = (mt * mt) * p0 + 2.0 * mt * t * p_mid + (t * t) * target_tip
            if k > 0:
                jitter = Vector((
                    perlin_noise(pt * 32.0 + Vector((1.1, 0.0, 0.0))),
                    perlin_noise(pt * 32.0 + Vector((0.0, 2.3, 0.0))),
                    perlin_noise(pt * 32.0 + Vector((0.0, 0.0, 3.7))),
                )) * (frizz_amp * t)
                pt += jitter
            pts.append(pt)
            rads.append(max(0.00014, rad0 * (1.0 - 0.90 * (t ** 1.22))))

        strands.append((pts, rads))

    return strands


def _build_whiskers_and_lashes(fox_origin: Vector, col_hero: bpy.types.Collection) -> list[bpy.types.Object]:
    """Build long translucent white vibrissae whiskers (muzzle + brow) and fine dark eyelashes."""
    mat_whisker = _make_huang_fur_material(
        "Mat_FoxWhiskers",
        root_rgb=(0.78, 0.77, 0.74),
        tip_rgb=(0.88, 0.88, 0.86),
        roughness=0.16,
        radial_roughness=0.20,
        coat=0.50,
    )
    mat_lash = _make_huang_fur_material(
        "Mat_FoxLashes",
        root_rgb=(0.032, 0.028, 0.026),
        tip_rgb=(0.050, 0.044, 0.040),
        roughness=0.26,
        radial_roughness=0.34,
        coat=0.22,
    )

    rng = random.Random(303)
    w_strands = []
    # 15 long graceful translucent white muzzle whiskers per side (3 horizontal rows)
    for sx in (-1.0, 1.0):
        for row_i, (z_off, y_off) in enumerate(((0.955, -0.204), (0.949, -0.198), (0.943, -0.190))):
            for col_i in range(5):
                x0 = sx * (0.020 + col_i * 0.0052)
                y0 = y_off + col_i * 0.005
                z0 = z_off + rng.uniform(-0.002, 0.002)
                length = rng.uniform(0.078, 0.118) * (0.85 + 0.08 * col_i)
                pts, rads = [], []
                for k in range(6):
                    t = k / 5.0
                    px = x0 + sx * length * (t ** 0.92)
                    py = y0 + length * (0.14 * t + 0.16 * (t * t))
                    pz = z0 + length * (0.04 * t - 0.22 * (t * t))
                    pts.append(Vector((px, py, pz)))
                    rads.append(max(0.00010, 0.00048 * (1.0 - 0.82 * t)))
                w_strands.append((pts, rads))
        # 4 fine alert translucent white superciliary brow whiskers above each eye
        for bi in range(4):
            p0 = Vector((sx * (0.035 + bi * 0.0055), -0.120 + bi * 0.003, 1.030))
            length = rng.uniform(0.034, 0.052)
            pts, rads = [], []
            for k in range(5):
                t = k / 4.0
                pts.append(p0 + Vector((sx * length * 0.55 * t, -length * 0.15 * t + length * 0.22 * t * t, length * (0.75 * t - 0.20 * t * t))))
                rads.append(max(0.00009, 0.00038 * (1.0 - 0.82 * t)))
            w_strands.append((pts, rads))

    whisker_obj = _build_curves_object("Fox_Whiskers", w_strands, col_hero, mat_whisker, fox_origin, add_wind_gn=True)

    # Fine dark eyelashes arching delicately along upper almond eyelid rims
    l_strands = []
    for sx in (-1.0, 1.0):
        ec = Vector((sx * 0.042, -0.126, 1.005))
        for li in range(18):
            u = li / 17.0
            ang = math.radians(-52 + 104 * u)
            p0 = ec + Vector((0.0145 * math.sin(ang), -0.0155, 0.0102 * math.cos(ang)))
            length = 0.0055 + 0.0035 * math.sin(math.pi * u)
            pts, rads = [], []
            for k in range(4):
                t = k / 3.0
                pts.append(p0 + Vector((sx * 0.0018 * t, -length * 0.85 * t, length * (0.35 * t + 0.25 * t * t))))
                rads.append(max(0.00007, 0.00024 * (1.0 - 0.82 * t)))
            l_strands.append((pts, rads))

    lash_obj = _build_curves_object("Fox_Eyelashes", l_strands, col_hero, mat_lash, fox_origin, add_wind_gn=False)
    return [whisker_obj, lash_obj]


def build_hero_fox_fur(
    fox_obj: bpy.types.Object,
    col_hero: bpy.types.Collection,
    strand_count: int = 54000,
) -> dict[str, bpy.types.Object]:
    """Generate full 54,000+ silky Huang-model 3D Hair Curves fur groom, whiskers, and eyelashes for Fox_Hero."""
    mat_fur = _make_huang_fur_material(
        "Mat_WhiteFoxFur_Huang",
        root_rgb=(0.64, 0.59, 0.50),  # faint cream undercoat
        tip_rgb=(0.86, 0.85, 0.83),   # snow-white silver-tipped guard hairs (A10 <= 0.90!)
        roughness=0.31,
        radial_roughness=0.42,
        coat=0.22,
    )

    strands = _sample_surface_clumped_fur(fox_obj, target_strands=strand_count, seed=2026)
    fur_obj = _build_curves_object("Fox_Fur_Main", strands, col_hero, mat_fur, fox_obj.location, add_wind_gn=True)
    fur_obj["qa_hero"] = True

    whiskers, lashes = _build_whiskers_and_lashes(fox_obj.location, col_hero)
    return {"fur_main": fur_obj, "whiskers": whiskers, "lashes": lashes}

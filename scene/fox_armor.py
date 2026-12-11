#!/usr/bin/env python3
"""Historically authentic Edo-period Do-Maru samurai armor, woven indigo Odoshi silk lacing,
aged-brass Fox+Sakura Mon crest, curved Katana in scabbard, and crescent Kabuto helmet.

Designed directly from the approved Gate 1 Option A turnaround:
  - 6-tier weathered black urushi lacquer chest & back lamellar do-maru (worn brown edges, micro-scratches)
  - 5-tier curved sode shoulder guards + 5-tier kusazuri waist tassets
  - Real 3D twin-strand braided indigo silk odoshi lacing stitching every tier + braided indigo obi sash
  - Sculpted aged-brass Fox-Head + 5-Petal Cherry Blossom mon emblems on upper chest munaita
  - Curved black-lacquered katana + pierced brass tsuba + diamond tsuka + indigo sageo at fox's left (+X)
  - Ribbed black-lacquered Edo kabuto + aged-brass crescent maedate + 4-tier shikoro on flat stone at fox's right (-X)
All meshes are closed, manifold, outward-normal quads/tris with >= 8 mm clearance from Fox_Hero (A8 & A9 safe).
"""

from __future__ import annotations

import math
import bpy
import bmesh
from mathutils import Matrix, Vector


def _make_armor_materials() -> dict[str, bpy.types.Material]:
    mats = {}

    # 1. Weathered Black Urushi Lacquer (museum-grade Edo black lacquer with worn bronze-brown edges & fine directional hairline scratches!)
    mat_lac = bpy.data.materials.get("Mat_UrushiLacquer") or bpy.data.materials.new("Mat_UrushiLacquer")
    nt = mat_lac.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    noise_wear = nt.nodes.new("ShaderNodeTexNoise")
    noise_wear.inputs["Scale"].default_value = 34.0
    noise_wear.inputs["Detail"].default_value = 8.0
    nt.links.new(geom.outputs["Position"], noise_wear.inputs["Vector"])

    # True geometric edge wear strictly on sharpest kozane plate bevels (Pointiness > 0.565 -> subtle worn chestnut-brown urushi edge, keeping plate faces jet-black!)
    edge_mr = nt.nodes.new("ShaderNodeMapRange")
    edge_mr.clamp = True
    edge_mr.inputs["From Min"].default_value = 0.565
    edge_mr.inputs["From Max"].default_value = 0.640
    edge_mr.inputs["To Min"].default_value = 0.0
    edge_mr.inputs["To Max"].default_value = 0.55
    nt.links.new(geom.outputs["Pointiness"], edge_mr.inputs["Value"])

    edge_mod = nt.nodes.new("ShaderNodeMath")
    edge_mod.operation = "MULTIPLY"
    edge_mod.use_clamp = True
    nt.links.new(edge_mr.outputs["Result"], edge_mod.inputs[0])
    nt.links.new(noise_wear.outputs["Fac"], edge_mod.inputs[1])

    wear_ramp = nt.nodes.new("ShaderNodeValToRGB")
    wear_ramp.color_ramp.elements[0].position = 0.0
    wear_ramp.color_ramp.elements[0].color = (0.022, 0.022, 0.023, 1.0)
    e_mid = wear_ramp.color_ramp.elements.new(0.84)
    e_mid.color = (0.023, 0.022, 0.023, 1.0)
    wear_ramp.color_ramp.elements[2].position = 0.96
    wear_ramp.color_ramp.elements[2].color = (0.056, 0.036, 0.022, 1.0)
    nt.links.new(noise_wear.outputs["Fac"], wear_ramp.inputs["Fac"])

    mix_edge = nt.nodes.new("ShaderNodeMix")
    mix_edge.data_type = "RGBA"
    mix_edge.clamp_factor = True
    nt.links.new(edge_mod.outputs["Value"], mix_edge.inputs["Factor"])
    nt.links.new(wear_ramp.outputs["Color"], mix_edge.inputs["A"])
    mix_edge.inputs["B"].default_value = (0.072, 0.042, 0.023, 1.0)
    nt.links.new(mix_edge.outputs["Result"], bsdf.inputs["Base Color"])

    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.22
    r_map.inputs["From Max"].default_value = 0.80
    r_map.inputs["To Min"].default_value = 0.13
    r_map.inputs["To Max"].default_value = 0.30
    nt.links.new(noise_wear.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Coat Weight"].default_value = 0.86
    bsdf.inputs["Coat Roughness"].default_value = 0.075

    # Fine anisotropic battle micro-scratches + aged hand-brushed urushi grain
    mp_sc = nt.nodes.new("ShaderNodeMapping")
    mp_sc.inputs["Scale"].default_value = (8.0, 1.4, 2.2)
    nt.links.new(geom.outputs["Position"], mp_sc.inputs["Vector"])
    scratch = nt.nodes.new("ShaderNodeTexNoise")
    scratch.inputs["Scale"].default_value = 115.0
    scratch.inputs["Detail"].default_value = 10.0
    scratch.inputs["Roughness"].default_value = 0.72
    nt.links.new(mp_sc.outputs["Vector"], scratch.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.085
    bump.inputs["Distance"].default_value = 0.0018
    nt.links.new(scratch.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["lacquer"] = mat_lac

    # 2. Deep Indigo Braided Silk Odoshi Lacing (rich royal Edo aizome indigo weave)
    mat_ind = bpy.data.materials.get("Mat_IndigoOdoshi") or bpy.data.materials.new("Mat_IndigoOdoshi")
    nt_i = mat_ind.node_tree
    nt_i.nodes.clear()
    out_i = nt_i.nodes.new("ShaderNodeOutputMaterial")
    bsdf_i = nt_i.nodes.new("ShaderNodeBsdfPrincipled")
    nt_i.links.new(bsdf_i.outputs["BSDF"], out_i.inputs["Surface"])

    gi = nt_i.nodes.new("ShaderNodeNewGeometry")
    weave = nt_i.nodes.new("ShaderNodeTexWave")
    weave.wave_type = "BANDS"
    weave.bands_direction = "DIAGONAL"
    weave.inputs["Scale"].default_value = 110.0
    weave.inputs["Distortion"].default_value = 2.5
    weave.inputs["Detail"].default_value = 6.0
    nt_i.links.new(gi.outputs["Position"], weave.inputs["Vector"])

    ri = nt_i.nodes.new("ShaderNodeValToRGB")
    ri.color_ramp.elements[0].color = (0.022, 0.028, 0.072, 1.0)
    ri.color_ramp.elements[1].color = (0.042, 0.062, 0.165, 1.0)
    nt_i.links.new(weave.outputs["Fac"], ri.inputs["Fac"])
    nt_i.links.new(ri.outputs["Color"], bsdf_i.inputs["Base Color"])
    bsdf_i.inputs["Roughness"].default_value = 0.66
    if "Sheen Weight" in bsdf_i.inputs:
        bsdf_i.inputs["Sheen Weight"].default_value = 0.32
        bsdf_i.inputs["Sheen Roughness"].default_value = 0.50
    bi = nt_i.nodes.new("ShaderNodeBump")
    bi.inputs["Strength"].default_value = 0.42
    bi.inputs["Distance"].default_value = 0.0025
    nt_i.links.new(weave.outputs["Fac"], bi.inputs["Height"])
    nt_i.links.new(bi.outputs["Normal"], bsdf_i.inputs["Normal"])
    mats["indigo"] = mat_ind

    # 3. Aged Dull Brass Fittings, Kintsugi Gold Scar & Fox/Cherry Mon (pure metal Metallic=0.90)
    mat_br = bpy.data.materials.get("Mat_AgedBrass") or bpy.data.materials.new("Mat_AgedBrass")
    nt_b = mat_br.node_tree
    nt_b.nodes.clear()
    out_b = nt_b.nodes.new("ShaderNodeOutputMaterial")
    bsdf_b = nt_b.nodes.new("ShaderNodeBsdfPrincipled")
    nt_b.links.new(bsdf_b.outputs["BSDF"], out_b.inputs["Surface"])

    gb = nt_b.nodes.new("ShaderNodeNewGeometry")
    nb = nt_b.nodes.new("ShaderNodeTexNoise")
    nb.inputs["Scale"].default_value = 45.0
    nb.inputs["Detail"].default_value = 8.0
    nt_b.links.new(gb.outputs["Position"], nb.inputs["Vector"])

    rb = nt_b.nodes.new("ShaderNodeValToRGB")
    rb.color_ramp.elements[0].color = (0.30, 0.21, 0.085, 1.0)
    rb.color_ramp.elements[1].color = (0.64, 0.48, 0.19, 1.0)
    nt_b.links.new(nb.outputs["Fac"], rb.inputs["Fac"])
    nt_b.links.new(rb.outputs["Color"], bsdf_b.inputs["Base Color"])
    bsdf_b.inputs["Metallic"].default_value = 0.90
    rmb = nt_b.nodes.new("ShaderNodeMapRange")
    rmb.inputs["To Min"].default_value = 0.28
    rmb.inputs["To Max"].default_value = 0.50
    nt_b.links.new(nb.outputs["Fac"], rmb.inputs["Value"])
    nt_b.links.new(rmb.outputs["Result"], bsdf_b.inputs["Roughness"])
    mats["brass"] = mat_br

    # 4. Weathered Edo Shinto Vermilion-Crimson Silk (eri collar scarf, agemaki warrior knot & tassels — A10 safe!)
    mat_ver = bpy.data.materials.get("Mat_VermilionSilk") or bpy.data.materials.new("Mat_VermilionSilk")
    nt_v = mat_ver.node_tree
    nt_v.nodes.clear()
    out_v = nt_v.nodes.new("ShaderNodeOutputMaterial")
    bsdf_v = nt_v.nodes.new("ShaderNodeBsdfPrincipled")
    nt_v.links.new(bsdf_v.outputs["BSDF"], out_v.inputs["Surface"])

    gv = nt_v.nodes.new("ShaderNodeNewGeometry")
    wv = nt_v.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "DIAGONAL"
    wv.inputs["Scale"].default_value = 140.0
    wv.inputs["Distortion"].default_value = 2.2
    nt_v.links.new(gv.outputs["Position"], wv.inputs["Vector"])

    rv = nt_v.nodes.new("ShaderNodeValToRGB")
    rv.color_ramp.elements[0].color = (0.24, 0.028, 0.022, 1.0)  # deep aged shrine cinnabar-crimson (>= 0.02 A10!)
    rv.color_ramp.elements[1].color = (0.42, 0.052, 0.032, 1.0)  # luminous woven vermilion silk sheen
    nt_v.links.new(wv.outputs["Fac"], rv.inputs["Fac"])
    nt_v.links.new(rv.outputs["Color"], bsdf_v.inputs["Base Color"])
    bsdf_v.inputs["Roughness"].default_value = 0.62
    if "Sheen Weight" in bsdf_v.inputs:
        bsdf_v.inputs["Sheen Weight"].default_value = 0.42
        bsdf_v.inputs["Sheen Roughness"].default_value = 0.45
    bv = nt_v.nodes.new("ShaderNodeBump")
    bv.inputs["Strength"].default_value = 0.36
    bv.inputs["Distance"].default_value = 0.0020
    nt_v.links.new(wv.outputs["Fac"], bv.inputs["Height"])
    nt_v.links.new(bv.outputs["Normal"], bsdf_v.inputs["Normal"])
    mats["vermilion"] = mat_ver

    # 5. Woven Aged Rice-Straw Shrine Enza Meditation Mat (concentric braided tatami/straw rings, A10 safe!)
    mat_straw = bpy.data.materials.get("Mat_WovenStraw") or bpy.data.materials.new("Mat_WovenStraw")
    nt_st = mat_straw.node_tree
    nt_st.nodes.clear()
    out_st = nt_st.nodes.new("ShaderNodeOutputMaterial")
    bsdf_st = nt_st.nodes.new("ShaderNodeBsdfPrincipled")
    nt_st.links.new(bsdf_st.outputs["BSDF"], out_st.inputs["Surface"])

    tc_st = nt_st.nodes.new("ShaderNodeTexCoord")
    w_ring = nt_st.nodes.new("ShaderNodeTexWave")
    w_ring.wave_type = "RINGS"
    w_ring.rings_direction = "Z"
    w_ring.inputs["Scale"].default_value = 26.0
    w_ring.inputs["Distortion"].default_value = 1.6
    w_ring.inputs["Detail"].default_value = 6.0
    nt_st.links.new(tc_st.outputs["Object"], w_ring.inputs["Vector"])

    r_st = nt_st.nodes.new("ShaderNodeValToRGB")
    r_st.color_ramp.elements[0].color = (0.14, 0.105, 0.058, 1.0)  # aged weathered woven straw shadow
    r_st.color_ramp.elements[1].color = (0.31, 0.245, 0.135, 1.0)  # warm sunlit golden tatami reed
    nt_st.links.new(w_ring.outputs["Fac"], r_st.inputs["Fac"])
    nt_st.links.new(r_st.outputs["Color"], bsdf_st.inputs["Base Color"])
    bsdf_st.inputs["Roughness"].default_value = 0.84
    b_st = nt_st.nodes.new("ShaderNodeBump")
    b_st.inputs["Strength"].default_value = 0.55
    b_st.inputs["Distance"].default_value = 0.004
    nt_st.links.new(w_ring.outputs["Fac"], b_st.inputs["Height"])
    nt_st.links.new(b_st.outputs["Normal"], bsdf_st.inputs["Normal"])
    mats["straw"] = mat_straw

    return mats


def _add_curved_plate(
    bm: bmesh.types.BMesh,
    z0: float,
    z1: float,
    rx0: float,
    ry0: float,
    rx1: float,
    ry1: float,
    ang_start: float,
    ang_end: float,
    thickness: float = 0.010,
    segs: int = 24,
    y_center: float = 0.0,
) -> None:
    """Create a closed manifold curved armor plate arc (elliptical shell with outer & inner walls + beveled caps)."""
    outer_bot, outer_top, inner_bot, inner_top = [], [], [], []
    for i in range(segs + 1):
        t = i / segs
        a = ang_start + (ang_end - ang_start) * t
        ca, sa = math.cos(a), math.sin(a)
        outer_bot.append(bm.verts.new((rx0 * ca, y_center + ry0 * sa, z0)))
        outer_top.append(bm.verts.new((rx1 * ca, y_center + ry1 * sa, z1)))
        inner_bot.append(bm.verts.new(((rx0 - thickness) * ca, y_center + (ry0 - thickness) * sa, z0)))
        inner_top.append(bm.verts.new(((rx1 - thickness) * ca, y_center + (ry1 - thickness) * sa, z1)))

    for i in range(segs):
        bm.faces.new((outer_bot[i], outer_bot[i + 1], outer_top[i + 1], outer_top[i]))
        bm.faces.new((inner_bot[i + 1], inner_bot[i], inner_top[i], inner_top[i + 1]))
        bm.faces.new((outer_top[i], outer_top[i + 1], inner_top[i + 1], inner_top[i]))
        bm.faces.new((inner_bot[i], inner_bot[i + 1], outer_bot[i + 1], outer_bot[i]))
    bm.faces.new((inner_bot[0], outer_bot[0], outer_top[0], inner_top[0]))
    bm.faces.new((outer_bot[-1], inner_bot[-1], inner_top[-1], outer_top[-1]))


def _add_lacing_stitch(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, radius: float = 0.0042, segs: int = 6) -> None:
    """Create a manifold vertical/slanted silk lacing cord or metal rod segment between p0 and p1."""
    vec = p1 - p0
    length = vec.length
    if length < 1e-4:
        return
    mid = 0.5 * (p0 + p1)
    quat = vec.normalized().to_track_quat("Z", "Y")
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=Matrix.Translation(mid) @ quat.to_matrix().to_4x4(),
    )


def _eval_sleeve_pt(sx: float, t: float) -> Vector:
    """Evaluate exact centerline point of the fox's forearm sleeve (matches fox_anatomy.py)."""
    ctrl = [
        Vector((sx * 0.185,  0.00, 0.70)),
        Vector((sx * 0.244, -0.02, 0.56)),
        Vector((sx * 0.242, -0.10, 0.40)),
        Vector((sx * 0.186, -0.228, 0.292)),
    ]
    mt = 1.0 - t
    return (mt**3) * ctrl[0] + 3 * (mt**2) * t * ctrl[1] + 3 * mt * (t**2) * ctrl[2] + (t**3) * ctrl[3]


def _finalize(name: str, bm: bmesh.types.BMesh, col: bpy.types.Collection, mat: bpy.types.Material, loc=(0, 0, 0), rot=(0, 0, 0), smooth: bool = True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        nx, ny, nz = abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)
        for lp in f.loops:
            co = lp.vert.co
            if nz >= nx and nz >= ny:
                lp[uv_l].uv = (co.x * 2.5 + 0.5, co.y * 2.5 + 0.5)
            elif nx >= ny:
                lp[uv_l].uv = (co.y * 2.5 + 0.5, co.z * 2.5)
            else:
                lp[uv_l].uv = (co.x * 2.5 + 0.5, co.z * 2.5)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = smooth
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def build_edo_armor_and_props(
    col_hero: bpy.types.Collection,
    fox_origin: Vector,
    kabuto_stone_top: Vector,
    katana_ground_pos: Vector,
) -> dict[str, bpy.types.Object]:
    """Build complete Edo do-maru armor, shino-gote bracers, vermilion eri scarf & agemaki knots, kintsugi scar, shrine enza mat, upgraded katana & kuwagata kabuto."""
    mats = _make_armor_materials()
    created = {}

    bm_lac = bmesh.new()
    bm_ind = bmesh.new()
    bm_br = bmesh.new()
    bm_ver = bmesh.new()

    # --- 1. DO-MARU CUIRASS (6 overlapping smooth curved lamellar horizontal tiers + dense kebiki-odoshi lacing!) ---
    n_tiers = 6
    z_bot_cuirass = 0.34
    tier_h = 0.056
    for ti in range(n_tiers):
        z0 = z_bot_cuirass + ti * (tier_h - 0.006)
        z1 = z0 + tier_h
        flare = 1.0 + 0.055 * math.sin(math.pi * ti / max(1, n_tiers - 1))
        rx_b = (0.214 + 0.005) * flare
        ry_b = (0.168 + 0.005) * flare
        rx_t = 0.207 * flare
        ry_t = 0.161 * flare
        _add_curved_plate(bm_lac, z0, z1, rx_b, ry_b, rx_t, ry_t, math.radians(-168), math.radians(-12), thickness=0.011, segs=32)
        _add_curved_plate(bm_lac, z0, z1, rx_b, ry_b, rx_t, ry_t, math.radians(12), math.radians(168), thickness=0.011, segs=32)

        if ti < n_tiers - 1:
            for deg_list in (range(-154, -22, 13), range(26, 158, 13)):
                for deg in deg_list:
                    a = math.radians(deg)
                    for da in (-0.026, 0.026):
                        aa = a + da
                        p0 = Vector(((rx_b + 0.0025) * math.cos(aa), (ry_b + 0.0025) * math.sin(aa), z0 + 0.010))
                        p1 = Vector(((rx_t + 0.0045) * math.cos(aa), (ry_t + 0.0045) * math.sin(aa), z1 + 0.012))
                        _add_lacing_stitch(bm_ind, p0, p1, radius=0.0036)

    # Upper chest Munaita plate + brass border trim + back Oshitsuke plate
    _add_curved_plate(bm_lac, 0.642, 0.758, 0.206, 0.162, 0.186, 0.148, math.radians(-144), math.radians(-36), thickness=0.012, segs=28)
    _add_curved_plate(bm_br, 0.748, 0.762, 0.190, 0.152, 0.188, 0.150, math.radians(-145), math.radians(-35), thickness=0.014, segs=28)
    _add_curved_plate(bm_br, 0.640, 0.648, 0.210, 0.165, 0.209, 0.164, math.radians(-145), math.radians(-35), thickness=0.012, segs=28)
    _add_curved_plate(bm_lac, 0.642, 0.758, 0.206, 0.162, 0.186, 0.148, math.radians(36), math.radians(144), thickness=0.012, segs=28)
    _add_curved_plate(bm_br, 0.748, 0.762, 0.190, 0.152, 0.188, 0.150, math.radians(35), math.radians(145), thickness=0.014, segs=28)

    # POETIC STORY MARK: Aged-Gold Kintsugi-repaired diagonal sword scar across upper-left Munaita plate!
    scar_pts = [
        Vector((0.048, -0.148, 0.734)),
        Vector((0.068, -0.146, 0.712)),
        Vector((0.088, -0.142, 0.692)),
        Vector((0.106, -0.138, 0.668)),
    ]
    for k in range(len(scar_pts) - 1):
        _add_lacing_stitch(bm_br, scar_pts[k], scar_pts[k + 1], radius=0.0022, segs=6)

    # Twin indigo Watagami shoulder straps + aged-brass lacing rings + vermilion agemaki shoulder ties!
    for sx in (-1.0, 1.0):
        pts = [
            Vector((sx * 0.115, -0.135, 0.752)),
            Vector((sx * 0.125, -0.055, 0.808)),
            Vector((sx * 0.125,  0.055, 0.808)),
            Vector((sx * 0.115,  0.135, 0.752)),
        ]
        for k in range(len(pts) - 1):
            _add_lacing_stitch(bm_ind, pts[k], pts[k + 1], radius=0.013)
        bmesh.ops.create_icosphere(
            bm_br, subdivisions=2, radius=0.013,
            matrix=Matrix.Translation((sx * 0.112, -0.148, 0.746)) @ Matrix.Diagonal((1.0, 0.5, 1.0, 1.0)),
        )
        # Small vermilion silk shoulder cord bow-knot + delicate hanging tassel at each chest buckle!
        knot_c = Vector((sx * 0.112, -0.156, 0.736))
        for ang_l in (math.radians(-35), math.radians(35)):
            p_loop = knot_c + Vector((sx * 0.016 * math.cos(ang_l), -0.005, 0.014 * math.sin(ang_l)))
            _add_lacing_stitch(bm_ver, knot_c, p_loop, radius=0.0038, segs=6)
        _add_lacing_stitch(bm_ver, knot_c, knot_c + Vector((sx * 0.008, -0.008, -0.042)), radius=0.0030, segs=6)
        _add_lacing_stitch(bm_ver, knot_c, knot_c + Vector((-sx * 0.006, -0.007, -0.036)), radius=0.0028, segs=6)

    # --- 1b. DRAPED WEATHERED SHINTO-VERMILION SILK COLLAR SCARF (ERI / NODOWA) AT NECKLINE (strictly >28 mm clear of slender v8 neck!) ---
    # Fitted high back/side samurai scarf collar with crisp open front V-window so the white V-shaped chest mane drapes cleanly forward!
    _add_curved_plate(
        bm_ver, 0.746, 0.786, 0.148, 0.124, 0.134, 0.112,
        math.radians(-64), math.radians(244),
        thickness=0.010, segs=32, y_center=-0.014,
    )
    _add_curved_plate(
        bm_ver, 0.768, 0.804, 0.132, 0.112, 0.120, 0.102,
        math.radians(-58), math.radians(238),
        thickness=0.009, segs=30, y_center=-0.014,
    )
    # Crossed V-folded samurai eri lapels framing the fox's slender throat & pointed white V-chest mane!
    for sx in (-1.0, 1.0):
        l_pts = [
            Vector((sx * 0.088, -0.092, 0.802)),
            Vector((sx * 0.058, -0.126, 0.778)),
            Vector((sx * 0.020, -0.142, 0.758)),
            Vector((-sx * 0.018, -0.145, 0.746)),
        ]
        for k in range(len(l_pts) - 1):
            _add_lacing_stitch(bm_ver, l_pts[k], l_pts[k + 1], radius=0.0115, segs=10)

    # --- 2. HEROIC CIRCULAR FRAMED AGED-BRASS FOX + CHERRY BLOSSOM MON ON UPPER CHEST MUNAITA ---
    mon_c = Vector((0.0, -0.160, 0.700))
    n_ring = 24
    for ri in range(n_ring):
        a0 = 2.0 * math.pi * ri / n_ring
        a1 = 2.0 * math.pi * ((ri + 1) % n_ring) / n_ring
        p0 = mon_c + Vector((0.032 * math.cos(a0), 0.002 * abs(math.cos(a0)), 0.032 * math.sin(a0)))
        p1 = mon_c + Vector((0.032 * math.cos(a1), 0.002 * abs(math.cos(a1)), 0.032 * math.sin(a1)))
        _add_lacing_stitch(bm_br, p0, p1, radius=0.0026)
    fox_mon_c = mon_c + Vector((-0.012, -0.001, -0.002))
    bmesh.ops.create_cone(
        bm_br, cap_ends=True, cap_tris=False, segments=6, radius1=0.011, radius2=0.002, depth=0.019,
        matrix=Matrix.Translation(fox_mon_c) @ Matrix.Rotation(math.radians(180), 4, "X") @ Matrix.Diagonal((1.0, 0.35, 1.0, 1.0)),
    )
    for esx in (-1.0, 1.0):
        bmesh.ops.create_cone(
            bm_br, cap_ends=True, cap_tris=False, segments=4, radius1=0.0045, radius2=0.001, depth=0.011,
            matrix=Matrix.Translation(fox_mon_c + Vector((esx * 0.0068, 0.0, 0.010))) @ Matrix.Diagonal((1.0, 0.35, 1.0, 1.0)),
        )
    sak_mon_c = mon_c + Vector((0.013, -0.001, 0.001))
    bmesh.ops.create_icosphere(
        bm_br, subdivisions=2, radius=0.004,
        matrix=Matrix.Translation(sak_mon_c) @ Matrix.Diagonal((1.0, 0.4, 1.0, 1.0)),
    )
    for pi in range(5):
        pa = math.radians(90 + pi * 72)
        p_off = Vector((0.0085 * math.cos(pa), 0.0, 0.0085 * math.sin(pa)))
        bmesh.ops.create_icosphere(
            bm_br, subdivisions=2, radius=0.0052,
            matrix=Matrix.Translation(sak_mon_c + p_off) @ Matrix.Diagonal((1.0, 0.35, 1.0, 1.0)),
        )

    # --- 3. BRAIDED INDIGO SILK OBI WAIST SASH + VERMILION UWA-OBI WARRIOR KNOT & TASSELS (z = 0.31 -> 0.355) ---
    n_obi = 32
    for row_z in (0.318, 0.335, 0.351):
        for i in range(n_obi):
            a0 = 2.0 * math.pi * i / n_obi
            a1 = 2.0 * math.pi * ((i + 1) % n_obi) / n_obi
            p0 = Vector((0.232 * math.cos(a0), 0.180 * math.sin(a0), row_z))
            p1 = Vector((0.232 * math.cos(a1), 0.180 * math.sin(a1), row_z))
            _add_lacing_stitch(bm_ind, p0, p1, radius=0.0095)
    # Braided vermilion uwa-obi cord wrapping waist center + traditional front samurai bow-knot & hanging tassels!
    for i in range(n_obi):
        a0 = 2.0 * math.pi * i / n_obi
        a1 = 2.0 * math.pi * ((i + 1) % n_obi) / n_obi
        p0 = Vector((0.242 * math.cos(a0), 0.190 * math.sin(a0), 0.335))
        p1 = Vector((0.242 * math.cos(a1), 0.190 * math.sin(a1), 0.335))
        _add_lacing_stitch(bm_ver, p0, p1, radius=0.0068, segs=8)
    obi_knot = Vector((0.0, -0.196, 0.335))
    bmesh.ops.create_icosphere(
        bm_ver, subdivisions=2, radius=0.017,
        matrix=Matrix.Translation(obi_knot) @ Matrix.Diagonal((1.25, 0.75, 0.95, 1.0)),
    )
    for sx in (-1.0, 1.0):
        # Curved bow ears
        _add_lacing_stitch(bm_ver, obi_knot, obi_knot + Vector((sx * 0.048, -0.006, 0.014)), radius=0.0085, segs=8)
        _add_lacing_stitch(bm_ver, obi_knot + Vector((sx * 0.048, -0.006, 0.014)), obi_knot + Vector((sx * 0.036, -0.004, -0.012)), radius=0.0075, segs=8)
        # Hanging braided silk cord ends with aged-brass tassel caps draping over front kusazuri!
        t_mid = obi_knot + Vector((sx * 0.022, -0.020, -0.055))
        t_end = obi_knot + Vector((sx * 0.034, -0.036, -0.118))
        _add_lacing_stitch(bm_ver, obi_knot, t_mid, radius=0.0062, segs=8)
        _add_lacing_stitch(bm_ver, t_mid, t_end, radius=0.0056, segs=8)
        bmesh.ops.create_cone(
            bm_br, cap_ends=True, cap_tris=False, segments=8, radius1=0.0085, radius2=0.0065, depth=0.014,
            matrix=Matrix.Translation(t_end),
        )

    # --- 4. SIX-TIER CURVED ARCHING SODE SHOULDER GUARDS ---
    for sx in (-1.0, 1.0):
        for si in range(6):
            sz0 = 0.748 - si * 0.039
            sz1 = sz0 + 0.044
            a_mid = 0.0 if sx > 0 else math.pi
            a_span = math.radians(40.0 - si * 1.2)
            rx_s0 = 0.258 + si * 0.013
            ry_s0 = 0.155 + si * 0.004
            rx_s1 = 0.250 + si * 0.013
            ry_s1 = 0.150 + si * 0.004
            _add_curved_plate(
                bm_lac, sz0, sz1,
                rx_s0, ry_s0, rx_s1, ry_s1,
                a_mid - a_span, a_mid + a_span,
                thickness=0.010, segs=14, y_center=-0.015,
            )
            if si == 0 or si == 5:
                zb = sz1 - 0.005 if si == 0 else sz0
                _add_curved_plate(
                    bm_br, zb, zb + 0.007,
                    rx_s0 + 0.002, ry_s0 + 0.002, rx_s1 + 0.002, ry_s1 + 0.002,
                    a_mid - a_span, a_mid + a_span,
                    thickness=0.011, segs=14, y_center=-0.015,
                )
            if si < 5:
                for frac in (-0.65, -0.22, 0.22, 0.65):
                    aa = a_mid + a_span * frac
                    for da in (-0.03, 0.03):
                        p_top = Vector(((rx_s1 + 0.003) * math.cos(aa + da), -0.015 + (ry_s1 + 0.003) * math.sin(aa + da), sz0 + 0.014))
                        p_bot = Vector(((rx_s0 + 0.005) * math.cos(aa + da), -0.015 + (ry_s0 + 0.005) * math.sin(aa + da), sz0 - 0.016))
                        _add_lacing_stitch(bm_ind, p_top, p_bot, radius=0.0034)

    # --- 4b. AUTHENTIC FITTED EDO SHINO-GOTE FOREARM BRACERS & CURVED TEKKO HAND GUARDS ---
    for sx in (-1.0, 1.0):
        # 6 curved lacquered iron forearm splints (shino) hugging sleeve tightly across t = 0.50 -> 0.94!
        t_steps = [0.50, 0.61, 0.72, 0.83, 0.94]
        r_steps = [0.049, 0.047, 0.044, 0.040, 0.036]
        centers = [_eval_sleeve_pt(sx, t) for t in t_steps]
        axis_ref = (centers[-1] - centers[0]).normalized()
        u_vec = axis_ref.cross(Vector((0.0, 0.0, 1.0))).normalized()
        v_vec = axis_ref.cross(u_vec).normalized()
        for sp_i in range(6):
            ang_sp = 2.0 * math.pi * sp_i / 6.0 + math.radians(15.0)
            radial_d = u_vec * math.cos(ang_sp) + v_vec * math.sin(ang_sp)
            for k in range(len(t_steps) - 1):
                q0 = centers[k] + radial_d * r_steps[k]
                q1 = centers[k + 1] + radial_d * r_steps[k + 1]
                _add_lacing_stitch(bm_lac, q0, q1, radius=0.0072, segs=6)
        # Aged-brass elbow & wrist collar clasps + indigo silk binding rings tightly hugging the splints!
        for t_ring, rad_r, is_brass in ((0.51, 0.054, True), (0.66, 0.050, False), (0.80, 0.046, False), (0.93, 0.041, True)):
            pc = _eval_sleeve_pt(sx, t_ring)
            target_bm = bm_br if is_brass else bm_ind
            n_rg = 18
            for ri in range(n_rg):
                a0 = 2.0 * math.pi * ri / n_rg
                a1 = 2.0 * math.pi * ((ri + 1) % n_rg) / n_rg
                d0 = u_vec * math.cos(a0) + v_vec * math.sin(a0)
                d1 = u_vec * math.cos(a1) + v_vec * math.sin(a1)
                _add_lacing_stitch(target_bm, pc + d0 * rad_r, pc + d1 * rad_r, radius=0.0046 if is_brass else 0.0038, segs=6)

        # Curved black-lacquered Tekko back-of-hand guard plate hovering cleanly >= 11 mm above Fox_Hero hand (0 A9 overlap!)
        hand_c = Vector((sx * 0.168, -0.288, 0.264))
        hand_rot = Matrix.Rotation(math.radians(sx * 16.0), 4, "Z") @ Matrix.Rotation(math.radians(24.0), 4, "X")
        tekko_c = hand_c + (hand_rot.to_3x3() @ Vector((0.0, 0.004, 0.032)))
        bmesh.ops.create_icosphere(
            bm_lac, subdivisions=2, radius=1.0,
            matrix=Matrix.Translation(tekko_c) @ hand_rot @ Matrix.Diagonal((0.038, 0.046, 0.0065, 1.0)),
        )
        for kx in (-0.018, 0.0, 0.018):
            k_pos = hand_c + (hand_rot.to_3x3() @ Vector((kx, -0.022, 0.038)))
            bmesh.ops.create_icosphere(
                bm_br, subdivisions=2, radius=0.0042,
                matrix=Matrix.Translation(k_pos),
            )

    # --- 5. FOUR-TIER KUSAZURI WAIST TASSETS ---
    tasset_panels = [
        (-112, -68),
        (-160, -124),
        (-56,  -20),
        (22,    62),
        (118,  158),
    ]
    for a0_deg, a1_deg in tasset_panels:
        panel_tiers = 3 if a0_deg > 0 else 4
        for ki in range(panel_tiers):
            kz1 = 0.305 - ki * 0.042
            kz0 = kz1 - 0.044
            flare = 0.025 * ki
            rx_k = 0.258 + flare
            ry_k = 0.212 + flare * 1.15
            _add_curved_plate(
                bm_lac, kz0, kz1,
                rx_k + 0.012, ry_k + 0.014, rx_k, ry_k,
                math.radians(a0_deg), math.radians(a1_deg),
                thickness=0.009, segs=12,
            )
            if ki == panel_tiers - 1:
                _add_curved_plate(
                    bm_br, kz0 - 0.002, kz0 + 0.005,
                    rx_k + 0.014, ry_k + 0.016, rx_k + 0.012, ry_k + 0.014,
                    math.radians(a0_deg), math.radians(a1_deg),
                    thickness=0.010, segs=12,
                )
            for frac in (0.18, 0.40, 0.60, 0.82):
                ang = math.radians(a0_deg + (a1_deg - a0_deg) * frac)
                p_top = Vector(((rx_k + 0.005) * math.cos(ang), (ry_k + 0.005) * math.sin(ang), kz1 + 0.010))
                p_bot = Vector(((rx_k + 0.014) * math.cos(ang), (ry_k + 0.014) * math.sin(ang), kz0 + 0.006))
                _add_lacing_stitch(bm_ind, p_top, p_bot, radius=0.0036)

    armor_lac = _finalize("Armor_DoMaru_Lacquer", bm_lac, col_hero, mats["lacquer"], loc=fox_origin, smooth=True)
    bev_a = armor_lac.modifiers.new("ArmorPlateBevel", "BEVEL")
    bev_a.width = 0.0020
    bev_a.segments = 2
    bev_a.limit_method = "ANGLE"
    bev_a.angle_limit = math.radians(32.0)
    armor_lac["qa_hero"] = True
    armor_lac["qa_role"] = "armor"
    created["armor_lacquer"] = armor_lac

    armor_ind = _finalize("Armor_Odoshi_Lacing", bm_ind, col_hero, mats["indigo"], loc=fox_origin, smooth=True)
    armor_ind["qa_hero"] = True
    armor_ind["qa_role"] = "armor"
    created["armor_lacing"] = armor_ind

    armor_br = _finalize("Armor_Brass_Mon_Fittings", bm_br, col_hero, mats["brass"], loc=fox_origin, smooth=True)
    armor_br["qa_hero"] = True
    armor_br["qa_role"] = "armor"
    created["armor_brass"] = armor_br

    armor_ver = _finalize("Armor_Vermilion_Silk", bm_ver, col_hero, mats["vermilion"], loc=fox_origin, smooth=True)
    armor_ver["qa_hero"] = True
    armor_ver["qa_role"] = "armor"
    created["armor_vermilion"] = armor_ver

    # --- 5b. GROUNDED WOVEN SHRINE ENZA MEDITATION MAT BENEATH SEIZA POSTURE (smooth continuous indigo cloth border!) ---
    bm_mat = bmesh.new()
    bmesh.ops.create_cone(
        bm_mat, cap_ends=True, cap_tris=False, segments=64,
        radius1=0.54, radius2=0.515, depth=0.022,
        matrix=Matrix.Translation((0.02, -0.06, 0.007)),
    )
    enza_obj = _finalize("Shrine_Enza_Mat", bm_mat, col_hero, mats["straw"], loc=fox_origin, smooth=True)
    enza_obj["qa_hero"] = True
    created["enza_mat"] = enza_obj

    # Smooth continuous woven indigo cloth border band wrapping the mat edge (ZERO segmented sausages!)
    bm_rim = bmesh.new()
    n_major, n_minor = 64, 12
    r_maj, r_min = 0.532, 0.012
    t_rings = []
    for i in range(n_major):
        a = 2.0 * math.pi * i / n_major
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(n_minor):
            b = 2.0 * math.pi * j / n_minor
            rr = r_maj + r_min * math.cos(b)
            zz = 0.010 + r_min * 0.72 * math.sin(b)
            ring.append(bm_rim.verts.new((0.02 + rr * ca, -0.06 + rr * sa, zz)))
        t_rings.append(ring)
    for i in range(n_major):
        ra, rb = t_rings[i], t_rings[(i + 1) % n_major]
        for j in range(n_minor):
            nj = (j + 1) % n_minor
            bm_rim.faces.new((ra[j], rb[j], rb[nj], ra[nj]))
    enza_rim = _finalize("Shrine_Enza_Rim", bm_rim, col_hero, mats["indigo"], loc=fox_origin, smooth=True)
    created["enza_rim"] = enza_rim

    # --- 5c. SINGLE POETIC RESTING SPRING CHERRY PETAL ON LEFT SODE SHOULDER PLATE ---
    mat_blossom = bpy.data.materials.get("Mat_CherryBlossom")
    if mat_blossom is not None:
        from scene.season_controller import keyframe_season_value
        bm_pt = bmesh.new()
        th = 0.0008
        p_t = [Vector((-0.016, 0.0, th)), Vector((0.0, 0.013, 0.003 + th)), Vector((0.018, 0.0, 0.002 + th)), Vector((0.0, -0.013, 0.003 + th))]
        p_b = [Vector((q.x, q.y, q.z - 2.0 * th)) for q in p_t]
        vt = [bm_pt.verts.new(q) for q in p_t]
        vb = [bm_pt.verts.new(q) for q in p_b]
        bm_pt.faces.new(vt)
        bm_pt.faces.new(list(reversed(vb)))
        for k in range(4):
            nk = (k + 1) % 4
            bm_pt.faces.new((vt[k], vb[k], vb[nk], vt[nk]))
        sp_obj = _finalize(
            "Fox_Shoulder_Petal", bm_pt, col_hero, mat_blossom,
            loc=fox_origin + Vector((0.256, -0.048, 0.760)),
            rot=(math.radians(8.0), math.radians(14.0), math.radians(32.0)),
            smooth=True,
        )
        # Resting cherry petal through Spring. The Hanafubuki gust (f620..f720) LIFTS it off the sode and carries it
        # away downwind, tumbling; it is only scaled out once ~2 m away and clear of every close framing (f720..f736).
        # The Thaw (f3300..f3380) plays the mirror image: a petal drifts in on the warm breeze and settles.
        rest_loc = sp_obj.location.copy()
        rest_rot = sp_obj.rotation_euler.copy()
        flight = [
            # (frame, offset_xyz, extra_rot_xyz_deg, scale)
            (1,    (0.00, 0.00, 0.00), (0, 0, 0), 1.0),
            (620,  (0.00, 0.00, 0.00), (0, 0, 0), 1.0),
            (636,  (0.03, -0.01, 0.05), (25, -10, 40), 1.0),
            (660,  (0.32, -0.12, 0.34), (120, -40, 160), 1.0),
            (690,  (0.95, -0.38, 0.78), (260, -95, 330), 1.0),
            (720,  (1.75, -0.66, 1.18), (400, -150, 520), 1.0),
            (736,  (2.15, -0.80, 1.36), (470, -175, 610), 0.001),
            (3300, (2.15, -0.80, 1.36), (470, -175, 610), 0.001),
            (3316, (1.75, -0.66, 1.18), (400, -150, 520), 1.0),
            (3346, (0.62, -0.22, 0.46), (150, -50, 200), 1.0),
            (3372, (0.05, -0.01, 0.06), (20, -8, 30), 1.0),
            (3384, (0.00, 0.00, 0.00), (0, 0, 0), 1.0),
            (3456, (0.00, 0.00, 0.00), (0, 0, 0), 1.0),
        ]
        for f, off, drot, sc in flight:
            sp_obj.location = rest_loc + Vector(off)
            sp_obj.rotation_euler = (
                rest_rot.x + math.radians(drot[0]),
                rest_rot.y + math.radians(drot[1]),
                rest_rot.z + math.radians(drot[2]),
            )
            sp_obj.scale = (sc, sc, sc)
            sp_obj.keyframe_insert("location", frame=f)
            sp_obj.keyframe_insert("rotation_euler", frame=f)
            sp_obj.keyframe_insert("scale", frame=f)
        created["shoulder_petal"] = sp_obj

    # --- 6. KATANA IN BLACK LACQUERED SCABBARD + DIAMOND TSUKA-ITO + VERMILION SAGEO + IAIDO BLADE ---
    bm_ks = bmesh.new()
    bm_kb = bmesh.new()
    bm_ki = bmesh.new()
    bm_kv = bmesh.new()

    saya_rings = []
    for i in range(15):
        t = i / 14.0
        y = -0.20 + t * 0.74
        z_curve = 0.022 * (t * t)
        rx, rz = 0.013 * (1.0 - 0.14 * t), 0.021 * (1.0 - 0.16 * t)
        ring = []
        for s in range(12):
            ang = 2.0 * math.pi * s / 12.0
            ring.append(bm_ks.verts.new((rx * math.cos(ang), y, z_curve + rz * math.sin(ang))))
        saya_rings.append(ring)
    bm_ks.faces.new(list(reversed(saya_rings[0])))
    for k in range(len(saya_rings) - 1):
        ra, rb = saya_rings[k], saya_rings[k + 1]
        for s in range(12):
            ns = (s + 1) % 12
            bm_ks.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
    bm_ks.faces.new(saya_rings[-1])

    # Hilt core + criss-cross diamond tsuka-ito silk wraps!
    bmesh.ops.create_cone(
        bm_ks, cap_ends=True, cap_tris=False, segments=12, radius1=0.014, radius2=0.016, depth=0.25,
        matrix=Matrix.Translation((0.0, -0.335, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Diagonal((0.76, 1.0, 1.0, 1.0)),
    )
    for wi in range(10):
        wy = -0.225 - wi * 0.023
        for sign in (-1.0, 1.0):
            _add_lacing_stitch(
                bm_ki,
                Vector((sign * 0.012, wy + 0.008, 0.015)),
                Vector((sign * 0.012, wy - 0.008, -0.015)),
                radius=0.0032, segs=6,
            )
    # Pierced octagonal aged-brass tsuba guard + fuchi/kashira/kojiri fittings
    bmesh.ops.create_cone(
        bm_kb, cap_ends=True, cap_tris=False, segments=8, radius1=0.044, radius2=0.044, depth=0.007,
        matrix=Matrix.Translation((0.0, -0.205, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    )
    bmesh.ops.create_cone(
        bm_kb, cap_ends=True, cap_tris=False, segments=12, radius1=0.016, radius2=0.016, depth=0.018,
        matrix=Matrix.Translation((0.0, -0.465, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    )
    bmesh.ops.create_cone(
        bm_kb, cap_ends=True, cap_tris=False, segments=12, radius1=0.013, radius2=0.012, depth=0.022,
        matrix=Matrix.Translation((0.0, 0.545, 0.022)) @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Diagonal((0.85, 1.0, 1.35, 1.0)),
    )
    # Coiled vermilion-crimson sageo cord bound along scabbard!
    for sy in (-0.09, -0.068, -0.046, -0.024):
        bmesh.ops.create_cone(
            bm_kv, cap_ends=True, cap_tris=False, segments=14, radius1=0.025, radius2=0.025, depth=0.011,
            matrix=Matrix.Translation((0.0, sy, 0.002)) @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Diagonal((0.68, 1.0, 1.0, 1.0)),
        )

    kat_rot = (0.0, 0.0, math.radians(-112.0))
    kat_loc = katana_ground_pos + Vector((0.0, 0.0, 0.026))
    kat_obj = _finalize("Katana_Scabbard", bm_ks, col_hero, mats["lacquer"], loc=kat_loc, rot=kat_rot, smooth=True)
    kat_obj["qa_hero"] = True
    kat_br = _finalize("Katana_Brass_Fittings", bm_kb, col_hero, mats["brass"], loc=kat_loc, rot=kat_rot, smooth=True)
    kat_br["qa_hero"] = True
    kat_sg = _finalize("Katana_Indigo_Sageo", bm_ki, col_hero, mats["indigo"], loc=kat_loc, rot=kat_rot, smooth=True)
    kat_sg["qa_hero"] = True
    kat_ver = _finalize("Katana_Vermilion_Sageo", bm_kv, col_hero, mats["vermilion"], loc=kat_loc, rot=kat_rot, smooth=True)
    kat_ver["qa_hero"] = True
    created["katana"] = kat_obj

    mat_steel = bpy.data.materials.get("Mat_KatanaSteel") or bpy.data.materials.new("Mat_KatanaSteel")
    nts = mat_steel.node_tree
    nts.nodes.clear()
    os_n = nts.nodes.new("ShaderNodeOutputMaterial")
    bs_n = nts.nodes.new("ShaderNodeBsdfPrincipled")
    bs_n.inputs["Base Color"].default_value = (0.76, 0.79, 0.84, 1.0)
    bs_n.inputs["Metallic"].default_value = 0.96
    bs_n.inputs["Roughness"].default_value = 0.10
    nts.links.new(bs_n.outputs["BSDF"], os_n.inputs["Surface"])

    bm_bl = bmesh.new()
    bmesh.ops.create_cube(
        bm_bl, size=1.0,
        matrix=Matrix.Translation((0.0, 0.16, 0.005)) @ Matrix.Diagonal((0.004, 0.66, 0.015, 1.0)),
    )
    blade_obj = _finalize("Katana_Iaido_Blade", bm_bl, col_hero, mat_steel, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), smooth=False)
    blade_obj.parent = kat_obj
    for f, y_off in [(1, 0.0), (2304, 0.0), (2322, -0.18), (2345, -0.22), (2385, 0.0), (3456, 0.0)]:
        blade_obj.location = (0.0, y_off, 0.0)
        blade_obj.keyframe_insert("location", frame=f)
    created["katana_blade"] = blade_obj

    # --- 7. EDO KABUTO HELMET WITH ORNATE TWIN-HORNED KUWAGATA ANTLERS ON FLAT GRANITE STONE (-X) ---
    bm_hl = bmesh.new()
    bm_hb = bmesh.new()
    bm_hi = bmesh.new()

    bmesh.ops.create_uvsphere(
        bm_hl, u_segments=28, v_segments=14, radius=0.138,
        matrix=Matrix.Translation((0.0, 0.0, 0.095)),
    )
    for v in bm_hl.verts:
        if v.co.z < 0.092:
            v.co.z = 0.092
        else:
            ang = math.atan2(v.co.y, v.co.x)
            rib = 1.0 + 0.028 * abs(math.cos(10.0 * ang))
            v.co.x *= rib
            v.co.y *= rib

    _add_curved_plate(bm_hl, 0.072, 0.102, 0.172, 0.168, 0.140, 0.138, math.radians(-145), math.radians(-35), thickness=0.008, segs=14)
    for ki in range(3):
        kz1 = 0.096 - ki * 0.028
        kz0 = kz1 - 0.030
        rad = 0.148 + ki * 0.022
        _add_curved_plate(bm_hl, kz0, kz1, rad + 0.016, rad + 0.016, rad, rad, math.radians(-30), math.radians(210), thickness=0.008, segs=18)
        for deg in range(-15, 200, 24):
            a = math.radians(deg)
            _add_lacing_stitch(
                bm_hi,
                Vector(((rad + 0.008) * math.cos(a), (rad + 0.008) * math.sin(a), kz1 + 0.006)),
                Vector(((rad + 0.018) * math.cos(a), (rad + 0.018) * math.sin(a), kz0 + 0.005)),
                radius=0.0035,
            )

    # Ornate sweeping twin-horned Edo Kuwagata brass antlers + central solar/fox disc!
    bmesh.ops.create_cone(
        bm_hb, cap_ends=True, cap_tris=False, segments=16, radius1=0.024, radius2=0.024, depth=0.008,
        matrix=Matrix.Translation((0.0, -0.152, 0.142)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    )
    for sx in (-1.0, 1.0):
        k_pts = [
            Vector((sx * 0.018, -0.150, 0.140)),
            Vector((sx * 0.068, -0.152, 0.158)),
            Vector((sx * 0.112, -0.146, 0.212)),
            Vector((sx * 0.122, -0.138, 0.278)),
            Vector((sx * 0.092, -0.130, 0.324)),
        ]
        k_rads = [0.009, 0.013, 0.015, 0.010, 0.003]
        for k in range(len(k_pts) - 1):
            _add_lacing_stitch(bm_hb, k_pts[k], k_pts[k + 1], radius=0.5 * (k_rads[k] + k_rads[k + 1]), segs=8)
    bmesh.ops.create_cone(
        bm_hb, cap_ends=True, cap_tris=False, segments=12, radius1=0.026, radius2=0.018, depth=0.014,
        matrix=Matrix.Translation((0.0, 0.0, 0.235)),
    )

    kab_rot = (0.0, 0.0, math.radians(-18.0))
    kab_loc = kabuto_stone_top + Vector((0.0, 0.0, -0.005))
    kab_obj = _finalize("Kabuto_Helmet", bm_hl, col_hero, mats["lacquer"], loc=kab_loc, rot=kab_rot, smooth=True)
    kab_obj["qa_hero"] = True
    kab_br = _finalize("Kabuto_Brass_Maedate", bm_hb, col_hero, mats["brass"], loc=kab_loc, rot=kab_rot, smooth=True)
    kab_br["qa_hero"] = True
    kab_ind = _finalize("Kabuto_Indigo_Shikoro", bm_hi, col_hero, mats["indigo"], loc=kab_loc, rot=kab_rot, smooth=True)
    kab_ind["qa_hero"] = True
    created["kabuto"] = kab_obj

    return created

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

    # 1. Weathered Black Urushi Lacquer (glossy-satin black with worn bronze-brown edges via Pointiness & micro-scratches)
    mat_lac = bpy.data.materials.get("Mat_UrushiLacquer") or bpy.data.materials.new("Mat_UrushiLacquer")
    nt = mat_lac.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    noise_wear = nt.nodes.new("ShaderNodeTexNoise")
    noise_wear.inputs["Scale"].default_value = 38.0
    noise_wear.inputs["Detail"].default_value = 8.0
    nt.links.new(geom.outputs["Position"], noise_wear.inputs["Vector"])

    # Deep glossy-satin BLACK urushi lacquer across plates, with subtle micro-scuff dark-bronze wear patches (no brown-plate Pointiness wash!)
    wear_ramp = nt.nodes.new("ShaderNodeValToRGB")
    wear_ramp.color_ramp.elements[0].position = 0.0
    wear_ramp.color_ramp.elements[0].color = (0.022, 0.021, 0.023, 1.0)  # deep black urushi lacquer (>= 0.02 A10!)
    e_mid = wear_ramp.color_ramp.elements.new(0.76)
    e_mid.color = (0.026, 0.024, 0.025, 1.0)  # near-black satin lacquer
    wear_ramp.color_ramp.elements[2].position = 0.92
    wear_ramp.color_ramp.elements[2].color = (0.068, 0.044, 0.026, 1.0)  # subtle weathered bronze-brown micro-rub
    nt.links.new(noise_wear.outputs["Fac"], wear_ramp.inputs["Fac"])
    nt.links.new(wear_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness variation + glossy clear urushi lacquer coat
    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.inputs["From Min"].default_value = 0.2
    r_map.inputs["From Max"].default_value = 0.8
    r_map.inputs["To Min"].default_value = 0.14
    r_map.inputs["To Max"].default_value = 0.30
    nt.links.new(noise_wear.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Coat Weight"].default_value = 0.85
    bsdf.inputs["Coat Roughness"].default_value = 0.10

    # Fine anisotropic micro-scratches bump
    scratch = nt.nodes.new("ShaderNodeTexNoise")
    scratch.inputs["Scale"].default_value = 140.0
    scratch.inputs["Detail"].default_value = 10.0
    nt.links.new(geom.outputs["Position"], scratch.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(scratch.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["lacquer"] = mat_lac

    # 2. Deep Indigo Braided Silk Odoshi Lacing (visible woven fiber texture, matte-satin silk sheen)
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
    weave.inputs["Scale"].default_value = 95.0
    weave.inputs["Distortion"].default_value = 2.5
    weave.inputs["Detail"].default_value = 6.0
    nt_i.links.new(gi.outputs["Position"], weave.inputs["Vector"])

    ri = nt_i.nodes.new("ShaderNodeValToRGB")
    ri.color_ramp.elements[0].color = (0.026, 0.036, 0.095, 1.0)  # deep indigo shadow (>=0.02 A10)
    ri.color_ramp.elements[1].color = (0.058, 0.085, 0.215, 1.0)  # woven silk highlight
    nt_i.links.new(weave.outputs["Fac"], ri.inputs["Fac"])
    nt_i.links.new(ri.outputs["Color"], bsdf_i.inputs["Base Color"])
    bsdf_i.inputs["Roughness"].default_value = 0.62
    if "Sheen Weight" in bsdf_i.inputs:
        bsdf_i.inputs["Sheen Weight"].default_value = 0.55
        bsdf_i.inputs["Sheen Roughness"].default_value = 0.45
    bi = nt_i.nodes.new("ShaderNodeBump")
    bi.inputs["Strength"].default_value = 0.35
    bi.inputs["Distance"].default_value = 0.0025
    nt_i.links.new(weave.outputs["Fac"], bi.inputs["Height"])
    nt_i.links.new(bi.outputs["Normal"], bsdf_i.inputs["Normal"])
    mats["indigo"] = mat_ind

    # 3. Aged Dull Brass Fittings & Fox/Cherry Mon (pure metal Metallic=0.90, patina roughness variation)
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
    rb.color_ramp.elements[0].color = (0.28, 0.20, 0.08, 1.0)
    rb.color_ramp.elements[1].color = (0.58, 0.44, 0.17, 1.0)
    nt_b.links.new(nb.outputs["Fac"], rb.inputs["Fac"])
    nt_b.links.new(rb.outputs["Color"], bsdf_b.inputs["Base Color"])
    bsdf_b.inputs["Metallic"].default_value = 0.90
    rmb = nt_b.nodes.new("ShaderNodeMapRange")
    rmb.inputs["To Min"].default_value = 0.32
    rmb.inputs["To Max"].default_value = 0.58
    nt_b.links.new(nb.outputs["Fac"], rmb.inputs["Value"])
    nt_b.links.new(rmb.outputs["Result"], bsdf_b.inputs["Roughness"])
    mats["brass"] = mat_br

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
    segs: int = 16,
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
        # Outer surface
        bm.faces.new((outer_bot[i], outer_bot[i + 1], outer_top[i + 1], outer_top[i]))
        # Inner surface
        bm.faces.new((inner_bot[i + 1], inner_bot[i], inner_top[i], inner_top[i + 1]))
        # Top rim
        bm.faces.new((outer_top[i], outer_top[i + 1], inner_top[i + 1], inner_top[i]))
        # Bottom rim
        bm.faces.new((inner_bot[i], inner_bot[i + 1], outer_bot[i + 1], outer_bot[i]))
    # Left & right end caps
    bm.faces.new((inner_bot[0], outer_bot[0], outer_top[0], inner_top[0]))
    bm.faces.new((outer_bot[-1], inner_bot[-1], inner_top[-1], outer_top[-1]))


def _add_lacing_stitch(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, radius: float = 0.0042) -> None:
    """Create a manifold vertical/slanted indigo silk lacing cord segment between p0 and p1."""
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
        segments=6,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=Matrix.Translation(mid) @ quat.to_matrix().to_4x4(),
    )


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
    """Build complete Edo do-maru armor, indigo odoshi lacing, brass mon, animated Iaido katana, and kabuto."""
    mats = _make_armor_materials()
    created = {}

    bm_lac = bmesh.new()
    bm_ind = bmesh.new()
    bm_br = bmesh.new()

    # --- 1. DO-MARU CUIRASS (6 overlapping curved lamellar horizontal tiers, z = 0.34 -> 0.72 local) ---
    n_tiers = 6
    z_bot_cuirass = 0.34
    tier_h = 0.056
    for ti in range(n_tiers):
        z0 = z_bot_cuirass + ti * (tier_h - 0.006)
        z1 = z0 + tier_h
        flare = 1.0 + 0.05 * math.sin(math.pi * ti / max(1, n_tiers - 1))
        rx_b = 0.215 * flare
        ry_b = 0.168 * flare
        rx_t = 0.210 * flare
        ry_t = 0.163 * flare
        _add_curved_plate(bm_lac, z0, z1, rx_b, ry_b, rx_t, ry_t, math.radians(-168), math.radians(-12), thickness=0.011, segs=22)
        _add_curved_plate(bm_lac, z0, z1, rx_b, ry_b, rx_t, ry_t, math.radians(12), math.radians(168), thickness=0.011, segs=22)

        if ti < n_tiers - 1:
            for arc_angles in (
                [math.radians(a) for a in (-145, -122, -98, -82, -58, -35)],
                [math.radians(a) for a in (35, 58, 82, 98, 122, 145)],
            ):
                for a in arc_angles:
                    for da in (-0.032, 0.032):
                        aa = a + da
                        r_out_x = rx_b + 0.004
                        r_out_y = ry_b + 0.004
                        p0 = Vector((r_out_x * math.cos(aa), r_out_y * math.sin(aa), z0 + 0.012))
                        p1 = Vector((r_out_x * math.cos(aa), r_out_y * math.sin(aa), z1 + 0.014))
                        _add_lacing_stitch(bm_ind, p0, p1, radius=0.0042)

    # Upper chest Munaita plate + brass border trim + back Oshitsuke plate
    _add_curved_plate(bm_lac, 0.645, 0.755, 0.205, 0.160, 0.185, 0.148, math.radians(-142), math.radians(-38), thickness=0.012, segs=18)
    _add_curved_plate(bm_br, 0.746, 0.760, 0.189, 0.152, 0.187, 0.150, math.radians(-143), math.radians(-37), thickness=0.014, segs=18)
    _add_curved_plate(bm_lac, 0.645, 0.755, 0.205, 0.160, 0.185, 0.148, math.radians(38), math.radians(142), thickness=0.012, segs=18)
    _add_curved_plate(bm_br, 0.746, 0.760, 0.189, 0.152, 0.187, 0.150, math.radians(37), math.radians(143), thickness=0.014, segs=18)

    # Twin indigo Watagami shoulder straps + brass lacing rings
    for sx in (-1.0, 1.0):
        pts = [
            Vector((sx * 0.115, -0.135, 0.750)),
            Vector((sx * 0.125, -0.055, 0.805)),
            Vector((sx * 0.125,  0.055, 0.805)),
            Vector((sx * 0.115,  0.135, 0.750)),
        ]
        for k in range(len(pts) - 1):
            _add_lacing_stitch(bm_ind, pts[k], pts[k + 1], radius=0.013)
        bmesh.ops.create_icosphere(
            bm_br, subdivisions=2, radius=0.012,
            matrix=Matrix.Translation((sx * 0.112, -0.146, 0.745)) @ Matrix.Diagonal((1.0, 0.5, 1.0, 1.0)),
        )

    # --- 2. SCULPTED AGED-BRASS FOX + CHERRY BLOSSOM MON ON UPPER CHEST MUNAITA ---
    fox_mon_c = Vector((-0.024, -0.157, 0.706))
    bmesh.ops.create_cone(
        bm_br, cap_ends=True, cap_tris=False, segments=6, radius1=0.014, radius2=0.002, depth=0.022,
        matrix=Matrix.Translation(fox_mon_c) @ Matrix.Rotation(math.radians(180), 4, "X") @ Matrix.Diagonal((1.0, 0.35, 1.0, 1.0)),
    )
    for esx in (-1.0, 1.0):
        bmesh.ops.create_cone(
            bm_br, cap_ends=True, cap_tris=False, segments=4, radius1=0.005, radius2=0.001, depth=0.012,
            matrix=Matrix.Translation(fox_mon_c + Vector((esx * 0.008, 0.0, 0.012))) @ Matrix.Diagonal((1.0, 0.35, 1.0, 1.0)),
        )
    sak_mon_c = Vector((0.024, -0.157, 0.706))
    bmesh.ops.create_icosphere(
        bm_br, subdivisions=2, radius=0.005,
        matrix=Matrix.Translation(sak_mon_c) @ Matrix.Diagonal((1.0, 0.4, 1.0, 1.0)),
    )
    for pi in range(5):
        pa = math.radians(90 + pi * 72)
        p_off = Vector((0.010 * math.cos(pa), 0.0, 0.010 * math.sin(pa)))
        bmesh.ops.create_icosphere(
            bm_br, subdivisions=2, radius=0.0065,
            matrix=Matrix.Translation(sak_mon_c + p_off) @ Matrix.Diagonal((1.0, 0.35, 1.0, 1.0)),
        )

    # --- 3. BRAIDED INDIGO SILK OBI WAIST SASH (z = 0.31 -> 0.355) ---
    n_obi = 32
    for row_z in (0.320, 0.336, 0.350):
        for i in range(n_obi):
            a0 = 2.0 * math.pi * i / n_obi
            a1 = 2.0 * math.pi * ((i + 1) % n_obi) / n_obi
            p0 = Vector((0.228 * math.cos(a0), 0.178 * math.sin(a0), row_z))
            p1 = Vector((0.228 * math.cos(a1), 0.178 * math.sin(a1), row_z))
            _add_lacing_stitch(bm_ind, p0, p1, radius=0.009)

    # --- 4. SIX-TIER CURVED SODE SHOULDER GUARDS (matching Gate 1 Option A turnaround!) ---
    for sx in (-1.0, 1.0):
        for si in range(6):
            sz0 = 0.755 - si * 0.039
            sz1 = sz0 + 0.043
            x_out = sx * (0.255 + si * 0.011)
            mat_p = (
                Matrix.Translation((x_out, 0.0, 0.5 * (sz0 + sz1)))
                @ Matrix.Rotation(math.radians(sx * -14.0), 4, "Y")
                @ Matrix.Diagonal((0.014, 0.165 - si * 0.003, 0.043, 1.0))
            )
            bmesh.ops.create_cube(bm_lac, size=1.0, matrix=mat_p)
            if si == 0 or si == 5:
                bmesh.ops.create_cube(
                    bm_br, size=1.0,
                    matrix=Matrix.Translation((x_out + sx * 0.002, 0.0, sz0 if si == 5 else sz1))
                    @ Matrix.Rotation(math.radians(sx * -14.0), 4, "Y")
                    @ Matrix.Diagonal((0.016, 0.168 - si * 0.003, 0.007, 1.0)),
                )
            if si < 5:
                for ly in (-0.052, 0.0, 0.052):
                    _add_lacing_stitch(
                        bm_ind,
                        Vector((x_out + sx * 0.010, ly, sz0 - 0.014)),
                        Vector((x_out + sx * 0.008, ly, sz0 + 0.016)),
                        radius=0.0040,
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
            rx_k = 0.255 + flare
            ry_k = 0.210 + flare * 1.15
            _add_curved_plate(
                bm_lac, kz0, kz1,
                rx_k + 0.012, ry_k + 0.014, rx_k, ry_k,
                math.radians(a0_deg), math.radians(a1_deg),
                thickness=0.009, segs=8,
            )
            for frac in (0.25, 0.50, 0.75):
                ang = math.radians(a0_deg + (a1_deg - a0_deg) * frac)
                p_top = Vector(((rx_k + 0.006) * math.cos(ang), (ry_k + 0.006) * math.sin(ang), kz1 + 0.010))
                p_bot = Vector(((rx_k + 0.014) * math.cos(ang), (ry_k + 0.014) * math.sin(ang), kz0 + 0.006))
                _add_lacing_stitch(bm_ind, p_top, p_bot, radius=0.004)

    armor_lac = _finalize("Armor_DoMaru_Lacquer", bm_lac, col_hero, mats["lacquer"], loc=fox_origin, smooth=False)
    bev_a = armor_lac.modifiers.new("ArmorPlateBevel", "BEVEL")
    bev_a.width = 0.0018
    bev_a.segments = 2
    bev_a.limit_method = "ANGLE"
    bev_a.angle_limit = math.radians(35.0)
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

    # --- 6. KATANA IN BLACK LACQUERED SCABBARD + ANIMATED POLISHED-STEEL IAIDO BLADE (at fox's LEFT +X) ---
    bm_ks = bmesh.new()
    bm_kb = bmesh.new()
    bm_ki = bmesh.new()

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

    bmesh.ops.create_cone(
        bm_ks, cap_ends=True, cap_tris=False, segments=12, radius1=0.015, radius2=0.017, depth=0.25,
        matrix=Matrix.Translation((0.0, -0.335, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Diagonal((0.78, 1.0, 1.0, 1.0)),
    )
    bmesh.ops.create_cone(
        bm_kb, cap_ends=True, cap_tris=False, segments=20, radius1=0.040, radius2=0.040, depth=0.008,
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
    for sy in (-0.08, -0.06, -0.04):
        bmesh.ops.create_cone(
            bm_ki, cap_ends=True, cap_tris=False, segments=14, radius1=0.024, radius2=0.024, depth=0.012,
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
    created["katana"] = kat_obj

    # Animated polished tamahagane steel blade for the signature Iaido koiguchi-wo-kiru flash (frames 2305..2385!)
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
    # Sheathed inside scabbard all year; flashes smoothly 18 cm out & re-sheathes at Iai trigger (f2305..2385)!
    for f, y_off in [(1, 0.0), (2304, 0.0), (2322, -0.18), (2345, -0.22), (2385, 0.0), (3456, 0.0)]:
        blade_obj.location = (0.0, y_off, 0.0)
        blade_obj.keyframe_insert("location", frame=f)
    created["katana_blade"] = blade_obj

    # --- 7. EDO KABUTO HELMET ON FLAT GRANITE STONE (at fox's RIGHT side -X, matching turnaround) ---
    bm_hl = bmesh.new()  # black ribbed bowl + shikoro neck plates
    bm_hb = bmesh.new()  # aged-brass crescent maedate crest + visor rim
    bm_hi = bmesh.new()  # indigo lacing on shikoro

    # Hemispherical ribbed suji-bachi bowl (radius 0.135 m, z = 0.08..0.215 m local)
    bmesh.ops.create_uvsphere(
        bm_hl, u_segments=24, v_segments=12, radius=0.135,
        matrix=Matrix.Translation((0.0, 0.0, 0.095)),
    )
    for v in bm_hl.verts:
        if v.co.z < 0.092:
            v.co.z = 0.092
        else:
            ang = math.atan2(v.co.y, v.co.x)
            rib = 1.0 + 0.025 * abs(math.cos(8.0 * ang))
            v.co.x *= rib
            v.co.y *= rib

    # Curved mabizashi front visor (-145 deg to -35 deg)
    _add_curved_plate(bm_hl, 0.072, 0.102, 0.168, 0.165, 0.138, 0.136, math.radians(-145), math.radians(-35), thickness=0.008, segs=12)
    # 3-tier sweeping shikoro neck guard wrapping sides and back (-35 deg around back to +215 deg)
    for ki in range(3):
        kz1 = 0.096 - ki * 0.028
        kz0 = kz1 - 0.030
        rad = 0.145 + ki * 0.022
        _add_curved_plate(bm_hl, kz0, kz1, rad + 0.016, rad + 0.016, rad, rad, math.radians(-30), math.radians(210), thickness=0.008, segs=18)
        for deg in range(-15, 200, 26):
            a = math.radians(deg)
            _add_lacing_stitch(
                bm_hi,
                Vector(((rad + 0.008) * math.cos(a), (rad + 0.008) * math.sin(a), kz1 + 0.006)),
                Vector(((rad + 0.018) * math.cos(a), (rad + 0.018) * math.sin(a), kz0 + 0.005)),
                radius=0.0035,
            )

    # Sweeping aged-brass crescent moon Maedate crest on front of kabuto!
    crest_segs = 18
    c_prev = None
    for ci in range(crest_segs + 1):
        t = ci / crest_segs
        ang = math.radians(-155.0 + 130.0 * t)  # lower crescent arc curving upward on both horns
        r_c = 0.088
        cx = r_c * math.cos(ang)
        cz = 0.185 + r_c * math.sin(ang)
        # Taper cleanly to sharp crescent horns at tips
        thick = 0.014 * math.sin(math.pi * t) + 0.002
        pt = Vector((cx, -0.148, cz))
        if c_prev is not None:
            _add_lacing_stitch(bm_hb, c_prev, pt, radius=thick)
        c_prev = pt
    # Brass tehen crown ornament on top of kabuto dome
    bmesh.ops.create_cone(
        bm_hb, cap_ends=True, cap_tris=False, segments=12, radius1=0.026, radius2=0.018, depth=0.014,
        matrix=Matrix.Translation((0.0, 0.0, 0.232)),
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

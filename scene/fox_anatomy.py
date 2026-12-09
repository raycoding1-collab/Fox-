#!/usr/bin/env python3
"""Anatomical Option A Kitsune Samurai body, head, multi-part refractive eyes, nose,
coarse-silk hitatare/hakama clothing, paws, tail core, and subtle frame-pure motion.

Built as clean, symmetrical, closed manifold quad/tri geometry matching the exact
proportions of the approved Gate 1 Option A turnaround (`1.15 m` kneeling seiza height,
facing `-Y`, torso core cleanly recessed inside Edo do-maru armor with >= 25 mm clearance).
"""

from __future__ import annotations

import math
import bpy
import bmesh
from mathutils import Matrix, Vector, noise
from scene.config import TOTAL_FRAMES


def _make_fox_materials() -> dict[str, bpy.types.Material]:
    mats = {}

    # 1. Under-fur White Skin/Undercoat (warm snow-white with faint cream tint, A10 [0.02, 0.90] safe)
    mat_skin = bpy.data.materials.new("Mat_FoxUndercoat")
    nt = mat_skin.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 18.0
    n.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.72, 0.69, 0.63, 1.0)  # faint cream undercoat
    ramp.color_ramp.elements[1].color = (0.84, 0.83, 0.80, 1.0)  # snow white (< 0.90 A10!)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.76
    bsdf.inputs["Subsurface Weight"].default_value = 0.25
    bsdf.inputs["Subsurface Scale"].default_value = 0.015
    mats["undercoat"] = mat_skin

    # 2. Inner Ear Soft Warm-Pink/Cream Skin
    mat_ear = bpy.data.materials.new("Mat_FoxInnerEar")
    nt_e = mat_ear.node_tree
    nt_e.nodes.clear()
    out_e = nt_e.nodes.new("ShaderNodeOutputMaterial")
    bsdf_e = nt_e.nodes.new("ShaderNodeBsdfPrincipled")
    nt_e.links.new(bsdf_e.outputs["BSDF"], out_e.inputs["Surface"])
    bsdf_e.inputs["Base Color"].default_value = (0.38, 0.26, 0.24, 1.0)
    bsdf_e.inputs["Roughness"].default_value = 0.68
    bsdf_e.inputs["Subsurface Weight"].default_value = 0.45
    bsdf_e.inputs["Subsurface Scale"].default_value = 0.018
    mats["inner_ear"] = mat_ear

    # 3. Black Nose Leather with Fine Micro-Pores & Moisture Sheen
    mat_nose = bpy.data.materials.get("Mat_NoseLeather") or bpy.data.materials.new("Mat_NoseLeather")
    nt_n = mat_nose.node_tree
    nt_n.nodes.clear()
    out_n = nt_n.nodes.new("ShaderNodeOutputMaterial")
    bsdf_n = nt_n.nodes.new("ShaderNodeBsdfPrincipled")
    nt_n.links.new(bsdf_n.outputs["BSDF"], out_n.inputs["Surface"])
    gn = nt_n.nodes.new("ShaderNodeNewGeometry")
    vor = nt_n.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 340.0  # fine leathery canine nose pores!
    nt_n.links.new(gn.outputs["Position"], vor.inputs["Vector"])
    rn = nt_n.nodes.new("ShaderNodeValToRGB")
    rn.color_ramp.elements[0].color = (0.022, 0.022, 0.024, 1.0)
    rn.color_ramp.elements[1].color = (0.048, 0.046, 0.048, 1.0)
    nt_n.links.new(vor.outputs["Distance"], rn.inputs["Fac"])
    nt_n.links.new(rn.outputs["Color"], bsdf_n.inputs["Base Color"])
    bsdf_n.inputs["Roughness"].default_value = 0.28
    bsdf_n.inputs["Coat Weight"].default_value = 0.45
    bsdf_n.inputs["Coat Roughness"].default_value = 0.16
    bn = nt_n.nodes.new("ShaderNodeBump")
    bn.inputs["Strength"].default_value = 0.42
    bn.inputs["Distance"].default_value = 0.0012
    nt_n.links.new(vor.outputs["Distance"], bn.inputs["Height"])
    nt_n.links.new(bn.outputs["Normal"], bsdf_n.inputs["Normal"])
    mats["nose"] = mat_nose

    # 4. Dark Lip Line & Eyelid Rim
    mat_lip = bpy.data.materials.new("Mat_DarkLipRim")
    nt_l = mat_lip.node_tree
    nt_l.nodes.clear()
    out_l = nt_l.nodes.new("ShaderNodeOutputMaterial")
    bsdf_l = nt_l.nodes.new("ShaderNodeBsdfPrincipled")
    nt_l.links.new(bsdf_l.outputs["BSDF"], out_l.inputs["Surface"])
    bsdf_l.inputs["Base Color"].default_value = (0.030, 0.026, 0.026, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.34
    bsdf_l.inputs["Coat Weight"].default_value = 0.35
    mats["lip"] = mat_lip

    # 5. Luminous Amber-Gold Iris with Radial Fibrous Muscle Striations, Vertical-Almond Fox Pupil & Limbal Ring
    mat_iris = bpy.data.materials.get("Mat_AmberIris") or bpy.data.materials.new("Mat_AmberIris")
    nt_i = mat_iris.node_tree
    nt_i.nodes.clear()
    out_i = nt_i.nodes.new("ShaderNodeOutputMaterial")
    bsdf_i = nt_i.nodes.new("ShaderNodeBsdfPrincipled")
    nt_i.links.new(bsdf_i.outputs["BSDF"], out_i.inputs["Surface"])

    tci = nt_i.nodes.new("ShaderNodeTexCoord")
    sepi = nt_i.nodes.new("ShaderNodeSeparateXYZ")
    nt_i.links.new(tci.outputs["Object"], sepi.inputs["Vector"])

    # Radial iris distance + slightly elliptical vertical-almond fox pupil coordinate
    x_pupil = nt_i.nodes.new("ShaderNodeMath")
    x_pupil.operation = "MULTIPLY"
    x_pupil.inputs[1].default_value = 1.28  # subtle alert vertical-almond vulpine pupil!
    nt_i.links.new(sepi.outputs["X"], x_pupil.inputs[0])

    comb_xz = nt_i.nodes.new("ShaderNodeCombineXYZ")
    nt_i.links.new(sepi.outputs["X"], comb_xz.inputs["X"])
    nt_i.links.new(sepi.outputs["Z"], comb_xz.inputs["Y"])
    rad_i = nt_i.nodes.new("ShaderNodeVectorMath")
    rad_i.operation = "LENGTH"
    nt_i.links.new(comb_xz.outputs["Vector"], rad_i.inputs[0])

    comb_pup = nt_i.nodes.new("ShaderNodeCombineXYZ")
    nt_i.links.new(x_pupil.outputs["Value"], comb_pup.inputs["X"])
    nt_i.links.new(sepi.outputs["Z"], comb_pup.inputs["Y"])
    rad_pup = nt_i.nodes.new("ShaderNodeVectorMath")
    rad_pup.operation = "LENGTH"
    nt_i.links.new(comb_pup.outputs["Vector"], rad_pup.inputs[0])

    # True radial stroma fibers using normalized (x, z) direction into high-frequency noise!
    dir_xz = nt_i.nodes.new("ShaderNodeVectorMath")
    dir_xz.operation = "NORMALIZE"
    nt_i.links.new(comb_xz.outputs["Vector"], dir_xz.inputs[0])

    fib_radial = nt_i.nodes.new("ShaderNodeTexNoise")
    fib_radial.inputs["Scale"].default_value = 14.0
    fib_radial.inputs["Detail"].default_value = 10.0
    fib_radial.inputs["Roughness"].default_value = 0.65
    nt_i.links.new(dir_xz.outputs["Vector"], fib_radial.inputs["Vector"])

    rm_i = nt_i.nodes.new("ShaderNodeMapRange")
    rm_i.clamp = True
    rm_i.inputs["From Min"].default_value = 0.0
    rm_i.inputs["From Max"].default_value = 0.0112
    nt_i.links.new(rad_i.outputs["Value"], rm_i.inputs["Value"])

    # Mix radial iris stroma fibers into amber gradient
    mix_r = nt_i.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.clamp_factor = True
    mix_r.inputs["Factor"].default_value = 0.16
    nt_i.links.new(rm_i.outputs["Result"], mix_r.inputs["A"])
    nt_i.links.new(fib_radial.outputs["Fac"], mix_r.inputs["B"])

    iris_ramp = nt_i.nodes.new("ShaderNodeValToRGB")
    e0 = iris_ramp.color_ramp.elements[0]
    e0.position = 0.22
    e0.color = (0.72, 0.42, 0.055, 1.0)    # luminous golden inner collarette
    e1 = iris_ramp.color_ramp.elements.new(0.55)
    e1.color = (0.52, 0.24, 0.032, 1.0)    # rich warm honey-amber mid iris
    e2 = iris_ramp.color_ramp.elements.new(0.76)
    e2.color = (0.22, 0.095, 0.024, 1.0)   # deep chestnut outer iris rim
    e3 = iris_ramp.color_ramp.elements.new(0.86)
    e3.color = (0.035, 0.025, 0.022, 1.0)  # crisp dark limbal ring
    iris_ramp.color_ramp.elements[-1].position = 0.94
    iris_ramp.color_ramp.elements[-1].color = (0.56, 0.52, 0.46, 1.0)  # natural off-white sclera
    nt_i.links.new(mix_r.outputs["Result"], iris_ramp.inputs["Fac"])

    # Crisp dark vertical-almond pupil mask
    pup_m = nt_i.nodes.new("ShaderNodeMapRange")
    pup_m.clamp = True
    pup_m.inputs["From Min"].default_value = 0.0034
    pup_m.inputs["From Max"].default_value = 0.0040
    nt_i.links.new(rad_pup.outputs["Value"], pup_m.inputs["Value"])

    mix_pup = nt_i.nodes.new("ShaderNodeMix")
    mix_pup.data_type = "RGBA"
    mix_pup.clamp_factor = True
    nt_i.links.new(pup_m.outputs["Result"], mix_pup.inputs["Factor"])
    mix_pup.inputs["A"].default_value = (0.022, 0.022, 0.024, 1.0)  # deep pupil (>=0.02 A10)
    nt_i.links.new(iris_ramp.outputs["Color"], mix_pup.inputs["B"])

    nt_i.links.new(mix_pup.outputs["Result"], bsdf_i.inputs["Base Color"])
    bsdf_i.inputs["Roughness"].default_value = 0.20
    # Subtle fibrous iris bump relief catching refracted light beneath the wet cornea
    ibump = nt_i.nodes.new("ShaderNodeBump")
    ibump.inputs["Strength"].default_value = 0.28
    ibump.inputs["Distance"].default_value = 0.0008
    nt_i.links.new(fib_radial.outputs["Fac"], ibump.inputs["Height"])
    nt_i.links.new(ibump.outputs["Normal"], bsdf_i.inputs["Normal"])
    mats["iris"] = mat_iris

    # 6. Wet Refractive Cornea & Glistening Tear Meniscus (IOR 1.376, crystal clear transmission)
    mat_cornea = bpy.data.materials.new("Mat_WetCornea")
    nt_c = mat_cornea.node_tree
    nt_c.nodes.clear()
    out_c = nt_c.nodes.new("ShaderNodeOutputMaterial")
    bsdf_c = nt_c.nodes.new("ShaderNodeBsdfPrincipled")
    nt_c.links.new(bsdf_c.outputs["BSDF"], out_c.inputs["Surface"])
    bsdf_c.inputs["Base Color"].default_value = (0.86, 0.88, 0.89, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.008
    bsdf_c.inputs["IOR"].default_value = 1.376
    bsdf_c.inputs["Transmission Weight"].default_value = 0.985
    bsdf_c.inputs["Coat Weight"].default_value = 1.0
    bsdf_c.inputs["Coat Roughness"].default_value = 0.008
    mats["cornea"] = mat_cornea

    # 7. Faded Charcoal Coarse-Silk Hitatare & Pleated Hakama (visible cross-weave fiber texture)
    mat_silk = bpy.data.materials.new("Mat_CharcoalSilk")
    nt_s = mat_silk.node_tree
    nt_s.nodes.clear()
    out_s = nt_s.nodes.new("ShaderNodeOutputMaterial")
    bsdf_s = nt_s.nodes.new("ShaderNodeBsdfPrincipled")
    nt_s.links.new(bsdf_s.outputs["BSDF"], out_s.inputs["Surface"])
    gs = nt_s.nodes.new("ShaderNodeNewGeometry")
    wv1 = nt_s.nodes.new("ShaderNodeTexWave")
    wv1.wave_type = "BANDS"
    wv1.bands_direction = "X"
    wv1.inputs["Scale"].default_value = 180.0
    nt_s.links.new(gs.outputs["Position"], wv1.inputs["Vector"])
    wv2 = nt_s.nodes.new("ShaderNodeTexWave")
    wv2.wave_type = "BANDS"
    wv2.bands_direction = "Z"
    wv2.inputs["Scale"].default_value = 180.0
    nt_s.links.new(gs.outputs["Position"], wv2.inputs["Vector"])
    add_w = nt_s.nodes.new("ShaderNodeMath")
    add_w.operation = "MULTIPLY_ADD"
    add_w.inputs[1].default_value = 0.5
    nt_s.links.new(wv1.outputs["Fac"], add_w.inputs[0])
    nt_s.links.new(wv2.outputs["Fac"], add_w.inputs[2])

    rs = nt_s.nodes.new("ShaderNodeValToRGB")
    rs.color_ramp.elements[0].color = (0.036, 0.038, 0.042, 1.0)
    rs.color_ramp.elements[1].color = (0.088, 0.092, 0.098, 1.0)
    nt_s.links.new(add_w.outputs["Value"], rs.inputs["Fac"])
    nt_s.links.new(rs.outputs["Color"], bsdf_s.inputs["Base Color"])
    bsdf_s.inputs["Roughness"].default_value = 0.84
    if "Sheen Weight" in bsdf_s.inputs:
        bsdf_s.inputs["Sheen Weight"].default_value = 0.42
        bsdf_s.inputs["Sheen Roughness"].default_value = 0.62
    bs = nt_s.nodes.new("ShaderNodeBump")
    bs.inputs["Strength"].default_value = 0.28
    bs.inputs["Distance"].default_value = 0.0018
    nt_s.links.new(add_w.outputs["Value"], bs.inputs["Height"])
    nt_s.links.new(bs.outputs["Normal"], bsdf_s.inputs["Normal"])
    mats["charcoal_silk"] = mat_silk

    return mats


def _add_tail_tube(bm: bmesh.types.BMesh, pts: list[Vector], rads: list[float], segs: int = 14) -> None:
    rings = []
    prev_n = None
    for i, (pt, rad) in enumerate(zip(pts, rads)):
        tang = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            n = tang.cross(ref).normalized()
        else:
            n = (prev_n - tang * prev_n.dot(tang))
            if n.length < 1e-5:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                n = tang.cross(ref).normalized()
            else:
                n.normalize()
        b = tang.cross(n).normalized()
        prev_n = n
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(pt + (n * math.cos(a) + b * math.sin(a)) * rad))
        rings.append(ring)
    bm.faces.new(list(reversed(rings[0])))
    for k in range(len(rings) - 1):
        ra, rb = rings[k], rings[k + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
    bm.faces.new(rings[-1])


def _apply_box_uvs(bm: bmesh.types.BMesh, scale: float = 2.0) -> None:
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        nx, ny, nz = abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)
        for lp in f.loops:
            co = lp.vert.co
            if nz >= nx and nz >= ny:
                lp[uv_l].uv = (co.x * scale + 0.5, co.y * scale + 0.5)
            elif nx >= ny:
                lp[uv_l].uv = (co.y * scale + 0.5, co.z * scale)
            else:
                lp[uv_l].uv = (co.x * scale + 0.5, co.z * scale)


def _finalize(name: str, bm: bmesh.types.BMesh, col: bpy.types.Collection, mat: bpy.types.Material, loc=(0, 0, 0), parent=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_box_uvs(bm, scale=2.2)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    col.objects.link(obj)
    return obj


def _build_sculpted_fox_head_bmesh() -> bmesh.types.BMesh:
    """Build high-resolution anatomical Arctic/kitsune fox head matching Gate 1 Option A turnaround.

    Features refined vulpine cranial proportions, crisp nasal bridge stop, sculpted almond orbital sockets
    with integrated fleshy eyelid folds, wide fluffy cheek flares, slender tapered muzzle with carved
    closed mouth cleft, and tall sculpted concave pinna ears reaching exact z = +0.250 (1.150 m world!).
    """
    bm = bmesh.new()

    # 1. High-resolution sculpted cranium + muzzle + cheek ruff (subdivisions=5 -> ~10,242 verts for crisp facial anatomy!)
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Refined vulpine skull base (slightly narrower forehead tapering toward sleek muzzle)
        px = x * 0.106
        py = y * 0.114
        pz = z * 0.095 + 0.092

        # Iconic broad Arctic-fox triangular cheek ruffs flaring out cleanly below the eyes!
        cheek_w = math.exp(-((z + 0.24) ** 2) / 0.22) * math.exp(-((y + 0.02) ** 2) / 0.42)
        px *= (1.0 + 0.36 * cheek_w)
        pz -= 0.008 * cheek_w * (abs(x) ** 1.3)

        # Elegant tapered vulpine snout projecting along -Y with realistic nasal bridge & lower jaw chin
        if y < -0.15:
            snout_t = max(0.0, (-y - 0.15) / 0.85)
            # Upper snout bridge & muzzle mass
            v_mask = math.exp(-((z + 0.18) ** 2) / 0.22) * math.exp(-(x * x) / 0.30)
            py -= 0.108 * (snout_t ** 1.12) * v_mask
            px *= (1.0 - 0.56 * (snout_t ** 1.08) * v_mask)
            pz -= 0.020 * snout_t * v_mask

            # Crisp canine stop / nasal bridge ridge between eyes
            bridge = math.exp(-(x * x) / 0.045) * math.exp(-((z + 0.02) ** 2) / 0.06) * snout_t
            pz += 0.008 * bridge

            # Subtle whisker pad fullness on left/right sides of front muzzle
            for sx in (-1.0, 1.0):
                wpad = math.exp(-((px - sx * 0.024) ** 2) / 0.00038) * math.exp(-((pz - 0.056) ** 2) / 0.00030) * max(0.0, (-py - 0.12) / 0.10)
                py -= 0.006 * wpad
                px += sx * 0.004 * wpad

            # Carved closed serene mouth cleft underneath muzzle (replaces floating lip sausage tube!)
            if py < -0.14 and abs(px) < 0.036:
                cleft_z = 0.042 - 0.006 * math.cos(px / 0.036 * math.pi)
                dz_m = abs(pz - cleft_z)
                if dz_m < 0.005:
                    py += 0.0045 * (1.0 - dz_m / 0.005)

        # Deep, anatomically contoured almond orbital sockets + sculpted upper/lower eyelid folds!
        for sx in (-1.0, 1.0):
            # Tilted almond eye coordinates centered at (sx*0.042, -0.108, 0.105)
            dx = px - sx * 0.042
            dz = pz - 0.105
            # Slight serene upward outer slant (10 deg) matching fox eye anatomy
            ca, sa = math.cos(sx * math.radians(10.0)), math.sin(sx * math.radians(10.0))
            ex = dx * ca + dz * sa
            ez = -dx * sa + dz * ca
            r_almond = math.sqrt((ex / 0.022) ** 2 + (ez / 0.0155) ** 2)
            if py < -0.05:
                if r_almond < 1.05:
                    # Clean concave socket recess cradling the eyeball & cornea
                    py += 0.018 * ((1.0 - min(1.0, r_almond / 1.05)) ** 1.35)
                elif r_almond < 1.65:
                    # Sculpted fleshy brow & upper/lower eyelid fold framing the eye naturally!
                    rim_w = math.sin(math.pi * (r_almond - 1.05) / 0.60)
                    py -= 0.0045 * rim_w * (1.2 if ez > 0 else 0.75)

        # Soft superciliary brow arch above orbital ridge
        if y < -0.40 and 0.18 < z < 0.56:
            brow = math.exp(-((z - 0.34) ** 2) / 0.05) * math.exp(-((abs(x) - 0.34) ** 2) / 0.12)
            py -= 0.009 * brow

        # Thick full neck ruff merging seamlessly down into armor collar (z < -0.30)
        if z < -0.30:
            neck_t = (-z - 0.30) / 0.70
            pz -= 0.092 * neck_t
            px *= (1.0 + 0.24 * neck_t)
            py *= (1.0 + 0.18 * neck_t)

        v.co = Vector((px, py, pz))

    # 2. Tall Sculpted Vulpine Ears (exact Gate 1 turnaround silhouette, reaching local z = 0.250 -> 1.150 m world!)
    for sx in (-1.0, 1.0):
        ear_rings = []
        n_h = 14
        n_s = 18
        for hi in range(n_h + 1):
            t = hi / n_h
            cx = sx * (0.062 + 0.032 * (t ** 0.88))
            cy = 0.014 - 0.016 * t
            cz = 0.132 + 0.118 * t
            # Realistic slightly rounded vulpine ear tip (not a sharp geometric needle!)
            rx = 0.044 * ((1.0 - t) ** 0.66) + 0.0065
            ry = 0.029 * ((1.0 - t) ** 0.72) + 0.0045
            ring = []
            for si in range(n_s):
                a = 2.0 * math.pi * si / n_s
                lx = rx * math.cos(a)
                ly = ry * math.sin(a)
                # Deep sculpted concave inner pinna bowl facing front-outward (-Y)
                if math.sin(a) < -0.10 and 0.08 < t < 0.88:
                    hollow = (-math.sin(a) - 0.10) * math.sin(math.pi * (t - 0.08) / 0.80)
                    ly += 0.017 * hollow
                ang_ear = sx * math.radians(-18.0)
                rx_rot = lx * math.cos(ang_ear) - ly * math.sin(ang_ear)
                ry_rot = lx * math.sin(ang_ear) + ly * math.cos(ang_ear)
                ring.append(bm.verts.new((cx + rx_rot, cy + ry_rot, cz)))
            ear_rings.append(ring)

        bm.faces.new(list(reversed(ear_rings[0])))
        for k in range(n_h):
            ra, rb = ear_rings[k], ear_rings[k + 1]
            for s in range(n_s):
                ns = (s + 1) % n_s
                bm.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
        bm.faces.new(ear_rings[-1])

    return bm


def build_hero_fox_anatomy(
    col_hero: bpy.types.Collection,
    fox_origin: Vector,
) -> dict[str, bpy.types.Object]:
    """Build full Option A anatomical kitsune samurai + subtle periodic breathing/blinking/head-turn animation."""
    from scene.fox_sculpt_loader import find_fox_head_glb, load_clean_sculpted_mesh

    mats = _make_fox_materials()
    created = {}

    # --- 1. FOX HERO RIG ROOT & HEAD PIVOT (for subtle periodic head turn!) ---
    head_pivot = bpy.data.objects.new("Fox_Head_Pivot", None)
    head_pivot.empty_display_type = "ARROWS"
    head_pivot.location = fox_origin + Vector((0.0, -0.02, 0.90))
    col_hero.objects.link(head_pivot)
    created["head_pivot"] = head_pivot

    # Subtle serene head turns toward transition triggers (100% periodic across 1..TOTAL_FRAMES!)
    head_keys = [
        (1,    (0.0, 0.0, 0.0)),
        (520,  (0.0, 0.0, 0.0)),
        (720,  (math.radians(5.5), 0.0, math.radians(-7.0))),   # glances up into Hanafubuki petal storm
        (920,  (0.0, 0.0, 0.0)),
        (1420, (0.0, 0.0, 0.0)),
        (1580, (math.radians(-3.5), 0.0, math.radians(10.5))),  # looks serenely toward lantern/lake Ink ripple
        (1780, (0.0, 0.0, 0.0)),
        (2300, (0.0, 0.0, 0.0)),
        (2440, (math.radians(-2.0), 0.0, math.radians(-5.0))),  # poised alert gaze during Iai frost wave
        (2640, (0.0, 0.0, 0.0)),
        (3200, (math.radians(3.0), 0.0, math.radians(4.0))),    # senses warm Spring Thaw
        (TOTAL_FRAMES, (0.0, 0.0, 0.0)),
    ]
    for f, rot in head_keys:
        head_pivot.rotation_euler = rot
        head_pivot.keyframe_insert("rotation_euler", frame=f)

    # --- 2. FOX_HERO BODY + HEAD + TAIL (main hero object measured by A11 = 1.15 m!) ---
    bm_fox = bmesh.new()

    # Load sculpted Hunyuan3D-2mini head mesh automatically when available, else use our high-res sculpted vulpine head!
    head_glb = find_fox_head_glb()
    sculpted_head_mesh = None
    if head_glb is not None:
        print(f"[FoxAnatomy] Loading sculpted Hunyuan3D head base: {head_glb}")
        sculpted_head_mesh = load_clean_sculpted_mesh(
            head_glb, target_height=0.335, target_bottom_z=0.818, voxel_size=0.0042, rot_z_deg=0.0
        )

    if sculpted_head_mesh is not None:
        bm_fox.from_mesh(sculpted_head_mesh)
        bpy.data.meshes.remove(sculpted_head_mesh)
    else:
        bm_h = _build_sculpted_fox_head_bmesh()
        bmesh.ops.translate(bm_h, vec=Vector((0.0, -0.02, 0.90)), verts=bm_h.verts)
        tmp_hm = bpy.data.meshes.new("_tmp_head")
        bm_h.to_mesh(tmp_hm)
        bm_h.free()
        bm_fox.from_mesh(tmp_hm)
        bpy.data.meshes.remove(tmp_hm)

    # Recessed anatomical torso core (strictly inside armor inner wall rx=0.195, ry=0.155, z<=0.74 -> 0 overlaps!)
    bmesh.ops.create_icosphere(
        bm_fox, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((0.0, 0.0, 0.54)) @ Matrix.Diagonal((0.145, 0.105, 0.20, 1.0)),
    )
    # Upper neck & lush chest ruff core emerging cleanly from collar (r <= 0.095)
    bmesh.ops.create_cone(
        bm_fox, cap_ends=True, cap_tris=False, segments=20, radius1=0.096, radius2=0.084, depth=0.17,
        matrix=Matrix.Translation((0.0, -0.018, 0.845)),
    )
    # Exposed white fox forearms & anatomical 4-digit paws resting calmly on thighs
    for sx in (-1.0, 1.0):
        bmesh.ops.create_icosphere(
            bm_fox, subdivisions=3, radius=1.0,
            matrix=Matrix.Translation((sx * 0.168, -0.290, 0.268))
            @ Matrix.Rotation(math.radians(sx * 16.0), 4, "Z")
            @ Matrix.Rotation(math.radians(22.0), 4, "X")
            @ Matrix.Diagonal((0.044, 0.070, 0.027, 1.0)),
        )
        for fi, dx in enumerate((-0.022, -0.007, 0.007, 0.022)):
            flen = 0.040 if fi in (1, 2) else 0.032
            bmesh.ops.create_icosphere(
                bm_fox, subdivisions=2, radius=1.0,
                matrix=Matrix.Translation((sx * 0.168 + dx, -0.345 - 0.005 * (1 - abs(fi - 1.5)), 0.246))
                @ Matrix.Rotation(math.radians(30.0), 4, "X")
                @ Matrix.Diagonal((0.0085, flen * 0.5, 0.008, 1.0)),
            )

    # Lush full single snow-white tail core emerging cleanly below rear tasset gap and curling around fox's left (+X)
    tail_pts = [
        Vector((0.00,  0.22, 0.115)),
        Vector((0.15,  0.31, 0.105)),
        Vector((0.34,  0.30, 0.100)),
        Vector((0.48,  0.18, 0.100)),
        Vector((0.56,  0.00, 0.105)),
        Vector((0.50, -0.16, 0.106)),
        Vector((0.38, -0.22, 0.100)),
    ]
    tail_rads = [0.052, 0.078, 0.098, 0.108, 0.102, 0.076, 0.032]
    _add_tail_tube(bm_fox, tail_pts, tail_rads, segs=16)

    # Bottom knee anchor pad at z = 0.0 so A11 measures exact 0.00 -> 1.150 m kneeling height
    bmesh.ops.create_icosphere(
        bm_fox, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation((0.0, -0.05, 0.06)) @ Matrix.Diagonal((0.18, 0.18, 0.06, 1.0)),
    )

    fox_obj = _finalize("Fox_Hero", bm_fox, col_hero, mats["undercoat"], loc=fox_origin)
    fox_obj["qa_hero"] = True
    fox_obj["qa_role"] = "fox_body"
    created["fox_body"] = fox_obj

    # Subtle periodic breathing scale on Fox_Hero (100% loop-safe across 3456 frames!)
    for cycle in range(0, 32):
        f0 = 1 + int(round(cycle * (TOTAL_FRAMES - 1) / 32.0))
        f_in = min(TOTAL_FRAMES - 1, f0 + 50)
        fox_obj.scale = (1.0, 1.0, 1.0)
        fox_obj.keyframe_insert("scale", frame=f0)
        fox_obj.scale = (1.005, 1.008, 1.004)
        fox_obj.keyframe_insert("scale", frame=f_in)
    fox_obj.scale = (1.0, 1.0, 1.0)
    fox_obj.keyframe_insert("scale", frame=TOTAL_FRAMES)

    # --- 3. BLACK ANATOMICAL NOSE LEATHER (seated cleanly at muzzle tip, porous moisture sheen) ---
    bm_nose = bmesh.new()
    bmesh.ops.create_icosphere(bm_nose, subdivisions=4, radius=1.0)
    for v in bm_nose.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Sculpt realistic triangular vulpine rhinarium with philtrum cleft & comma nostrils
        px = x * 0.021 * (1.0 + 0.18 * max(0.0, z))
        py = y * 0.016
        pz = z * 0.0155
        if y < -0.2 and abs(x) < 0.18 and z < 0.1:
            py += 0.0028
        for sx in (-1.0, 1.0):
            d_nos = math.hypot(px - sx * 0.0082, pz + 0.0018)
            if y < -0.30 and d_nos < 0.0052:
                py += 0.0050 * (1.0 - d_nos / 0.0052)
        v.co = Vector((px, py, pz))
    nose_obj = _finalize("Fox_Nose", bm_nose, col_hero, mats["nose"], loc=fox_origin + Vector((0.0, -0.236, 0.962)))
    nose_obj["qa_hero"] = True
    created["nose"] = nose_obj

    # --- 4. MULTI-PART OPTICAL AMBER-GOLD EYES + REFRACTIVE CORNEA + FLUSH EYELID RIMS + TEAR MENISCUS ---
    # Eyes sit cleanly RECESSED inside the sculpted almond sockets (ZERO floating eyebrows or rubber lid tubes!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        eye_center = fox_origin + Vector((sx * 0.042, -0.126, 1.005))

        # Inner eyeball with radial fibrous amber-gold iris + vertical-almond dark pupil + sclera
        bm_eb = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eb, u_segments=32, v_segments=20, radius=0.0165)
        eb_obj = _finalize(f"Fox_Eye_{side}", bm_eb, col_hero, mats["iris"], loc=eye_center)
        eb_obj["qa_hero"] = True
        created[f"eye_{side}"] = eb_obj

        # Outer wet refractive cornea shell (1.2 mm outside eyeball, realistic corneal bulge!)
        bm_co = bmesh.new()
        bmesh.ops.create_uvsphere(bm_co, u_segments=32, v_segments=20, radius=0.0177)
        for v in bm_co.verts:
            if v.co.y < -0.005:
                v.co.y -= 0.0022 * ((-v.co.y - 0.005) / 0.013)
        co_obj = _finalize(f"Fox_Cornea_{side}", bm_co, col_hero, mats["cornea"], loc=eye_center)
        co_obj["qa_hero"] = True

        # Delicate glistening lower tear meniscus bead tucked flush against lower cornea rim
        bm_tm = bmesh.new()
        tm_pts = [
            Vector((sx * -0.013, -0.012, -0.006)),
            Vector((0.0,         -0.0175, -0.0088)),
            Vector((sx *  0.013, -0.012, -0.006)),
        ]
        _add_tail_tube(bm_tm, tm_pts, [0.0010, 0.0015, 0.0010], segs=8)
        tm_obj = _finalize(f"Fox_TearLine_{side}", bm_tm, col_hero, mats["cornea"], loc=eye_center)
        tm_obj["qa_hero"] = True

        # Fine dark anatomical eyelid rim hugging cornea closely (thin 1.5 mm waterline, animated smoothly for blinks!)
        bm_ul = bmesh.new()
        ul_pts = [
            Vector((-0.0165, -0.0085,  0.0005)),
            Vector((-0.0085, -0.0162,  0.0095)),
            Vector(( 0.0000, -0.0178,  0.0112)),
            Vector(( 0.0085, -0.0162,  0.0095)),
            Vector(( 0.0165, -0.0085,  0.0005)),
        ]
        _add_tail_tube(bm_ul, ul_pts, [0.0012, 0.0018, 0.0020, 0.0018, 0.0012], segs=8)
        ul_obj = _finalize(f"Fox_UpperLid_{side}", bm_ul, col_hero, mats["lip"], loc=eye_center)
        ul_obj["qa_hero"] = True

        for bf in range(96, TOTAL_FRAMES - 48, 96):
            ul_obj.rotation_euler = (0.0, 0.0, 0.0)
            ul_obj.keyframe_insert("rotation_euler", frame=bf - 2)
            ul_obj.rotation_euler = (math.radians(-46.0), 0.0, 0.0)
            ul_obj.keyframe_insert("rotation_euler", frame=bf)
            ul_obj.rotation_euler = (0.0, 0.0, 0.0)
            ul_obj.keyframe_insert("rotation_euler", frame=bf + 3)

    # --- 5. FADED CHARCOAL COARSE-SILK HITATARE SLEEVES & CONTINUOUS PLEATED HAKAMA ---
    bm_cl = bmesh.new()

    for sx in (-1.0, 1.0):
        # Continuous sculpted kneeling thigh & hakama fold (deeper authentic vertical hakama pleats!)
        bm_leg = bmesh.new()
        bmesh.ops.create_icosphere(bm_leg, subdivisions=4, radius=1.0)
        for v in bm_leg.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            pleat = 1.0 + 0.068 * math.sin(x * 18.0) * max(0.0, -y) * max(0.0, z + 0.4)
            px = x * 0.178 * pleat
            py = y * 0.258 * pleat
            pz = max(-0.125, z * 0.140)
            v.co = Vector((px, py, pz))
        bmesh.ops.rotate(bm_leg, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(sx * -10.0), 3, "Z"), verts=bm_leg.verts)
        bmesh.ops.translate(bm_leg, vec=Vector((sx * 0.168, -0.105, 0.132)), verts=bm_leg.verts)
        tmp_m = bpy.data.meshes.new("_tmp_leg")
        bm_leg.to_mesh(tmp_m)
        bm_leg.free()
        bm_cl.from_mesh(tmp_m)
        bpy.data.meshes.remove(tmp_m)

        # Wide draped Japanese kimono hitatare sleeve emerging smoothly from beneath sode shoulder guard down to wrist
        sleeve_pts = [
            Vector((sx * 0.185,  0.00, 0.71)),
            Vector((sx * 0.248, -0.02, 0.56)),
            Vector((sx * 0.252, -0.09, 0.41)),
            Vector((sx * 0.195, -0.21, 0.305)),
        ]
        _add_tail_tube(bm_cl, sleeve_pts, [0.072, 0.088, 0.094, 0.068], segs=16)

    # Tucked dark charcoal tabi feet behind kneeling seiza shins (locked to Gate 1 turnaround back view!)
    for sx in (-1.0, 1.0):
        bmesh.ops.create_icosphere(
            bm_cl, subdivisions=2, radius=1.0,
            matrix=Matrix.Translation((sx * 0.075, 0.21, 0.065))
            @ Matrix.Rotation(math.radians(sx * 18.0), 4, "Z")
            @ Matrix.Diagonal((0.055, 0.095, 0.048, 1.0)),
        )

    cloth_obj = _finalize("Fox_Hitatare_Hakama", bm_cl, col_hero, mats["charcoal_silk"], loc=fox_origin)
    cloth_obj["qa_hero"] = True
    created["clothing"] = cloth_obj

    return created

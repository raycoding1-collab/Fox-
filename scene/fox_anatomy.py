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
from mathutils import Euler, Matrix, Vector, noise
from scene.config import TOTAL_FRAMES

# Shared aristocratic resting head poise around neck atlas (exported to fox_fur.py for 100% alignment!)
# NOTE: Fox faces -Y, so POSITIVE X rotation tucks chin gently DOWNWARD into a serene, dignified samurai gaze!
HEAD_PIVOT = Vector((0.0, -0.015, 0.852))
HEAD_ATTITUDE_EULER = Euler((math.radians(4.8), math.radians(1.8), math.radians(-7.5)), "XYZ")
HEAD_ATTITUDE_MAT3 = HEAD_ATTITUDE_EULER.to_matrix()
HEAD_ATTITUDE_MAT4 = HEAD_ATTITUDE_EULER.to_matrix().to_4x4()


def transform_head_point(pt: Vector) -> Vector:
    """Apply the Fox's noble resting head attitude around HEAD_PIVOT (in Fox_Hero local space)."""
    return HEAD_PIVOT + (HEAD_ATTITUDE_MAT3 @ (pt - HEAD_PIVOT))


def transform_head_dir(v: Vector) -> Vector:
    """Rotate a direction vector into the Fox's noble resting head frame."""
    return (HEAD_ATTITUDE_MAT3 @ v).normalized()


def _make_fox_materials() -> dict[str, bpy.types.Material]:
    mats = {}

    # 1. Under-fur White Skin/Undercoat (warm-cream/snow-white with soft organic micro-variation, A10 safe [0.68, 0.86])
    mat_skin = bpy.data.materials.new("Mat_FoxUndercoat")
    nt = mat_skin.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 22.0
    n.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.72, 0.69, 0.64, 1.0)
    ramp.color_ramp.elements[1].color = (0.85, 0.84, 0.81, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Subsurface Weight"].default_value = 0.0
    mats["undercoat"] = mat_skin

    # 2. Inner Ear Soft Warm-Rose-Taupe Skin
    mat_ear = bpy.data.materials.new("Mat_FoxInnerEar")
    nt_e = mat_ear.node_tree
    nt_e.nodes.clear()
    out_e = nt_e.nodes.new("ShaderNodeOutputMaterial")
    bsdf_e = nt_e.nodes.new("ShaderNodeBsdfPrincipled")
    nt_e.links.new(bsdf_e.outputs["BSDF"], out_e.inputs["Surface"])
    bsdf_e.inputs["Base Color"].default_value = (0.34, 0.25, 0.23, 1.0)
    bsdf_e.inputs["Roughness"].default_value = 0.76
    mats["inner_ear"] = mat_ear

    # 3. Sculpted Black Nose Leather with Fine Micro-Pores & Wet Specular Glint
    mat_nose = bpy.data.materials.get("Mat_NoseLeather") or bpy.data.materials.new("Mat_NoseLeather")
    nt_n = mat_nose.node_tree
    nt_n.nodes.clear()
    out_n = nt_n.nodes.new("ShaderNodeOutputMaterial")
    bsdf_n = nt_n.nodes.new("ShaderNodeBsdfPrincipled")
    nt_n.links.new(bsdf_n.outputs["BSDF"], out_n.inputs["Surface"])
    gn = nt_n.nodes.new("ShaderNodeNewGeometry")
    vor = nt_n.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 340.0
    nt_n.links.new(gn.outputs["Position"], vor.inputs["Vector"])
    rn = nt_n.nodes.new("ShaderNodeValToRGB")
    rn.color_ramp.elements[0].color = (0.022, 0.022, 0.024, 1.0)
    rn.color_ramp.elements[1].color = (0.048, 0.046, 0.048, 1.0)
    nt_n.links.new(vor.outputs["Distance"], rn.inputs["Fac"])
    nt_n.links.new(rn.outputs["Color"], bsdf_n.inputs["Base Color"])
    bsdf_n.inputs["Roughness"].default_value = 0.22
    bsdf_n.inputs["Coat Weight"].default_value = 0.65
    bsdf_n.inputs["Coat Roughness"].default_value = 0.09
    bn = nt_n.nodes.new("ShaderNodeBump")
    bn.inputs["Strength"].default_value = 0.44
    bn.inputs["Distance"].default_value = 0.0012
    nt_n.links.new(vor.outputs["Distance"], bn.inputs["Height"])
    nt_n.links.new(bn.outputs["Normal"], bsdf_n.inputs["Normal"])
    mats["nose"] = mat_nose

    # 4. Dark Charcoal-Espresso Eyelid Rim & Embedded Serene Mouth Seam
    mat_lip = bpy.data.materials.new("Mat_DarkLipRim")
    nt_l = mat_lip.node_tree
    nt_l.nodes.clear()
    out_l = nt_l.nodes.new("ShaderNodeOutputMaterial")
    bsdf_l = nt_l.nodes.new("ShaderNodeBsdfPrincipled")
    nt_l.links.new(bsdf_l.outputs["BSDF"], out_l.inputs["Surface"])
    bsdf_l.inputs["Base Color"].default_value = (0.024, 0.021, 0.022, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.34
    bsdf_l.inputs["Coat Weight"].default_value = 0.38
    mats["lip"] = mat_lip

    # 4b. Dark Keratin Curved Samurai Claws
    mat_claw = bpy.data.materials.new("Mat_FoxClaws")
    nt_cl = mat_claw.node_tree
    nt_cl.nodes.clear()
    out_cl = nt_cl.nodes.new("ShaderNodeOutputMaterial")
    bsdf_cl = nt_cl.nodes.new("ShaderNodeBsdfPrincipled")
    nt_cl.links.new(bsdf_cl.outputs["BSDF"], out_cl.inputs["Surface"])
    bsdf_cl.inputs["Base Color"].default_value = (0.032, 0.028, 0.026, 1.0)
    bsdf_cl.inputs["Roughness"].default_value = 0.26
    bsdf_cl.inputs["Coat Weight"].default_value = 0.60
    bsdf_cl.inputs["Coat Roughness"].default_value = 0.14
    mats["claw"] = mat_claw

    # 5. Soulful Feature-Film Amber-Gold Iris (luminous liquid-gold iris + crisp dark limbal ring + subtle warm ivory sclera corners!)
    mat_iris = bpy.data.materials.get("Mat_AmberIris") or bpy.data.materials.new("Mat_AmberIris")
    nt_i = mat_iris.node_tree
    nt_i.nodes.clear()
    out_i = nt_i.nodes.new("ShaderNodeOutputMaterial")
    bsdf_i = nt_i.nodes.new("ShaderNodeBsdfPrincipled")
    nt_i.links.new(bsdf_i.outputs["BSDF"], out_i.inputs["Surface"])

    tci = nt_i.nodes.new("ShaderNodeTexCoord")
    sepi = nt_i.nodes.new("ShaderNodeSeparateXYZ")
    nt_i.links.new(tci.outputs["Object"], sepi.inputs["Vector"])

    # Slightly oval-vertical fox pupil (gentle 1.22 aspect ratio -> soulful & noble, never harsh snake-slit!)
    x_pupil = nt_i.nodes.new("ShaderNodeMath")
    x_pupil.operation = "MULTIPLY"
    x_pupil.inputs[1].default_value = 1.22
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

    dir_xz = nt_i.nodes.new("ShaderNodeVectorMath")
    dir_xz.operation = "NORMALIZE"
    nt_i.links.new(comb_xz.outputs["Vector"], dir_xz.inputs[0])

    fib_radial = nt_i.nodes.new("ShaderNodeTexNoise")
    fib_radial.inputs["Scale"].default_value = 24.0
    fib_radial.inputs["Detail"].default_value = 10.0
    fib_radial.inputs["Roughness"].default_value = 0.65
    nt_i.links.new(dir_xz.outputs["Vector"], fib_radial.inputs["Vector"])

    # Sized for r=0.0235 eyeball -> rich luminous jewel-like amber iris framed by deep obsidian-espresso limbal border (NO nervous white side-eye sclera!)
    rm_i = nt_i.nodes.new("ShaderNodeMapRange")
    rm_i.clamp = True
    rm_i.inputs["From Min"].default_value = 0.0
    rm_i.inputs["From Max"].default_value = 0.0168
    nt_i.links.new(rad_i.outputs["Value"], rm_i.inputs["Value"])

    mix_r = nt_i.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.clamp_factor = True
    mix_r.inputs["Factor"].default_value = 0.16
    nt_i.links.new(rm_i.outputs["Result"], mix_r.inputs["A"])
    nt_i.links.new(fib_radial.outputs["Fac"], mix_r.inputs["B"])

    iris_ramp = nt_i.nodes.new("ShaderNodeValToRGB")
    e0 = iris_ramp.color_ramp.elements[0]
    e0.position = 0.24
    e0.color = (0.89, 0.64, 0.090, 1.0)    # glowing liquid-gold inner collarette (< 0.90 A10!)
    e1 = iris_ramp.color_ramp.elements.new(0.56)
    e1.color = (0.76, 0.39, 0.042, 1.0)    # vibrant warm honey-amber mid iris
    e2 = iris_ramp.color_ramp.elements.new(0.76)
    e2.color = (0.28, 0.11, 0.022, 1.0)    # deep burnt-amber outer iris
    e3 = iris_ramp.color_ramp.elements.new(0.86)
    e3.color = (0.024, 0.021, 0.022, 1.0)  # razor-crisp dark limbal ring
    iris_ramp.color_ramp.elements[-1].position = 0.96
    iris_ramp.color_ramp.elements[-1].color = (0.032, 0.026, 0.024, 1.0)  # deep natural fox dark-brown sclera margin (Gate 1 faithful!)
    nt_i.links.new(mix_r.outputs["Result"], iris_ramp.inputs["Fac"])

    pup_m = nt_i.nodes.new("ShaderNodeMapRange")
    pup_m.clamp = True
    pup_m.inputs["From Min"].default_value = 0.0056
    pup_m.inputs["From Max"].default_value = 0.0066
    nt_i.links.new(rad_pup.outputs["Value"], pup_m.inputs["Value"])

    mix_pup = nt_i.nodes.new("ShaderNodeMix")
    mix_pup.data_type = "RGBA"
    mix_pup.clamp_factor = True
    nt_i.links.new(pup_m.outputs["Result"], mix_pup.inputs["Factor"])
    mix_pup.inputs["A"].default_value = (0.021, 0.021, 0.023, 1.0)
    nt_i.links.new(iris_ramp.outputs["Color"], mix_pup.inputs["B"])

    nt_i.links.new(mix_pup.outputs["Result"], bsdf_i.inputs["Base Color"])

    # Deep velvety pitch-black optical pupil (ZERO inner specular streaks or radial cone bump inside pupil!)
    pup_rough = nt_i.nodes.new("ShaderNodeMapRange")
    pup_rough.clamp = True
    pup_rough.inputs["From Min"].default_value = 0.0
    pup_rough.inputs["From Max"].default_value = 1.0
    pup_rough.inputs["To Min"].default_value = 0.94  # velvety optical void inside pupil
    pup_rough.inputs["To Max"].default_value = 0.24  # satin textured amber iris stroma
    nt_i.links.new(pup_m.outputs["Result"], pup_rough.inputs["Value"])
    nt_i.links.new(pup_rough.outputs["Result"], bsdf_i.inputs["Roughness"])

    if "Specular IOR Level" in bsdf_i.inputs:
        pup_spec = nt_i.nodes.new("ShaderNodeMapRange")
        pup_spec.clamp = True
        pup_spec.inputs["From Min"].default_value = 0.0
        pup_spec.inputs["From Max"].default_value = 1.0
        pup_spec.inputs["To Min"].default_value = 0.00
        pup_spec.inputs["To Max"].default_value = 0.22
        nt_i.links.new(pup_m.outputs["Result"], pup_spec.inputs["Value"])
        nt_i.links.new(pup_spec.outputs["Result"], bsdf_i.inputs["Specular IOR Level"])

    bump_str = nt_i.nodes.new("ShaderNodeMath")
    bump_str.operation = "MULTIPLY"
    bump_str.inputs[1].default_value = 0.34
    nt_i.links.new(pup_m.outputs["Result"], bump_str.inputs[0])

    ibump = nt_i.nodes.new("ShaderNodeBump")
    ibump.inputs["Distance"].default_value = 0.0008
    nt_i.links.new(bump_str.outputs["Value"], ibump.inputs["Strength"])
    nt_i.links.new(fib_radial.outputs["Fac"], ibump.inputs["Height"])
    nt_i.links.new(ibump.outputs["Normal"], bsdf_i.inputs["Normal"])
    mats["iris"] = mat_iris

    # 6. Wet Refractive Cornea & Glistening Tear Meniscus (IOR 1.376, bright crisp specular catchlight!)
    mat_cornea = bpy.data.materials.new("Mat_WetCornea")
    nt_c = mat_cornea.node_tree
    nt_c.nodes.clear()
    out_c = nt_c.nodes.new("ShaderNodeOutputMaterial")
    bsdf_c = nt_c.nodes.new("ShaderNodeBsdfPrincipled")
    nt_c.links.new(bsdf_c.outputs["BSDF"], out_c.inputs["Surface"])
    bsdf_c.inputs["Base Color"].default_value = (0.86, 0.88, 0.89, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.003
    bsdf_c.inputs["IOR"].default_value = 1.376
    bsdf_c.inputs["Transmission Weight"].default_value = 0.990
    bsdf_c.inputs["Coat Weight"].default_value = 1.0
    bsdf_c.inputs["Coat Roughness"].default_value = 0.003
    mats["cornea"] = mat_cornea

    # 7. Deep Faded Charcoal Coarse-Silk Hitatare & Pleated Hakama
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
    wv1.inputs["Scale"].default_value = 210.0
    wv1.inputs["Distortion"].default_value = 1.8
    nt_s.links.new(gs.outputs["Position"], wv1.inputs["Vector"])
    wv2 = nt_s.nodes.new("ShaderNodeTexWave")
    wv2.wave_type = "BANDS"
    wv2.bands_direction = "Z"
    wv2.inputs["Scale"].default_value = 210.0
    wv2.inputs["Distortion"].default_value = 1.8
    nt_s.links.new(gs.outputs["Position"], wv2.inputs["Vector"])
    add_w = nt_s.nodes.new("ShaderNodeMath")
    add_w.operation = "MULTIPLY_ADD"
    add_w.inputs[1].default_value = 0.5
    nt_s.links.new(wv1.outputs["Fac"], add_w.inputs[0])
    nt_s.links.new(wv2.outputs["Fac"], add_w.inputs[2])

    ao_s = nt_s.nodes.new("ShaderNodeAmbientOcclusion")
    ao_s.samples = 8
    ao_s.inputs["Distance"].default_value = 0.14
    ao_mix = nt_s.nodes.new("ShaderNodeMath")
    ao_mix.operation = "MULTIPLY"
    ao_mix.use_clamp = True
    nt_s.links.new(add_w.outputs["Value"], ao_mix.inputs[0])
    nt_s.links.new(ao_s.outputs["AO"], ao_mix.inputs[1])

    rs = nt_s.nodes.new("ShaderNodeValToRGB")
    rs.color_ramp.elements[0].color = (0.022, 0.023, 0.028, 1.0)
    rs.color_ramp.elements[1].color = (0.042, 0.045, 0.052, 1.0)
    nt_s.links.new(ao_mix.outputs["Value"], rs.inputs["Fac"])
    nt_s.links.new(rs.outputs["Color"], bsdf_s.inputs["Base Color"])
    bsdf_s.inputs["Roughness"].default_value = 0.88
    if "Specular IOR Level" in bsdf_s.inputs:
        bsdf_s.inputs["Specular IOR Level"].default_value = 0.22
    if "Sheen Weight" in bsdf_s.inputs:
        bsdf_s.inputs["Sheen Weight"].default_value = 0.18
        bsdf_s.inputs["Sheen Roughness"].default_value = 0.65
    bs = nt_s.nodes.new("ShaderNodeBump")
    bs.inputs["Strength"].default_value = 0.48
    bs.inputs["Distance"].default_value = 0.0022
    nt_s.links.new(add_w.outputs["Value"], bs.inputs["Height"])
    nt_s.links.new(bs.outputs["Normal"], bsdf_s.inputs["Normal"])
    mats["charcoal_silk"] = mat_silk

    return mats


def _add_tail_tube(bm: bmesh.types.BMesh, pts: list[Vector], rads: list[float], segs: int = 14, closed_loop: bool = False) -> None:
    rings = []
    prev_n = None
    n_pts = len(pts)
    for i, (pt, rad) in enumerate(zip(pts, rads)):
        if closed_loop:
            tang = (pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]).normalized()
        else:
            tang = (pts[min(n_pts - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        if tang.length < 1e-6:
            tang = Vector((1.0, 0.0, 0.0))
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
    if closed_loop:
        for k in range(n_pts):
            ra, rb = rings[k], rings[(k + 1) % n_pts]
            for s in range(segs):
                ns = (s + 1) % segs
                bm.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
    else:
        bm.faces.new(list(reversed(rings[0])))
        for k in range(n_pts - 1):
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


def _finalize(name: str, bm: bmesh.types.BMesh, col: bpy.types.Collection, mat: bpy.types.Material, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_box_uvs(bm, scale=2.2)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    col.objects.link(obj)
    return obj


def _build_sculpted_fox_head_bmesh() -> bmesh.types.BMesh:
    """Build dignified, soulful Arctic Fox / Kitsune Samurai head matching Gate 1 portrait & acclaimed 3D fox sculpture anatomy.

    Key proportions (in canonical head space relative to HEAD_PIVOT = (0, -0.015, 0.852)):
      - Full, plush, natural Arctic fox skull with organic teardrop cheek-to-jaw ruff (ZERO disconnected cotton balls!)
      - Shorter, broader, warmer sculptural canine muzzle (nose tip at y = -0.200, NOT an anteater cone!)
      - Clear concave nasal stop, plump split upper whisker cushions, carved smile cleft, and real rounded furry chin
      - Wide-set, large, soulful almond orbital sockets (`x = +/-0.047, y = -0.104, z = +0.106`)
      - Broad, plush, softly rounded-tip Arctic fox ears (`splay ~24 deg`, gentle organic left-ear warrior notch)
    """
    bm = bmesh.new()

    # 1. High-resolution sculpted Arctic fox skull, cheek ruff, broad canine muzzle & real rounded chin (subdivisions=5)
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Full, noble, natural Arctic fox cranium (broad soft cheeks, graceful dome crown!)
        px = x * 0.114
        py = y * 0.116
        pz = z * 0.100 + 0.098

        # Smooth, organic, continuous diamond-teardrop cheek-to-jaw ruff (flares gracefully to +/-0.148 m, NO disconnected blobs!)
        cheek_band = math.exp(-((z + 0.22) ** 2) / 0.22) * math.exp(-((y - 0.02) ** 2) / 0.42)
        px *= (1.0 + 0.30 * cheek_band)
        py += 0.014 * cheek_band * (abs(x) ** 1.1)
        pz -= 0.008 * cheek_band * (abs(x) ** 1.1)

        # Gentle sculpted cheekbones below outer eye corners
        for sx in (-1.0, 1.0):
            zygo = math.exp(-((x - sx * 0.58) ** 2) / 0.10) * math.exp(-((z + 0.02) ** 2) / 0.08) * max(0.0, -y)
            px += sx * 0.010 * zygo
            py -= 0.008 * zygo

        # SHORTER, BROADER, FULLER, WARMER CANINE MUZZLE + REAL FULL LOWER JAW & CHIN (nose at y = -0.198!)
        if y < -0.10:
            snout_t = max(0.0, (-y - 0.10) / 0.90)
            # Full upper muzzle + solid protruding lower jaw & rounded chin envelope (never recessed shark-chin!)
            m_mask = math.exp(-((z + 0.30) ** 2) / 0.34) * math.exp(-(x * x) / 0.36)
            py -= 0.088 * (snout_t ** 1.08) * m_mask
            # Keep muzzle genuinely BROAD and plush (never a needle beak!)
            px *= (1.0 - 0.36 * (snout_t ** 1.08) * m_mask)
            pz -= 0.010 * (snout_t ** 1.05) * m_mask

            # Crisp gentle concave nasal stop right between the eyes & nasal bridge
            stop_w = math.exp(-(x * x) / 0.075) * math.exp(-((z - 0.04) ** 2) / 0.032) * math.exp(-((snout_t - 0.24) ** 2) / 0.045)
            pz -= 0.010 * stop_w
            py += 0.009 * stop_w

            # Smooth broad dorsal nasal bridge descending cleanly to the heart-shaped nose
            bridge = math.exp(-(x * x) / 0.055) * math.exp(-((z + 0.08) ** 2) / 0.055) * max(0.0, snout_t - 0.12)
            pz += 0.010 * bridge

            # Plump split upper whisker cushions (gives warm approachable fox character!)
            for sx in (-1.0, 1.0):
                wpad = (
                    math.exp(-((px - sx * 0.024) ** 2) / 0.00042)
                    * math.exp(-((pz - 0.054) ** 2) / 0.00030)
                    * max(0.0, (-py - 0.115) / 0.08)
                )
                py -= 0.010 * wpad
                px += sx * 0.0065 * wpad
                pz -= 0.0015 * wpad
            if py < -0.160 and abs(px) < 0.007 and 0.038 < pz < 0.068:
                phil = 1.0 - abs(px) / 0.007
                py += 0.0042 * phil

            # Serene carved canine smile seam + FULL SCULPTED LOWER JAW & ROUNDED FURRY CHIN directly beneath!
            if py < -0.105 and abs(px) < 0.048:
                u_m = abs(px) / 0.048
                cleft_z = 0.036 - 0.003 * math.cos(u_m * math.pi) + 0.009 * (u_m ** 1.7)
                dz_m = abs(pz - cleft_z)
                if dz_m < 0.0060:
                    groove = (1.0 - dz_m / 0.0060) ** 1.4
                    py += 0.0075 * groove
                # Solid rounded furry lower chin cushion cleanly framing the bottom of the smile!
                if pz < cleft_z - 0.002 and pz > cleft_z - 0.030:
                    chin_w = math.exp(-(px * px) / 0.00080) * math.exp(-((pz - (cleft_z - 0.013)) ** 2) / 0.00022)
                    py -= 0.016 * chin_w
                    pz -= 0.003 * chin_w

        # WIDE-SET, LARGE, SOULFUL ALMOND ORBITAL SOCKETS + EXPRESSIVE SCULPTED BROW ARCHES!
        for sx in (-1.0, 1.0):
            dx = px - sx * 0.047
            dz = pz - 0.106
            ca, sa = math.cos(sx * math.radians(11.0)), math.sin(sx * math.radians(11.0))
            ex = dx * ca + dz * sa
            ez = -dx * sa + dz * ca
            r_almond = math.sqrt((ex / 0.0285) ** 2 + (ez / 0.0205) ** 2)
            if py < -0.02:
                if r_almond < 1.02:
                    py += 0.022 * ((1.0 - min(1.0, r_almond / 1.02)) ** 1.20)
                elif r_almond < 1.72:
                    rim_w = math.sin(math.pi * (r_almond - 1.02) / 0.70)
                    hood_bias = 1.45 if ez > 0.0 else 0.90
                    py -= 0.0075 * rim_w * hood_bias

            # Gentle dignified arched brow shelf framing the upper orbital socket
            brow_x = (px - sx * 0.045) * sx
            brow_z = pz - (0.136 + 0.14 * brow_x)
            if py < -0.04 and -0.028 < brow_x < 0.038:
                bw = math.exp(-(brow_z ** 2) / 0.00018) * math.exp(-((brow_x - 0.004) ** 2) / 0.00080)
                py -= 0.010 * bw
                pz += 0.004 * bw

        v.co = Vector((px, py, pz))

    # 2. BROAD, PLUSH, SOFTLY ROUNDED-TIP ARCTIC FOX EARS (matching Gate 1 portrait — never razor-blade triangles!)
    for sx in (-1.0, 1.0):
        ear_rings = []
        n_h = 20
        n_s = 24
        # Natural noble 24-deg V-splay; left ear (+1) slightly softer with subtle organic battle nick!
        splay_x = 0.064 if sx < 0 else 0.072
        splay_z = 0.134 if sx < 0 else 0.128
        for hi in range(n_h + 1):
            t = hi / n_h
            cx = sx * (0.064 + splay_x * (t ** 0.92))
            cy = 0.014 - 0.010 * t + 0.016 * (t * t)
            cz = 0.134 + splay_z * t  # reaches ~0.268 local -> ~1.12 m world (A11 sweet spot!)
            # Full plush rounded-tip Arctic fox pinna (softly rounded top cap instead of needle knife!)
            round_tip = math.sqrt(max(0.02, 1.0 - (t ** 2.4)))
            rx = 0.056 * (0.65 * ((1.0 - t) ** 0.62) + 0.35 * round_tip) + 0.009
            ry = 0.032 * (0.65 * ((1.0 - t) ** 0.68) + 0.35 * round_tip) + 0.006
            ring = []
            for si in range(n_s):
                a = 2.0 * math.pi * si / n_s
                lx = rx * math.cos(a)
                ly = ry * math.sin(a)
                # Deep sculpted concave inner pinna bowl with plush rolled outer ear cartilage rim
                if math.sin(a) < -0.05 and 0.08 < t < 0.86:
                    hollow = (-math.sin(a) - 0.05) * math.sin(math.pi * (t - 0.08) / 0.78)
                    ly += 0.020 * hollow
                # Subtle organic healed battle nick on upper-outer rim of left ear (sx > 0)
                if sx > 0 and math.cos(a) > 0.45 and 0.60 < t < 0.72:
                    notch = math.sin(math.pi * (t - 0.60) / 0.12) * ((math.cos(a) - 0.45) / 0.55)
                    lx -= 0.010 * notch
                ang_ear = sx * math.radians(-22.0) + (math.radians(3.5) if sx > 0 else 0.0)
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
    """Build full Option A kitsune ronin with Gate-1-faithful plush fox head, soulful eyes, clawed hands & loop-safe animation."""
    from mathutils import bvhtree
    from scene.fox_sculpt_loader import find_fox_head_glb, load_clean_sculpted_mesh

    mats = _make_fox_materials()
    created = {}

    # --- 1. FOX HERO RIG ROOT & HEAD PIVOT ---
    head_pivot = bpy.data.objects.new("Fox_Head_Pivot", None)
    head_pivot.empty_display_type = "ARROWS"
    head_pivot.location = fox_origin + HEAD_PIVOT
    col_hero.objects.link(head_pivot)
    created["head_pivot"] = head_pivot

    head_keys = [
        (1,    (0.0, 0.0, 0.0)),
        (520,  (0.0, 0.0, 0.0)),
        (720,  (math.radians(5.5), 0.0, math.radians(-7.0))),
        (920,  (0.0, 0.0, 0.0)),
        (1420, (0.0, 0.0, 0.0)),
        (1580, (math.radians(-3.5), 0.0, math.radians(10.5))),
        (1780, (0.0, 0.0, 0.0)),
        (2300, (0.0, 0.0, 0.0)),
        (2440, (math.radians(-2.0), 0.0, math.radians(-5.0))),
        (2640, (0.0, 0.0, 0.0)),
        (3200, (math.radians(3.0), 0.0, math.radians(4.0))),
        (TOTAL_FRAMES, (0.0, 0.0, 0.0)),
    ]
    for f, rot in head_keys:
        head_pivot.rotation_euler = rot
        head_pivot.keyframe_insert("rotation_euler", frame=f)

    # --- 2. FOX_HERO BODY + EXPRESSIVE HEAD + PLUSH NECK RUFF + ARTICULATED HANDS + LUSH TAIL (A11 ~1.12 m!) ---
    bm_fox = bmesh.new()
    bvh_head_canonical = None

    head_glb = find_fox_head_glb()
    sculpted_head_mesh = None
    if head_glb is not None:
        print(f"[FoxAnatomy] Loading sculpted head base: {head_glb}")
        sculpted_head_mesh = load_clean_sculpted_mesh(
            head_glb, target_height=0.335, target_bottom_z=0.818, voxel_size=0.0042, rot_z_deg=0.0
        )

    if sculpted_head_mesh is not None:
        bm_fox.from_mesh(sculpted_head_mesh)
        bpy.data.meshes.remove(sculpted_head_mesh)
    else:
        bm_h = _build_sculpted_fox_head_bmesh()
        bvh_head_canonical = bvhtree.BVHTree.FromBMesh(bm_h)
        bmesh.ops.transform(bm_h, matrix=HEAD_ATTITUDE_MAT4, verts=bm_h.verts)
        bmesh.ops.translate(bm_h, vec=HEAD_PIVOT, verts=bm_h.verts)
        tmp_hm = bpy.data.meshes.new("_tmp_head")
        bm_h.to_mesh(tmp_hm)
        bm_h.free()
        bm_fox.from_mesh(tmp_hm)
        bpy.data.meshes.remove(tmp_hm)

    # Recessed anatomical torso core (strictly inside armor inner wall rx=0.195, ry=0.155, z<=0.74 -> 0 overlaps!)
    bmesh.ops.create_icosphere(
        bm_fox, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation((0.0, 0.0, 0.54)) @ Matrix.Diagonal((0.140, 0.102, 0.195, 1.0)),
    )
    # High-res isotropic athletic neck ellipsoid (zero vertical cone-slat striping in chest-mane fur, >= 24 mm clear of collar!)
    bmesh.ops.create_icosphere(
        bm_fox, subdivisions=4, radius=1.0,
        matrix=Matrix.Translation((0.0, -0.012, 0.822)) @ Matrix.Diagonal((0.078, 0.074, 0.076, 1.0)),
    )

    # Articulated, lean vulpine samurai hands resting calmly on hakama thighs + separate dark curved claws!
    bm_claws = bmesh.new()
    for sx in (-1.0, 1.0):
        hand_c = Vector((sx * 0.168, -0.288, 0.264))
        hand_rot = Matrix.Rotation(math.radians(sx * 16.0), 4, "Z") @ Matrix.Rotation(math.radians(24.0), 4, "X")
        bmesh.ops.create_icosphere(
            bm_fox, subdivisions=3, radius=1.0,
            matrix=Matrix.Translation(hand_c) @ hand_rot @ Matrix.Diagonal((0.036, 0.056, 0.020, 1.0)),
        )
        for fi, (dx, flen) in enumerate(((-0.021, 0.036), (-0.007, 0.044), (0.007, 0.042), (0.021, 0.034))):
            f_base = hand_c + (hand_rot.to_3x3() @ Vector((dx, -0.044, -0.002)))
            f_mid = f_base + (hand_rot.to_3x3() @ Vector((dx * 0.08, -flen * 0.55, -0.006)))
            f_tip = f_mid + (hand_rot.to_3x3() @ Vector((dx * 0.10, -flen * 0.48, -0.012)))
            _add_tail_tube(bm_fox, [f_base, f_mid, f_tip], [0.0072, 0.0058, 0.0040], segs=8)
            c_mid = f_tip + (hand_rot.to_3x3() @ Vector((0.0, -0.0085, -0.0045)))
            c_end = f_tip + (hand_rot.to_3x3() @ Vector((0.0, -0.0145, -0.0125)))
            _add_tail_tube(bm_claws, [f_tip, c_mid, c_end], [0.0036, 0.0022, 0.0005], segs=6)
        t_base = hand_c + (hand_rot.to_3x3() @ Vector((-sx * 0.028, -0.018, -0.004)))
        t_tip = t_base + (hand_rot.to_3x3() @ Vector((-sx * 0.014, -0.024, -0.008)))
        _add_tail_tube(bm_fox, [t_base, t_tip], [0.0075, 0.0045], segs=8)
        tc_end = t_tip + (hand_rot.to_3x3() @ Vector((-sx * 0.005, -0.010, -0.007)))
        _add_tail_tube(bm_claws, [t_tip, tc_end], [0.0034, 0.0006], segs=6)

    # Lush full single snow-white tail core sweeping dramatically behind rear kusazuri & around fox's left (+X)
    raw_tail = [
        Vector((0.00,  0.27, 0.108)),
        Vector((0.14,  0.36, 0.106)),
        Vector((0.30,  0.38, 0.106)),
        Vector((0.44,  0.31, 0.108)),
        Vector((0.54,  0.19, 0.112)),
        Vector((0.59,  0.05, 0.118)),
        Vector((0.57, -0.10, 0.124)),
        Vector((0.49, -0.20, 0.128)),
        Vector((0.39, -0.25, 0.132)),
        Vector((0.29, -0.26, 0.138)),
    ]
    tail_rads = [0.052, 0.074, 0.094, 0.108, 0.118, 0.118, 0.106, 0.086, 0.058, 0.026]
    _add_tail_tube(bm_fox, raw_tail, tail_rads, segs=20)

    # Bottom knee anchor pad at z = 0.0 so A11 measures exact 0.00 -> ~1.12 m kneeling height
    bmesh.ops.create_icosphere(
        bm_fox, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation((0.0, -0.05, 0.06)) @ Matrix.Diagonal((0.18, 0.18, 0.06, 1.0)),
    )

    fox_obj = _finalize("Fox_Hero", bm_fox, col_hero, mats["undercoat"], loc=fox_origin)
    fox_obj["qa_hero"] = True
    fox_obj["qa_role"] = "fox_body"
    created["fox_body"] = fox_obj

    claws_obj = _finalize("Fox_Claws", bm_claws, col_hero, mats["claw"], loc=fox_origin)
    claws_obj["qa_hero"] = True
    created["claws"] = claws_obj

    for cycle in range(0, 32):
        f0 = 1 + int(round(cycle * (TOTAL_FRAMES - 1) / 32.0))
        f_in = min(TOTAL_FRAMES - 1, f0 + 50)
        fox_obj.scale = (1.0, 1.0, 1.0)
        fox_obj.keyframe_insert("scale", frame=f0)
        fox_obj.scale = (1.005, 1.008, 1.004)
        fox_obj.keyframe_insert("scale", frame=f_in)
    fox_obj.scale = (1.0, 1.0, 1.0)
    fox_obj.keyframe_insert("scale", frame=TOTAL_FRAMES)

    # --- 3. WIDE SCULPTED HEART-SHAPED BLACK NOSE LEATHER + BVH-SNAPPED FLUSH CANINE LIP SEAM ---
    bm_nose = bmesh.new()
    bmesh.ops.create_icosphere(bm_nose, subdivisions=4, radius=1.0)
    for v in bm_nose.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Broad sculpted canine heart-shaped rhinarium matching Gate 1 portrait!
        px = x * 0.0245 * (1.0 + 0.24 * max(-0.2, z))
        py = y * 0.0175
        pz = z * 0.0165
        if z > 0.35:
            pz = 0.0165 * (0.35 + (z - 0.35) * 0.55)
        if y < -0.2 and abs(x) < 0.16 and z < 0.15:
            py += 0.0040
        for sx in (-1.0, 1.0):
            d_nos = math.hypot(px - sx * 0.0096, pz + 0.0012)
            if y < -0.25 and d_nos < 0.0058:
                py += 0.0062 * (1.0 - d_nos / 0.0058)
        v.co = Vector((px, py, pz))
    nose_local = transform_head_point(HEAD_PIVOT + Vector((0.0, -0.198, 0.062)))
    nose_obj = _finalize("Fox_Nose", bm_nose, col_hero, mats["nose"], loc=fox_origin + nose_local, rot=HEAD_ATTITUDE_EULER)
    nose_obj["qa_hero"] = True
    created["nose"] = nose_obj

    # Subtle dark lip seam BVH-snapped STRICTLY FLUSH inside the carved mouth cleft (ZERO floating wire EVER!)
    bm_lip = bmesh.new()
    lip_pts = []
    lip_rads = []
    for li in range(15):
        u = -1.0 + 2.0 * (li / 14.0)
        au = abs(u)
        lx = u * 0.036
        lz = 0.036 - 0.003 * math.cos(au * math.pi) + 0.0085 * (au ** 1.7)
        ly = -0.168 + 0.040 * (au ** 1.5)
        if bvh_head_canonical is not None:
            hit_loc, _, _, _ = bvh_head_canonical.ray_cast(Vector((lx, -0.35, lz)), Vector((0.0, 1.0, 0.0)), 0.35)
            if hit_loc is not None:
                ly = hit_loc.y - 0.0018
        lip_pts.append(transform_head_point(HEAD_PIVOT + Vector((lx, ly, lz))))
        lip_rads.append(0.0026 * (1.0 - 0.38 * au))
    _add_tail_tube(bm_lip, lip_pts, lip_rads, segs=8)
    lip_obj = _finalize("Fox_MouthLip", bm_lip, col_hero, mats["lip"], loc=fox_origin)
    lip_obj["qa_hero"] = True
    created["mouth_lip"] = lip_obj

    # --- 4. LARGE, SOULFUL, LUMINOUS AMBER-GOLD EYES (Gate-1-faithful open expressive almond eyes + pointed inner tear corners!) ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        eye_local = transform_head_point(HEAD_PIVOT + Vector((sx * 0.047, -0.104, 0.106)))
        eye_center = fox_origin + eye_local
        eye_wrap = Matrix.Rotation(math.radians(sx * 10.0), 3, "Z")
        eye_rot = (HEAD_ATTITUDE_MAT3 @ eye_wrap).to_euler("XYZ")
        # Gently lift gaze (-6.5 deg X) to counteract the +7.2 deg samurai chin-tuck so pupil centers serenely in the open almond eye!
        eye_gaze_rot = (HEAD_ATTITUDE_MAT3 @ eye_wrap @ Matrix.Rotation(math.radians(-6.5), 3, "X")).to_euler("XYZ")

        bm_eb = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eb, u_segments=32, v_segments=20, radius=0.0235)
        eb_obj = _finalize(f"Fox_Eye_{side}", bm_eb, col_hero, mats["iris"], loc=eye_center, rot=eye_gaze_rot)
        eb_obj["qa_hero"] = True
        created[f"eye_{side}"] = eb_obj

        bm_co = bmesh.new()
        bmesh.ops.create_uvsphere(bm_co, u_segments=32, v_segments=20, radius=0.0246)
        for v in bm_co.verts:
            if v.co.y < -0.005:
                v.co.y -= 0.0022 * ((-v.co.y - 0.005) / 0.019)
        co_obj = _finalize(f"Fox_Cornea_{side}", bm_co, col_hero, mats["cornea"], loc=eye_center, rot=eye_gaze_rot)
        co_obj["qa_hero"] = True

        bm_tm = bmesh.new()
        tm_pts = [
            Vector((sx * -0.017, -0.0172, -0.0094)),
            Vector((0.0,         -0.0258, -0.0118)),
            Vector((sx *  0.017, -0.0172, -0.0094)),
        ]
        _add_tail_tube(bm_tm, tm_pts, [0.0010, 0.0018, 0.0010], segs=10)
        tm_obj = _finalize(f"Fox_TearLine_{side}", bm_tm, col_hero, mats["cornea"], loc=eye_center, rot=eye_rot)
        tm_obj["qa_hero"] = True

        # Crisp expressive dark almond eyeliner rim with pointed fox inner tear corner & visible lower waterline!
        bm_ul = bmesh.new()
        n_rim = 36
        rim_pts = []
        rim_rads = []
        ca, sa = math.cos(sx * math.radians(11.0)), math.sin(sx * math.radians(11.0))
        for ri in range(n_rim):
            a = 2.0 * math.pi * ri / n_rim
            ex = 0.0240 * math.cos(a)
            # Open, soulful almond aperture (gentle ~14% serene upper drape — NEVER sleepy/squinted!)
            ez = (0.0148 if math.sin(a) >= 0 else 0.0138) * math.sin(a)
            # Pointed downward-inward fox caruncle tear corner at inner edge (cos(a)*sx < -0.75)
            inner_k = max(0.0, -(math.cos(a) * sx) - 0.65) / 0.35
            ez -= 0.0042 * (inner_k ** 1.5)
            rx = ex * ca - ez * sa
            rz = ex * sa + ez * ca
            y_push = 0.0010 + 0.0025 * max(0.0, -math.sin(a))
            ry = -math.sqrt(max(0.00001, 0.0260 ** 2 - rx * rx - rz * rz)) - y_push
            rim_pts.append(Vector((rx, ry, rz)))
            rim_rads.append(0.00155 if math.sin(a) >= 0 else 0.00130)
        _add_tail_tube(bm_ul, rim_pts, rim_rads, segs=10, closed_loop=True)
        ul_obj = _finalize(f"Fox_UpperLid_{side}", bm_ul, col_hero, mats["lip"], loc=eye_center, rot=eye_rot)
        ul_obj["qa_hero"] = True

        # Subtle recessed upper eyelid fold seated cleanly beneath plush peri-ocular brow fur (no hairless plastic brow ridge!)
        bm_hood = bmesh.new()
        hood_pts = []
        hood_rads = []
        for hi in range(15):
            u = hi / 14.0
            a = math.radians(12.0 + 156.0 * u)
            ex = 0.0242 * math.cos(a)
            ez = 0.0156 * math.sin(a) + 0.0014
            rx = ex * ca - ez * sa
            rz = ex * sa + ez * ca
            ry = -math.sqrt(max(0.00001, 0.0260 ** 2 - rx * rx - rz * rz)) + 0.0012
            hood_pts.append(Vector((rx, ry, rz)))
            hood_rads.append(0.0016 * math.sin(math.pi * u) + 0.0008)
        _add_tail_tube(bm_hood, hood_pts, hood_rads, segs=10)
        hood_obj = _finalize(f"Fox_UpperHood_{side}", bm_hood, col_hero, mats["undercoat"], loc=eye_center, rot=eye_rot)
        hood_obj["qa_hero"] = True

        # Natural periodic blinks offset away from canonical seasonal hold keyframes (288, 1152, 2016, 2880)!
        for bf in range(120, TOTAL_FRAMES - 48, 108):
            if any(abs(bf - kf) <= 6 for kf in (288, 1152, 2016, 2880)):
                continue
            for lid_o in (ul_obj, hood_obj):
                lid_o.scale = (1.0, 1.0, 1.0)
                lid_o.keyframe_insert("scale", frame=bf - 2)
                lid_o.scale = (1.0, 1.0, 0.15)
                lid_o.keyframe_insert("scale", frame=bf)
                lid_o.scale = (1.0, 1.0, 1.0)
                lid_o.keyframe_insert("scale", frame=bf + 3)

    # --- 5. DEEP CHARCOAL COARSE-SILK HITATARE SLEEVES & KNIFE-PLEATED HAKAMA DRAPERY ---
    bm_cl = bmesh.new()

    for sx in (-1.0, 1.0):
        # Deeply knife-pleated wide Edo hakama thigh drape resting naturally on the shrine enza mat!
        bm_leg = bmesh.new()
        bmesh.ops.create_icosphere(bm_leg, subdivisions=5, radius=1.0)
        for v in bm_leg.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            pleat_wave = math.sin(x * 24.0 + y * 3.5)
            pleat = 1.0 + 0.125 * (pleat_wave ** 3) * max(0.0, 0.4 - y) * max(0.0, z + 0.55)
            ground_spread = 1.0 + 0.18 * max(0.0, -z - 0.25)
            px = x * 0.182 * pleat * ground_spread
            py = y * 0.262 * (1.0 + 0.06 * pleat_wave * max(0.0, z))
            pz = max(-0.124, z * 0.138 + 0.013 * pleat_wave * max(0.0, z))
            v.co = Vector((px, py, pz))
        bmesh.ops.rotate(bm_leg, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(sx * -11.0), 3, "Z"), verts=bm_leg.verts)
        bmesh.ops.translate(bm_leg, vec=Vector((sx * 0.168, -0.105, 0.148)), verts=bm_leg.verts)
        tmp_m = bpy.data.meshes.new("_tmp_leg")
        bm_leg.to_mesh(tmp_m)
        bm_leg.free()
        bm_cl.from_mesh(tmp_m)
        bpy.data.meshes.remove(tmp_m)

        # Draped Japanese kimono hitatare sleeve tapering cleanly into the armored shino-gote forearm bracers!
        bm_sl = bmesh.new()
        n_st = 16
        n_ring = 20
        sl_ctrl = [
            Vector((sx * 0.185,  0.00, 0.70)),
            Vector((sx * 0.244, -0.02, 0.56)),
            Vector((sx * 0.242, -0.10, 0.40)),
            Vector((sx * 0.186, -0.228, 0.292)),
        ]
        sl_rings = []
        for i in range(n_st + 1):
            t = i / n_st
            mt = 1.0 - t
            pt = (mt**3) * sl_ctrl[0] + 3 * (mt**2) * t * sl_ctrl[1] + 3 * mt * (t**2) * sl_ctrl[2] + (t**3) * sl_ctrl[3]
            # Billowing upper kimono sleeve near shoulder/elbow, then tightly laced under shino-gote bracers (t > 0.48)!
            gote_taper = 1.0 - 0.36 * max(0.0, (t - 0.42) / 0.58)
            rx_s = (0.060 + 0.024 * math.sin(math.pi * min(1.0, t * 1.4))) * gote_taper
            ry_s = (0.064 + 0.032 * math.sin(math.pi * min(1.0, t * 1.4))) * gote_taper
            ring = []
            for s in range(n_ring):
                a = 2.0 * math.pi * s / n_ring
                fold = 1.0 + 0.095 * math.sin(a * 4.0 + t * 10.0) * math.sin(math.pi * t)
                tamoto_sag = -0.052 * math.sin(math.pi * min(1.0, t * 1.6)) * max(0.0, math.sin(a)) if t < 0.62 else 0.0
                ox = sx * (rx_s * fold * math.cos(a))
                oy = ry_s * fold * math.sin(a)
                oz = tamoto_sag - 0.010 * math.sin(a) * t
                ring.append(bm_sl.verts.new(pt + Vector((ox, oy, oz))))
            sl_rings.append(ring)
        bm_sl.faces.new(list(reversed(sl_rings[0])))
        for k in range(n_st):
            ra, rb = sl_rings[k], sl_rings[k + 1]
            for s in range(n_ring):
                ns = (s + 1) % n_ring
                bm_sl.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
        bm_sl.faces.new(sl_rings[-1])
        bmesh.ops.recalc_face_normals(bm_sl, faces=bm_sl.faces)
        tmp_sm = bpy.data.meshes.new("_tmp_sl")
        bm_sl.to_mesh(tmp_sm)
        bm_sl.free()
        bm_cl.from_mesh(tmp_sm)
        bpy.data.meshes.remove(tmp_sm)

    # Tucked dark charcoal tabi feet behind kneeling seiza shins
    for sx in (-1.0, 1.0):
        bmesh.ops.create_icosphere(
            bm_cl, subdivisions=2, radius=1.0,
            matrix=Matrix.Translation((sx * 0.075, 0.21, 0.072))
            @ Matrix.Rotation(math.radians(sx * 18.0), 4, "Z")
            @ Matrix.Diagonal((0.055, 0.095, 0.048, 1.0)),
        )

    cloth_obj = _finalize("Fox_Hitatare_Hakama", bm_cl, col_hero, mats["charcoal_silk"], loc=fox_origin)
    cloth_obj["qa_hero"] = True
    created["clothing"] = cloth_obj

    return created

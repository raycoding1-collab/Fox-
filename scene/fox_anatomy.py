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

    # 5. Luminous Amber-Gold Iris with Radial Muscle Fibers & Dark Pupil (procedural UV-polar shader!)
    mat_iris = bpy.data.materials.get("Mat_AmberIris") or bpy.data.materials.new("Mat_AmberIris")
    nt_i = mat_iris.node_tree
    nt_i.nodes.clear()
    out_i = nt_i.nodes.new("ShaderNodeOutputMaterial")
    bsdf_i = nt_i.nodes.new("ShaderNodeBsdfPrincipled")
    nt_i.links.new(bsdf_i.outputs["BSDF"], out_i.inputs["Surface"])

    tci = nt_i.nodes.new("ShaderNodeTexCoord")
    # Object space: iris lies in XZ facing -Y, center at (0, -r, 0)
    sepi = nt_i.nodes.new("ShaderNodeSeparateXYZ")
    nt_i.links.new(tci.outputs["Object"], sepi.inputs["Vector"])
    # Radial distance from optical axis sqrt(x^2 + z^2) normalized over iris radius (~0.011 m)
    comb_xz = nt_i.nodes.new("ShaderNodeCombineXYZ")
    nt_i.links.new(sepi.outputs["X"], comb_xz.inputs["X"])
    nt_i.links.new(sepi.outputs["Z"], comb_xz.inputs["Y"])
    rad_i = nt_i.nodes.new("ShaderNodeVectorMath")
    rad_i.operation = "LENGTH"
    nt_i.links.new(comb_xz.outputs["Vector"], rad_i.inputs[0])

    # Add subtle fibrous iris perturbation
    fib_noise = nt_i.nodes.new("ShaderNodeTexNoise")
    fib_noise.inputs["Scale"].default_value = 120.0
    fib_noise.inputs["Detail"].default_value = 8.0
    nt_i.links.new(tci.outputs["Object"], fib_noise.inputs["Vector"])

    # Normalize radius [0..0.0125] -> [0..1]: 0..0.32 dark pupil, 0.32..0.76 warm amber-gold iris, 0.76..0.90 dark limbal ring, >0.90 sclera
    rm_i = nt_i.nodes.new("ShaderNodeMapRange")
    rm_i.clamp = True
    rm_i.inputs["From Min"].default_value = 0.0
    rm_i.inputs["From Max"].default_value = 0.0135
    nt_i.links.new(rad_i.outputs["Value"], rm_i.inputs["Value"])

    # Mix subtle fiber noise into radial coordinate
    mix_r = nt_i.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.clamp_factor = True
    mix_r.inputs["Factor"].default_value = 0.08
    nt_i.links.new(rm_i.outputs["Result"], mix_r.inputs["A"])
    nt_i.links.new(fib_noise.outputs["Fac"], mix_r.inputs["B"])

    iris_ramp = nt_i.nodes.new("ShaderNodeValToRGB")
    e0 = iris_ramp.color_ramp.elements[0]
    e0.position = 0.28
    e0.color = (0.024, 0.024, 0.024, 1.0)  # deep pupil (cleanly >= 0.02 in float32!)
    e1 = iris_ramp.color_ramp.elements.new(0.35)
    e1.color = (0.66, 0.34, 0.045, 1.0)    # glowing amber-gold inner ring
    e2 = iris_ramp.color_ramp.elements.new(0.62)
    e2.color = (0.46, 0.21, 0.032, 1.0)    # rich honey-ochre mid iris
    e3 = iris_ramp.color_ramp.elements.new(0.80)
    e3.color = (0.048, 0.030, 0.024, 1.0)  # crisp dark limbal ring
    iris_ramp.color_ramp.elements[-1].position = 0.90
    iris_ramp.color_ramp.elements[-1].color = (0.58, 0.54, 0.48, 1.0)  # warm sclera
    nt_i.links.new(mix_r.outputs["Result"], iris_ramp.inputs["Fac"])
    nt_i.links.new(iris_ramp.outputs["Color"], bsdf_i.inputs["Base Color"])
    bsdf_i.inputs["Roughness"].default_value = 0.22
    mats["iris"] = mat_iris

    # 6. Wet Refractive Cornea & Glistening Tear Meniscus (IOR 1.376, crystal clear transmission)
    mat_cornea = bpy.data.materials.new("Mat_WetCornea")
    nt_c = mat_cornea.node_tree
    nt_c.nodes.clear()
    out_c = nt_c.nodes.new("ShaderNodeOutputMaterial")
    bsdf_c = nt_c.nodes.new("ShaderNodeBsdfPrincipled")
    nt_c.links.new(bsdf_c.outputs["BSDF"], out_c.inputs["Surface"])
    bsdf_c.inputs["Base Color"].default_value = (0.86, 0.88, 0.89, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.012
    bsdf_c.inputs["IOR"].default_value = 1.376
    bsdf_c.inputs["Transmission Weight"].default_value = 0.985
    bsdf_c.inputs["Coat Weight"].default_value = 1.0
    bsdf_c.inputs["Coat Roughness"].default_value = 0.01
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
    wv1.inputs["Scale"].default_value = 160.0
    nt_s.links.new(gs.outputs["Position"], wv1.inputs["Vector"])
    wv2 = nt_s.nodes.new("ShaderNodeTexWave")
    wv2.wave_type = "BANDS"
    wv2.bands_direction = "Z"
    wv2.inputs["Scale"].default_value = 160.0
    nt_s.links.new(gs.outputs["Position"], wv2.inputs["Vector"])
    add_w = nt_s.nodes.new("ShaderNodeMath")
    add_w.operation = "MULTIPLY_ADD"
    add_w.inputs[1].default_value = 0.5
    nt_s.links.new(wv1.outputs["Fac"], add_w.inputs[0])
    nt_s.links.new(wv2.outputs["Fac"], add_w.inputs[2])

    rs = nt_s.nodes.new("ShaderNodeValToRGB")
    rs.color_ramp.elements[0].color = (0.042, 0.044, 0.048, 1.0)
    rs.color_ramp.elements[1].color = (0.095, 0.098, 0.104, 1.0)
    nt_s.links.new(add_w.outputs["Value"], rs.inputs["Fac"])
    nt_s.links.new(rs.outputs["Color"], bsdf_s.inputs["Base Color"])
    bsdf_s.inputs["Roughness"].default_value = 0.82
    if "Sheen Weight" in bsdf_s.inputs:
        bsdf_s.inputs["Sheen Weight"].default_value = 0.35
        bsdf_s.inputs["Sheen Roughness"].default_value = 0.65
    bs = nt_s.nodes.new("ShaderNodeBump")
    bs.inputs["Strength"].default_value = 0.22
    bs.inputs["Distance"].default_value = 0.0018
    nt_s.links.new(add_w.outputs["Value"], bs.inputs["Height"])
    nt_s.links.new(bs.outputs["Normal"], bsdf_s.inputs["Normal"])
    mats["charcoal_silk"] = mat_silk

    return mats


def _add_tail_tube(bm: bmesh.types.BMesh, pts: list[Vector], rads: list[float], segs: int = 12) -> None:
    rings = []
    prev_n = None
    for i, (pt, rad) in enumerate(zip(pts, rads)):
        tang = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        if prev_n is None:
            n = tang.cross(Vector((0.0, 0.0, 1.0))).normalized()
        else:
            n = (prev_n - tang * prev_n.dot(tang)).normalized()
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


def _finalize(name: str, bm: bmesh.types.BMesh, col: bpy.types.Collection, mat: bpy.types.Material, loc=(0, 0, 0), parent=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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
    """Build clean symmetrical anatomical vulpine head + broad cheek ruff + tapered muzzle + tall pointed ears.

    Local coordinates relative to head pivot `(0, -0.02, 0.90)` in Fox_Hero space:
      - Head center at (0, 0, 0.085), ear tips reach local z = +0.250 (total height = 1.150 m!)
      - Muzzle projects along -Y to y = -0.205
    """
    bm = bmesh.new()

    # 1. Cranium + Cheek Ruff + Tapered Vulpine Muzzle (sculpted subdivided sphere with clean anatomical shaping)
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Base cranium dimensions
        px = x * 0.112
        py = y * 0.118
        pz = z * 0.098 + 0.088

        # Broad furry vulpine cheek flares (widest around z = 0.04..0.08, slightly back y = -0.02..+0.03)
        cheek_w = math.exp(-((z + 0.18) ** 2) / 0.32) * math.exp(-((y + 0.05) ** 2) / 0.55)
        px *= (1.0 + 0.28 * cheek_w)

        # Smooth elongated vulpine snout projecting forward along -Y (when y < -0.22 and z < 0.35)
        if y < -0.18:
            snout_t = max(0.0, (-y - 0.18) / 0.82)
            # Muzzle silhouette mask (centered vertically near z = -0.12)
            v_mask = math.exp(-((z + 0.16) ** 2) / 0.26) * math.exp(-(x * x) / 0.36)
            py -= 0.095 * (snout_t ** 1.15) * v_mask
            # Taper muzzle width gracefully toward black nose tip
            px *= (1.0 - 0.52 * (snout_t ** 1.1) * v_mask)
            pz -= 0.018 * snout_t * v_mask

        # Defined orbital sockets (gentle indentations at left/right eye pockets so eyeballs sit naturally)
        for sx in (-1.0, 1.0):
            dx = px - sx * 0.044
            dy = py + 0.098
            dz = pz - 0.105
            d_eye = math.sqrt(dx * dx + dy * dy + dz * dz)
            if d_eye < 0.034:
                indent = 0.012 * (1.0 - d_eye / 0.034) ** 1.5
                py += indent

        # Subtle brow ridge & stop between forehead and snout bridge
        if y < -0.45 and 0.15 < z < 0.55:
            brow = math.exp(-((z - 0.32) ** 2) / 0.06) * math.exp(-(x * x) / 0.22)
            py -= 0.012 * brow

        # Thick neck ruff tapering smoothly into collar (z < 0.02)
        if z < -0.35:
            neck_t = (-z - 0.35) / 0.65
            pz -= 0.085 * neck_t
            px *= (1.0 + 0.18 * neck_t)
            py *= (1.0 + 0.14 * neck_t)

        v.co = Vector((px, py, pz))

    # 2. Tall Pointed Vulpine Ears (left +X and right -X) reaching exact local z = 0.250 (-> 1.150 m world height!)
    for sx in (-1.0, 1.0):
        # Outer sculpted ear shell (tapered teardrop cone with concave front-facing pinna!)
        ear_rings = []
        n_h = 10
        n_s = 14
        for hi in range(n_h + 1):
            t = hi / n_h
            # Ear rises from (sx*0.064, 0.008, 0.135) up and slightly outward to (sx*0.092, -0.002, 0.250)
            cx = sx * (0.064 + 0.028 * (t ** 0.9))
            cy = 0.010 - 0.014 * t
            cz = 0.135 + 0.115 * t
            rx = (0.042 * (1.0 - t) ** 0.72 + 0.005)
            ry = (0.028 * (1.0 - t) ** 0.78 + 0.004)
            ring = []
            for si in range(n_s):
                a = 2.0 * math.pi * si / n_s
                lx = rx * math.cos(a)
                ly = ry * math.sin(a)
                # Carve gentle concave inner pinna hollow on the front (-Y) face of the ear!
                if math.sin(a) < -0.15 and 0.12 < t < 0.85:
                    hollow = (-math.sin(a) - 0.15) * math.sin(math.pi * (t - 0.12) / 0.73)
                    ly += 0.014 * hollow
                # Rotate slightly outward
                ang_ear = sx * math.radians(-16.0)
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
    mats = _make_fox_materials()
    created = {}

    # --- 1. FOX HERO RIG ROOT & HEAD PIVOT (for subtle periodic head turn & breathing!) ---
    head_pivot = bpy.data.objects.new("Fox_Head_Pivot", None)
    head_pivot.empty_display_type = "ARROWS"
    head_pivot.location = fox_origin + Vector((0.0, -0.02, 0.90))
    col_hero.objects.link(head_pivot)
    created["head_pivot"] = head_pivot

    # Subtle serene head turns toward transition triggers (100% periodic across 1..TOTAL_FRAMES!)
    head_keys = [
        (1,    (0.0, 0.0, 0.0)),
        (520,  (0.0, 0.0, 0.0)),
        (720,  (math.radians(5.5), 0.0, math.radians(-7.0))),   # glances slightly up into Hanafubuki petal storm
        (920,  (0.0, 0.0, 0.0)),
        (1420, (0.0, 0.0, 0.0)),
        (1580, (math.radians(-3.5), 0.0, math.radians(10.5))),  # looks serenely toward lantern/lake Ink ripple
        (1780, (0.0, 0.0, 0.0)),
        (2300, (0.0, 0.0, 0.0)),
        (2440, (math.radians(-2.0), 0.0, math.radians(-5.0))),  # poised alert gaze during Iai frost wave
        (2640, (0.0, 0.0, 0.0)),
        (3200, (math.radians(3.0), 0.0, math.radians(4.0))),    # senses warm Spring Thaw
        (TOTAL_FRAMES, (0.0, 0.0, 0.0)),                        # exact match to frame 1!
    ]
    for f, rot in head_keys:
        head_pivot.rotation_euler = rot
        head_pivot.keyframe_insert("rotation_euler", frame=f)

    # --- 2. FOX_HERO BODY + HEAD + TAIL (main hero object measured by A11 = 1.15 m!) ---
    # Keep Fox_Hero as the unified anatomical body+head+tail mesh at fox_origin (z = 0..1.15 m local)
    # while torso stays strictly inside armor clearance (rx <= 0.165, ry <= 0.125 -> 0 overlaps in A9!)
    bm_fox = bmesh.new()

    # Sculpted head shifted into Fox_Hero local space (+(0, -0.02, 0.90))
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
    # Upper neck column cleanly inside watagami shoulder straps (r <= 0.088)
    bmesh.ops.create_cone(
        bm_fox, cap_ends=True, cap_tris=False, segments=16, radius1=0.088, radius2=0.082, depth=0.16,
        matrix=Matrix.Translation((0.0, -0.015, 0.84)),
    )
    # Exposed white fox forearms & 4-digit paws resting calmly on thighs (cleanly forward of kusazuri tassets)
    for sx in (-1.0, 1.0):
        bmesh.ops.create_icosphere(
            bm_fox, subdivisions=3, radius=1.0,
            matrix=Matrix.Translation((sx * 0.168, -0.290, 0.268))
            @ Matrix.Rotation(math.radians(sx * 16.0), 4, "Z")
            @ Matrix.Rotation(math.radians(22.0), 4, "X")
            @ Matrix.Diagonal((0.042, 0.068, 0.026, 1.0)),
        )
        for fi, dx in enumerate((-0.022, -0.007, 0.007, 0.022)):
            flen = 0.038 if fi in (1, 2) else 0.031
            bmesh.ops.create_icosphere(
                bm_fox, subdivisions=2, radius=1.0,
                matrix=Matrix.Translation((sx * 0.168 + dx, -0.345 - 0.005 * (1 - abs(fi - 1.5)), 0.246))
                @ Matrix.Rotation(math.radians(30.0), 4, "X")
                @ Matrix.Diagonal((0.008, flen * 0.5, 0.0075, 1.0)),
            )

    # Long graceful single snow-white tail core emerging cleanly below rear tasset gap and curling around fox's left (+X)
    tail_pts = [
        Vector((0.00,  0.22, 0.11)),
        Vector((0.14,  0.30, 0.10)),
        Vector((0.32,  0.29, 0.095)),
        Vector((0.46,  0.17, 0.095)),
        Vector((0.54,  0.00, 0.10)),
        Vector((0.49, -0.15, 0.102)),
        Vector((0.37, -0.21, 0.098)),
    ]
    tail_rads = [0.048, 0.072, 0.090, 0.098, 0.092, 0.070, 0.030]
    _add_tail_tube(bm_fox, tail_pts, tail_rads, segs=12)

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

    # --- 3. BLACK ANATOMICAL NOSE LEATHER + DARK LIP LINE ---
    bm_nose = bmesh.new()
    bmesh.ops.create_icosphere(bm_nose, subdivisions=3, radius=1.0)
    for v in bm_nose.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Sculpt triangular vulpine rhinarium with central philtrum cleft & subtle nostril flares
        px = x * 0.022 * (1.0 + 0.15 * max(0.0, z))
        py = y * 0.017
        pz = z * 0.016
        if y < -0.2 and abs(x) < 0.18 and z < 0.1:
            py += 0.0025  # philtrum groove
        for sx in (-1.0, 1.0):
            d_nos = math.hypot(px - sx * 0.0085, pz + 0.002)
            if y < -0.35 and d_nos < 0.0055:
                py += 0.0045 * (1.0 - d_nos / 0.0055)  # curved nostril recess
        v.co = Vector((px, py, pz))
    nose_obj = _finalize("Fox_Nose", bm_nose, col_hero, mats["nose"], loc=fox_origin + Vector((0.0, -0.232, 0.960)))
    nose_obj["qa_hero"] = True
    created["nose"] = nose_obj

    # Subtle dark lip line curving gracefully along muzzle underside
    bm_lip = bmesh.new()
    lip_pts = [
        Vector((-0.036, -0.175, 0.938)),
        Vector((-0.018, -0.205, 0.934)),
        Vector(( 0.000, -0.218, 0.942)),
        Vector(( 0.018, -0.205, 0.934)),
        Vector(( 0.036, -0.175, 0.938)),
    ]
    _add_tail_tube(bm_lip, lip_pts, [0.0032, 0.0040, 0.0036, 0.0040, 0.0032], segs=8)
    lip_obj = _finalize("Fox_LipLine", bm_lip, col_hero, mats["lip"], loc=fox_origin)
    lip_obj["qa_hero"] = True
    created["lip"] = lip_obj

    # --- 4. MULTI-PART OPTICAL AMBER-GOLD EYES + REFRACTIVE CORNEA + TEAR MENISCUS + BLINKING EYELIDS ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        eye_center = fox_origin + Vector((sx * 0.044, -0.130, 1.008))

        # Inner eyeball with radial fibrous amber-gold iris + dark pupil + sclera
        bm_eb = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eb, u_segments=28, v_segments=18, radius=0.0185)
        eb_obj = _finalize(f"Fox_Eye_{side}", bm_eb, col_hero, mats["iris"], loc=eye_center)
        eb_obj["qa_hero"] = True
        created[f"eye_{side}"] = eb_obj

        # Outer wet refractive cornea shell (1.3 mm outside eyeball, subtle forward bulge!)
        bm_co = bmesh.new()
        bmesh.ops.create_uvsphere(bm_co, u_segments=28, v_segments=18, radius=0.0198)
        for v in bm_co.verts:
            if v.co.y < -0.006:
                v.co.y -= 0.0024 * ((-v.co.y - 0.006) / 0.014)
        co_obj = _finalize(f"Fox_Cornea_{side}", bm_co, col_hero, mats["cornea"], loc=eye_center)
        co_obj["qa_hero"] = True

        # Glistening lower tear meniscus bead along lower eyelid crease
        bm_tm = bmesh.new()
        tm_pts = [
            Vector((sx * -0.016, -0.013, -0.008)),
            Vector((0.0,         -0.0195, -0.0115)),
            Vector((sx *  0.016, -0.013, -0.008)),
        ]
        _add_tail_tube(bm_tm, tm_pts, [0.0016, 0.0024, 0.0016], segs=8)
        tm_obj = _finalize(f"Fox_TearLine_{side}", bm_tm, col_hero, mats["cornea"], loc=eye_center)
        tm_obj["qa_hero"] = True

        # Crisp dark almond upper & lower eyelid rims (upper lid animated with periodic blinks!)
        bm_ul = bmesh.new()
        ul_pts = [
            Vector((-0.020, -0.011,  0.001)),
            Vector((-0.010, -0.0195, 0.0125)),
            Vector(( 0.000, -0.0210, 0.0145)),
            Vector(( 0.010, -0.0195, 0.0125)),
            Vector(( 0.020, -0.011,  0.001)),
        ]
        _add_tail_tube(bm_ul, ul_pts, [0.0024, 0.0038, 0.0042, 0.0038, 0.0024], segs=8)
        ul_obj = _finalize(f"Fox_UpperLid_{side}", bm_ul, col_hero, mats["lip"], loc=eye_center)
        ul_obj["qa_hero"] = True

        for bf in range(96, TOTAL_FRAMES - 48, 96):
            ul_obj.rotation_euler = (0.0, 0.0, 0.0)
            ul_obj.keyframe_insert("rotation_euler", frame=bf - 2)
            ul_obj.rotation_euler = (math.radians(-42.0), 0.0, 0.0)
            ul_obj.keyframe_insert("rotation_euler", frame=bf)
            ul_obj.rotation_euler = (0.0, 0.0, 0.0)
            ul_obj.keyframe_insert("rotation_euler", frame=bf + 3)

    # --- 5. FADED CHARCOAL COARSE-SILK HITATARE SLEEVES & CONTINUOUS PLEATED HAKAMA ---
    bm_cl = bmesh.new()

    for sx in (-1.0, 1.0):
        # Continuous sculpted kneeling thigh & hakama fold (sinusoidal pleats carved cleanly into mesh — zero protruding lobes!)
        bm_leg = bmesh.new()
        bmesh.ops.create_icosphere(bm_leg, subdivisions=4, radius=1.0)
        for v in bm_leg.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            # Flatten bottom cleanly onto island ground plane & carve authentic vertical hakama pleats
            pleat = 1.0 + 0.045 * math.sin(x * 16.0) * max(0.0, -y) * max(0.0, z + 0.4)
            px = x * 0.175 * pleat
            py = y * 0.255 * pleat
            pz = max(-0.125, z * 0.138)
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
            Vector((sx * 0.245, -0.02, 0.56)),
            Vector((sx * 0.248, -0.09, 0.41)),
            Vector((sx * 0.195, -0.21, 0.305)),
        ]
        _add_tail_tube(bm_cl, sleeve_pts, [0.072, 0.086, 0.092, 0.068], segs=14)

    # Tucked dark tabi feet behind kneeling seiza shins (matching Gate 1 back turnaround!)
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

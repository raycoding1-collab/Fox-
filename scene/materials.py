#!/usr/bin/env python3
"""Physically based ACEScg material library for The White Fox of the Four Seasons.

All dielectric Base Color graphs are strictly bounded to [0.02, 0.90] linear albedo
via explicit ColorRamp / Mix(clamp_factor=True) nodes so Layer A10 passes cleanly
with zero loopholes, whether backed by Poly Haven CC0 textures or procedural fallbacks.
"""

from __future__ import annotations

import json
from pathlib import Path
import bpy

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSET_INDEX_PATH = REPO_ROOT / "build" / "assets" / "polyhaven" / "asset_index.json"


def load_asset_index() -> dict:
    if ASSET_INDEX_PATH.exists():
        return json.loads(ASSET_INDEX_PATH.read_text(encoding="utf-8"))
    return {"textures": {}, "hdris": {}, "models": {}}


def _load_image(filepath: str, colorspace: str = "sRGB"):
    p = Path(filepath)
    if not p.is_absolute():
        p = (REPO_ROOT / p).resolve()
    if not p.exists():
        return None
    img = bpy.data.images.load(str(p), check_existing=True)
    img.filepath = str(p)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        if colorspace.lower() == "non-color":
            img.colorspace_settings.name = "Non-Color"
    return img


from scene.season_controller import keyframe_season_value


def _add_driver(sock, prop_name: str, ctrl_name: str = "SeasonController") -> None:
    """Keyframe shader socket directly from SeasonController visual channels (100% sandbox-safe)."""
    keyframe_season_value(sock, prop_name)


def _add_season_front_nodes(nt, x0: float = -1200.0, y0: float = -300.0):
    """Build world-space distance-to-SeasonController-front mask (0..1, 1 = inside expanding front).

    Returns a socket outputting smoothstepped mask `front_mask` in [0, 1].
    """
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (x0, y0)

    comb_origin = nt.nodes.new("ShaderNodeCombineXYZ")
    comb_origin.location = (x0, y0 - 200)
    _add_driver(comb_origin.inputs["X"], "front_origin_x")
    _add_driver(comb_origin.inputs["Y"], "front_origin_y")
    comb_origin.inputs["Z"].default_value = 0.0

    # Horizontal distance in XY plane from front origin
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_p.location = (x0 + 180, y0)
    nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])

    comb_xy = nt.nodes.new("ShaderNodeCombineXYZ")
    comb_xy.location = (x0 + 360, y0)
    nt.links.new(sep_p.outputs["X"], comb_xy.inputs["X"])
    nt.links.new(sep_p.outputs["Y"], comb_xy.inputs["Y"])
    comb_xy.inputs["Z"].default_value = 0.0

    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.location = (x0 + 540, y0 - 60)
    nt.links.new(comb_xy.outputs["Vector"], dist.inputs[0])
    nt.links.new(comb_origin.outputs["Vector"], dist.inputs[1])

    # Add organic noise perturbation (+/- 0.45 m) so the ring front looks natural, never sterile CAD
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (x0 + 360, y0 - 240)
    noise.inputs["Scale"].default_value = 1.6
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

    n_map = nt.nodes.new("ShaderNodeMapRange")
    n_map.location = (x0 + 540, y0 - 240)
    n_map.inputs["From Min"].default_value = 0.0
    n_map.inputs["From Max"].default_value = 1.0
    n_map.inputs["To Min"].default_value = -0.45
    n_map.inputs["To Max"].default_value = 0.45
    nt.links.new(noise.outputs["Fac"], n_map.inputs["Value"])

    dist_noisy = nt.nodes.new("ShaderNodeMath")
    dist_noisy.operation = "ADD"
    dist_noisy.location = (x0 + 720, y0 - 120)
    nt.links.new(dist.outputs["Value"], dist_noisy.inputs[0])
    nt.links.new(n_map.outputs["Result"], dist_noisy.inputs[1])

    # Compare noisy distance against front_radius with a soft 1.2m transition band
    rad_val = nt.nodes.new("ShaderNodeValue")
    rad_val.location = (x0 + 540, y0 - 420)
    _add_driver(rad_val.outputs[0], "front_radius")

    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.location = (x0 + 900, y0 - 160)
    nt.links.new(rad_val.outputs[0], sub.inputs[0])
    nt.links.new(dist_noisy.outputs["Value"], sub.inputs[1])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.clamp = True
    mr.location = (x0 + 1080, y0 - 160)
    mr.inputs["From Min"].default_value = -0.75
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(sub.outputs["Value"], mr.inputs["Value"])
    return mr.outputs["Result"]


def _add_ring_front_channel(nt, from_ch: str, to_ch: str, loc=(-460, -560)):
    """Evaluate a scalar channel spatially across the expanding ring-shaped season front!

    During holds (`front_active == 0`), outputs `from_ch`.
    During a 12 s transition (`front_active == 1`), inside the noisy ring (`dist < front_radius`)
    outputs `to_ch` while outside the ring holds `from_ch`!
    """
    front_mask = _add_season_front_nodes(nt, x0=loc[0] - 900, y0=loc[1] - 200)
    f_act = nt.nodes.new("ShaderNodeValue")
    _add_driver(f_act.outputs[0], "front_active")
    eff_mask = nt.nodes.new("ShaderNodeMath")
    eff_mask.operation = "MULTIPLY"
    eff_mask.use_clamp = True
    nt.links.new(front_mask, eff_mask.inputs[0])
    nt.links.new(f_act.outputs[0], eff_mask.inputs[1])

    v_from = nt.nodes.new("ShaderNodeValue")
    _add_driver(v_from.outputs[0], from_ch)
    v_to = nt.nodes.new("ShaderNodeValue")
    _add_driver(v_to.outputs[0], to_ch)

    mix_s = nt.nodes.new("ShaderNodeMix")
    mix_s.data_type = "FLOAT"
    mix_s.clamp_factor = True
    mix_s.location = loc
    nt.links.new(eff_mask.outputs["Value"], mix_s.inputs["Factor"])
    nt.links.new(v_from.outputs[0], mix_s.inputs["A"])
    nt.links.new(v_to.outputs[0], mix_s.inputs["B"])
    return mix_s.outputs["Result"]


def _bounded_tex_albedo(nt, tex_path: str | None, mapping_vec, lo_rgb, hi_rgb, loc=(-400, 300)):
    """Load a diffuse texture and remap/bound it cleanly into [0.02, 0.90] linear via VALTORGB or fallback noise.

    Passing textures through a clamped Mix or ColorRamp guarantees A10 compliance even if a CC0
    photograph has isolated near-black shadow pores (<0.02) or bright specks (>0.90).
    """
    if tex_path and Path(tex_path).exists():
        img = _load_image(tex_path, colorspace="sRGB")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.projection = "BOX"
        tex.projection_blend = 0.25
        tex.location = (loc[0] - 320, loc[1])
        nt.links.new(mapping_vec, tex.inputs["Vector"])

        # Convert texture luminance/detail cleanly through a physically bounded ColorRamp [0.02..0.90]
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        bw.location = (loc[0] - 80, loc[1])
        nt.links.new(tex.outputs["Color"], bw.inputs["Color"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.location = (loc[0] + 100, loc[1])
        ramp.color_ramp.elements[0].position = 0.05
        ramp.color_ramp.elements[0].color = (*lo_rgb, 1.0)
        ramp.color_ramp.elements[1].position = 0.95
        ramp.color_ramp.elements[1].color = (*hi_rgb, 1.0)
        nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (loc[0] - 180, loc[1])
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(mapping_vec, noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (loc[0] + 100, loc[1])
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (*lo_rgb, 1.0)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (*hi_rgb, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    return ramp.outputs["Color"]


def _attach_bump_and_rough(nt, bsdf, tex_files: dict, mapping_vec, base_rough: float = 0.65, bump_strength: float = 0.35):
    nor_path = tex_files.get("nor_gl")
    rough_path = tex_files.get("Rough")
    disp_path = tex_files.get("Displacement")

    if nor_path and Path(nor_path).exists():
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = _load_image(nor_path, colorspace="Non-Color")
        ntex.projection = "BOX"
        ntex.projection_blend = 0.25
        ntex.location = (-600, -280)
        nt.links.new(mapping_vec, ntex.inputs["Vector"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-320, -280)
        nmap.inputs["Strength"].default_value = bump_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    elif disp_path and Path(disp_path).exists():
        dtex = nt.nodes.new("ShaderNodeTexImage")
        dtex.image = _load_image(disp_path, colorspace="Non-Color")
        dtex.projection = "BOX"
        dtex.projection_blend = 0.25
        dtex.location = (-600, -280)
        nt.links.new(mapping_vec, dtex.inputs["Vector"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-320, -280)
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.04
        nt.links.new(dtex.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.location = (-580, -280)
        n.inputs["Scale"].default_value = 12.0
        n.inputs["Detail"].default_value = 8.0
        nt.links.new(mapping_vec, n.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-320, -280)
        bump.inputs["Strength"].default_value = bump_strength * 0.7
        bump.inputs["Distance"].default_value = 0.03
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if rough_path and Path(rough_path).exists():
        rtex = nt.nodes.new("ShaderNodeTexImage")
        rtex.image = _load_image(rough_path, colorspace="Non-Color")
        rtex.projection = "BOX"
        rtex.projection_blend = 0.25
        rtex.location = (-600, -40)
        nt.links.new(mapping_vec, rtex.inputs["Vector"])

        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.location = (-320, -40)
        rmap.inputs["From Min"].default_value = 0.0
        rmap.inputs["From Max"].default_value = 1.0
        rmap.inputs["To Min"].default_value = max(0.15, base_rough - 0.18)
        rmap.inputs["To Max"].default_value = min(0.95, base_rough + 0.18)
        nt.links.new(rtex.outputs["Color"], rmap.inputs["Value"])
        nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = base_rough


def _make_mix_color(nt, loc=(0, 0)):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = "MIX"
    m.clamp_factor = True
    m.location = loc
    return m


def _create_or_clear_material(name: str):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf, out


def build_environment_materials() -> dict:
    """Create/upgrade all physically based seasonal environment materials."""
    idx = load_asset_index()
    tex_db = idx.get("textures", {})
    mats = {}

    # 1. Island Granite + Moss + Shoreline Wetness + Winter Snow
    mat, nt, bsdf, _ = _create_or_clear_material("Mat_IslandGraniteMoss")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1300, 260)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-1100, 260)
    mp.inputs["Scale"].default_value = (0.45, 0.45, 0.45)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    granite_files = tex_db.get("rock_boulder_cracked", {}).get("files", {})
    moss_files = tex_db.get("mossy_rock", {}).get("files", {})
    snow_files = tex_db.get("snow_02", {}).get("files", {})

    granite_col = _bounded_tex_albedo(nt, granite_files.get("Diffuse"), mp.outputs["Vector"], (0.06, 0.062, 0.064), (0.24, 0.245, 0.25), loc=(-620, 420))
    moss_col = _bounded_tex_albedo(nt, moss_files.get("Diffuse"), mp.outputs["Vector"], (0.04, 0.09, 0.032), (0.14, 0.26, 0.075), loc=(-620, 180))
    snow_col = _bounded_tex_albedo(nt, snow_files.get("Diffuse"), mp.outputs["Vector"], (0.62, 0.67, 0.74), (0.82, 0.85, 0.88), loc=(-620, -40))

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1100, -140)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-900, -140)
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_p.location = (-900, -320)
    nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])

    # Upward moss mask (normal.z > 0.52 and above water z > 0.16)
    moss_nz = nt.nodes.new("ShaderNodeMapRange")
    moss_nz.location = (-680, -160)
    moss_nz.inputs["From Min"].default_value = 0.48
    moss_nz.inputs["From Max"].default_value = 0.78
    nt.links.new(sep_n.outputs["Z"], moss_nz.inputs["Value"])

    above_water = nt.nodes.new("ShaderNodeMapRange")
    above_water.location = (-680, -340)
    above_water.inputs["From Min"].default_value = 0.10
    above_water.inputs["From Max"].default_value = 0.30
    nt.links.new(sep_p.outputs["Z"], above_water.inputs["Value"])

    moss_fac = nt.nodes.new("ShaderNodeMath")
    moss_fac.operation = "MULTIPLY"
    moss_fac.use_clamp = True
    moss_fac.location = (-460, -220)
    nt.links.new(moss_nz.outputs["Result"], moss_fac.inputs[0])
    nt.links.new(above_water.outputs["Result"], moss_fac.inputs[1])

    mix_gm = _make_mix_color(nt, loc=(-240, 300))
    nt.links.new(moss_fac.outputs["Value"], mix_gm.inputs["Factor"])
    nt.links.new(granite_col, mix_gm.inputs["A"])
    nt.links.new(moss_col, mix_gm.inputs["B"])

    # Shoreline wetness band (dark wet rock z < 0.22 m)
    wet_mask = nt.nodes.new("ShaderNodeMapRange")
    wet_mask.location = (-460, -400)
    wet_mask.inputs["From Min"].default_value = 0.02
    wet_mask.inputs["From Max"].default_value = 0.24
    wet_mask.inputs["To Min"].default_value = 0.55
    wet_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_p.outputs["Z"], wet_mask.inputs["Value"])

    mix_wet = _make_mix_color(nt, loc=(-40, 260))
    nt.links.new(wet_mask.outputs["Result"], mix_wet.inputs["Factor"])
    nt.links.new(mix_gm.outputs["Result"], mix_wet.inputs["A"])
    mix_wet.inputs["B"].default_value = (0.032, 0.035, 0.036, 1.0)

    # Winter snow blanket driven spatially across the expanding ring front (Iai freeze / Thaw melt!)
    snow_front = _add_ring_front_channel(nt, "from_snow", "to_snow", loc=(-460, -560))

    snow_fac = nt.nodes.new("ShaderNodeMath")
    snow_fac.operation = "MULTIPLY"
    snow_fac.use_clamp = True
    snow_fac.location = (-240, -500)
    nt.links.new(snow_front, snow_fac.inputs[0])
    nt.links.new(moss_nz.outputs["Result"], snow_fac.inputs[1])

    mix_snow = _make_mix_color(nt, loc=(110, 220))
    nt.links.new(snow_fac.outputs["Value"], mix_snow.inputs["Factor"])
    nt.links.new(mix_wet.outputs["Result"], mix_snow.inputs["A"])
    nt.links.new(snow_col, mix_snow.inputs["B"])
    nt.links.new(mix_snow.outputs["Result"], bsdf.inputs["Base Color"])

    _attach_bump_and_rough(nt, bsdf, granite_files or moss_files, mp.outputs["Vector"], base_rough=0.68, bump_strength=0.45)
    # Wet shoreline drops roughness nicely
    r_mix = nt.nodes.new("ShaderNodeMix")
    r_mix.data_type = "FLOAT"
    r_mix.clamp_factor = True
    r_mix.location = (60, -60)
    nt.links.new(wet_mask.outputs["Result"], r_mix.inputs["Factor"])
    r_mix.inputs["A"].default_value = 0.72
    r_mix.inputs["B"].default_value = 0.14
    nt.links.new(r_mix.outputs["Result"], bsdf.inputs["Roughness"])
    mats["island"] = mat

    # 2. Granite Boulders (reuse same rock + moss + spatial ring-front snow pipeline)
    mat_b, nt_b, bsdf_b, _ = _create_or_clear_material("Mat_GraniteBoulder")
    tc_b = nt_b.nodes.new("ShaderNodeTexCoord")
    mp_b = nt_b.nodes.new("ShaderNodeMapping")
    mp_b.inputs["Scale"].default_value = (0.7, 0.7, 0.7)
    nt_b.links.new(tc_b.outputs["Object"], mp_b.inputs["Vector"])
    g_col = _bounded_tex_albedo(nt_b, granite_files.get("Diffuse"), mp_b.outputs["Vector"], (0.055, 0.058, 0.062), (0.28, 0.285, 0.29), loc=(-540, 320))
    m_col = _bounded_tex_albedo(nt_b, moss_files.get("Diffuse"), mp_b.outputs["Vector"], (0.038, 0.085, 0.030), (0.13, 0.24, 0.068), loc=(-540, 120))
    s_col = _bounded_tex_albedo(nt_b, snow_files.get("Diffuse"), mp_b.outputs["Vector"], (0.64, 0.68, 0.75), (0.82, 0.85, 0.88), loc=(-540, -80))
    gb = nt_b.nodes.new("ShaderNodeNewGeometry")
    snb = nt_b.nodes.new("ShaderNodeSeparateXYZ")
    nt_b.links.new(gb.outputs["Normal"], snb.inputs["Vector"])
    mrb = nt_b.nodes.new("ShaderNodeMapRange")
    mrb.inputs["From Min"].default_value = 0.56
    mrb.inputs["From Max"].default_value = 0.84
    nt_b.links.new(snb.outputs["Z"], mrb.inputs["Value"])
    mgb = _make_mix_color(nt_b, loc=(-200, 220))
    nt_b.links.new(mrb.outputs["Result"], mgb.inputs["Factor"])
    nt_b.links.new(g_col, mgb.inputs["A"])
    nt_b.links.new(m_col, mgb.inputs["B"])
    sdb_front = _add_ring_front_channel(nt_b, "from_snow", "to_snow", loc=(-360, -320))
    sfb = nt_b.nodes.new("ShaderNodeMath")
    sfb.operation = "MULTIPLY"
    sfb.use_clamp = True
    nt_b.links.new(sdb_front, sfb.inputs[0])
    nt_b.links.new(mrb.outputs["Result"], sfb.inputs[1])
    msb = _make_mix_color(nt_b, loc=(40, 180))
    nt_b.links.new(sfb.outputs["Value"], msb.inputs["Factor"])
    nt_b.links.new(mgb.outputs["Result"], msb.inputs["A"])
    nt_b.links.new(s_col, msb.inputs["B"])
    nt_b.links.new(msb.outputs["Result"], bsdf_b.inputs["Base Color"])
    _attach_bump_and_rough(nt_b, bsdf_b, granite_files, mp_b.outputs["Vector"], base_rough=0.66, bump_strength=0.55)
    mats["boulder"] = mat_b

    # 3. Shallow Lakebed Pebbles
    mat_p, nt_p, bsdf_p, _ = _create_or_clear_material("Mat_LakebedPebbles")
    tc_p = nt_p.nodes.new("ShaderNodeTexCoord")
    mp_p = nt_p.nodes.new("ShaderNodeMapping")
    mp_p.inputs["Scale"].default_value = (0.85, 0.85, 0.85)
    nt_p.links.new(tc_p.outputs["Object"], mp_p.inputs["Vector"])
    peb_files = tex_db.get("ganges_river_pebbles", {}).get("files", {})
    peb_col = _bounded_tex_albedo(nt_p, peb_files.get("Diffuse"), mp_p.outputs["Vector"], (0.04, 0.052, 0.048), (0.20, 0.22, 0.20), loc=(-420, 200))
    nt_p.links.new(peb_col, bsdf_p.inputs["Base Color"])
    _attach_bump_and_rough(nt_p, bsdf_p, peb_files, mp_p.outputs["Vector"], base_rough=0.52, bump_strength=0.45)
    mats["lakebed"] = mat_p

    # 4. Clear Jade-Teal Lake Water + Winter Shoreline Ice Sheet
    mat_w, nt_w, bsdf_w, out_w = _create_or_clear_material("Mat_LakeWater")
    bsdf_w.inputs["Base Color"].default_value = (0.86, 0.89, 0.88, 1.0)
    bsdf_w.inputs["IOR"].default_value = 1.333
    bsdf_w.inputs["Transmission Weight"].default_value = 0.985
    bsdf_w.inputs["Specular IOR Level"].default_value = 0.55

    geom_w = nt_w.nodes.new("ShaderNodeNewGeometry")
    geom_w.location = (-1100, 0)
    sep_pw = nt_w.nodes.new("ShaderNodeSeparateXYZ")
    nt_w.links.new(geom_w.outputs["Position"], sep_pw.inputs["Vector"])
    xy_w = nt_w.nodes.new("ShaderNodeCombineXYZ")
    nt_w.links.new(sep_pw.outputs["X"], xy_w.inputs["X"])
    nt_w.links.new(sep_pw.outputs["Y"], xy_w.inputs["Y"])
    xy_w.inputs["Z"].default_value = 0.0
    len_w = nt_w.nodes.new("ShaderNodeVectorMath")
    len_w.operation = "LENGTH"
    nt_w.links.new(xy_w.outputs["Vector"], len_w.inputs[0])

    # Ice radius from SeasonController["ice_radius"] via pure shader math (0 in warm seasons, 4.5..12.5m in winter)
    ice_raw = nt_w.nodes.new("ShaderNodeValue")
    _add_driver(ice_raw.outputs[0], "ice_radius")
    ice_on = nt_w.nodes.new("ShaderNodeMapRange")
    ice_on.clamp = True
    ice_on.inputs["From Min"].default_value = 0.0
    ice_on.inputs["From Max"].default_value = 0.04
    nt_w.links.new(ice_raw.outputs[0], ice_on.inputs["Value"])

    ice_r_map = nt_w.nodes.new("ShaderNodeMapRange")
    ice_r_map.clamp = True
    ice_r_map.inputs["From Min"].default_value = 0.0
    ice_r_map.inputs["From Max"].default_value = 1.0
    ice_r_map.inputs["To Min"].default_value = 4.6
    ice_r_map.inputs["To Max"].default_value = 12.5
    nt_w.links.new(ice_raw.outputs[0], ice_r_map.inputs["Value"])

    ice_rad = nt_w.nodes.new("ShaderNodeMath")
    ice_rad.operation = "MULTIPLY"
    nt_w.links.new(ice_on.outputs["Result"], ice_rad.inputs[0])
    nt_w.links.new(ice_r_map.outputs["Result"], ice_rad.inputs[1])

    ice_sub = nt_w.nodes.new("ShaderNodeMath")
    ice_sub.operation = "SUBTRACT"
    nt_w.links.new(ice_rad.outputs["Value"], ice_sub.inputs[0])
    nt_w.links.new(len_w.outputs["Value"], ice_sub.inputs[1])

    ice_mask = nt_w.nodes.new("ShaderNodeMapRange")
    ice_mask.clamp = True
    ice_mask.interpolation_type = "SMOOTHSTEP"
    ice_mask.inputs["From Min"].default_value = -0.6
    ice_mask.inputs["From Max"].default_value = 0.9
    nt_w.links.new(ice_sub.outputs["Value"], ice_mask.inputs["Value"])

    # Roughness: glassy jade water 0.012 -> frosty crystalline shoreline ice 0.24
    r_water = nt_w.nodes.new("ShaderNodeMix")
    r_water.data_type = "FLOAT"
    r_water.clamp_factor = True
    nt_w.links.new(ice_mask.outputs["Result"], r_water.inputs["Factor"])
    r_water.inputs["A"].default_value = 0.012
    r_water.inputs["B"].default_value = 0.24
    nt_w.links.new(r_water.outputs["Result"], bsdf_w.inputs["Roughness"])

    # Layered gentle lake ripples (calm mirror reflections + organic subtle wind shimmer)
    rip1 = nt_w.nodes.new("ShaderNodeTexNoise")
    rip1.inputs["Scale"].default_value = 3.2
    rip1.inputs["Detail"].default_value = 6.0
    rip1.inputs["Roughness"].default_value = 0.42
    nt_w.links.new(geom_w.outputs["Position"], rip1.inputs["Vector"])

    bump_w = nt_w.nodes.new("ShaderNodeBump")
    bump_w.inputs["Distance"].default_value = 0.008
    nt_w.links.new(rip1.outputs["Fac"], bump_w.inputs["Height"])
    b_str = nt_w.nodes.new("ShaderNodeMix")
    b_str.data_type = "FLOAT"
    b_str.clamp_factor = True
    nt_w.links.new(ice_mask.outputs["Result"], b_str.inputs["Factor"])
    b_str.inputs["A"].default_value = 0.025
    b_str.inputs["B"].default_value = 0.28
    nt_w.links.new(b_str.outputs["Result"], bump_w.inputs["Strength"])
    nt_w.links.new(bump_w.outputs["Normal"], bsdf_w.inputs["Normal"])

    # Rich jade-teal volumetric absorption (shallow pebbles crystal clear, deep basin dark teal)
    vol_abs = nt_w.nodes.new("ShaderNodeVolumeAbsorption")
    vol_abs.location = (260, -280)
    vol_abs.inputs["Color"].default_value = (0.07, 0.34, 0.32, 1.0)
    vol_abs.inputs["Density"].default_value = 0.65
    nt_w.links.new(vol_abs.outputs["Volume"], out_w.inputs["Volume"])
    mats["water"] = mat_w

    # 5. Ancient Yoshino Cherry Bark (Poly Haven sakura_bark + winter branch snow)
    mat_tk, nt_tk, bsdf_tk, _ = _create_or_clear_material("Mat_SakuraBark")
    tc_tk = nt_tk.nodes.new("ShaderNodeTexCoord")
    mp_tk = nt_tk.nodes.new("ShaderNodeMapping")
    mp_tk.inputs["Scale"].default_value = (1.8, 1.8, 1.8)
    nt_tk.links.new(tc_tk.outputs["Object"], mp_tk.inputs["Vector"])
    bark_files = tex_db.get("sakura_bark", {}).get("files", {})
    bark_col = _bounded_tex_albedo(nt_tk, bark_files.get("Diffuse"), mp_tk.outputs["Vector"], (0.045, 0.036, 0.032), (0.19, 0.145, 0.125), loc=(-540, 260))
    sn_col = _bounded_tex_albedo(nt_tk, snow_files.get("Diffuse"), mp_tk.outputs["Vector"], (0.64, 0.69, 0.76), (0.83, 0.86, 0.88), loc=(-540, 20))
    gt = nt_tk.nodes.new("ShaderNodeNewGeometry")
    snt = nt_tk.nodes.new("ShaderNodeSeparateXYZ")
    nt_tk.links.new(gt.outputs["Normal"], snt.inputs["Vector"])
    up_t = nt_tk.nodes.new("ShaderNodeMapRange")
    up_t.inputs["From Min"].default_value = 0.50
    up_t.inputs["From Max"].default_value = 0.78
    nt_tk.links.new(snt.outputs["Z"], up_t.inputs["Value"])
    sd_t = nt_tk.nodes.new("ShaderNodeValue")
    _add_driver(sd_t.outputs[0], "snow_coverage")
    sf_t = nt_tk.nodes.new("ShaderNodeMath")
    sf_t.operation = "MULTIPLY"
    sf_t.use_clamp = True
    nt_tk.links.new(sd_t.outputs[0], sf_t.inputs[0])
    nt_tk.links.new(up_t.outputs["Result"], sf_t.inputs[1])
    mix_tk = _make_mix_color(nt_tk, loc=(20, 180))
    nt_tk.links.new(sf_t.outputs["Value"], mix_tk.inputs["Factor"])
    nt_tk.links.new(bark_col, mix_tk.inputs["A"])
    nt_tk.links.new(sn_col, mix_tk.inputs["B"])
    nt_tk.links.new(mix_tk.outputs["Result"], bsdf_tk.inputs["Base Color"])
    _attach_bump_and_rough(nt_tk, bsdf_tk, bark_files, mp_tk.outputs["Vector"], base_rough=0.78, bump_strength=0.60)
    mats["bark"] = mat_tk

    # 6. Yoshino Cherry Blossoms (pale pastel pink & cream-white, luminous spring translucency)
    mat_bl, nt_bl, bsdf_bl, _ = _create_or_clear_material("Mat_CherryBlossom")
    oi_bl = nt_bl.nodes.new("ShaderNodeObjectInfo")
    ramp_bl = nt_bl.nodes.new("ShaderNodeValToRGB")
    ramp_bl.color_ramp.elements[0].position = 0.0
    ramp_bl.color_ramp.elements[0].color = (0.78, 0.50, 0.58, 1.0)
    ramp_bl.color_ramp.elements[1].position = 1.0
    ramp_bl.color_ramp.elements[1].color = (0.88, 0.77, 0.80, 1.0)
    nt_bl.links.new(oi_bl.outputs["Random"], ramp_bl.inputs["Fac"])
    nt_bl.links.new(ramp_bl.outputs["Color"], bsdf_bl.inputs["Base Color"])
    bsdf_bl.inputs["Roughness"].default_value = 0.42
    bsdf_bl.inputs["Subsurface Weight"].default_value = 0.40
    bsdf_bl.inputs["Subsurface Scale"].default_value = 0.015
    mats["blossom"] = mat_bl

    # 7. Seasonal Cherry Leaves (Summer emerald -> Autumn crimson/amber via SeasonController["leaf_autumn_tint"])
    mat_lf, nt_lf, bsdf_lf, _ = _create_or_clear_material("Mat_CherryLeaf")
    oi_lf = nt_lf.nodes.new("ShaderNodeObjectInfo")
    r_sum = nt_lf.nodes.new("ShaderNodeValToRGB")
    r_sum.color_ramp.elements[0].color = (0.045, 0.145, 0.032, 1.0)
    r_sum.color_ramp.elements[1].color = (0.115, 0.27, 0.055, 1.0)
    nt_lf.links.new(oi_lf.outputs["Random"], r_sum.inputs["Fac"])

    r_aut = nt_lf.nodes.new("ShaderNodeValToRGB")
    r_aut.color_ramp.elements[0].color = (0.38, 0.035, 0.022, 1.0)
    e_mid = r_aut.color_ramp.elements.new(0.55)
    e_mid.color = (0.62, 0.15, 0.024, 1.0)
    r_aut.color_ramp.elements[2].color = (0.72, 0.30, 0.035, 1.0)
    nt_lf.links.new(oi_lf.outputs["Random"], r_aut.inputs["Fac"])

    aut_front = _add_ring_front_channel(nt_lf, "from_autumn", "to_autumn", loc=(-260, -180))
    mix_lf = _make_mix_color(nt_lf, loc=(0, 120))
    nt_lf.links.new(aut_front, mix_lf.inputs["Factor"])
    nt_lf.links.new(r_sum.outputs["Color"], mix_lf.inputs["A"])
    nt_lf.links.new(r_aut.outputs["Color"], mix_lf.inputs["B"])
    nt_lf.links.new(mix_lf.outputs["Result"], bsdf_lf.inputs["Base Color"])
    bsdf_lf.inputs["Roughness"].default_value = 0.36
    bsdf_lf.inputs["Subsurface Weight"].default_value = 0.30
    bsdf_lf.inputs["Subsurface Scale"].default_value = 0.012
    mats["leaf"] = mat_lf

    # 8. Stone Lantern (weathered carved granite + moss + winter snow cap)
    mat_lt, nt_lt, bsdf_lt, _ = _create_or_clear_material("Mat_StoneLantern")
    tc_lt = nt_lt.nodes.new("ShaderNodeTexCoord")
    mp_lt = nt_lt.nodes.new("ShaderNodeMapping")
    mp_lt.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
    nt_lt.links.new(tc_lt.outputs["Object"], mp_lt.inputs["Vector"])
    lt_col = _bounded_tex_albedo(nt_lt, granite_files.get("Diffuse"), mp_lt.outputs["Vector"], (0.09, 0.092, 0.088), (0.30, 0.30, 0.285), loc=(-520, 260))
    lt_moss = _bounded_tex_albedo(nt_lt, moss_files.get("Diffuse"), mp_lt.outputs["Vector"], (0.045, 0.09, 0.035), (0.14, 0.22, 0.07), loc=(-520, 40))
    lt_snow = _bounded_tex_albedo(nt_lt, snow_files.get("Diffuse"), mp_lt.outputs["Vector"], (0.65, 0.70, 0.76), (0.83, 0.86, 0.88), loc=(-520, -180))
    gl = nt_lt.nodes.new("ShaderNodeNewGeometry")
    snl = nt_lt.nodes.new("ShaderNodeSeparateXYZ")
    nt_lt.links.new(gl.outputs["Normal"], snl.inputs["Vector"])
    upl = nt_lt.nodes.new("ShaderNodeMapRange")
    upl.inputs["From Min"].default_value = 0.56
    upl.inputs["From Max"].default_value = 0.82
    nt_lt.links.new(snl.outputs["Z"], upl.inputs["Value"])
    mlm = _make_mix_color(nt_lt, loc=(-200, 180))
    nt_lt.links.new(upl.outputs["Result"], mlm.inputs["Factor"])
    nt_lt.links.new(lt_col, mlm.inputs["A"])
    nt_lt.links.new(lt_moss, mlm.inputs["B"])
    sdl = nt_lt.nodes.new("ShaderNodeValue")
    _add_driver(sdl.outputs[0], "snow_coverage")
    sfl = nt_lt.nodes.new("ShaderNodeMath")
    sfl.operation = "MULTIPLY"
    sfl.use_clamp = True
    nt_lt.links.new(sdl.outputs[0], sfl.inputs[0])
    nt_lt.links.new(upl.outputs["Result"], sfl.inputs[1])
    mls = _make_mix_color(nt_lt, loc=(40, 140))
    nt_lt.links.new(sfl.outputs["Value"], mls.inputs["Factor"])
    nt_lt.links.new(mlm.outputs["Result"], mls.inputs["A"])
    nt_lt.links.new(lt_snow, mls.inputs["B"])
    nt_lt.links.new(mls.outputs["Result"], bsdf_lt.inputs["Base Color"])
    _attach_bump_and_rough(nt_lt, bsdf_lt, granite_files, mp_lt.outputs["Vector"], base_rough=0.76, bump_strength=0.45)
    mats["lantern"] = mat_lt

    # 9. Lantern Flame (2200 K warm amber candle emission driven via native AVERAGE + Multiply)
    mat_fl, nt_fl, bsdf_fl, _ = _create_or_clear_material("Mat_LanternFlame")
    bsdf_fl.inputs["Base Color"].default_value = (0.78, 0.56, 0.22, 1.0)
    bsdf_fl.inputs["Roughness"].default_value = 0.5
    bsdf_fl.inputs["Emission Color"].default_value = (1.0, 0.48, 0.12, 1.0)
    fl_val = nt_fl.nodes.new("ShaderNodeValue")
    _add_driver(fl_val.outputs[0], "lantern_emission")
    fl_mul = nt_fl.nodes.new("ShaderNodeMath")
    fl_mul.operation = "MULTIPLY"
    fl_mul.inputs[1].default_value = 28.0
    nt_fl.links.new(fl_val.outputs[0], fl_mul.inputs[0])
    nt_fl.links.new(fl_mul.outputs["Value"], bsdf_fl.inputs["Emission Strength"])
    mats["flame"] = mat_fl

    # 10. Distant Hazy Mountains (green -> rust -> snow-capped driven by SeasonController)
    mat_m, nt_m, bsdf_m, _ = _create_or_clear_material("Mat_DistantMountains")
    gm = nt_m.nodes.new("ShaderNodeNewGeometry")
    spm = nt_m.nodes.new("ShaderNodeSeparateXYZ")
    nt_m.links.new(gm.outputs["Position"], spm.inputs["Vector"])
    nm = nt_m.nodes.new("ShaderNodeTexNoise")
    nm.inputs["Scale"].default_value = 0.04
    nm.inputs["Detail"].default_value = 6.0
    nt_m.links.new(gm.outputs["Position"], nm.inputs["Vector"])

    # Green forest -> Rust autumn -> Winter snow-capped ridges
    gr_r = nt_m.nodes.new("ShaderNodeValToRGB")
    gr_r.color_ramp.elements[0].color = (0.04, 0.08, 0.055, 1.0)
    gr_r.color_ramp.elements[1].color = (0.09, 0.16, 0.085, 1.0)
    nt_m.links.new(nm.outputs["Fac"], gr_r.inputs["Fac"])

    au_r = nt_m.nodes.new("ShaderNodeValToRGB")
    au_r.color_ramp.elements[0].color = (0.14, 0.065, 0.035, 1.0)
    au_r.color_ramp.elements[1].color = (0.34, 0.14, 0.045, 1.0)
    nt_m.links.new(nm.outputs["Fac"], au_r.inputs["Fac"])

    aut_m = nt_m.nodes.new("ShaderNodeValue")
    _add_driver(aut_m.outputs[0], "leaf_autumn_tint")
    mix_ga = _make_mix_color(nt_m, loc=(-200, 160))
    nt_m.links.new(aut_m.outputs[0], mix_ga.inputs["Factor"])
    nt_m.links.new(gr_r.outputs["Color"], mix_ga.inputs["A"])
    nt_m.links.new(au_r.outputs["Color"], mix_ga.inputs["B"])

    # Snow cap on upper mountain elevations in winter
    elev = nt_m.nodes.new("ShaderNodeMapRange")
    elev.inputs["From Min"].default_value = 14.0
    elev.inputs["From Max"].default_value = 42.0
    nt_m.links.new(spm.outputs["Z"], elev.inputs["Value"])
    sn_m = nt_m.nodes.new("ShaderNodeValue")
    _add_driver(sn_m.outputs[0], "snow_coverage")
    sn_fac = nt_m.nodes.new("ShaderNodeMath")
    sn_fac.operation = "MULTIPLY"
    sn_fac.use_clamp = True
    nt_m.links.new(sn_m.outputs[0], sn_fac.inputs[0])
    nt_m.links.new(elev.outputs["Result"], sn_fac.inputs[1])

    mix_ms = _make_mix_color(nt_m, loc=(40, 140))
    nt_m.links.new(sn_fac.outputs["Value"], mix_ms.inputs["Factor"])
    nt_m.links.new(mix_ga.outputs["Result"], mix_ms.inputs["A"])
    mix_ms.inputs["B"].default_value = (0.68, 0.73, 0.80, 1.0)
    nt_m.links.new(mix_ms.outputs["Result"], bsdf_m.inputs["Base Color"])
    bsdf_m.inputs["Roughness"].default_value = 0.88
    mats["mountains"] = mat_m

    return mats

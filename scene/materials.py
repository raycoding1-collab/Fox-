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

    # 2. Granite Boulders (reuse same rock + moss + darkened glossy wet-stone waterline + spatial ring-front snow!)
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
    spb = nt_b.nodes.new("ShaderNodeSeparateXYZ")
    nt_b.links.new(gb.outputs["Position"], spb.inputs["Vector"])

    # Keep moss strictly above the wet splash zone (z > 0.16 m)
    b_above = nt_b.nodes.new("ShaderNodeMapRange")
    b_above.clamp = True
    b_above.inputs["From Min"].default_value = 0.14
    b_above.inputs["From Max"].default_value = 0.34
    nt_b.links.new(spb.outputs["Z"], b_above.inputs["Value"])

    mrb = nt_b.nodes.new("ShaderNodeMapRange")
    mrb.clamp = True
    mrb.inputs["From Min"].default_value = 0.56
    mrb.inputs["From Max"].default_value = 0.84
    nt_b.links.new(snb.outputs["Z"], mrb.inputs["Value"])

    mrb_dry = nt_b.nodes.new("ShaderNodeMath")
    mrb_dry.operation = "MULTIPLY"
    mrb_dry.use_clamp = True
    nt_b.links.new(mrb.outputs["Result"], mrb_dry.inputs[0])
    nt_b.links.new(b_above.outputs["Result"], mrb_dry.inputs[1])

    mgb = _make_mix_color(nt_b, loc=(-200, 220))
    nt_b.links.new(mrb_dry.outputs["Value"], mgb.inputs["Factor"])
    nt_b.links.new(g_col, mgb.inputs["A"])
    nt_b.links.new(m_col, mgb.inputs["B"])

    # Darkened glossy wet-stone waterline band (z = -0.10..+0.26 m) for authentic shore capillary wetness!
    b_wet = nt_b.nodes.new("ShaderNodeMapRange")
    b_wet.clamp = True
    b_wet.interpolation_type = "SMOOTHSTEP"
    b_wet.inputs["From Min"].default_value = 0.00
    b_wet.inputs["From Max"].default_value = 0.26
    b_wet.inputs["To Min"].default_value = 0.68
    b_wet.inputs["To Max"].default_value = 0.0
    nt_b.links.new(spb.outputs["Z"], b_wet.inputs["Value"])

    mix_bwet = _make_mix_color(nt_b, loc=(-60, 200))
    nt_b.links.new(b_wet.outputs["Result"], mix_bwet.inputs["Factor"])
    nt_b.links.new(mgb.outputs["Result"], mix_bwet.inputs["A"])
    mix_bwet.inputs["B"].default_value = (0.028, 0.032, 0.034, 1.0)

    sdb_front = _add_ring_front_channel(nt_b, "from_snow", "to_snow", loc=(-360, -320))
    sfb = nt_b.nodes.new("ShaderNodeMath")
    sfb.operation = "MULTIPLY"
    sfb.use_clamp = True
    nt_b.links.new(sdb_front, sfb.inputs[0])
    nt_b.links.new(mrb_dry.outputs["Value"], sfb.inputs[1])
    msb = _make_mix_color(nt_b, loc=(80, 180))
    nt_b.links.new(sfb.outputs["Value"], msb.inputs["Factor"])
    nt_b.links.new(mix_bwet.outputs["Result"], msb.inputs["A"])
    nt_b.links.new(s_col, msb.inputs["B"])
    nt_b.links.new(msb.outputs["Result"], bsdf_b.inputs["Base Color"])
    _attach_bump_and_rough(nt_b, bsdf_b, granite_files, mp_b.outputs["Vector"], base_rough=0.66, bump_strength=0.58)

    # Drop roughness to glossy wet stone (0.11) + water sheen coat along the shoreline waterline band!
    br_mix = nt_b.nodes.new("ShaderNodeMix")
    br_mix.data_type = "FLOAT"
    br_mix.clamp_factor = True
    nt_b.links.new(b_wet.outputs["Result"], br_mix.inputs["Factor"])
    br_mix.inputs["A"].default_value = 0.68
    br_mix.inputs["B"].default_value = 0.11
    nt_b.links.new(br_mix.outputs["Result"], bsdf_b.inputs["Roughness"])
    nt_b.links.new(b_wet.outputs["Result"], bsdf_b.inputs["Coat Weight"])
    bsdf_b.inputs["Coat Roughness"].default_value = 0.06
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

    # Layered gentle lake ripples (calm mirror reflections + organic subtle wind shimmer + rain wavelets)
    rip1 = nt_w.nodes.new("ShaderNodeTexNoise")
    rip1.inputs["Scale"].default_value = 3.2
    rip1.inputs["Detail"].default_value = 6.0
    rip1.inputs["Roughness"].default_value = 0.42
    nt_w.links.new(geom_w.outputs["Position"], rip1.inputs["Vector"])

    bump_w = nt_w.nodes.new("ShaderNodeBump")
    bump_w.inputs["Distance"].default_value = 0.012
    nt_w.links.new(rip1.outputs["Fac"], bump_w.inputs["Height"])
    b_str = nt_w.nodes.new("ShaderNodeMix")
    b_str.data_type = "FLOAT"
    b_str.clamp_factor = True
    nt_w.links.new(ice_mask.outputs["Result"], b_str.inputs["Factor"])
    b_str.inputs["A"].default_value = 0.048
    b_str.inputs["B"].default_value = 0.26
    nt_w.links.new(b_str.outputs["Result"], bump_w.inputs["Strength"])
    nt_w.links.new(bump_w.outputs["Normal"], bsdf_w.inputs["Normal"])

    # Rich luminous jade-teal volumetric absorption (shallow 0.2m pebbles crisp & sunlit, deep basin lush emerald-teal!)
    vol_abs = nt_w.nodes.new("ShaderNodeVolumeAbsorption")
    vol_abs.location = (260, -280)
    vol_abs.inputs["Color"].default_value = (0.04, 0.38, 0.34, 1.0)
    vol_abs.inputs["Density"].default_value = 0.85
    nt_w.links.new(vol_abs.outputs["Volume"], out_w.inputs["Volume"])
    mats["water"] = mat_w

    # 5. Ancient Yoshino Cherry Bark (UV-mapped Poly Haven sakura_bark 2K + horizontal lenticels + deep vertical bark furrows)
    mat_tk, nt_tk, bsdf_tk, _ = _create_or_clear_material("Mat_SakuraBark")
    tc_tk = nt_tk.nodes.new("ShaderNodeTexCoord")
    gt = nt_tk.nodes.new("ShaderNodeNewGeometry")

    # Use clean box-projected UV coordinates on CherryTree_Hero (verified distortion-free by A8 UV checker!)
    mp_tk = nt_tk.nodes.new("ShaderNodeMapping")
    mp_tk.inputs["Scale"].default_value = (2.6, 2.6, 2.6)
    nt_tk.links.new(tc_tk.outputs["UV"], mp_tk.inputs["Vector"])

    bark_files = tex_db.get("sakura_bark", {}).get("files", {})
    bark_tex = _bounded_tex_albedo(nt_tk, bark_files.get("Diffuse"), mp_tk.outputs["Vector"], (0.036, 0.030, 0.028), (0.165, 0.140, 0.124), loc=(-680, 320))
    sn_col = _bounded_tex_albedo(nt_tk, snow_files.get("Diffuse"), mp_tk.outputs["Vector"], (0.64, 0.69, 0.76), (0.83, 0.86, 0.88), loc=(-680, -40))
    root_moss_col = _bounded_tex_albedo(nt_tk, moss_files.get("Diffuse"), mp_tk.outputs["Vector"], (0.032, 0.078, 0.026), (0.115, 0.215, 0.056), loc=(-680, 140))

    # Layer organic vertical gnarly bark crevices + authentic subtle horizontal cherry lenticel bands
    mp_furrow = nt_tk.nodes.new("ShaderNodeMapping")
    mp_furrow.inputs["Scale"].default_value = (6.5, 6.5, 1.4)
    nt_tk.links.new(gt.outputs["Position"], mp_furrow.inputs["Vector"])
    n_furrow = nt_tk.nodes.new("ShaderNodeTexNoise")
    n_furrow.inputs["Scale"].default_value = 3.2
    n_furrow.inputs["Detail"].default_value = 12.0
    n_furrow.inputs["Roughness"].default_value = 0.72
    nt_tk.links.new(mp_furrow.outputs["Vector"], n_furrow.inputs["Vector"])

    # Darken deep vertical fissures & brighten raised weathered lichen ridges slightly (A10 safe!)
    fur_ramp = nt_tk.nodes.new("ShaderNodeValToRGB")
    fur_ramp.color_ramp.elements[0].position = 0.28
    fur_ramp.color_ramp.elements[0].color = (0.024, 0.022, 0.022, 1.0)
    fur_ramp.color_ramp.elements[1].position = 0.72
    fur_ramp.color_ramp.elements[1].color = (0.195, 0.172, 0.155, 1.0)
    nt_tk.links.new(n_furrow.outputs["Fac"], fur_ramp.inputs["Fac"])

    mix_bk_detail = _make_mix_color(nt_tk, loc=(-420, 260))
    mix_bk_detail.inputs["Factor"].default_value = 0.45
    nt_tk.links.new(bark_tex, mix_bk_detail.inputs["A"])
    nt_tk.links.new(fur_ramp.outputs["Color"], mix_bk_detail.inputs["B"])

    snt = nt_tk.nodes.new("ShaderNodeSeparateXYZ")
    nt_tk.links.new(gt.outputs["Normal"], snt.inputs["Vector"])
    spt = nt_tk.nodes.new("ShaderNodeSeparateXYZ")
    nt_tk.links.new(gt.outputs["Position"], spt.inputs["Vector"])

    # Velvety moss & pale lichen patches creeping organically up roots and upward bough crevices
    moss_patch = nt_tk.nodes.new("ShaderNodeTexNoise")
    moss_patch.inputs["Scale"].default_value = 2.8
    moss_patch.inputs["Detail"].default_value = 7.0
    nt_tk.links.new(gt.outputs["Position"], moss_patch.inputs["Vector"])

    low_z = nt_tk.nodes.new("ShaderNodeMapRange")
    low_z.clamp = True
    low_z.inputs["From Min"].default_value = 0.25
    low_z.inputs["From Max"].default_value = 2.40
    low_z.inputs["To Min"].default_value = 0.90
    low_z.inputs["To Max"].default_value = 0.22
    nt_tk.links.new(spt.outputs["Z"], low_z.inputs["Value"])

    up_t = nt_tk.nodes.new("ShaderNodeMapRange")
    up_t.clamp = True
    up_t.inputs["From Min"].default_value = 0.35
    up_t.inputs["From Max"].default_value = 0.78
    nt_tk.links.new(snt.outputs["Z"], up_t.inputs["Value"])

    rm_0 = nt_tk.nodes.new("ShaderNodeMath")
    rm_0.operation = "MULTIPLY"
    rm_0.use_clamp = True
    nt_tk.links.new(low_z.outputs["Result"], rm_0.inputs[0])
    nt_tk.links.new(up_t.outputs["Result"], rm_0.inputs[1])

    rm_fac = nt_tk.nodes.new("ShaderNodeMath")
    rm_fac.operation = "MULTIPLY"
    rm_fac.use_clamp = True
    nt_tk.links.new(rm_0.outputs["Value"], rm_fac.inputs[0])
    nt_tk.links.new(moss_patch.outputs["Fac"], rm_fac.inputs[1])

    mix_bk_moss = _make_mix_color(nt_tk, loc=(-160, 220))
    nt_tk.links.new(rm_fac.outputs["Value"], mix_bk_moss.inputs["Factor"])
    nt_tk.links.new(mix_bk_detail.outputs["Result"], mix_bk_moss.inputs["A"])
    nt_tk.links.new(root_moss_col, mix_bk_moss.inputs["B"])

    sd_t = nt_tk.nodes.new("ShaderNodeValue")
    _add_driver(sd_t.outputs[0], "snow_coverage")
    sf_t = nt_tk.nodes.new("ShaderNodeMath")
    sf_t.operation = "MULTIPLY"
    sf_t.use_clamp = True
    nt_tk.links.new(sd_t.outputs[0], sf_t.inputs[0])
    nt_tk.links.new(up_t.outputs["Result"], sf_t.inputs[1])
    mix_tk = _make_mix_color(nt_tk, loc=(40, 180))
    nt_tk.links.new(sf_t.outputs["Value"], mix_tk.inputs["Factor"])
    nt_tk.links.new(mix_bk_moss.outputs["Result"], mix_tk.inputs["A"])
    nt_tk.links.new(sn_col, mix_tk.inputs["B"])
    nt_tk.links.new(mix_tk.outputs["Result"], bsdf_tk.inputs["Base Color"])

    # Combine photographic bark normal + high-detail vertical bark fissure bump (crisp close-up bark relief!)
    _attach_bump_and_rough(nt_tk, bsdf_tk, bark_files, mp_tk.outputs["Vector"], base_rough=0.84, bump_strength=1.15)
    bk_bump2 = nt_tk.nodes.new("ShaderNodeBump")
    bk_bump2.inputs["Strength"].default_value = 0.68
    bk_bump2.inputs["Distance"].default_value = 0.025
    nt_tk.links.new(n_furrow.outputs["Fac"], bk_bump2.inputs["Height"])
    if bsdf_tk.inputs["Normal"].is_linked:
        prev_n = bsdf_tk.inputs["Normal"].links[0].from_socket
        nt_tk.links.new(prev_n, bk_bump2.inputs["Normal"])
    nt_tk.links.new(bk_bump2.outputs["Normal"], bsdf_tk.inputs["Normal"])
    mats["bark"] = mat_tk

    # 6. Yoshino Cherry Blossoms (pale pastel pink & cream-white with backlit thin-petal translucency)
    mat_bl, nt_bl, bsdf_bl, out_bl = _create_or_clear_material("Mat_CherryBlossom")
    oi_bl = nt_bl.nodes.new("ShaderNodeObjectInfo")
    ramp_bl = nt_bl.nodes.new("ShaderNodeValToRGB")
    ramp_bl.color_ramp.elements[0].position = 0.0
    ramp_bl.color_ramp.elements[0].color = (0.80, 0.56, 0.64, 1.0)
    e_bl_m = ramp_bl.color_ramp.elements.new(0.45)
    e_bl_m.color = (0.88, 0.74, 0.80, 1.0)
    ramp_bl.color_ramp.elements[2].position = 1.0
    ramp_bl.color_ramp.elements[2].color = (0.90, 0.85, 0.87, 1.0)
    nt_bl.links.new(oi_bl.outputs["Random"], ramp_bl.inputs["Fac"])
    nt_bl.links.new(ramp_bl.outputs["Color"], bsdf_bl.inputs["Base Color"])
    bsdf_bl.inputs["Roughness"].default_value = 0.42
    bsdf_bl.inputs["Subsurface Weight"].default_value = 0.0

    tr_bl = nt_bl.nodes.new("ShaderNodeBsdfTranslucent")
    tr_bl.location = (260, -240)
    nt_bl.links.new(ramp_bl.outputs["Color"], tr_bl.inputs["Color"])
    ms_bl = nt_bl.nodes.new("ShaderNodeMixShader")
    ms_bl.location = (460, 0)
    ms_bl.inputs["Fac"].default_value = 0.44
    nt_bl.links.new(bsdf_bl.outputs["BSDF"], ms_bl.inputs[1])
    nt_bl.links.new(tr_bl.outputs["BSDF"], ms_bl.inputs[2])
    nt_bl.links.new(ms_bl.outputs["Shader"], out_bl.inputs["Surface"])
    mats["blossom"] = mat_bl

    # 7. Seasonal Cherry Leaves (Summer lush emerald -> Autumn crimson/amber via ring front + true leaf translucency!)
    mat_lf, nt_lf, bsdf_lf, out_lf = _create_or_clear_material("Mat_CherryLeaf")
    oi_lf = nt_lf.nodes.new("ShaderNodeObjectInfo")
    r_sum = nt_lf.nodes.new("ShaderNodeValToRGB")
    r_sum.color_ramp.elements[0].color = (0.042, 0.145, 0.032, 1.0)
    e_sm = r_sum.color_ramp.elements.new(0.55)
    e_sm.color = (0.095, 0.255, 0.048, 1.0)
    r_sum.color_ramp.elements[2].color = (0.165, 0.345, 0.065, 1.0)
    nt_lf.links.new(oi_lf.outputs["Random"], r_sum.inputs["Fac"])

    r_aut = nt_lf.nodes.new("ShaderNodeValToRGB")
    r_aut.color_ramp.elements[0].color = (0.36, 0.032, 0.022, 1.0)
    e_mid = r_aut.color_ramp.elements.new(0.52)
    e_mid.color = (0.64, 0.145, 0.024, 1.0)
    r_aut.color_ramp.elements[2].color = (0.76, 0.34, 0.038, 1.0)
    nt_lf.links.new(oi_lf.outputs["Random"], r_aut.inputs["Fac"])

    aut_front = _add_ring_front_channel(nt_lf, "from_autumn", "to_autumn", loc=(-260, -180))
    mix_lf = _make_mix_color(nt_lf, loc=(0, 120))
    nt_lf.links.new(aut_front, mix_lf.inputs["Factor"])
    nt_lf.links.new(r_sum.outputs["Color"], mix_lf.inputs["A"])
    nt_lf.links.new(r_aut.outputs["Color"], mix_lf.inputs["B"])
    nt_lf.links.new(mix_lf.outputs["Result"], bsdf_lf.inputs["Base Color"])
    bsdf_lf.inputs["Roughness"].default_value = 0.34
    bsdf_lf.inputs["Subsurface Weight"].default_value = 0.0

    tr_lf = nt_lf.nodes.new("ShaderNodeBsdfTranslucent")
    tr_lf.location = (260, -240)
    nt_lf.links.new(mix_lf.outputs["Result"], tr_lf.inputs["Color"])
    ms_lf = nt_lf.nodes.new("ShaderNodeMixShader")
    ms_lf.location = (460, 0)
    ms_lf.inputs["Fac"].default_value = 0.36
    nt_lf.links.new(bsdf_lf.outputs["BSDF"], ms_lf.inputs[1])
    nt_lf.links.new(tr_lf.outputs["BSDF"], ms_lf.inputs[2])
    nt_lf.links.new(ms_lf.outputs["Shader"], out_lf.inputs["Surface"])
    mats["leaf"] = mat_lf

    # 8. Stone Lantern (weathered carved granite + moss + winter snow cap)
    mat_lt, nt_lt, bsdf_lt, _ = _create_or_clear_material("Mat_StoneLantern")
    tc_lt = nt_lt.nodes.new("ShaderNodeTexCoord")
    mp_lt = nt_lt.nodes.new("ShaderNodeMapping")
    mp_lt.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
    nt_lt.links.new(tc_lt.outputs["Object"], mp_lt.inputs["Vector"])
    lt_col = _bounded_tex_albedo(nt_lt, granite_files.get("Diffuse"), mp_lt.outputs["Vector"], (0.075, 0.078, 0.076), (0.26, 0.265, 0.255), loc=(-520, 260))
    lt_moss = _bounded_tex_albedo(nt_lt, moss_files.get("Diffuse"), mp_lt.outputs["Vector"], (0.042, 0.088, 0.032), (0.135, 0.215, 0.068), loc=(-520, 40))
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
    _attach_bump_and_rough(nt_lt, bsdf_lt, granite_files, mp_lt.outputs["Vector"], base_rough=0.78, bump_strength=0.62)
    mats["lantern"] = mat_lt

    # 9. Lantern Flame (translucent Fresnel-faded multi-layer incandescent candle flame — NEVER a solid opaque teardrop!)
    mat_fl, nt_fl, bsdf_fl, out_fl = _create_or_clear_material("Mat_LanternFlame")
    bsdf_fl.inputs["Base Color"].default_value = (0.76, 0.50, 0.16, 1.0)
    bsdf_fl.inputs["Roughness"].default_value = 0.4
    tc_fl = nt_fl.nodes.new("ShaderNodeTexCoord")
    sep_fl = nt_fl.nodes.new("ShaderNodeSeparateXYZ")
    nt_fl.links.new(tc_fl.outputs["Generated"], sep_fl.inputs["Vector"])
    fl_ramp = nt_fl.nodes.new("ShaderNodeValToRGB")
    fl_ramp.color_ramp.elements[0].position = 0.04
    fl_ramp.color_ramp.elements[0].color = (0.42, 0.56, 0.95, 1.0)   # authentic blue-violet wick base
    e_fl1 = fl_ramp.color_ramp.elements.new(0.28)
    e_fl1.color = (1.00, 0.88, 0.56, 1.0)                            # incandescent cream-gold core
    e_fl2 = fl_ramp.color_ramp.elements.new(0.62)
    e_fl2.color = (1.00, 0.56, 0.12, 1.0)                            # glowing golden-amber body
    fl_ramp.color_ramp.elements[3].position = 0.95
    fl_ramp.color_ramp.elements[3].color = (0.88, 0.22, 0.02, 1.0)   # soft burnt-orange tip
    nt_fl.links.new(sep_fl.outputs["Z"], fl_ramp.inputs["Fac"])

    em_fl = nt_fl.nodes.new("ShaderNodeEmission")
    nt_fl.links.new(fl_ramp.outputs["Color"], em_fl.inputs["Color"])
    fl_val = nt_fl.nodes.new("ShaderNodeValue")
    _add_driver(fl_val.outputs[0], "lantern_emission")
    fl_mul = nt_fl.nodes.new("ShaderNodeMath")
    fl_mul.operation = "MULTIPLY"
    fl_mul.inputs[1].default_value = 9.5
    nt_fl.links.new(fl_val.outputs[0], fl_mul.inputs[0])
    nt_fl.links.new(fl_mul.outputs["Value"], em_fl.inputs["Strength"])

    # Soft Fresnel grazing transparency so flame edges dissolve optically like real translucent fire!
    lw_fl = nt_fl.nodes.new("ShaderNodeLayerWeight")
    lw_fl.inputs["Blend"].default_value = 0.45
    core_op = nt_fl.nodes.new("ShaderNodeMapRange")
    core_op.clamp = True
    core_op.interpolation_type = "SMOOTHSTEP"
    core_op.inputs["From Min"].default_value = 0.15
    core_op.inputs["From Max"].default_value = 0.85
    core_op.inputs["To Min"].default_value = 0.92
    core_op.inputs["To Max"].default_value = 0.06
    nt_fl.links.new(lw_fl.outputs["Facing"], core_op.inputs["Value"])

    # Zero opacity completely when lantern_emission == 0 (Spring/Autumn daytime!)
    fl_vis = nt_fl.nodes.new("ShaderNodeMath")
    fl_vis.operation = "MULTIPLY"
    fl_vis.use_clamp = True
    nt_fl.links.new(core_op.outputs["Result"], fl_vis.inputs[0])
    nt_fl.links.new(fl_val.outputs[0], fl_vis.inputs[1])

    tr_fl = nt_fl.nodes.new("ShaderNodeBsdfTransparent")
    mix_fl = nt_fl.nodes.new("ShaderNodeMixShader")
    nt_fl.links.new(fl_vis.outputs["Value"], mix_fl.inputs["Fac"])
    nt_fl.links.new(tr_fl.outputs["BSDF"], mix_fl.inputs[1])
    nt_fl.links.new(em_fl.outputs["Emission"], mix_fl.inputs[2])
    nt_fl.links.new(mix_fl.outputs["Shader"], out_fl.inputs["Surface"])
    mats["flame"] = mat_fl

    # 10. Distant Rocky Alpine Mountains (dark shadowed pine forest floor + exposed granite cliffs + winter snow ridges)
    mat_m, nt_m, bsdf_m, _ = _create_or_clear_material("Mat_DistantMountains")
    gm = nt_m.nodes.new("ShaderNodeNewGeometry")
    spm = nt_m.nodes.new("ShaderNodeSeparateXYZ")
    nt_m.links.new(gm.outputs["Position"], spm.inputs["Vector"])
    snm = nt_m.nodes.new("ShaderNodeSeparateXYZ")
    nt_m.links.new(gm.outputs["Normal"], snm.inputs["Vector"])

    nm = nt_m.nodes.new("ShaderNodeTexNoise")
    nm.inputs["Scale"].default_value = 0.028
    nm.inputs["Detail"].default_value = 12.0
    nm.inputs["Roughness"].default_value = 0.72
    nt_m.links.new(gm.outputs["Position"], nm.inputs["Vector"])

    # Deep natural Japanese cedar forest slopes (rich dark pine-teal, NEVER flat mint green!)
    gr_r = nt_m.nodes.new("ShaderNodeValToRGB")
    gr_r.color_ramp.elements[0].color = (0.022, 0.042, 0.036, 1.0)
    gr_r.color_ramp.elements[1].color = (0.048, 0.082, 0.056, 1.0)
    nt_m.links.new(nm.outputs["Fac"], gr_r.inputs["Fac"])

    # Deep moody autumn forest (dark evergreens + muted crimson/ochre, NEVER bright salmon!)
    au_r = nt_m.nodes.new("ShaderNodeValToRGB")
    au_r.color_ramp.elements[0].color = (0.030, 0.034, 0.030, 1.0)
    au_r.color_ramp.elements[1].color = (0.145, 0.052, 0.024, 1.0)
    nt_m.links.new(nm.outputs["Fac"], au_r.inputs["Fac"])

    # Cool winter dark alpine granite & snow crevices
    wi_r = nt_m.nodes.new("ShaderNodeValToRGB")
    wi_r.color_ramp.elements[0].color = (0.028, 0.040, 0.062, 1.0)
    wi_r.color_ramp.elements[1].color = (0.082, 0.104, 0.142, 1.0)
    nt_m.links.new(nm.outputs["Fac"], wi_r.inputs["Fac"])

    aut_m = nt_m.nodes.new("ShaderNodeValue")
    _add_driver(aut_m.outputs[0], "leaf_autumn_tint")
    mix_ga = _make_mix_color(nt_m, loc=(-340, 180))
    nt_m.links.new(aut_m.outputs[0], mix_ga.inputs["Factor"])
    nt_m.links.new(gr_r.outputs["Color"], mix_ga.inputs["A"])
    nt_m.links.new(au_r.outputs["Color"], mix_ga.inputs["B"])

    sn_m = nt_m.nodes.new("ShaderNodeValue")
    _add_driver(sn_m.outputs[0], "snow_coverage")
    mix_wbase = _make_mix_color(nt_m, loc=(-140, 160))
    nt_m.links.new(sn_m.outputs[0], mix_wbase.inputs["Factor"])
    nt_m.links.new(mix_ga.outputs["Result"], mix_wbase.inputs["A"])
    nt_m.links.new(wi_r.outputs["Color"], mix_wbase.inputs["B"])

    # Steep rocky granite cliff faces break up slopes naturally
    cliff_m = nt_m.nodes.new("ShaderNodeMapRange")
    cliff_m.clamp = True
    cliff_m.inputs["From Min"].default_value = 0.68
    cliff_m.inputs["From Max"].default_value = 0.86
    cliff_m.inputs["To Min"].default_value = 0.72
    cliff_m.inputs["To Max"].default_value = 0.0
    nt_m.links.new(snm.outputs["Z"], cliff_m.inputs["Value"])

    mix_cliff = _make_mix_color(nt_m, loc=(-20, 260))
    nt_m.links.new(cliff_m.outputs["Result"], mix_cliff.inputs["Factor"])
    nt_m.links.new(mix_wbase.outputs["Result"], mix_cliff.inputs["A"])
    mix_cliff.inputs["B"].default_value = (0.068, 0.072, 0.080, 1.0)

    # Crisp snow blanket on high mountain ridges & alpine peaks (elevated snowline matching 215m alpine peaks!)
    elev = nt_m.nodes.new("ShaderNodeMapRange")
    elev.clamp = True
    elev.inputs["From Min"].default_value = 26.0
    elev.inputs["From Max"].default_value = 92.0
    nt_m.links.new(spm.outputs["Z"], elev.inputs["Value"])

    slope_up = nt_m.nodes.new("ShaderNodeMapRange")
    slope_up.clamp = True
    slope_up.inputs["From Min"].default_value = 0.54
    slope_up.inputs["From Max"].default_value = 0.84
    nt_m.links.new(snm.outputs["Z"], slope_up.inputs["Value"])

    ridge_sn = nt_m.nodes.new("ShaderNodeMath")
    ridge_sn.operation = "MULTIPLY"
    ridge_sn.use_clamp = True
    nt_m.links.new(elev.outputs["Result"], ridge_sn.inputs[0])
    nt_m.links.new(slope_up.outputs["Result"], ridge_sn.inputs[1])

    sn_fac = nt_m.nodes.new("ShaderNodeMath")
    sn_fac.operation = "MULTIPLY"
    sn_fac.use_clamp = True
    nt_m.links.new(sn_m.outputs[0], sn_fac.inputs[0])
    nt_m.links.new(ridge_sn.outputs["Value"], sn_fac.inputs[1])

    mix_ms = _make_mix_color(nt_m, loc=(120, 140))
    nt_m.links.new(sn_fac.outputs["Value"], mix_ms.inputs["Factor"])
    nt_m.links.new(mix_cliff.outputs["Result"], mix_ms.inputs["A"])
    mix_ms.inputs["B"].default_value = (0.64, 0.70, 0.78, 1.0)
    nt_m.links.new(mix_ms.outputs["Result"], bsdf_m.inputs["Base Color"])
    bsdf_m.inputs["Roughness"].default_value = 0.92

    m_bump_n = nt_m.nodes.new("ShaderNodeTexNoise")
    m_bump_n.inputs["Scale"].default_value = 0.14
    m_bump_n.inputs["Detail"].default_value = 12.0
    m_bump_n.inputs["Roughness"].default_value = 0.72
    nt_m.links.new(gm.outputs["Position"], m_bump_n.inputs["Vector"])
    m_bump = nt_m.nodes.new("ShaderNodeBump")
    m_bump.inputs["Strength"].default_value = 0.85
    m_bump.inputs["Distance"].default_value = 4.2
    nt_m.links.new(m_bump_n.outputs["Fac"], m_bump.inputs["Height"])
    nt_m.links.new(m_bump.outputs["Normal"], bsdf_m.inputs["Normal"])
    mats["mountains"] = mat_m

    # 11. Distant Foothill Forest Clusters (muted deep Japanese cedar & autumn foliage blending naturally into alpine slopes)
    mat_mf, nt_mf, bsdf_mf, _ = _create_or_clear_material("Mat_MountainForest")
    oi_mf = nt_mf.nodes.new("ShaderNodeObjectInfo")
    mf_gr = nt_mf.nodes.new("ShaderNodeValToRGB")
    mf_gr.color_ramp.elements[0].color = (0.022, 0.044, 0.032, 1.0)
    mf_gr.color_ramp.elements[1].color = (0.044, 0.082, 0.046, 1.0)
    nt_mf.links.new(oi_mf.outputs["Random"], mf_gr.inputs["Fac"])

    mf_au = nt_mf.nodes.new("ShaderNodeValToRGB")
    mf_au.color_ramp.elements[0].position = 0.0
    mf_au.color_ramp.elements[0].color = (0.022, 0.036, 0.026, 1.0)
    e_mfa = mf_au.color_ramp.elements.new(0.58)
    e_mfa.color = (0.14, 0.045, 0.022, 1.0)
    mf_au.color_ramp.elements[2].position = 0.90
    mf_au.color_ramp.elements[2].color = (0.24, 0.095, 0.024, 1.0)
    nt_mf.links.new(oi_mf.outputs["Random"], mf_au.inputs["Fac"])

    mf_wi = nt_mf.nodes.new("ShaderNodeValToRGB")
    mf_wi.color_ramp.elements[0].color = (0.024, 0.036, 0.052, 1.0)
    mf_wi.color_ramp.elements[1].color = (0.22, 0.28, 0.36, 1.0)
    nt_mf.links.new(oi_mf.outputs["Random"], mf_wi.inputs["Fac"])

    aut_mf = nt_mf.nodes.new("ShaderNodeValue")
    _add_driver(aut_mf.outputs[0], "leaf_autumn_tint")
    mix_mf1 = _make_mix_color(nt_mf, loc=(-160, 160))
    nt_mf.links.new(aut_mf.outputs[0], mix_mf1.inputs["Factor"])
    nt_mf.links.new(mf_gr.outputs["Color"], mix_mf1.inputs["A"])
    nt_mf.links.new(mf_au.outputs["Color"], mix_mf1.inputs["B"])

    sn_mf = nt_mf.nodes.new("ShaderNodeValue")
    _add_driver(sn_mf.outputs[0], "snow_coverage")
    mix_mf2 = _make_mix_color(nt_mf, loc=(40, 160))
    nt_mf.links.new(sn_mf.outputs[0], mix_mf2.inputs["Factor"])
    nt_mf.links.new(mix_mf1.outputs["Result"], mix_mf2.inputs["A"])
    nt_mf.links.new(mf_wi.outputs["Color"], mix_mf2.inputs["B"])
    nt_mf.links.new(mix_mf2.outputs["Result"], bsdf_mf.inputs["Base Color"])
    bsdf_mf.inputs["Roughness"].default_value = 0.92
    mats["mountain_forest"] = mat_mf

    # 12. Island Grass, Ferns & Moss Tufts (lush Spring/Summer emerald -> warm Autumn ochre)
    mat_gr, nt_gr, bsdf_gr, _ = _create_or_clear_material("Mat_IslandGrass")
    oi_gr = nt_gr.nodes.new("ShaderNodeObjectInfo")
    r_gr_sp = nt_gr.nodes.new("ShaderNodeValToRGB")
    r_gr_sp.color_ramp.elements[0].color = (0.036, 0.105, 0.024, 1.0)
    r_gr_sp.color_ramp.elements[1].color = (0.098, 0.215, 0.044, 1.0)
    nt_gr.links.new(oi_gr.outputs["Random"], r_gr_sp.inputs["Fac"])

    r_gr_au = nt_gr.nodes.new("ShaderNodeValToRGB")
    r_gr_au.color_ramp.elements[0].color = (0.14, 0.105, 0.032, 1.0)
    r_gr_au.color_ramp.elements[1].color = (0.28, 0.185, 0.048, 1.0)
    nt_gr.links.new(oi_gr.outputs["Random"], r_gr_au.inputs["Fac"])

    aut_gr = _add_ring_front_channel(nt_gr, "from_autumn", "to_autumn", loc=(-260, -180))
    mix_gr = _make_mix_color(nt_gr, loc=(0, 120))
    nt_gr.links.new(aut_gr, mix_gr.inputs["Factor"])
    nt_gr.links.new(r_gr_sp.outputs["Color"], mix_gr.inputs["A"])
    nt_gr.links.new(r_gr_au.outputs["Color"], mix_gr.inputs["B"])
    nt_gr.links.new(mix_gr.outputs["Result"], bsdf_gr.inputs["Base Color"])
    bsdf_gr.inputs["Roughness"].default_value = 0.56
    mats["grass"] = mat_gr

    # 13. Real 3D Winter Snow Crust & Branch Snow (crystalline micro-glint specular sparkle, A10 <= 0.88)
    mat_sn, nt_sn, bsdf_sn, _ = _create_or_clear_material("Mat_Snow3D")
    tc_sn = nt_sn.nodes.new("ShaderNodeTexCoord")
    mp_sn = nt_sn.nodes.new("ShaderNodeMapping")
    mp_sn.inputs["Scale"].default_value = (2.2, 2.2, 2.2)
    nt_sn.links.new(tc_sn.outputs["Object"], mp_sn.inputs["Vector"])
    sn3_col = _bounded_tex_albedo(nt_sn, snow_files.get("Diffuse"), mp_sn.outputs["Vector"], (0.68, 0.74, 0.82), (0.86, 0.88, 0.90), loc=(-320, 180))
    nt_sn.links.new(sn3_col, bsdf_sn.inputs["Base Color"])
    bsdf_sn.inputs["Roughness"].default_value = 0.44
    bsdf_sn.inputs["Coat Weight"].default_value = 0.36

    # Crystalline ice-facet snow micro-glint via high-frequency Voronoi sparkle on Coat Roughness
    g_sn = nt_sn.nodes.new("ShaderNodeNewGeometry")
    v_glint = nt_sn.nodes.new("ShaderNodeTexVoronoi")
    v_glint.inputs["Scale"].default_value = 180.0
    nt_sn.links.new(g_sn.outputs["Position"], v_glint.inputs["Vector"])
    glint_r = nt_sn.nodes.new("ShaderNodeMapRange")
    glint_r.clamp = True
    glint_r.inputs["From Min"].default_value = 0.0
    glint_r.inputs["From Max"].default_value = 0.35
    glint_r.inputs["To Min"].default_value = 0.04
    glint_r.inputs["To Max"].default_value = 0.42
    nt_sn.links.new(v_glint.outputs["Distance"], glint_r.inputs["Value"])
    nt_sn.links.new(glint_r.outputs["Result"], bsdf_sn.inputs["Coat Roughness"])

    _attach_bump_and_rough(nt_sn, bsdf_sn, snow_files, mp_sn.outputs["Vector"], base_rough=0.46, bump_strength=0.42)
    mats["snow3d"] = mat_sn

    # 14. Organic Noise-Feathered Frozen Lake Shoreline Ice (feathered alpha edge into dark water — ZERO hard polygonal rim!)
    mat_ice, nt_ice, bsdf_ice, out_ice = _create_or_clear_material("Mat_WinterShoreIce")
    g_ice = nt_ice.nodes.new("ShaderNodeNewGeometry")

    # Multi-scale organic frost drift clouds (snowy rime patches vs dark clear black-ice windows)
    frost_cloud = nt_ice.nodes.new("ShaderNodeTexNoise")
    frost_cloud.inputs["Scale"].default_value = 0.85
    frost_cloud.inputs["Detail"].default_value = 10.0
    frost_cloud.inputs["Roughness"].default_value = 0.68
    frost_cloud.inputs["Distortion"].default_value = 0.65
    nt_ice.links.new(g_ice.outputs["Position"], frost_cloud.inputs["Vector"])

    # Heavy domain warp before hairline fracture noise so cracks are jagged natural ice lines, NEVER straight hexagons!
    warp_i = nt_ice.nodes.new("ShaderNodeTexNoise")
    warp_i.inputs["Scale"].default_value = 1.6
    warp_i.inputs["Detail"].default_value = 6.0
    nt_ice.links.new(g_ice.outputs["Position"], warp_i.inputs["Vector"])

    w_mix = nt_ice.nodes.new("ShaderNodeMix")
    w_mix.data_type = "VECTOR"
    w_mix.inputs["Factor"].default_value = 0.48
    nt_ice.links.new(g_ice.outputs["Position"], w_mix.inputs["A"])
    nt_ice.links.new(warp_i.outputs["Color"], w_mix.inputs["B"])

    v_crk = nt_ice.nodes.new("ShaderNodeTexVoronoi")
    v_crk.feature = "DISTANCE_TO_EDGE"
    v_crk.inputs["Scale"].default_value = 0.55
    nt_ice.links.new(w_mix.outputs["Result"], v_crk.inputs["Vector"])

    # Ultra-fine delicate hairline cracks (0..0.016 only) + organic patchy frost mask
    crk_m = nt_ice.nodes.new("ShaderNodeMapRange")
    crk_m.clamp = True
    crk_m.inputs["From Min"].default_value = 0.0
    crk_m.inputs["From Max"].default_value = 0.016
    crk_m.inputs["To Min"].default_value = 0.65
    crk_m.inputs["To Max"].default_value = 0.0
    nt_ice.links.new(v_crk.outputs["Distance"], crk_m.inputs["Value"])

    frost_m = nt_ice.nodes.new("ShaderNodeMapRange")
    frost_m.clamp = True
    frost_m.interpolation_type = "SMOOTHSTEP"
    frost_m.inputs["From Min"].default_value = 0.42
    frost_m.inputs["From Max"].default_value = 0.72
    frost_m.inputs["To Min"].default_value = 0.0
    frost_m.inputs["To Max"].default_value = 0.78
    nt_ice.links.new(frost_cloud.outputs["Fac"], frost_m.inputs["Value"])

    ice_fac = nt_ice.nodes.new("ShaderNodeMath")
    ice_fac.operation = "MAXIMUM"
    ice_fac.use_clamp = True
    nt_ice.links.new(frost_m.outputs["Result"], ice_fac.inputs[0])
    nt_ice.links.new(crk_m.outputs["Result"], ice_fac.inputs[1])

    ice_col = _make_mix_color(nt_ice, loc=(-60, 200))
    nt_ice.links.new(ice_fac.outputs["Value"], ice_col.inputs["Factor"])
    ice_col.inputs["A"].default_value = (0.032, 0.068, 0.115, 1.0)
    ice_col.inputs["B"].default_value = (0.64, 0.72, 0.82, 1.0)
    nt_ice.links.new(ice_col.outputs["Result"], bsdf_ice.inputs["Base Color"])

    r_ice = nt_ice.nodes.new("ShaderNodeMix")
    r_ice.data_type = "FLOAT"
    r_ice.clamp_factor = True
    nt_ice.links.new(ice_fac.outputs["Value"], r_ice.inputs["Factor"])
    r_ice.inputs["A"].default_value = 0.045
    r_ice.inputs["B"].default_value = 0.44
    nt_ice.links.new(r_ice.outputs["Result"], bsdf_ice.inputs["Roughness"])

    # Glossy clear-ice coat (NO nested Transmission=0.88 stall!) + organic radial alpha feather into dark winter water!
    bsdf_ice.inputs["Transmission Weight"].default_value = 0.0
    bsdf_ice.inputs["IOR"].default_value = 1.309
    bsdf_ice.inputs["Coat Weight"].default_value = 0.92
    bsdf_ice.inputs["Coat Roughness"].default_value = 0.04
    b_ice = nt_ice.nodes.new("ShaderNodeBump")
    b_ice.inputs["Strength"].default_value = 0.18
    b_ice.inputs["Distance"].default_value = 0.008
    nt_ice.links.new(frost_cloud.outputs["Fac"], b_ice.inputs["Height"])
    nt_ice.links.new(b_ice.outputs["Normal"], bsdf_ice.inputs["Normal"])

    # Compute world-space radial distance + dendritic frost noise to dissolve outer shore-ice edge organically!
    sep_i = nt_ice.nodes.new("ShaderNodeSeparateXYZ")
    nt_ice.links.new(g_ice.outputs["Position"], sep_i.inputs["Vector"])
    xy_i = nt_ice.nodes.new("ShaderNodeCombineXYZ")
    nt_ice.links.new(sep_i.outputs["X"], xy_i.inputs["X"])
    nt_ice.links.new(sep_i.outputs["Y"], xy_i.inputs["Y"])
    r_ice_len = nt_ice.nodes.new("ShaderNodeVectorMath")
    r_ice_len.operation = "LENGTH"
    nt_ice.links.new(xy_i.outputs["Vector"], r_ice_len.inputs[0])

    # Perturb outer radius with frost cloud (+/- 1.6 m) so ice forms natural dendritic fingers & lacy slush!
    f_pert = nt_ice.nodes.new("ShaderNodeMapRange")
    f_pert.inputs["From Min"].default_value = 0.0
    f_pert.inputs["From Max"].default_value = 1.0
    f_pert.inputs["To Min"].default_value = -1.7
    f_pert.inputs["To Max"].default_value = 1.7
    nt_ice.links.new(frost_cloud.outputs["Fac"], f_pert.inputs["Value"])

    r_pert = nt_ice.nodes.new("ShaderNodeMath")
    r_pert.operation = "ADD"
    nt_ice.links.new(r_ice_len.outputs["Value"], r_pert.inputs[0])
    nt_ice.links.new(f_pert.outputs["Result"], r_pert.inputs[1])

    edge_alpha = nt_ice.nodes.new("ShaderNodeMapRange")
    edge_alpha.clamp = True
    edge_alpha.interpolation_type = "SMOOTHSTEP"
    edge_alpha.inputs["From Min"].default_value = 5.2
    edge_alpha.inputs["From Max"].default_value = 8.4
    edge_alpha.inputs["To Min"].default_value = 0.92
    edge_alpha.inputs["To Max"].default_value = 0.0
    nt_ice.links.new(r_pert.outputs["Value"], edge_alpha.inputs["Value"])

    tr_ice = nt_ice.nodes.new("ShaderNodeBsdfTransparent")
    mix_ice_out = nt_ice.nodes.new("ShaderNodeMixShader")
    nt_ice.links.new(edge_alpha.outputs["Result"], mix_ice_out.inputs["Fac"])
    nt_ice.links.new(tr_ice.outputs["BSDF"], mix_ice_out.inputs[1])
    nt_ice.links.new(bsdf_ice.outputs["BSDF"], mix_ice_out.inputs[2])
    nt_ice.links.new(mix_ice_out.outputs["Shader"], out_ice.inputs["Surface"])
    mats["shore_ice"] = mat_ice

    return mats



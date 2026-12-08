#!/usr/bin/env python3
"""Four-season physically based world lighting, directional sun, and soft lake mist.

Uses direct timeline keyframes synchronized to SeasonController (ZERO Python script drivers!)
so all four 4K CC0 Pure Sky HDRIs, sun angles/colors, and lake mist evaluate identically in
restricted `--factory-startup` mode without `-y`.
"""

from __future__ import annotations

import math
from pathlib import Path
import bpy
from scene.materials import load_asset_index, _load_image


def build_seasonal_world(scene: bpy.types.Scene) -> None:
    """Build 4-season HDRI world shader with explicit keyframed cross-fades across the 3,456-frame loop."""
    idx = load_asset_index()
    hdris = idx.get("hdris", {})

    world = scene.world or bpy.data.worlds.new("FourSeasonsWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (920, 0)

    # (season_idx, name, hdri_id, peak_strength, tint_rgb, z_rot_rad)
    season_specs = [
        (0, "spring", "kloofendal_misty_morning_puresky", 0.58, (1.02, 0.96, 1.00), math.radians(155)),
        (1, "summer", "kloofendal_48d_partly_cloudy_puresky", 0.92, (1.00, 0.99, 0.95), math.radians(110)),
        (2, "autumn", "belfast_sunset_puresky", 0.88, (1.02, 0.88, 0.78), math.radians(72)),
        (3, "winter", "kloppenheim_02_puresky", 0.36, (0.48, 0.68, 1.22), math.radians(175)),
    ]

    # Exact seasonal keyframe envelope matching SeasonController holds (1..576 Spring, 865..1440 Summer, 1729..2304 Autumn, 2593..3168 Winter)
    season_envelopes = {
        0: [(1, 1.0), (576, 1.0), (865, 0.0), (3168, 0.0), (3456, 1.0)],
        1: [(1, 0.0), (576, 0.0), (865, 1.0), (1440, 1.0), (1729, 0.0), (3456, 0.0)],
        2: [(1, 0.0), (1440, 0.0), (1729, 1.0), (2304, 1.0), (2593, 0.0), (3456, 0.0)],
        3: [(1, 0.0), (2304, 0.0), (2593, 1.0), (3168, 1.0), (3456, 0.0)],
    }

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1100, 0)

    env_bgs = []
    for s_idx, sname, hid, peak_str, tint, z_rot in season_specs:
        y = 420 - s_idx * 260
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-860, y)
        mp.inputs["Rotation"].default_value = (0.0, 0.0, z_rot)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])

        h_raw = hdris.get(hid, {}).get("file")
        h_path = None
        if h_raw:
            hp = Path(h_raw)
            if not hp.is_absolute():
                hp = (Path(__file__).resolve().parent.parent / hp).resolve()
            if hp.exists():
                h_path = str(hp)

        if h_path:
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = _load_image(h_path, colorspace="Linear Rec.709")
            env.location = (-600, y)
            nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
            col_out = env.outputs["Color"]
        else:
            sky = nt.nodes.new("ShaderNodeTexSky")
            sky.sky_type = "MULTIPLE_SCATTERING"
            sky.sun_disc = False
            sky.sun_elevation = math.radians([22, 42, 12, 5][s_idx])
            sky.sun_rotation = z_rot
            sky.air_density = 1.2
            sky.aerosol_density = 1.6
            sky.location = (-600, y)
            col_out = sky.outputs["Color"]

        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs["B"].default_value = (*tint, 1.0)
        mul.location = (-320, y)
        nt.links.new(col_out, mul.inputs["A"])

        bg = nt.nodes.new("ShaderNodeBackground")
        bg.location = (-80, y)
        nt.links.new(mul.outputs["Result"], bg.inputs["Color"])

        for frame, weight in season_envelopes[s_idx]:
            bg.inputs["Strength"].default_value = peak_str * weight
            bg.inputs["Strength"].keyframe_insert("default_value", frame=frame)

        env_bgs.append(bg.outputs["Background"])

    add01 = nt.nodes.new("ShaderNodeAddShader")
    add01.location = (220, 200)
    nt.links.new(env_bgs[0], add01.inputs[0])
    nt.links.new(env_bgs[1], add01.inputs[1])

    add23 = nt.nodes.new("ShaderNodeAddShader")
    add23.location = (220, -160)
    nt.links.new(env_bgs[2], add23.inputs[0])
    nt.links.new(env_bgs[3], add23.inputs[1])

    add_all = nt.nodes.new("ShaderNodeAddShader")
    add_all.location = (540, 20)
    nt.links.new(add01.outputs["Shader"], add_all.inputs[0])
    nt.links.new(add23.outputs["Shader"], add_all.inputs[1])
    nt.links.new(add_all.outputs["Shader"], out.inputs["Surface"])


def build_seasonal_lights(collection: bpy.types.Collection) -> None:
    """Create directional seasonal key Sun lamp + subtle radial low-lying lake mist volume."""
    sun_data = bpy.data.lights.new(name="Key_Sun_Seasonal", type="SUN")
    sun_data.energy = 6.0
    sun_data.angle = math.radians(2.0)
    sun_data.color = (1.0, 0.87, 0.70)
    sun_obj = bpy.data.objects.new("Key_Sun_Seasonal", sun_data)
    collection.objects.link(sun_obj)
    sun_obj.location = (0.0, 0.0, 25.0)

    # (frame, energy, color_rgb, rot_x_deg, rot_z_deg, angle_deg)
    sun_keys = [
        (1,    6.0, (1.00, 0.87, 0.70), 75.0,  -62.0, 2.0),  # Spring warm golden morning side-backlight
        (576,  6.0, (1.00, 0.87, 0.70), 75.0,  -62.0, 2.0),
        (865,  4.4, (1.00, 0.97, 0.90), 44.0, -110.0, 1.4),  # Summer crisp sun -> warm golden dusk
        (1440, 3.0, (1.00, 0.78, 0.50), 75.0,  -90.0, 2.2),
        (1729, 5.2, (1.00, 0.70, 0.36), 80.0,  -62.0, 2.0),  # Autumn low golden backlight & god rays
        (2304, 5.2, (1.00, 0.70, 0.36), 80.0,  -62.0, 2.0),
        (2593, 0.62,(0.54, 0.74, 1.00), 60.0, -148.0, 3.4),  # Winter crisp blue-hour moonlight
        (3168, 0.62,(0.54, 0.74, 1.00), 60.0, -148.0, 3.4),
        (3456, 6.0, (1.00, 0.87, 0.70), 75.0,  -62.0, 2.0),  # Seamless loop back to Spring
    ]
    for f, energy, col, rx, rz, ang in sun_keys:
        sun_data.energy = energy
        sun_data.color = col
        sun_data.angle = math.radians(ang)
        sun_data.keyframe_insert("energy", frame=f)
        sun_data.keyframe_insert("color", frame=f)
        sun_data.keyframe_insert("angle", frame=f)
        sun_obj.rotation_euler = (math.radians(rx), 0.0, math.radians(rz))
        sun_obj.keyframe_insert("rotation_euler", frame=f)

    # Soft wide cylindrical lake mist volume (radius 230m, height 14m -> silky horizon blending, zero box edges!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=230.0, depth=14.0, location=(0.0, 0.0, 7.0))
    mist = bpy.context.active_object
    mist.name = "Lake_Mist_Volume"
    for c in list(mist.users_collection):
        c.objects.unlink(mist)
    collection.objects.link(mist)

    mat_mist = bpy.data.materials.new("Mat_LakeMistVolume")
    nt = mat_mist.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vs = nt.nodes.new("ShaderNodeVolumeScatter")
    vs.inputs["Color"].default_value = (0.86, 0.88, 0.90, 1.0)
    vs.inputs["Anisotropy"].default_value = 0.62

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Gentle vertical falloff (z = 0..13m) + smooth radial fade near center & outer rim
    hf = nt.nodes.new("ShaderNodeMapRange")
    hf.clamp = True
    hf.interpolation_type = "SMOOTHSTEP"
    hf.inputs["From Min"].default_value = 0.0
    hf.inputs["From Max"].default_value = 13.0
    hf.inputs["To Min"].default_value = 1.0
    hf.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], hf.inputs["Value"])

    cxy = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], cxy.inputs["X"])
    nt.links.new(sep.outputs["Y"], cxy.inputs["Y"])
    rlen = nt.nodes.new("ShaderNodeVectorMath")
    rlen.operation = "LENGTH"
    nt.links.new(cxy.outputs["Vector"], rlen.inputs[0])

    r_in = nt.nodes.new("ShaderNodeMapRange")
    r_in.clamp = True
    r_in.inputs["From Min"].default_value = 8.0
    r_in.inputs["From Max"].default_value = 34.0
    nt.links.new(rlen.outputs["Value"], r_in.inputs["Value"])

    r_out = nt.nodes.new("ShaderNodeMapRange")
    r_out.clamp = True
    r_out.inputs["From Min"].default_value = 165.0
    r_out.inputs["From Max"].default_value = 225.0
    r_out.inputs["To Min"].default_value = 1.0
    r_out.inputs["To Max"].default_value = 0.0
    nt.links.new(rlen.outputs["Value"], r_out.inputs["Value"])

    m_dens = nt.nodes.new("ShaderNodeValue")
    # Keyframe subtle seasonal lake mist density directly (zero script drivers!)
    for f, dens in [
        (1, 0.0022), (576, 0.0022),
        (865, 0.0014), (1440, 0.0018),
        (1729, 0.0042), (2304, 0.0042),
        (2593, 0.0016), (3168, 0.0016),
        (3456, 0.0022),
    ]:
        m_dens.outputs[0].default_value = dens
        m_dens.outputs[0].keyframe_insert("default_value", frame=f)

    mul1 = nt.nodes.new("ShaderNodeMath")
    mul1.operation = "MULTIPLY"
    nt.links.new(hf.outputs["Result"], mul1.inputs[0])
    nt.links.new(r_in.outputs["Result"], mul1.inputs[1])

    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = "MULTIPLY"
    nt.links.new(mul1.outputs["Value"], mul2.inputs[0])
    nt.links.new(r_out.outputs["Result"], mul2.inputs[1])

    mul3 = nt.nodes.new("ShaderNodeMath")
    mul3.operation = "MULTIPLY"
    nt.links.new(mul2.outputs["Value"], mul3.inputs[0])
    nt.links.new(m_dens.outputs[0], mul3.inputs[1])

    nt.links.new(mul3.outputs["Value"], vs.inputs["Density"])
    nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])
    mist.data.materials.append(mat_mist)
    mist.visible_shadow = False

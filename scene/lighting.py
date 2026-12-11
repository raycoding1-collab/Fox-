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

# Per-season key sun direction in WORLD space: (azimuth_deg measured CCW from +X, elevation_deg).
# Chosen for the Gate 1 compositions (qa_wide looks toward azimuth ~100 deg): Spring/Summer suns sit just right of
# frame for warm side-back light and luminous translucent canopy; Autumn backlights from inside the right third.
SUN_AZ_ELEV = {
    0: (45.0, 13.0),   # Spring dawn
    1: (-15.0, 36.0),  # Summer midday: side key from camera-right (fox & trunk lit)
    2: (105.0, 14.0),  # Autumn golden hour: low sun just behind the tree (clears the 11.3 deg ridge at az 105)
    3: (60.0, 25.0),   # Winter overcast (soft)
}
# Summer is a day-to-dusk arc across its 24 s hold (frame, azimuth, elevation): midday side key -> warm low dusk
# sun that hands off smoothly to the Autumn golden hour (all inter-season sun sweeps <= 60 deg, Bezier-eased).
SUMMER_ARC = [(865, -15.0, 36.0), (1250, -5.0, 30.0), (1440, 40.0, 14.0)]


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
    # Each HDRI is rotated so the bright sun region of its sky sits at EXACTLY the same azimuth as the seasonal
    # Key_Sun_Seasonal lamp (see SUN_AZ_ELEV below) -> one physically consistent sun per season (cast shadows point away
    # from the brightest sky). Rotation = (azimuth of the HDRI sun in texture space) - (target world azimuth).
    # Texture-space sun azimuths were measured from the CC0 EXRs (equirect peak luminance, Blender convention
    # u = 0.5 - atan2(y, x) / 2pi): belfast_sunset_puresky -36.4 deg (elev 2.6),
    # kloofendal_48d_partly_cloudy_puresky -34.2 deg (elev 48.0), kloofendal_overcast_puresky -29.5 deg (elev 23.0).
    #   Spring: soft pastel dawn sky, low warm sun breaking over the right-hand bay (belfast_sunset_puresky)
    #   Summer: luminous cumulus sky with the sun breaking from behind a cloud edge (kloofendal_48d_partly_cloudy_puresky)
    #   Autumn: low golden backlight raking across the bay through valley mist (belfast_sunset_puresky, warmer)
    #   Winter: overcast snowy blue-hour twilight (kloofendal_overcast_puresky, cold tint, no hard sun)
    season_specs = [
        (0, "spring", "belfast_sunset_puresky",              1.05, (1.05, 1.00, 0.94), math.radians(-36.4 - SUN_AZ_ELEV[0][0])),
        (1, "summer", "kloofendal_48d_partly_cloudy_puresky", 1.22, (1.06, 1.00, 0.92), math.radians(-34.2 - SUN_AZ_ELEV[1][0])),
        (2, "autumn", "belfast_sunset_puresky",              0.70, (1.10, 0.94, 0.80), math.radians(-36.4 - SUN_AZ_ELEV[2][0])),
        (3, "winter", "kloofendal_overcast_puresky",         0.52, (0.38, 0.51, 0.80), math.radians(-29.5 - SUN_AZ_ELEV[3][0])),
    ]
    # Clamp each sky's own sun hot-spot: the explicit Key_Sun_Seasonal lamp is the ONLY direct sun (no double sun,
    # no unbounded sky values) and backlit orbit frames keep the visible sky glow below display clipping (A7).
    sky_clamp = 7.5
    # Autumn looks straight into its backlit sky: a lower hot-spot clamp keeps the glow behind the canopy below the
    # A2 isolated-highlight threshold through leaf gaps (and avoids a blown, sparkling crown edge in motion)
    sky_clamp_by_season = {0: sky_clamp, 1: sky_clamp, 2: 3.2, 3: sky_clamp}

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
        if s_idx == 1:
            # Summer sky rotates with the day-to-dusk sun arc (its sun hot-spot stays behind the lamp direction)
            for f_k, az_k, _el in SUMMER_ARC:
                mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(-34.2 - az_k))
                mp.inputs["Rotation"].keyframe_insert("default_value", frame=f_k)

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
        if s_idx == 1:
            for f_k, tint_k in ((865, tint), (1250, (1.08, 0.97, 0.86)), (1440, (1.14, 0.90, 0.72))):
                mul.inputs["B"].default_value = (*tint_k, 1.0)
                mul.inputs["B"].keyframe_insert("default_value", frame=f_k)
        nt.links.new(col_out, mul.inputs["A"])

        clamp = nt.nodes.new("ShaderNodeVectorMath")
        clamp.operation = "MINIMUM"
        c_s = sky_clamp_by_season[s_idx]
        clamp.inputs[1].default_value = (c_s, c_s, c_s)
        clamp.location = (-200, y)
        nt.links.new(mul.outputs["Result"], clamp.inputs[0])

        bg = nt.nodes.new("ShaderNodeBackground")
        bg.location = (-80, y)
        nt.links.new(clamp.outputs["Vector"], bg.inputs["Color"])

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
    """Create directional seasonal key Sun lamp + 1,080 m layered alpine valley mist volume for true aerial depth & god rays."""
    sun_data = bpy.data.lights.new(name="Key_Sun_Seasonal", type="SUN")
    sun_data.energy = 10.5
    sun_data.angle = math.radians(2.2)
    sun_data.color = (1.0, 0.93, 0.82)
    sun_obj = bpy.data.objects.new("Key_Sun_Seasonal", sun_data)
    collection.objects.link(sun_obj)
    sun_obj.location = (0.0, 0.0, 25.0)

    # (frame, energy, color_rgb, rot_x_deg, rot_z_deg, angle_deg); rot_x = 90 - elevation, rot_z = azimuth + 90
    def _rot(season: int) -> tuple[float, float]:
        az, el = SUN_AZ_ELEV[season]
        return 90.0 - el, az + 90.0

    sp, su, au, wi = _rot(0), _rot(1), _rot(2), _rot(3)
    su_mid = (90.0 - SUMMER_ARC[1][2], SUMMER_ARC[1][1] + 90.0)
    su_dusk = (90.0 - SUMMER_ARC[2][2], SUMMER_ARC[2][1] + 90.0)
    sun_keys = [
        (1,    10.0, (1.00, 0.84, 0.68), *sp, 2.2),  # Spring: low warm pastel dawn sun from the right-hand bay
        (576,  10.0, (1.00, 0.84, 0.68), *sp, 2.2),
        (865,  10.2, (1.00, 0.93, 0.80), *su, 1.2),  # Summer midday: crisp sun breaking from a cumulus edge
        (1250, 9.8,  (1.00, 0.88, 0.70), *su_mid, 1.3),  # late afternoon
        (1440, 7.6,  (1.00, 0.74, 0.46), *su_dusk, 1.5),  # golden dusk (fireflies + lantern come alive)
        (1729, 8.6,  (1.00, 0.70, 0.40), *au, 1.4),  # Autumn: low golden backlight through valley mist
        (2304, 8.6,  (1.00, 0.70, 0.40), *au, 1.4),
        (2593, 0.42, (0.70, 0.80, 1.00), *wi, 12.0),  # Winter: deep overcast blue hour (very soft, faint directional cue)
        (3168, 0.42, (0.70, 0.80, 1.00), *wi, 12.0),
        (3456, 10.0, (1.00, 0.84, 0.68), *sp, 2.2),  # Seamless loop back to Spring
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

    # Expansive alpine valley mist volume (radius 1,080 m, height 68 m -> true 3-range aerial perspective + golden god rays!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1080.0, depth=68.0, location=(0.0, 0.0, 34.0))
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
    vs.inputs["Color"].default_value = (0.88, 0.90, 0.92, 1.0)
    # High forward scattering anisotropy (0.84) makes backlit Autumn & Spring sun carve luminous volumetric shafts!
    vs.inputs["Anisotropy"].default_value = 0.84

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Layered height falloff: thicker low mist over the lake (z = 0..14m) + soft high valley aerial haze (up to 62m)
    hf_low = nt.nodes.new("ShaderNodeMapRange")
    hf_low.clamp = True
    hf_low.interpolation_type = "SMOOTHSTEP"
    hf_low.inputs["From Min"].default_value = 0.0
    hf_low.inputs["From Max"].default_value = 18.0
    hf_low.inputs["To Min"].default_value = 1.0
    hf_low.inputs["To Max"].default_value = 0.22
    nt.links.new(sep.outputs["Z"], hf_low.inputs["Value"])

    hf_top = nt.nodes.new("ShaderNodeMapRange")
    hf_top.clamp = True
    hf_top.interpolation_type = "SMOOTHSTEP"
    hf_top.inputs["From Min"].default_value = 18.0
    hf_top.inputs["From Max"].default_value = 64.0
    hf_top.inputs["To Min"].default_value = 1.0
    hf_top.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], hf_top.inputs["Value"])

    hf = nt.nodes.new("ShaderNodeMath")
    hf.operation = "MULTIPLY"
    nt.links.new(hf_low.outputs["Result"], hf.inputs[0])
    nt.links.new(hf_top.outputs["Result"], hf.inputs[1])

    mist_n = nt.nodes.new("ShaderNodeTexNoise")
    mist_n.inputs["Scale"].default_value = 0.025
    mist_n.inputs["Detail"].default_value = 3.0
    nt.links.new(geom.outputs["Position"], mist_n.inputs["Vector"])

    mn_map = nt.nodes.new("ShaderNodeMapRange")
    mn_map.clamp = True
    mn_map.inputs["From Min"].default_value = 0.25
    mn_map.inputs["From Max"].default_value = 0.75
    mn_map.inputs["To Min"].default_value = 0.70
    mn_map.inputs["To Max"].default_value = 1.30
    nt.links.new(mist_n.outputs["Fac"], mn_map.inputs["Value"])

    cxy = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], cxy.inputs["X"])
    nt.links.new(sep.outputs["Y"], cxy.inputs["Y"])
    rlen = nt.nodes.new("ShaderNodeVectorMath")
    rlen.operation = "LENGTH"
    nt.links.new(cxy.outputs["Vector"], rlen.inputs[0])

    # Keep immediate camera lens crisp (r < 4m low) while allowing glowing shafts right behind the cherry canopy!
    # v4.3 radial profile: densest low lake air around the island (so a low backlight carves visible shafts through
    # the canopy), thinning to ~35% by 300 m so the forested ranges stay legible. (v4.0-v4.2 kept the island clear.)
    r_in = nt.nodes.new("ShaderNodeMapRange")
    r_in.clamp = True
    r_in.interpolation_type = "SMOOTHSTEP"
    r_in.inputs["From Min"].default_value = 60.0
    r_in.inputs["From Max"].default_value = 300.0
    r_in.inputs["To Min"].default_value = 1.0
    r_in.inputs["To Max"].default_value = 0.35
    nt.links.new(rlen.outputs["Value"], r_in.inputs["Value"])

    r_out = nt.nodes.new("ShaderNodeMapRange")
    r_out.clamp = True
    r_out.inputs["From Min"].default_value = 740.0
    r_out.inputs["From Max"].default_value = 1060.0
    r_out.inputs["To Min"].default_value = 1.0
    r_out.inputs["To Max"].default_value = 0.0
    nt.links.new(rlen.outputs["Value"], r_out.inputs["Value"])

    m_dens = nt.nodes.new("ShaderNodeValue")
    # Calibrated for 1 km alpine valley scale (creates silky multi-range mountain separation + golden Autumn god rays without milky wash!)
    for f, dens in [
        # v4.3 near-island densities (far field is ~35% of these via r_in)
        (1,    0.0012), (576,  0.0012),  # Spring dawn lake mist (v4.4 thinner: the far shore must read)
        (865,  0.0013), (1250, 0.0016), (1440, 0.0026),  # Summer clear midday -> humid golden dusk haze
        (1729, 0.0020), (2304, 0.0020),  # Autumn valley mist carrying low backlit sun shafts (v4.4: lake reads)
        (2593, 0.0028), (3168, 0.0028),  # Winter snowy blue-hour haze
        (3456, 0.0012),
    ]:
        m_dens.outputs[0].default_value = dens
        m_dens.outputs[0].keyframe_insert("default_value", frame=f)

    mul1 = nt.nodes.new("ShaderNodeMath")
    mul1.operation = "MULTIPLY"
    nt.links.new(hf.outputs["Value"], mul1.inputs[0])
    nt.links.new(r_in.outputs["Result"], mul1.inputs[1])

    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = "MULTIPLY"
    nt.links.new(mul1.outputs["Value"], mul2.inputs[0])
    nt.links.new(r_out.outputs["Result"], mul2.inputs[1])

    mul3 = nt.nodes.new("ShaderNodeMath")
    mul3.operation = "MULTIPLY"
    nt.links.new(mul2.outputs["Value"], mul3.inputs[0])
    nt.links.new(mn_map.outputs["Result"], mul3.inputs[1])

    mul4 = nt.nodes.new("ShaderNodeMath")
    mul4.operation = "MULTIPLY"
    nt.links.new(mul3.outputs["Value"], mul4.inputs[0])
    nt.links.new(m_dens.outputs[0], mul4.inputs[1])

    nt.links.new(mul4.outputs["Value"], vs.inputs["Density"])
    nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])
    mist.data.materials.append(mat_mist)
    mist.visible_shadow = False

"""Fixed QA cameras + continuous 360-degree film orbit camera (Section 8.3 & Phase 2/6)."""

import math
import bpy
from mathutils import Vector
from scene.config import QA_CAMERAS, TOTAL_FRAMES


def _aim_camera_at(cam_obj: bpy.types.Object, target_pos: tuple[float, float, float]) -> None:
    direction = Vector(target_pos) - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def create_qa_cameras(collection: bpy.types.Collection) -> dict[str, bpy.types.Object]:
    """Create the six fixed QA cameras plus the continuous 360-degree orbit film camera."""
    created = {}
    for name, spec in QA_CAMERAS.items():
        cam_data = bpy.data.cameras.new(name)
        cam_data.lens = spec["lens"]
        cam_data.sensor_width = 36.0
        cam_data.clip_start = 0.05
        cam_data.clip_end = 2500.0
        cam_data.dof.use_dof = True
        cam_data.dof.aperture_fstop = spec["fstop"]
        cam_data.dof.focus_distance = (Vector(spec["target"]) - Vector(spec["location"])).length

        cam_obj = bpy.data.objects.new(name, cam_data)
        cam_obj.location = Vector(spec["location"])
        _aim_camera_at(cam_obj, spec["target"])
        cam_obj["qa_description"] = spec["description"]
        collection.objects.link(cam_obj)
        created[name] = cam_obj

    # Dedicated Edo armor & silk lacing macro camera (`qa_armor_macro`) for Gate 3 lookdev & 8K still #6
    arm_data = bpy.data.cameras.new("qa_armor_macro")
    arm_data.lens = 85.0
    arm_data.sensor_width = 36.0
    arm_data.clip_start = 0.05
    arm_data.clip_end = 2500.0
    arm_data.dof.use_dof = True
    arm_data.dof.aperture_fstop = 7.1
    arm_loc = Vector((0.36, -1.44, 1.09))
    arm_tgt = Vector((0.0, -0.465, 1.07))
    arm_data.dof.focus_distance = (arm_tgt - arm_loc).length
    arm_obj = bpy.data.objects.new("qa_armor_macro", arm_data)
    arm_obj.location = arm_loc
    _aim_camera_at(arm_obj, tuple(arm_tgt))
    arm_obj["qa_description"] = "85 mm macro targeting black urushi do-maru plates, indigo silk odoshi lacing, aged brass fox-sakura mon, and adjacent white chest ruff."
    collection.objects.link(arm_obj)
    created["qa_armor_macro"] = arm_obj

    # Full-island establishing wide used for transition evidence (A14: ring-shaped season front visible whole)
    tw_data = bpy.data.cameras.new("qa_transition_wide")
    tw_data.lens = 22.5
    tw_data.sensor_width = 36.0
    tw_data.clip_start = 0.05
    tw_data.clip_end = 2500.0
    tw_data.dof.use_dof = True
    tw_data.dof.aperture_fstop = 5.6
    tw_loc = Vector((2.8, -10.8, 1.65))
    tw_tgt = Vector((-0.2, 1.0, 2.6))
    tw_data.dof.focus_distance = (tw_tgt - tw_loc).length
    tw_obj = bpy.data.objects.new("qa_transition_wide", tw_data)
    tw_obj.location = tw_loc
    _aim_camera_at(tw_obj, tuple(tw_tgt))
    tw_obj["qa_description"] = "Full-island establishing wide for season-transition evidence: whole island, crown and shelf in frame."
    collection.objects.link(tw_obj)
    created["qa_transition_wide"] = tw_obj

    # Continuous 1-take 360-degree film orbit camera (`cam_orbit_main`)
    # Seamless loop: frame 1 == frame TOTAL_FRAMES + 1 (exact periodic trig path around the island)
    target_empty = bpy.data.objects.new("Orbit_Focus_Target", None)
    target_empty.empty_display_type = "PLAIN_AXES"
    target_empty.location = Vector((0.0, -0.10, 2.55))
    collection.objects.link(target_empty)

    orb_data = bpy.data.cameras.new("cam_orbit_main")
    orb_data.lens = 24.5
    orb_data.sensor_width = 36.0
    orb_data.clip_start = 0.05
    orb_data.clip_end = 2500.0
    orb_data.dof.use_dof = True
    orb_data.dof.focus_object = target_empty
    orb_data.dof.aperture_fstop = 4.0

    orb_obj = bpy.data.objects.new("cam_orbit_main", orb_data)
    collection.objects.link(orb_obj)

    # Track-to constraint keeps camera smoothly aimed at the fox/tree focal heart
    trk = orb_obj.constraints.new(type="TRACK_TO")
    trk.target = target_empty
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    # Frame-pure periodic orbital trajectory (starting at front-3/4 angle -68 deg, sweeping 360 deg cleanly with 100% uncropped crown headroom!)
    # Seamless loop: the final key sits at frame TOTAL_FRAMES + 1 (never rendered) with the SAME pose as frame 1, and
    # every location F-curve gets a Cycles modifier so Bezier handles are computed cyclically. Frame TOTAL_FRAMES is
    # therefore exactly one step before frame 1 -> no duplicated frame and no ease-out/ease-in speed dip at the seam.
    n_keys = 72
    trunk_az = math.radians(150.0)
    for ki in range(n_keys + 1):
        u = ki / n_keys
        frame = 1 + int(round(u * TOTAL_FRAMES))
        ang = math.radians(-68.0) + 2.0 * math.pi * u
        d_ang = math.atan2(math.sin(ang - trunk_az), math.cos(ang - trunk_az))
        trunk_clear = math.exp(-((d_ang / 0.65) ** 2))
        radius = 12.8 - 0.8 * math.sin(4.0 * math.pi * u) + 2.6 * trunk_clear
        height = 2.18 + 0.40 * math.cos(2.0 * math.pi * u) + 2.45 * trunk_clear
        orb_obj.location = Vector((radius * math.cos(ang), radius * math.sin(ang), height))
        orb_obj.keyframe_insert("location", frame=frame)

    _make_fcurves_cyclic(orb_obj)
    created["cam_orbit_main"] = orb_obj
    created["cam_film_main"] = create_film_camera(collection)
    return created


# --- Gate 6 one-take film camera ---------------------------------------------------------------------------
# One revolution per 36 s season cycle (24 s hold + 12 s transition), 4 revolutions per 144 s loop.
# Within each cycle, phase s in [0, 1): the camera pushes in to a close fox portrait at mid-hold (s = 1/3) and
# pulls back to the wide island view at mid-transition (s = 5/6) so every ring-shaped season front is seen whole.
# Everything is a smooth periodic function of s (cosine blends), keyed every 6 frames with cyclic F-curves, so the
# move has no velocity discontinuities anywhere, including across the 3456 -> 1 loop seam.
FILM_CYCLE_FRAMES = TOTAL_FRAMES // 4
FILM_ISLAND_TARGET = Vector((-0.15, 0.05, 2.45))
FILM_FOX_TARGET = Vector((0.0, -0.36, 1.42))     # fox head / eye line
FILM_ISLAND_CENTER = Vector((0.0, 0.0, 0.0))
FILM_FOX_CENTER = Vector((0.0, -0.30, 0.0))
FILM_CLOSE_AZ = math.radians(-78.0)               # close-up from the fox's front three-quarter (fox faces -Y)


# Winter gets its own move instead of repeating the other seasons' orbit exactly (owner note 2026-12-12): a low,
# frontal, longer-lens portrait in the snowfall at mid-hold, then a slow crane up to look down on the fox in the snow,
# settling back onto the common path before the thaw. Each offset is a sin^4 window (zero value, slope and curvature
# at both ends), so the move stays C2-continuous; frames outside cycle 3, s < WINTER_VAR_END (2593-3145), are unchanged.
WINTER_CYCLE = 3
WINTER_VAR_END = 0.64


def _win(s: float, a: float, b: float) -> float:
    if s <= a or s >= b:
        return 0.0
    return math.sin(math.pi * (s - a) / (b - a)) ** 4


def film_camera_state(frame: float) -> dict:
    """Pure function of the frame: camera position, look-at target, lens and f-stop of cam_film_main."""
    u = ((frame - 1) % TOTAL_FRAMES) / TOTAL_FRAMES
    cyc = u * 4.0
    s = cyc - math.floor(cyc)
    wide = 0.5 + 0.5 * math.cos(2.0 * math.pi * (s - 5.0 / 6.0))   # 1 at mid-transition, 0 at mid-hold
    close = 1.0 - wide
    # Angular speed eases down in the close-up (less background whip) and up in the wide (integrates to 2pi/cycle)
    az = FILM_CLOSE_AZ + 2.0 * math.pi * (cyc - 1.0 / 3.0) + 0.30 * math.sin(2.0 * math.pi * (s - 5.0 / 6.0))
    radius = 3.4 + (12.6 - 3.4) * wide
    height = 1.30 + (2.45 - 1.30) * wide
    lens = 24.5 + (50.0 - 24.5) * close
    w_crane = 0.0
    if int(math.floor(cyc)) == WINTER_CYCLE:
        w_low = _win(s, 0.0, 0.60)               # peaks at the winter portrait
        w_crane = _win(s, 0.30, WINTER_VAR_END)  # peaks ~frame 3000
        az -= math.radians(12.0) * w_low         # frontal instead of three-quarter
        radius += 0.9 * w_low
        lens += 15.0 * w_low                     # 65 mm: the snowfall compresses behind the fox
        height += -0.50 * w_low + 3.0 * w_crane
    center = FILM_FOX_CENTER.lerp(FILM_ISLAND_CENTER, wide)
    target = FILM_FOX_TARGET.lerp(FILM_ISLAND_TARGET, wide)
    if w_crane > 0.0:
        target = target.lerp(FILM_FOX_TARGET - Vector((0.0, 0.0, 0.35)), 0.85 * w_crane)  # keep the fox centred from above
    loc = Vector((center.x + radius * math.cos(az), center.y + radius * math.sin(az), height))
    return {
        "location": loc,
        "target": target,
        "lens": lens,
        "fstop": 4.0 - 1.2 * close,
        "phase": s,
        "wide": wide,
    }


def create_film_camera(collection: bpy.types.Collection) -> bpy.types.Object:
    tgt = bpy.data.objects.new("Film_Focus_Target", None)
    tgt.empty_display_type = "PLAIN_AXES"
    collection.objects.link(tgt)

    cdata = bpy.data.cameras.new("cam_film_main")
    cdata.sensor_width = 36.0
    cdata.clip_start = 0.05
    cdata.clip_end = 2500.0
    cdata.dof.use_dof = True
    cdata.dof.focus_object = tgt
    cam = bpy.data.objects.new("cam_film_main", cdata)
    collection.objects.link(cam)
    trk = cam.constraints.new(type="TRACK_TO")
    trk.target = tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    step = 6
    for frame in range(1, TOTAL_FRAMES + 2, step):
        st = film_camera_state(frame)
        cam.location = st["location"]
        tgt.location = st["target"]
        cdata.lens = st["lens"]
        cdata.dof.aperture_fstop = st["fstop"]
        cam.keyframe_insert("location", frame=frame)
        tgt.keyframe_insert("location", frame=frame)
        cdata.keyframe_insert("lens", frame=frame)
        cdata.dof.keyframe_insert("aperture_fstop", frame=frame)
    # Final key exactly one loop after frame 1 (TOTAL_FRAMES + 1 == frame 1 pose), then cyclic F-curves
    st = film_camera_state(TOTAL_FRAMES + 1)
    cam.location, tgt.location, cdata.lens, cdata.dof.aperture_fstop = st["location"], st["target"], st["lens"], st["fstop"]
    for obj, path in ((cam, "location"), (tgt, "location"), (cdata, "lens")):
        obj.keyframe_insert(path, frame=TOTAL_FRAMES + 1)
    cdata.dof.keyframe_insert("aperture_fstop", frame=TOTAL_FRAMES + 1)
    _make_fcurves_cyclic(cam)
    _make_fcurves_cyclic(tgt)
    _make_fcurves_cyclic(cdata)
    cam["qa_description"] = "Gate 6 one-take film camera: 1 orbit per season cycle, close fox portrait mid-hold, wide island mid-transition, seamless loop."
    return cam


def _make_fcurves_cyclic(obj: bpy.types.Object) -> None:
    """Add a Cycles modifier to every F-curve of obj's action (Blender 5.x slotted-action API)."""
    from bpy_extras import anim_utils

    ad = obj.animation_data
    if ad is None or ad.action is None:
        return
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    if cb is None:
        return
    for fc in cb.fcurves:
        if not any(m.type == "CYCLES" for m in fc.modifiers):
            fc.modifiers.new("CYCLES")
        fc.update()

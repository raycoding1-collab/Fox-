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
    return created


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

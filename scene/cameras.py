"""Fixed QA cameras used across every gate (Section 8.3)."""

import bpy
from mathutils import Vector
from scene.config import QA_CAMERAS


def _aim_camera_at(cam_obj: bpy.types.Object, target_pos: tuple[float, float, float]) -> None:
    direction = Vector(target_pos) - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def create_qa_cameras(collection: bpy.types.Collection) -> dict[str, bpy.types.Object]:
    """Create the six fixed QA cameras with physical lens and DoF settings."""
    created = {}
    for name, spec in QA_CAMERAS.items():
        cam_data = bpy.data.cameras.new(name)
        cam_data.lens = spec["lens"]
        cam_data.sensor_width = 36.0
        cam_data.clip_start = 0.05
        cam_data.clip_end = 500.0
        cam_data.dof.use_dof = True
        cam_data.dof.aperture_fstop = spec["fstop"]
        cam_data.dof.focus_distance = (Vector(spec["target"]) - Vector(spec["location"])).length

        cam_obj = bpy.data.objects.new(name, cam_data)
        cam_obj.location = Vector(spec["location"])
        _aim_camera_at(cam_obj, spec["target"])
        cam_obj["qa_description"] = spec["description"]
        collection.objects.link(cam_obj)
        created[name] = cam_obj

    return created

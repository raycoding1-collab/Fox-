#!/usr/bin/env python3
"""Deterministic loader & cleaner for multi-view Hunyuan3D-2mv sculpted Hero Fox .glb base meshes.

Imports `build/assets/fox_base/fox_head_hires_base.glb` (and optionally
`fox_full_character_base.glb`), normalizes scale & axes to match the approved Gate 1 Option A
proportions (`Fox_Hero` facing `-Y`, head centered at `z = 0.90..1.15 m` local), removes any
non-manifold edges or floaters via Blender VOXEL remesh, and returns a watertight smooth mesh
ready for recessed optical eyes, black nose, and 50,000+ Huang 3D Hair Curves!
"""

from __future__ import annotations

import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
FOX_BASE_DIR = REPO_ROOT / "build" / "assets" / "fox_base"


def load_clean_sculpted_mesh(
    glb_path: Path,
    target_height: float,
    target_bottom_z: float,
    voxel_size: float = 0.0045,
    rot_z_deg: float = 0.0,
) -> bpy.types.Mesh | None:
    """Import a .glb sculpted mesh, clean floaters, normalize height/axes, voxel-remesh to watertight manifold."""
    if not glb_path.exists():
        return None

    before_objs = set(bpy.data.objects)
    before_mats = set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported = [o for o in bpy.data.objects if o not in before_objs and o.type == "MESH"]
    if not imported:
        return None

    # Keep the largest mesh component (discards any tiny stray glTF helper nodes)
    imported.sort(key=lambda o: len(o.data.polygons), reverse=True)
    hero = imported[0]
    for extra in imported[1:]:
        bpy.data.objects.remove(extra, do_unlink=True)
    # Remove any non-mesh empties created by glTF importer
    for o in list(bpy.data.objects):
        if o not in before_objs and o != hero:
            bpy.data.objects.remove(o, do_unlink=True)

    # Bake world transform into mesh vertices
    mw = hero.matrix_world.copy()
    bm = bmesh.new()
    bm.from_mesh(hero.data)
    bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)

    if rot_z_deg != 0.0:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(rot_z_deg), 3, "Z"), verts=bm.verts)

    # Normalize scale so Z-span == target_height, XY centered at 0, bottom at target_bottom_z
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    z_min, z_max = min(zs), max(zs)
    span_z = max(1e-4, z_max - z_min)
    scale = target_height / span_z

    for v in bm.verts:
        v.co = Vector(((v.co.x - cx) * scale, (v.co.y - cy) * scale, (v.co.z - z_min) * scale + target_bottom_z))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"Sculpted_{glb_path.stem}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    # Delete temporary imported object & unused glTF materials
    bpy.data.objects.remove(hero, do_unlink=True)
    for m in list(bpy.data.materials):
        if m not in before_mats and m.users == 0:
            bpy.data.materials.remove(m)

    # Apply watertight VOXEL remesh + gentle Lapacian smooth via evaluated depsgraph so A8 passes 100%
    tmp_obj = bpy.data.objects.new("_TmpRemesh", mesh)
    bpy.context.scene.collection.objects.link(tmp_obj)
    rem = tmp_obj.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel_size
    rem.use_smooth_shade = True

    sm = tmp_obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.35
    sm.iterations = 2

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = tmp_obj.evaluated_get(deps)
    clean_mesh = bpy.data.meshes.new_from_object(eval_obj, depsgraph=deps)
    clean_mesh.name = f"Clean_{glb_path.stem}_Mesh"
    for p in clean_mesh.polygons:
        p.use_smooth = True

    bpy.data.objects.remove(tmp_obj, do_unlink=True)
    bpy.data.meshes.remove(mesh)
    return clean_mesh


def find_fox_head_glb() -> Path | None:
    p = FOX_BASE_DIR / "fox_head_hires_base.glb"
    return p if p.exists() else None


def find_fox_full_glb() -> Path | None:
    p = FOX_BASE_DIR / "fox_full_character_base.glb"
    return p if p.exists() else None

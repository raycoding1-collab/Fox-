#!/usr/bin/env python3
"""Blender headless scene checks: A8 (Geometry), A9 (Interpenetration), A10 (Materials), A11 (Scale), A14 (Timing)."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from scene.config import SCALE_TARGETS, TOTAL_FRAMES


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Run Blender scene QA checks (A8, A9, A10, A11, A14)")
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def check_a8_geometry() -> dict:
    """Check hero meshes for non-manifold edges, NaN verts, and inverted closed-shell normals."""
    hero_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("qa_hero")]
    mesh_reports = []
    all_ok = True

    for obj in hero_objs:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
        nan_verts = sum(
            1 for v in bm.verts
            if any(math.isnan(c) or math.isinf(c) for c in v.co)
        )
        # Signed volume > 0 on a closed manifold shell confirms outward normals
        signed_vol = float(bm.calc_volume(signed=True)) if non_manifold == 0 else 0.0
        flipped_normals = (non_manifold == 0) and (signed_vol < 0.0)
        bm.free()

        ok = (non_manifold == 0) and (nan_verts == 0) and (not flipped_normals)
        all_ok = all_ok and ok
        mesh_reports.append({
            "object": obj.name,
            "non_manifold_edges": non_manifold,
            "nan_verts": nan_verts,
            "signed_volume": round(signed_vol, 5),
            "flipped_normals": flipped_normals,
            "pass": ok,
        })

    return {
        "check_id": "A8",
        "name": "Geometry hygiene",
        "threshold": "0 non-manifold edges, 0 flipped normals, 0 NaN verts on hero meshes",
        "checked_count": len(mesh_reports),
        "pass": len(mesh_reports) > 0 and all_ok,
        "meshes": mesh_reports,
    }


def _point_inside_bvh(bvh: BVHTree, point: Vector) -> bool:
    """Odd-even raycast test along +X to check if a point lies inside a closed mesh BVH."""
    direction = Vector((1.0, 0.0, 0.0))
    origin = point.copy()
    hits = 0
    for _ in range(32):
        loc, _norm, _idx, _dist = bvh.ray_cast(origin, direction)
        if loc is None:
            break
        hits += 1
        origin = loc + direction * 1e-4
    return (hits % 2) == 1


def check_a9_interpenetration() -> dict:
    """Check armor vs fox body BVH overlap and fur curve points inside armor meshes."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    fox_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("qa_role") == "fox_body"]
    armor_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("qa_role") == "armor"]
    fur_objs = [o for o in bpy.data.objects if o.type == "CURVES"]

    overlaps = []
    armor_bvhs = []
    for a in armor_objs:
        bm_a = bmesh.new()
        bm_a.from_object(a, depsgraph)
        bmesh.ops.transform(bm_a, matrix=a.matrix_world, verts=bm_a.verts)
        bvh_a = BVHTree.FromBMesh(bm_a)
        armor_bvhs.append((a.name, bvh_a))
        bm_a.free()

    for f in fox_objs:
        bm_f = bmesh.new()
        bm_f.from_object(f, depsgraph)
        bmesh.ops.transform(bm_f, matrix=f.matrix_world, verts=bm_f.verts)
        bvh_f = BVHTree.FromBMesh(bm_f)
        bm_f.free()

        for a_name, bvh_a in armor_bvhs:
            pairs = bvh_f.overlap(bvh_a)
            if pairs:
                overlaps.append({"fox": f.name, "armor": a_name, "overlapping_face_pairs": len(pairs)})

    total_fur_pts = 0
    inside_fur_pts = 0
    for fur in fur_objs:
        mw = fur.matrix_world
        pts = fur.data.points
        step = max(1, len(pts) // 5000)  # Sample up to 5000 points per curves object for speed
        for i in range(0, len(pts), step):
            wpt = mw @ pts[i].co
            total_fur_pts += 1
            if any(_point_inside_bvh(bvh_a, wpt) for _, bvh_a in armor_bvhs):
                inside_fur_pts += 1

    fur_pct = (100.0 * inside_fur_pts / total_fur_pts) if total_fur_pts > 0 else 0.0
    ok = (len(overlaps) == 0) and (fur_pct < 0.5)
    return {
        "check_id": "A9",
        "name": "Interpenetration",
        "threshold": "0 armor-body overlaps; < 0.5% fur points inside armor",
        "armor_body_overlaps": overlaps,
        "fur_points_checked": total_fur_pts,
        "fur_points_inside_percent": round(fur_pct, 4),
        "pass": ok,
    }


def check_a10_materials() -> dict:
    """Audit linear albedo of every non-metal Principled BSDF (must be within [0.02, 0.90])."""
    mat_reports = []
    all_ok = True

    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.type != "BSDF_PRINCIPLED":
                continue
            metallic = float(node.inputs["Metallic"].default_value)
            if metallic >= 0.5:
                continue  # Metals exempt from dielectric albedo bounds

            base_inp = node.inputs["Base Color"]
            if not base_inp.is_linked:
                r, g, b = [float(base_inp.default_value[i]) for i in range(3)]
                min_c, max_c = min(r, g, b), max(r, g, b)
                ok = (min_c >= 0.02) and (max_c <= 0.90)
                all_ok = all_ok and ok
                mat_reports.append({
                    "material": mat.name,
                    "node": node.name,
                    "rgb": [round(r, 4), round(g, 4), round(b, 4)],
                    "pass": ok,
                })
            else:
                mat_reports.append({
                    "material": mat.name,
                    "node": node.name,
                    "linked": True,
                    "pass": True,
                })

    return {
        "check_id": "A10",
        "name": "Material plausibility",
        "threshold": "All non-metal linear albedos in [0.02, 0.90]",
        "checked_count": len(mat_reports),
        "pass": len(mat_reports) > 0 and all_ok,
        "materials": mat_reports,
    }


def check_a11_scale() -> dict:
    """Verify world-space real-world dimensions of hero objects within +/-10% of targets."""
    scale_reports = []
    all_ok = True

    for obj_name, spec in SCALE_TARGETS.items():
        obj = bpy.data.objects.get(obj_name)
        if obj is None:
            all_ok = False
            scale_reports.append({"object": obj_name, "error": "Missing object", "pass": False})
            continue

        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        xs = [c.x for c in corners]
        ys = [c.y for c in corners]
        zs = [c.z for c in corners]
        dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
        tol = spec["tolerance"]

        if "diameter_xy" in spec:
            target = spec["diameter_xy"]
            measured = 0.5 * (dx + dy)
            metric = "diameter_xy"
        else:
            target = spec["height_z"]
            measured = dz
            metric = "height_z"

        rel_err = abs(measured - target) / target
        ok = rel_err <= tol
        all_ok = all_ok and ok
        scale_reports.append({
            "object": obj_name,
            "metric": metric,
            "target_m": target,
            "measured_m": round(measured, 4),
            "rel_error_percent": round(rel_err * 100.0, 2),
            "tolerance_percent": round(tol * 100.0, 1),
            "pass": ok,
        })

    return {
        "check_id": "A11",
        "name": "Real-world scale",
        "threshold": "Within +/-10% of brief targets",
        "pass": all_ok,
        "objects": scale_reports,
    }


def check_a14_timing() -> dict:
    """Verify SeasonController custom properties and transition durations (10-20 s each)."""
    ctrl = bpy.data.objects.get("SeasonController")
    if ctrl is None:
        return {"check_id": "A14", "name": "Timing", "pass": False, "error": "SeasonController missing"}

    required_props = [
        "SeasonFrom", "SeasonTo", "FrontCenter", "FrontRadius", "FrontWidth",
        "FrontNoise", "SnowAmount", "IceAmount", "Wetness", "WindStrength",
    ]
    missing = [p for p in required_props if p not in ctrl]
    durations = list(ctrl.get("TransitionDurationsSec", []))
    durations_ok = len(durations) == 4 and all(10.0 <= float(d) <= 20.0 for d in durations)
    frames_ok = int(bpy.context.scene.frame_end) == TOTAL_FRAMES

    return {
        "check_id": "A14",
        "name": "Timing & SeasonController",
        "threshold": "4 transitions of 10-20 s each; all 10 SeasonController properties present",
        "missing_properties": missing,
        "transition_durations_sec": durations,
        "total_frames": int(bpy.context.scene.frame_end),
        "pass": (len(missing) == 0) and durations_ok and frames_ok,
    }


def main() -> int:
    args = parse_args()
    a8 = check_a8_geometry()
    a9 = check_a9_interpenetration()
    a10 = check_a10_materials()
    a11 = check_a11_scale()
    a14 = check_a14_timing()

    overall = all(c["pass"] for c in (a8, a9, a10, a11, a14))
    report = {
        "blend_file": bpy.data.filepath,
        "blender_version": bpy.app.version_string,
        "working_space": bpy.data.colorspace.working_space,
        "pass": overall,
        "checks": {
            "A8": a8,
            "A9": a9,
            "A10": a10,
            "A11": a11,
            "A14": a14,
        },
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for k, c in report["checks"].items():
        print(f"[{k}] {'PASS' if c['pass'] else 'FAIL'} — {c['name']}")
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())

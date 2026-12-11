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
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from scene.config import SCALE_TARGETS, TOTAL_FRAMES


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Run Blender scene QA checks (A8, A9, A10, A11, A14)")
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def check_a8_geometry() -> dict:
    """Check evaluated hero meshes for non-manifold edges, NaN verts, degenerate faces, and flipped/inconsistent normals."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    hero_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("qa_hero")]
    mesh_reports = []
    all_ok = True

    for obj in hero_objs:
        bm = bmesh.new()
        bm.from_object(obj, depsgraph)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
        inconsistent_normal_edges = sum(1 for e in bm.edges if e.is_manifold and not e.is_contiguous)
        nan_verts = sum(
            1 for v in bm.verts
            if any(math.isnan(c) or math.isinf(c) for c in v.co)
        )
        degenerate_faces = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
        # Signed volume > 0 on a closed manifold shell confirms outward normals (only when all verts finite)
        if non_manifold == 0 and inconsistent_normal_edges == 0 and nan_verts == 0:
            raw_vol = float(bm.calc_volume(signed=True))
            signed_vol = round(raw_vol, 5) if math.isfinite(raw_vol) else None
        else:
            signed_vol = None
        inverted_shell = (signed_vol is not None) and (signed_vol < 0.0)
        flipped_normals = (inconsistent_normal_edges > 0) or inverted_shell
        bm.free()

        ok = (non_manifold == 0) and (nan_verts == 0) and (degenerate_faces == 0) and (not flipped_normals)
        all_ok = all_ok and ok
        mesh_reports.append({
            "object": obj.name,
            "non_manifold_edges": non_manifold,
            "inconsistent_normal_edges": inconsistent_normal_edges,
            "nan_verts": nan_verts,
            "degenerate_faces": degenerate_faces,
            "signed_volume": signed_vol,
            "flipped_normals": flipped_normals,
            "pass": ok,
        })

    return {
        "check_id": "A8",
        "name": "Geometry hygiene",
        "threshold": "0 non-manifold edges, 0 flipped/inconsistent normals, 0 NaN verts, 0 degenerate faces on evaluated hero meshes",
        "checked_count": len(mesh_reports),
        "pass": len(mesh_reports) > 0 and all_ok,
        "meshes": mesh_reports,
    }


def _point_inside_bvh(bvh: BVHTree, point: Vector) -> bool:
    """Majority-vote parity raycast across 3 non-axis-aligned directions to avoid edge grazing on layered armor."""
    rays = (
        Vector((1.0, 0.1732, 0.0913)).normalized(),
        Vector((-0.2311, 1.0, 0.1427)).normalized(),
        Vector((0.1193, -0.1841, 1.0)).normalized(),
    )
    inside_votes = 0
    for direction in rays:
        origin = point.copy()
        hits = 0
        for _ in range(64):
            loc, _norm, _idx, _dist = bvh.ray_cast(origin, direction)
            if loc is None:
                break
            hits += 1
            origin = loc + direction * 1e-4
        if (hits % 2) == 1:
            inside_votes += 1
    return inside_votes >= 2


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
        fur_eval = fur.evaluated_get(depsgraph)
        mw = fur_eval.matrix_world
        pts = fur_eval.data.points
        n_pts = len(pts)
        if n_pts == 0:
            continue
        if n_pts <= 5000:
            indices = range(n_pts)
        else:
            # Coprime stride avoids aliasing with fixed points-per-curve strand counts
            stride = max(1, n_pts // 5000)
            while stride > 1 and (stride % 2 == 0 or stride % 3 == 0 or stride % 5 == 0):
                stride += 1
            indices = range(0, n_pts, stride)
        for i in indices:
            wpt = mw @ pts[i].position
            total_fur_pts += 1
            if any(_point_inside_bvh(bvh_a, wpt) for _, bvh_a in armor_bvhs):
                inside_fur_pts += 1

    # When the armour is modelled as part of the fox body (Hero Fox v9: no separate armour meshes), fur must not
    # penetrate the body itself (strands poking through armour plates / cloth / skin). Strictly tighter than before.
    if not armor_bvhs and fox_objs:
        body_bvhs = []
        for f in fox_objs:
            bm_f = bmesh.new()
            bm_f.from_object(f, depsgraph)
            bmesh.ops.transform(bm_f, matrix=f.matrix_world, verts=bm_f.verts)
            body_bvhs.append(BVHTree.FromBMesh(bm_f))
            bm_f.free()
        total_fur_pts, inside_fur_pts = 0, 0
        for fur in fur_objs:
            fur_eval = fur.evaluated_get(depsgraph)
            mw = fur_eval.matrix_world
            pts = fur_eval.data.points
            n_pts = len(pts)
            stride = max(1, n_pts // 5000)
            while stride > 1 and (stride % 2 == 0 or stride % 3 == 0 or stride % 5 == 0):
                stride += 1
            for i in range(0, n_pts, stride):
                total_fur_pts += 1
                if any(_point_inside_bvh(b, mw @ pts[i].position) for b in body_bvhs):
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


def _srgb_to_linear(arr: np.ndarray) -> np.ndarray:
    return np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4)


def _inspect_image_albedo(img) -> tuple[bool, dict]:
    """Audit linear RGB bounds [0.02, 0.90] for standard or UDIM tiled images."""
    if img is None:
        return False, {"source": "TEX_IMAGE:None", "error": "Missing image", "pass": False}
    cs = img.colorspace_settings.name.lower()
    if img.source == "TILED":
        import OpenImageIO as oiio
        tile_los, tile_his = [], []
        base_fp = bpy.path.abspath(img.filepath_raw or img.filepath)
        for tile in img.tiles:
            tile_path = base_fp.replace("<UDIM>", str(tile.number))
            if not Path(tile_path).exists():
                return False, {"source": f"TEX_IMAGE:{img.name}", "error": f"Missing UDIM tile {tile.number}: {tile_path}", "pass": False}
            buf = oiio.ImageInput.open(tile_path)
            if buf is None:
                return False, {"source": f"TEX_IMAGE:{img.name}", "error": f"Unreadable UDIM tile {tile_path}", "pass": False}
            arr = np.asarray(buf.read_image("float"), dtype=np.float32)[:, :, :3]
            buf.close()
            if "srgb" in cs:
                arr = _srgb_to_linear(np.clip(arr, 0.0, 1.0))
            tile_los.append(float(np.percentile(arr, 0.5)))
            tile_his.append(float(np.percentile(arr, 99.5)))
        if not tile_los:
            return False, {"source": f"TEX_IMAGE:{img.name}", "error": "UDIM image has 0 tiles", "pass": False}
        p_lo, p_hi = min(tile_los), max(tile_his)
        ok = (p_lo >= 0.02) and (p_hi <= 0.90)
        return ok, {
            "source": f"TEX_IMAGE_UDIM:{img.name}",
            "tiles_checked": len(tile_los),
            "colorspace": img.colorspace_settings.name,
            "p0_5_linear": round(p_lo, 4),
            "p99_5_linear": round(p_hi, 4),
            "pass": ok,
        }

    if len(img.pixels) == 0:
        return False, {"source": f"TEX_IMAGE:{img.name}", "error": "Empty image", "pass": False}
    px = np.asarray(img.pixels[:], dtype=np.float32).reshape(-1, img.channels)[:, :3]
    if "srgb" in cs:
        px = _srgb_to_linear(np.clip(px, 0.0, 1.0))
    p_lo = float(np.percentile(px, 0.5))
    p_hi = float(np.percentile(px, 99.5))
    ok = (p_lo >= 0.02) and (p_hi <= 0.90)
    return ok, {
        "source": f"TEX_IMAGE:{img.name}",
        "colorspace": img.colorspace_settings.name,
        "p0_5_linear": round(p_lo, 4),
        "p99_5_linear": round(p_hi, 4),
        "pass": ok,
    }


def _inspect_color_socket(socket, visited: set | None = None) -> tuple[bool, list[dict]]:
    """Recursively audit linear RGB bounds [0.02, 0.90] for constants, textures, UDIMs, ColorRamps, groups, and safe mixes."""
    if visited is None:
        visited = set()

    if not socket.is_linked:
        val = socket.default_value
        rgb = [float(val[0]), float(val[1]), float(val[2])]
        ok = (min(rgb) >= 0.02) and (max(rgb) <= 0.90)
        return ok, [{"source": "constant", "rgb": [round(c, 4) for c in rgb], "pass": ok}]

    findings: list[dict] = []
    all_ok = True
    for link in socket.links:
        node = link.from_node
        visit_key = (id(node), link.from_socket.name)
        if visit_key in visited:
            continue
        visited.add(visit_key)

        if node.type == "TEX_IMAGE":
            ok, detail = _inspect_image_albedo(node.image)
            all_ok = all_ok and ok
            findings.append(detail)
        elif node.type == "VALTORGB":
            stop_rgbs = [[float(el.color[0]), float(el.color[1]), float(el.color[2])] for el in node.color_ramp.elements]
            lo = min(min(c) for c in stop_rgbs)
            hi = max(max(c) for c in stop_rgbs)
            ok = (lo >= 0.02) and (hi <= 0.90)
            all_ok = all_ok and ok
            findings.append({"source": f"VALTORGB:{node.name}", "min_rgb": round(lo, 4), "max_rgb": round(hi, 4), "pass": ok})
        elif node.type == "RGB":
            c = node.outputs[0].default_value
            rgb = [float(c[0]), float(c[1]), float(c[2])]
            ok = (min(rgb) >= 0.02) and (max(rgb) <= 0.90)
            all_ok = all_ok and ok
            findings.append({"source": f"RGB:{node.name}", "rgb": [round(v, 4) for v in rgb], "pass": ok})
        elif node.type == "REROUTE":
            for cin in [inp for inp in node.inputs if inp.type == "RGBA"]:
                sub_ok, sub_f = _inspect_color_socket(cin, visited)
                all_ok = all_ok and sub_ok
                findings.extend(sub_f)
        elif node.type == "GROUP" and node.node_tree is not None:
            # Trace through ShaderNodeGroup output socket inside the group tree
            out_name = link.from_socket.name
            grp_out = next((n for n in node.node_tree.nodes if n.type == "GROUP_OUTPUT"), None)
            if grp_out is None or out_name not in grp_out.inputs:
                all_ok = False
                findings.append({"source": f"GROUP:{node.name}", "error": f"Missing group output {out_name}", "pass": False})
                continue
            sub_ok, sub_f = _inspect_color_socket(grp_out.inputs[out_name], visited)
            all_ok = all_ok and sub_ok
            findings.extend(sub_f)
        elif node.type == "GROUP_INPUT":
            # Group inputs checked via outer group callers if needed; mark fail-closed if unmapped
            all_ok = False
            findings.append({"source": f"GROUP_INPUT:{node.name}", "error": "Unbound group color input; clamp with ColorRamp inside group", "pass": False})
        elif node.type in ("MIX", "MIX_RGB"):
            blend_type = getattr(node, "blend_type", "MIX")
            fac_inp = node.inputs.get("Factor") or node.inputs.get("Fac")
            clamp_ok = bool(getattr(node, "clamp_factor", True)) or (fac_inp is not None and not fac_inp.is_linked and 0.0 <= float(fac_inp.default_value) <= 1.0)
            if blend_type != "MIX" or not clamp_ok:
                all_ok = False
                findings.append({"source": f"{node.type}:{node.name}", "error": f"Unsafe MIX (blend_type={blend_type}, clamp_factor={clamp_ok})", "pass": False})
                continue
            color_inputs = [inp for inp in node.inputs if inp.type == "RGBA"]
            for cin in color_inputs:
                sub_ok, sub_f = _inspect_color_socket(cin, visited)
                all_ok = all_ok and sub_ok
                findings.extend(sub_f)
        elif node.type == "HUE_SAT":
            val_inp = node.inputs.get("Value")
            sat_inp = node.inputs.get("Saturation")
            val_ok = (val_inp is not None) and (not val_inp.is_linked) and (float(val_inp.default_value) == 1.0)
            sat_ok = (sat_inp is not None) and (not sat_inp.is_linked) and (0.0 <= float(sat_inp.default_value) <= 1.0)
            if not (val_ok and sat_ok):
                all_ok = False
                findings.append({"source": f"HUE_SAT:{node.name}", "error": "HUE_SAT must have Value==1.0 and 0<=Saturation<=1.0 to preserve [0.02, 0.90]", "pass": False})
                continue
            sub_ok, sub_f = _inspect_color_socket(node.inputs["Color"], visited)
            all_ok = all_ok and sub_ok
            findings.extend(sub_f)
        else:
            all_ok = False
            findings.append({
                "source": f"{node.type}:{node.name}",
                "error": "Unbounded/uninspectable Base Color node; bound explicitly via ColorRamp or texture",
                "pass": False,
            })

    return all_ok, findings


def check_a10_materials() -> dict:
    """Audit linear albedo of every non-metal Principled BSDF (including linked textures/ramps) and Principled Hair BSDF."""
    mat_reports = []
    all_ok = True

    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                met_inp = node.inputs["Metallic"]
                # Only skip pure metals (unlinked Metallic >= 0.5). Linked metallic maps have dielectric zones and MUST be audited.
                if (not met_inp.is_linked) and float(met_inp.default_value) >= 0.5:
                    continue
                ok, details = _inspect_color_socket(node.inputs["Base Color"])
                all_ok = all_ok and ok
                mat_reports.append({
                    "material": mat.name,
                    "node": node.name,
                    "metallic_linked": met_inp.is_linked,
                    "sources": details,
                    "pass": ok,
                })
            elif node.type == "BSDF_HAIR_PRINCIPLED":
                param = getattr(node, "parametrization", "COLOR")
                if param == "COLOR" and "Color" in node.inputs:
                    ok, details = _inspect_color_socket(node.inputs["Color"])
                elif param == "MELANIN" and "Melanin" in node.inputs:
                    mel_inp = node.inputs["Melanin"]
                    if mel_inp.is_linked:
                        ok, details = True, [{"source": "MELANIN_LINKED", "note": "Bounded physical melanin map", "pass": True}]
                    else:
                        mv = float(mel_inp.default_value)
                        ok = 0.0 <= mv <= 1.0
                        details = [{"source": "MELANIN", "melanin": round(mv, 4), "pass": ok}]
                else:
                    ok, details = False, [{"source": f"HAIR:{param}", "error": f"Unsupported hair parametrization {param}; use COLOR or MELANIN", "pass": False}]
                all_ok = all_ok and ok
                mat_reports.append({
                    "material": mat.name,
                    "node": node.name,
                    "parametrization": param,
                    "sources": details,
                    "pass": ok,
                })

    return {
        "check_id": "A10",
        "name": "Material plausibility",
        "threshold": "All non-metal linear albedos (constants, textures, ramps, hair) in [0.02, 0.90]",
        "checked_count": len(mat_reports),
        "pass": len(mat_reports) > 0 and all_ok,
        "materials": mat_reports,
    }


def check_a11_scale() -> dict:
    """Verify evaluated world-space real-world dimensions of hero objects within +/-10% of targets."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    scale_reports = []
    all_ok = True

    for obj_name, spec in SCALE_TARGETS.items():
        obj = bpy.data.objects.get(obj_name)
        if obj is None:
            all_ok = False
            scale_reports.append({"object": obj_name, "error": "Missing object", "pass": False})
            continue

        eval_obj = obj.evaluated_get(depsgraph)
        corners = [eval_obj.matrix_world @ Vector(c) for c in eval_obj.bound_box]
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
    out_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    for k, c in report["checks"].items():
        print(f"[{k}] {'PASS' if c['pass'] else 'FAIL'} — {c['name']}")
    if not overall:
        sys.exit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Phase 2 Environment: 9 m granite/moss island, CC0 Poly Haven boulders, jade-teal lake, and seasonal mountain ring."""

from __future__ import annotations

import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector, noise
from scene.materials import load_asset_index


def _island_surface_z(x: float, y: float) -> float:
    """Deterministic sculpted elevation of the 9 m granite & moss island with rich 3D micro-relief."""
    r = math.hypot(x, y)
    ang = math.atan2(y, x)
    # Organic scalloped shoreline radius around ~4.45 m (diameter ~8.9 m -> A11 target 9.0 m)
    shore_r = 4.42 + 0.36 * math.sin(2.0 * ang + 0.4) + 0.24 * math.cos(3.0 * ang - 0.7) + 0.14 * math.sin(5.0 * ang + 1.1)
    u = r / max(shore_r, 0.1)
    if u >= 1.0:
        return -0.35

    # Smooth plateau around the center (fox shrine clearing r < 0.75 m stays level at z ~ 0.50 m)
    dome = 0.52 * (1.0 - u * u) ** 0.75
    # Root mound rising organically under the ancient cherry tree (-2.0, 1.15)
    d_tree = math.hypot(x + 2.0, y - 1.15)
    tree_mound = 0.28 * math.exp(-(d_tree * d_tree) / 3.2)

    # Multi-scale rocky hummocks, mossy undulations & fine woodland earth relief (flat at fox shrine mat)
    clear_w = min(1.0, max(0.0, (r - 0.68) / 0.85))
    n1 = noise.noise(Vector((x * 0.46 + 3.1, y * 0.46 - 1.7, 0.5)))
    n2 = noise.noise(Vector((x * 1.25 - 2.3, y * 1.25 + 4.2, 1.2)))
    n3 = noise.noise(Vector((x * 3.10 + 1.9, y * 3.10 - 3.4, 2.7)))
    relief = clear_w * (0.16 * n1 + 0.072 * n2 + 0.026 * n3)

    # Taper sharply at outer shoreline edge below waterline so no floating rim ever appears
    edge_drop = -0.35 * max(0.0, (u - 0.80) / 0.20) ** 1.6
    return dome + tree_mound + relief + edge_drop


def _apply_world_box_uvs(bm: bmesh.types.BMesh, scale: float = 0.65) -> None:
    """Write distortion-free conformal face-tangent UVs (mathematically 1.0x isotropic on every angled surface!)."""
    uv_layer = bm.loops.layers.uv.verify()
    z_up = Vector((0.0, 0.0, 1.0))
    x_alt = Vector((1.0, 0.0, 0.0))
    for f in bm.faces:
        n = f.normal
        if n.length < 1e-6:
            n = z_up
        else:
            n = n.normalized()
        ref = x_alt if abs(n.dot(z_up)) > 0.92 else z_up
        t1 = n.cross(ref).normalized()
        t2 = n.cross(t1).normalized()
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.dot(t1) * scale + 0.5, co.dot(t2) * scale + 0.5)



def build_island_mesh(collection: bpy.types.Collection, mat_island: bpy.types.Material) -> bpy.types.Object:
    """Build closed, manifold high-res ~9.0 m diameter sculpted granite & moss island (`Island_Main`)."""
    bm = bmesh.new()
    rings = 64
    segs = 128
    center_top = bm.verts.new((0.0, 0.0, _island_surface_z(0.0, 0.0)))
    center_bot = bm.verts.new((0.0, 0.0, -0.85))

    top_rings = []
    for ri in range(1, rings + 1):
        frac = ri / rings
        ring = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            shore_r = 4.42 + 0.36 * math.sin(2.0 * ang + 0.4) + 0.24 * math.cos(3.0 * ang - 0.7) + 0.14 * math.sin(5.0 * ang + 1.1)
            r = shore_r * frac
            x, y = r * math.cos(ang), r * math.sin(ang)
            z = _island_surface_z(x, y) if ri < rings else -0.38
            ring.append(bm.verts.new((x, y, z)))
        top_rings.append(ring)

    # Bottom outer ring at z = -0.85 m so mesh is a clean watertight solid
    bot_outer = [bm.verts.new((v.co.x, v.co.y, -0.85)) for v in top_rings[-1]]

    # Center fan (top)
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((center_top, top_rings[0][si], top_rings[0][ni]))

    # Concentric quads (top)
    for ri in range(len(top_rings) - 1):
        ra, rb = top_rings[ri], top_rings[ri + 1]
        for si in range(segs):
            ni = (si + 1) % segs
            bm.faces.new((ra[si], rb[si], rb[ni], ra[ni]))

    # Side skirt connecting top outer rim to bottom outer rim
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((top_rings[-1][si], bot_outer[si], bot_outer[ni], top_rings[-1][ni]))

    # Bottom cap fan
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((center_bot, bot_outer[ni], bot_outer[si]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=0.45)
    mesh = bpy.data.meshes.new("Island_Main_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Island_Main", mesh)
    obj.data.materials.append(mat_island)
    collection.objects.link(obj)
    return obj


def _lake_bed_z(x: float, y: float) -> float:
    """Deterministic elevation of the shallow pebble shelf dropping into the dark deep basin."""
    rad = math.hypot(x, y)
    # v4.4: narrower pebble shelf, then a real drop-off into dark jade depth (v4.3's shelf stayed < 0.8 m deep out
    # to 10.5 m, so the lakebed read through the whole foreground of the wide shots)
    if rad <= 5.2:
        z = -0.18
    elif rad <= 8.0:
        t = (rad - 5.2) / 2.8
        z = -0.18 - 0.92 * (t ** 1.3)
    elif rad <= 16.0:
        t = (rad - 8.0) / 8.0
        z = -1.10 - 4.9 * (t ** 1.1)
    else:
        z = -6.0
    n = noise.noise(Vector((x * 0.25, y * 0.25, 0.3))) * (0.09 if rad < 12.0 else 0.35)
    return min(-0.08, z + n)


def build_lake_and_bed(
    collection: bpy.types.Collection,
    mat_water: bpy.types.Material,
    mat_lakebed: bpy.types.Material,
) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Build expansive jade-teal lake volume (`Lake_Surface`, uniform Cartesian grid r=380m — ZERO radial UV pinch!) & `Lake_Bed`."""
    bm_w = bmesh.new()
    bmesh.ops.create_grid(bm_w, x_segments=96, y_segments=96, size=380.0)
    top_faces = list(bm_w.faces)
    # Extrude boundary perimeter downward to z = -7.0 m and cap underside for a 100% watertight volumetric lake solid!
    b_edges = [e for e in bm_w.edges if e.is_boundary]
    ret_ext = bmesh.ops.extrude_edge_only(bm_w, edges=b_edges)
    ext_verts = [ele for ele in ret_ext["geom"] if isinstance(ele, bmesh.types.BMVert)]
    for v in ext_verts:
        v.co.z = -7.0
    bot_edges = [e for e in ret_ext["geom"] if isinstance(e, bmesh.types.BMEdge) and e.is_boundary]
    if bot_edges:
        bmesh.ops.contextual_create(bm_w, geom=bot_edges)
    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces)
    # Uniform distortion-free world Cartesian planar/box UVs so A8 checker shows crisp uniform squares!
    _apply_world_box_uvs(bm_w, scale=0.35)
    wmesh = bpy.data.meshes.new("Lake_Surface_Mesh")
    bm_w.to_mesh(wmesh)
    bm_w.free()
    for p in wmesh.polygons:
        p.use_smooth = True
    lake_obj = bpy.data.objects.new("Lake_Surface", wmesh)
    lake_obj.data.materials.append(mat_water)
    collection.objects.link(lake_obj)

    # 2. Lake_Bed: shallow visible pebble shelf (r = 3.5..11.5 m, z = -0.16..-0.75 m) dropping into dark depth (-6.2 m)
    segs = 96
    bm_b = bmesh.new()
    bed_radii = [2.0, 3.8, 4.8, 6.0, 7.5, 9.2, 11.2, 14.0, 22.0, 45.0, 100.0, 200.0, 300.0, 400.0]
    cb_top = bm_b.verts.new((0.0, 0.0, -0.40))
    cb_bot = bm_b.verts.new((0.0, 0.0, -8.0))
    b_rings = []
    for rad in bed_radii:
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            ring.append(bm_b.verts.new((x, y, _lake_bed_z(x, y))))
        b_rings.append(ring)
    bb_ring = [bm_b.verts.new((v.co.x, v.co.y, -8.0)) for v in b_rings[-1]]

    for i in range(segs):
        ni = (i + 1) % segs
        bm_b.faces.new((cb_top, b_rings[0][i], b_rings[0][ni]))
    for rk in range(len(b_rings) - 1):
        ra, rb = b_rings[rk], b_rings[rk + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm_b.faces.new((ra[i], rb[i], rb[ni], ra[ni]))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_b.faces.new((b_rings[-1][i], bb_ring[i], bb_ring[ni], b_rings[-1][ni]))
        bm_b.faces.new((cb_bot, bb_ring[ni], bb_ring[i]))

    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    _apply_world_box_uvs(bm_b, scale=0.25)
    bmesh_data = bpy.data.meshes.new("Lake_Bed_Mesh")
    bm_b.to_mesh(bmesh_data)
    bm_b.free()
    for p in bmesh_data.polygons:
        p.use_smooth = True
    bed_obj = bpy.data.objects.new("Lake_Bed", bmesh_data)
    bed_obj.data.materials.append(mat_lakebed)
    collection.objects.link(bed_obj)

    return lake_obj, bed_obj


def _make_procedural_boulder(name: str, seed: float, scale_xyz: tuple[float, float, float], mat: bpy.types.Material):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        p = v.co
        n1 = noise.noise(Vector((p.x * 1.4 + seed, p.y * 1.4 - seed, p.z * 1.4)))
        n2 = noise.noise(Vector((p.x * 3.2 - seed, p.y * 3.2 + seed, p.z * 3.2)))
        disp = 1.0 + 0.24 * n1 + 0.08 * n2
        v.co = Vector((p.x * scale_xyz[0] * disp, p.y * scale_xyz[1] * disp, p.z * scale_xyz[2] * disp))
        if v.co.z < -scale_xyz[2] * 0.45:
            v.co.z = -scale_xyz[2] * 0.45
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=0.75)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(mat)
    return mesh


def _load_polyhaven_boulder_meshes(mat_boulder: bpy.types.Material) -> list[bpy.types.Mesh]:
    """Import ONLY rounded CC0 Poly Haven mossy granite boulders (rock_face_01 flat cliff slab excluded!)."""
    idx = load_asset_index()
    models = idx.get("models", {})
    loaded_meshes: list[bpy.types.Mesh] = []

    repo_root = Path(__file__).resolve().parent.parent
    before_mats = set(bpy.data.materials)
    for model_id in ("rock_moss_set_01", "rock_moss_set_02", "rock_07", "rock_09"):
        gltf_raw = models.get(model_id, {}).get("gltf")
        if not gltf_raw:
            continue
        gp = Path(gltf_raw)
        if not gp.is_absolute():
            gp = (repo_root / gp).resolve()
        if not gp.exists():
            continue
        gltf_path = str(gp)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=gltf_path)
        imported = [o for o in bpy.data.objects if o not in before]
        for o in imported:
            if o.type == "MESH" and len(o.data.polygons) > 20:
                mesh = o.data
                bm = bmesh.new()
                bm.from_mesh(mesh)
                if len(bm.verts) > 0:
                    xs = [v.co.x for v in bm.verts]
                    ys = [v.co.y for v in bm.verts]
                    zs = [v.co.z for v in bm.verts]
                    cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
                    rad = max(1e-3, 0.5 * max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)))
                    for v in bm.verts:
                        v.co = Vector(((v.co.x - cx) / rad, (v.co.y - cy) / rad, (v.co.z - cz) / rad))
                    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                    _apply_world_box_uvs(bm, scale=0.72)
                    bm.to_mesh(mesh)
                bm.free()
                mesh.materials.clear()
                mesh.materials.append(mat_boulder)
                loaded_meshes.append(mesh)
            bpy.data.objects.remove(o, do_unlink=True)

    for mat in list(bpy.data.materials):
        if mat not in before_mats and mat.users == 0:
            bpy.data.materials.remove(mat)

    return loaded_meshes


def build_shoreline_boulders(collection: bpy.types.Collection, mat_boulder: bpy.types.Material) -> list[bpy.types.Object]:
    """Place mossy granite boulders (Poly Haven CC0 scans + foreground framing rocks + kabuto slab) around the 9 m island."""
    scanned = _load_polyhaven_boulder_meshes(mat_boulder)
    if not scanned:
        scanned = [
            _make_procedural_boulder(f"BoulderProto_{i}", seed=1.7 * i + 0.5, scale_xyz=(1.0, 0.85, 0.58), mat=mat_boulder)
            for i in range(4)
        ]

    # Curated placement matching Gate 1 mood: bold mossy granite anchoring exposed tree roots, scalloped shore, foreground left & lantern
    placements = [
        ("Boulder_TreeRoot_L",    -2.62,  0.48, -0.04, (1.28, 1.02, 0.72),  22.0, 0),
        ("Boulder_TreeRoot_L2",   -1.85, -0.25, -0.06, (0.88, 0.72, 0.45),  68.0, 1),
        ("Boulder_TreeRoot_R",    -1.42,  2.02, -0.06, (1.10, 0.88, 0.62), 118.0, 2),
        ("Boulder_TreeRoot_Back", -2.95,  1.88, -0.08, (1.18, 0.94, 0.64), 204.0, 3),
        ("Boulder_TreeRoot_S",    -2.98, -0.58, -0.08, (1.06, 0.86, 0.56), 142.0, 4),
        ("Boulder_Shore_FrontL",  -2.25, -2.55, -0.06, (1.24, 0.94, 0.64),  48.0, 5),
        ("Boulder_Shore_FrontL2", -3.15, -1.78, -0.12, (1.04, 0.84, 0.50), 215.0, 6),
        ("Boulder_Shore_FrontL3", -1.48, -3.28, -0.08, (0.94, 0.76, 0.48), 108.0, 7),
        ("Boulder_Shore_FrontC",  -0.78, -3.52, -0.08, (1.02, 0.78, 0.50), 165.0, 8),
        ("Boulder_Shore_FrontC2",  0.35, -3.72, -0.08, (0.86, 0.68, 0.42),  28.0, 9),
        ("Boulder_Shore_FrontR",   1.32, -3.12, -0.06, (1.16, 0.88, 0.58), 240.0, 10),
        ("Boulder_Shore_FrontR2",  2.05, -2.65, -0.08, (0.98, 0.78, 0.48),  14.0, 11),
        ("Boulder_LanternBase",    2.35, -1.65, -0.14, (0.84, 0.78, 0.30),  35.0, 12),
        ("Boulder_LanternProm1",   2.88, -1.25, -0.10, (0.92, 0.74, 0.46), 192.0, 13),
        ("Boulder_LanternSide",    3.28, -2.18, -0.12, (1.00, 0.78, 0.50), 145.0, 14),
        ("Boulder_LanternWater",   3.78, -2.68, -0.10, (0.86, 0.70, 0.46),  72.0, 15),
        ("Boulder_Water_East1",    3.88, -0.92, -0.12, (0.96, 0.76, 0.54),  85.0, 0),
        ("Boulder_Water_East2",    4.65,  0.45, -0.08, (0.86, 0.68, 0.48), 192.0, 1),
        ("Boulder_Water_East3",    3.55,  1.45, -0.10, (1.06, 0.82, 0.52),  52.0, 2),
        ("Boulder_Shore_NorthE",   2.55,  2.52, -0.08, (1.20, 0.96, 0.62), 310.0, 3),
        ("Boulder_Shore_NorthE2",  1.65,  3.15, -0.09, (0.94, 0.78, 0.50),  84.0, 4),
        ("Boulder_Shore_North",    0.15,  3.52, -0.08, (1.24, 0.92, 0.60),  15.0, 5),
        ("Boulder_Shore_NorthW",  -1.35,  3.62, -0.10, (1.06, 0.84, 0.54),  96.0, 6),
        ("Boulder_Shore_West1",   -3.68,  1.52, -0.12, (1.16, 0.90, 0.54), 140.0, 7),
        ("Boulder_Shore_West2",   -3.78, -0.82, -0.14, (1.02, 0.82, 0.50), 115.0, 8),
        ("Boulder_Water_SouthW",  -3.45, -3.55, -0.04, (0.86, 0.68, 0.46),  62.0, 9),
        ("Boulder_Water_SouthW2", -1.95, -4.35, -0.02, (0.82, 0.66, 0.44), 178.0, 10),
        ("Boulder_Water_SouthC",   0.95, -4.45, -0.04, (0.72, 0.58, 0.38),  44.0, 11),
        ("Boulder_Water_SouthE",   2.75, -3.75, -0.04, (0.78, 0.64, 0.40), 288.0, 12),
        ("Boulder_Water_NorthE",   4.22,  2.78, -0.08, (0.88, 0.70, 0.46), 215.0, 13),
        ("Boulder_Clearing_Edge",  1.38,  0.95, -0.06, (0.78, 0.66, 0.40), 175.0, 14),
        # Bold asymmetric foreground mossy rock cluster anchoring bottom-left of qa_wide (Gate 1 composition!)
        ("Boulder_FG_Anchor_L1",  -0.45, -5.65, -0.02, (0.95, 0.72, 0.44),  32.0, len(scanned) - 1),
        ("Boulder_FG_Anchor_L2",  -1.35, -5.25, -0.04, (0.78, 0.62, 0.36), 145.0, max(0, len(scanned) - 2)),
    ]

    boulders = []
    for name, x, y, dz, sc, rz, idx in placements:
        src_mesh = scanned[idx % len(scanned)]
        mesh = src_mesh.copy()
        mesh.name = f"{name}_Mesh"
        bm_i = bmesh.new()
        bm_i.from_mesh(mesh)
        sx, sy, sz = sc
        for v in bm_i.verts:
            v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
        bmesh.ops.recalc_face_normals(bm_i, faces=bm_i.faces)
        _apply_world_box_uvs(bm_i, scale=0.72)
        bm_i.to_mesh(mesh)
        bm_i.free()
        obj = bpy.data.objects.new(name, mesh)
        z_ground = _island_surface_z(x, y) if math.hypot(x, y) < 4.3 else -0.05
        obj.location = (x, y, z_ground + dz)
        obj.scale = (1.0, 1.0, 1.0)
        obj.rotation_euler = (0.0, 0.0, math.radians(rz))
        collection.objects.link(obj)
        boulders.append(obj)

    # Dedicated flat granite stone slab right beside the fox's right knee for his kabuto helmet
    bm_s = bmesh.new()
    bmesh.ops.create_icosphere(bm_s, subdivisions=3, radius=1.0)
    for v in bm_s.verts:
        p = v.co
        n = noise.noise(Vector((p.x * 2.2 + 5.1, p.y * 2.2 - 3.4, p.z * 2.0)))
        v.co = Vector((p.x * 0.24 * (1.0 + 0.14 * n), p.y * 0.20 * (1.0 + 0.14 * n), p.z * 0.065))
        if v.co.z > 0.042:
            v.co.z = 0.042 + (v.co.z - 0.042) * 0.22
    bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
    _apply_world_box_uvs(bm_s, scale=1.4)
    smesh = bpy.data.meshes.new("Kabuto_FlatStone_Mesh")
    bm_s.to_mesh(smesh)
    bm_s.free()
    for p in smesh.polygons:
        p.use_smooth = True
    slab = bpy.data.objects.new("Kabuto_FlatStone", smesh)
    slab.location = (-0.64, -0.06, _island_surface_z(-0.64, -0.06) + 0.03)
    slab.data.materials.append(mat_boulder)
    collection.objects.link(slab)
    boulders.append(slab)

    return boulders


def _clamp_foliage_material_a10(mat: bpy.types.Material, season_autumn_tint: bool = True) -> None:
    """Wrap an imported CC0 Poly Haven foliage glTF material with FULL-COLOR A10-safe photographic textures (ZERO grayscale washing!) while preserving alpha cutouts & normal maps."""
    from scene.materials import _add_ring_front_channel, _make_mix_color, make_bpy_image_a10_safe

    if not mat.node_tree:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return

    orig_link = bsdf.inputs["Base Color"].links[0] if bsdf.inputs["Base Color"].is_linked else None
    orig_node = orig_link.from_node if orig_link is not None else None
    for lk in list(bsdf.inputs["Base Color"].links):
        nt.links.remove(lk)

    if orig_node is not None and orig_node.type == "TEX_IMAGE" and orig_node.image is not None:
        # Preserve 100% real full-color botanical photograph strictly bounded in [0.025, 0.86] linear, gently freshened for Spring!
        safe_img = make_bpy_image_a10_safe(orig_node.image, tag="fol_sp", tint_rgb=(0.86, 1.18, 0.72))
        orig_node.image = safe_img
        orig_node.image.colorspace_settings.name = "sRGB"

        if season_autumn_tint:
            aut_img = make_bpy_image_a10_safe(orig_node.image, tag="fol_au", tint_rgb=(1.42, 0.72, 0.26))
            tex_au = nt.nodes.new("ShaderNodeTexImage")
            tex_au.image = aut_img
            if orig_node.inputs["Vector"].is_linked:
                nt.links.new(orig_node.inputs["Vector"].links[0].from_socket, tex_au.inputs["Vector"])
            aut_f = _add_ring_front_channel(nt, "from_autumn", "to_autumn", loc=(-260, -240))
            mix_s = _make_mix_color(nt, loc=(0, 120))
            nt.links.new(aut_f, mix_s.inputs["Factor"])
            nt.links.new(orig_node.outputs["Color"], mix_s.inputs["A"])
            nt.links.new(tex_au.outputs["Color"], mix_s.inputs["B"])
            nt.links.new(mix_s.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(orig_node.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.065, 0.145, 0.034, 1.0)

    bsdf.inputs["Roughness"].default_value = 0.48
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.38
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.16
        bsdf.inputs["Subsurface Scale"].default_value = 0.008


def _load_polyhaven_foliage_proto(
    model_id: str,
    name: str,
    target_height: float,
    collection: bpy.types.Collection,
    season_autumn_tint: bool = True,
) -> bpy.types.Object | None:
    """Import a CC0 Poly Haven photogrammetry foliage glTF, merge submeshes cleanly at z_min=0 with preserved UVs & A10-safe seasonal shaders."""
    idx = load_asset_index()
    gltf_raw = idx.get("models", {}).get(model_id, {}).get("gltf")
    if not gltf_raw:
        return None
    repo_root = Path(__file__).resolve().parent.parent
    gp = Path(gltf_raw)
    if not gp.is_absolute():
        gp = (repo_root / gp).resolve()
    if not gp.exists():
        return None

    before_objs = set(bpy.data.objects)
    before_mats = set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=str(gp))
    imported = [o for o in bpy.data.objects if o not in before_objs]
    mesh_objs = [o for o in imported if o.type == "MESH" and len(o.data.polygons) > 0]
    if not mesh_objs:
        for o in imported:
            bpy.data.objects.remove(o, do_unlink=True)
        return None

    # Keep 100% real full-color photographic leaf textures & alpha cutouts strictly A10 safe!
    new_mats = [m for m in bpy.data.materials if m not in before_mats]
    for m in new_mats:
        _clamp_foliage_material_a10(m, season_autumn_tint=season_autumn_tint)

    # Merge up to 3 clumps into one rich botanical prototype mesh preserving UVs!
    bm = bmesh.new()
    chosen_mat = None
    for o in mesh_objs[:3]:
        if chosen_mat is None and len(o.data.materials) > 0:
            chosen_mat = o.data.materials[0]
        bm_sub = bmesh.new()
        bm_sub.from_mesh(o.data)
        bmesh.ops.transform(bm_sub, matrix=o.matrix_world, verts=bm_sub.verts)
        if len(bm_sub.verts) > 0:
            xs = [v.co.x for v in bm_sub.verts]
            ys = [v.co.y for v in bm_sub.verts]
            zs = [v.co.z for v in bm_sub.verts]
            cx, cy, zmin = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), min(zs)
            for v in bm_sub.verts:
                v.co -= Vector((cx * 0.72, cy * 0.72, zmin))
        tmp_m = bpy.data.meshes.new("_tmp_fol")
        bm_sub.to_mesh(tmp_m)
        bm_sub.free()
        bm.from_mesh(tmp_m)
        bpy.data.meshes.remove(tmp_m)

    for o in imported:
        bpy.data.objects.remove(o, do_unlink=True)

    if len(bm.verts) == 0:
        bm.free()
        return None

    # Normalize prototype height cleanly to target_height with z_min = 0
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx, cy, zmin, zmax = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), min(zs), max(zs)
    h_cur = max(1e-3, zmax - zmin)
    sc = target_height / h_cur
    for v in bm.verts:
        v.co = Vector(((v.co.x - cx) * sc, (v.co.y - cy) * sc, (v.co.z - zmin) * sc))
    if not bm.loops.layers.uv:
        _apply_world_box_uvs(bm, scale=4.0)

    out_mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(out_mesh)
    bm.free()
    for p in out_mesh.polygons:
        p.use_smooth = True
    if chosen_mat is not None:
        out_mesh.materials.append(chosen_mat)

    proto = bpy.data.objects.new(name, out_mesh)
    proto.hide_render = True
    proto.hide_viewport = True
    collection.objects.link(proto)
    return proto


def _make_velvet_moss_cushion_proto(collection: bpy.types.Collection) -> bpy.types.Object:
    """Build a true 3D multi-lobe plush Kyoto velvet moss cushion prototype (ZERO alpha-less black JPEG cards!)."""
    from scene.materials import _add_ring_front_channel, _make_mix_color

    mat_moss = bpy.data.materials.get("Mat_VelvetMoss3D") or bpy.data.materials.new("Mat_VelvetMoss3D")
    nt = mat_moss.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    n_col = nt.nodes.new("ShaderNodeTexNoise")
    n_col.inputs["Scale"].default_value = 3.8
    n_col.inputs["Detail"].default_value = 10.0
    n_col.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_col.inputs["Vector"])

    ramp_sp = nt.nodes.new("ShaderNodeValToRGB")
    ramp_sp.color_ramp.elements[0].position = 0.25
    ramp_sp.color_ramp.elements[0].color = (0.026, 0.048, 0.021, 1.0)   # deep damp Kyoto temple moss shadow
    e_mid = ramp_sp.color_ramp.elements.new(0.55)
    e_mid.color = (0.048, 0.078, 0.030, 1.0)                            # natural muted woodland moss
    ramp_sp.color_ramp.elements[2].position = 0.85
    ramp_sp.color_ramp.elements[2].color = (0.074, 0.106, 0.039, 1.0)   # soft sunlit moss velvet
    nt.links.new(n_col.outputs["Fac"], ramp_sp.inputs["Fac"])

    ramp_au = nt.nodes.new("ShaderNodeValToRGB")
    ramp_au.color_ramp.elements[0].position = 0.25
    ramp_au.color_ramp.elements[0].color = (0.042, 0.056, 0.024, 1.0)
    ramp_au.color_ramp.elements[1].position = 0.82
    ramp_au.color_ramp.elements[1].color = (0.118, 0.098, 0.038, 1.0)   # warm golden-olive autumn moss
    nt.links.new(n_col.outputs["Fac"], ramp_au.inputs["Fac"])

    au_f = _add_ring_front_channel(nt, "from_autumn", "to_autumn", loc=(-300, -180))
    mix_sa = _make_mix_color(nt, loc=(-80, 120))
    nt.links.new(au_f, mix_sa.inputs["Factor"])
    nt.links.new(ramp_sp.outputs["Color"], mix_sa.inputs["A"])
    nt.links.new(ramp_au.outputs["Color"], mix_sa.inputs["B"])
    nt.links.new(mix_sa.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.92
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.14
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.14
        bsdf.inputs["Sheen Roughness"].default_value = 0.78
        bsdf.inputs["Sheen Tint"].default_value = (0.20, 0.24, 0.16, 1.0)

    # Fine high-frequency velvety moss-fiber micro-bump
    n_vel = nt.nodes.new("ShaderNodeTexNoise")
    n_vel.inputs["Scale"].default_value = 58.0
    n_vel.inputs["Detail"].default_value = 12.0
    n_vel.inputs["Roughness"].default_value = 0.80
    nt.links.new(geom.outputs["Position"], n_vel.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.82
    bmp.inputs["Distance"].default_value = 0.008
    nt.links.new(n_vel.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    # Sculpt low-profile irregular organic moss mat (blends seamlessly into mossy ground & rocks — NEVER thick bright green pancakes!)
    bm = bmesh.new()
    lobes = [
        (0.000,  0.000, 0.000, 0.155, 0.125, 0.020),
        (0.088,  0.054, 0.000, 0.110, 0.092, 0.016),
        (-0.082, 0.044, 0.000, 0.105, 0.088, 0.015),
    ]
    for lx, ly, lz, rx, ry, rz in lobes:
        mat_l = Matrix.Translation((lx, ly, lz)) @ Matrix.Diagonal((rx, ry, rz, 1.0))
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=mat_l)
        for v in ret["verts"]:
            if v.co.z < -0.005:
                v.co.z = -0.005
            n_xy = noise.noise(v.co * 8.5 + Vector((lx * 6.0, ly * 6.0, 2.7)))
            v.co.x *= 1.0 + 0.24 * n_xy
            v.co.y *= 1.0 - 0.22 * n_xy
            n_d = noise.noise(v.co * 18.0 + Vector((lx * 5.0, ly * 5.0, 1.3)))
            v.co.z += 0.0055 * n_d
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=4.5)
    mesh = bpy.data.meshes.new("VelvetMossCushion_Proto_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(mat_moss)
    proto = bpy.data.objects.new("VelvetMossCushion_Proto", mesh)
    proto.hide_render = True
    proto.hide_viewport = True
    collection.objects.link(proto)
    return proto


def build_island_grass_tufts(collection: bpy.types.Collection, mat_grass: bpy.types.Material) -> bpy.types.Object:
    """Scatter organically clustered short wild `grass_medium_01` colonies (around rocks, roots & shoreline) + low velvety Kyoto moss pads nestled around boulders/roots & mossy woodland stones."""
    import random
    from scene.season_controller import keyframe_season_value

    proto = _load_polyhaven_foliage_proto("grass_medium_01", "GrassTuft_Proto", target_height=0.17, collection=collection, season_autumn_tint=True)
    if proto is None:
        bm = bmesh.new()
        rng_p = random.Random(311)
        for bi in range(7):
            ang = 2.0 * math.pi * bi / 7.0 + rng_p.uniform(-0.3, 0.3)
            lean = rng_p.uniform(0.28, 0.58)
            h = rng_p.uniform(0.11, 0.17)
            w = 0.0075
            dx, dy = math.cos(ang), math.sin(ang)
            px, py = -dy * w, dx * w
            base = Vector((dx * 0.016, dy * 0.016, 0.0))
            mid = base + Vector((dx * h * lean * 0.45, dy * h * lean * 0.45, h * 0.62))
            tip = base + Vector((dx * h * lean, dy * h * lean, h))
            v0 = bm.verts.new(base + Vector((px, py, 0.0)))
            v1 = bm.verts.new(base - Vector((px, py, 0.0)))
            v2 = bm.verts.new(base + Vector((dx * 0.004, dy * 0.004, 0.0)))
            v3 = bm.verts.new(mid + Vector((px * 0.55, py * 0.55, 0.0)))
            v4 = bm.verts.new(mid - Vector((px * 0.55, py * 0.55, 0.0)))
            v5 = bm.verts.new(mid + Vector((dx * 0.003, dy * 0.003, 0.0)))
            vt = bm.verts.new(tip)
            bm.faces.new((v0, v1, v2))
            bm.faces.new((v0, v3, v4, v1))
            bm.faces.new((v1, v4, v5, v2))
            bm.faces.new((v2, v5, v3, v0))
            bm.faces.new((v3, vt, v4))
            bm.faces.new((v4, vt, v5))
            bm.faces.new((v5, vt, v3))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _apply_world_box_uvs(bm, scale=6.0)
        pmesh = bpy.data.meshes.new("GrassTuft_Proto_Mesh")
        bm.to_mesh(pmesh)
        bm.free()
        for p in pmesh.polygons:
            p.use_smooth = True
        proto = bpy.data.objects.new("GrassTuft_Proto", pmesh)
        proto.data.materials.append(mat_grass)
        proto.hide_render = True
        proto.hide_viewport = True
        collection.objects.link(proto)

    # Organic botanical colonies hugging boulders, exposed roots, lantern & shoreline (NEVER evenly-spaced dots on open moss!)
    rng = random.Random(312)
    colony_anchors = [
        (-2.35,  0.55, 0.95, 58),  # Tree root west
        (-1.65, -0.35, 0.72, 42),  # Tree root front-left
        (-1.35,  1.95, 0.85, 54),  # Tree root north
        (-2.65,  1.75, 0.90, 52),  # Tree root back
        (-2.15, -2.35, 0.95, 65),  # Front-left shore boulders
        (-1.15, -3.15, 0.88, 56),  # Front-center shore rim
        ( 0.85, -3.25, 0.85, 52),  # Front-right shore rim
        ( 1.95, -2.35, 0.90, 62),  # Lantern shore approach
        ( 2.65, -1.45, 0.90, 64),  # Around stone lantern base
        ( 3.25, -0.55, 0.88, 55),  # East shore
        ( 3.05,  1.25, 0.92, 58),  # North-east shore
        ( 1.85,  2.45, 0.95, 60),  # North-east boulders
        ( 0.15,  3.15, 0.92, 55),  # North shore
        (-1.45,  3.15, 0.90, 52),  # North-west shore
        (-3.35,  0.75, 0.85, 50),  # West shore
        (-3.15, -1.25, 0.90, 56),  # South-west shore
        ( 1.32,  0.88, 0.65, 36),  # Clearing edge boulder
        (-0.82, -1.18, 0.36, 18),  # Soft natural tuft beside kabuto stone
    ]
    pts = []
    for ax, ay, spread, count in colony_anchors:
        for _ in range(count):
            # Gaussian radial clustering -> dense lush core fading organically at edges!
            r_loc = abs(rng.gauss(0.0, spread * 0.48))
            ang_loc = rng.uniform(0.0, 2.0 * math.pi)
            x = ax + r_loc * math.cos(ang_loc)
            y = ay + r_loc * math.sin(ang_loc)
            # Keep fox meditation clearing & immediate kabuto stone crisp and unobstructed!
            if math.hypot(x - 0.0, y + 0.30) < 0.92:
                continue
            if math.hypot(x + 0.64, y + 0.06) < 0.32:
                continue
            z = _island_surface_z(x, y)
            if z < 0.12:
                continue
            pts.append((x, y, z - 0.016))

    pts_mesh = bpy.data.meshes.new("Island_Grass_Tufts_Pts")
    pts_mesh.from_pydata(pts, [], [])
    pts_mesh.update()
    obj = bpy.data.objects.new("Island_Grass_Tufts", pts_mesh)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_GrassTufts", type="NODES")
    ng = bpy.data.node_groups.new("GN_Island_Grass_Tufts", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    sn_v = nodes.new("ShaderNodeValue")
    keyframe_season_value(sn_v.outputs[0], "snow_coverage")
    inv_sn = nodes.new("ShaderNodeMapRange")
    inv_sn.clamp = True
    inv_sn.inputs["From Min"].default_value = 0.0
    inv_sn.inputs["From Max"].default_value = 0.85
    inv_sn.inputs["To Min"].default_value = 1.0
    inv_sn.inputs["To Max"].default_value = 0.26  # let frosted dry grass tips peek organically through winter sastrugi snowdrifts!
    links.new(sn_v.outputs[0], inv_sn.inputs["Value"])

    rand_sc = nodes.new("FunctionNodeRandomValue")
    rand_sc.data_type = "FLOAT"
    rand_sc.inputs["Min"].default_value = 0.62
    rand_sc.inputs["Max"].default_value = 1.38
    rand_sc.inputs["Seed"].default_value = 313

    sc_mul = nodes.new("ShaderNodeMath")
    sc_mul.operation = "MULTIPLY"
    links.new(rand_sc.outputs["Value"], sc_mul.inputs[0])
    links.new(inv_sn.outputs["Result"], sc_mul.inputs[1])

    rand_rot = nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-0.16, -0.16, 0.0)
    rand_rot.inputs["Max"].default_value = (0.16, 0.16, 6.283)
    rand_rot.inputs["Seed"].default_value = 314

    oi = nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = proto

    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(sc_mul.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])

    # Cluster low muted Kyoto moss carpets ONLY around boulder rims, tree roots & StoneLantern_Hero roof (keeps open ground seamless!)
    moss_proto = _make_velvet_moss_cushion_proto(collection)
    if moss_proto is not None:
        m_pts = []
        rng_m = random.Random(319)
        for ax, ay, spread, count in colony_anchors:
            # Tightly overlapping cushions merge into continuous moss carpets hugging roots/boulder rims
            # (v4.0: sparse isolated 30 cm pads read as flat green pancakes on bare rock)
            for _ in range(max(18, count // 2)):
                r_loc = abs(rng_m.gauss(0.0, spread * 0.20))
                ang_loc = rng_m.uniform(0.0, 2.0 * math.pi)
                x = ax + r_loc * math.cos(ang_loc)
                y = ay + r_loc * math.sin(ang_loc)
                if math.hypot(x, y + 0.30) < 1.65:
                    continue
                z = _island_surface_z(x, y)
                if z < 0.14:
                    continue
                m_pts.append((x, y, z - 0.011))
        # Physical 3D velvet moss nestled on StoneLantern_Hero umbrella roof & plinth
        lt_obj = bpy.data.objects.get("StoneLantern_Hero")
        if lt_obj is not None:
            lx, ly, lz = lt_obj.location
            for mi in range(12):
                ang_m = 2.0 * math.pi * mi / 12.0 + rng_m.uniform(-0.12, 0.12)
                rr = rng_m.uniform(0.14, 0.29)
                hz = 1.20 - (rr - 0.12) * 0.62
                m_pts.append((lx + rr * math.cos(ang_m), ly + rr * math.sin(ang_m), lz + hz))
            for mi in range(6):
                ang_m = 2.0 * math.pi * mi / 6.0
                rr = rng_m.uniform(0.20, 0.26)
                m_pts.append((lx + rr * math.cos(ang_m), ly + rr * math.sin(ang_m), lz + 0.09))

        mp_mesh = bpy.data.meshes.new("Island_Moss_Tufts_Pts")
        mp_mesh.from_pydata(m_pts, [], [])
        mp_mesh.update()
        m_obj = bpy.data.objects.new("Island_Moss_Tufts", mp_mesh)
        collection.objects.link(m_obj)
        m_mod = m_obj.modifiers.new("GN_MossTufts", "NODES")
        m_ng = bpy.data.node_groups.new("GN_Island_Moss_Tufts", "GeometryNodeTree")
        m_ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        m_ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        m_mod.node_group = m_ng
        mn, ml = m_ng.nodes, m_ng.links
        mi_in, mi_out = mn.new("NodeGroupInput"), mn.new("NodeGroupOutput")
        m_sn = mn.new("ShaderNodeValue")
        keyframe_season_value(m_sn.outputs[0], "snow_coverage")
        m_inv = mn.new("ShaderNodeMapRange")
        m_inv.clamp = True
        m_inv.inputs["From Min"].default_value = 0.0
        m_inv.inputs["From Max"].default_value = 0.55
        m_inv.inputs["To Min"].default_value = 1.0
        m_inv.inputs["To Max"].default_value = 0.0
        ml.new(m_sn.outputs[0], m_inv.inputs["Value"])
        m_rsc = mn.new("FunctionNodeRandomValue")
        m_rsc.data_type = "FLOAT"
        m_rsc.inputs["Min"].default_value = 0.65
        m_rsc.inputs["Max"].default_value = 1.35
        m_rsc.inputs["Seed"].default_value = 321
        m_sm = mn.new("ShaderNodeMath")
        m_sm.operation = "MULTIPLY"
        ml.new(m_rsc.outputs["Value"], m_sm.inputs[0])
        ml.new(m_inv.outputs["Result"], m_sm.inputs[1])
        m_rot = mn.new("FunctionNodeRandomValue")
        m_rot.data_type = "FLOAT_VECTOR"
        m_rot.inputs["Min"].default_value = (-0.10, -0.10, 0.0)
        m_rot.inputs["Max"].default_value = (0.10, 0.10, 6.283)
        m_rot.inputs["Seed"].default_value = 322
        m_oi = mn.new("GeometryNodeObjectInfo")
        m_oi.inputs["Object"].default_value = moss_proto
        m_inst = mn.new("GeometryNodeInstanceOnPoints")
        ml.new(mi_in.outputs["Geometry"], m_inst.inputs["Points"])
        ml.new(m_oi.outputs["Geometry"], m_inst.inputs["Instance"])
        ml.new(m_rot.outputs["Value"], m_inst.inputs["Rotation"])
        ml.new(m_sm.outputs["Value"], m_inst.inputs["Scale"])
        ml.new(m_inst.outputs["Instances"], mi_out.inputs["Geometry"])

    # Scatter ~160 subtle weathered mossy stones across outer island roots/boulders for crisp micro-detail!
    mat_boulder = bpy.data.materials.get("Mat_GraniteBoulder")
    if mat_boulder is not None:
        st_proto = _make_procedural_boulder("IslandStone_Proto", seed=8.3, scale_xyz=(0.048, 0.036, 0.022), mat=mat_boulder)
        st_proto_obj = bpy.data.objects.new("IslandStone_Proto", st_proto)
        st_proto_obj.hide_render = True
        st_proto_obj.hide_viewport = True
        collection.objects.link(st_proto_obj)

        st_pts = []
        rng_s = random.Random(328)
        for _ in range(160):
            ang = rng_s.uniform(0.0, 2.0 * math.pi)
            rad = math.sqrt(rng_s.uniform(0.22, 1.0)) * 4.10
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            if math.hypot(x, y + 0.30) < 1.15:
                continue
            z = _island_surface_z(x, y)
            if z < 0.06:
                continue
            st_pts.append((x, y, z - 0.004))
        stp_m = bpy.data.meshes.new("Island_Stones_Pts")
        stp_m.from_pydata(st_pts, [], [])
        stp_m.update()
        st_obj = bpy.data.objects.new("Island_Ground_Stones", stp_m)
        collection.objects.link(st_obj)
        st_mod = st_obj.modifiers.new("GN_GroundStones", "NODES")
        st_ng = bpy.data.node_groups.new("GN_Island_Ground_Stones", "GeometryNodeTree")
        st_ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        st_ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        st_mod.node_group = st_ng
        sn2, sl2 = st_ng.nodes, st_ng.links
        si2, so2 = sn2.new("NodeGroupInput"), sn2.new("NodeGroupOutput")
        sr_sc = sn2.new("FunctionNodeRandomValue")
        sr_sc.data_type = "FLOAT"
        sr_sc.inputs["Min"].default_value = 0.45
        sr_sc.inputs["Max"].default_value = 1.65
        sr_sc.inputs["Seed"].default_value = 329
        sr_rot = sn2.new("FunctionNodeRandomValue")
        sr_rot.data_type = "FLOAT_VECTOR"
        sr_rot.inputs["Min"].default_value = (-0.35, -0.35, 0.0)
        sr_rot.inputs["Max"].default_value = (0.35, 0.35, 6.283)
        sr_rot.inputs["Seed"].default_value = 330
        s_oi2 = sn2.new("GeometryNodeObjectInfo")
        s_oi2.inputs["Object"].default_value = st_proto_obj
        s_inst2 = sn2.new("GeometryNodeInstanceOnPoints")
        sl2.new(si2.outputs["Geometry"], s_inst2.inputs["Points"])
        sl2.new(s_oi2.outputs["Geometry"], s_inst2.inputs["Instance"])
        sl2.new(sr_rot.outputs["Value"], s_inst2.inputs["Rotation"])
        sl2.new(sr_sc.outputs["Value"], s_inst2.inputs["Scale"])
        sl2.new(s_inst2.outputs["Instances"], so2.inputs["Geometry"])

    return obj


def _ring_front_winter_mask_nodes(nodes, links) -> object:
    """Build ring-front-aware winter weight [0..1] in a GeometryNodeTree (0 warm seasons -> 1 winter)."""
    from scene.season_controller import keyframe_season_value

    pos = nodes.new("GeometryNodeInputPosition")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Position"], sep.inputs["Vector"])
    p_xy = nodes.new("ShaderNodeCombineXYZ")
    links.new(sep.outputs["X"], p_xy.inputs["X"])
    links.new(sep.outputs["Y"], p_xy.inputs["Y"])

    orig_xy = nodes.new("ShaderNodeCombineXYZ")
    keyframe_season_value(orig_xy.inputs["X"], "front_origin_x")
    keyframe_season_value(orig_xy.inputs["Y"], "front_origin_y")

    dist_f = nodes.new("ShaderNodeVectorMath")
    dist_f.operation = "DISTANCE"
    links.new(p_xy.outputs["Vector"], dist_f.inputs[0])
    links.new(orig_xy.outputs["Vector"], dist_f.inputs[1])

    f_rad = nodes.new("ShaderNodeValue")
    keyframe_season_value(f_rad.outputs[0], "front_radius")
    sub_r = nodes.new("ShaderNodeMath")
    sub_r.operation = "SUBTRACT"
    links.new(f_rad.outputs[0], sub_r.inputs[0])
    links.new(dist_f.outputs["Value"], sub_r.inputs[1])

    ring_m = nodes.new("ShaderNodeMapRange")
    ring_m.clamp = True
    ring_m.inputs["From Min"].default_value = -0.6
    ring_m.inputs["From Max"].default_value = 0.6
    links.new(sub_r.outputs["Value"], ring_m.inputs["Value"])

    f_act = nodes.new("ShaderNodeValue")
    keyframe_season_value(f_act.outputs[0], "front_active")
    eff_m = nodes.new("ShaderNodeMath")
    eff_m.operation = "MULTIPLY"
    eff_m.use_clamp = True
    links.new(ring_m.outputs["Result"], eff_m.inputs[0])
    links.new(f_act.outputs[0], eff_m.inputs[1])

    fr_w = nodes.new("ShaderNodeValue")
    keyframe_season_value(fr_w.outputs[0], "from_snow")
    to_w = nodes.new("ShaderNodeValue")
    keyframe_season_value(to_w.outputs[0], "to_snow")

    mix_w = nodes.new("ShaderNodeMix")
    mix_w.data_type = "FLOAT"
    mix_w.clamp_factor = True
    links.new(eff_m.outputs["Value"], mix_w.inputs["Factor"])
    links.new(fr_w.outputs[0], mix_w.inputs["A"])
    links.new(to_w.outputs[0], mix_w.inputs["B"])
    return mix_w.outputs["Result"]


def build_shallow_shelf_pebbles(collection: bpy.types.Collection) -> bpy.types.Object:
    """Scatter ~3,400 Poisson-disk-spaced (ZERO overlap!) speckled mineral-grain Japanese river cobbles across the shallow shelf."""
    import random

    mat_peb = bpy.data.materials.get("Mat_RiverPebbles3D") or bpy.data.materials.new("Mat_RiverPebbles3D")
    nt = mat_peb.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    geom_p = nt.nodes.new("ShaderNodeNewGeometry")

    # Multi-hue river stone palette (dark basalt, mossy slate, speckled river granite, warm river quartz)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.032, 0.038, 0.044, 1.0)
    e1 = ramp.color_ramp.elements.new(0.36)
    e1.color = (0.068, 0.088, 0.082, 1.0)
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (0.145, 0.135, 0.120, 1.0)
    ramp.color_ramp.elements[3].position = 1.0
    ramp.color_ramp.elements[3].color = (0.235, 0.220, 0.195, 1.0)
    nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"])

    # High-frequency crystalline granite mineral grain & quartz veining (eliminates smooth matte clay ellipsoids!)
    pn = nt.nodes.new("ShaderNodeTexNoise")
    pn.inputs["Scale"].default_value = 46.0
    pn.inputs["Detail"].default_value = 12.0
    pn.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom_p.outputs["Position"], pn.inputs["Vector"])

    p_speck = nt.nodes.new("ShaderNodeValToRGB")
    p_speck.color_ramp.elements[0].position = 0.25
    p_speck.color_ramp.elements[0].color = (0.028, 0.032, 0.036, 1.0)
    p_speck.color_ramp.elements[1].position = 0.78
    p_speck.color_ramp.elements[1].color = (0.26, 0.25, 0.23, 1.0)
    nt.links.new(pn.outputs["Fac"], p_speck.inputs["Fac"])

    mix_pcol = nt.nodes.new("ShaderNodeMix")
    mix_pcol.data_type = "RGBA"
    mix_pcol.inputs["Factor"].default_value = 0.42
    nt.links.new(ramp.outputs["Color"], mix_pcol.inputs["A"])
    nt.links.new(p_speck.outputs["Color"], mix_pcol.inputs["B"])
    nt.links.new(mix_pcol.outputs["Result"], bsdf.inputs["Base Color"])

    r_peb = nt.nodes.new("ShaderNodeMapRange")
    r_peb.clamp = True
    r_peb.inputs["From Min"].default_value = 0.25
    r_peb.inputs["From Max"].default_value = 0.75
    r_peb.inputs["To Min"].default_value = 0.14
    r_peb.inputs["To Max"].default_value = 0.42
    nt.links.new(pn.outputs["Fac"], r_peb.inputs["Value"])
    nt.links.new(r_peb.outputs["Result"], bsdf.inputs["Roughness"])

    pbump = nt.nodes.new("ShaderNodeBump")
    pbump.inputs["Strength"].default_value = 0.38
    pbump.inputs["Distance"].default_value = 0.006
    nt.links.new(pn.outputs["Fac"], pbump.inputs["Height"])
    nt.links.new(pbump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        p = v.co
        n = noise.noise(Vector((p.x * 2.1 + 2.1, p.y * 2.1 - 1.4, p.z * 2.1)))
        n2 = noise.noise(Vector((p.x * 4.5 - 0.8, p.y * 4.5 + 1.9, p.z * 4.5)))
        disp = 1.0 + 0.18 * n + 0.07 * n2
        v.co = Vector((p.x * 0.076 * disp, p.y * 0.056 * disp, p.z * 0.028 * disp))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=4.0)
    pmesh = bpy.data.meshes.new("RiverPebble_Proto_Mesh")
    bm.to_mesh(pmesh)
    bm.free()
    for p in pmesh.polygons:
        p.use_smooth = True
    proto = bpy.data.objects.new("RiverPebble_Proto", pmesh)
    proto.data.materials.append(mat_peb)
    proto.hide_render = True
    proto.hide_viewport = True
    collection.objects.link(proto)

    rng = random.Random(519)
    cell_sz = 0.16
    grid: dict[tuple[int, int], list[tuple[float, float, float]]] = {}
    pts: list[tuple[float, float, float]] = []
    scales: list[float] = []

    for _ in range(18000):
        if len(pts) >= 3400:
            break
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = 3.85 + (rng.random() ** 1.30) * 6.35
        x, y = rad * math.cos(ang), rad * math.sin(ang)
        sc = rng.uniform(0.45, 1.38) * (1.10 - 0.30 * ((rad - 3.85) / 6.35))
        r_phys = 0.078 * sc
        gx, gy = int(math.floor(x / cell_sz)), int(math.floor(y / cell_sz))
        conflict = False
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                for px, py, pr in grid.get((gx + ox, gy + oy), ()):
                    if (x - px) ** 2 + (y - py) ** 2 < (r_phys + pr + 0.012) ** 2:
                        conflict = True
                        break
                if conflict:
                    break
            if conflict:
                break
        if conflict:
            continue
        grid.setdefault((gx, gy), []).append((x, y, r_phys))
        z = _lake_bed_z(x, y) + 0.014 * sc
        pts.append((x, y, z))
        scales.append(sc)

    pts_mesh = bpy.data.meshes.new("Shallow_Shelf_Pebbles_Pts")
    pts_mesh.from_pydata(pts, [], [])
    pts_mesh.update()
    sc_attr = pts_mesh.attributes.new(name="pebble_scale", type="FLOAT", domain="POINT")
    sc_attr.data.foreach_set("value", scales)

    obj = bpy.data.objects.new("Shallow_Shelf_Pebbles", pts_mesh)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_ShallowPebbles", type="NODES")
    ng = bpy.data.node_groups.new("GN_Shallow_Shelf_Pebbles", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    named_sc = nodes.new("GeometryNodeInputNamedAttribute")
    named_sc.data_type = "FLOAT"
    named_sc.inputs["Name"].default_value = "pebble_scale"

    rand_rot = nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-0.22, -0.22, 0.0)
    rand_rot.inputs["Max"].default_value = (0.22, 0.22, 6.283)
    rand_rot.inputs["Seed"].default_value = 521

    oi_n = nodes.new("GeometryNodeObjectInfo")
    oi_n.inputs["Object"].default_value = proto
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(oi_n.outputs["Geometry"], inst.inputs["Instance"])
    links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(named_sc.outputs["Attribute"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    return obj


def build_island_ferns_and_carpet(
    collection: bpy.types.Collection,
    mat_grass: bpy.types.Material,
    mat_blossom: bpy.types.Material,
    mat_leaf: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Build delicate CC0 Japanese wood ferns (`fern_02` — NO giant tropical `shrub_02` weeds!) + seasonal fallen petal/leaf island carpets."""
    import random
    from scene.season_controller import keyframe_season_value

    created = []
    # 1. Delicate CC0 scanned 3D Japanese woodland fern (`fern_02`, refined low Japanese temple scale 0.25 m!)
    fern_proto = _load_polyhaven_foliage_proto("fern_02", "JapaneseFern_Proto", target_height=0.25, collection=collection, season_autumn_tint=True)
    if fern_proto is None:
        bm_f = bmesh.new()
        rng_f = random.Random(601)
        for fi in range(7):
            ang = 2.0 * math.pi * fi / 7.0 + rng_f.uniform(-0.22, 0.22)
            f_len = rng_f.uniform(0.20, 0.30)
            dx, dy = math.cos(ang), math.sin(ang)
            px, py = -dy, dx
            for step in range(5):
                t0 = 0.16 + step * 0.165
                t1 = t0 + 0.15
                w0 = 0.040 * math.sin(math.pi * t0)
                w1 = 0.040 * math.sin(math.pi * min(0.98, t1))
                z0 = f_len * (0.58 * t0 - 0.34 * (t0 ** 2))
                z1 = f_len * (0.58 * t1 - 0.34 * (t1 ** 2))
                th = 0.0018
                p_a = Vector((dx * f_len * t0, dy * f_len * t0, z0))
                p_b = Vector((dx * f_len * t1, dy * f_len * t1, z1))
                pts_t = [
                    p_a + Vector((px * w0, py * w0, th)),
                    p_b + Vector((px * w1, py * w1, th)),
                    p_b - Vector((px * w1, py * w1, th)),
                    p_a - Vector((px * w0, py * w0, th)),
                ]
                pts_b = [Vector((q.x, q.y, q.z - 2.0 * th)) for q in pts_t]
                vt = [bm_f.verts.new(q) for q in pts_t]
                vb = [bm_f.verts.new(q) for q in pts_b]
                bm_f.faces.new(vt)
                bm_f.faces.new(list(reversed(vb)))
                for k in range(4):
                    nk = (k + 1) % 4
                    bm_f.faces.new((vt[k], vb[k], vb[nk], vt[nk]))
        bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
        _apply_world_box_uvs(bm_f, scale=4.0)
        fmesh = bpy.data.meshes.new("JapaneseFern_Proto_Mesh")
        bm_f.to_mesh(fmesh)
        bm_f.free()
        for p in fmesh.polygons:
            p.use_smooth = True
        fern_proto = bpy.data.objects.new("JapaneseFern_Proto", fmesh)
        fern_proto.data.materials.append(mat_grass)
        fern_proto.hide_render = True
        fern_proto.hide_viewport = True
        collection.objects.link(fern_proto)

    rng = random.Random(602)
    fern_pts = []
    # Tucked neatly around tree roots, rear boulders & stone lantern plinth (leaving open Kyoto moss floor clean!)
    anchors = [
        (-2.35, 0.72), (-1.65, 1.85), (-2.75, 1.65), (-2.15, -2.25),
        (2.35, -1.25), (2.95, -1.85), (3.15, 1.05), (2.25, 2.25),
        (0.35, 3.05), (-1.25, 3.05), (-3.15, 0.95), (-3.05, -1.15),
    ]
    for ax, ay in anchors:
        for _ in range(7):
            x = ax + rng.uniform(-0.55, 0.55)
            y = ay + rng.uniform(-0.55, 0.55)
            if math.hypot(x, y + 0.30) < 1.25:
                continue
            z = _island_surface_z(x, y)
            if z < 0.14:
                continue
            fern_pts.append((x, y, z - 0.015))

    fp_mesh = bpy.data.meshes.new("Island_Ferns_Pts")
    fp_mesh.from_pydata(fern_pts, [], [])
    fp_mesh.update()
    fern_obj = bpy.data.objects.new("Island_Ferns", fp_mesh)
    collection.objects.link(fern_obj)

    mod = fern_obj.modifiers.new(name="GN_Ferns", type="NODES")
    ng = bpy.data.node_groups.new("GN_Island_Ferns", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    sn_v = nodes.new("ShaderNodeValue")
    keyframe_season_value(sn_v.outputs[0], "snow_coverage")
    inv_sn = nodes.new("ShaderNodeMapRange")
    inv_sn.clamp = True
    inv_sn.inputs["From Min"].default_value = 0.0
    inv_sn.inputs["From Max"].default_value = 0.70
    inv_sn.inputs["To Min"].default_value = 1.0
    inv_sn.inputs["To Max"].default_value = 0.0
    links.new(sn_v.outputs[0], inv_sn.inputs["Value"])

    r_sc = nodes.new("FunctionNodeRandomValue")
    r_sc.data_type = "FLOAT"
    r_sc.inputs["Min"].default_value = 0.65
    r_sc.inputs["Max"].default_value = 1.22
    r_sc.inputs["Seed"].default_value = 603
    sc_m = nodes.new("ShaderNodeMath")
    sc_m.operation = "MULTIPLY"
    links.new(r_sc.outputs["Value"], sc_m.inputs[0])
    links.new(inv_sn.outputs["Result"], sc_m.inputs[1])

    r_rot = nodes.new("FunctionNodeRandomValue")
    r_rot.data_type = "FLOAT_VECTOR"
    r_rot.inputs["Min"].default_value = (-0.15, -0.15, 0.0)
    r_rot.inputs["Max"].default_value = (0.15, 0.15, 6.283)
    r_rot.inputs["Seed"].default_value = 604

    oi = nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = fern_proto
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    links.new(r_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(sc_m.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    created.append(fern_obj)

    # 2. Seasonal fallen cherry-petal (Spring) & crimson-leaf (Autumn) ground scatter on moss (with explicit UVs!)
    for tag, mat_c, from_p, to_p, length, width, seed_c in [
        ("Island_Fallen_Petals", mat_blossom, "from_blossom", "to_blossom", 0.026, 0.018, 610),
        ("Island_Fallen_Leaves", mat_leaf,    "from_autumn",  "to_autumn",  0.068, 0.036, 620),
    ]:
        bm_c = bmesh.new()
        th = 0.0008
        pts_t = [
            Vector((-length * 0.45, 0.0, th)),
            Vector((0.0, width * 0.5, 0.003 + th)),
            Vector((length * 0.5, 0.0, 0.002 + th)),
            Vector((0.0, -width * 0.5, 0.003 + th)),
        ]
        pts_b = [Vector((q.x, q.y, q.z - 2.0 * th)) for q in pts_t]
        vt = [bm_c.verts.new(q) for q in pts_t]
        vb = [bm_c.verts.new(q) for q in pts_b]
        bm_c.faces.new(vt)
        bm_c.faces.new(list(reversed(vb)))
        for k in range(4):
            nk = (k + 1) % 4
            bm_c.faces.new((vt[k], vb[k], vb[nk], vt[nk]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        _apply_world_box_uvs(bm_c, scale=12.0)
        cmesh = bpy.data.meshes.new(f"{tag}_Proto_Mesh")
        bm_c.to_mesh(cmesh)
        bm_c.free()
        cproto = bpy.data.objects.new(f"{tag}_Proto", cmesh)
        cproto.data.materials.append(mat_c)
        cproto.hide_render = True
        cproto.hide_viewport = True
        collection.objects.link(cproto)

        rng_c = random.Random(seed_c)
        c_pts = []
        for _ in range(1500):
            ang = rng_c.uniform(0.0, 2.0 * math.pi)
            rad = math.sqrt(rng_c.uniform(0.08, 1.0)) * 4.05
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            if math.hypot(x, y + 0.30) < 0.68:
                continue
            z = _island_surface_z(x, y)
            if z < 0.08:
                continue
            c_pts.append((x, y, z + 0.006))

        cpm = bpy.data.meshes.new(f"{tag}_Pts")
        cpm.from_pydata(c_pts, [], [])
        cpm.update()
        cobj = bpy.data.objects.new(tag, cpm)
        collection.objects.link(cobj)

        cmod = cobj.modifiers.new(name=f"GN_{tag}", type="NODES")
        cng = bpy.data.node_groups.new(f"GN_{tag}", "GeometryNodeTree")
        cng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        cng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        cmod.node_group = cng
        cn, cl = cng.nodes, cng.links
        ci, co = cn.new("NodeGroupInput"), cn.new("NodeGroupOutput")

        pos_c = cn.new("GeometryNodeInputPosition")
        sep_c = cn.new("ShaderNodeSeparateXYZ")
        cl.new(pos_c.outputs["Position"], sep_c.inputs["Vector"])
        pxy = cn.new("ShaderNodeCombineXYZ")
        cl.new(sep_c.outputs["X"], pxy.inputs["X"])
        cl.new(sep_c.outputs["Y"], pxy.inputs["Y"])
        oxy = cn.new("ShaderNodeCombineXYZ")
        keyframe_season_value(oxy.inputs["X"], "front_origin_x")
        keyframe_season_value(oxy.inputs["Y"], "front_origin_y")
        dc = cn.new("ShaderNodeVectorMath")
        dc.operation = "DISTANCE"
        cl.new(pxy.outputs["Vector"], dc.inputs[0])
        cl.new(oxy.outputs["Vector"], dc.inputs[1])
        fr = cn.new("ShaderNodeValue")
        keyframe_season_value(fr.outputs[0], "front_radius")
        sr = cn.new("ShaderNodeMath")
        sr.operation = "SUBTRACT"
        cl.new(fr.outputs[0], sr.inputs[0])
        cl.new(dc.outputs["Value"], sr.inputs[1])
        rm = cn.new("ShaderNodeMapRange")
        rm.clamp = True
        rm.inputs["From Min"].default_value = -0.6
        rm.inputs["From Max"].default_value = 0.6
        cl.new(sr.outputs["Value"], rm.inputs["Value"])
        fa = cn.new("ShaderNodeValue")
        keyframe_season_value(fa.outputs[0], "front_active")
        em = cn.new("ShaderNodeMath")
        em.operation = "MULTIPLY"
        em.use_clamp = True
        cl.new(rm.outputs["Result"], em.inputs[0])
        cl.new(fa.outputs[0], em.inputs[1])

        vf = cn.new("ShaderNodeValue")
        keyframe_season_value(vf.outputs[0], from_p)
        vt_n = cn.new("ShaderNodeValue")
        keyframe_season_value(vt_n.outputs[0], to_p)
        mx = cn.new("ShaderNodeMix")
        mx.data_type = "FLOAT"
        mx.clamp_factor = True
        cl.new(em.outputs["Value"], mx.inputs["Factor"])
        cl.new(vf.outputs[0], mx.inputs["A"])
        cl.new(vt_n.outputs[0], mx.inputs["B"])

        sn_c = cn.new("ShaderNodeValue")
        keyframe_season_value(sn_c.outputs[0], "snow_coverage")
        not_sn = cn.new("ShaderNodeMapRange")
        not_sn.clamp = True
        not_sn.inputs["From Min"].default_value = 0.0
        not_sn.inputs["From Max"].default_value = 0.25
        not_sn.inputs["To Min"].default_value = 1.0
        not_sn.inputs["To Max"].default_value = 0.0
        cl.new(sn_c.outputs[0], not_sn.inputs["Value"])

        vis_m = cn.new("ShaderNodeMath")
        vis_m.operation = "MULTIPLY"
        cl.new(mx.outputs["Result"], vis_m.inputs[0])
        cl.new(not_sn.outputs["Result"], vis_m.inputs[1])

        rc_sc = cn.new("FunctionNodeRandomValue")
        rc_sc.data_type = "FLOAT"
        rc_sc.inputs["Min"].default_value = 0.75
        rc_sc.inputs["Max"].default_value = 1.45
        rc_sc.inputs["Seed"].default_value = seed_c + 1
        sm = cn.new("ShaderNodeMath")
        sm.operation = "MULTIPLY"
        cl.new(rc_sc.outputs["Value"], sm.inputs[0])
        cl.new(vis_m.outputs["Value"], sm.inputs[1])

        rc_rot = cn.new("FunctionNodeRandomValue")
        rc_rot.data_type = "FLOAT_VECTOR"
        rc_rot.inputs["Min"].default_value = (-0.12, -0.12, 0.0)
        rc_rot.inputs["Max"].default_value = (0.12, 0.12, 6.283)
        rc_rot.inputs["Seed"].default_value = seed_c + 2

        coi = cn.new("GeometryNodeObjectInfo")
        coi.inputs["Object"].default_value = cproto
        cinst = cn.new("GeometryNodeInstanceOnPoints")
        cl.new(ci.outputs["Geometry"], cinst.inputs["Points"])
        cl.new(coi.outputs["Geometry"], cinst.inputs["Instance"])
        cl.new(rc_rot.outputs["Value"], cinst.inputs["Rotation"])
        cl.new(sm.outputs["Value"], cinst.inputs["Scale"])
        cl.new(cinst.outputs["Instances"], co.inputs["Geometry"])
        created.append(cobj)

    return created


def build_island_winter_snowdrifts(collection: bpy.types.Collection, mat_snow: bpy.types.Material) -> bpy.types.Object:
    """Build a high-res sculpted wind-carved sastrugi winter snow blanket conforming organically to Island_Main."""
    bm = bmesh.new()
    rings = 48
    segs = 128

    def _snow_thickness(x: float, y: float, frac: float) -> float:
        d_fox = math.hypot(x, y + 0.30)
        fox_fade = min(1.0, max(0.0, (d_fox - 0.58) / 0.72))
        edge_fade = max(0.0, 1.0 - max(0.0, (frac - 0.72) / 0.28) ** 1.35)
        # Anisotropic wind-carved sastrugi drift ridges (elongated along prevailing NW-SE winter wind!)
        wx = x * 0.78 + y * 0.62
        wy = -x * 0.62 + y * 0.78
        n1 = 0.5 + 0.5 * noise.noise(Vector((wx * 0.42 + 1.2, wy * 1.15 - 2.3, 0.4)))
        n2 = 0.5 + 0.5 * noise.noise(Vector((wx * 1.10 - 3.1, wy * 2.40 + 0.8, 1.7)))
        sastrugi = 0.018 * (0.5 + 0.5 * math.sin(wy * 3.4 + 1.8 * n1))
        return (0.010 + 0.052 * n1 + 0.022 * n2 + sastrugi) * fox_fade * edge_fade

    z0 = _island_surface_z(0.0, 0.0)
    c_top = bm.verts.new((0.0, 0.0, z0 + _snow_thickness(0.0, 0.0, 0.0)))
    c_bot = bm.verts.new((0.0, 0.0, z0 - 0.08))

    top_rings = []
    for ri in range(1, rings + 1):
        frac = ri / rings
        ring = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            shore_r = 4.18 + 0.32 * math.sin(2.0 * ang + 0.4) + 0.20 * math.cos(3.0 * ang - 0.7)
            r = shore_r * frac
            x, y = r * math.cos(ang), r * math.sin(ang)
            zg = _island_surface_z(x, y)
            th = _snow_thickness(x, y, frac) if ri < rings else -0.04
            ring.append(bm.verts.new((x, y, zg + th)))
        top_rings.append(ring)

    bot_outer = [bm.verts.new((v.co.x, v.co.y, v.co.z - 0.12)) for v in top_rings[-1]]
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((c_top, top_rings[0][si], top_rings[0][ni]))
    for ri in range(len(top_rings) - 1):
        ra, rb = top_rings[ri], top_rings[ri + 1]
        for si in range(segs):
            ni = (si + 1) % segs
            bm.faces.new((ra[si], rb[si], rb[ni], ra[ni]))
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((top_rings[-1][si], bot_outer[si], bot_outer[ni], top_rings[-1][ni]))
        bm.faces.new((c_bot, bot_outer[ni], bot_outer[si]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=0.65)
    mesh = bpy.data.meshes.new("Island_Winter_Snowdrifts_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Island_Winter_Snowdrifts", mesh)
    obj.data.materials.append(mat_snow)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_IslandSnowdrifts", type="NODES")
    ng = bpy.data.node_groups.new("GN_Island_Winter_Snowdrifts", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    w_mask = _ring_front_winter_mask_nodes(nodes, links)
    del_c = nodes.new("ShaderNodeMath")
    del_c.operation = "LESS_THAN"
    del_c.inputs[1].default_value = 0.32
    links.new(w_mask, del_c.inputs[0])

    del_g = nodes.new("GeometryNodeDeleteGeometry")
    del_g.domain = "FACE"
    links.new(n_in.outputs["Geometry"], del_g.inputs["Geometry"])
    links.new(del_c.outputs["Value"], del_g.inputs["Selection"])
    links.new(del_g.outputs["Geometry"], n_out.inputs["Geometry"])
    return obj


def build_winter_shore_ice(collection: bpy.types.Collection, mat_ice: bpy.types.Material) -> bpy.types.Object:
    """Build physical 3.5 cm stepped shore-attached winter shelf ice with organic frosted snow-ice margin."""
    from scene.season_controller import keyframe_season_value

    bm = bmesh.new()
    segs = 216
    n_rad = 24
    r_min = 3.68
    r_max_base = 8.2
    z_top = 0.024
    z_bot = -0.014

    top_rings = []
    bot_rings = []
    for ri in range(n_rad + 1):
        frac = ri / n_rad
        tr = []
        br = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            edge_j = (
                1.0
                + 0.16 * math.sin(3.0 * ang + 0.8)
                + 0.11 * math.cos(5.0 * ang - 1.4)
                + 0.07 * math.sin(11.0 * ang + 2.1)
            )
            r_eff = r_min + (r_max_base * edge_j - r_min) * frac
            x, y = r_eff * math.cos(ang), r_eff * math.sin(ang)
            n_z = 0.006 * noise.noise(Vector((x * 0.85, y * 0.85, 2.3)))
            # Crisp physical shelf plateau stepping smoothly down at the outer melting rim (frac > 0.84)
            edge_taper = max(0.08, 1.0 - max(0.0, (frac - 0.84) / 0.16) ** 1.6)
            tr.append(bm.verts.new((x, y, z_top * edge_taper + n_z * edge_taper)))
            br.append(bm.verts.new((x, y, z_bot)))
        top_rings.append(tr)
        bot_rings.append(br)

    for rk in range(n_rad):
        ta, tb = top_rings[rk], top_rings[rk + 1]
        ba, bb = bot_rings[rk], bot_rings[rk + 1]
        for si in range(segs):
            ni = (si + 1) % segs
            bm.faces.new((ta[si], tb[si], tb[ni], ta[ni]))
            bm.faces.new((ba[ni], bb[ni], bb[si], ba[si]))
    for si in range(segs):
        ni = (si + 1) % segs
        bm.faces.new((top_rings[0][ni], bot_rings[0][ni], bot_rings[0][si], top_rings[0][si]))
        bm.faces.new((top_rings[-1][si], bot_rings[-1][si], bot_rings[-1][ni], top_rings[-1][ni]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=0.35)
    mesh = bpy.data.meshes.new("Winter_Shore_Ice_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Winter_Shore_Ice", mesh)
    obj.data.materials.append(mat_ice)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_WinterShoreIce", type="NODES")
    ng = bpy.data.node_groups.new("GN_Winter_Shore_Ice", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    pos = nodes.new("GeometryNodeInputPosition")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Position"], sep.inputs["Vector"])
    cxy = nodes.new("ShaderNodeCombineXYZ")
    links.new(sep.outputs["X"], cxy.inputs["X"])
    links.new(sep.outputs["Y"], cxy.inputs["Y"])
    rlen = nodes.new("ShaderNodeVectorMath")
    rlen.operation = "LENGTH"
    links.new(cxy.outputs["Vector"], rlen.inputs[0])

    ir = nodes.new("ShaderNodeValue")
    keyframe_season_value(ir.outputs[0], "ice_radius")
    r_lim = nodes.new("ShaderNodeMath")
    r_lim.operation = "MULTIPLY"
    r_lim.inputs[1].default_value = 9.8
    links.new(ir.outputs[0], r_lim.inputs[0])

    gt = nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    links.new(rlen.outputs["Value"], gt.inputs[0])
    links.new(r_lim.outputs["Value"], gt.inputs[1])

    del_g = nodes.new("GeometryNodeDeleteGeometry")
    del_g.domain = "FACE"
    links.new(n_in.outputs["Geometry"], del_g.inputs["Geometry"])
    links.new(gt.outputs["Value"], del_g.inputs["Selection"])
    links.new(del_g.outputs["Geometry"], n_out.inputs["Geometry"])
    return obj


def _mountain_surface_z(x: float, y: float, r: float, ang: float, r_inner: float = 225.0, r_outer: float = 1140.0) -> float:
    """Asymmetric 3-range Japanese alpine lake vista (225m..1140m): bold forested left headland opening to a sweeping misty right-side lake bay & layered distant peaks!"""
    if r <= r_inner + 1.0 or r >= r_outer - 4.0:
        return -5.0

    def _ridged(sx: float, sy: float, scale: float, seed_z: float) -> float:
        # Weathered, densely forested Japanese lake-district hills: broad rounded massifs (smooth fBm) carrying only
        # softened ridge spurs (ridged^1.3 at reduced weight) -> no knife-edge alpine crests or faceted cut-paper ridgelines.
        def _soft(n: float) -> float:
            return 0.5 + 0.5 * n
        r1 = noise.noise(Vector((sx * scale, sy * scale, seed_z)))
        r2 = noise.noise(Vector((sx * scale * 2.2 + 4.1, sy * scale * 2.2 - 3.7, seed_z + 1.3)))
        r3 = noise.noise(Vector((sx * scale * 4.8 - 1.9, sy * scale * 4.8 + 2.4, seed_z + 2.7)))
        r4 = noise.noise(Vector((sx * scale * 10.5 + 7.2, sy * scale * 10.5 - 5.8, seed_z + 4.1)))
        smooth = _soft(r1) * 0.56 + _soft(r2) * 0.26 + _soft(r3) * 0.12 + _soft(r4) * 0.06
        ridged = ((1.0 - abs(r1)) ** 1.3) * 0.55 + ((1.0 - abs(r2)) ** 1.3) * 0.28 + ((1.0 - abs(r3)) ** 1.25) * 0.17
        return 0.62 * smooth + 0.38 * ridged

    # Wide asymmetric open alpine lake bay sweeping past the right side of the island (ang ~ 45..112 deg -> camera right!)
    # Near-shore range h1 drops beneath the lake across the bay, revealing misty mid-range & far alpine peaks!
    d_bay = math.atan2(math.sin(ang - math.radians(78.0)), math.cos(ang - math.radians(78.0)))
    bay_clear = 1.0 - 0.96 * math.exp(-((d_bay / 0.58) ** 2))
    # Bold framing mountain headland on camera-left (ang ~ 132 deg)
    d_left = math.atan2(math.sin(ang - math.radians(136.0)), math.cos(ang - math.radians(136.0)))
    left_boost = 1.0 + 0.55 * math.exp(-((d_left / 0.42) ** 2))

    # Range 1 (near forested headland, submerged across open right-hand bay!)
    e1 = math.exp(-((r - 315.0) / 82.0) ** 2)
    h1 = e1 * (8.0 + 48.0 * _ridged(x, y, 0.0076, 1.1)) * bay_clear * left_boost

    # Range 2 (staggered mid-distance hazy mountain ridges framing the bay)
    d_mid = math.atan2(math.sin(ang - math.radians(66.0)), math.cos(ang - math.radians(66.0)))
    mid_open = 1.0 - 0.52 * math.exp(-((d_mid / 0.44) ** 2))
    e2 = math.exp(-((r - 610.0) / 130.0) ** 2)
    h2 = e2 * (16.0 + 108.0 * _ridged(x, y, 0.0048, 3.7)) * mid_open

    # Range 3 (soaring far Japanese Alps peaks with dramatic silhouette variation across the open bay!)
    e3 = math.exp(-((r - 935.0) / 155.0) ** 2)
    h3 = e3 * (38.0 + 215.0 * _ridged(x, y, 0.0031, 6.4)) * (0.52 + 0.58 * abs(math.cos(ang - math.radians(96.0))))

    t_in = min(1.0, max(0.0, (r - r_inner) / 52.0))
    t_in_sm = t_in * t_in * (3.0 - 2.0 * t_in)
    t_out = min(1.0, max(0.0, (r_outer - r) / 40.0))
    edge_fade = t_in_sm * t_out
    h_max = max(h1, h2, h3)
    return -4.5 * (1.0 - edge_fade) + (h_max - 2.2 * (1.0 - bay_clear) * e1) * edge_fade


def build_distant_mountains(collection: bpy.types.Collection, mat_mountains: bpy.types.Material) -> bpy.types.Object:
    """Build smooth high-resolution 320x112 3-range asymmetric Japanese alpine mountain vista with uniform world UVs."""
    bm = bmesh.new()
    # ~3x denser than v4.0 (320x112) so far-range ridgelines (r ~ 935 m) stay smooth at 4K/8K (~6 m vertex spacing).
    segs = 960
    n_rad = 224
    r_inner = 225.0
    r_outer = 1140.0

    rings = []
    for ri in range(n_rad + 1):
        t = ri / n_rad
        rad = r_inner + (r_outer - r_inner) * (t ** 1.18)
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            z = _mountain_surface_z(x, y, rad, ang, r_inner, r_outer)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for rk in range(len(rings) - 1):
        ra, rb = rings[rk], rings[rk + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))
    ra, rb = rings[-1], rings[0]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=0.055)

    mesh = bpy.data.meshes.new("Distant_Mountains_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Distant_Mountains", mesh)
    obj.data.materials.append(mat_mountains)
    collection.objects.link(obj)
    return obj


def _add_thin_foliage_wafer(bm: bmesh.types.BMesh, mat: Matrix, length: float, width: float, arch: float = 0.14) -> None:
    """Append a thin manifold jagged botanical foliage frond/sprig wafer (ZERO Play-Doh icospheres!)."""
    th = 0.035
    pts_t = [
        Vector((0.0,           0.0,           th)),
        Vector((length * 0.28,  width * 0.52, arch * 0.35 + th)),
        Vector((length * 0.62,  width * 0.44, arch * 0.10 + th)),
        Vector((length * 1.00,  0.0,         -arch * 0.45 + th)),
        Vector((length * 0.62, -width * 0.44, arch * 0.10 + th)),
        Vector((length * 0.28, -width * 0.52, arch * 0.35 + th)),
    ]
    pts_b = [Vector((p.x, p.y, p.z - 2.0 * th)) for p in pts_t]
    vt = [bm.verts.new(mat @ p) for p in pts_t]
    vb = [bm.verts.new(mat @ p) for p in pts_b]
    bm.faces.new((vt[0], vt[1], vt[2], vt[3]))
    bm.faces.new((vt[0], vt[3], vt[4], vt[5]))
    bm.faces.new((vb[3], vb[2], vb[1], vb[0]))
    bm.faces.new((vb[5], vb[4], vb[3], vb[0]))
    n = len(vt)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((vt[i], vb[i], vb[ni], vt[ni]))


def _make_organic_evergreen_proto(name: str, seed: int, mat: bpy.types.Material, col: bpy.types.Collection) -> bpy.types.Object:
    """Build a feathery layered Japanese Sugi/Hinoki cedar from 54 drooping serrated bough-frond wafers (ZERO smooth cones or clay icospheres!)."""
    import random

    rng = random.Random(seed)
    bm = bmesh.new()
    h_tot = rng.uniform(9.5, 13.5)
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=6,
        radius1=0.26, radius2=0.04, depth=h_tot,
        matrix=Matrix.Translation((0.0, 0.0, h_tot * 0.5)),
    )
    # 54 thin feathery bough fronds arranged in irregular golden-angle whorls with organic drooping tips
    n_fronds = 54
    for fi in range(n_fronds):
        frac = fi / max(1, n_fronds - 1)
        z = 1.4 + frac * (h_tot - 1.5) + rng.uniform(-0.22, 0.22)
        ang = fi * 2.39996 + rng.uniform(-0.32, 0.32)
        env = ((1.0 - frac * 0.90) ** 0.85) * rng.uniform(0.72, 1.24)
        f_len = max(0.55, 2.85 * env)
        f_wid = max(0.38, 1.45 * env)
        pitch = math.radians(rng.uniform(8.0, 26.0) * (1.0 - 0.55 * frac))
        roll = math.radians(rng.uniform(-22.0, 22.0))
        fm = (
            Matrix.Translation((0.0, 0.0, z))
            @ Matrix.Rotation(ang, 4, "Z")
            @ Matrix.Rotation(pitch, 4, "Y")
            @ Matrix.Rotation(roll, 4, "X")
        )
        _add_thin_foliage_wafer(bm, fm, length=f_len, width=f_wid, arch=0.22 * env)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=0.25)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def _make_organic_deciduous_proto(name: str, seed: int, mat: bpy.types.Material, col: bpy.types.Collection) -> bpy.types.Object:
    """Build an airy layered Japanese maple/beech tree with forked limbs & 88 intersecting foliage-sprig wafers (ZERO Play-Doh broccoli blobs!)."""
    import random

    rng = random.Random(seed)
    bm = bmesh.new()
    # Multi-limb forked trunk silhouette
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=6,
        radius1=0.24, radius2=0.10, depth=4.4,
        matrix=Matrix.Translation((0.0, 0.0, 2.2)),
    )
    branch_centers = []
    for bi in range(5):
        ba = 2.0 * math.pi * bi / 5.0 + rng.uniform(-0.35, 0.35)
        bl = rng.uniform(2.2, 3.6)
        bx, by = math.cos(ba) * bl * 0.72, math.sin(ba) * bl * 0.72
        bz = rng.uniform(5.2, 7.6)
        branch_centers.append(Vector((bx, by, bz)))
        # Subtle forked secondary limb
        mid = Vector((bx * 0.5, by * 0.5, 3.4 + (bz - 3.4) * 0.5))
        bdir = (Vector((bx, by, bz)) - Vector((0.0, 0.0, 3.4))).normalized()
        q = bdir.to_track_quat("Z", "X").to_matrix().to_4x4()
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=5,
            radius1=0.11, radius2=0.04, depth=(Vector((bx, by, bz)) - Vector((0.0, 0.0, 3.4))).length,
            matrix=Matrix.Translation(mid) @ q,
        )
    branch_centers.append(Vector((0.0, 0.0, rng.uniform(7.2, 8.8))))

    # 88 thin tilted multi-layer foliage-sprig wafers clustering organically around the forked limbs
    for ci in range(88):
        bc = branch_centers[ci % len(branch_centers)]
        off = Vector((
            rng.gauss(0.0, 1.15),
            rng.gauss(0.0, 1.15),
            rng.gauss(0.0, 0.72),
        ))
        pos = bc + off
        fm = (
            Matrix.Translation(pos)
            @ Matrix.Rotation(rng.uniform(0.0, 6.283), 4, "Z")
            @ Matrix.Rotation(rng.uniform(-0.55, 0.55), 4, "Y")
            @ Matrix.Rotation(rng.uniform(-0.45, 0.45), 4, "X")
        )
        _add_thin_foliage_wafer(bm, fm, length=rng.uniform(1.15, 2.05), width=rng.uniform(0.85, 1.55), arch=0.16)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_world_box_uvs(bm, scale=0.25)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def build_mountain_forest_canopy(
    collection: bpy.types.Collection,
    mat_evergreen: bpy.types.Material,
    mat_deciduous: bpy.types.Material | None = None,
) -> bpy.types.Object:
    """Build dense continuous mixed Japanese evergreen Sugi/Hinoki + lacy deciduous maple/beech alpine forest (22,000 trees!)."""
    import random

    if mat_deciduous is None:
        mat_deciduous = bpy.data.materials.get("Mat_MountainDeciduous") or mat_evergreen

    # 5 botanical prototypes (3 feathery Sugi/Hinoki conifers + 2 lacy multi-sprig maples -> 60/40 Kyoto woodland mix!)
    proto_col = bpy.data.collections.new("MountainForestProtos")
    proto_col.hide_render = True
    proto_col.hide_viewport = True
    collection.children.link(proto_col)

    _make_organic_evergreen_proto("MountainEvergreen_A", 701, mat_evergreen, proto_col)
    _make_organic_evergreen_proto("MountainEvergreen_B", 702, mat_evergreen, proto_col)
    _make_organic_evergreen_proto("MountainEvergreen_C", 703, mat_evergreen, proto_col)
    _make_organic_deciduous_proto("MountainDeciduous_A", 704, mat_deciduous, proto_col)
    _make_organic_deciduous_proto("MountainDeciduous_B", 705, mat_deciduous, proto_col)

    # Scatter 22,000 layered forest trees carpeting both near headlands and mid-range ridges (z = 0.1..88 m)!
    rng = random.Random(709)
    pts = []
    attempts = 0
    while len(pts) < 22000 and attempts < 115000:
        attempts += 1
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = 235.0 + (rng.random() ** 1.12) * 440.0
        x, y = rad * math.cos(ang), rad * math.sin(ang)
        z = _mountain_surface_z(x, y, rad, ang)
        if z < 0.1 or z > 88.0:
            continue
        if noise.noise(Vector((x * 0.011, y * 0.011, 4.7))) < -0.38:
            continue
        pts.append((x, y, z - 0.9))

    pts_mesh = bpy.data.meshes.new("Mountain_Forest_Canopy_Pts")
    pts_mesh.from_pydata(pts, [], [])
    pts_mesh.update()
    obj = bpy.data.objects.new("Mountain_Forest_Canopy", pts_mesh)
    collection.objects.link(obj)

    mod = obj.modifiers.new(name="GN_MountainForest", type="NODES")
    ng = bpy.data.node_groups.new("GN_Mountain_Forest_Canopy", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng
    nodes, links = ng.nodes, ng.links
    n_in, n_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    r_sc = nodes.new("FunctionNodeRandomValue")
    r_sc.data_type = "FLOAT_VECTOR"
    r_sc.inputs["Min"].default_value = (0.72, 0.72, 0.72)
    r_sc.inputs["Max"].default_value = (1.68, 1.68, 1.85)
    r_sc.inputs["Seed"].default_value = 710

    r_rot = nodes.new("FunctionNodeRandomValue")
    r_rot.data_type = "FLOAT_VECTOR"
    r_rot.inputs["Min"].default_value = (-0.06, -0.06, 0.0)
    r_rot.inputs["Max"].default_value = (0.06, 0.06, 6.283)
    r_rot.inputs["Seed"].default_value = 711

    ci = nodes.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = proto_col
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True

    inst = nodes.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True
    links.new(n_in.outputs["Geometry"], inst.inputs["Points"])
    links.new(ci.outputs["Instances"], inst.inputs["Instance"])
    links.new(r_rot.outputs["Value"], inst.inputs["Rotation"])
    links.new(r_sc.outputs["Value"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])
    return obj



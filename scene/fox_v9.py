#!/usr/bin/env python3
"""Hero Fox v9 — image-to-3D base body + concept-projected albedo + regional Huang fur.

Pipeline (deterministic, CPU-only, no external services at build time):
  1. Base mesh: `fox_full_character_base.glb`, generated on a GitHub runner by Hunyuan3D-2mini (CPU, standard VAE
     decode) from the approved Gate 1 Option A front turnaround view (`gen_fox_mesh.yml`). Normalised to the
     A11 height (1.13 m), facing -Y, seated on the enza mat, voxel-remeshed watertight.
  2. Albedo: the approved Gate 1 turnaround views (front, left side, back; mirrored side for the right flank) are
     projected orthographically onto the mesh, each registered by figure bounding box, weighted by
     (normal . view)^2, ray-cast occlusion tested and masked by the figure silhouette; unseen vertices are filled
     by neighbour diffusion. The result is baked to an A10-bounded texture so the hero matches the approved design
     (white fur, navy lacquer + blue odoshi lacing, charcoal hitatare/hakama, brass mon).
  3. Region masks derived from the projected colour drive the shading (fur base, glossy urushi lacquer, brass) and
     where fur is grown.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_GLB = REPO_ROOT / "build" / "assets" / "fox_base" / "fox_full_character_base.glb"
INPUT_DIR = REPO_ROOT / "build" / "fox_meshes" / "inputs"
CACHE_DIR = REPO_ROOT / "build" / "assets" / "fox_v9"
FOX_HEIGHT = 1.13
TEX_RES = 4096

# (view, image file, camera direction (from subject toward camera), weight, mirrored)
VIEWS = [
    ("front", "input_front.png", Vector((0.0, -1.0, 0.0)), 1.00, False),
    ("side", "input_side.png", Vector((1.0, 0.0, 0.0)), 0.90, False),
    ("back", "input_back.png", Vector((0.0, 1.0, 0.0)), 0.90, False),
    ("side_m", "input_side.png", Vector((-1.0, 0.0, 0.0)), 0.55, True),
]


def _select_only(obj: bpy.types.Object) -> None:
    bpy.context.view_layer.update()
    for ob in bpy.context.scene.objects:
        if ob is not None:
            ob.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def v9_available() -> bool:
    return BASE_GLB.exists() and (INPUT_DIR / "bboxes.json").exists()


def _load_normalised_bmesh() -> bmesh.types.BMesh:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(BASE_GLB))
    new_objs = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new_objs if o.type == "MESH"]
    src = max(meshes, key=lambda o: len(o.data.polygons))
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bm.transform(src.matrix_world)
    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    s = FOX_HEIGHT / (max(zs) - min(zs))
    z0 = min(zs)
    # Centre on the torso (z 40-65%), not the bbox: the curled tail would push the fox off its own centreline
    torso = [v.co for v in bm.verts if 0.40 <= (v.co.z - z0) * s / FOX_HEIGHT <= 0.65]
    cx = sum(c.x for c in torso) / len(torso)
    cy = sum(c.y for c in torso) / len(torso)
    for v in bm.verts:
        v.co = Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - z0) * s))
    return bm


def _strip_thin_head_sheets(mesh: bpy.types.Mesh, min_thickness: float = 0.0080) -> int:
    """Delete paper-thin sheets on the head (the image-to-3D model turns painted whiskers into ribbons of geometry)."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bvh = BVHTree.FromBMesh(bm)
    thin = set()
    for v in bm.verts:
        zr = v.co.z / FOX_HEIGHT
        if zr < 0.72 or zr > 0.90:      # face band only: the thin ears must survive
            continue
        n = v.normal
        hit = bvh.ray_cast(v.co - n * 0.0004, -n, 0.05)
        if hit[0] is not None and (hit[0] - v.co).length < min_thickness:
            thin.add(v)
    faces = [f for f in bm.faces if all(v in thin for v in f.verts)]
    bmesh.ops.delete(bm, geom=faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    return len(faces)


def _remesh_watertight(bm: bmesh.types.BMesh, voxel: float = 0.0032) -> bpy.types.Mesh:
    tmp_mesh = bpy.data.meshes.new("_fox9_raw")
    bm.to_mesh(tmp_mesh)
    bm.free()
    tmp = bpy.data.objects.new("_fox9_tmp", tmp_mesh)
    bpy.context.scene.collection.objects.link(tmp)
    rem = tmp.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.use_smooth_shade = True
    sm = tmp.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.5
    sm.iterations = 3
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(tmp.evaluated_get(deps), depsgraph=deps)
    mesh.name = "Fox_Hero_v9_Mesh"
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.meshes.remove(tmp_mesh)
    for p in mesh.polygons:
        p.use_smooth = True
    return mesh


def _load_image_array(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "sRGB"
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]  # top-left origin
    bpy.data.images.remove(img)
    return arr


def _srgb_to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# Face landmarks measured on the approved Gate 1 front view (input_front.png pixels)
FRONT_LANDMARKS_PX = {"eye_R": (390.0, 320.0), "eye_L": (472.5, 320.5), "nose": (432.5, 378.8)}
EYE_RADIUS = 0.0205
# Almond eye opening measured on the Gate 1 front view (half-width, half-height in metres; outer corner lift)
EYE_OPEN_HALF_W = 0.0190
EYE_OPEN_HALF_H = 0.0135
EYE_TILT_DEG = 8.0


def _registration(co: np.ndarray) -> dict:
    return {"xmin": co[:, 0].min(), "xmax": co[:, 0].max(), "ymin": co[:, 1].min(), "ymax": co[:, 1].max(),
            "zmax": co[:, 2].max(), "bboxes": json.loads((INPUT_DIR / "bboxes.json").read_text())}


def front_pixel_to_surface(mesh: bpy.types.Mesh, reg: dict, px: float, py: float) -> Vector | None:
    """Map a front-view concept pixel to the first body-surface hit seen from the front camera (-Y)."""
    bx0, by0, bx1, by1 = reg["bboxes"]["front"]
    x = reg["xmin"] + (px - bx0) / (bx1 - bx0) * (reg["xmax"] - reg["xmin"])
    z = reg["zmax"] - (py - by0) / (by1 - by0) * reg["zmax"]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    hit = bvh.ray_cast(Vector((x, -2.0, z)), Vector((0.0, 1.0, 0.0)), 4.0)
    return hit[0]


def project_concept_colours(mesh: bpy.types.Mesh) -> tuple[np.ndarray, np.ndarray]:
    """Return (linear RGB per vertex, coverage weight per vertex) projected from the Gate 1 turnaround views."""
    bboxes = json.loads((INPUT_DIR / "bboxes.json").read_text())
    co = np.array([v.co[:] for v in mesh.vertices], dtype=np.float64)
    mesh.calc_normals_split() if hasattr(mesh, "calc_normals_split") else None
    nor = np.array([v.normal[:] for v in mesh.vertices], dtype=np.float64)
    xmin, xmax = co[:, 0].min(), co[:, 0].max()
    ymin, ymax = co[:, 1].min(), co[:, 1].max()
    zmax = co[:, 2].max()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()

    acc = np.zeros((len(co), 3))
    wsum = np.zeros(len(co))
    for name, fname, cam_dir, w_view, mirrored in VIEWS:
        img = _srgb_to_linear(_load_image_array(INPUT_DIR / fname))
        key = "side" if name.startswith("side") else name
        mask_img = _load_image_array(INPUT_DIR / f"mask_{key}.png")[:, :, 0] > 0.5
        h, w = img.shape[:2]
        bx0, by0, bx1, by1 = bboxes[key]
        if name == "front":
            u = (co[:, 0] - xmin) / (xmax - xmin)
        elif name == "back":
            u = (xmax - co[:, 0]) / (xmax - xmin)
        else:
            u = (co[:, 1] - ymin) / (ymax - ymin)  # side view: +Y (the fox's back) is image right
        vv = (zmax - co[:, 2]) / zmax
        px = np.clip(np.round(bx0 + u * (bx1 - bx0)).astype(int), 0, w - 1)
        py = np.clip(np.round(by0 + vv * (by1 - by0)).astype(int), 0, h - 1)
        facing = nor @ np.array(cam_dir[:])
        wt = np.clip(facing, 0.0, 1.0) ** 2 * w_view
        if name.startswith("side"):
            # side views register only approximately: never let their eyes/nose land on the cheeks
            wt *= 1.0 - np.clip((co[:, 2] / FOX_HEIGHT - 0.66) / 0.03, 0.0, 1.0)
        wt *= mask_img[py, px]
        cand = np.nonzero(wt > 1e-3)[0]
        d = Vector(cam_dir[:])
        for i in cand:  # ray-cast occlusion toward the camera
            o = Vector(co[i]) + Vector(nor[i]) * 0.002
            hit = bvh.ray_cast(o, d, 3.0)
            if hit[0] is not None:
                wt[i] = 0.0
        acc += img[py, px] * wt[:, None]
        wsum += wt
        print(f"[FoxV9] projected {name}: {int((wt > 1e-3).sum())} visible verts")

    rgb = np.where(wsum[:, None] > 1e-6, acc / np.maximum(wsum, 1e-6)[:, None], 0.0)
    known = wsum > 0.05
    # Fill unseen vertices (armpits, under-tail, between knees) by iterative neighbour diffusion
    edges = np.array([e.vertices[:] for e in mesh.edges], dtype=np.int64)
    for _ in range(60):
        if known.all():
            break
        s = np.zeros_like(rgb)
        c = np.zeros(len(rgb))
        k = known.astype(np.float64)
        np.add.at(s, edges[:, 0], rgb[edges[:, 1]] * k[edges[:, 1], None])
        np.add.at(c, edges[:, 0], k[edges[:, 1]])
        np.add.at(s, edges[:, 1], rgb[edges[:, 0]] * k[edges[:, 0], None])
        np.add.at(c, edges[:, 1], k[edges[:, 0]])
        newly = (~known) & (c > 0)
        rgb[newly] = s[newly] / c[newly, None]
        known = known | newly
    return rgb, wsum


def tail_mask(co: np.ndarray) -> np.ndarray:
    """Geometric tail region of the generated body (low, beside/behind the seiza legs on the fox's left/back)."""
    zn = co[:, 2] / FOX_HEIGHT
    r_xy = np.hypot(co[:, 0], co[:, 1] - 0.02)
    low = np.clip((0.30 - zn) / 0.05, 0, 1)
    outside = np.clip((r_xy - 0.24) / 0.05, 0, 1)
    side = np.clip((co[:, 0] - 0.16) / 0.05, 0, 1)
    back = np.clip((co[:, 1] - 0.20) / 0.05, 0, 1)
    return low * np.maximum(outside * np.maximum(side, back), np.minimum(side, back))


def classify_regions(rgb: np.ndarray, co: np.ndarray) -> dict[str, np.ndarray]:
    """Per-vertex soft masks from the projected concept colour (linear RGB) + geometry."""
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722])
    mx, mn = rgb.max(axis=1), rgb.min(axis=1)
    sat = (mx - mn) / np.maximum(mx, 1e-4)
    zn = co[:, 2] / FOX_HEIGHT
    head = np.clip((zn - 0.68) / 0.03, 0, 1)
    tail = tail_mask(co)
    colour_fur = np.clip((lum - 0.18) / 0.20, 0, 1) * np.clip((0.40 - sat) / 0.25, 0, 1)
    # The approved design has white fur ONLY on the head, neck ruff, paws and tail: gate by zone so pale cloth
    # highlights or projection bleed never sprout fur on sleeves / hakama / armour
    ruff = np.clip((zn - 0.56) / 0.02, 0, 1) * (np.abs(co[:, 0]) < 0.17)
    paws = (zn < 0.44) * (co[:, 1] < -0.05) * np.clip((lum - 0.25) / 0.15, 0, 1)
    zone = np.maximum.reduce([head, ruff, paws])
    fur = np.maximum(colour_fur * zone, tail)
    gold_raw = np.clip((sat - 0.35) / 0.2, 0, 1) * np.clip((rgb[:, 0] - rgb[:, 2] - 0.04) / 0.08, 0, 1)
    # Neck ruff / V-chest mane: everything that is not navy lacquer or brass is white fur in the approved design
    # (projected warm shading and armour-cord bleed otherwise read as brown stains on bare skin)
    above_collar = np.clip((zn - 0.64) / 0.02, 0, 1)                   # the muna-ita / eri collar stay armour
    warm = np.clip((rgb[:, 0] - rgb[:, 2] + 0.005) / 0.01, 0, 1)          # navy lacquer / blue cords excluded
    ruff_fur = ruff * above_collar * warm * np.clip((lum - 0.06) / 0.04, 0, 1) * (1 - gold_raw) * (co[:, 1] < 0.06)
    fur = np.maximum(fur, ruff_fur)
    gold = np.clip((sat - 0.35) / 0.2, 0, 1) * np.clip((rgb[:, 0] - rgb[:, 2] - 0.04) / 0.08, 0, 1) \
        * np.clip((lum - 0.06) / 0.08, 0, 1) * (1 - head)
    # Urushi lacquer is navy-black (blue >= red); the hitatare/hakama cloth is neutral charcoal
    blueish = np.clip((rgb[:, 2] - rgb[:, 0] + 0.004) / 0.008, 0, 1)
    # (the hakama legs / knees below the kusazuri are matte cloth, never lacquer)
    legs = 1 - np.clip((zn - 0.25) / 0.04, 0, 1)
    lacquer = np.clip((0.055 - lum) / 0.03, 0, 1) * blueish * (1 - gold) * (1 - head) * (1 - tail) * (1 - legs)
    eye = head * np.clip((sat - 0.45) / 0.15, 0, 1) * np.clip((rgb[:, 0] - rgb[:, 1]) / 0.05, 0, 1) \
        * np.clip((rgb[:, 1] - rgb[:, 2]) / 0.03, 0, 1) * np.clip((lum - 0.04) / 0.04, 0, 1)
    nose = head * np.clip((0.03 - lum) / 0.015, 0, 1)
    lacquer = np.maximum(lacquer, nose * 0.8)   # wet nose leather shares the glossy coat channel
    # White paint bleed on cloth/armour outside the fur zones (projection misregistration at sleeve edges)
    bleed = colour_fur * (1 - zone) * (1 - tail) * (1 - head)
    return {"fur": fur, "gold": gold, "lacquer": lacquer, "eye": eye, "nose": nose, "tail": tail,
            "ruff_fur": ruff_fur, "bleed": bleed}


def detect_face_landmarks(co: np.ndarray, masks: dict[str, np.ndarray]) -> dict[str, Vector]:
    """Eye centres (amber iris clusters, left/right) and nose tip (dark leather, most forward) on the body mesh."""
    out = {}
    eye = masks["eye"] > 0.5
    for side, sel in (("L", co[:, 0] > 0.0), ("R", co[:, 0] < 0.0)):
        idx = np.nonzero(eye & sel)[0]
        if len(idx) >= 6:
            out[f"eye_{side}"] = Vector(co[idx].mean(axis=0))
    nidx = np.nonzero(masks["nose"] > 0.5)[0]
    if len(nidx):
        front = nidx[np.argsort(co[nidx, 1])[: max(5, len(nidx) // 4)]]
        out["nose"] = Vector(co[front].mean(axis=0))
    return out


def _bake_vertex_rgb_to_image(obj: bpy.types.Object, rgb: np.ndarray, name: str, colorspace: str) -> bpy.types.Image:
    """Bake a per-vertex RGB (already final display/linear as requested) into a TEX_RES texture via Cycles EMIT bake."""
    mesh = obj.data
    attr = mesh.color_attributes.get(name) or mesh.color_attributes.new(name, "FLOAT_COLOR", "POINT")
    flat = np.concatenate([rgb, np.ones((len(rgb), 1))], axis=1).astype(np.float32).ravel()
    attr.data.foreach_set("color", flat)

    img = bpy.data.images.new(f"Fox9_{name}", TEX_RES, TEX_RES, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Linear Rec.709"
    mat = bpy.data.materials.new(f"_bake_{name}")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = name
    nt.links.new(ca.outputs["Color"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.nodes.active = tex
    old = list(mesh.materials)
    mesh.materials.clear()
    mesh.materials.append(mat)

    sc = bpy.context.scene
    prev_engine, prev_samples = sc.render.engine, sc.cycles.samples
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 1
    sc.render.bake.margin = 8
    _select_only(obj)
    bpy.ops.object.bake(type="EMIT")
    sc.render.engine, sc.cycles.samples = prev_engine, prev_samples

    mesh.materials.clear()
    for m in old:
        mesh.materials.append(m)
    bpy.data.materials.remove(mat)
    return img


def _save_png(img: bpy.types.Image, path: Path, as_srgb: bool, lo: float, hi: float) -> bpy.types.Image:
    """Clamp to an A10-auditable range, write an 8-bit PNG and reload it as a regular texture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
    rgb = np.clip(px[:, :3], lo, hi)
    if as_srgb:
        rgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1 / 2.4) - 0.055)
    px[:, :3] = rgb
    out = bpy.data.images.new(path.stem, img.size[0], img.size[1], alpha=False)
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw = str(path)
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    bpy.data.images.remove(img)
    tex = bpy.data.images.load(str(path), check_existing=True)
    tex.colorspace_settings.name = "sRGB" if as_srgb else "Non-Color"
    return tex


def build_fox_v9_body(col: bpy.types.Collection, fox_origin: Vector) -> dict:
    """Build `Fox_Hero` from the generated base mesh with concept-projected albedo; returns parts + vertex masks."""
    mesh = _remesh_watertight(_load_normalised_bmesh())
    removed = _strip_thin_head_sheets(mesh)
    if removed:
        bm2 = bmesh.new()
        bm2.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
        mesh = _remesh_watertight(bm2)
    print(f"[FoxV9] removed {removed} faces of paper-thin head sheets (generated whisker ribbons)")
    obj = bpy.data.objects.new("Fox_Hero", mesh)
    col.objects.link(obj)
    obj.location = fox_origin

    rgb, cover = project_concept_colours(mesh)
    co = np.array([v.co[:] for v in mesh.vertices], dtype=np.float64)
    masks = classify_regions(rgb, co)
    # The approved design's tail is pure white fur: override projection mis-registration on the tail, and give the
    # head fur a clean warm-white base (painted concept whiskers / shading never bake into the skin under the groom)
    white = np.array([0.62, 0.61, 0.58])
    t = masks["tail"][:, None]
    rgb = rgb * (1 - t) + white * t
    zn_v = co[:, 2] / FOX_HEIGHT
    hf = np.maximum(masks["fur"] * np.clip((zn_v - 0.66) / 0.03, 0, 1), masks["ruff_fur"])[:, None]
    rgb = rgb * (1 - hf) + white * hf
    cloth = np.array([0.045, 0.046, 0.050])
    bl = masks["bleed"][:, None]
    rgb = rgb * (1 - bl) + cloth * bl
    landmarks = detect_face_landmarks(co, masks)
    print(f"[FoxV9] landmarks: { {k: tuple(round(c, 3) for c in v) for k, v in landmarks.items()} }")

    # UVs for the baked textures (uniform islands)
    _select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")

    albedo_img = _bake_vertex_rgb_to_image(obj, rgb, "concept_rgb", "Linear Rec.709")
    albedo = _save_png(albedo_img, CACHE_DIR / "fox_v9_albedo.png", as_srgb=True, lo=0.025, hi=0.86)
    mask_rgb = np.stack([masks["fur"], masks["gold"], masks["lacquer"]], axis=1)
    mask_img = _bake_vertex_rgb_to_image(obj, mask_rgb, "region_masks", "Non-Color")
    region_tex = _save_png(mask_img, CACHE_DIR / "fox_v9_regions.png", as_srgb=False, lo=0.0, hi=1.0)

    mat = _make_v9_material(albedo, region_tex)
    mesh.materials.append(mat)
    obj["qa_hero"] = True
    obj["qa_role"] = "fox_body"
    print(f"[FoxV9] Fox_Hero v9: {len(mesh.vertices)} verts; fur-weighted verts {int((masks['fur'] > 0.5).sum())}")
    return {"fox_body": obj, "rgb": rgb, "masks": masks, "cover": cover, "co": co, "landmarks": landmarks}


def _make_v9_material(albedo: bpy.types.Image, regions: bpy.types.Image) -> bpy.types.Material:
    mat = bpy.data.materials.new("Mat_FoxV9_Body")
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = albedo
    t_alb.interpolation = "Cubic"
    nt.links.new(uv.outputs["UV"], t_alb.inputs["Vector"])
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    t_reg = nt.nodes.new("ShaderNodeTexImage")
    t_reg.image = regions
    nt.links.new(uv.outputs["UV"], t_reg.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_reg.outputs["Color"], sep.inputs["Color"])
    # Roughness: fur base 0.8, urushi lacquer 0.28 (+ clear coat), brass 0.35 metallic, cloth 0.85
    r1 = nt.nodes.new("ShaderNodeMix")
    r1.data_type = "FLOAT"
    r1.clamp_factor = True
    r1.inputs["A"].default_value = 0.82
    r1.inputs["B"].default_value = 0.38
    nt.links.new(sep.outputs["Blue"], r1.inputs["Factor"])
    r2 = nt.nodes.new("ShaderNodeMix")
    r2.data_type = "FLOAT"
    r2.clamp_factor = True
    nt.links.new(r1.outputs["Result"], r2.inputs["A"])
    r2.inputs["B"].default_value = 0.34
    nt.links.new(sep.outputs["Green"], r2.inputs["Factor"])
    nt.links.new(r2.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Metallic"])
    coat = nt.nodes.new("ShaderNodeMath")
    coat.operation = "MULTIPLY"
    coat.inputs[1].default_value = 0.35
    nt.links.new(sep.outputs["Blue"], coat.inputs[0])
    nt.links.new(coat.outputs["Value"], bsdf.inputs["Coat Weight"])
    bsdf.inputs["Coat Roughness"].default_value = 0.14
    # Fine surface micro-relief (lacquer orange-peel / cloth weave / skin) so close-ups never read as smooth plastic
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 420.0
    n.inputs["Detail"].default_value = 6.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.0006
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])

    # Macro relief: lacquered lame ridges (~3.6 cm pitch), silk odoshi cord weave where the projection is blue,
    # and high-frequency relief from the projected painted detail itself (edges/lacing catch light at 4K)
    oc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(oc.outputs["Object"], sp.inputs["Vector"])
    zf = nt.nodes.new("ShaderNodeMath")
    zf.operation = "MULTIPLY"
    zf.inputs[1].default_value = 2.0 * math.pi / 0.036
    nt.links.new(sp.outputs["Z"], zf.inputs[0])
    lame = nt.nodes.new("ShaderNodeMath")
    lame.operation = "SINE"
    nt.links.new(zf.outputs["Value"], lame.inputs[0])
    lame_s = nt.nodes.new("ShaderNodeMapRange")
    lame_s.inputs["From Min"].default_value = -1.0
    lame_s.inputs["From Max"].default_value = 1.0
    nt.links.new(lame.outputs["Value"], lame_s.inputs["Value"])
    lame_m = nt.nodes.new("ShaderNodeMath")
    lame_m.operation = "MULTIPLY"
    nt.links.new(lame_s.outputs["Result"], lame_m.inputs[0])
    nt.links.new(sep.outputs["Blue"], lame_m.inputs[1])
    alb_sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_alb.outputs["Color"], alb_sep.inputs["Color"])
    blue = nt.nodes.new("ShaderNodeMath")
    blue.operation = "SUBTRACT"
    nt.links.new(alb_sep.outputs["Blue"], blue.inputs[0])
    nt.links.new(alb_sep.outputs["Red"], blue.inputs[1])
    blue_m = nt.nodes.new("ShaderNodeMapRange")
    blue_m.clamp = True
    blue_m.inputs["From Min"].default_value = 0.02
    blue_m.inputs["From Max"].default_value = 0.08
    nt.links.new(blue.outputs["Value"], blue_m.inputs["Value"])
    weave = nt.nodes.new("ShaderNodeTexWave")
    weave.wave_type = "BANDS"
    weave.bands_direction = "DIAGONAL"
    weave.inputs["Scale"].default_value = 260.0
    weave.inputs["Distortion"].default_value = 1.5
    nt.links.new(oc.outputs["Object"], weave.inputs["Vector"])
    weave_m = nt.nodes.new("ShaderNodeMath")
    weave_m.operation = "MULTIPLY"
    nt.links.new(weave.outputs["Fac"], weave_m.inputs[0])
    nt.links.new(blue_m.outputs["Result"], weave_m.inputs[1])
    alb_lum = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(t_alb.outputs["Color"], alb_lum.inputs["Color"])
    h1 = nt.nodes.new("ShaderNodeMath")
    h1.operation = "MULTIPLY_ADD"
    h1.inputs[1].default_value = 0.8
    nt.links.new(lame_m.outputs["Value"], h1.inputs[0])
    nt.links.new(alb_lum.outputs["Val"], h1.inputs[2])
    h2 = nt.nodes.new("ShaderNodeMath")
    h2.operation = "MULTIPLY_ADD"
    h2.inputs[1].default_value = 0.5
    nt.links.new(weave_m.outputs["Value"], h2.inputs[0])
    nt.links.new(h1.outputs["Value"], h2.inputs[2])
    macro = nt.nodes.new("ShaderNodeBump")
    macro.inputs["Strength"].default_value = 0.35
    macro.inputs["Distance"].default_value = 0.0012
    nt.links.new(h2.outputs["Value"], macro.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], macro.inputs["Normal"])
    nt.links.new(macro.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ----------------------------------------------------------------------------------------------------------------
# Face: refractive amber eyes seated in the concept's eye positions + wet nose leather (via the lacquer gloss mask)
# ----------------------------------------------------------------------------------------------------------------
def _torus_bm(major: float, minor: float, seg_major: int = 48, seg_minor: int = 10, squash_z: float = 0.82) -> bmesh.types.BMesh:
    bm = bmesh.new()
    rings = []
    for i in range(seg_major):
        a = 2.0 * math.pi * i / seg_major
        ring = []
        for j in range(seg_minor):
            b = 2.0 * math.pi * j / seg_minor
            r = major + minor * math.cos(b)
            ring.append(bm.verts.new((r * math.cos(a), minor * math.sin(b), r * math.sin(a) * squash_z)))
        rings.append(ring)
    for i in range(seg_major):
        r0, r1 = rings[i], rings[(i + 1) % seg_major]
        for j in range(seg_minor):
            bm.faces.new((r0[j], r1[j], r1[(j + 1) % seg_minor], r0[(j + 1) % seg_minor]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _obj_from_bm(name: str, bm: bmesh.types.BMesh, col, mat, loc: Vector, rot=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    col.objects.link(obj)
    obj["qa_hero"] = True
    return obj


def build_v9_face(col, fox_obj: bpy.types.Object, eye_pts: dict[str, Vector]) -> dict:
    from scene.fox_anatomy import _make_fox_materials

    mats = _make_fox_materials()
    out = {}
    native_r = 0.0235                 # iris shader (pupil / collarette / limbal ring) is laid out for this radius
    k = EYE_RADIUS / native_r
    for side, sx in (("L", 1.0), ("R", -1.0)):
        hit = eye_pts.get(f"eye_{side}")
        if hit is None:
            continue
        centre = fox_obj.location + hit + Vector((0.0, EYE_RADIUS * 0.80, 0.0))
        rot = (0.0, 0.0, math.radians(sx * 9.0))
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=native_r)
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90.0), 3, "X"), verts=bm.verts)
        eye = _obj_from_bm(f"Fox_Eye_{side}", bm, col, mats["iris"], centre, rot)
        eye.scale = (k, k, k)
        out[f"eye_{side}"] = eye
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=native_r * 1.047)
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90.0), 3, "X"), verts=bm.verts)
        for v in bm.verts:
            if v.co.y < -native_r * 0.35:   # anterior corneal bulge
                v.co.y -= 0.0022 * ((-v.co.y - native_r * 0.35) / (native_r * 0.65))
        cor = _obj_from_bm(f"Fox_Cornea_{side}", bm, col, mats["cornea"], centre, rot)
        cor.scale = (k, k, k)
        out[f"cornea_{side}"] = cor
    return out


# ----------------------------------------------------------------------------------------------------------------
# Fur: regional Huang-hair groom grown only where the approved design shows white fur
# ----------------------------------------------------------------------------------------------------------------
def grow_v9_fur(fox_obj: bpy.types.Object, masks: dict, landmarks: dict, col, n_strands: int = 110000, seed: int = 909) -> dict:
    from scene.fox_fur import _build_curves_object, _make_huang_fur_material, _tangent_comb

    mesh = fox_obj.data
    nf = len(mesh.polygons)
    centres = np.zeros(nf * 3)
    normals = np.zeros(nf * 3)
    areas = np.zeros(nf)
    mesh.polygons.foreach_get("center", centres)
    mesh.polygons.foreach_get("normal", normals)
    mesh.polygons.foreach_get("area", areas)
    centres = centres.reshape(-1, 3)
    normals = normals.reshape(-1, 3)
    loop_tot = np.zeros(nf, dtype=np.int64)
    loop_start = np.zeros(nf, dtype=np.int64)
    mesh.polygons.foreach_get("loop_total", loop_tot)
    mesh.polygons.foreach_get("loop_start", loop_start)
    lv = np.zeros(len(mesh.loops), dtype=np.int64)
    mesh.loops.foreach_get("vertex_index", lv)
    fur_v = masks["fur"]
    face_fur = np.array([fur_v[lv[a:a + n]].mean() for a, n in zip(loop_start, loop_tot)])
    tail_v = masks["tail"]
    face_tail = np.array([tail_v[lv[a:a + n]].mean() for a, n in zip(loop_start, loop_tot)])

    zn = centres[:, 2] / FOX_HEIGHT
    eyes = [landmarks[k] for k in ("eye_L", "eye_R") if k in landmarks]
    nose = landmarks.get("nose")
    w = areas * np.clip((face_fur - 0.35) / 0.3, 0, 1)
    w *= np.where(zn > 0.70, 2.6, 1.0) * np.where(face_tail > 0.5, 1.3, 1.0)
    for side, sx in (("L", 1.0), ("R", -1.0)):  # keep the almond eye opening (and socket walls) clear of fur
        e = landmarks.get(f"eye_{side}")
        if e is None:
            continue
        tilt = math.radians(EYE_TILT_DEG) * sx
        dx, dz = centres[:, 0] - e.x, centres[:, 2] - e.z
        u = (dx * math.cos(tilt) + dz * math.sin(tilt)) / EYE_OPEN_HALF_W
        ww = (-dx * math.sin(tilt) + dz * math.cos(tilt)) / EYE_OPEN_HALF_H
        d2 = u * u + ww * ww * (1.0 + 0.35 * np.abs(u))
        w *= ~((d2 < 1.12) & (centres[:, 1] < e.y + 0.035))
    if nose is not None:
        w *= np.linalg.norm(centres - np.array(nose[:]), axis=1) > 0.022
    rng = np.random.default_rng(seed)
    picks = rng.choice(nf, size=n_strands, p=w / w.sum())

    vco = np.array([v.co[:] for v in mesh.vertices])
    tail_root = Vector((0.06, 0.20, 0.08))
    bm_c = bmesh.new()
    bm_c.from_mesh(mesh)
    body_bvh = BVHTree.FromBMesh(bm_c)
    bm_c.free()
    pushed = 0
    strands = []
    for k, fi in enumerate(picks):
        vids = lv[loop_start[fi]:loop_start[fi] + loop_tot[fi]]
        bw = rng.dirichlet(np.ones(len(vids)))
        p = Vector((bw @ vco[vids]).tolist())
        n = Vector(normals[fi].tolist())
        z = p.z / FOX_HEIGHT
        if face_tail[fi] > 0.5:
            out_xy = Vector((p.x - tail_root.x, p.y - tail_root.y, 0.0))
            comb = (out_xy.normalized() if out_xy.length > 1e-4 else Vector((1, 0, 0))) + Vector((0, 0, -0.25))
            d, L, lift = _tangent_comb(n, comb.normalized(), lift=0.50), rng.uniform(0.050, 0.085), 0.5
        elif z > 0.93:  # ears
            d, L = _tangent_comb(n, Vector((0.0, 0.15, 1.0)), lift=0.40), rng.uniform(0.008, 0.015)
        elif z > 0.70:  # head
            ref = nose if nose is not None else Vector((0.0, -0.35, 0.85))
            v = p - ref
            dn = v.length
            comb = (v.normalized() + Vector((0.0, 0.30, -0.10))).normalized()
            d = _tangent_comb(n, comb, lift=0.34)
            L = rng.uniform(0.004, 0.008) if dn < 0.05 else (rng.uniform(0.022, 0.040) if abs(p.x) > 0.075 and z < 0.86 else rng.uniform(0.011, 0.020))
        elif z > 0.58:  # chest ruff / neck mane
            d, L = _tangent_comb(n, Vector((0.0, -0.35, -1.0)).normalized(), lift=0.46), rng.uniform(0.032, 0.058)
        elif p.y < -0.08 and z < 0.42:  # paws on the knees
            d, L = _tangent_comb(n, Vector((0.0, -0.55, -0.85)).normalized(), lift=0.24), rng.uniform(0.005, 0.009)
        else:
            d, L = _tangent_comb(n, Vector((0.0, 0.20, -1.0)).normalized(), lift=0.35), rng.uniform(0.014, 0.026)
        pts, rads = [], []
        curl = Vector((rng.normal(0, 1), rng.normal(0, 1), rng.normal(0, 1))) * 0.12
        for i in range(5):
            t = i / 4.0
            q = p + n * 0.0002 + d * (L * t) + Vector((0.0, 0.0, -L * 0.18 * t * t)) + curl * (L * t * t)
            # drape over armour/cloth instead of passing through it, roots included (A9: no fur inside the body)
            loc, nrm, _fi, _dd = body_bvh.find_nearest(q)
            if loc is not None and (q - loc).dot(nrm) < (0.0003 if i == 0 else 0.0012):
                q = loc + nrm * (0.0004 if i == 0 else 0.0015)   # stand-off covers the render-time wind sway
                pushed += 1
            pts.append(q)
            rads.append(0.00021 * (1.0 - t) + 0.00003 * t)
        strands.append((pts, rads))

    mat = _make_huang_fur_material("Mat_WhiteFoxFur_Huang", root_rgb=(0.80, 0.78, 0.73), tip_rgb=(0.90, 0.895, 0.885),
                                   roughness=0.36, radial_roughness=0.46, coat=0.16)
    fur_obj = _build_curves_object("Fox_Fur_Main", strands, col, mat, fox_obj.location, add_wind_gn=True)
    fur_obj["qa_hero"] = True

    # Whiskers: translucent vibrissae from the muzzle pads
    wh = []
    if nose is not None:
        for sx in (1.0, -1.0):
            for j in range(9):
                base = nose + Vector((sx * (0.020 + 0.003 * (j % 3)), 0.022 + 0.004 * (j // 3), -0.006 - 0.004 * (j % 3)))
                hit_w = body_bvh.find_nearest(base)[0]   # root exactly on the muzzle pad surface
                if hit_w is not None:
                    base = hit_w + (hit_w - nose).normalized() * 0.0006
                dirv = Vector((sx * 0.92, -0.18 + 0.06 * (j % 3), -0.10 + 0.07 * (j // 3))).normalized()
                L = 0.055 + 0.012 * ((j * 7) % 5) / 4.0
                pts = [base + dirv * (L * t) + Vector((0, 0, -0.010 * t * t)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
                wh.append((pts, [0.00055, 0.00042, 0.00030, 0.00018, 0.00008]))
    out = {"fur_main": fur_obj}
    if wh:
        out["whiskers"] = _build_curves_object("Fox_Whiskers", wh, col, mat, fox_obj.location, add_wind_gn=False)
    print(f"[FoxV9] fur strands {len(strands)}, whiskers {len(wh)}, strand points draped over body {pushed}")
    return out


def carve_eye_sockets(mesh: bpy.types.Mesh, eye_pts: dict[str, Vector], depth: float = 0.016) -> int:
    """Push the head surface back inside the concept's almond eye openings (watertight: vertices move, none deleted).

    Stores per-vertex `socket_carve` (metres pushed back) and `socket_h` (lid coordinate, -1 bottom .. +1 top) so the
    motion field can close the lids (blink) by un-carving the socket top-down."""
    moved = 0
    carve = [0.0] * len(mesh.vertices)
    lid_h = [0.0] * len(mesh.vertices)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        e = eye_pts.get(f"eye_{side}")
        if e is None:
            continue
        tilt = math.radians(EYE_TILT_DEG) * sx
        for v in mesh.vertices:
            dx, dz = v.co.x - e.x, v.co.z - e.z
            if v.co.y > e.y + 0.025 or abs(dx) > 0.04 or abs(dz) > 0.04:
                continue
            u = (dx * math.cos(tilt) + dz * math.sin(tilt)) / EYE_OPEN_HALF_W
            w = (-dx * math.sin(tilt) + dz * math.cos(tilt)) / EYE_OPEN_HALF_H
            inner = max(0.0, -u * sx)
            w += 0.18 * inner * inner          # pointed inner tear corner
            d2 = u * u + w * w * (1.0 + 0.35 * abs(u))
            if d2 < 1.0:
                dy = depth * math.sqrt(1.0 - d2)
                v.co.y += dy
                carve[v.index] = dy
                lid_h[v.index] = max(-1.0, min(1.0, w))
                moved += 1
    for name, vals in (("socket_carve", carve), ("socket_h", lid_h)):
        a = mesh.attributes.get(name) or mesh.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)
    mesh.update()
    return moved


def build_fox_v9(col, fox_origin: Vector) -> dict:
    """Full v9 hero: body + face + fur. Returns parts dict compatible with build_scene."""
    parts = build_fox_v9_body(col, fox_origin)
    mesh = parts["fox_body"].data
    reg = _registration(parts["co"])
    eye_pts = {}
    for key in ("eye_L", "eye_R", "nose"):
        px, py = FRONT_LANDMARKS_PX[key]
        hit = front_pixel_to_surface(mesh, reg, px, py)
        if hit is not None:
            eye_pts[key] = hit
    print(f"[FoxV9] image landmarks on surface: { {k: tuple(round(c, 3) for c in v) for k, v in eye_pts.items()} }")
    print(f"[FoxV9] carved almond eye sockets: {carve_eye_sockets(mesh, eye_pts)} verts moved")
    parts["landmarks"] = eye_pts
    parts.update(build_v9_face(col, parts["fox_body"], eye_pts))
    parts.update(grow_v9_fur(parts["fox_body"], parts["masks"], eye_pts, col))
    return parts


def adopt_props_for_v9(fox_obj: bpy.types.Object, fox_origin: Vector) -> None:
    """Keep the kabuto, katana and enza mat; drop the procedural body armour (v9 armour is part of the body) and
    re-seat the resting spring petal (incl. its blow-away flight keys) onto the v9 left sode."""
    for name in ("Armor_DoMaru_Lacquer", "Armor_Odoshi_Lacing", "Armor_Brass_Mon_Fittings", "Armor_Vermilion_Silk"):
        o = bpy.data.objects.get(name)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    petal = bpy.data.objects.get("Fox_Shoulder_Petal")
    if petal is None:
        return
    bm = bmesh.new()
    bm.from_mesh(fox_obj.data)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    hit = bvh.ray_cast(Vector((0.20, 0.0, 1.5)), Vector((0.0, 0.0, -1.0)), 3.0)
    if hit[0] is None:
        return
    bpy.context.scene.frame_set(1)
    delta = (fox_origin + hit[0] + Vector((0.0, 0.0, 0.004))) - petal.matrix_world.translation
    from bpy_extras import anim_utils
    ad = petal.animation_data
    if ad and ad.action:
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        for fc in cb.fcurves:
            if fc.data_path == "location":
                dv = delta[fc.array_index]
                for kp in fc.keyframe_points:
                    kp.co[1] += dv
                    kp.handle_left[1] += dv
                    kp.handle_right[1] += dv
                fc.update()
    petal.location = petal.location + delta


def retarget_qa_cameras(parts: dict, fox_origin: Vector) -> None:
    """Aim the Gate 3 face / eye / armour macro cameras at the v9 landmarks (same lens & relative camera offsets)."""
    lm = parts.get("landmarks", {})
    body = parts["fox_body"]

    def _aim(cam_name: str, target: Vector, offset: Vector) -> None:
        cam = bpy.data.objects.get(cam_name)
        if cam is None:
            return
        cam.location = target + offset
        d = target - cam.location
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.dof.focus_distance = d.length

    if "eye_L" in lm:
        eye_w = fox_origin + lm["eye_L"]
        _aim("qa_eye_macro", eye_w, Vector((0.079, -0.384, 0.013)))
    if "eye_L" in lm and "eye_R" in lm:
        face_t = fox_origin + (lm["eye_L"] + lm["eye_R"]) * 0.5 + Vector((0.0, 0.0, -0.025))
        _aim("qa_face_closeup", face_t, Vector((0.46, -1.66, 0.03)))
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    hit = bvh.ray_cast(Vector((0.0, -2.0, 0.60 * FOX_HEIGHT)), Vector((0.0, 1.0, 0.0)), 4.0)
    if hit[0] is not None:
        _aim("qa_armor_macro", fox_origin + hit[0], Vector((0.36, -0.975, 0.02)))

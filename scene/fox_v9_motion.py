#!/usr/bin/env python3
"""Hero Fox v9 performance: breathing, blinks, ear flicks, tail-tip twitches and slow head turns.

The v9 body is one generated, remeshed mesh (no skeleton), so the performance is a single frame-pure Geometry Nodes
deformation field evaluated in a shared "fox space" (`Fox_Motion_Space` empty at the fox origin). The SAME node
group is the first modifier on every part that must move together — body, fur, whiskers, eyes and corneas — and
every weight is computed from the rest position, so the groom, eyes and skin stay locked to each other (no sliding,
no new interpenetration). All channels are loop-periodic over the 3,456-frame film (key at 1 == key at 3,457;
procedural periods divide 3,456), and every channel is neutral on the QA hold frames (288, 1152, 2016, 2880).

Channels
  * Breathing: 4.5 s cycle (32 per loop). Chest/flank expansion (front-weighted) + 1.6 mm shoulder/head rise.
  * Head: keyed yaw/pitch/roll performance (watches petals, bows in the rain, snaps toward the katana at the iai
    trigger) + tiny idle drift; rotation about a cervical pivot with a smooth neck-twist band that leaves the
    shoulders (and the resting spring petal) untouched.
  * Ears: quick asymmetric flicks (splay + fold back) about each ear base; both ears pin back at the iai trigger.
  * Blinks: the carved almond sockets are "un-carved" top-down (upper lid descends) with a slight lid bulge over
    the cornea; the shader shades the closing lid as fur skin via the `blink_lid` attribute.
  * Tail: the curled tail tip lifts / slides along its own curl (never sideways into the katana or hakama).
"""

from __future__ import annotations

import math
import random

import numpy as np

import bpy
from mathutils import Vector

from scene.config import TOTAL_FRAMES

LOOP_END = TOTAL_FRAMES + 1                    # frame 3,457 == frame 1 of the next loop
HOLD_FRAMES = (288, 1152, 2016, 2880)          # QA season-hold frames: neutral pose required
BREATH_PERIOD = 108                            # 4.5 s at 24 fps (32 cycles per loop)

# Head performance keys: (frame, yaw_deg [+ = toward the fox's left / katana], pitch_deg [+ = look up], roll_deg)
HEAD_KEYS = [
    (1, 0.0, 0.0, 0.0), (70, 0.0, 0.0, 0.0), (130, -8.0, -3.0, -1.0), (200, -7.0, -2.5, -1.0), (252, 0.0, 0.0, 0.0),
    (288, 0.0, 0.0, 0.0), (330, 0.0, 0.0, 0.0), (420, 4.0, 3.0, 0.5), (500, 2.0, 1.5, 0.0), (560, 0.0, 1.0, 0.0),
    # hanafubuki: the fox lifts its gaze into the petal storm and follows it
    (610, -6.0, 5.0, -1.0), (700, 8.0, 6.0, 1.0), (790, 4.0, 3.0, 0.5), (864, 0.0, 0.5, 0.0),
    (960, -5.0, 0.5, -0.5), (1050, -2.0, 0.0, 0.0), (1110, 0.0, 0.0, 0.0), (1152, 0.0, 0.0, 0.0),
    # summer shower: a slight bow of the head in the rain, then watching the dusk fireflies
    (1190, 0.0, 0.0, 0.0), (1225, 0.0, -4.0, 0.0), (1265, 0.0, -4.0, 0.0), (1320, 1.0, 0.0, 0.0),
    (1380, 6.0, 3.0, 0.6), (1440, 1.0, 1.0, 0.0),
    (1500, -4.0, 2.0, -0.4), (1600, 5.0, 0.0, 0.5), (1700, 0.0, 0.0, 0.0),
    (1800, 7.0, -2.0, 0.6), (1900, 2.0, -0.5, 0.0), (1975, 0.0, 0.0, 0.0), (2016, 0.0, 0.0, 0.0),
    (2060, 0.0, 0.0, 0.0), (2120, -6.0, 3.0, -0.8), (2210, -2.0, 0.5, 0.0), (2290, 0.0, -1.5, 0.0),
    # iai trigger: gather (2300), snap toward the katana as the blade leaves the koiguchi, hold, release
    (2300, 0.0, -2.0, 0.0), (2312, 10.0, -7.0, 1.5), (2345, 10.0, -7.0, 1.5), (2392, 4.0, -1.0, 0.5),
    (2460, 0.0, 3.0, 0.0), (2560, 0.0, 0.5, 0.0),
    # winter: near-still (breath plume stays on the muzzle)
    (2620, 0.0, 0.0, 0.0), (2700, 0.0, -3.0, 0.0), (2800, 0.0, -1.0, 0.0), (2850, 0.0, 0.0, 0.0),
    (2880, 0.0, 0.0, 0.0), (2920, 0.0, 0.0, 0.0), (3000, -3.0, 2.0, -0.3), (3100, 0.0, 0.5, 0.0),
    # thaw: lifts its head to the returning spring, settles back to the loop pose
    (3250, 5.0, 4.0, 0.6), (3380, 0.0, 0.5, 0.0), (LOOP_END, 0.0, 0.0, 0.0),
]

# Ear flicks: (frame, side 'L'/'R'/'B', splay_deg, back_deg, double)
EAR_FLICKS = [
    (95, "L", 7, 4, False), (410, "R", 6, 5, False), (470, "L", 7, 4, True), (700, "R", 8, 3, False),
    (1010, "L", 6, 5, False), (1330, "R", 7, 4, True), (1395, "L", 6, 3, False), (1620, "B", 5, 4, False),
    (1850, "R", 7, 4, False), (2150, "L", 6, 5, True), (2470, "R", 7, 4, False), (2690, "L", 5, 4, False),
    (3010, "R", 6, 4, False), (3290, "L", 7, 5, True), (3400, "R", 6, 4, False),
]
EAR_PIN_IAI = (2300, 2312, 2345, 2392)          # both ears fold back at the iai trigger
TAIL_TWITCHES = [230, 640, 1000, 1400, 1760, 2240, 2318, 2620, 3060, 3330]


def _near_hold(f: float, margin: int) -> bool:
    return any(abs(f - h) <= margin for h in HOLD_FRAMES)


def blink_frames(seed: int = 4207) -> list[int]:
    rng = random.Random(seed)
    out, f = [], 40
    while f < TOTAL_FRAMES - 30:
        if not _near_hold(f, 16) and not (2296 <= f <= 2400):
            out.append(f)
            if rng.random() < 0.18 and not _near_hold(f + 10, 16):
                out.append(f + 10)                 # occasional double blink
        f += rng.randint(72, 150)
    return out


# ----------------------------------------------------------------------------------------------------------------
# Small node-building helper
# ----------------------------------------------------------------------------------------------------------------
class _G:
    def __init__(self, ng: bpy.types.NodeTree):
        self.ng, self.n, self.l = ng, ng.nodes, ng.links

    def _in(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = float(v)
        elif isinstance(v, (tuple, list, Vector)):
            sock.default_value = tuple(v)
        else:
            self.l.new(v, sock)

    def math(self, op, a, b=None):
        nd = self.n.new("ShaderNodeMath")
        nd.operation = op
        self._in(nd.inputs[0], a)
        if b is not None:
            self._in(nd.inputs[1], b)
        return nd.outputs[0]

    def mul(self, *xs):
        acc = xs[0]
        for x in xs[1:]:
            acc = self.math("MULTIPLY", acc, x)
        return acc

    def add(self, a, b):
        return self.math("ADD", a, b)

    def vadd(self, a, b):
        nd = self.n.new("ShaderNodeVectorMath")
        nd.operation = "ADD"
        self._in(nd.inputs[0], a)
        self._in(nd.inputs[1], b)
        return nd.outputs[0]

    def vscale(self, v, s):
        nd = self.n.new("ShaderNodeVectorMath")
        nd.operation = "SCALE"
        self._in(nd.inputs[0], v)
        self._in(nd.inputs["Scale"], s)
        return nd.outputs[0]

    def smooth(self, x, lo, hi):
        nd = self.n.new("ShaderNodeMapRange")
        nd.data_type = "FLOAT"
        nd.interpolation_type = "SMOOTHSTEP"
        nd.clamp = True
        self._in(nd.inputs[0], x)
        self._in(nd.inputs[1], lo)
        self._in(nd.inputs[2], hi)
        nd.inputs[3].default_value = 0.0
        nd.inputs[4].default_value = 1.0
        return nd.outputs[0]

    def sep(self, v):
        nd = self.n.new("ShaderNodeSeparateXYZ")
        self._in(nd.inputs[0], v)
        return nd.outputs["X"], nd.outputs["Y"], nd.outputs["Z"]

    def comb(self, x=0.0, y=0.0, z=0.0):
        nd = self.n.new("ShaderNodeCombineXYZ")
        self._in(nd.inputs["X"], x)
        self._in(nd.inputs["Y"], y)
        self._in(nd.inputs["Z"], z)
        return nd.outputs[0]

    def rotate(self, v, center, axis: str, angle):
        nd = self.n.new("ShaderNodeVectorRotate")
        nd.rotation_type = f"{axis}_AXIS"
        self._in(nd.inputs["Vector"], v)
        self._in(nd.inputs["Center"], center)
        self._in(nd.inputs["Angle"], angle)
        return nd.outputs[0]

    def keyed(self, name: str, keys: list[tuple[float, float]], interp: str = "BEZIER"):
        nd = self.n.new("ShaderNodeValue")
        nd.name = nd.label = name
        sock = nd.outputs[0]
        for f, v in sorted(keys):
            sock.default_value = float(v)
            sock.keyframe_insert("default_value", frame=f)
        return sock

    def attr(self, name: str):
        nd = self.n.new("GeometryNodeInputNamedAttribute")
        nd.data_type = "FLOAT"
        nd.inputs["Name"].default_value = name
        return nd.outputs["Attribute"]


def _set_key_interp(ng: bpy.types.NodeTree, interp_by_name: dict[str, str]) -> None:
    ad = ng.animation_data
    if not ad or not ad.action:
        return
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    for fc in cb.fcurves:
        for name, interp in interp_by_name.items():
            if f'nodes["{name}"]' in fc.data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp
                    if interp == "BEZIER":
                        kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
                fc.extrapolation = "CONSTANT"
                fc.update()


def _pulse_keys(events: list[tuple[int, float]], shape: list[tuple[int, float]]) -> list[tuple[float, float]]:
    """Sum non-overlapping pulses: shape = [(dt, fraction_of_amplitude)], starting/ending at 0."""
    keys = {1: 0.0, LOOP_END: 0.0}
    for f0, amp in events:
        for dt, frac in shape:
            keys[f0 + dt] = amp * frac
    return sorted(keys.items())


def build_motion_node_group(space_obj: bpy.types.Object) -> bpy.types.NodeTree:
    ng = bpy.data.node_groups.new("GN_FoxV9_Motion", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    g = _G(ng)
    n_in = g.n.new("NodeGroupInput")
    n_out = g.n.new("NodeGroupOutput")

    # --- object space <-> shared fox space -------------------------------------------------------------------
    self_o = g.n.new("GeometryNodeSelfObject")
    info_self = g.n.new("GeometryNodeObjectInfo")
    info_self.transform_space = "ORIGINAL"
    g.l.new(self_o.outputs[0], info_self.inputs["Object"])
    info_ref = g.n.new("GeometryNodeObjectInfo")
    info_ref.transform_space = "ORIGINAL"
    info_ref.inputs["Object"].default_value = space_obj
    inv_ref = g.n.new("FunctionNodeInvertMatrix")
    g.l.new(info_ref.outputs["Transform"], inv_ref.inputs["Matrix"])
    to_fox = g.n.new("FunctionNodeMatrixMultiply")
    g.l.new(inv_ref.outputs["Matrix"], to_fox.inputs[0])
    g.l.new(info_self.outputs["Transform"], to_fox.inputs[1])
    from_fox = g.n.new("FunctionNodeInvertMatrix")
    g.l.new(to_fox.outputs[0], from_fox.inputs["Matrix"])

    pos = g.n.new("GeometryNodeInputPosition")
    tp = g.n.new("FunctionNodeTransformPoint")
    g.l.new(pos.outputs[0], tp.inputs["Vector"])
    g.l.new(to_fox.outputs[0], tp.inputs["Transform"])
    p = tp.outputs[0]
    x, y, z = g.sep(p)

    st = g.n.new("GeometryNodeInputSceneTime")
    frame = st.outputs["Frame"]
    tau = 2.0 * math.pi
    deg = math.pi / 180.0

    # --- ears (rest frame) ---------------------------------------------------------------------------------------
    ear_l_splay = g.keyed("EarL_Splay", _ear_keys("L", 0))
    ear_l_back = g.keyed("EarL_Back", _ear_keys("L", 1))
    ear_r_splay = g.keyed("EarR_Splay", _ear_keys("R", 0))
    ear_r_back = g.keyed("EarR_Back", _ear_keys("R", 1))
    q = p
    for sx, splay, back in ((1.0, ear_l_splay, ear_l_back), (-1.0, ear_r_splay, ear_r_back)):
        w_e = g.mul(g.smooth(z, 1.052, 1.088), g.smooth(g.mul(x, sx), 0.052, 0.082))
        pivot = (sx * 0.112, -0.078, 1.058)
        q = g.rotate(q, pivot, "Y", g.mul(splay, w_e, sx * deg))
        q = g.rotate(q, pivot, "X", g.mul(back, w_e, -deg))

    # --- blink: un-carve the almond socket, top-down (body only: attributes absent elsewhere -> 0) -------------
    blink = g.keyed("Blink", _blink_keys())
    carve = g.attr("socket_carve")
    h = g.attr("socket_h")
    thr = g.add(g.mul(g.math("SUBTRACT", 1.0, h), 0.35), 0.15)
    phi = g.n.new("ShaderNodeMapRange")
    phi.data_type = "FLOAT"
    phi.interpolation_type = "SMOOTHSTEP"
    phi.clamp = True
    g._in(phi.inputs[0], blink)
    g._in(phi.inputs[1], g.math("SUBTRACT", thr, 0.15))
    g._in(phi.inputs[2], g.add(thr, 0.15))
    lid = g.mul(phi.outputs[0], g.smooth(carve, 0.0, 0.0015))
    q = g.vadd(q, g.comb(y=g.mul(carve, lid, -1.15)))   # carve back out + ~2.4 mm lid bulge over the cornea
    # the globe retracts ~6 mm while the lids close (as in real carnivores), so the cornea never pokes through
    q = g.vadd(q, g.comb(y=g.mul(blink, g.attr("eye_retract"), 0.006)))
    seam = g.smooth(g.mul(h, -1.0), 0.15, 0.55)                       # dark lid margin where the lids meet
    lid_dark = g.mul(lid, seam)
    lid_white = g.mul(lid, g.math("SUBTRACT", 1.0, seam))

    # --- head (rotation about the cervical pivot; neck twist band spares the shoulders) ----------------------------
    yaw_k = g.keyed("Head_Yaw", [(f, yw) for f, yw, _, _ in HEAD_KEYS])
    pitch_k = g.keyed("Head_Pitch", [(f, pt) for f, _, pt, _ in HEAD_KEYS])
    roll_k = g.keyed("Head_Roll", [(f, rl) for f, _, _, rl in HEAD_KEYS])
    # idle drift: periods divide 288 frames, so it is exactly zero on every QA hold frame and loop-periodic
    yaw_idle = g.add(g.mul(g.math("SINE", g.mul(frame, tau / 288.0)), 0.8),
                     g.mul(g.math("SINE", g.mul(frame, tau / 96.0)), 0.3))
    pitch_idle = g.mul(g.math("SINE", g.mul(frame, tau / 144.0)), 0.45)
    yaw = g.add(yaw_k, yaw_idle)
    pitch = g.add(pitch_k, pitch_idle)
    ax = g.math("ABSOLUTE", x)
    shoulder = g.mul(g.smooth(ax, 0.15, 0.20), g.math("SUBTRACT", 1.0, g.smooth(z, 0.79, 0.83)))
    w_h = g.mul(g.smooth(z, 0.725, 0.785), g.math("SUBTRACT", 1.0, shoulder))
    q = g.rotate(q, (0.0, 0.03, 0.775), "X", g.mul(pitch, w_h, -deg))
    q = g.rotate(q, (0.0, 0.03, 0.775), "Y", g.mul(roll_k, w_h, deg))
    q = g.rotate(q, (0.0, 0.0, 0.0), "Z", g.mul(yaw, w_h, deg))

    # --- tail tip: lift + slide along its own curl ---------------------------------------------------------------
    ty = g.math("SUBTRACT", y, 0.02)
    theta = g.math("ARCTAN2", ty, x)                                  # radians
    s_t = g.mul(g.math("SUBTRACT", math.radians(75.0), theta), 1.0 / math.radians(135.0))
    r_t = g.n.new("ShaderNodeVectorMath")
    r_t.operation = "LENGTH"
    g._in(r_t.inputs[0], g.comb(x=x, y=ty))
    r_len = r_t.outputs["Value"]
    w_tail = g.mul(g.smooth(s_t, 0.55, 1.0), g.smooth(r_len, 0.265, 0.30), g.smooth(x, 0.10, 0.16),
                   g.math("SUBTRACT", 1.0, g.smooth(z, 0.30, 0.34)))
    w_tail2 = g.mul(w_tail, w_tail)
    t_lift = g.keyed("Tail_Lift", _pulse_keys([(f, 0.010) for f in TAIL_TWITCHES],
                                              [(-1, 0.0), (5, 1.0), (10, 0.4), (16, 0.0)]))
    t_slide = g.keyed("Tail_Slide", _pulse_keys([(f, 0.008) for f in TAIL_TWITCHES],
                                                [(-1, 0.0), (4, 1.0), (12, -0.35), (20, 0.0)]))
    sway = g.add(t_slide, g.mul(g.math("SINE", g.mul(frame, tau / 144.0)), 0.0035))
    inv_r = g.math("DIVIDE", 1.0, g.math("MAXIMUM", r_len, 0.05))
    # tangent of the curl (clockwise seen from above = from the root behind toward the tip at the front-left)
    tang = g.comb(x=g.mul(ty, inv_r), y=g.mul(x, inv_r, -1.0))
    tail_off = g.vadd(g.vscale(tang, g.mul(sway, w_tail2)), g.comb(z=g.mul(t_lift, w_tail2)))

    # --- breathing -------------------------------------------------------------------------------------------------
    sb = g.math("SINE", g.mul(frame, math.pi / BREATH_PERIOD))
    b = g.mul(sb, sb)
    w_t = g.mul(g.smooth(z, 0.42, 0.55), g.math("SUBTRACT", 1.0, g.smooth(z, 0.70, 0.78)))
    front = g.add(1.0, g.mul(g.smooth(g.mul(ty, -1.0), 0.0, 0.15), 0.6))
    k_exp = g.mul(b, w_t, front, 0.010)
    breath_off = g.vadd(g.comb(x=g.mul(x, k_exp), y=g.mul(ty, k_exp)),
                        g.comb(z=g.mul(b, g.smooth(z, 0.48, 0.74), 0.0016)))

    q = g.vadd(q, g.vadd(tail_off, breath_off))

    back_tp = g.n.new("FunctionNodeTransformPoint")
    g._in(back_tp.inputs["Vector"], q)
    g.l.new(from_fox.outputs["Matrix"], back_tp.inputs["Transform"])

    geo = n_in.outputs[0]
    for name, dtype, val in (("blink_lid", "FLOAT", lid_white), ("lid_dark", "FLOAT", lid_dark),
                             ("rest_position", "FLOAT_VECTOR", pos.outputs[0])):
        store = g.n.new("GeometryNodeStoreNamedAttribute")
        store.data_type = dtype
        store.domain = "POINT"
        store.inputs["Name"].default_value = name
        g.l.new(geo, store.inputs["Geometry"])
        g._in(store.inputs["Value"], val)
        geo = store.outputs["Geometry"]
    setp = g.n.new("GeometryNodeSetPosition")
    g.l.new(geo, setp.inputs["Geometry"])
    g.l.new(back_tp.outputs[0], setp.inputs["Position"])
    g.l.new(setp.outputs["Geometry"], n_out.inputs[0])

    _set_key_interp(ng, {"Blink": "BEZIER", "EarL_Splay": "BEZIER", "EarL_Back": "BEZIER", "EarR_Splay": "BEZIER",
                         "EarR_Back": "BEZIER", "Head_Yaw": "BEZIER", "Head_Pitch": "BEZIER", "Head_Roll": "BEZIER",
                         "Tail_Lift": "BEZIER", "Tail_Slide": "BEZIER"})
    return ng


def _ear_keys(side: str, channel: int) -> list[tuple[float, float]]:
    events = []
    for f, s, splay, back, double in EAR_FLICKS:
        if s not in (side, "B"):
            continue
        amp = splay if channel == 0 else back
        events.append((f, amp))
        if double:
            events.append((f + 11, amp * 0.8))
    keys = dict(_pulse_keys(events, [(-1, 0.0), (2, 1.0), (4, 0.7), (9, 0.0)]))
    a, b_, c, d = EAR_PIN_IAI
    pin = -3.0 if channel == 0 else 12.0
    keys.update({a: 0.0, b_: pin, c: pin, d: 0.0})
    return sorted(keys.items())


def _blink_keys() -> list[tuple[float, float]]:
    keys = {1: 0.0, LOOP_END: 0.0}
    for f in blink_frames():
        keys.update({f - 1: 0.0, f + 1: 1.0, f + 2: 0.8, f + 3: 0.4, f + 5: 0.0})
    return sorted(keys.items())


def _shade_closing_lids() -> None:
    """Closing lids read as white-furred skin (not the painted concept eye under them)."""
    mat = bpy.data.materials.get("Mat_FoxV9_Body")
    if mat is None:
        return
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    link = next((lk for lk in nt.links if lk.to_socket == bsdf.inputs["Base Color"]), None)
    if link is None:
        return
    src = link.from_socket
    nt.links.remove(link)
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_type = "GEOMETRY"
    attr.attribute_name = "blink_lid"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    mix.clamp_factor = True
    nt.links.new(attr.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(src, mix.inputs["A"])
    mix.inputs["B"].default_value = (0.40, 0.385, 0.37, 1.0)
    attr_d = nt.nodes.new("ShaderNodeAttribute")
    attr_d.attribute_type = "GEOMETRY"
    attr_d.attribute_name = "lid_dark"
    mix_d = nt.nodes.new("ShaderNodeMix")
    mix_d.data_type = "RGBA"
    mix_d.blend_type = "MIX"
    mix_d.clamp_factor = True
    nt.links.new(attr_d.outputs["Fac"], mix_d.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], mix_d.inputs["A"])
    mix_d.inputs["B"].default_value = (0.035, 0.03, 0.03, 1.0)
    nt.links.new(mix_d.outputs["Result"], bsdf.inputs["Base Color"])


def _pin_textures_to_rest(objs: list[bpy.types.Object]) -> list[str]:
    """Procedural textures on deformed parts read the pre-deformation `rest_position` (stored by the motion field)
    instead of Object / Generated coordinates, so patterns never swim over a moving surface."""
    names = {o.name for o in objs}
    users: dict[str, set[str]] = {}
    for ob in bpy.data.objects:
        for slot in getattr(ob, "material_slots", []):
            if slot.material is not None:
                users.setdefault(slot.material.name, set()).add(ob.name)
    done = []
    for ob in objs:
        if ob.type == "MESH":
            co = np.empty(len(ob.data.vertices) * 3)
            ob.data.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            lo, size = co.min(0), np.maximum(co.max(0) - co.min(0), 1e-6)
        else:
            lo, size = np.zeros(3), np.ones(3)
        for slot in ob.material_slots:
            mat = slot.material
            if mat is None or mat.name in done or not mat.use_nodes or not users.get(mat.name, set()) <= names:
                continue
            nt = mat.node_tree
            attr = nt.nodes.new("ShaderNodeAttribute")
            attr.attribute_type = "GEOMETRY"
            attr.attribute_name = "rest_position"
            gen = nt.nodes.new("ShaderNodeMapping")         # rest position -> Generated (0..1 texture space)
            gen.vector_type = "POINT"
            gen.inputs["Scale"].default_value = tuple(1.0 / size)
            gen.inputs["Location"].default_value = tuple(-lo / size)
            nt.links.new(attr.outputs["Vector"], gen.inputs["Vector"])
            changed = 0
            for lk in list(nt.links):
                if lk.from_node.type == "TEX_COORD" and lk.from_socket.name in ("Object", "Generated"):
                    src = attr.outputs["Vector"] if lk.from_socket.name == "Object" else gen.outputs["Vector"]
                    to = lk.to_socket
                    nt.links.remove(lk)
                    nt.links.new(src, to)
                    changed += 1
            for nd in nt.nodes:                              # unlinked procedural vectors default to Generated
                if nd.type.startswith("TEX_") and nd.type not in ("TEX_IMAGE", "TEX_COORD", "TEX_ENVIRONMENT") \
                        and "Vector" in nd.inputs and not nd.inputs["Vector"].is_linked:
                    nt.links.new(gen.outputs["Vector"], nd.inputs["Vector"])
                    changed += 1
            if changed:
                done.append(mat.name)
    return done


def _animate_breath_plume(nose_local: Vector, fox_origin: Vector) -> None:
    """Re-seat the winter breath plume on the v9 nose and pulse it with every exhale (breath cycle above)."""
    obj = bpy.data.objects.get("FX_Winter_Breath")
    mat = bpy.data.materials.get("Mat_WinterBreath")
    if obj is None or mat is None:
        return
    nose = fox_origin + nose_local
    start = nose + Vector((0.0, -0.085, -0.012))
    end = nose + Vector((0.0, -0.190, 0.018))
    dens = next((nd for nd in mat.node_tree.nodes if nd.type == "VALUE"), None)
    if mat.node_tree.animation_data:
        mat.node_tree.animation_data_clear()
    obj.animation_data_clear()

    def env(f: float) -> float:                    # winter envelope (as before: 2550 -> 2620 ... 3140 -> 3220)
        if f <= 2550 or f >= 3220:
            return 0.0
        if f < 2620:
            return (f - 2550) / 70.0
        if f > 3140:
            return (3220 - f) / 80.0
        return 1.0

    obj.location, obj.scale = start, (0.55, 0.55, 0.55)
    obj.keyframe_insert("location", frame=1)
    obj.keyframe_insert("scale", frame=1)
    if dens is not None:
        dens.outputs[0].default_value = 0.0
        dens.outputs[0].keyframe_insert("default_value", frame=1)
    k = 0
    while True:
        e = k * BREATH_PERIOD + BREATH_PERIOD // 2       # exhale starts at the breath peak
        k += 1
        if e > 3230:
            break
        a = env(e + 20)
        if a <= 0.0:
            continue
        for f, loc, sc in ((e - 1, start, 0.55), (e + 52, end, 1.25), (e + 53, start, 0.55)):
            obj.location, obj.scale = loc, (sc, sc, sc)
            obj.keyframe_insert("location", frame=f)
            obj.keyframe_insert("scale", frame=f)
        if dens is not None:
            for f, d in ((e - 1, 0.0), (e + 12, 2.4 * a), (e + 30, 1.4 * a), (e + 52, 0.0)):
                dens.outputs[0].default_value = d
                dens.outputs[0].keyframe_insert("default_value", frame=f)
    obj.location, obj.scale = start, (0.55, 0.55, 0.55)
    obj.keyframe_insert("location", frame=LOOP_END)
    obj.keyframe_insert("scale", frame=LOOP_END)


def animate_fox_v9(parts: dict, fox_origin: Vector) -> dict:
    body = parts["fox_body"]
    space = bpy.data.objects.new("Fox_Motion_Space", None)
    space.location = fox_origin.copy()
    space.empty_display_size = 0.2
    for c in body.users_collection:
        c.objects.link(space)
    ng = build_motion_node_group(space)
    targets = [body] + [parts.get(k) for k in ("fur", "whiskers", "eye_L", "eye_R", "cornea_L", "cornea_R")]
    targets += [bpy.data.objects.get(n) for n in ("Fox_Fur_Main", "Fox_Whiskers")]
    done = []
    for ob in targets:
        if ob is None or ob.name in done:
            continue
        mod = ob.modifiers.new(name="FoxV9_Motion", type="NODES")
        mod.node_group = ng
        idx = ob.modifiers.find("FoxV9_Motion")
        if idx > 0:                                       # must run before the fur wind / other deformers
            ob.modifiers.move(idx, 0)
        done.append(ob.name)
    for ob in (parts.get("eye_L"), parts.get("eye_R"), parts.get("cornea_L"), parts.get("cornea_R")):
        if ob is not None and ob.type == "MESH":
            a = ob.data.attributes.get("eye_retract") or ob.data.attributes.new("eye_retract", "FLOAT", "POINT")
            a.data.foreach_set("value", [1.0] * len(ob.data.vertices))
    _shade_closing_lids()
    pinned = _pin_textures_to_rest([bpy.data.objects[n] for n in done])
    print(f"[FoxV9Motion] procedural textures pinned to rest_position: {pinned}")
    lm = parts.get("landmarks", {})
    if "nose" in lm:
        _animate_breath_plume(lm["nose"], fox_origin)
    blinks = blink_frames()
    print(f"[FoxV9Motion] motion field on {done}; {len(blinks)} blinks, {len(EAR_FLICKS)} ear flicks, "
          f"{len(TAIL_TWITCHES)} tail twitches, breath {BREATH_PERIOD} f")
    return {"motion_space": space, "motion_group": ng, "motion_targets": done, "blinks": blinks}

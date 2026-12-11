"""SeasonController empty and deterministic frame-pure timeline animation (Section 10).

Single source of truth for:
  - The 10 canonical A14 SeasonController properties (SeasonFrom, SeasonTo, FrontCenter,
    FrontRadius, FrontWidth, FrontNoise, SnowAmount, IceAmount, Wetness, WindStrength).
  - Visual channel evaluators & direct socket keyframers (`keyframe_season_value`) so all
    shaders, Geometry Nodes canopies, water ice/ripples, and effects evaluate identically
    under `--factory-startup` with zero Python driver security issues.
"""

import math
import bpy
from scene.config import TIMELINE_SEGMENTS, TOTAL_FRAMES


SEASON_PROFILES = {
    # season_id: (SnowAmount, IceAmount, Wetness, WindStrength)
    0: (0.00, 0.00, 0.12, 0.22),  # Spring
    1: (0.00, 0.00, 0.18, 0.30),  # Summer
    2: (0.00, 0.00, 0.25, 0.38),  # Autumn
    3: (0.88, 0.92, 0.08, 0.26),  # Winter
}

# Visual per-season target values: (blossom, leaf, autumn_tint, snow, ice, lantern)
SEASON_VISUALS = {
    0: (1.00, 0.00, 0.00, 0.00, 0.00, 0.00),  # Spring: full blossom, calm unlit lantern
    1: (0.00, 1.00, 0.00, 0.00, 0.00, 0.18),  # Summer: dense emerald leaves, soft dusk lantern
    2: (0.00, 0.90, 1.00, 0.00, 0.00, 0.00),  # Autumn: blazing crimson/orange leaves
    3: (0.00, 0.00, 1.00, 0.95, 0.92, 1.00),  # Winter: bare snow-lined branches, ice, lit lantern
}

# Trigger point (FrontCenter X, Y, Z) for each transition event
TRANSITION_CENTERS = {
    "trans_hanafubuki": (-2.05,  1.15, 1.5),  # Gust bursting from cherry trunk across island
    "trans_ink":        ( 2.35, -1.65, 0.0),  # Single crimson leaf hitting water near lantern
    "trans_iai":        ( 0.00, -0.30, 1.1),  # Fox katana/breath origin expanding outward
    "trans_thaw":       ( 0.00, -0.30, 0.5),  # Warm thaw point radiating outward from island heart
}


# Ring-front radius sweep (metres). The sweep starts at a NEGATIVE radius so that on the first transition frame
# every ring-masked shader/Geometry-Nodes element (widest soft edge: canopy +/-1.4 m plus +/-0.6 m per-instance
# stagger) is still fully outside the ring: front_active can switch on without a single-frame partial pop.
FRONT_RADIUS_START = -2.2
FRONT_RADIUS_END = 18.0


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


# Lantern flame emission schedule (frame, value), smoothstep-eased between keys and matched to the lantern point
# lights in scene/env_lantern.py: unlit in daylight, kindled at Summer dusk, out through Autumn, full in Winter.
LANTERN_SCHEDULE = [(1, 0.0), (1250, 0.0), (1360, 0.6), (1440, 0.6), (1729, 0.0), (2304, 0.0),
                    (2593, 1.0), (3168, 1.0), (3456, 0.0)]


def _lantern_emission(frame: int) -> float:
    f = ((frame - 1) % TOTAL_FRAMES) + 1
    for (f0, v0), (f1, v1) in zip(LANTERN_SCHEDULE[:-1], LANTERN_SCHEDULE[1:]):
        if f0 <= f <= f1:
            return v0 + (v1 - v0) * _smoothstep((f - f0) / max(1, f1 - f0))
    return LANTERN_SCHEDULE[-1][1]


def evaluate_season_state(frame: int) -> dict:
    """Pure function of frame number (1..TOTAL_FRAMES) returning all 10 canonical SeasonController properties."""
    f = ((frame - 1) % TOTAL_FRAMES) + 1
    seg_name, start_f, end_f, s_from, s_to = TIMELINE_SEGMENTS[0]
    for seg in TIMELINE_SEGMENTS:
        if seg[1] <= f <= seg[2]:
            seg_name, start_f, end_f, s_from, s_to = seg
            break

    if s_from == s_to:
        progress = 0.0
        front_radius = FRONT_RADIUS_START
        center = (0.0, 0.0, 0.0)
    else:
        raw_t = (f - start_f) / max(1, (end_f - start_f))
        progress = _smoothstep(raw_t)
        # Sweeps from just outside the trigger point across the 9 m island + surrounding shelf
        front_radius = FRONT_RADIUS_START + (FRONT_RADIUS_END - FRONT_RADIUS_START) * progress
        center = TRANSITION_CENTERS[seg_name]

    p0 = SEASON_PROFILES[s_from]
    p1 = SEASON_PROFILES[s_to]
    snow = p0[0] + (p1[0] - p0[0]) * progress
    ice = p0[1] + (p1[1] - p0[1]) * progress
    wetness = p0[2] + (p1[2] - p0[2]) * progress
    wind = p0[3] + (p1[3] - p0[3]) * progress

    phase = 2.0 * math.pi * (f - 1) / TOTAL_FRAMES
    wind += 0.05 * math.sin(16.0 * phase)
    if seg_name in ("trans_hanafubuki", "trans_iai"):
        wind += 0.45 * math.sin(math.pi * progress)

    return {
        "SeasonFrom": float(s_from),
        "SeasonTo": float(s_to),
        "FrontCenter": list(center),
        "FrontRadius": round(front_radius, 5),
        "FrontWidth": 1.35,
        "FrontNoise": 0.45,
        "SnowAmount": round(max(0.0, min(1.0, snow)), 5),
        "IceAmount": round(max(0.0, min(1.0, ice)), 5),
        "Wetness": round(max(0.0, min(1.0, wetness)), 5),
        "WindStrength": round(max(0.0, min(1.5, wind)), 5),
    }


def evaluate_visual_channels(frame: int) -> dict[str, float]:
    """Return all scalar visual channels for shaders & Geometry Nodes at a given frame.

    Includes BOTH global seasonal states AND ring-front transition parameters
    (`front_origin_x/y`, `front_radius`, `from_*` / `to_*`) so shaders and Geometry Nodes
    render true expanding ring-shaped season fronts during all 4 transitions!
    """
    st = evaluate_season_state(frame)
    s_from = int(round(st["SeasonFrom"]))
    s_to = int(round(st["SeasonTo"]))
    in_trans = (s_from != s_to)

    # Smooth global progress for fallback channels
    v_from = SEASON_VISUALS[s_from]
    v_to = SEASON_VISUALS[s_to]
    prog = (
        (st["FrontRadius"] - FRONT_RADIUS_START) / (FRONT_RADIUS_END - FRONT_RADIUS_START) if in_trans else 0.0
    )
    prog = max(0.0, min(1.0, prog))

    def lerp(i: int) -> float:
        return v_from[i] + (v_to[i] - v_from[i]) * prog

    return {
        # Global interpolated channels
        "blossom_amount": round(lerp(0), 5),
        "leaf_amount": round(lerp(1), 5),
        "leaf_autumn_tint": round(lerp(2), 5),
        "snow_coverage": round(lerp(3), 5),
        "ice_radius": round(lerp(4), 5),
        "lantern_emission": round(_lantern_emission(frame), 5),
        "wind_strength": st["WindStrength"],
        "wetness": st["Wetness"],
        # Explicit ring-front transition channels (inside ring = to_*, outside ring = from_*)
        "front_active": 1.0 if in_trans else 0.0,
        "front_origin_x": float(st["FrontCenter"][0]),
        "front_origin_y": float(st["FrontCenter"][1]),
        "front_radius": float(st["FrontRadius"]) if in_trans else FRONT_RADIUS_START,
        "from_blossom": float(v_from[0]),
        "to_blossom": float(v_to[0]),
        "from_leaf": float(v_from[1]),
        "to_leaf": float(v_to[1]),
        "from_autumn": float(v_from[2]),
        "to_autumn": float(v_to[2]),
        "from_snow": float(v_from[3]),
        "to_snow": float(v_to[3]),
        "from_ice": float(v_from[4]),
        "to_ice": float(v_to[4]),
    }


def _sample_keyframe_list() -> list[int]:
    key_frames = set([1, TOTAL_FRAMES])
    for _name, start_f, end_f, s_from, s_to in TIMELINE_SEGMENTS:
        key_frames.add(start_f)
        key_frames.add(end_f)
        if s_from != s_to:
            # Fine 12-frame sampling during transitions (0.5 s steps) + 1 frame before/after boundaries
            if start_f > 1:
                key_frames.add(start_f - 1)
            for kf in range(start_f, end_f + 1, 12):
                key_frames.add(kf)
        else:
            for kf in range(start_f, end_f + 1, 48):
                key_frames.add(kf)
    return sorted(key_frames)


_CACHED_FRAMES: list[int] | None = None
_CACHED_VISUALS: dict[int, dict[str, float]] | None = None


def keyframe_season_value(sock, channel_name: str) -> None:
    """Directly keyframe a ShaderNodeValue/input socket across the full 3,456-frame cycle.

    Guaranteed 100% deterministic and sandbox-safe under `--factory-startup` without `-y`.
    """
    global _CACHED_FRAMES, _CACHED_VISUALS
    if _CACHED_FRAMES is None:
        _CACHED_FRAMES = _sample_keyframe_list()
        _CACHED_VISUALS = {f: evaluate_visual_channels(f) for f in _CACHED_FRAMES}

    assert _CACHED_VISUALS is not None
    for f in _CACHED_FRAMES:
        sock.default_value = _CACHED_VISUALS[f][channel_name]
        sock.keyframe_insert("default_value", frame=f)


def create_season_controller(collection: bpy.types.Collection) -> bpy.types.Object:
    """Create and keyframe the single SeasonController empty across the full 144 s loop."""
    ctrl = bpy.data.objects.new("SeasonController", None)
    ctrl.empty_display_type = "SPHERE"
    ctrl.empty_display_size = 0.5
    ctrl.location = (0.0, 0.0, 0.0)
    collection.objects.link(ctrl)

    init = evaluate_season_state(1)
    for key, val in init.items():
        ctrl[key] = val

    ctrl["TransitionDurationsSec"] = [
        round((end_f - start_f + 1) / 24.0, 3)
        for _name, start_f, end_f, s_from, s_to in TIMELINE_SEGMENTS
        if s_from != s_to
    ]
    ctrl["TotalFrames"] = TOTAL_FRAMES

    for frame in _sample_keyframe_list():
        state = evaluate_season_state(frame)
        for key, val in state.items():
            ctrl[key] = val
            ctrl.keyframe_insert(data_path=f'["{key}"]', frame=frame)

    return ctrl

"""SeasonController empty and deterministic frame-pure timeline animation (Section 10)."""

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

# Trigger point (FrontCenter X, Y, Z) for each transition event
TRANSITION_CENTERS = {
    "trans_hanafubuki": (-3.5, -2.0, 1.5),  # Wind gust entering across island
    "trans_ink":        (-1.0,  1.2, 6.2),  # Crown of the cherry tree
    "trans_iai":        ( 0.0, -0.3, 1.1),  # Fox katana sheath / breath origin
    "trans_thaw":       ( 2.8, -2.2, 0.0),  # Meltwater drop hitting ice near shore
}


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def evaluate_season_state(frame: int) -> dict:
    """Pure function of frame number (1..TOTAL_FRAMES) returning all SeasonController properties."""
    f = ((frame - 1) % TOTAL_FRAMES) + 1
    seg_name, start_f, end_f, s_from, s_to = TIMELINE_SEGMENTS[0]
    for seg in TIMELINE_SEGMENTS:
        if seg[1] <= f <= seg[2]:
            seg_name, start_f, end_f, s_from, s_to = seg
            break

    if s_from == s_to:
        progress = 0.0
        front_radius = 0.0
        center = (0.0, 0.0, 0.0)
    else:
        raw_t = (f - start_f) / max(1, (end_f - start_f))
        progress = _smoothstep(raw_t)
        front_radius = 18.0 * progress  # Sweeps across 9 m island + surrounding shelf
        center = TRANSITION_CENTERS[seg_name]

    p0 = SEASON_PROFILES[s_from]
    p1 = SEASON_PROFILES[s_to]
    snow = p0[0] + (p1[0] - p0[0]) * progress
    ice = p0[1] + (p1[1] - p0[1]) * progress
    wetness = p0[2] + (p1[2] - p0[2]) * progress
    wind = p0[3] + (p1[3] - p0[3]) * progress

    # Periodic subtle wind pulse that matches exactly across frame TOTAL_FRAMES -> frame 1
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

    # Store transition timing metadata for A14 automated verification
    ctrl["TransitionDurationsSec"] = [
        round((end_f - start_f + 1) / 24.0, 3)
        for name, start_f, end_f, s_from, s_to in TIMELINE_SEGMENTS
        if s_from != s_to
    ]
    ctrl["TotalFrames"] = TOTAL_FRAMES

    # Keyframe every segment boundary and transition midpoint/samples for exact curve fidelity
    key_frames = set([1, TOTAL_FRAMES])
    for name, start_f, end_f, s_from, s_to in TIMELINE_SEGMENTS:
        key_frames.add(start_f)
        key_frames.add(end_f)
        if s_from != s_to:
            # Sample every 12 frames during transitions for smooth front progression
            for kf in range(start_f, end_f + 1, 12):
                key_frames.add(kf)
        else:
            for kf in range(start_f, end_f + 1, 48):
                key_frames.add(kf)

    for frame in sorted(key_frames):
        state = evaluate_season_state(frame)
        for key, val in state.items():
            ctrl[key] = val
            ctrl.keyframe_insert(data_path=f'["{key}"]', frame=frame)

    return ctrl

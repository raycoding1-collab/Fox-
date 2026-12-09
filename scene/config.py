"""Central project configuration for The White Fox of the Four Seasons."""

BLENDER_VERSION = "5.2.5"
FPS = 24

# Starting loop target approved by owner: 144 s (3,456 frames @ 24 fps)
# 4 seasons x (24 s hold + 12 s ring-front transition)
SEASON_HOLD_SECONDS = 24
TRANSITION_SECONDS = 12
TOTAL_SECONDS = 4 * (SEASON_HOLD_SECONDS + TRANSITION_SECONDS)  # 144 s
TOTAL_FRAMES = TOTAL_SECONDS * FPS  # 3,456 frames

SEASON_HOLD_FRAMES = SEASON_HOLD_SECONDS * FPS  # 576
TRANSITION_FRAMES = TRANSITION_SECONDS * FPS    # 288

# Timeline segments: (name, start_frame, end_frame, season_from, season_to)
# Season codes: 0=Spring, 1=Summer, 2=Autumn, 3=Winter
TIMELINE_SEGMENTS = [
    ("spring_hold",    1,    576,  0, 0),
    ("trans_hanafubuki", 577,  864,  0, 1),
    ("summer_hold",    865,  1440, 1, 1),
    ("trans_ink",      1441, 1728, 1, 2),
    ("autumn_hold",    1729, 2304, 2, 2),
    ("trans_iai",      2305, 2592, 2, 3),
    ("winter_hold",    2593, 3168, 3, 3),
    ("trans_thaw",     3169, 3456, 3, 0),
]

# Master resolution & color management
MASTER_WIDTH = 3840
MASTER_HEIGHT = 2160
STILL_WIDTH = 7680
STILL_HEIGHT = 4320
WORKING_SPACE = "ACEScg"
DEFAULT_VIEW_TRANSFORM = "AgX"  # Tested against "ACES 2.0" at Gate 1

# Cycles CPU defaults
DEFAULT_TILE_SIZE = 1024
DEFAULT_ADAPTIVE_THRESHOLD = 0.015
DEFAULT_MAX_BOUNCES = 12
DEFAULT_DIFFUSE_BOUNCES = 6
DEFAULT_GLOSSY_BOUNCES = 6
DEFAULT_TRANSMISSION_BOUNCES = 10
DEFAULT_VOLUME_BOUNCES = 2
DEFAULT_TRANSPARENT_MAX_BOUNCES = 12

# Real-world scale targets (meters) for A11 automated verification
SCALE_TARGETS = {
    "Island_Main": {"diameter_xy": 9.0, "tolerance": 0.10},
    "Fox_Hero": {"height_z": 1.15, "tolerance": 0.10},       # Kneeling adult kitsune in seiza
    "CherryTree_Hero": {"height_z": 6.8, "tolerance": 0.10}, # Ancient arching Yoshino cherry
    "StoneLantern_Hero": {"height_z": 1.35, "tolerance": 0.10},
}

# Fixed QA cameras used at EVERY gate (Section 8.3)
# All positions and targets are in meters in world space.
# Fox kneels at (0.0, -0.30, ~0.52) facing -Y (towards south/front QA cameras).
QA_CAMERAS = {
    "qa_wide": {
        "location": (4.35, -11.95, 1.56),
        "target": (-0.18, 0.45, 2.75),
        "lens": 25.0,
        "fstop": 4.0,
        "description": "Heroic low-angle asymmetric rule-of-thirds wide establishing view matching Gate 1: foreground wet mossy granite boulders & sunlit river pebbles, stone lantern right, commanding kneeling fox, 100% uncropped overarching cherry canopy with generous sky headroom anchoring left third, and open misty multi-range alpine lake vista.",
    },
    "qa_medium_fox": {
        "location": (1.55, -3.55, 1.38),
        "target": (0.0, -0.25, 1.08),
        "lens": 50.0,
        "fstop": 2.8,
        "description": "Medium framing of kneeling fox, full bare ears, Edo do-maru armor, katana, kabuto on flat stone, and curled white tail.",
    },
    "qa_face_closeup": {
        "location": (0.46, -2.02, 1.56),
        "target": (0.0, -0.36, 1.53),
        "lens": 78.0,
        "fstop": 5.6,
        "description": "Portrait close-up of fox head, full bare furry ears with generous headroom, slender vulpine muzzle, nose pores, whiskers, recessed amber almond eyes, and layered chest ruff + brass mon.",
    },
    "qa_eye_macro": {
        "location": (0.115, -0.84, 1.522),
        "target": (0.036, -0.456, 1.509),
        "lens": 100.0,
        "fstop": 11.0,
        "description": "100 mm macro shot focused precisely on recessed left eye cornea, tear meniscus, radial amber iris, slanted almond waterline, lashes, and adjacent velvety muzzle fur.",
    },
    "qa_water_edge": {
        "location": (5.6, -5.4, 1.38),
        "target": (2.35, -1.75, 0.48),
        "lens": 32.0,
        "fstop": 5.6,
        "description": "50/50 shoreline framing: shallow jade water shelf, Poisson-spaced submerged river cobbles with caustics, wet mossy granite shore, and full stone lantern.",
    },
    "qa_canopy": {
        "location": (-0.25, -4.15, 2.75),
        "target": (-0.75, 0.35, 3.65),
        "lens": 50.0,
        "fstop": 4.0,
        "description": "True close-up detail shot of ancient gnarled lenticel-rich Yoshino cherry bough forks, weeping twigs, translucent Spring sakura blossoms, and 3D sculpted Winter branch snow ribbons.",
    },
}

# Normalized [x, y, w, h] ROIs for A3 100% crop SSIM verification in bench.yml
BENCHMARK_CROP_ROIS = {
    "qa_wide": {
        "fur": [0.42, 0.45, 0.16, 0.20],
        "water": [0.15, 0.72, 0.30, 0.22],
    },
    "qa_eye_macro": {
        "eye": [0.35, 0.30, 0.30, 0.35],
        "fur": [0.62, 0.35, 0.28, 0.35],
    },
    "qa_water_edge": {
        "water": [0.10, 0.55, 0.75, 0.38],
    },
}

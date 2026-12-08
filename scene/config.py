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
# Fox kneels at (0.0, -0.3, 0.42) facing +Y (towards front/south-east viewer side).
QA_CAMERAS = {
    "qa_wide": {
        "location": (9.8, -11.5, 4.4),
        "target": (0.0, 0.2, 2.0),
        "lens": 28.0,
        "fstop": 5.6,
        "description": "Wide establishing view of the 9 m island, arching cherry tree, lantern, fox, and surrounding lake.",
    },
    "qa_medium_fox": {
        "location": (1.65, -3.1, 1.35),
        "target": (0.0, -0.25, 0.95),
        "lens": 50.0,
        "fstop": 2.8,
        "description": "Medium framing of kneeling fox, armor, katana, kabuto on flat stone, and curled tail.",
    },
    "qa_face_closeup": {
        "location": (0.38, -1.55, 1.48),
        "target": (0.0, -0.44, 1.42),
        "lens": 85.0,
        "fstop": 2.8,
        "description": "Portrait close-up of fox head, ears, muzzle, whiskers, and chest ruff.",
    },
    "qa_eye_macro": {
        "location": (0.14, -0.92, 1.46),
        "target": (0.048, -0.442, 1.435),
        "lens": 100.0,
        "fstop": 4.0,
        "description": "100 mm macro shot targeting right eye cornea, tear line, iris, lashes, and adjacent muzzle fur.",
    },
    "qa_water_edge": {
        "location": (5.5, -5.2, 1.42),
        "target": (2.3, -1.85, 0.58),
        "lens": 35.0,
        "fstop": 4.0,
        "description": "Shoreline, stone lantern, shallow pebble shelf, roots dipping into lake, and water refraction.",
    },
    "qa_canopy": {
        "location": (-4.8, -6.2, 1.75),
        "target": (-0.6, 1.0, 4.6),
        "lens": 35.0,
        "fstop": 4.0,
        "description": "Upward angle through gnarled cherry trunk, overarching boughs, foliage clusters, and sky.",
    },
}

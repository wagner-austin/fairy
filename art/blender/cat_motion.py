"""Parker's six motion clips as immutable ``Pose`` sequences and their room crop boxes.

Pure numpy with no Blender dependency so ``pytest`` verifies every step bound, breath zero-mask,
eyelid closure gap, and camera-projected crop box without importing ``bpy``.
"""

from __future__ import annotations

import math
from dataclasses import replace
from types import MappingProxyType
from typing import Final

import numpy as np
from cat_fields import Field, Triple
from cat_pose import LYING, NECK, POSES, TAIL, Chain, Pose

CropBox = tuple[int, int, int, int]  # (left, top, right, bottom) in 3840x2160 room pixels

BASE_WIDTH: Final[int] = 3840
BASE_HEIGHT: Final[int] = 2160
CLIP_FPS: Final[int] = 12
SOFT_BORDER_PX: Final[int] = 24
LOOK_RIGHT_EXTRA_PX: Final[int] = 100

#: Room camera and seat constants matching ``cat_room.py`` and ``cat_chair.py``.
ROOM_EYE: Final[Triple] = (0.0, -2.40, 1.10)
ROOM_LOOK: Final[Triple] = (0.0, 0.0, 0.762)
ROOM_LENS_MM: Final[float] = 32.0
ROOM_SENSOR_MM: Final[float] = 36.0
ROOM_SEAT: Final[Triple] = (0.47, -0.365, 1.000 - 0.53 + 0.140 * 0.92 + 0.035 - 0.016)

#: Neck station turn weights for ``look-right`` and ``look-left`` (station 0 stays fixed).
_NECK_WEIGHTS: Final[tuple[float, ...]] = (0.0, 0.35, 0.70, 1.0)
#: Distal neck pitch weights for ``head-down`` (stations 0..1 stay fixed at shoulders/throat).
_HEAD_DOWN_WEIGHTS: Final[tuple[float, ...]] = (0.0, 0.0, 0.5, 1.0)
#: Distal tail station lift weights (proximal stations 0..3 stay fixed at croup/haunch).
_TAIL_WEIGHTS: Final[tuple[float, ...]] = (0.0, 0.0, 0.0, 0.0, 0.15, 0.45, 0.80, 1.0)

#: Maximum step bounds from ``docs/PARKER-MOTION.md``.
BREATH_PEAK_M: Final[float] = 0.0040
BREATH_MAX_STEP_M: Final[float] = 0.0004
LOOK_PEAK_DEG: Final[float] = 25.0
LOOK_NOD_DEG: Final[float] = 3.0
LOOK_MAX_STEP_DEG: Final[float] = 3.0
HEAD_DOWN_PEAK_DEG: Final[float] = 30.0
HEAD_DOWN_MAX_STEP_DEG: Final[float] = 4.0
TAIL_PEAK_DEG: Final[float] = 30.0
TAIL_MAX_STEP_DEG: Final[float] = 4.0
LIDS_MAX_STEP_SHARE: Final[float] = 0.125


def _half_cosine(count: int) -> tuple[float, ...]:
    """Smooth ease from 0.0 to 1.0 over ``count`` frames (``count >= 2``)."""
    return tuple(0.5 * (1.0 - math.cos(math.pi * i / (count - 1))) for i in range(count))


def _turned_neck(
    heading_deg: float,
    nod_deg: float,
    weights: tuple[float, ...] = _NECK_WEIGHTS,
) -> Chain:
    """Shift ``NECK`` heading and raise smoothly along ``weights``; fixed stations keep rest."""
    turns = tuple(
        (h + heading_deg * w, r + nod_deg * w, lean)
        for (h, r, lean), w in zip(NECK.turns, weights, strict=True)
    )
    return Chain(NECK.at, NECK.rest, turns)


def _lifted_tail(lift_deg: float) -> tuple[Triple, ...]:
    """Pitch distal ``TAIL`` aim vectors upward by ``lift_deg`` degrees about their side axis."""
    aims: list[Triple] = []
    for (ax, ay, az), weight in zip(TAIL, _TAIL_WEIGHTS, strict=True):
        if weight == 0.0 or lift_deg == 0.0:
            aims.append((ax, ay, az))
            continue
        vec = np.array([ax, ay, az], dtype=np.float64)
        vec = vec / float(np.linalg.norm(vec))
        horiz = math.hypot(float(vec[0]), float(vec[1]))
        if horiz <= 1e-9:
            aims.append((ax, ay, az))
            continue
        # Rotate upward in the vertical plane containing the aim vector.
        rad = math.radians(lift_deg * weight)
        pitch = math.atan2(float(vec[2]), horiz) + rad
        scale = math.cos(pitch) / horiz
        aims.append((float(vec[0]) * scale, float(vec[1]) * scale, math.sin(pitch)))
    return tuple(aims)


def _build_breathe() -> tuple[Pose, ...]:
    rest = POSES["curled"]
    return tuple(
        rest if i == 0 else replace(rest, breath=BREATH_PEAK_M * t)
        for i, t in enumerate(_half_cosine(19))
    )


def _build_look(sign: float) -> tuple[Pose, ...]:
    rest = POSES["curled"]
    return tuple(
        rest
        if i == 0
        else replace(
            rest,
            lying=replace(LYING, neck=_turned_neck(sign * LOOK_PEAK_DEG * t, LOOK_NOD_DEG * t)),
        )
        for i, t in enumerate(_half_cosine(15))
    )


def _build_head_down() -> tuple[Pose, ...]:
    rest = POSES["curled"]
    return tuple(
        rest
        if i == 0
        else replace(
            rest,
            lying=replace(
                LYING,
                neck=_turned_neck(0.0, -HEAD_DOWN_PEAK_DEG * t, _HEAD_DOWN_WEIGHTS),
            ),
        )
        for i, t in enumerate(_half_cosine(15))
    )


def _build_tail() -> tuple[Pose, ...]:
    rest = POSES["curled"]
    return tuple(
        rest
        if i == 0
        else replace(rest, lying=replace(LYING, tail=_lifted_tail(TAIL_PEAK_DEG * t)))
        for i, t in enumerate(_half_cosine(15))
    )


def _build_lids() -> tuple[Pose, ...]:
    rest = POSES["curled"]
    return tuple(rest if i == 0 else replace(rest, close=i / 8.0) for i in range(9))


#: All six motion clips of ``docs/PARKER-MOTION.md``, each starting at ``POSES["curled"]``.
CLIPS: Final[MappingProxyType[str, tuple[Pose, ...]]] = MappingProxyType(
    {
        "breathe": _build_breathe(),
        "look-right": _build_look(1.0),
        "look-left": _build_look(-1.0),
        "head-down": _build_head_down(),
        "tail": _build_tail(),
        "lids": _build_lids(),
    }
)

#: Clips that require the trunk comb-direction gate (``lids`` is judged by eye per plan).
COMB_GATED_CLIPS: Final[frozenset[str]] = frozenset(
    {"breathe", "look-right", "look-left", "head-down", "tail"}
)

#: Declared per-clip boxes in 3840x2160 room pixels (opaque, >=24 px border, >=100 px right margin).
CLIP_BOXES: Final[MappingProxyType[str, CropBox]] = MappingProxyType(
    {
        "breathe": (2360, 980, 2940, 1380),
        "look-right": (2440, 880, 3420, 1380),
        "look-left": (2440, 880, 3300, 1380),
        "head-down": (2560, 880, 3260, 1440),
        "tail": (2320, 1020, 2860, 1480),
        "lids": (2820, 1000, 3140, 1220),
    }
)


def clip_by_name(name: str) -> tuple[Pose, ...]:
    """Look up a named motion clip from ``CLIPS``, refusing unknown names with the full list."""
    if name not in CLIPS:
        valid = ", ".join(CLIPS)
        raise ValueError(f"unknown clip {name!r}; expected one of: {valid}")
    return CLIPS[name]


def scale_crop(box: CropBox, width: int, height: int) -> CropBox:
    """Scale a ``3840x2160`` clip box proportionally to ``width x height``."""
    if width <= 0 or height <= 0:
        raise ValueError(f"resolution must be positive, got {width}x{height}")
    left, top, right, bottom = box
    sx = width / BASE_WIDTH
    sy = height / BASE_HEIGHT
    s_left = max(0, math.floor(left * sx))
    s_top = max(0, math.floor(top * sy))
    s_right = min(width, math.ceil(right * sx))
    s_bottom = min(height, math.ceil(bottom * sy))
    if not (0 <= s_left < s_right <= width and 0 <= s_top < s_bottom <= height):
        raise ValueError(
            f"scaled crop {(s_left, s_top, s_right, s_bottom)} invalid for {width}x{height}"
        )
    return (s_left, s_top, s_right, s_bottom)


def project_room_points(
    points_cat_local: Field,
    width: int = BASE_WIDTH,
    height: int = BASE_HEIGHT,
) -> Field:
    """Project cat-local 3D points into room image pixel coordinates ``(u, v)``."""
    eye = np.array(ROOM_EYE, dtype=np.float64)
    look = np.array(ROOM_LOOK, dtype=np.float64)
    seat = np.array(ROOM_SEAT, dtype=np.float64)
    fwd = look - eye
    fwd = fwd / float(np.linalg.norm(fwd))
    right = np.cross(fwd, np.array([0.0, 0.0, 1.0], dtype=np.float64))
    right = right / float(np.linalg.norm(right))
    up = np.cross(right, fwd)
    fx = width * (ROOM_LENS_MM / ROOM_SENSOR_MM)
    rel = points_cat_local + seat - eye
    z = rel @ fwd
    u = width / 2.0 + fx * ((rel @ right) / z)
    v = height / 2.0 - fx * ((rel @ up) / z)
    return np.asarray(np.column_stack([u, v]), dtype=np.float64)

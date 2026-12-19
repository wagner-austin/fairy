"""Procedural SDF cushion silhouettes and crease guides for every banner letter.

Every MERRY CHRISTMAS letter is a union of chunky rounded capsule strokes
(diameter ~30-33% of letter height) blended with a small smooth-minimum radius,
then tight-cropped to its exact mask bounds so sprites carry only one uniform
small pad. All ten distinct letters share one stroke weight, one corner radius
and one upright baseline. No letter is traced from a photograph.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

_GRID_H = 200
_GRID_W = 220
_STAGE_CENTER_X = 600
_STAGE_TOP_Y = 468


def _grid() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    y, x = np.indices((_GRID_H, _GRID_W), dtype=np.float64)
    return x + 0.5, y + 0.5


def _segment_sdf(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> NDArray[np.float64]:
    dx, dy = x1 - x0, y1 - y0
    denom = dx * dx + dy * dy
    if denom == 0.0:
        return np.hypot(x - x0, y - y0)
    t = np.clip(((x - x0) * dx + (y - y0) * dy) / denom, 0.0, 1.0)
    return np.hypot(x - (x0 + t * dx), y - (y0 + t * dy))


def _smin(a: NDArray[np.float64], b: NDArray[np.float64], k: float) -> NDArray[np.float64]:
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def _polyline_sdf(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    px: NDArray[np.float64],
    py: NDArray[np.float64],
) -> NDArray[np.float64]:
    dist = np.full_like(x, 1e6)
    for idx in range(len(px) - 1):
        seg = _segment_sdf(
            x, y, float(px[idx]), float(py[idx]), float(px[idx + 1]), float(py[idx + 1])
        )
        dist = np.minimum(dist, seg)
    return dist


def _superellipse_arc_sdf(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    start_deg: float,
    end_deg: float,
    power: float = 2.2,
    samples: int = 120,
) -> NDArray[np.float64]:
    angles = np.linspace(math.radians(start_deg), math.radians(end_deg), samples)
    exp = 2.0 / power
    cos_a, sin_a = np.cos(angles), np.sin(angles)
    px = cx + rx * np.sign(cos_a) * (np.abs(cos_a) ** exp)
    py = cy + ry * np.sign(sin_a) * (np.abs(sin_a) ** exp)
    return _polyline_sdf(x, y, px, py)


def _cubic_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    samples: int,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    t = np.linspace(0.0, 1.0, samples)
    mt = 1.0 - t
    px = (mt**3) * p0[0] + 3.0 * (mt**2) * t * p1[0] + 3.0 * mt * (t**2) * p2[0] + (t**3) * p3[0]
    py = (mt**3) * p0[1] + 3.0 * (mt**2) * t * p1[1] + 3.0 * mt * (t**2) * p2[1] + (t**3) * p3[1]
    return px, py


def _raw_m() -> NDArray[np.bool_]:
    x, y = _grid()
    left = _segment_sdf(x, y, 48.0, 42.5, 48.0, 157.5) - 26.5
    right = _segment_sdf(x, y, 162.0, 42.5, 162.0, 157.5) - 26.5
    diag_l = _segment_sdf(x, y, 52.0, 44.0, 105.0, 118.0) - 23.5
    diag_r = _segment_sdf(x, y, 158.0, 44.0, 105.0, 118.0) - 23.5
    center_v = _smin(diag_l, diag_r, 5.0)
    return _smin(_smin(left, right, 4.0), center_v, 5.0) <= 0.0


def _raw_e() -> NDArray[np.bool_]:
    x, y = _grid()
    spine = _segment_sdf(x, y, 52.0, 42.0, 52.0, 158.0) - 25.5
    top = _segment_sdf(x, y, 52.0, 40.5, 134.0, 40.5) - 24.0
    mid = _segment_sdf(x, y, 52.0, 100.0, 120.0, 100.0) - 21.5
    bot = _segment_sdf(x, y, 52.0, 159.5, 136.0, 159.5) - 24.0
    return _smin(_smin(_smin(spine, top, 4.5), mid, 4.5), bot, 4.5) <= 0.0


def _raw_r() -> NDArray[np.bool_]:
    x, y = _grid()
    spine = _segment_sdf(x, y, 52.0, 42.0, 52.0, 158.0) - 25.5
    top = _segment_sdf(x, y, 52.0, 41.0, 92.0, 41.0) - 24.5
    bowl = _superellipse_arc_sdf(x, y, 92.0, 75.5, 42.0, 34.5, -90.0, 90.0, power=2.2) - 24.5
    mid = _segment_sdf(x, y, 52.0, 110.0, 92.0, 110.0) - 23.0
    leg = _segment_sdf(x, y, 98.0, 114.0, 132.0, 158.5) - 25.5
    loop = _smin(_smin(top, bowl, 4.0), mid, 4.0)
    return _smin(_smin(spine, loop, 4.5), leg, 4.5) <= 0.0


def _raw_y() -> NDArray[np.bool_]:
    x, y = _grid()
    arm_l = _segment_sdf(x, y, 52.0, 42.0, 100.0, 104.0) - 26.0
    arm_r = _segment_sdf(x, y, 148.0, 42.0, 100.0, 104.0) - 26.0
    stem = _segment_sdf(x, y, 100.0, 104.0, 100.0, 157.5) - 26.5
    return _smin(_smin(arm_l, arm_r, 5.0), stem, 5.0) <= 0.0


def _raw_c() -> NDArray[np.bool_]:
    x, y = _grid()
    arc = _superellipse_arc_sdf(x, y, 102.0, 100.0, 46.0, 58.0, 48.0, 312.0, power=2.2) - 26.0
    return arc <= 0.0


def _raw_h() -> NDArray[np.bool_]:
    x, y = _grid()
    left = _segment_sdf(x, y, 56.0, 42.5, 56.0, 157.5) - 26.5
    right = _segment_sdf(x, y, 140.0, 42.5, 140.0, 157.5) - 26.5
    bar = _segment_sdf(x, y, 56.0, 100.0, 140.0, 100.0) - 23.5
    return _smin(_smin(left, right, 4.0), bar, 5.0) <= 0.0


def _raw_i() -> NDArray[np.bool_]:
    x, y = _grid()
    return (_segment_sdf(x, y, 100.0, 43.0, 100.0, 157.0) - 27.0) <= 0.0


def _raw_s() -> NDArray[np.bool_]:
    x, y = _grid()
    segs = (
        _cubic_bezier((140.0, 54.0), (135.0, 40.0), (118.0, 40.0), (100.0, 40.0), 36),
        _cubic_bezier((100.0, 40.0), (46.0, 40.0), (44.0, 91.0), (100.0, 100.0), 48),
        _cubic_bezier((100.0, 100.0), (156.0, 109.0), (154.0, 160.0), (100.0, 160.0), 48),
        _cubic_bezier((100.0, 160.0), (82.0, 160.0), (65.0, 160.0), (60.0, 146.0), 36),
    )
    px = np.concatenate([seg[0][:-1] for seg in segs[:-1]] + [segs[-1][0]])
    py = np.concatenate([seg[1][:-1] for seg in segs[:-1]] + [segs[-1][1]])
    return (_polyline_sdf(x, y, px, py) - 24.0) <= 0.0


def _raw_t() -> NDArray[np.bool_]:
    x, y = _grid()
    bar = _segment_sdf(x, y, 54.0, 42.0, 146.0, 42.0) - 25.5
    stem = _segment_sdf(x, y, 100.0, 42.0, 100.0, 157.5) - 26.5
    return _smin(bar, stem, 4.5) <= 0.0


def _raw_a() -> NDArray[np.bool_]:
    x, y = _grid()
    apex = _segment_sdf(x, y, 88.0, 42.0, 112.0, 42.0) - 25.5
    leg_l = _segment_sdf(x, y, 88.0, 42.0, 46.0, 158.5) - 25.5
    leg_r = _segment_sdf(x, y, 112.0, 42.0, 154.0, 158.5) - 25.5
    bar = _segment_sdf(x, y, 60.0, 136.0, 140.0, 136.0) - 21.5
    return _smin(_smin(_smin(apex, leg_l, 4.5), leg_r, 4.5), bar, 4.5) <= 0.0


_MASKS = {
    "M": _raw_m,
    "E": _raw_e,
    "R": _raw_r,
    "Y": _raw_y,
    "C": _raw_c,
    "H": _raw_h,
    "I": _raw_i,
    "S": _raw_s,
    "T": _raw_t,
    "A": _raw_a,
}


def _tight_crop_box(mask: NDArray[np.bool_]) -> tuple[int, int, int, int]:
    """Tight inclusive-exclusive (x0, y0, x1, y1) bounds of foreground pixels."""
    ys, xs = np.nonzero(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def letter_mask(letter_char: str) -> NDArray[np.bool_]:
    """Return the tight-cropped procedural SDF cushion mask for one banner letter."""
    raw = _MASKS[letter_char]()
    x0, y0, x1, y1 = _tight_crop_box(raw)
    return raw[y0:y1, x0:x1]


def letter_bounds(letter_char: str) -> tuple[int, int, int, int]:
    """Return studio-centered tight reference bounds for one banner letter."""
    mask = letter_mask(letter_char)
    height, width = mask.shape
    x0 = _STAGE_CENTER_X - width // 2
    y0 = _STAGE_TOP_Y
    return (x0, y0, x0 + width, y0 + height)


# Crease centres in the 220x200 working grid, sliced by each letter's tight crop.
_CREASES: dict[str, tuple[tuple[float, float, float, float], ...]] = {
    "M": (
        (24.0, 100.0, 0.2, 16.0),
        (186.0, 100.0, -0.2, 16.0),
        (74.0, 74.0, 0.9, 15.0),
        (136.0, 74.0, -0.9, 15.0),
    ),
    "E": (
        (28.0, 68.0, 0.2, 16.0),
        (28.0, 132.0, -0.2, 16.0),
        (98.0, 20.0, 0.1, 15.0),
        (100.0, 180.0, -0.1, 15.0),
    ),
    "R": (
        (28.0, 68.0, 0.2, 16.0),
        (28.0, 136.0, -0.2, 16.0),
        (106.0, 20.0, 0.1, 15.0),
        (146.0, 144.0, -0.55, 15.0),
    ),
    "Y": (
        (46.0, 68.0, -0.57, 15.0),
        (154.0, 68.0, 0.57, 15.0),
        (76.0, 134.0, 0.15, 14.0),
        (124.0, 150.0, -0.15, 14.0),
    ),
    "C": (
        (48.0, 44.0, 0.8, 16.0),
        (34.0, 126.0, -0.4, 18.0),
        (96.0, 178.0, 0.15, 16.0),
        (114.0, 24.0, -0.3, 15.0),
    ),
    "H": (
        (32.0, 64.0, 0.2, 16.0),
        (32.0, 136.0, -0.2, 16.0),
        (164.0, 66.0, -0.2, 16.0),
        (164.0, 134.0, 0.2, 16.0),
    ),
    "I": (
        (76.0, 62.0, 0.2, 14.0),
        (124.0, 102.0, -0.2, 14.0),
        (76.0, 142.0, 0.15, 14.0),
        (100.0, 20.0, 1.45, 11.0),
    ),
    "S": (
        (56.0, 46.0, 0.75, 16.0),
        (144.0, 154.0, 0.75, 16.0),
        (100.0, 100.0, 0.35, 16.0),
        (78.0, 178.0, -0.2, 15.0),
    ),
    "T": (
        (58.0, 20.0, 1.4, 12.0),
        (142.0, 20.0, 1.5, 12.0),
        (76.0, 116.0, 0.15, 15.0),
        (124.0, 148.0, -0.15, 15.0),
    ),
    "A": (
        (44.0, 104.0, 0.34, 15.0),
        (156.0, 104.0, -0.34, 15.0),
        (100.0, 20.0, 1.5, 12.0),
        (100.0, 152.0, 1.5, 11.0),
    ),
}


def letter_creases(letter_char: str) -> NDArray[np.float64]:
    """Subtle tapered perimeter creases, four per letter, cropped to match letter_mask."""
    raw = _MASKS[letter_char]()
    x0, y0, x1, y1 = _tight_crop_box(raw)
    y, x = np.indices((_GRID_H, _GRID_W), dtype=np.float64)
    guide = np.zeros((_GRID_H, _GRID_W), dtype=np.float64)
    for cx, cy, angle, length in _CREASES[letter_char]:
        dx, dy = x - cx, y - cy
        along = dx * math.cos(angle) + dy * math.sin(angle)
        across = -dx * math.sin(angle) + dy * math.cos(angle)
        guide -= 0.45 * np.exp(-((across / 1.9) ** 2) - (along / length) ** 2)
    return guide[y0:y1, x0:x1]

"""Authored letter silhouettes and perimeter crease guides for the Christmas banner."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

CANVAS_H = 184
CANVAS_W_DEFAULT = 144
CANVAS_W_WIDE = 164


def new_letter_bounds(letter_char: str) -> tuple[int, int, int, int]:
    """Return studio-centered reference bounds for one authored banner letter."""
    width = CANVAS_W_WIDE if letter_char == "M" else CANVAS_W_DEFAULT
    x0 = 600 - width // 2
    y0 = 468
    return (x0, y0, x0 + width, y0 + CANVAS_H)


def _grid(width: int) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    y, x = np.indices((CANVAS_H, width), dtype=np.float64)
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


def _mask_m() -> NDArray[np.bool_]:
    x, y = _grid(CANVAS_W_WIDE)
    left = _segment_sdf(x, y, 30.0, 29.0, 30.0, 155.0) - 19.5
    right = _segment_sdf(x, y, 134.0, 29.0, 134.0, 155.0) - 19.5
    diag_l = _segment_sdf(x, y, 33.0, 33.0, 82.0, 114.0) - 17.5
    diag_r = _segment_sdf(x, y, 131.0, 33.0, 82.0, 114.0) - 17.5
    center_v = _smin(diag_l, diag_r, 5.0)
    return _smin(_smin(left, right, 4.0), center_v, 5.0) <= 0.0


def _mask_e() -> NDArray[np.bool_]:
    x, y = _grid(CANVAS_W_DEFAULT)
    spine = _segment_sdf(x, y, 31.0, 29.0, 31.0, 155.0) - 20.0
    top = _segment_sdf(x, y, 31.0, 29.0, 115.0, 29.0) - 19.0
    mid = _segment_sdf(x, y, 31.0, 92.0, 102.0, 92.0) - 18.0
    bot = _segment_sdf(x, y, 31.0, 155.0, 117.0, 155.0) - 19.0
    return _smin(_smin(_smin(spine, top, 5.0), mid, 5.0), bot, 5.0) <= 0.0


def _mask_c() -> NDArray[np.bool_]:
    x, y = _grid(CANVAS_W_DEFAULT)
    arc = _superellipse_arc_sdf(x, y, 72.0, 92.0, 42.0, 62.5, 46.0, 314.0, power=2.2) - 20.5
    return arc <= 0.0


def _mask_s() -> NDArray[np.bool_]:
    x, y = _grid(CANVAS_W_DEFAULT)
    segs = (
        _cubic_bezier((108.0, 46.0), (104.0, 29.0), (88.0, 28.0), (72.0, 28.0), 36),
        _cubic_bezier((72.0, 28.0), (24.0, 28.0), (22.0, 82.0), (72.0, 92.0), 48),
        _cubic_bezier((72.0, 92.0), (122.0, 102.0), (120.0, 156.0), (72.0, 156.0), 48),
        _cubic_bezier((72.0, 156.0), (56.0, 156.0), (40.0, 155.0), (36.0, 138.0), 36),
    )
    px = np.concatenate([seg[0][:-1] for seg in segs[:-1]] + [segs[-1][0]])
    py = np.concatenate([seg[1][:-1] for seg in segs[:-1]] + [segs[-1][1]])
    return (_polyline_sdf(x, y, px, py) - 19.5) <= 0.0


def new_letter_mask(letter_char: str) -> NDArray[np.bool_]:
    """Return the designed binary mask for one newly authored banner letter (M, E, C, S)."""
    builders = {"M": _mask_m, "E": _mask_e, "C": _mask_c, "S": _mask_s}
    return builders[letter_char]()


def new_letter_creases(letter_char: str) -> NDArray[np.float64]:
    """Subtle tapered perimeter creases matching the approved foil family."""
    width = CANVAS_W_WIDE if letter_char == "M" else CANVAS_W_DEFAULT
    y, x = np.indices((CANVAS_H, width), dtype=np.float64)
    guide = np.zeros((CANVAS_H, width), dtype=np.float64)
    specs: dict[str, tuple[tuple[float, float, float, float], ...]] = {
        "M": (
            (24.0, 86.0, 0.2, 16.0),
            (140.0, 86.0, -0.2, 16.0),
            (58.0, 68.0, 0.9, 15.0),
            (106.0, 68.0, -0.9, 15.0),
        ),
        "E": (
            (24.0, 62.0, 0.2, 16.0),
            (24.0, 122.0, -0.2, 16.0),
            (84.0, 26.0, 0.1, 15.0),
            (86.0, 158.0, -0.1, 15.0),
        ),
        "C": (
            (32.0, 44.0, 0.8, 16.0),
            (22.0, 118.0, -0.4, 18.0),
            (68.0, 156.0, 0.15, 16.0),
            (86.0, 32.0, -0.3, 15.0),
        ),
        "S": (
            (40.0, 44.0, 0.75, 16.0),
            (104.0, 140.0, 0.75, 16.0),
            (72.0, 92.0, 0.35, 16.0),
            (52.0, 152.0, -0.2, 15.0),
        ),
    }
    for cx, cy, angle, length in specs[letter_char]:
        dx, dy = x - cx, y - cy
        along = dx * math.cos(angle) + dy * math.sin(angle)
        across = -dx * math.sin(angle) + dy * math.cos(angle)
        guide -= 0.45 * np.exp(-((across / 1.9) ** 2) - (along / length) ** 2)
    return guide

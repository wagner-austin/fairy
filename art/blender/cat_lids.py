"""Pure-numpy eyelid geometry and closing math shared by ``cat_head`` and tests."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Final

import numpy as np
from cat_fields import Field, Triple, ramp

EYE: Final[Triple] = (0.0164, -0.0286, 0.0444)  # centre of the left ball
EYE_RADIUS: Final[float] = 0.0134
LID: Final[float] = 0.62  # from the pupil to the outer corner of the open eye, radians on the ball
CORNER: Final[float] = 0.71  # and to the inner corner


def eye_axes(side: float) -> Field:
    """Orthonormal 3x3 columns ``[across, out, up]`` of one eye without ``mathutils``."""
    out = np.array([side * 0.30, -0.95, 0.05], dtype=np.float64)
    out = out / float(np.linalg.norm(out))
    across = -np.cross(np.cross(np.array([side, 0.0, 0.0], dtype=np.float64), out), out)
    across = across / float(np.linalg.norm(across))
    up = np.cross(across, out) * (1.0 if side < 0.0 else -1.0)
    if float(up[2]) < 0.0:
        up = -up
    angle = side * math.radians(8.0)
    c_ang, s_ang = math.cos(angle), math.sin(angle)
    rot_across = across * c_ang + np.cross(out, across) * s_ang
    rot_up = up * c_ang + np.cross(out, up) * s_ang
    return np.asarray(np.column_stack([rot_across, out, rot_up]), dtype=np.float64)


def eye_center_coords() -> list[tuple[Field, float]]:
    """Eyeball centre (numpy) and radius per side, right eye first."""
    x, y, z = EYE
    return [(np.array([side * x, y, z], dtype=np.float64), EYE_RADIUS) for side in (-1.0, 1.0)]


def lid_edges(u: Field) -> tuple[Field, Field]:
    """Upper and lower lid margin in radians over the horizontal angle ``u``."""
    s = np.clip(np.where(u < 0.0, -u / CORNER, u / LID), 0.0, 1.0)
    sink = 0.20 * np.where(u < 0.0, s, 0.0) ** 2.5  # the inner corner dips into the tear duct
    top = 0.440 * (1.0 - s**2.6) ** 0.88 - sink
    return np.asarray(top, dtype=np.float64), np.asarray(
        -0.545 * (1.0 - s**2.3) ** 0.88 - sink, dtype=np.float64
    )


def lid_gap(q: Field) -> Field:
    """Angle in radians between points in an eye's own axes and its opening."""
    r = np.maximum(np.linalg.norm(q, axis=1), 1e-9)
    u = np.arctan2(q[:, 0], q[:, 1])
    w = np.arcsin(np.clip(q[:, 2] / r, -1.0, 1.0))
    top, low = lid_edges(u)
    out = np.maximum(np.maximum(w - top, low - w), 0.0)
    return np.asarray(
        np.hypot(out, np.maximum(np.maximum(u - LID, -u - CORNER), 0.0)), dtype=np.float64
    )


def _drowsy_u_share(u: Field) -> Field:
    """Horizontal weight of ``drowsy`` along the upper lid margin at each angle ``u``."""
    s = np.clip(np.where(u < 0.0, -u / CORNER, u / LID), 0.0, 1.0)
    return np.asarray((1.0 - s**2) * (1.0 + 0.45 * np.clip(u / LID, -1.0, 0.5)), dtype=np.float64)


def drowsy_points(
    p: Field,
    drop: float,
    close: float = 0.0,
    *,
    frames: Sequence[tuple[Field, Field, float]] | None = None,
) -> Field:
    """Sink upper lids by ``drop`` radians, then close ``close`` share of the remaining opening.

    When ``close == 0.0``, runs the exact original ``drowsy`` formula so resting ``curled``
    keeps bit-identical skin and margin geometry. When ``close > 0.0``, closes every angle
    ``u`` across the eye width by ``close`` of its own remaining gap from the resting upper
    margin down to the lower margin while holding lower-lid points fixed.
    """
    if not math.isfinite(close) or close < 0.0 or close > 1.0:
        raise ValueError(f"close must be finite in [0, 1], got {close!r}")
    eye_specs = (
        [
            (eye_axes(side), center, radius)
            for side, (center, radius) in zip((-1.0, 1.0), eye_center_coords(), strict=True)
        ]
        if frames is None
        else list(frames)
    )
    out = p
    for axes, center, radius in eye_specs:
        q = (out - center) @ axes
        r = np.maximum(np.linalg.norm(q, axis=1), 1e-9)
        u = np.arctan2(q[:, 0], q[:, 1])
        w = np.arcsin(np.clip(q[:, 2] / r, -1.0, 1.0))
        top, low = lid_edges(u)
        u_share = _drowsy_u_share(u)
        share = ramp(w - top, 0.62, 0.0) * ramp(w - top, -0.25, -0.12)
        share *= u_share * (q[:, 1] > 0.0)
        share *= ramp(r - radius, 0.0090, 0.0045)
        w_after_drop = w - drop * share
        if close > 0.0:
            rest_top = top - drop * u_share
            rest_low = low - drop * ramp(low - top, -0.25, -0.12) * u_share
            opening = np.maximum(rest_top - rest_low, 0.0)
            lid_t = np.where(
                opening > 1e-6, (w_after_drop - rest_low) / np.maximum(opening, 1e-6), 0.0
            )
            lower_guard = ramp(lid_t, 0.05, 0.35)
            in_span = ramp(u, -CORNER - 0.15, -CORNER) * ramp(u, LID + 0.15, LID)
            close_share = (
                ramp(w_after_drop - rest_top, 0.62, 0.0)
                * lower_guard
                * in_span
                * ramp(r - radius, 0.0090, 0.0045)
                * (q[:, 1] > 0.0)
            )
            w_final = w_after_drop - close * opening * close_share
            moved_mask = (share > 0.0) | (close_share > 0.0)
        else:
            w_final = w_after_drop
            moved_mask = share > 0.0
        moved_to = np.stack(
            [np.sin(u) * np.cos(w_final), np.cos(u) * np.cos(w_final), np.sin(w_final)], axis=1
        )
        out = out + ((moved_to * r[:, None] - q) * moved_mask[:, None]) @ axes.T
    return np.asarray(out, dtype=np.float64)


def lid_close_shift(
    p: Field,
    drop: float,
    close: float,
    *,
    frames: Sequence[tuple[Field, Field, float]] | None = None,
) -> Field:
    """Return the pure ``close`` displacement ``drowsy_points(close) - drowsy_points(0)``.

    Identically zero when ``close == 0.0`` so resting poses keep bit-identical coat markings.
    When ``close > 0.0``, adding this shift to skull coordinates anchors upper-eyelid markings to
    the closed eye socket instead of dragging lighter brow fur down across the dark seal mask.
    """
    if not math.isfinite(close) or close < 0.0 or close > 1.0:
        raise ValueError(f"close must be finite in [0, 1], got {close!r}")
    if close == 0.0:
        return np.zeros_like(p, dtype=np.float64)
    return np.asarray(
        drowsy_points(p, drop, close, frames=frames) - drowsy_points(p, drop, 0.0, frames=frames),
        dtype=np.float64,
    )


def lid_opening_gaps(drop: float, close: float, u: Field) -> Field:
    """Measure upper-minus-lower angular gap across ``u`` after ``drowsy_points(drop, close)``."""
    top, low = lid_edges(u)
    center, radius = eye_center_coords()[1]  # left eye (+1.0); right eye is symmetric
    axes = eye_axes(1.0)
    upper_local = np.stack(
        [np.sin(u) * np.cos(top), np.cos(u) * np.cos(top), np.sin(top)], axis=1
    ) * (radius + 0.0009)
    lower_local = np.stack(
        [np.sin(u) * np.cos(low), np.cos(u) * np.cos(low), np.sin(low)], axis=1
    ) * (radius + 0.0009)
    upper_moved = (drowsy_points(upper_local @ axes.T + center, drop, close) - center) @ axes
    lower_moved = (drowsy_points(lower_local @ axes.T + center, drop, close) - center) @ axes
    w_up = np.arcsin(np.clip(upper_moved[:, 2] / np.linalg.norm(upper_moved, axis=1), -1.0, 1.0))
    w_lo = np.arcsin(np.clip(lower_moved[:, 2] / np.linalg.norm(lower_moved, axis=1), -1.0, 1.0))
    return np.asarray(w_up - w_lo, dtype=np.float64)


#: Half-width in head-local metres of the closed-eyelid meeting seam at its centre.
LID_SEAM_MAX_RADIUS_M: Final[float] = 0.00052

#: Outward offset in head-local metres placing the closed-lid seam proud of the upper-lid hood.
LID_SEAM_SURFACE_LIFT_M: Final[float] = 0.00045


def closed_lid_seam_curve(
    side: float,
    drop: float,
    close: float,
    *,
    steps: int = 28,
) -> tuple[Field, Field] | None:
    """Return ``(points, radii)`` in head-local metres for the closed-eyelid meeting crease.

    Returns ``None`` whenever ``close <= 0.75`` (so resting and half-open eyes stay unchanged).
    As ``close`` rises through ``0.75..0.96``, rides the outer upper-lid edge down onto the lower
    lid margin, tapering smoothly to zero width at both inner and outer corners.
    """
    if not math.isfinite(close) or close < 0.0 or close > 1.0:
        raise ValueError(f"close must be finite in [0, 1], got {close!r}")
    if steps < 4:
        raise ValueError(f"steps must be >= 4, got {steps}")
    seam_arr = ramp(np.array([close], dtype=np.float64), 0.75, 0.96)
    seam = float(seam_arr[0])
    if seam <= 0.0:
        return None
    idx = 0 if side < 0.0 else 1
    center, radius = eye_center_coords()[idx]
    axes = eye_axes(side)
    u = np.linspace(-0.92 * CORNER, 0.92 * LID, steps, dtype=np.float64)
    top, _ = lid_edges(u)
    # Match cat_head.lids upper-hood outer shell thickness so the crease lies on the outer skin.
    hood = 0.0015 + (0.0026 - 0.0015) * np.exp(-((u / 0.62) ** 4))
    r_outer = radius + hood + LID_SEAM_SURFACE_LIFT_M
    upper_local = (
        np.stack([np.sin(u) * np.cos(top), np.cos(u) * np.cos(top), np.sin(top)], axis=1)
        * r_outer[:, None]
    )
    pts = drowsy_points(upper_local @ axes.T + center, drop, close, frames=[(axes, center, radius)])
    taper = np.sin(np.linspace(0.0, math.pi, steps, dtype=np.float64)) ** 0.65
    radii = np.asarray(LID_SEAM_MAX_RADIUS_M * seam * taper, dtype=np.float64)
    return pts, radii

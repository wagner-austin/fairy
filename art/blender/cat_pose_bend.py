"""Smooth neck-chest SLERP bend and chain kinematics for lying cat poses.

Keeps ``POSES['curled']`` bit-for-bit identical while spreading neck flexion and turns across
the full chest-to-skull span without a rigid-arm chest fold or C0 clamp kink.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Final

import numpy as np
from cat_fields import Field, Triple, ramp

#: Smooth ``y`` blend range from back of shoulders to neck/chest base (standing metres).
NECK_BEND_Y_RANGE: Final[tuple[float, float]] = (-0.075, -0.165)

#: Smooth ``up = z - 0.90*y`` blend range from lower chest to full skull rigidity (standing metres).
NECK_BEND_UP_RANGE: Final[tuple[float, float]] = (0.270, 0.530)

#: C1 quadratic-ease margin at each end of ``NECK_BEND_UP_RANGE`` (peak slope ``1 / (1 - m)``).
NECK_BEND_RAMP_MARGIN: Final[float] = 0.18

#: Number of fine samples laid out along each kinematic chain.
_FINE: Final[int] = 96

#: Pair of carried ``(points, directions)`` fields.
Carried = tuple[Field, Field]


def _turned(turns: Field) -> Field:
    """Turn matrices from ``(heading, lift, lean)`` degrees as ``heading @ lean @ lift``."""
    rad = np.radians(turns)
    a, b, c = rad[:, 0], rad[:, 1], rad[:, 2]
    nought = np.zeros(len(a), dtype=np.float64)
    one = np.ones(len(a), dtype=np.float64)
    head = [np.cos(a), -np.sin(a), nought, np.sin(a), np.cos(a), nought, nought, nought, one]
    lean = [np.cos(c), nought, np.sin(c), nought, one, nought, -np.sin(c), nought, np.cos(c)]
    lift = [one, nought, nought, nought, np.cos(b), np.sin(b), nought, -np.sin(b), np.cos(b)]
    return np.asarray(
        np.stack(head, 1).reshape(-1, 3, 3)
        @ np.stack(lean, 1).reshape(-1, 3, 3)
        @ np.stack(lift, 1).reshape(-1, 3, 3),
        dtype=np.float64,
    )


class _Line:
    """A middle line laid out anew: at each place where it was, where it is and how it is turned."""

    def __init__(
        self, at: Field, rest: Field, turn: Field, start: Field, stretch: float = 1.0
    ) -> None:
        self.at: Field = at
        self.rest: Field = rest
        self.turn: Field = turn
        way = np.asarray(
            np.einsum("nij,nj->ni", 0.5 * (turn[1:] + turn[:-1]), np.diff(rest, axis=0)),
            dtype=np.float64,
        )
        if stretch != 1.0:
            way = way * stretch
        self.now: Field = np.asarray(
            start + np.concatenate([np.zeros((1, 3), dtype=np.float64), np.cumsum(way, axis=0)]),
            dtype=np.float64,
        )

    def carry(self, s: Field, p: Field, d: Field) -> Carried:
        """Points and directions that belong to the places ``s``."""
        i = np.clip(np.searchsorted(self.at, s) - 1, 0, len(self.at) - 2)
        t = np.clip((s - self.at[i]) / (self.at[i + 1] - self.at[i]), 0.0, 1.0)[:, None]
        rest = self.rest[i] * (1.0 - t) + self.rest[i + 1] * t
        now = self.now[i] * (1.0 - t) + self.now[i + 1] * t
        turn = self.turn[i] * (1.0 - t[..., None]) + self.turn[i + 1] * t[..., None]
        carried_p = np.asarray(now + np.einsum("nij,nj->ni", turn, p - rest), dtype=np.float64)
        carried_d = np.asarray(np.einsum("nij,nj->ni", turn, d), dtype=np.float64)
        return carried_p, carried_d


def build_line(
    at_stations: Sequence[float],
    rest_stations: Sequence[tuple[float, float, float]],
    turn_stations: Sequence[tuple[float, float, float]],
    start: Field,
    side: float = 1.0,
    stretch: float = 1.0,
) -> _Line:
    """Cut a chain fine and lay it out from where its first station comes to lie."""
    if (
        len(at_stations) < 2
        or len(rest_stations) != len(at_stations)
        or len(turn_stations) != len(at_stations)
    ):
        raise ValueError("chain must have at least 2 stations of matching lengths")
    if any(b <= a for a, b in pairwise(at_stations)):
        raise ValueError("chain station parameters must be strictly increasing")
    at = np.linspace(at_stations[0], at_stations[-1], _FINE)
    side_scale = np.array([side, 1.0, 1.0], dtype=np.float64)
    rest = np.array(rest_stations, dtype=np.float64) * side_scale
    turns = np.array(turn_stations, dtype=np.float64)

    def fine(rows: Field) -> Field:
        out = np.stack([np.interp(at, at_stations, rows[:, col]) for col in range(3)], axis=1)
        for _ in range(10):  # joints are round, not folded
            out[1:-1] = 0.25 * out[:-2] + 0.5 * out[1:-1] + 0.25 * out[2:]
        return np.asarray(out, dtype=np.float64)

    return _Line(at, fine(rest), _turned(fine(turns)), start, stretch=stretch)


def _rotation_axis_angle(rot: Field) -> tuple[Field, float]:
    """Extract exact ``(unit_axis, angle_rad)`` from a 3x3 proper rotation matrix."""
    if rot.shape != (3, 3):
        raise ValueError(f"rot must be (3, 3), got {rot.shape}")
    skew = np.array(
        [rot[2, 1] - rot[1, 2], rot[0, 2] - rot[2, 0], rot[1, 0] - rot[0, 1]],
        dtype=np.float64,
    )
    sin_norm = float(np.linalg.norm(skew))
    cos_t = float(np.clip(0.5 * (float(np.trace(rot)) - 1.0), -1.0, 1.0))
    theta = float(np.arctan2(0.5 * sin_norm, cos_t))
    if sin_norm > 1e-8:
        return np.asarray(skew / sin_norm, dtype=np.float64), theta
    if theta < 1e-6:
        return np.array([1.0, 0.0, 0.0], dtype=np.float64), 0.0
    # 180-degree rotation fallback: pick the largest diagonal column of (rot + I) / 2.
    diag = np.maximum(0.5 * (np.diag(rot) + 1.0), 0.0)
    idx = int(np.argmax(diag))
    col = 0.5 * (rot[:, idx] + np.eye(3, dtype=np.float64)[:, idx])
    return np.asarray(col / max(float(np.linalg.norm(col)), 1e-12), dtype=np.float64), theta


def rodrigues_slerp(rot_delta: Field, weights: Field, vectors: Field) -> Field:
    """Rotate each 3D row of ``vectors`` by ``weights[i] * angle`` along ``rot_delta``'s axis."""
    if vectors.ndim != 2 or vectors.shape[1] != 3:
        raise ValueError(f"vectors must have shape (n, 3), got {vectors.shape}")
    if weights.shape != (len(vectors),):
        raise ValueError(f"weights shape {weights.shape} must match vectors length {len(vectors)}")
    axis, theta = _rotation_axis_angle(rot_delta)
    if theta == 0.0:
        return np.asarray(vectors.copy(), dtype=np.float64)
    ang = weights * theta
    cos_a = np.cos(ang)[:, None]
    sin_a = np.sin(ang)[:, None]
    axis_row = axis[None, :]
    cross = np.cross(axis_row, vectors)
    dot = (vectors @ axis)[:, None]
    return np.asarray(
        vectors * cos_a + cross * sin_a + axis_row * (dot * (1.0 - cos_a)),
        dtype=np.float64,
    )


def c1_flat_ramp(
    values: Field,
    low: float,
    high: float,
    margin: float = NECK_BEND_RAMP_MARGIN,
) -> Field:
    """C1 linear ramp with quadratic ease-in/out over ``margin`` at both ends.

    Keeps peak slope ``1 / (1 - margin)`` (~1.22 vs cubic smoothstep's 1.50) so neck flexion
    distributes evenly across ``[low, high]`` without concentrating vertical compression at the
    midpoint.
    """
    if high == low:
        raise ValueError("c1_flat_ramp requires low != high")
    if not (0.0 < margin < 0.5):
        raise ValueError(f"c1_flat_ramp margin must lie in (0, 0.5), got {margin!r}")
    u = np.clip((values - low) / (high - low), 0.0, 1.0)
    slope = 1.0 / (1.0 - margin)
    out = np.where(
        u < margin,
        0.5 * slope * (u * u) / margin,
        np.where(
            u > 1.0 - margin,
            1.0 - 0.5 * slope * ((1.0 - u) ** 2) / margin,
            slope * (u - 0.5 * margin),
        ),
    )
    return np.asarray(out, dtype=np.float64)


def blend_neck_delta(
    p_stand: Field,
    raw_curled: Field,
    way_curled: Field,
    out_trunk: Field,
    way_trunk: Field,
    out0_trunk: Field,
    way0_trunk: Field,
    head_pos0: Field,
    head_rot0: Field,
    head_pos: Field,
    head_rot: Field,
) -> Carried:
    """Apply a C1 SLERP neck-and-head pose delta relative to ``CURLED`` across the chest-neck span.

    At zero neck/trunk delta returns ``(raw_curled, way_curled)`` exactly; on the skull
    (``up >= 0.530`` and ``y <= -0.165``) weight is identically ``1.0`` so the skull matches
    the neck's rigid head frame with zero distortion.
    """
    up = p_stand[:, 2] - 0.90 * p_stand[:, 1]
    weight = np.asarray(
        ramp(p_stand[:, 1], *NECK_BEND_Y_RANGE) * c1_flat_ramp(up, *NECK_BEND_UP_RANGE),
        dtype=np.float64,
    )
    rot_delta = np.asarray(head_rot @ head_rot0.T, dtype=np.float64)
    rel_head0 = raw_curled - head_pos0
    rot_rel = rodrigues_slerp(rot_delta, weight, rel_head0)
    head_shift = head_pos - head_pos0
    w_col = weight[:, None]
    raw_out = np.asarray(
        raw_curled
        + (1.0 - w_col) * (out_trunk - out0_trunk)
        + w_col * head_shift
        + (rot_rel - rel_head0),
        dtype=np.float64,
    )
    rot_way = rodrigues_slerp(rot_delta, weight, way_curled)
    raw_way = np.asarray(
        rot_way + (1.0 - w_col) * (way_trunk - way0_trunk),
        dtype=np.float64,
    )
    return raw_out, raw_way


@dataclass(frozen=True)
class MeshRestCache:
    """Standing-mesh invariants cached once per mesh for repeated lying poses."""

    p: Field
    tail: Field
    limb_shares: dict[str, Field]
    tail_start: Triple
    tail_lead0: Field


@dataclass(frozen=True)
class CurledBaseCache:
    """Cached ``LYING`` trunk-and-neck base for one standing mesh ``(p, d, tail)``."""

    p: Field
    d: Field
    tail: Field
    raw_curled: Field
    way_curled: Field
    out0: Field
    way0: Field
    head_pos0: Field
    head_rot0: Field


_REST_CACHE: list[MeshRestCache] = []
_CURLED_CACHE: list[CurledBaseCache] = []


def cached_mesh_rest(
    p: Field,
    tail: Field,
    builder: Callable[[], tuple[dict[str, Field], Triple, Field]],
) -> MeshRestCache:
    """Return cached standing limb/tail geometry for ``(p, tail)``, computing once per mesh."""
    if _REST_CACHE:
        cached = _REST_CACHE[0]
        if (
            p.shape == cached.p.shape
            and tail.shape == cached.tail.shape
            and np.array_equal(p, cached.p)
            and np.array_equal(tail, cached.tail)
        ):
            return cached
    limb_shares, tail_start, tail_lead0 = builder()
    built = MeshRestCache(
        p=p.copy(),
        tail=tail.copy(),
        limb_shares=limb_shares,
        tail_start=tail_start,
        tail_lead0=tail_lead0,
    )
    _REST_CACHE[:] = [built]
    return built


def cached_curled_base(
    p: Field,
    d: Field,
    tail: Field,
    builder: Callable[[], tuple[Field, Field, Field, Field, Field, Field]],
) -> CurledBaseCache:
    """Return cached ``LYING`` trunk-and-neck base for ``(p, d, tail)``, computing once per mesh."""
    if _CURLED_CACHE:
        cached = _CURLED_CACHE[0]
        if (
            p.shape == cached.p.shape
            and d.shape == cached.d.shape
            and tail.shape == cached.tail.shape
            and np.array_equal(p, cached.p)
            and np.array_equal(d, cached.d)
            and np.array_equal(tail, cached.tail)
        ):
            return cached
    raw_curled, way_curled, out0, way0, head_pos0, head_rot0 = builder()
    built = CurledBaseCache(
        p=p.copy(),
        d=d.copy(),
        tail=tail.copy(),
        raw_curled=raw_curled,
        way_curled=way_curled,
        out0=out0,
        way0=way0,
        head_pos0=head_pos0.copy(),
        head_rot0=head_rot0.copy(),
    )
    _CURLED_CACHE[:] = [built]
    return built

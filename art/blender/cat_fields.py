"""Small vector tools on numpy arrays that the cat and her room share."""

from __future__ import annotations

import math

import numpy as np
from mathutils import Matrix

Field = np.ndarray
Triple = tuple[float, float, float]


def unit(v: Field) -> Field:
    """Normalise the last axis."""
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def ramp(x: Field, low: float, high: float) -> Field:
    """Smooth step from ``low`` to ``high``; reversed bounds fall instead of rise."""
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def waves(p: Field, seed: int, size: float, count: int = 18) -> Field:
    """Smooth scalar noise of feature ``size`` in metres with about unit spread."""
    rng = np.random.default_rng(seed)
    w = rng.normal(size=(count, 3))
    w *= (
        (2 * np.pi / size)
        * rng.uniform(0.6, 1.4, (count, 1))
        / np.linalg.norm(w, axis=1, keepdims=True)
    )
    phase = p @ w.T + rng.uniform(0, 2 * np.pi, count)
    return np.cos(phase) @ rng.normal(size=count) * math.sqrt(2 / count)


def triple(v: Field) -> Triple:
    """A point as plain floats, the way Blender's math types take it."""
    return float(v[0]), float(v[1]), float(v[2])


def curve(points: Field, at: Field) -> Field:
    """Catmull-Rom through ``points`` at parameters counted in points."""
    ends = np.concatenate([2 * points[:1] - points[1:2], points, 2 * points[-1:] - points[-2:-1]])
    i = np.minimum(at.astype(int), len(points) - 2)
    t = (at - i)[:, None]
    a, b, c, d = ends[i], ends[i + 1], ends[i + 2], ends[i + 3]
    square, cube = 2 * a - 5 * b + 4 * c - d, 3 * b - a - 3 * c + d
    return 0.5 * (2 * b + (c - a) * t + square * t**2 + cube * t**3)


def moved(matrix: Matrix, p: Field) -> Field:
    """Carry points by a 4 by 4 matrix."""
    m = np.array(matrix)
    return p @ m[:3, :3].T + m[:3, 3]

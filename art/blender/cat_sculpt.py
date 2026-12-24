"""The standing cat's base sculpt, trimmed to the proportions measured on her sheets.

The sculpt is one closed skin in metres: x to her left, y back, z up from the floor. It is not in
this repository; ``assets/cat-sources/README.md`` names the file, its hash and how it was made.
"""

from __future__ import annotations

import hashlib
import os
from itertools import pairwise
from pathlib import Path

import numpy as np
from cat_fields import Field, curve, ramp

SHA256 = "c837e3863fdb5c7775346ac4711ef0020b3336b69504882bf3e1d5942bcff824"
HEAD_GROW = 1.2  # the head's own frame against the standing cat
HEAD_AT = np.array([0.0, -0.2415, 0.3119])  # where that frame's origin stands
# By height in the head's frame, millimetres: the sculpt's midline and where the sheets have it.
_FACE_FROM = (-30.0, -14.0, -6.2, 6.5, 18.3, 24.0, 30.0, 44.0, 90.0)
_FACE_TO = (-30.0, -9.0, 1.0, 11.6, 16.8, 23.0, 29.6, 44.0, 90.0)
# How far the skin of the face moves back there: the long upper lip gives way below the nose.
_FACE_BACK = (0.0, 0.0, 3.0, 4.2, 1.2, 0.0, 0.0, 0.0, 0.0)


def load() -> tuple[Field, Field]:
    """Vertices and triangles of the pinned sculpt named by ``CAT_SCULPT``."""
    named = os.environ.get("CAT_SCULPT", "")
    path = Path(named)
    if not named or not path.is_file():
        raise RuntimeError(f"CAT_SCULPT names no file ({named!r}); the sculpt {SHA256} is private")
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != SHA256:
        raise RuntimeError(f"{path} has sha256 {found}, not {SHA256}")
    data = np.load(path)
    return data["v"].astype(float), data["f"]


def to_head(p: Field) -> Field:
    """Standing points in the head's own frame."""
    return (p - HEAD_AT) / HEAD_GROW


def head_share(p: Field) -> Field:
    """One on the skull, nought from the nape and the throat down."""
    q = to_head(p)
    return ramp(q[:, 2] - 0.96 * q[:, 1], -0.052, -0.022) * ramp(q[:, 1], 0.060, 0.030)


def _ear_line(q: Field) -> Field:
    """Height in the head's frame at which the skull would run on under an ear."""
    wide = np.clip(np.abs(q[:, 0]) - 0.010, 0, 0.045)
    return 0.0800 - 0.10 * wide - 14.0 * wide**2


def show_ears(p: Field) -> Field:
    """Where the sculpt has its own thin ears, with the skin round their feet."""
    q = to_head(p)
    wide = np.abs(q[:, 0])
    return (q[:, 2] > _ear_line(q) - 0.0030) & (wide > 0.0125) & (q[:, 1] < 0.045)


def neighbours(f: Field) -> Field:
    """Each edge of the triangles once."""
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    return np.unique(e, axis=0)


def mean(e: Field, values: Field) -> Field:
    """The average of each vertex's neighbours, for values of shape ``(n, k)``."""
    n = len(values)
    degree = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]
    total = [
        np.bincount(e[:, 0], v[e[:, 1]], n) + np.bincount(e[:, 1], v[e[:, 0]], n) for v in values.T
    ]
    return np.stack(total, axis=1) / degree


def settled(values: Field, e: Field, weight: Field, rounds: int) -> Field:
    """Draw values of shape ``(n, k)`` toward their neighbours' average where ``weight`` says."""
    inside = e[(weight[e] > 0).any(axis=1)]
    names = np.unique(inside)
    small, q, share = np.searchsorted(names, inside), values[names], weight[names][:, None]
    for _ in range(rounds):
        q = q + (mean(small, q) - q) * share
    values = values.copy()
    values[names] = q
    return values


def _drawn_shut(p: Field, e: Field, patch: Field, rounds: int) -> Field:
    """Fold the ears down onto their feet and let that skin span the skull like a drum."""
    p = p.copy()
    q = to_head(p)
    q[:, 2] = np.where(patch, _ear_line(q), q[:, 2])
    p = q * HEAD_GROW + HEAD_AT
    return settled(p, e, patch, rounds)


def _calm(p: Field, e: Field, weight: Field, rounds: int) -> Field:
    """Melt the tufts that were cast in the sculpt; limbs thin by about a millimetre."""
    for _ in range(rounds):
        p = p + 0.8 * weight[:, None] * (mean(e, p) - p)
    return p


def _face(p: Field) -> Field:
    """Bring nose, lips, chin and cheeks to where the sheets have them."""
    share = head_share(p)
    q = to_head(p)
    high = q[:, 2] * 1000
    beside = np.exp(-((q[:, 0] / 0.024) ** 4))  # the cheeks hang where they are
    front = ramp(q[:, 1], -0.006, -0.036) * share * beside
    q[:, 2] += (np.interp(high, _FACE_FROM, _FACE_TO) - high) / 1000 * front
    q[:, 1] += np.interp(high, _FACE_FROM, _FACE_BACK) / 1000 * front
    # Widest at the eyes, then the cheeks run down to a slender jaw.
    narrow = np.interp(
        high,
        (-10.0, 2.0, 12.0, 22.0, 36.0, 48.0, 70.0, 84.0),
        (0.76, 0.78, 0.82, 0.86, 0.895, 0.91, 0.91, 0.92),
    )
    q[:, 0] *= 1 + (narrow - 1) * share
    return q * HEAD_GROW + HEAD_AT


TAIL_PATH = np.array(  # the sculpt's tail from the croup to its tip
    [
        (0.000, 0.150, 0.318),
        (0.002, 0.182, 0.285),
        (0.003, 0.203, 0.244),
        (0.004, 0.216, 0.204),
        (0.009, 0.226, 0.160),
        (0.025, 0.245, 0.120),
        (0.055, 0.278, 0.094),
        (0.086, 0.324, 0.095),
    ]
)


def _along(p: Field, path: Field) -> tuple[Field, Field]:
    """The parameter of the nearest place on ``path``, counted in its points, and that place."""
    best, at, foot = np.full(len(p), 1e9), np.zeros(len(p)), np.zeros_like(p)
    for i, (a, b) in enumerate(pairwise(path)):
        d = b - a
        t = np.clip((p - a) @ d / (d @ d), 0, 1)
        spot = a + t[:, None] * d
        gap = ((p - spot) ** 2).sum(axis=1)
        nearer = gap < best
        best, at = np.where(nearer, gap, best), np.where(nearer, i + t, at)
        foot = np.where(nearer[:, None], spot, foot)
    return at, foot


def tail_path(p: Field, raw: bool = False) -> tuple[Field, Field]:
    """The middle line of the hanging tail and which points belong to it, nought to one.

    ``raw`` points come from the sculpt itself, all others from the trimmed cat.
    """
    path = curve(TAIL_PATH, np.linspace(0, len(TAIL_PATH) - 1, 29))
    path = path if raw else _body(path)
    behind = np.flatnonzero((p[:, 1] > 0.140) & (p[:, 2] > 0.055))
    for _ in range(4):
        at, foot = _along(p[behind], path)
        near = np.linalg.norm(p[behind] - foot, axis=1) < (0.026 if raw else 0.021)
        row = np.round(at[near]).astype(int)
        count = np.bincount(row, minlength=len(path))
        middle = (
            np.stack([np.bincount(row, p[behind][near, k], len(path)) for k in range(3)], axis=1)
            / np.maximum(count, 1)[:, None]
        )
        good = count > 40
        good[[0, 1, 2, 3, -1]] = False  # inside the croup there is no tail to measure
        path = np.where(good[:, None], middle, path)
        path[1:-1] = 0.25 * path[:-2] + 0.5 * path[1:-1] + 0.25 * path[2:]
    at, foot = _along(p, path)
    wide = (0.031, 0.025) if raw else (0.029, 0.022)
    share = ramp(np.linalg.norm(p - foot, axis=1), *wide) * ramp(at, 2.5, 8.0)
    return path, share * (p[:, 1] > 0.140)


def _even(path: Field) -> Field:
    path = path.copy()
    for _ in range(12):
        path[1:-1] = 0.25 * path[:-2] + 0.5 * path[1:-1] + 0.25 * path[2:]
    return path


def tail_line(p: Field) -> Field:
    """The smoothed middle line of the hanging tail from inside the croup to its tip."""
    return _even(tail_path(p)[0])


def tail_lead(p: Field) -> tuple[Field, Field]:
    """How far down the tail each point lies, nought to one, and the way to its tip from there."""
    path = tail_line(p)
    at, _ = _along(p, path)
    lead = np.gradient(path, axis=0)
    lead /= np.linalg.norm(lead, axis=1, keepdims=True)
    low = np.minimum(at.astype(int), len(path) - 2)
    return at / (len(path) - 1), lead[low] + (lead[low + 1] - lead[low]) * (at - low)[:, None]


def _tail(p: Field) -> Field:
    """Bring the tail to the girth it has under its long hair."""
    path, share = tail_path(p, raw=True)
    at, foot = _along(p, path)
    out = p - foot
    far = np.maximum(np.linalg.norm(out, axis=1), 1e-6)
    last = len(path) - 1.0
    even = _even(path)  # tufts cast in the sculpt have pushed its middle line to and fro
    low = np.minimum(at.astype(int), len(path) - 2)
    smooth = even[low] + (even[low + 1] - even[low]) * (at - low)[:, None]
    # A round tail that runs out to a point; only a little of the cast surface stays.
    girth = np.interp(at, (4.0, 9.0, 18.0, 24.0, last), (0.0158, 0.0154, 0.0138, 0.0106, 0.0035))
    girth = np.where(at > last - 1e-6, np.minimum(girth, far), girth)
    round_ = girth * (0.85 + 0.15 * np.minimum(far / 0.0165, 1.3))
    goal = smooth + out / far[:, None] * round_[:, None]
    return (
        p + (goal - p) * (share * ramp(at, 5.0, 10.0) + 0.36 * share * ramp(at, 10.0, 5.0))[:, None]
    )


def _body(p: Field) -> Field:
    """Lower the back, take in the rump and slim legs and paws."""
    p = p.copy()
    body = 1 - head_share(p)
    x, y, z = p.T
    over = np.clip((z - 0.165) / 0.205, 0, 1.4) * body
    drop = np.interp(
        y, (-0.200, -0.110, -0.030, 0.120, 0.180, 0.330), (0.0, 0.006, 0.0165, 0.0165, 0.019, 0.019)
    )
    p[:, 2] = z - drop * over
    rear = ramp(y, 0.020, 0.095) * ramp(z, 0.045, 0.110) * body
    # A slender neck lets the jaw stand clear of the chest.
    neck = np.exp(-(((z - 0.318) / 0.034) ** 2)) * ramp(y, -0.070, -0.140) * body
    p[:, 0] = x * (1 - 0.135 * rear) * (1 - 0.14 * neck)
    p[:, 1] = y - 0.011 * ramp(y, 0.0, 0.150)  # and the rump is shorter
    return p


# By height: where the sculpt's four limbs run (left x, right x, y) and where they shall stand.
_LEG_HIGH = (0.000, 0.028, 0.045, 0.065, 0.085, 0.105, 0.125, 0.150)
_FORE = np.array(
    [
        (0.0283, 0.0238, 0.0234, 0.0262, 0.0286, 0.0306, 0.0334, 0.0340),
        (-0.0395, -0.0343, -0.0348, -0.0371, -0.0389, -0.0400, -0.0418, -0.0417),
        (-0.1795, -0.1735, -0.1605, -0.1586, -0.1555, -0.1515, -0.1477, -0.1440),
        (0.0325, 0.0300, 0.0290, 0.0305, 0.0325, 0.0345, 0.0375, 0.0380),
    ]
)
_HIND = np.array(
    [
        (0.0600, 0.0567, 0.0513, 0.0458, 0.0385, 0.0385, 0.0390, 0.0380),
        (-0.0643, -0.0599, -0.0534, -0.0461, -0.0371, -0.0368, -0.0378, -0.0370),
        (0.1150, 0.1230, 0.1370, 0.1440, 0.1445, 0.1190, 0.1090, 0.0980),
        (0.0500, 0.0480, 0.0450, 0.0425, 0.0400, 0.0385, 0.0385, 0.0375),
    ]
)


_CLEFTS = (-0.0085, 0.0, 0.0085)  # beside the middle of a paw


def _limbs(p: Field) -> Field:
    """Set the paws under her, mirror the stance and take the baked fur off legs and toes."""
    p = p.copy()
    x, y, z = p.T.copy()
    _, tail = tail_path(p)
    share = ramp(z, 0.150, 0.095) * (1 - tail)
    slim = np.interp(z, (0.0, 0.026, 0.045, 0.090, 0.140), (0.88, 0.88, 1.00, 1.00, 0.98))
    p[:, 2] = z - 0.20 * z * ramp(z, 0.062, 0.026) * (1 - tail)  # paws lie flat, not as balls
    for limb, here in ((_FORE, y < -0.090), (_HIND, y > 0.030)):
        left, right, middle, stand = (np.interp(z, _LEG_HIGH, row) for row in limb)
        axis = np.where(x > np.where(z < 0.13, -0.004, 0.0), left, right)
        goal = np.sign(axis) * stand
        p[:, 0] += here * share * (goal + (x - axis) * slim - x)
        p[:, 1] += here * share * (y - middle) * (slim - 1) * 0.8
        # Three clefts part the four toes, deep in front and lost on the back of the paw.
        ahead = ramp(middle - y, 0.004, 0.016) * ramp(z, 0.034, 0.022) * here * (1 - tail)
        cleft = sum(np.exp(-((((x - axis) * slim - u) / 0.0014) ** 2)) for u in _CLEFTS)
        p[:, 1] += 0.0032 * cleft * ahead
        p[:, 2] -= 0.0022 * cleft * ahead * ramp(z, 0.006, 0.016)
    return p


def trimmed() -> tuple[Field, Field]:
    """The sculpt without its ears, calm under the coat, in the proportions of the sheets."""
    p, f = load()
    e = neighbours(f)
    p = _drawn_shut(p, e, show_ears(p), 1500)
    q = to_head(p)
    face = head_share(p) * ramp(q[:, 1], 0.004, -0.020) * ramp(q[:, 2], 0.064, 0.054)
    toes = ramp(p[:, 2], 0.040, 0.022)
    p = _calm(p, e, (1 - 0.92 * face) * (1 - 0.94 * toes), 90)
    return _limbs(_body(_tail(_face(p)))), f

"""Emma's skull: the sculpt reshaped to her proportions, with modelled lids and ears.

All points are in the head's own frame in metres: x to her left, y back, z up.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from cat_fields import Field, curve, ramp, unit
from mathutils import Matrix, Vector

SOURCES = Path(__file__).resolve().parents[2] / "assets" / "cat-sources"
HEAD_SCALE = 1.12
LID = 0.67  # from the pupil to the outer corner of the open eye, in radians on the ball
CORNER = 0.76  # and to the inner corner
# Left ear: where its front edge leaves the crown, where it ends on the cheek, and its tip.
EAR_IN = np.array([0.0138, -0.035, 0.0755])
EAR_OUT = np.array([0.0446, -0.009, 0.0525])
EAR_TIP = np.array([0.0484, -0.020, 0.1096])
# Along the midline, by height: how far the sculpt's face moves back, and how wide that reaches.
_FACE = np.array(
    [
        (0.000, 0.0000, 0.030),
        (0.012, 0.0010, 0.030),
        (0.020, 0.0040, 0.030),
        (0.028, 0.0042, 0.030),
        (0.036, 0.0028, 0.022),
        (0.040, 0.0018, 0.013),
        (0.044, 0.0006, 0.010),
        (0.048, -0.0022, 0.011),
        (0.056, -0.0048, 0.020),
        (0.064, -0.0028, 0.024),
        (0.072, -0.0010, 0.026),
        (0.078, 0.0000, 0.026),
    ]
)


def _blob(p: Field, center: tuple[float, float, float], size: tuple[float, float, float]) -> Field:
    q = (np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], axis=1) - center) / size
    return np.exp(-(q**2).sum(axis=1))


def above_ear_line(p: Field) -> Field:
    """Height in metres over the line on which the ear stands."""
    fall = (EAR_OUT[2] - EAR_IN[2]) / (EAR_OUT[0] - EAR_IN[0])
    return p[:, 2] - EAR_IN[2] - fall * (np.clip(np.abs(p[:, 0]), 0, EAR_OUT[0]) - EAR_IN[0])


def ear_share(p: Field) -> Field:
    """How far a head point belongs to an ear."""
    wide = np.abs(p[:, 0])
    on_line = ramp(above_ear_line(p), 0.0005, 0.0060) * ramp(wide, 0.0093, 0.0148)
    front = (np.stack([wide, p[:, 1], p[:, 2]], axis=1) - EAR_IN) @ _opening()
    # The shell is this deep; the skull and nape behind it are not ear.
    return on_line * ramp(front, 0.0045, 0.0015) * ramp(front, -0.0290, -0.0210)


def _opening() -> Field:
    """The way the left ear's cup faces."""
    way = unit(np.cross(EAR_OUT - EAR_IN, EAR_TIP - (EAR_IN + EAR_OUT) / 2))
    return way if way[1] < 0 else -way


def head_points(v: Field) -> Field:
    """Scale the sculpt to an adult, take off its show ears and fill the cheeks."""
    p = v.astype(float) * HEAD_SCALE
    side, up = np.sign(p[:, 0]), p[:, 2]
    show = ramp(up, 0.062, 0.074) * ramp(np.abs(p[:, 0]), 0.012, 0.024)
    root = np.stack([side * 0.027, np.full(len(p), 0.004), np.full(len(p), 0.063)], axis=1)
    p += (root + (p - root) * np.array([0.50, 0.60, 0.05]) - p) * show[:, None]
    p[:, 1] = np.where(p[:, 1] > 0.026, 0.026 + (p[:, 1] - 0.026) * 0.35, p[:, 1])
    p[:, 0] += side * 0.0125 * _blob(p, (0.034, -0.012, 0.040), (0.016, 0.022, 0.018))
    # Below the ears the sides close in towards the crown.
    p[:, 0] += side * 0.0060 * _blob(p, (0.040, -0.010, 0.050), (0.014, 0.022, 0.013))
    round_off = 0.0510 * np.sqrt(np.clip(1 - ((p[:, 2] - 0.036) / 0.051) ** 2, 0.02, 1))
    beyond = np.maximum(np.abs(p[:, 0]) - round_off, 0) * (p[:, 2] > 0.026)
    p[:, 0] -= side * 0.90 * beyond
    muzzle = np.exp(-(((p[:, 1] + 0.055) / 0.020) ** 2 + ((p[:, 2] - 0.017) / 0.014) ** 2))
    p[:, 0] *= 1.05 - 0.08 * muzzle
    p[:, 0] += side * 0.0160 * _blob(p, (0.028, -0.018, 0.010), (0.020, 0.026, 0.024))
    # Full cheeks carry the width of the face down to the level of the mouth.
    p[:, 0] += side * 0.0080 * _blob(p, (0.034, -0.012, 0.016), (0.020, 0.024, 0.013))
    # The show sculpt is flat-faced: draw nose and mouth forward, away from the eyes.
    ahead = ramp(-p[:, 1], 0.030, 0.060) * ramp(-p[:, 2], -0.050, -0.032)
    p[:, 1] -= 0.0088 * ahead
    # The nose leads and the lip and chin fall away beneath it.
    p[:, 1] += 0.0085 * ramp(-p[:, 1], 0.030, 0.055) * ramp(-p[:, 2], -0.024, -0.004)
    p[:, 0] *= 0.90 - 0.10 * ahead
    # A cat's skull is a dome above the eyes where the sphynx sculpt runs flat.
    above = np.maximum(p[:, 2] - 0.050, 0)
    dome = np.exp(-(((p[:, 1] + 0.026) / 0.026) ** 2) - (p[:, 0] / 0.036) ** 2)
    p[:, 2] += -0.04 * above + 0.0085 * dome * ramp(above, 0.0, 0.012)
    p[:, 1] -= 0.0060 * dome * ramp(above, 0.0, 0.010)
    return _open_eyes(_straight_nose(p))


def _straight_nose(p: Field) -> Field:
    """Fill the sculpt's dent between the eyes and set nose, lips and chin lower and slimmer."""
    p = p.copy()
    back, wide = (np.interp(p[:, 2], _FACE[:, 0], _FACE[:, k]) for k in (1, 2))
    front = ramp(-p[:, 1], 0.026, 0.050)
    p[:, 1] += back * np.exp(-((p[:, 0] / wide) ** 2)) * front
    snout = ramp(-p[:, 1], 0.036, 0.056) * ramp(p[:, 2], 0.044, 0.030)
    p[:, 0] *= 1 - 0.13 * snout
    # Whisker pads swell on both sides of the lip, over a chin that is broad and blunt.
    pad = _blob(p, (0.0125, -0.058, 0.0105), (0.0085, 0.013, 0.0070))
    chin = _blob(p, (0.0090, -0.050, -0.0030), (0.0090, 0.014, 0.0065))
    p[:, 0] += np.sign(p[:, 0]) * (0.0036 * pad + 0.0032 * chin)
    p[:, 1] += 0.0012 * pad  # in profile the lip stays behind the nose
    p[:, 2] -= 0.0030 * ramp(-p[:, 1], 0.026, 0.050) * ramp(p[:, 2], 0.046, 0.032)
    return _nose_pad(p)


def _nose_pad(p: Field) -> Field:
    """Smooth the sculpt's own nose away and model leather, nostrils, cleft and lips."""
    wide = np.abs(p[:, 0])
    near = np.flatnonzero((p[:, 1] < -0.038) & (wide < 0.020) & (np.abs(p[:, 2] - 0.019) < 0.018))
    x, z = p[near, 0], p[near, 2]
    gap = (x[:, None] - x[None, :]) ** 2 + (z[:, None] - z[None, :]) ** 2
    share = np.exp(-gap / 0.0036**2)
    calm = share @ p[near, 1] / share.sum(axis=1)
    hold = ramp(wide[near], 0.0135, 0.0085) * ramp(z, 0.0085, 0.0125) * ramp(z, 0.0320, 0.0265)
    p[near, 1] += (calm - p[near, 1]) * hold
    # The tip leads, two wings close it on the sides and the lip falls back beneath it.
    p[:, 1] -= 0.0030 * _blob(p, (0.0, -0.066, 0.0232), (0.0080, 0.020, 0.0048))
    p[:, 1] -= 0.0014 * _blob(p, (0.0064, -0.064, 0.0200), (0.0022, 0.020, 0.0030))
    p[:, 1] += 0.0016 * _blob(p, (0.0, -0.066, 0.0150), (0.0090, 0.020, 0.0020))
    drop = 0.80 * (wide - 0.0044)  # nostrils: commas that rise towards the cheek
    slit = np.stack([p[:, 0], p[:, 1], p[:, 2] - drop], axis=1)
    p[:, 1] += 0.0018 * _blob(slit, (0.0044, -0.066, 0.0204), (0.0024, 0.020, 0.0016))
    p[:, 1] += 0.0036 * lip_line(p, 1.2)
    return p


def lip_line(p: Field, spread: float = 1.0) -> Field:
    """One along the cleft under the nose and the two lines of the mouth it parts into."""
    wide = np.abs(p[:, 0])
    drop = p[:, 2] - (0.0120 - 0.53 * wide)
    mouth = np.exp(-((drop / (0.0010 * spread)) ** 2)) * ramp(wide, 0.0130, 0.0040)
    cleft = np.exp(-((wide / (0.0008 * spread)) ** 2)) * ramp(p[:, 2], 0.0120, 0.0130)
    cleft *= ramp(p[:, 2], 0.0180, 0.0165)
    return np.maximum(mouth, cleft) * ramp(-p[:, 1], 0.036, 0.044)


def crown() -> tuple[Field, Field]:
    """The round of the skull that the sculpt's ears used to cover."""
    a, b = np.linspace(0, np.pi, 40), np.linspace(-np.pi, np.pi, 80)
    ball = np.stack(
        [
            np.sin(a)[:, None] * np.cos(b)[None, :],
            np.sin(a)[:, None] * np.sin(b)[None, :],
            np.repeat(np.cos(a)[:, None], len(b), axis=1),
        ],
        axis=-1,
    )
    ball[..., 2] *= np.where(ball[..., 2] < 0, 0.35, 1)
    center = np.array([0, 0.006, 0.036])
    size = np.array([0.0400, 0.0330, 0.0402])
    return _shell(center + ball * size, center + ball * size * 0.90)


def _ear_width(rise: Field) -> Field:
    """Half width of an ear from its base at nought to its rounded tip at one."""
    return np.maximum((1 - rise**1.45) ** 0.64, 0.05)


def ear_place(p: Field) -> tuple[Field, Field]:
    """Place across the ear, minus one to one from inner to outer edge, and up to its tip."""
    middle, half = (EAR_IN + EAR_OUT) / 2, (EAR_OUT - EAR_IN) / 2
    rel = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], axis=1) - middle
    tall = EAR_TIP - middle
    axes = np.stack([half, tall, np.cross(half, tall)], axis=1)
    along, height, _ = np.linalg.solve(axes, rel.T)
    return along / _ear_width(np.clip(height, 0, 1)), height


def ear_inside(p: Field) -> Field:
    """One in the middle of the cup, falling to nought at its black edge."""
    across, height = ear_place(p)
    # Dark hair thins out slowly from the inner edge. The outer wall runs back so steeply that
    # a black rim of a millimetre is a hundredth of the width.
    deep = np.where(across < 0, 0.62, 0.035)
    cup = ramp(1 - np.abs(across), 0.005, deep) * ramp(1 - height, 0.03, 0.13)
    # Hair closes over the line on which the ear stands, but leaves the pocket outside open.
    foot = 0.02 - 0.14 * ramp(across, 0.0, 0.6)
    return cup * ramp(height, foot, foot + 0.18 - 0.08 * ramp(across, 0.0, 0.6))


def ear_axis(p: Field) -> Field:
    """From the wall of a cup towards its hollow middle; ``x`` counts away from the midline."""
    across, _ = ear_place(p)
    half = unit(EAR_OUT - EAR_IN)
    return unit(0.55 * _opening() - np.clip(across, -1, 1)[:, None] * half)


def _open_eyes(p: Field) -> Field:
    """Sink the sculpt's own lids below the ball; the modelled lids take their place."""
    for side, (center, radius) in zip((-1.0, 1.0), eye_centers(), strict=True):
        axes = np.array(eye_frame(side))
        q = (p - np.array(center)) @ axes
        r = np.linalg.norm(q, axis=1)
        # The cheek gives way far down, the bridge of the nose only at the very corner.
        inner = ramp(-np.arctan2(q[:, 0], q[:, 1]), 0.45, 0.90)
        held = 1 - ramp(lid_gap(q) / (1 - 0.62 * inner), 0.16, 0.66)
        held *= (1 - ramp(r, radius + 0.010, radius + 0.022)) * ramp(q[:, 1], 0.0, 0.003)
        sunk = np.minimum(r, radius + 0.0002)
        p = p + (q * ((sunk / np.maximum(r, 1e-9) - 1) * held)[:, None]) @ axes.T
    return p


def eye_centers() -> list[tuple[Vector, float]]:
    """Eyeball centre and radius per side on the scaled head, right eye first."""
    eyes = np.load(SOURCES / "head.npz")["eyes"] * HEAD_SCALE
    return [
        (Vector((x * 0.95, y + 0.0060, z + 0.0008)), float(r) * 1.01)
        for x, y, z, r in eyes.tolist()
    ]


def eye_frame(side: float) -> Matrix:
    """Axes of one eye: across to the outer corner, out through the pupil, and up."""
    out = Vector((side * 0.30, -0.95, 0.05)).normalized()
    across = Vector((side, 0, 0.0)).cross(out).cross(out) * -1
    across.normalize()
    up = across.cross(out) * (1 if side < 0 else -1)
    if up.z < 0:
        up.negate()
    tilt = Matrix.Rotation(side * math.radians(8), 3, out)
    across, up = tilt @ across, tilt @ up
    return Matrix((across, out, up)).transposed()


def lid_edges(u: Field) -> tuple[Field, Field]:
    """Upper and lower lid margin in radians over the horizontal angle ``u``."""
    s = np.clip(np.where(u < 0, -u / CORNER, u / LID), 0, 1)
    sink = 0.20 * np.where(u < 0, s, 0) ** 2.5  # the inner corner dips into the tear duct
    top = 0.350 * (1 - s**2.6) ** 0.88 - sink
    return top, -0.515 * (1 - s**2.3) ** 0.88 - sink


def lid_gap(q: Field) -> Field:
    """Angle in radians between points in an eye's own axes and its opening."""
    r = np.maximum(np.linalg.norm(q, axis=1), 1e-9)
    u = np.arctan2(q[:, 0], q[:, 1])
    w = np.arcsin(np.clip(q[:, 2] / r, -1, 1))
    top, low = lid_edges(u)
    out = np.maximum(np.maximum(w - top, low - w), 0)
    return np.hypot(out, np.maximum(np.maximum(u - LID, -u - CORNER), 0))


def eye_gap(p: Field) -> Field:
    """Angle in radians between a head point and the nearer open eye, large off the lids."""
    gap = np.full(len(p), 9.0)
    for side, (center, radius) in zip((-1.0, 1.0), eye_centers(), strict=True):
        q = (p - np.array(center)) @ np.array(eye_frame(side))
        near = (np.linalg.norm(q, axis=1) < radius + 0.006) & (q[:, 1] > 0)
        gap = np.where(near, np.minimum(gap, lid_gap(q)), gap)
    return gap


def tear_duct(p: Field, reach: float = 0.0026) -> Field:
    """One on the bare brownish skin at the inner corner of either eye, fading over ``reach``."""
    near = np.zeros(len(p))
    for side, (center, radius) in zip((-1.0, 1.0), eye_centers(), strict=True):
        corner = np.array([-np.sin(CORNER + 0.10), np.cos(CORNER + 0.10), -0.24]) * radius
        gap = p - np.array(center) - np.array(eye_frame(side)) @ corner
        near = np.maximum(near, np.exp(-((gap / reach) ** 2).sum(axis=1)))
    return near


def _shell(inner: Field, outer: Field) -> tuple[Field, Field]:
    """Close two grids of points ``(rows, columns, 3)`` into one thin solid."""
    rows, columns = inner.shape[:2]
    n = rows * columns
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(columns - 1), indexing="ij")
    a = (i * columns + j).ravel()
    quad = np.stack([a, a + columns, a + columns + 1, a + 1], axis=1)
    faces = [quad, quad[:, ::-1] + n]
    down, along = np.arange(rows) * columns, np.arange(columns)
    for rim in (down, down + columns - 1, along, along + (rows - 1) * columns):
        faces.append(np.stack([rim[:-1], rim[1:], rim[1:] + n, rim[:-1] + n], axis=1))
    q = np.concatenate(faces)
    points = np.concatenate([inner.reshape(-1, 3), outer.reshape(-1, 3)])
    return points, np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


def lids(side: float) -> list[tuple[Field, Field]]:
    """The upper and the lower lid of one eye as thin shells on the ball."""
    center, radius = eye_centers()[0 if side < 0 else 1]
    frame = np.array(eye_frame(side))
    u = np.linspace(-1.10, 1.10, 72)
    made = []
    for edge, end in zip(lid_edges(u), (1.10, -1.10), strict=True):
        t = np.linspace(0, 1, 26)[None, :]
        w = edge[:, None] * (1 - t) + end * t
        lon = np.repeat(u[:, None], 26, axis=1)
        d = np.stack([np.sin(lon) * np.cos(w), np.cos(lon) * np.cos(w), np.sin(w)], axis=-1)
        near, far = (
            (d @ frame.T) * (radius + lift) + np.array(center) for lift in (0.0001, 0.0018)
        )
        made.append(_shell(near, far))
    return made


def ear(side: float) -> tuple[Field, Field]:
    """One upright ear: a cup open to the front and side, with a rounded tip."""
    base = EAR_OUT - EAR_IN
    open_to = _opening()
    t = np.linspace(-0.30, 1.0, 54)
    a = np.linspace(-1, 1, 44) * np.pi / 2
    rise = np.clip(t, 0, 1)
    width = _ear_width(rise) * (1 + 1.5 * np.minimum(t, 0))
    depth = 0.0170 * (1 - rise) ** 0.70 + 0.0012
    middle = (EAR_IN + EAR_OUT) / 2
    spine = curve(np.array([middle, middle * 0.46 + EAR_TIP * 0.54, EAR_TIP]), rise * 2)
    spine += np.minimum(t, 0)[:, None] * (EAR_TIP - middle)
    edge = np.sin(a)[None, :, None] * base / 2
    back = -np.cos(a)[None, :, None] * open_to
    inner = spine[:, None] + edge * width[:, None, None] + back * depth[:, None, None]
    thick = 0.0016 * unit(edge / np.linalg.norm(base) * 2 + back)
    outer = inner + thick
    # Two folds rise from the bottom of the cup, the longer one along its outer side.
    for place, wide, high, end in ((0.82, 0.14, 0.0100, 0.58), (0.12, 0.17, 0.0090, 0.42)):
        fold = (
            high * np.exp(-(((a - place) / wide) ** 2))[None, :] * ramp(t, end, end - 0.35)[:, None]
        )
        inner = inner + fold[..., None] * open_to
    points, faces = _shell(inner, outer)
    return points * np.array([side, 1, 1]), faces


def head_flow(p: Field) -> Field:
    """Growth of the coat: away from the nose, and up along the ears."""
    away = unit(p - np.array([0, -0.064, 0.023]))
    on_ear = ear_share(p)[:, None]
    rise = np.stack([np.sign(p[:, 0]) * 0.20, np.full(len(p), 0.05), np.ones(len(p))], axis=1)
    # On the cheeks the coat turns back and down into the neck and stays close to the face.
    cheek = ramp(np.abs(p[:, 0]), 0.018, 0.036) * ramp(p[:, 2], 0.062, 0.045)
    back = np.array([0.0, 1.0, -0.12]) + np.array([0.0, 0.0, -0.55]) * cheek[:, None]
    pull = 0.25 + 0.95 * cheek[:, None]
    return unit(away * (1 - on_ear) + rise * on_ear * 1.2 + back * pull * (1 - on_ear))

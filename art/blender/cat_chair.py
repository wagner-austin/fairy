"""The papasan: a quilted fleece bowl pressed down under the cat, on a wrapped rattan ring."""

from __future__ import annotations

import math

import bpy
import numpy as np
from cat_coat import dyed_material, strands
from cat_fibres import Pile, scatter, shades, tufts
from cat_fields import Field, ramp, waves
from cat_materials import Mat, Triple, pbr, solid
from cat_shapes import TAU, sheet, tube

BOWL = 0.53  # radius of the sphere the seat is cut from
OPEN = math.radians(57)
TILT = math.radians(38)
DEEP = 0.140
HEART = 0.035  # how much fuller the middle of the cushion is, where she lies
FLEECE = Pile(850_000, 0.015, 0.0110, 0.0030, 1.3, 0.85, 0.45, 0.000165, 0.10)
IVORY = (0.80, 0.74, 0.63)


def _place(points: Field, center: Triple) -> Field:
    """Tip the upright bowl toward the viewer and stand it at the chair's place."""
    c, s = math.cos(TILT), math.sin(TILT)
    turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return points @ turn.T + np.array(center)


def _dome(alpha: Field, phi: Field, radius: Field | float) -> Field:
    return np.stack(
        [
            np.sin(alpha) * np.cos(phi) * radius,
            np.sin(alpha) * np.sin(phi) * radius,
            -np.cos(alpha) * radius,
        ],
        axis=1,
    )


def _plump(s: Field, phi: Field) -> Field:
    """Pad height, one on a pillow's crown and near zero in the stitched channels."""
    wobble = 0.16 * np.sin(2 * phi + 1.0) + 0.07 * np.sin(5 * phi) + 0.10 * np.sin(5 * s + 2 * phi)
    split = 0.56 + 0.035 * np.sin(3 * phi + 0.6) + 0.02 * np.sin(8 * phi)
    ring = np.abs(s - split) * OPEN * BOWL
    outer = np.abs((phi / TAU * 8 + wobble + 0.63) % 1 - 0.5)  # a full lobe lies at the front
    inner = np.abs((phi / TAU * 5 + 0.8 * wobble + 0.1) % 1 - 0.5)
    arc = np.sin(s * OPEN) * BOWL * TAU
    outer = (0.5 - outer) * arc / 8
    inner = (0.5 - inner) * arc / 5
    radial = np.where(s > split, outer, inner)
    near = np.minimum(ring * 1.25, radial)
    # Channels run out toward the rim, where the cushion is one thick roll.
    deep = 1 - 0.45 * ramp(s, 0.80, 1.0)
    return 1 - deep * (1 - np.sqrt(1 - np.exp(-((near / 0.060) ** 1.3))))


def _pad(center: Triple) -> bpy.types.Object:
    """One closed quilted cushion, from the middle of the seat over the rim to its back."""

    def shape(u: Field, v: Field) -> Field:
        phi = u * TAU
        s = np.where(v < 0.76, v / 0.76, 1.0)
        plump = _plump(np.minimum(s, 0.985), phi)
        # The outermost lobe swells over the ring, then the skin returns below it.
        front = DEEP * (0.08 + 0.92 * plump) * (1 + 0.35 * ramp(s, 0.55, 0.9))
        front = front + HEART * ramp(s, 0.70, 0.30)
        roll = np.clip((s - 0.80) / 0.20, 0, 1)
        front = front * np.sqrt(np.clip(1 - (0.72 * roll) ** 2, 0, 1))
        over = np.clip((v - 0.76) / 0.24, 0, 1)
        front = front * (1 - over) ** 0.8
        lip = (0.030 + 0.045 * plump) * np.sin(np.pi * np.clip(over * 1.35, 0, 1)) * (over > 0)
        alpha = np.maximum(s * OPEN, 1e-4) * (1 - 0.28 * np.clip((over - 0.55) / 0.45, 0, 1))
        points = _dome(alpha + lip / BOWL + roll * (0.045 + 0.055 * plump), phi, BOWL - front)
        crease = waves(points, 71, 0.16) * 0.0040 + waves(points, 72, 0.055) * 0.0022
        return _place(points * (1 + crease / BOWL)[:, None], center)

    pad = sheet("Fleece pad", shape, 720, 420, None, around=True)
    pad.data.flip_normals()  # the grid winds clockwise seen from inside the bowl
    return pad


def _press(pad: bpy.types.Object, body: bpy.types.Object, seat: Triple, center: Triple) -> None:
    """Sink the padding under the resting cat, with a soft shoulder round her outline."""
    cell = 0.006
    low = np.empty(len(body.data.vertices) * 3)
    body.data.vertices.foreach_get("co", low)
    low = low.reshape(-1, 3) + np.array(seat)
    # She has kneaded the lobe before her flat: it gives way a hand's breadth toward the viewer.
    low = np.concatenate([low + k * np.array([0, -0.02, 0.003]) for k in range(6)])
    points = np.empty(len(pad.data.vertices) * 3)
    pad.data.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    origin = low.min(axis=0)[:2] - 0.12
    size = np.ceil((low.max(axis=0)[:2] + 0.12 - origin) / cell).astype(int) + 1
    under = np.full(size, np.inf)
    ij = ((low[:, :2] - origin) / cell).astype(int)
    np.minimum.at(under, (ij[:, 0], ij[:, 1]), low[:, 2])
    hollow = np.where(np.isfinite(under), under, 9.0)
    for _ in range(3):  # close pin holes between skin vertices
        edge = np.pad(hollow, 1, constant_values=9.0)
        around = np.min([edge[2:, 1:-1], edge[:-2, 1:-1], edge[1:-1, 2:], edge[1:-1, :-2]], axis=0)
        hollow = np.where(hollow > 8, around, hollow)
    q = (points[:, :2] - origin) / cell
    reach = np.linalg.norm(points - np.array(center), axis=1)
    inside = (q > 0).all(axis=1) & (q < size - 2).all(axis=1) & (points[:, 2] < seat[2] + 0.16)
    inside &= reach < BOWL - 0.004  # the underside rests on the frame
    i = np.flatnonzero(inside)
    a = q[i].astype(int)
    ceiling = hollow[a[:, 0], a[:, 1]] - 0.004
    grid = np.zeros(size)
    np.maximum.at(grid, (a[:, 0], a[:, 1]), np.maximum(points[i, 2] - ceiling, 0))
    soft = grid.copy()
    for _ in range(90):
        edge = np.pad(soft, 1)
        spread = (edge[2:, 1:-1] + edge[:-2, 1:-1] + edge[1:-1, 2:] + edge[1:-1, :-2]) / 4
        soft = np.maximum(grid, spread * 0.985)
    f = q[i] - a
    drop = (
        soft[a[:, 0], a[:, 1]] * (1 - f[:, 0]) * (1 - f[:, 1])
        + soft[a[:, 0] + 1, a[:, 1]] * f[:, 0] * (1 - f[:, 1])
        + soft[a[:, 0], a[:, 1] + 1] * (1 - f[:, 0]) * f[:, 1]
        + soft[a[:, 0] + 1, a[:, 1] + 1] * f[:, 0] * f[:, 1]
    )
    points[i, 2] -= drop
    away = points[i] - np.array(center)
    far = np.linalg.norm(away, axis=1)
    points[i] = np.array(center) + away * np.minimum(1, (BOWL - 0.006) / far)[:, None]
    pad.data.vertices.foreach_set("co", points.ravel())
    pad.data.update()


def _wrapped(points: Field, radius: float, core: Mat, cane: Mat, turns: int) -> None:
    """A pole with a cane strip wound round it."""
    tube("Rattan pole", points, radius, core)
    n = turns * 14
    at = np.linspace(0, len(points) - 1.001, n)
    k = at.astype(int)
    here = points[k] + (points[k + 1] - points[k]) * (at - k)[:, None]
    along = points[k + 1] - points[k]
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along, np.array([0.13, 0.21, 0.97]))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(along, side)
    angle = np.arange(n) / 14 * TAU
    coil = here + (side * np.cos(angle)[:, None] + up * np.sin(angle)[:, None]) * radius
    tube("Cane wrap", coil, radius * 0.17, cane)


def _frame(center: Triple) -> None:
    core = pbr("Rattan", "wood_table", 0.5, (0.42, 0.25, 0.16), 0.9, stretch=(3, 3, 0.4))
    cane = solid("Cane", (0.115, 0.058, 0.030), 0.42)
    phi = np.linspace(0, TAU, 241)
    ring = _place(_dome(np.full(241, OPEN * 1.02), phi, BOWL + 0.022), center)
    _wrapped(ring, 0.0165, core, cane, 34)
    hoop = _place(_dome(np.full(241, OPEN * 0.94), phi, BOWL + 0.040), center)
    tube("Rattan hoop", hoop, 0.010, core)
    alpha = np.linspace(-OPEN, OPEN, 60)
    for k in range(7):
        rib = _dome(np.abs(alpha), np.where(alpha < 0, math.pi, 0) + k / 7 * math.pi, BOWL + 0.030)
        tube("Rattan rib", _place(rib, center), 0.0085, core)
    x, y, floor = center[0], center[1] + 0.05, 0.012
    belly = center[2] - BOWL - 0.030
    hub = _place(_dome(np.full(4, 0.52), np.arange(4) * TAU / 4 + 0.78, BOWL + 0.035), center)
    for (dx, dy), top in zip(((1, 1), (-1, 1), (-1, -1), (1, -1)), hub, strict=True):
        foot = np.array([x + dx * 0.36, y + dy * 0.31, floor])
        bend = (top + foot) / 2 + np.array([dx * 0.015, dy * 0.015, 0])
        t = np.linspace(0, 1, 30)[:, None]
        leg = top * (1 - t) ** 2 + bend * 2 * t * (1 - t) + foot * t**2
        _wrapped(leg, 0.0135, core, cane, 3)
    lap = np.linspace(0, TAU, 121)
    hoop = np.stack([x + 0.30 * np.cos(lap), y + 0.26 * np.sin(lap), 0 * lap + 0.17], axis=1)
    tube("Rattan stretcher", hoop, 0.0105, core)
    brace = np.stack([x + 0.2 * np.cos(lap), y + 0.17 * np.sin(lap), 0 * lap + belly], axis=1)
    tube("Rattan cradle", brace, 0.0105, core)


def build_pressed_pad(body: bpy.types.Object, seat: Triple, center: Triple) -> bpy.types.Object:
    """Build the solid quilted pad backing pressed under ``body`` at ``seat`` (no fleece)."""
    pad = _pad(center)
    _press(pad, body, seat, center)
    return pad


def papasan(center: Triple, body: bpy.types.Object, seat: Triple, seed: int) -> None:
    """Build frame, pressed pad and fleece; ``body`` is the cat's skin resting at ``seat``."""
    pad = build_pressed_pad(body, seat, center)
    backing = solid("Fleece backing", (0.62, 0.56, 0.46), 0.95)
    pad.data.materials.append(backing)
    _frame(center)
    points = np.empty(len(pad.data.vertices) * 3)
    pad.data.vertices.foreach_get("co", points)
    away = points.reshape(-1, 3) - np.array(center)
    front = np.linalg.norm(away, axis=1) < BOWL + 0.012
    roots = scatter(pad, FLEECE.count, seed + 71, 0.12 + 0.88 * front)
    wool = tufts(roots, FLEECE, seed + 72)
    t = np.linspace(0, 1, wool.shape[1])
    radius = np.tile(FLEECE.radius * (1 - 0.6 * t**2), (len(wool), 1))
    dye = shades(roots, IVORY, seed + 73)
    strands("Chair fleece", wool, radius, dyed_material("Ivory fleece"), ink=dye)

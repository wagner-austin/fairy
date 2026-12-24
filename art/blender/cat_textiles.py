"""Parametric chair upholstery, pleated drapery and patterned sofa throw."""

from __future__ import annotations

import math
from collections.abc import Callable

import bpy
from cat_furnishings import TAU, Mat, block, line, puff, rod, wash
from cat_model import Point
from mathutils import Vector


def _sheet(name: str, mat: Mat, surface: Callable[[float, float], Point], n: int, m: int) -> None:
    mesh = bpy.data.meshes.new(name)
    points = [surface(i / n, j / m) for i in range(n + 1) for j in range(m + 1)]
    faces = [(i, i + m + 1, i + m + 2, i + 1) for i in range(n * (m + 1)) if i % (m + 1) < m]
    mesh.from_pydata(points, [], faces)
    mesh.update()
    for f in mesh.polygons:
        f.use_smooth = True
    mesh.materials.append(mat)
    bpy.context.collection.objects.link(bpy.data.objects.new(name, mesh))


def papasan(wood: Mat, steel: Mat) -> float:
    """Tilt a deep tufted ring around a padded seat with a crossed base."""
    center = Vector((0.54, 0.025, 0.704))
    right = Vector((0.966, -0.259, 0))
    up = Vector((0.145, 0.541, 0.829))
    front = right.cross(up)
    textile = wash("Oat fleece", (0.8, 0.638, 0.423), 24, 0.24)
    cord = wash("Piping", (0.47, 0.302, 0.15), 14)

    def ring(a: float, r: float, d: float) -> Point:
        return tuple(center + (right * math.cos(a) + up * math.sin(a)) * r + front * d)

    for radius, depth in ((0.577, -0.068), (0.566, -0.104), (0.542, -0.138)):
        line([ring(i * TAU / 128, radius, depth) for i in range(128)], 0.021, wood, True)
    for i in range(54):
        a = i * TAU / 54
        line([ring(a, 0.56, -0.11), ring(a, 0.43, -0.187), ring(a, 0.18, -0.257)], 0.009, wood)

    def quilt(u: float, v: float) -> Point:
        a, b = u * TAU, v * TAU
        seam = abs(math.cos(6 * a)) ** 42
        gathers = 0.006 * math.sin(114 * a + 3 * math.sin(b)) * seam + 0.003 * math.sin(
            47 * a + 6 * b
        )
        r = 0.428 + (0.146 - 0.016 * seam + gathers) * math.cos(b)
        return ring(a, r, 0.024 + (0.147 - 0.046 * seam + gathers) * math.sin(b))

    _sheet("Quilted bolster", textile, quilt, 360, 64)
    for v in (0.033, 0.455):
        line([quilt(i / 360, v) for i in range(360)], 0.003, cord, True)
    cushion = puff(tuple(center - front * 0.108), (0.44, 0.44, 0.146), textile)
    cushion.rotation_euler = front.to_track_quat("Z", "Y").to_euler()
    for x in (-1, 1):
        for y in (-1, 1):
            button = center + (right * x + up * y) * 0.155 + front * 0.02
            puff(tuple(button), (0.017, 0.017, 0.017), cord)
        rod((0.54 + x * 0.467, -0.23, 0.01), (0.54 - x * 0.267, 0.154, 0.545), 0.019, steel)
        rod((0.54 + x * 0.315, 0.31, 0.01), (0.54 + x * 0.28, -0.24, 0.343), 0.018, steel)
    line(
        [
            (0.54 + 0.352 * math.cos(a / 36 * TAU), 0.25 * math.sin(a / 36 * TAU), 0.214)
            for a in range(36)
        ],
        0.016,
        steel,
        True,
    )
    puff((0.49, -0.09, 0.427), (0.429, 0.326, 0.096), textile)
    return 0.508


def drapes() -> None:
    """Hang pleats around the panes, flaring each fold toward the floor."""
    cotton = wash("Cotton", (0.84, 0.768, 0.64), 15, 0.3)
    for offset, width, sign in ((-0.69, 0.344, -1), (0.197, 0.148, 1), (1.044, 0.336, 1)):

        def pleat(u: float, v: float, x: float = offset, w: float = width, s: int = sign) -> Point:
            a = u * 36 + v * 0.82 + 2 * x
            return (
                x + (u - 0.5) * w * (1 + 0.38 * v) + s * 0.078 * math.sin(v * math.pi),
                0.716 + 0.044 * math.sin(a) + 0.012 * math.cos(2 * a),
                1.92 - v * 1.87 + 0.014 * math.sin(a),
            )

        _sheet("Pinch pleats", cotton, pleat, 120, 32)


def sofa() -> None:
    """Upholstered left return with a draped, stitched paw-print throw."""
    linen = wash("Sand linen", (0.49, 0.318, 0.179), 18, 0.14)
    block((-1.49, 0.05, 0.244), (1.61, 0.93, 0.313), linen, 0.095)
    block((-1.49, 0.392, 0.591), (1.61, 0.333, 0.65), linen, 0.138)
    block((-1.49, -0.084, 0.452), (1.46, 0.746, 0.183), linen, 0.085)
    block((-0.77, -0.012, 0.46), (0.224, 0.89, 0.404), linen, 0.096)
    cover = wash("Rose quilt", (0.73, 0.289, 0.234), 18, 0.16)
    thread = wash("Embroidery", (0.965, 0.655, 0.45))
    ink = wash("Block print", (0.09, 0.124, 0.166))

    def throw(u: float, v: float) -> Point:
        s = math.sin(36 * u + 1.8 * v)
        path = [
            (0.434, 0.938),
            (0.212, 0.896),
            (0.15, 0.601),
            (0.047, 0.566),
            (-0.406, 0.555),
            (-0.469, 0.48),
            (-0.51, 0.071),
            (-0.655, 0.021),
        ]
        t = v * (len(path) - 1)
        i = min(int(t), len(path) - 2)
        y, z = Vector(path[i]).lerp(Vector(path[i + 1]), t - i)
        return (
            -1.602 + 0.674 * u + 0.093 * v,
            y + 0.018 * s,
            z + 0.013 * s + 0.006 * math.sin(63 * u),
        )

    _sheet("Rose throw", cover, throw, 130, 126)
    for j in range(12):
        line([throw(j / 11, k / 98) for k in range(99)], 0.0024, thread)
    for j in range(4):
        for t in (0.195, 0.514, 0.815):
            x, y, z = throw(0.14 + j * 0.235, t)
            top = t == 0.514
            for dx, dz, r in (
                (0, 0, 0.024),
                (-0.027, 0.018, 0.009),
                (0, 0.032, 0.01),
                (0.027, 0.018, 0.009),
            ):
                puff(
                    (x + dx, y + (dz if top else -0.008), z + (0.008 if top else dz)),
                    (r, r if top else 0.009, 0.008 if top else r),
                    ink,
                )
    for x, y, z, angle, c in (
        (-0.987, 0.059, 0.698, -0.28, (0.68, 0.22, 0.095)),
        (-1.15, -0.094, 0.651, 0.19, (0.875, 0.633, 0.29)),
    ):
        pillow = block((x, y, z), (0.322, 0.148, 0.294), wash("Tussah", c, 9, 0.28), 0.071)
        pillow.rotation_euler = (math.radians(-18), angle, 0.22)

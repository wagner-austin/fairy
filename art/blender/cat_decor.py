"""Framed prints, window trim, reading nook and hand-finished details."""

from __future__ import annotations

import math

import bpy
import numpy as np
from bear_mesh import make_principled
from cat_furnishings import TAU, Mat, block, line, rod, wash
from cat_model import Point
from cat_surfaces import print_art, surface


def pictures(wood: Mat, brass: Mat) -> None:
    """Stepped moulding and narrow brass fillets around archival mats."""
    mount = wash("Cotton rag", (0.869, 0.773, 0.621), 52)
    dark = wash("Dark walnut", (0.107, 0.045, 0.018), 32)
    for art, x, z, w, h in (
        (16568, -1.713, 1.336, 0.466, 0.455),
        (109314, -1.147, 1.37, 0.469, 0.445),
        (28560, 1.58, 1.43, 0.478, 0.391),
    ):
        block((x, 0.842, z), (w, 0.056, h), wood, 0.008)
        block((x, 0.809, z), (w - 0.024, 0.012, h - 0.024), mount, 0.002)
        for offset, d, thick, mat in (
            (0.004, 0.793, 0.012, dark),
            (0.017, 0.791, 0.011, wood),
            (0.025, 0.789, 0.004, brass),
            (0.051, 0.799, 0.003, dark),
        ):
            for sign in (-1, 1):
                block(
                    (x + sign * (w / 2 - offset), d, z), (thick, 0.018, h - 2 * offset), mat, 0.002
                )
                block(
                    (x, d, z + sign * (h / 2 - offset)), (w - 2 * offset, 0.018, thick), mat, 0.002
                )
        print_art(art, (x, 0.799, z), w - 0.102, h - 0.102, (math.pi / 2, 0, 0))


def millwork(wood: Mat, brass: Mat) -> None:
    """Detailed skirting, cleats, pull cords, woven rug and window shelf."""
    trim = wash("Warm white lacquer", (0.86, 0.733, 0.574), 25)
    for d, h, z in ((0.075, 0.018, 0.113), (0.081, 0.011, 0.126), (0.094, 0.021, 0.016)):
        block((0, 0.834, z), (5, d, h), trim, 0.005)
    for x in (-0.546, 0.931):
        for dx, dy, w in ((0, 0.822, 0.097), (0.013, 0.803, 0.049), (-0.024, 0.793, 0.013)):
            block((x + dx, dy, 1.423), (w, 0.027, 1.41), trim, 0.005)
    for x in (-0.43, 0.006):
        for k in range(2):
            rod((x, 0.535, 0.783), (x, 0.535, 0.751 - k * 0.023), 0.014, brass)
        line(
            [
                (x, 0.79, 0.557),
                (x, 0.767, 0.593),
                (x, 0.746, 0.664),
                (x, 0.692, 0.718),
                (x, 0.623, 0.749),
                (x, 0.525, 0.767),
            ],
            0.011,
            wood,
        )
        block((x, 0.818, 0.65), (0.052, 0.025, 0.22), wood)
    for x in (-0.412, 0.853):
        for dx in (0, 0.009):
            line(
                [(x + dx, 0.782, 1.89), (x + dx, 0.775, 1.29), (x + dx - 0.011, 0.757, 1.018)],
                0.0012,
                trim,
            )
        rod((x - 0.007, 0.757, 1.019), (x - 0.007, 0.757, 0.988), 0.004, brass, 0.009)
    rug = surface("Tartan rug", "wool_boucle", (4.2, 2.68, 0.12), (0.92, 0.52, 0.36), True)
    block((0, -0.848, 0.014), (2.49, 1.16, 0.012), rug, 0.004)
    for j in range(4):
        line(
            [(-1.244, -0.273 - j * 0.009, 0.021), (1.244, -0.273 - j * 0.009, 0.021)],
            0.003,
            trim if j % 2 else wood,
        )
    for i in range(97):
        x = -1.219 + i * 0.025
        line(
            [(x, -0.28, 0.019), (x, -0.26, 0.012), (x + 0.008 * math.sin(i), -0.228, 0.007)],
            0.0018,
            trim,
        )


def pile(obj: bpy.types.Object, count: int, depth: float, tint: Point) -> None:
    """Short crimped fibres on real seat geometry with local seam compression."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    rng = np.random.default_rng(count)
    triangles = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    vertices = np.asarray([v.co[:] for v in mesh.vertices])
    normals = np.asarray([v.normal[:] for v in mesh.vertices])
    a, b, c = vertices[triangles.reshape(-1, 3)].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    idx = rng.choice(len(area), count, p=area / area.sum())
    tri = triangles.reshape(-1, 3)[idx]
    u = np.sqrt(rng.random(count))
    v = rng.random(count)
    weights = np.column_stack((1 - u, u * (1 - v), u * v))[:, :, None]
    p = (vertices[tri] * weights).sum(axis=1)
    n = (normals[tri] * weights).sum(axis=1)
    # Use both sides so the parametric winding can vary between textiles.
    n *= rng.choice((-1, 1), size=(count, 1))
    h = depth * rng.uniform(0.48, 1.34, (count, 1))
    tangent = np.cross(n, rng.normal(size=p.shape)) * 0.39
    bend = np.sin(p * 121 + np.roll(p, 1, axis=1) * 73) * 0.33
    points = np.stack(
        [
            p + h * (n * t + tangent * (t + 0.37 * math.sin(t * 7)) + bend * t * t)
            for t in (0, 0.25, 0.5, 0.75, 1)
        ],
        axis=1,
    )
    data = bpy.data.hair_curves.new("Shearling")
    data.add_curves([5] * count)
    data.attributes["position"].data.foreach_set("vector", points.ravel())
    data.attributes.new("radius", "FLOAT", "POINT").data.foreach_set(
        "value", np.tile([0.00048, 0.00041, 0.00033, 0.00025, 0.00009], count)
    )
    mat = make_principled("Brushed lambswool", tint, 0.86, sheen=0.24)
    data.materials.append(mat)
    fur = bpy.data.objects.new("Shearling", data)
    bpy.context.collection.objects.link(fur)
    fur.parent = obj


def cord(x: float, y: float, z: float, r: float, mat: Mat) -> None:
    """Inset braid around the padded edge of the window perch."""
    line(
        [
            (
                x + 0.329 * math.cos(a * TAU / 128),
                y + 0.157 * math.sin(a * TAU / 128),
                z + 0.002 * math.sin(a),
            )
            for a in range(128)
        ],
        r,
        mat,
        True,
    )

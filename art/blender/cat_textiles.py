"""Parametric chair upholstery, pleated drapery and patterned sofa throw."""

from __future__ import annotations

import math
from collections.abc import Callable

import bpy
import numpy as np
from cat_decor import pile
from cat_furnishings import TAU, Mat, block, line, puff, rod, wash
from cat_model import Point
from cat_surfaces import surface
from mathutils import Vector


def _sheet(
    name: str, mat: Mat, surface: Callable[[float, float], Point], n: int, m: int
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    points = [surface(i / n, j / m) for i in range(n + 1) for j in range(m + 1)]
    faces = [(i, i + m + 1, i + m + 2, i + 1) for i in range(n * (m + 1)) if i % (m + 1) < m]
    mesh.from_pydata(points, [], faces)
    mesh.update()
    for f in mesh.polygons:
        f.use_smooth = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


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
        seam = abs(math.cos(6 * a + 0.135 * math.sin(5 * a))) ** 25
        gathers = 0.009 * math.sin(114 * a + 3 * math.sin(b)) * seam + 0.003 * math.sin(
            47 * a + 6 * b
        )
        r = 0.428 + (0.146 - 0.016 * seam + gathers) * math.cos(b)
        return ring(a, r, 0.024 + (0.147 - 0.061 * seam + gathers) * math.sin(b))

    ring_mesh = _sheet("Quilted bolster", textile, quilt, 360, 64)
    pile(ring_mesh, 320000, 0.016, (0.79, 0.598, 0.396))
    for v in (0.033, 0.455):
        line([quilt(i / 360, v) for i in range(360)], 0.003, cord, True)
    cushion = puff(tuple(center - front * 0.108), (0.44, 0.44, 0.146), textile)
    cushion.rotation_euler = front.to_track_quat("Z", "Y").to_euler()
    _tuft(cushion)
    for j in range(9):
        line(
            [ring(i * TAU / 192, 0.554 + 0.002 * j, -0.115 + 0.009 * j) for i in range(192)],
            0.005,
            wood,
            True,
        )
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


def _tuft(cushion: bpy.types.Object) -> None:
    for v in cushion.data.vertices:
        if v.co.z > 0:
            a, b = abs(v.co.x) - 0.352, abs(v.co.y) - 0.352
            v.co.z -= 0.24 * math.exp(-38 * (a * a + b * b))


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
    linen = surface("Sand linen", "rough_linen", (3, 1.7, 1.6), (1.87, 0.811, 0.357), True)
    block((-1.49, 0.05, 0.244), (1.61, 0.93, 0.313), linen, 0.095)
    block((-1.49, 0.392, 0.591), (1.61, 0.333, 0.65), linen, 0.138)
    block((-1.49, -0.084, 0.452), (1.46, 0.746, 0.183), linen, 0.085)
    block((-0.77, -0.012, 0.46), (0.224, 0.89, 0.404), linen, 0.096)
    cover = surface("Rose quilt", "rough_linen", (2.6, 3.7, 3.9), (2.52, 0.68, 0.377), True)
    thread = wash("Embroidery", (0.965, 0.655, 0.45))

    def throw(u: float, v: float) -> Point:
        s = math.sin(31 * u + 2.7 * v + 1.8 * math.sin(7 * v + u)) + 0.37 * math.cos(63 * u + 5 * v)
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
        f = t - i
        a, b, c, d = (Vector(path[k]) for k in (max(0, i - 1), i, i + 1, min(i + 2, len(path) - 1)))
        y, z = b + f * 0.5 * (
            (c - a) + f * ((2 * a - 5 * b + 4 * c - d) + f * (3 * b - 3 * c + d - a))
        )
        return (
            -1.602 + 0.674 * u + 0.093 * v,
            y + 0.018 * s,
            z + 0.013 * s + 0.006 * math.sin(63 * u),
        )

    blanket = _sheet("Rose throw", cover, throw, 208, 384)
    _print_quilt(blanket.data, cover, 208, 384)
    blanket.modifiers.new("Turned hem", "SOLIDIFY").thickness = 0.004
    for j in range(13):
        for offset, r in ((0, 0.0029), (0.009, 0.001)):
            line([throw(j / 12 + offset, k / 126) for k in range(127)], r, thread)
    for j in range(72):
        x, y, z = throw(j / 71, 0.993)
        line(
            [
                (x, y, z),
                (x + 0.003 * math.sin(j), y - 0.014, z - 0.004),
                (x + 0.009 * math.cos(j), y - 0.046, z - 0.007),
            ],
            0.0022,
            thread,
        )
    _pillows(thread)


def _print_quilt(mesh: bpy.types.Mesh, mat: Mat, width: int, height: int) -> None:
    """Plant dye motifs in cloth coordinates so folds carry the entire design."""
    u, v = np.meshgrid(np.linspace(0, 1, width + 1), np.linspace(0, 1, height + 1), indexing="ij")
    u, v = u.ravel(), v.ravel()
    pattern = np.column_stack((np.ones_like(u), np.ones_like(u), np.ones_like(u), np.zeros_like(u)))
    pattern[np.cos(u * math.tau * 12) > 0.73] = (0.96, 0.67, 0.48, 0.62)
    row = np.floor(v * 11)
    x = (u * 5 + row * 0.5) % 1 - 0.5
    y = (v * 11) % 1 - 0.5
    kind = (np.floor(u * 5 + row * 0.5) + row) % 3
    paw = (x / 0.154) ** 2 + ((y - 0.058) / 0.115) ** 2 < 1
    for k in (-1.5, -0.5, 0.5, 1.5):
        paw |= ((x - k * 0.114) / 0.051) ** 2 + ((y + 0.137 - 0.047 * k * k) / 0.061) ** 2 < 1
    pattern[paw & (kind == 0)] = (0.052, 0.095, 0.146, 0.87)
    # Block-printed tabby faces with ear triangles and a white bib.
    head = ((x / 0.296) ** 2 + (y / 0.22) ** 2 < 1) | (
        (np.abs(x) < 0.274)
        & (np.abs(x) > 0.088)
        & (y < 0)
        & (y > -0.37 + 2 * np.abs(np.abs(x) - 0.224))
    )
    cat = head & (kind == 1)
    pattern[cat] = (0.485, 0.214, 0.083, 0.95)
    pattern[cat & (np.abs(x) < 0.041 + 0.6 * np.maximum(0, y))] = (0.97, 0.828, 0.611, 1.0)
    pattern[
        cat
        & (
            ((np.abs(x) - 0.121) ** 2 + (y + 0.025) ** 2 < 0.0018)
            | (x * x + (y - 0.065) ** 2 < 0.0014)
        )
    ] = (0.017, 0.012, 0.009, 1)
    bloom = (np.hypot(x, y) < 0.156 + 0.064 * np.cos(6 * np.arctan2(y, x))) & (kind == 2)
    pattern[bloom] = (0.84, 0.215, 0.089, 0.92)
    pattern[bloom & (np.hypot(x, y) < 0.068)] = (0.987, 0.72, 0.275, 1)
    mesh.color_attributes.new(
        name="Block print", type="FLOAT_COLOR", domain="POINT"
    ).data.foreach_set("color", pattern.ravel())
    tree = mat.node_tree
    dye = tree.nodes.new("ShaderNodeAttribute")
    dye.attribute_name = "Block print"
    mix = tree.nodes.new("ShaderNodeMixRGB")
    base = tree.nodes["Principled BSDF"].inputs["Base Color"]
    tree.links.new(base.links[0].from_socket, mix.inputs[1])
    tree.links.new(dye.outputs["Color"], mix.inputs[2])
    tree.links.new(dye.outputs["Alpha"], mix.inputs[0])
    tree.links.new(mix.outputs[0], base)


def _pillows(thread: Mat) -> None:
    for x, y, z, angle in (
        (-0.987, 0.059, 0.698, -0.28),
        (-1.15, -0.094, 0.651, 0.19),
    ):
        cloth = (
            surface("Tussah", "quatrefoil_jacquard_fabric", (0.82, 0.28, 0.77), (1.3, 28, 4), True)
            if angle < 0
            else surface("Herringbone", "wool_boucle", (0.68, 0.26, 0.65), (1.02, 0.83, 0.49), True)
        )

        def pillow(u: float, v: float, side: float) -> Point:
            a, b = 2 * u - 1, 2 * v - 1
            lift = max(0, (1 - a * a) * (1 - b * b)) ** 0.41
            crease = (
                0.005 * math.sin(32 * a + 6 * b) * abs(b) ** 6
                + 0.004 * math.cos(40 * b + 3 * a) * abs(a) ** 5
            )
            return (
                0.169 * a * (1 + 0.037 * b * b),
                side * (0.086 * lift + crease),
                0.148 * b * (1 + 0.041 * a * a),
            )

        for side in (-1.0, 1.0):
            panel = _sheet("Toss cushion", cloth, lambda u, v, k=side: pillow(u, v, k), 52, 52)
            panel.rotation_euler = (math.radians(-17), angle, 0.23)
            panel.location = (x, y, z)
        for k in (0.0, 1.0):
            for vertical in (True, False):
                coords = [
                    pillow(k, i / 42, 0) if vertical else pillow(i / 42, k, 0) for i in range(43)
                ]
                line(
                    [
                        tuple(panel.rotation_euler.to_matrix() @ Vector(p) + Vector((x, y, z)))
                        for p in coords
                    ],
                    0.0028,
                    thread,
                )
        for sign in (-1, 1):
            puff((x + sign * 0.008, y - 0.086, z), (0.009, 0.006, 0.011), thread)

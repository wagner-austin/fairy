"""Cat cross sections in the square profile study, with depth running away from camera."""

from __future__ import annotations

import math
from functools import partial

import bmesh
import bpy
import numpy as np
from bear_mesh import H, _add_part, _remeshed
from mathutils import Vector

Point = tuple[float, float, float]
Section = tuple[float, float, float, float, float]
HEIGHT = 1240


def position(x: float, y: float, row: float) -> Point:
    """Convert landmark, depth and image row into Bear studio height units."""
    return ((x - 1024) / HEIGHT, y / HEIGHT, (1660 - row) / HEIGHT)


def landmark(yaw: float, x: float, y: float, row: float) -> Point:
    """Place a feature relative to the turned skull."""
    return position(
        351 + x * math.cos(yaw) - y * math.sin(yaw), x * math.sin(yaw) + y * math.cos(yaw), row
    )


def _loft(bm: bmesh.types.BMesh, sections: list[Section], vertical: bool) -> None:
    # Interpolate the radii along the spine or a limb before joining the sections.
    keys = np.asarray(sections)
    rings = []
    for j in range(len(keys) - 1):
        a, b, c, d = keys[max(0, j - 1)], keys[j], keys[j + 1], keys[min(j + 2, len(keys) - 1)]
        for k in range(5 if j == len(keys) - 2 else 4):
            t = k / 4
            x, y, z, r, w = b + (t / 2) * (
                (c - a) + t * ((2 * a - 5 * b + 4 * c - d) + t * (3 * b - 3 * c + d - a))
            )
            ring = []
            for i in range(40):
                angle = math.tau * i / 40
                u = r * math.cos(angle)
                p = position(x + u * vertical, y + w * math.sin(angle), z + u * (not vertical))
                ring.append(bm.verts.new(Vector(p) * H))
            rings.append(ring)
    for i in range(1, len(rings)):
        for m in range(40):
            bm.faces.new((rings[i - 1][m - 1], rings[i - 1][m], rings[i][m], rings[i][m - 1]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))


def _paw(bm: bmesh.types.BMesh, x: float, y: float) -> None:
    _add_part(bm, position(x, y, 1626), (0.044, 0.042, 0.029))
    for j in (-1.5, -0.5, 0.5, 1.5):
        _add_part(bm, position(x - 44 + 6 * j * j, y + 22 * j, 1628), (0.027, 0.012, 0.027))


def _stand(bm: bmesh.types.BMesh) -> None:
    _loft(
        bm,
        [
            (412, 0, 953, 14, 12),
            (448, 0, 938, 103, 96),
            (551, 0, 938, 201, 159),
            (699, 0, 976, 238, 181),
            (813, 0, 985, 241, 177),
            (939, 0, 975, 241, 166),
            (1088, 0, 973, 241, 161),
            (1225, 0, 978, 233, 177),
            (1381, 0, 979, 201, 168),
            (1491, 0, 974, 142, 116),
            (1548, 0, 980, 24, 25),
        ],
        False,
    )
    for near in (True, False):
        s = -1 if near else 1
        x = 701 if near else 580
        y = 114 * s
        _loft(
            bm,
            [
                (651, 42 * s, 811, 46, 33),
                (665, 98 * s, 956, 136, 77),
                (x - 6, 114 * s, 1102, 112, 79),
                (x + 25, y, 1237, 77, 63),
                (x + 24, y, 1304, 62, 52),
                (x + 9, y, 1458, 43, 43),
                (x + 1, y, 1554, 41, 39),
                (x - 16, y, 1614, 44, 44),
                (x - 20, y, 1634, 21, 22),
            ],
            True,
        )
        _paw(bm, x - 21, y)
        x = 1415 if near else 1260
        _loft(
            bm,
            [
                (1330, s * 44, 852, 64, 38),
                (x - 43, s * 91, 955, 142, 88),
                (x - 56, s * 109, 1074, 160, 97),
                (x - 64, y, 1197, 134, 90),
                (x - 13, y, 1296, 97, 74),
                (x + 72, y, 1387, 70, 56),
                (x + 106, y, 1429, 49, 46),
                (x + 106, y, 1469, 40, 39),
                (x + (56 if near else 7), y, 1590, 42, 37),
                (x + (36 if near else -24), y, 1631, 40, 29),
            ],
            True,
        )
        _paw(bm, x + (42 if near else -22), y)


def _rest(bm: bmesh.types.BMesh) -> None:
    _loft(
        bm,
        [
            (424, 0, 938, 55, 65),
            (519, 0, 911, 157, 164),
            (611, 0, 945, 209, 179),
            (719, 0, 965, 220, 196),
            (846, 0, 984, 214, 214),
            (973, -12, 988, 211, 211),
            (1143, -23, 1002, 212, 208),
            (1292, -42, 997, 118, 135),
        ],
        False,
    )
    _add_part(bm, position(1174, -37, 1006), (0.197, 0.193, 0.172))
    _add_part(bm, position(1056, -179, 1060), (0.217, 0.104, 0.111))
    _add_part(bm, position(570, 0, 998), (0.179, 0.157, 0.155))
    for s in (-1, 1):
        _add_part(bm, position(465, s * 96, 1124), (0.159, 0.052, 0.059))
        _add_part(bm, position(310, s * 96, 1149), (0.062, 0.049, 0.04))


def _ear(u: Vector) -> Vector:
    t = (u.z + 1) / 2
    return Vector((u.x + 1.06 * min(u.x, 0) ** 2, u.y * (1.59 - 1.34 * t), u.z))


def skin(rest: bool, yaw: float) -> bpy.types.Object:
    """Unite shoulder blades, legs, rib cage, neck and jaw into a groomable skin."""
    bm = bmesh.new()
    if rest:
        _rest(bm)
    else:
        _stand(bm)
    _loft(
        bm,
        [
            (402, 0, 552, 49, 56),
            (422, 0, 620, 120, 104),
            (468, 0, 713, 191, 129),
            (519, 0, 815, 196, 143),
            (560, 0, 943, 172, 153),
            (604, 0, 1040, 123, 115),
            (625, 0, 1124, 51, 52),
        ],
        True,
    )
    face = partial(landmark, yaw)
    turn = math.degrees(yaw)
    _add_part(bm, face(2, 0, 655), (0.133, 0.141, 0.12), (0, 0, turn))
    _add_part(bm, face(-101, 0, 722), (0.074, 0.073, 0.069), (0, 19, turn))
    _add_part(bm, face(-117, 0, 786), (0.05, 0.048, 0.036), (0, 0, turn))
    _add_part(bm, face(-153, 0, 699), (0.026, 0.032, 0.055), (0, 28, turn))
    for s in (-1, 1):
        _add_part(bm, face(-44, 73 * s, 695), (0.079, 0.077, 0.073), (0, 0, turn))
        _add_part(bm, face(-136, 36 * s, 764), (0.046, 0.046, 0.039), (0, 0, turn))
        _add_part(
            bm, face(-17, 119 * s, 512), (0.04, 0.067, 0.092), (-21 * s, -8, turn - 34 * s), _ear
        )
    obj = _remeshed(bm, "Emma")
    if rest:
        smooth = obj.modifiers.new("Shoulder transition", "SMOOTH")
        smooth.factor, smooth.iterations = 0.71, 18
        group = obj.vertex_groups.new(name="Scruff")
        group.add([v.index for v in obj.data.vertices if v.co.x > -0.145], 1.0, "REPLACE")
        smooth.vertex_group = group.name
        bpy.ops.object.modifier_apply(modifier=smooth.name)
    for v in obj.data.vertices:
        row = 1660 - v.co.z * HEIGHT / H
        if not rest:
            v.co.y *= 1 - 0.118 * max(0, min(1, (row - 747) / 180))
            if row > 1180 and v.co.x > 0:
                v.co.y *= 1 + 0.34 * min(1, (row - 1180) / 200)
        v.co.z = max(v.co.z, (0.37 if rest else 0.003) * H)
    return obj


def tail(rest: bool) -> bpy.types.Object:
    """Taper from the sacrum toward a rounded tip."""
    bm = bmesh.new()
    if rest:
        for j in range(58):
            t = j / 57
            a = 4.43 * t - 0.29
            center = position(
                912 + 460 * math.cos(a),
                -22 - 278 * math.sin(a),
                1142 - 160 * (1 - t) ** 5 - 56 * t**8,
            )
            _add_part(bm, center, (0.036 - 0.012 * t,) * 3)
    else:
        _loft(
            bm,
            [
                (1344, 0, 940, 33, 36),
                (1442, 0, 881, 41, 40),
                (1537, 5, 937, 64, 37),
                (1597, 8, 1020, 93, 34),
                (1654, 12, 1186, 100, 33),
                (1712, -5, 1311, 63, 31),
                (1790, -51, 1376, 38, 30),
                (1860, -121, 1408, 29, 28),
                (1922, -195, 1416, 23, 23),
                (1957, -242, 1420, 4, 4),
            ],
            False,
        )
    return _remeshed(bm, "Tail")

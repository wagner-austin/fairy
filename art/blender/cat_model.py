"""Facial features and assembly for the standing and reclining seal point."""

from __future__ import annotations

import math
from functools import partial

import bpy
from bear_mesh import H, make_principled
from cat_anatomy import Point, landmark, skin, tail
from cat_coat import coat
from cat_pigment import Pigment
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def oval(
    name: str, center: Point, radii: Point, material: bpy.types.Material, tilt: float = 0
) -> bpy.types.Object:
    """Smooth ellipsoid with radii expressed in fractions of studio height."""
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=48, ring_count=32, location=Vector(center) * H, rotation=(0, tilt, 0)
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = Vector(radii) * H
    obj.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return obj


def _line(points: list[Point], radius: float, mat: bpy.types.Material) -> None:
    curve = bpy.data.curves.new(mat.name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 12
    curve.bevel_depth = radius * H
    spl = curve.splines.new("BEZIER")
    spl.bezier_points.add(len(points) - 1)
    for i, (bp, point) in enumerate(zip(spl.bezier_points, points, strict=True)):
        bp.co = Vector(point) * H
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = 1 - 0.85 * (i / (len(points) - 1)) ** 2
    curve.materials.append(mat)
    bpy.context.collection.objects.link(bpy.data.objects.new(mat.name, curve))


def _opening(u: float, v: float) -> float:
    """Upper lid covers part of the iris. The outer canthus sits slightly higher."""
    return v * (16 if v > 0 else 26) * (1 - 0.37 * u * u) + 3.5 * u


def _eyes(s: int, yaw: float) -> None:
    face = partial(landmark, yaw)
    eye = make_principled("Cornea", (0.06, 0.12, 0.15), 0.09, coat=0.025)
    tree = eye.node_tree
    tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.085
    attr = tree.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Iris"
    tree.links.new(attr.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    lid = make_principled("Lid", (0.015, 0.008, 0.006), 0.52)
    points = []
    colors = []
    faces = []
    steps = 128
    for j in range(41):
        r = j / 40
        for i in range(steps):
            a = math.tau * i / steps
            u = r * math.cos(a)
            v = r * math.sin(a)
            # Continuous convex cornea under a tilted almond-shaped opening.
            lateral = u * 33
            up = _opening(u, v)
            point = face(-138 - 14 * (1 - r * r) + 0.39 * lateral, s * (77 + lateral), 647 - up)
            points.append(Vector(point) * H)
            radius = math.hypot(lateral / 28, (up - 1) / 26)
            glint = (0.67 - 0.59 * v) * (0.81 + 0.094 * math.sin(57 * a) + 0.1 * math.cos(39 * a))
            glow = glint * max(0.14, min(1, (1 - radius) * 4))
            if math.hypot(lateral / 14, (up - 2) / 16) < 1:
                color = (0.002, 0.002, 0.003, 1)
            elif radius > 0.94 or r > 0.95:
                color = (0.018, 0.014, 0.012, 1)
            else:
                color = (0.161 * glow, 0.246 * glow, 0.333 * glow, 1)
            colors.append(color)
            if j:
                k = j * steps + i
                h = j * steps + (i + 1) % steps
                quad = (k - steps, k, h, h - steps)
                faces.append(quad if s < 0 else quad[::-1])
    mesh = bpy.data.meshes.new("Iris and pupil")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    iris = mesh.color_attributes.new(name="Iris", type="FLOAT_COLOR", domain="POINT")
    for entry, rgb in zip(iris.data, colors, strict=True):
        entry.color = rgb
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(eye)
    bpy.context.collection.objects.link(bpy.data.objects.new("Eye", mesh))
    for side in (-1, 1):
        arc = []
        for step in range(25):
            a = side * math.pi * step / 24
            u = math.cos(a)
            v = math.sin(a)
            z = _opening(u, v)
            arc.append(face(-138 + 0.39 * u * 33, s * (77 + 33 * u), 647 - z))
        _line(arc, 0.0034 if side > 0 else 0.00175, lid)


def _features(yaw: float) -> None:
    face = partial(landmark, yaw)
    ink = make_principled("Nose leather", (0.008, 0.004, 0.003), 0.57)
    ink.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.14
    whisker = make_principled("Whisker", (0.75, 0.641, 0.492), 0.53)
    for s in (-1, 1):
        _eyes(s, yaw)
        for i in range(9):
            _line(
                [
                    face(-178 + (i % 3) * 7, s * (39 + 13 * (i % 3)), 748 + i * 4),
                    face(-193 + i * 6, s * (109 + 8 * i), 726 + 9 * i + 6 * math.sin(i * 4.4 + s)),
                    face(-127 + i * 19, s * (302 - 12 * i + 17 * math.cos(i * 8)), 745 + 25 * i),
                ],
                0.00017,
                whisker,
            )
        for i in range(3):
            _line(
                [
                    face(-125, s * 87, 623),
                    face(-155, s * (112 + 20 * i), 573),
                    face(-176, s * (136 + 14 * i), 553 + i * 22),
                ],
                0.000095,
                whisker,
            )
        _line(
            [
                face(-204, 0, 757),
                face(-199, 0, 784),
                face(-182, s * 32, 795),
                face(-155, s * 64, 788),
            ],
            0.00071,
            ink,
        )
        nostril = oval(
            "Nostril",
            face(-199, 12 * s, 744),
            (0.004, 0.005, 0.0029),
            make_principled("Naris", (0.001, 0.0004, 0.0003), 0.96),
        )
        nostril.rotation_euler.z = yaw
    nose = oval("Nose", face(-183, 0, 742), (0.017, 0.024, 0.014), ink)
    nose.rotation_euler.z = yaw
    for v in nose.data.vertices:
        v.co.y *= 0.83 + 0.46 * v.co.z


def build_cat(strands: int, rest: bool, yaw: float, pigment: Pigment | None) -> bpy.types.Object:
    """Bind both grooms and verify that the moving tail meets the rump."""
    previous = set(bpy.context.scene.objects)
    obj = skin(rest, yaw)
    tail_count = strands // 10
    coat(obj, strands - tail_count, False, yaw, pigment)
    _features(yaw)
    brush = tail(rest)
    deps = bpy.context.evaluated_depsgraph_get()
    if not BVHTree.FromObject(obj, deps).overlap(BVHTree.FromObject(brush, deps)):
        raise ValueError("Tail does not meet the haunch")
    coat(brush, tail_count, True, yaw, pigment)
    root = bpy.data.objects.new("Cat pose", None)
    for part in set(bpy.context.scene.objects) - previous:
        part.parent = root
    bpy.context.collection.objects.link(root)
    return root

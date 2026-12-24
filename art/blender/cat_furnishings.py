"""Furniture joinery, botanical shapes and brushed surfaces for the window seat."""

from __future__ import annotations

import math

import bpy
from bear_mesh import make_principled
from cat_model import Point
from cat_surfaces import print_art, surface
from mathutils import Vector

Mat = bpy.types.Material
TAU = math.tau


def wash(name: str, color: Point, scale: float = 7, sheen: float = 0) -> Mat:
    """Layer pigment mottling and fine surface relief in local coordinates."""
    mat = make_principled(name, color, 0.68, sheen=sheen)
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 5
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    for stop, gain, pos in zip(ramp.color_ramp.elements, (0.75, 1.22), (0.27, 0.72), strict=True):
        stop.color = (*(v * gain for v in color), 1)
        stop.position = pos
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    facing = tree.nodes.new("ShaderNodeLayerWeight")
    pigment = tree.nodes.new("ShaderNodeValToRGB")
    pigment.color_ramp.elements[0].position = 0.68
    pigment.color_ramp.elements[0].color = (1, 1, 1, 1)
    pigment.color_ramp.elements[1].color = (0.18, 0.12, 0.09, 1)
    edge = tree.nodes.new("ShaderNodeMixRGB")
    edge.blend_type = "MULTIPLY"
    edge.inputs[0].default_value = 1
    tree.links.new(facing.outputs["Facing"], pigment.inputs[0])
    tree.links.new(ramp.outputs[0], edge.inputs[1])
    tree.links.new(pigment.outputs[0], edge.inputs[2])
    tree.links.new(edge.outputs[0], shader.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.11
    bump.inputs["Distance"].default_value = 0.006
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], shader.inputs["Normal"])
    return mat


def block(loc: Point, size: Point, mat: Mat, bevel: float = 0.008) -> bpy.types.Object:
    """A chamfered board, frame or fabric panel."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = mat.name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = obj.modifiers.new("Rounded edge", "BEVEL")
    mod.width, mod.segments = bevel, 5
    obj.data.materials.append(mat)
    mod.harden_normals = True
    obj.modifiers.new("Smooth normals", "WEIGHTED_NORMAL")
    return obj


def rod(a: Point, b: Point, r: float, mat: Mat, top: float | None = None) -> bpy.types.Object:
    """Tapered solid from a to b with a rounded lip."""
    vec = Vector(b) - Vector(a)
    bpy.ops.mesh.primitive_cone_add(
        vertices=48,
        radius1=r,
        radius2=top if top else r,
        depth=vec.length,
        location=(Vector(a) + Vector(b)) / 2,
    )
    obj = bpy.context.object
    obj.name = mat.name
    obj.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(mat)
    mod = obj.modifiers.new("Lip", "BEVEL")
    mod.width, mod.segments = min(0.004, r * 0.18), 3
    return obj


def puff(loc: Point, size: Point, mat: Mat) -> bpy.types.Object:
    """Ellipsoid with local axes for shaped fabric or foliage."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, location=loc)
    obj = bpy.context.object
    obj.name = mat.name
    obj.scale = size
    obj.data.materials.append(mat)
    for f in obj.data.polygons:
        f.use_smooth = True
    return obj


def line(points: list[Point], r: float, mat: Mat, loop: bool = False) -> None:
    """Pipe a seam or bend an armature along exact 3D samples."""
    cu = bpy.data.curves.new(mat.name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 2
    spline = cu.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for p, co in zip(spline.points, points, strict=True):
        p.co = (*co, 1)
    spline.use_cyclic_u = loop
    cu.materials.append(mat)
    bpy.context.collection.objects.link(bpy.data.objects.new(mat.name, cu))


def table(wood: Mat, brass: Mat) -> None:
    """Low walnut table, bound books and the glazed blue handled tumbler."""
    for x in (-0.607, 0.607):
        for y in (-1.139, -0.701):
            rod((x, y, 0.02), (x, y, 0.17), 0.032, wood, 0.051)
    block(
        (0, -0.92, 0.19),
        (1.46, 0.63, 0.092),
        surface("Oiled walnut", "wood_table", (0.63, 0.39, 0.16), (1.36, 1.22, 1.06)),
        0.028,
    )
    paper = wash("Paper", (0.71, 0.56, 0.34))
    for x, y, angle, c in (
        (-0.24, -0.91, 0.33, (0.38, 0.113, 0.067)),
        (0.29, -0.93, -0.32, (0.018, 0.035, 0.082)),
    ):
        cloth = wash("Linen binding", c)
        for dz, w, d, t, mat in (
            (0.035, 0.339, 0.224, 0.05, paper),
            (0.009, 0.36, 0.24, 0.011, cloth),
            (0.063, 0.36, 0.24, 0.011, cloth),
            (0.07, 0.27, 0.16, 0.003, brass),
            (0.072, 0.263, 0.153, 0.003, cloth),
        ):
            block((x, y, 0.236 + dz), (w, d, t), mat, 0.007).rotation_euler.z = angle

        def detail(
            a: float, b: float, h: float, cx: float = x, cy: float = y, theta: float = angle
        ) -> Point:
            return (
                cx + a * math.cos(theta) - b * math.sin(theta),
                cy + a * math.sin(theta) + b * math.cos(theta),
                0.236 + h,
            )

        for i in range(6):
            block(
                detail(0.0, -0.112, 0.017 + i * 0.0067), (0.323, 0.001, 0.001), wood, 0.0004
            ).rotation_euler.z = angle
        block(
            detail(-0.172, 0, 0.036), (0.021, 0.238, 0.064), cloth, 0.009
        ).rotation_euler.z = angle
        print_art(27992 if x > 0 else 16568, detail(0.0, 0, 0.074), 0.25, 0.145, (0, 0, angle))
        for i in (-1, 1):
            for j in (-1, 1):
                block(
                    detail(i * 0.157, j * 0.096, 0.072), (0.024, 0.014, 0.002), brass, 0.001
                ).rotation_euler.z = angle
        bpy.ops.object.text_add(location=detail(0.0, -0.096, 0.074), rotation=(0, 0, angle))
        label = bpy.context.object
        label.data.body = "L A   G R A N D E   J A T T E" if x > 0 else "N Y M P H É A S"
        label.data.align_x = "CENTER"
        label.data.size = 0.016
        label.data.extrude = 0.0006
        label.data.materials.append(brass)
    _tumbler(brass)


def _tumbler(brass: Mat) -> None:
    x, y = -0.29, -0.88
    blue = make_principled("Lake glaze", (0.048, 0.23, 0.38), 0.27, coat=0.72)
    rod((x, y, 0.31), (x, y, 0.507), 0.061, blue, 0.069)
    for z, r in ((0.318, 0.059), (0.493, 0.068), (0.515, 0.072), (0.521, 0.067)):
        line(
            [
                (x + r * math.cos(i * TAU / 64), y + r * math.sin(i * TAU / 64), z)
                for i in range(64)
            ],
            0.002,
            brass,
            True,
        )
    for j in range(18):
        a = j * TAU / 18
        line(
            [
                (
                    x + (0.061 + 0.007 * k / 10) * math.cos(a),
                    y + (0.061 + 0.007 * k / 10) * math.sin(a),
                    0.321 + 0.017 * k,
                )
                for k in range(11)
            ],
            0.0017,
            blue,
        )
    rod((x, y, 0.504), (x, y, 0.518), 0.072, brass)
    rod((x, y, 0.517), (x, y, 0.522), 0.066, blue)
    rod((x, y, 0.522), (x + 0.018, y, 0.611), 0.006, brass)
    line(
        [
            (
                x - 0.06 - 0.058 * math.sin(i * math.pi / 30),
                y,
                0.413 + 0.054 * math.cos(i * math.pi / 30),
            )
            for i in range(31)
        ],
        0.011,
        blue,
    )

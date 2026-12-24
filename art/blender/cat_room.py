"""Window, reading lamp and velvet seat for evaluating Emma under mixed light."""

from __future__ import annotations

import math
import random

import bpy
from bear_mesh import make_principled
from cat_model import Point


def _block(loc: Point, size: Point, mat: bpy.types.Material, bevel: float = 0.004) -> None:
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    edge = obj.modifiers.new("Soft edge", "BEVEL")
    edge.width, edge.segments = bevel, 4
    obj.data.materials.append(mat)


def _lit(name: str, color: Point, power: float) -> bpy.types.Material:
    mat = make_principled(name, color, 0.65)
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = power
    return mat


def _window(wood: bpy.types.Material) -> None:
    rng = random.Random(2711)
    dusk = _lit("Dusk", (0.008, 0.032, 0.107), 0.76)
    _block((-0.34, 0.62, 0.42), (1.17, 0.04, 0.86), dusk)
    lights = [_lit("Honey", (1, 0.52, 0.13), 7), _lit("Ice", (0.38, 0.75, 1), 3)]
    for _ in range(60):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=12,
            ring_count=8,
            radius=rng.uniform(0.001, 0.006),
            location=(rng.uniform(-0.69, 0.15), 0.56, rng.uniform(0.08, 0.55)),
        )
        bpy.context.object.data.materials.append(rng.choice(lights))
    for x in (-0.49, -0.22, 0.05):
        _block((x, 0.353, 0.375), (0.016, 0.035, 0.75), wood)
    for z in (0.096, 0.4):
        _block((-0.33, 0.35, z), (0.92, 0.046, 0.019), wood)
    _block((-0.33, 0.33, 0.088), (0.94, 0.101, 0.024), wood)


def _books() -> None:
    paper = make_principled("Deckle", (0.62, 0.43, 0.23), 0.87)
    foil = make_principled("Gilt", (0.8, 0.47, 0.1), 0.29)
    foil.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.56
    for i, (x, width, color) in enumerate(
        (
            (-0.34, 0.29, (0.04, 0.125, 0.111)),
            (-0.32, 0.258, (0.182, 0.025, 0.018)),
            (-0.35, 0.23, (0.03, 0.054, 0.102)),
        )
    ):
        z = 0.024 + 0.048 * i
        binding = make_principled("Cloth", color, 0.63, sheen=0.16)
        _block((x, 0.14, z), (width - 0.013, 0.14, 0.039), paper)
        for edge in (-1, 1):
            _block((x, 0.14, z + edge * 0.021), (width, 0.15, 0.006), binding)
        _block((x, 0.068, z), (width, 0.018, 0.048), binding, 0.008)
        for inset in (0.024, 0.03, width - 0.024, width - 0.03):
            _block((x - width / 2 + inset, 0.0588, z), (0.002, 0.001, 0.036), foil)


def _lamp() -> None:
    brass = make_principled("Brass", (0.49, 0.228, 0.059), 0.25)
    brass.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.82
    for z, radius, height in (
        (0.011, 0.081, 0.022),
        (0.029, 0.044, 0.014),
        (0.184, 0.008, 0.33),
        (0.24, 0.019, 0.038),
    ):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=64, radius=radius, depth=height, location=(0.322, 0.21, z)
        )
        obj = bpy.context.object
        obj.data.materials.append(brass)
        obj.modifiers.new("Round", "BEVEL").width = 0.002
    bpy.ops.mesh.primitive_cone_add(
        vertices=144,
        radius1=0.128,
        radius2=0.078,
        depth=0.144,
        end_fill_type="NOTHING",
        location=(0.322, 0.21, 0.34),
    )
    shade = bpy.context.object
    for v in shade.data.vertices:
        if round(math.atan2(v.co.y, v.co.x) * 72 / math.pi) % 2:
            v.co.xy *= 0.95
    shade.data.materials.append(_lit("Linen", (1, 0.44, 0.113), 1.6))
    bpy.ops.object.light_add(type="POINT", location=(0.322, 0.21, 0.293))
    bulb = bpy.context.object.data
    bulb.energy, bulb.color, bulb.shadow_soft_size = 6.5, (1, 0.46, 0.158), 0.044


def dress_room(scene: bpy.types.Scene) -> None:
    """Fit the same front pose and ground contact to the wide room composition."""
    scene.render.resolution_x = 1120
    bpy.data.objects["Floor"].hide_render = True
    wood = make_principled("Walnut", (0.112, 0.043, 0.021), 0.48)
    paint = make_principled("Juniper", (0.026, 0.083, 0.079), 0.8)
    _block((0.425, 0.401, 0.33), (0.71, 0.064, 0.79), paint)
    _block((0, 0.399, 0.015), (1.6, 0.041, 0.15), wood)
    _block((0, 0.058, -0.04), (1.4, 0.83, 0.071), wood)
    _block(
        (0, -0.032, -0.042),
        (0.895, 0.566, 0.084),
        make_principled("Velvet", (0.133, 0.025, 0.029), 0.87, sheen=0.17),
        0.041,
    )
    _window(wood)
    _books()
    _lamp()
    for name, watts, color in (
        ("StripL", 28, (0.54, 0.74, 1)),
        ("StripR", 28, (1, 0.51, 0.21)),
        ("Hair", 12, (1, 0.69, 0.39)),
        ("Key", 38, (1, 0.82, 0.68)),
        ("Fill", 9, (1, 0.72, 0.45)),
    ):
        lamp = bpy.data.objects[name].data
        lamp.energy, lamp.color = watts, color

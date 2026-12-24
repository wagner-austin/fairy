"""Cozy lamp and window study in physical 3D, lit with independent Cycles sources."""

from __future__ import annotations

import math

import bpy
from bear_mesh import H, make_principled
from cat_decor import cord, millwork, pictures
from cat_furnishings import TAU, Mat, block, line, puff, rod, table, wash
from cat_model import Point
from cat_surfaces import plant, surface
from cat_textiles import drapes, papasan, sofa
from mathutils import Vector


def _lit(name: str, color: Point, strength: float) -> Mat:
    mat = wash(name, color)
    node = mat.node_tree.nodes["Principled BSDF"]
    node.inputs["Emission Color"].default_value = (*color, 1)
    node.inputs["Emission Strength"].default_value = strength
    return mat


def _window(wood: Mat) -> None:
    plaster = wash("Ochre lime plaster", (0.687, 0.482, 0.299), 11)
    trim = wash("Trim", (0.792, 0.689, 0.53))
    block((-1.78, 0.932, 1.1), (2.5, 0.12, 2.24), plaster)
    block((2.03, 0.932, 1.1), (2.22, 0.12, 2.24), plaster)
    block((0.195, 0.932, 0.345), (1.46, 0.12, 0.69), plaster)
    block((0, 0.834, 0.054), (5, 0.061, 0.108), trim)
    sky = block((0.195, 1.07, 1.455), (1.58, 0.03, 1.64), _lit("Skylight", (0.52, 0.72, 1), 1.17))
    sky.visible_shadow = False
    bpy.ops.object.light_add(type="SUN", location=(1.4, 2.6, 2.7))
    sun = bpy.context.object
    sun.name = "Late afternoon"
    sun.rotation_euler = Vector((-1.1, -1.38, -0.73)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy, sun.data.angle, sun.data.color = 3.2, 0.075, (1, 0.735, 0.424)
    for x in (-0.56, 0.196, 0.936):
        block((x, 0.855, 1.365), (0.059, 0.107, 1.43), trim)
    block((0.195, 0.8, 0.717), (1.63, 0.2, 0.049), trim)
    for i in range(33):
        slat = block((0.186, 0.866, 0.763 + 0.039 * i), (1.464, 0.053, 0.006), trim, 0.002)
        slat.rotation_euler.x = 0.56
    for x in (-0.427, 0.036, 0.349, 0.814):
        rod((x, 0.821, 0.753), (x, 0.821, 1.97), 0.002, trim)
    block((-0.212, 0.592, 0.785), (0.629, 0.307, 0.035), wood)
    puff(
        (-0.212, 0.59, 0.815),
        (0.331, 0.163, 0.058),
        wash("Sheepskin", (0.82, 0.72, 0.555), 46, 0.33),
    )
    for x in (-0.446, 0.012):
        rod((x, 0.805, 0.564), (x, 0.498, 0.769), 0.016, wood)
    drapes()


def _lamp(steel: Mat, brass: Mat) -> None:
    x, y = -0.81, 0.35
    rod((x, y, 0.006), (x, y, 0.039), 0.129, steel)
    rod((x, y, 0.038), (x, y, 1.307), 0.013, steel)
    arc = [
        (
            x + 0.072 * (1 - math.cos(i * math.pi / 40)),
            y,
            1.307 + 0.072 * math.sin(i * math.pi / 40),
        )
        for i in range(21)
    ]
    line([*arc, (-0.613, y, 1.379)], 0.013, steel)
    rod((-0.614, y, 1.319), (-0.614, y, 1.388), 0.018, brass)
    bpy.ops.mesh.primitive_cone_add(
        vertices=128,
        radius1=0.151,
        radius2=0.141,
        depth=0.216,
        end_fill_type="NOTHING",
        location=(-0.614, y, 1.221),
    )
    shade = bpy.context.object
    shade.name = "Warm parchment"
    shade.data.materials.append(_lit("Lampshade", (1.0, 0.504, 0.127), 2.02))
    puff((-0.614, y, 1.14), (0.048,) * 3, _lit("Opal", (1, 0.69, 0.31), 9))
    for z, r in ((1.113, 0.151), (1.329, 0.141)):
        line(
            [
                (-0.614 + r * math.cos(i * TAU / 72), y + r * math.sin(i * TAU / 72), z)
                for i in range(72)
            ],
            0.004,
            brass,
            True,
        )
    bpy.ops.object.light_add(type="POINT", location=(-0.614, y, 1.068))
    bulb = bpy.context.object
    bulb.name = "Reading light"
    bulb.data.energy, bulb.data.color, bulb.data.shadow_soft_size = 14, (1, 0.58, 0.231), 0.093


def dress_room(scene: bpy.types.Scene, cat: bpy.types.Object) -> None:
    """Compose the curled cat on the cushion with practical foreground occlusion."""
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    camera = scene.camera
    camera.location = (0.064, -3.96, 1.197)
    camera.rotation_euler = (
        (Vector((0.087, 0, 0.757)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    camera.data.lens, camera.data.dof.focus_distance, camera.data.dof.aperture_fstop = 80, 3.74, 5.6
    scene.view_settings.exposure = 0.18
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.14
    for name, loc, power, size, color in (
        ("Key", (-1.14, -2, 2.09), 34, 1.7, (1, 0.799, 0.575)),
        ("Fill", (1.4, -1.7, 1.3), 21, 1.5, (1, 0.91, 0.786)),
        ("StripL", (-0.274, 0.699, 1.35), 22, 0.68, (0.787, 0.863, 1)),
        ("StripR", (0.584, 0.699, 1.35), 24, 0.68, (0.787, 0.863, 1)),
        ("Hair", (0.13, -0.14, 2.48), 16, 1.31, (1, 0.882, 0.652)),
    ):
        light = bpy.data.objects[name]
        light.location = loc
        light.rotation_euler = (
            (Vector((0.345, -0.03, 0.534)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        )
        light.data.energy, light.data.size, light.data.color = power, size, color
        if light.data.shape == "RECTANGLE":
            light.data.size_y = 0.8
    wood = wash("Teak", (0.269, 0.116, 0.043), 8)
    steel = make_principled("Bronze", (0.074, 0.037, 0.026), 0.34)
    brass = make_principled("Aged brass", (0.528, 0.211, 0.047), 0.276)
    for metal in (brass, steel):
        metal.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.793
    oak = surface("Honey oak", "wooden_floor_02", (2.26, 1.9, 0.04), (1.16, 1.03, 0.92))
    block((0, 0, -0.018), (4.8, 4, 0.036), oak)
    _window(wood)
    _lamp(steel, brass)
    sofa()
    pictures(wood, brass)
    millwork(wood, brass)
    cord(-0.212, 0.59, 0.8, 0.004, wood)
    for radius in (0.093, 0.097):
        line(
            [
                (
                    -0.77
                    + radius
                    * math.copysign(abs(math.cos(i * TAU / 100)) ** 0.45, math.cos(i * TAU / 100)),
                    -0.456,
                    0.462
                    + 0.19
                    * math.copysign(abs(math.sin(i * TAU / 100)) ** 0.57, math.sin(i * TAU / 100)),
                )
                for i in range(100)
            ],
            0.003,
            wood,
            True,
        )
    seat = papasan(wood, steel)
    cat.scale = (1.36,) * 3
    cat.location = (0.572, -0.145, seat - 0.412 * cat.scale.z * H)
    cat.rotation_euler.z = 0.31
    plant(1, (1.343, 0.419, 0), 1.251, 0.91)
    plant(2, (1.062, -0.689, 0.021), 0.609, 0.62)
    plant(2, (-1.044, -0.798, 0.021), 0.546, 3.87)
    plant(4, (0.364, 0.718, 0.741), 0.197, 1.88)
    table(wood, brass)
    block((-0.541, 0.331, 0.033), (0.206, 0.238, 0.06), wood)
    sisal = wash("Sisal", (0.509, 0.303, 0.132), 38)
    rod((-0.541, 0.331, 0.062), (-0.541, 0.331, 0.414), 0.039, sisal)
    line(
        [
            (
                -0.541 + 0.039 * math.cos(i * TAU / 20),
                0.331 + 0.039 * math.sin(i * TAU / 20),
                0.062 + i * 0.00052,
            )
            for i in range(672)
        ],
        0.005,
        sisal,
    )
    line([(-0.541, 0.331, 0.39), (-0.468, 0.319, 0.271)], 0.003, wood)
    puff((-0.468, 0.319, 0.258), (0.026,) * 3, sisal)

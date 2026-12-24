"""Lamp, table and what stands on it, rug, scratching post and plants."""

from __future__ import annotations

import math

import bpy
import numpy as np
from cat_coat import dyed_material, hair_material, strands
from cat_fibres import Pile, scatter, tufts
from cat_fields import Field, ramp, waves
from cat_materials import (
    SOURCES,
    Mat,
    Triple,
    glowing,
    image,
    lit_linen,
    painting,
    pbr,
    shader,
    solid,
)
from cat_shapes import TAU, block, lathe, link, sheet, tube
from mathutils import Euler, Vector


def lamp(place: Triple, reach: float, height: float) -> list[bpy.types.Object]:
    """Arched floor lamp; the empty ``Lamp`` carries ``glow``, which drives bulb and shade."""
    iron = solid("Lamp iron", (0.022, 0.017, 0.014), 0.38, 0.9)
    x, y = place[0], place[1]
    lathe(
        "Lamp foot",
        [(0.0, 0.0), (0.135, 0.0), (0.138, 0.012), (0.10, 0.022), (0.012, 0.028)],
        (x, y, 0),
        iron,
    )
    t = np.linspace(0, math.pi / 2, 24)
    bend = np.stack(
        [x + 0.07 * (1 - np.cos(t)), 0 * t + y, height - 0.07 + 0.07 * np.sin(t)], axis=1
    )
    path = np.concatenate([[(x, y, 0.02)], bend, [(x + reach + 0.05, y, height)]])
    tube("Lamp pole", path, 0.0095, iron)
    sx, top, tall, r = x + reach, height - 0.075, 0.285, 0.172
    tube("Lamp drop", [(sx, y, height), (sx, y, top - 0.09)], 0.0055, iron)
    lathe(
        "Socket",
        [(0, 0.05), (0.019, 0.05), (0.021, 0.0), (0.015, -0.01), (0, -0.01)],
        (sx, y, top - 0.13),
        iron,
    )
    linen = lit_linen("Shade linen", (0.32, 0.16, 0.045), (1.0, 0.45, 0.06), tall, 0.50)

    def drum(u: Field, v: Field) -> Field:
        a = u * TAU
        rr = r + 0.010 * (1 - v) + 0.0004 * np.sin(90 * a)
        return np.stack([sx + rr * np.cos(a), y + rr * np.sin(a), top - tall + tall * v], axis=1)

    made = [sheet("Lamp shade", drum, 240, 24, linen, (1.1, tall), around=True)]
    band = solid("Shade binding", (0.40, 0.27, 0.15), 0.8)
    ring = np.linspace(0, TAU, 121)
    for z, rr in ((top, r), (top - tall, r + 0.010)):
        tube(
            "Shade ring",
            np.stack([sx + rr * np.cos(ring), y + rr * np.sin(ring), 0 * ring + z], axis=1),
            0.0028,
            band,
        )
    for k in range(3):
        a = k * TAU / 3 + 0.4
        tube(
            "Shade spider",
            [(sx, y, top - 0.03), (sx + r * math.cos(a), y + r * math.sin(a), top)],
            0.0018,
            iron,
        )
    glass = glowing("Bulb glass", (1.0, 0.62, 0.29), 60.0)
    bulb = lathe(
        "Bulb",
        [(0, -0.062), (0.022, -0.056), (0.031, -0.030), (0.024, 0.0), (0.012, 0.022), (0, 0.024)],
        (sx, y, top - 0.165),
        glass,
    )
    light = bpy.data.lights.new("Lamp light", "POINT")
    light.color, light.energy, light.shadow_soft_size = (1.0, 0.56, 0.24), 190.0, 0.034
    source = link("Lamp light", light)
    source.location = (sx, y, top - 0.20)
    control = bpy.data.objects.new("Lamp", None)
    control["glow"] = 1.0
    bpy.context.collection.objects.link(control)
    control.location = (x, y, 0)
    strength = shader(glass).inputs["Emission Strength"]
    through = linen.node_tree.nodes["Power"].inputs[1]
    for owner, path_, level in (
        (light, "energy", light.energy),
        (strength, "default_value", 60.0),
        (through, "default_value", 5.0),
    ):
        driver = owner.driver_add(path_).driver
        variable = driver.variables.new()
        variable.name = "glow"
        variable.targets[0].id = control
        variable.targets[0].data_path = '["glow"]'
        driver.expression = f"glow * {level}"
    return [*made, bulb, source]


def tumbler(loc: Triple) -> None:
    """A blue powder-coated travel mug with steel rim, handle, lid and straw."""
    blue = solid("Powder blue", (0.055, 0.190, 0.390), 0.42)
    grain, bump = (
        blue.node_tree.nodes.new("ShaderNodeTexNoise"),
        blue.node_tree.nodes.new("ShaderNodeBump"),
    )
    grain.inputs["Scale"].default_value = 900
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.25, 0.0002
    blue.node_tree.links.new(grain.outputs[0], bump.inputs["Height"])
    blue.node_tree.links.new(bump.outputs[0], shader(blue).inputs["Normal"])
    steel = solid("Brushed steel", (0.62, 0.61, 0.59), 0.24, 1.0)
    clear = solid("Lid", (0.10, 0.22, 0.36), 0.12)
    straw = solid("Straw", (0.80, 0.80, 0.78), 0.25)
    lathe(
        "Mug body",
        [
            (0, 0),
            (0.033, 0),
            (0.0345, 0.004),
            (0.0365, 0.085),
            (0.0465, 0.112),
            (0.0490, 0.205),
            (0.0485, 0.206),
        ],
        loc,
        blue,
    )
    lathe(
        "Mug rim",
        [(0.0480, 0.200), (0.0495, 0.203), (0.0500, 0.225), (0.0470, 0.228), (0.0455, 0.215)],
        loc,
        steel,
    )
    lathe(
        "Mug lid",
        [
            (0, 0.2185),
            (0.0385, 0.2185),
            (0.0400, 0.2200),
            (0.0415, 0.2305),
            (0.0428, 0.2320),
            (0.0455, 0.2315),
            (0.0462, 0.2200),
        ],
        loc,
        clear,
    )
    x, y, z = loc
    # The turning disc on the lid, its thumb tab and the rubber ring the straw goes through.
    lathe(
        "Mug lid disc",
        [(0, 0.2215), (0.0300, 0.2215), (0.0312, 0.2205), (0.0312, 0.2185)],
        loc,
        solid("Lid disc", (0.045, 0.115, 0.21), 0.30),
    )
    block("Lid tab", (x - 0.015, y - 0.006, z + 0.2240), (0.017, 0.008, 0.006), clear, 0.002)
    turn = np.linspace(0, TAU, 41)
    ring = np.stack(
        [
            x + 0.0125 + 0.0056 * np.cos(turn),
            y + 0.0026 + 0.0056 * np.sin(turn),
            0 * turn + z + 0.2222,
        ],
        axis=1,
    )
    tube("Straw ring", ring, 0.0014, solid("Rubber", (0.03, 0.05, 0.08), 0.6))
    tube("Straw", [(x + 0.006, y, z + 0.10), (x + 0.017, y + 0.004, z + 0.315)], 0.0042, straw)
    t = np.linspace(-0.5, 0.5, 40) * math.pi
    c, s = np.cos(t), np.sin(t)
    grip = np.stack(
        [
            x - 0.043 - 0.046 * np.abs(c) ** 0.45,
            0 * t + y - 0.012,
            z + 0.128 + 0.058 * np.sign(s) * np.abs(s) ** 0.6,
        ],
        axis=1,
    )
    tube("Mug handle", grip, 0.0085, blue)


def _cover(
    name: str,
    artwork: str,
    loc: Triple,
    size: tuple[float, float],
    box: tuple[float, float, float, float],
) -> bpy.types.Object:
    def flat(u: Field, v: Field) -> Field:
        return np.stack([(u - 0.5) * size[0], (v - 0.5) * size[1], 0 * u], axis=1)

    face = sheet(name, flat, 1, 1, painting(name, image(f"{artwork}.jpg"), 0.30))
    uv = np.array(
        [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])], dtype=np.float32
    )
    face.data.uv_layers[0].data.foreach_set("uv", uv.ravel())
    face.location = loc
    return face


def _lettering(text: str, size: float, loc: Triple, turn: Triple, mat: Mat) -> bpy.types.Object:
    curve = bpy.data.curves.new(text, "FONT")
    curve.body, curve.size, curve.extrude = text, size, 0.00015
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    obj = link(text, curve, mat)
    obj.location, obj.rotation_euler = loc, turn
    return obj


def _turned(parts: list[bpy.types.Object], loc: Triple, angle: float) -> None:
    turn = Euler((0, 0, angle)).to_matrix().to_4x4()
    for part in parts:
        bpy.context.view_layer.update()
        part.matrix_world = turn @ part.matrix_world
        part.location += Vector(loc)


def table(x: tuple[float, float], y: tuple[float, float], top: float) -> None:
    """The oak table with a cloth-bound book, the mug and a boxed game."""
    oak = pbr("Table oak", "wood_table", 0.9, (0.40, 0.235, 0.12), 0.5, dyed=True)
    mid, wide = (x[0] + x[1]) / 2, x[1] - x[0]
    planks = 4
    deep = (y[1] - y[0]) / planks
    for k in range(planks):
        block(
            "Table plank",
            (mid, y[0] + (k + 0.5) * deep, top - 0.014),
            (wide, deep - 0.0012, 0.028),
            oak,
            0.0035,
        )
    block(
        "Table apron",
        (mid, (y[0] + y[1]) / 2, top - 0.062),
        (wide - 0.10, y[1] - y[0] - 0.10, 0.065),
        oak,
        0.003,
    )
    for lx in (x[0] + 0.06, x[1] - 0.06):
        for ly in (y[0] + 0.06, y[1] - 0.06):
            block("Table leg", (lx, ly, (top - 0.03) / 2), (0.05, 0.05, top - 0.03), oak, 0.005)
    book, paper = (
        solid("Book cloth", (0.20, 0.050, 0.040), 0.75),
        solid("Pages", (0.72, 0.64, 0.48), 0.9),
    )
    parts = [
        block("Book board", (0, 0, 0.0018), (0.245, 0.185, 0.0032), book, 0.0012),
        block("Book board", (0, 0, 0.0262), (0.245, 0.185, 0.0032), book, 0.0012),
        block("Book spine", (-0.1215, 0, 0.014), (0.005, 0.185, 0.027), book, 0.0022),
        _cover("Book cover", "14586", (0.006, 0, 0.0280), (0.200, 0.150), (0.0, 0.03, 1.0, 0.98)),
    ]
    parts += [
        block(
            "Leaves",
            (0.002, 0, 0.0036 + 0.0021 * (k + 0.5)),
            (0.236 - 0.0009 * (k % 3), 0.177, 0.0019),
            paper,
            0.0004,
        )
        for k in range(10)
    ]
    _turned(parts, (-0.02, y[1] - 0.135, top), -0.20)
    tumbler((0.005, y[1] - 0.115, top + 0.0282))
    navy = solid("Box card", (0.018, 0.045, 0.115), 0.34)
    gold = solid("Foil", (0.75, 0.50, 0.16), 0.28, 0.9)
    size = (0.300, 0.215, 0.052)
    parts = [
        block("Game box", (0, 0, 0.018), (size[0] - 0.004, size[1] - 0.004, 0.036), navy, 0.0012),
        block("Game lid", (0, 0, 0.033), (size[0], size[1], 0.038), navy, 0.0014),
        _cover("Game art", "51719", (0, 0.016, 0.0523), (0.276, 0.158), (0.05, 0.36, 0.95, 0.98)),
        _lettering("NINE LIVES", 0.030, (0, -0.086, 0.0524), (0, 0, 0), gold),
        _lettering(
            "NINE LIVES", 0.024, (0, -size[1] / 2 - 0.0003, 0.032), (math.pi / 2, 0, 0), gold
        ),
        _lettering("2-6 PLAYERS", 0.010, (0.112, -0.086, 0.0524), (0, 0, 0), gold),
    ]
    _turned(parts, (0.325, y[1] - 0.120, top), -0.30)


RUG = Pile(1_000_000, 0.0095, 0.0036, 0.0008, 0.8, 0.30, 0.24, 0.000085, 0.05)


def rug(x: tuple[float, float], y: tuple[float, float], seed: int) -> None:
    """A wool rug whose woven border and medallions are dyed into its pile."""

    def base(u: Field, v: Field) -> Field:
        p = np.stack([x[0] + (x[1] - x[0]) * u, y[0] + (y[1] - y[0]) * v, 0 * u + 0.0045], axis=1)
        p[:, 2] += 0.0010 * waves(p, 95, 0.4)
        return p

    ground = sheet("Rug", base, 90, 70, solid("Rug warp", (0.23, 0.075, 0.065), 0.95))
    roots = scatter(ground, RUG.count, seed + 91)
    px, py = roots.point[:, 0], roots.point[:, 1]
    edge = np.minimum.reduce([px - x[0], x[1] - px, py - y[0], y[1] - py])
    rose, wine = np.array([0.42, 0.135, 0.115]), np.array([0.185, 0.040, 0.045])
    sand, blue = np.array([0.55, 0.40, 0.27]), np.array([0.075, 0.10, 0.17])
    cell = 0.115
    a, b = np.abs((px / cell) % 1 - 0.5), np.abs((py / cell) % 1 - 0.5)
    lozenge = a + b
    dye = np.where((lozenge < 0.34)[:, None], wine, rose)
    dye = np.where((np.abs(lozenge - 0.36) < 0.035)[:, None], sand, dye)
    dye = np.where((lozenge < 0.12)[:, None], blue, dye)
    band = (edge > 0.03) & (edge < 0.115)
    key = np.abs(((px + py) / 0.05) % 1 - 0.5) < 0.22
    dye = np.where(band[:, None], np.where(key[:, None], sand, blue), dye)
    dye = np.where((edge < 0.03)[:, None], wine, dye)
    rng = np.random.default_rng(seed + 92)
    dye = (
        dye * (rng.uniform(0.8, 1.2, len(px)) * (1 + 0.10 * waves(roots.point, 96, 0.25)))[:, None]
    )
    wool = tufts(roots, RUG, seed + 93, steps=5)
    radius = np.tile(RUG.radius * np.linspace(1, 0.7, 5), (len(wool), 1))
    strands("Rug pile", wool, radius, dyed_material("Rug wool"), ink=np.clip(dye, 0.002, 0.9))


def post(loc: Triple, seed: int) -> None:
    """The sisal scratching post with loose fibres and a dangling pompom."""
    x, y, z = loc
    board = pbr("Post board", "rough_linen", 0.2, (0.42, 0.29, 0.17), 0.9, dyed=True)
    sisal = pbr("Sisal", "rough_linen", 0.08, (0.58, 0.38, 0.19), 1.0, dyed=True)
    cap = pbr("Post cap", "wood_table", 0.3, (0.75, 0.50, 0.32), 0.5)
    block("Post board", (x, y, z + 0.0225), (0.34, 0.30, 0.045), board, 0.012)
    tall, r, rope = 0.52, 0.049, 0.0042
    turns = int(tall / (2 * rope))
    t = np.linspace(0, turns, turns * 40)
    wind = np.stack(
        [x + r * np.cos(t * TAU), y + r * np.sin(t * TAU), z + 0.047 + t * 2 * rope], axis=1
    )
    cord = tube("Sisal rope", wind, rope, sisal)
    lathe(
        "Post cap",
        [(0, 0.030), (0.052, 0.030), (0.057, 0.022), (0.057, 0.004), (0.052, 0.0)],
        (x, y, z + 0.047 + tall),
        cap,
    )
    pile = Pile(90_000, 0.0060, 0.0040, 0.0007, 0.8, 0.10, 0.9, 0.000040)
    hair = tufts(scatter(cord, pile.count, seed + 101), pile, seed + 102, steps=5)
    strands(
        "Sisal fibre",
        hair,
        np.full(hair.shape[:2], pile.radius),
        hair_material("Sisal fibre", (0.62, 0.44, 0.25)),
    )
    ball = Vector((x + 0.095, y - 0.045, z + 0.36))
    tube(
        "Pompom string",
        [(x + 0.045, y - 0.02, z + 0.56), (x + 0.085, y - 0.04, z + 0.53), tuple(ball)],
        0.0011,
        sisal,
    )
    rng = np.random.default_rng(seed + 103)
    way = rng.normal(size=(60_000, 3))
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    s = np.linspace(0.1, 1, 6)
    size = 0.027 * (0.9 + 0.12 * rng.random(len(way)))
    tuft = np.array(ball) + way[:, None] * (s[None, :] * size[:, None])[..., None]
    tuft += rng.normal(size=(len(way), 1, 3)) * 0.0018 * s[None, :, None] ** 2
    strands(
        "Pompom",
        tuft,
        np.full(tuft.shape[:2], 0.00006),
        hair_material("Pompom", (0.78, 0.62, 0.44)),
    )


def _imported(asset: str) -> list[bpy.types.Object]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SOURCES / asset / f"{asset}_2k.gltf"))
    return [obj for obj in bpy.data.objects if obj not in before]


def _leafy(obj: bpy.types.Object) -> None:
    """Let light through the leaves, and round their facets."""
    node = shader(obj.active_material)
    node.inputs["Transmission Weight"].default_value = 0.0
    tree = obj.active_material.node_tree
    source = node.inputs["Base Color"].links[0].from_socket
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    passing, mix = (
        tree.nodes.new("ShaderNodeBsdfTranslucent"),
        tree.nodes.new("ShaderNodeMixShader"),
    )
    mix.inputs[0].default_value = 0.22
    before = out.inputs["Surface"].links[0].from_socket
    tree.links.new(source, passing.inputs["Color"])
    tree.links.new(before, mix.inputs[1])
    tree.links.new(passing.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs["Surface"])
    # The file splits points where its picture has seams, and rounding would tear holes there.
    obj.modifiers.new("Seams", "WELD").merge_threshold = 0.00001
    smooth = obj.modifiers.new("Leaf", "SUBSURF")
    smooth.levels = smooth.render_levels = 1


def _cut_out(mat: Mat) -> None:
    """Leave away what the leaves' picture shows black: the ground behind them, not the plant."""
    tree = mat.node_tree
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    grey, leaf, mix = (
        tree.nodes.new("ShaderNodeRGBToBW"),
        tree.nodes.new("ShaderNodeMath"),
        tree.nodes.new("ShaderNodeMixShader"),
    )
    leaf.operation = "GREATER_THAN"
    leaf.inputs[1].default_value = 0.012
    tree.links.new(shader(mat).inputs["Base Color"].links[0].from_socket, grey.inputs[0])
    tree.links.new(grey.outputs[0], leaf.inputs[0])
    tree.links.new(leaf.outputs[0], mix.inputs[0])
    tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    tree.links.new(out.inputs["Surface"].links[0].from_socket, mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs["Surface"])


def _stand(parts: list[bpy.types.Object], loc: Triple, size: float, angle: float) -> None:
    root = bpy.data.objects.new("Plant", None)
    bpy.context.collection.objects.link(root)
    for part in parts:
        if part.parent not in parts:
            part.parent = root
    root.location, root.scale, root.rotation_euler = loc, (size,) * 3, (0, 0, angle)


def pothos(loc: Triple, size: float, angle: float) -> None:
    """The scanned heart-leaved plant in its clay pot."""
    parts = _imported("potted_plant_02")
    leaves = next(o for o in parts if "leaves" in o.name)
    _leafy(leaves)
    _cut_out(leaves.active_material)
    _stand(parts, loc, size, angle)


def tall_plant(loc: Triple, size: float, angle: float) -> None:
    """The broad-leaved floor plant in a glazed stoneware pot."""
    parts = _imported("anthurium_botany_01")
    kept = [o for o in parts if o.name.split(".")[0][-1] in "ab"]
    for obj in parts:
        if obj not in kept:
            bpy.data.objects.remove(obj)
    for k, obj in enumerate(kept):
        obj.location = (0.03 * k, 0.02 * k, 0)
    _leafy(kept[0])
    kept[1].modifiers.new("Leaf", "SUBSURF").render_levels = 1
    rim = 0.30
    _stand(kept, (loc[0], loc[1], loc[2] + rim - 0.03), size, angle)
    glaze = pbr("Stoneware", "painted_plaster_wall", 0.5, (0.72, 0.68, 0.62), 0.5)
    lathe(
        "Stoneware pot",
        [
            (0, 0),
            (0.105, 0),
            (0.115, 0.01),
            (0.140, rim - 0.03),
            (0.148, rim - 0.025),
            (0.148, rim),
            (0.134, rim),
            (0.128, rim - 0.05),
            (0, rim - 0.05),
        ],
        loc,
        glaze,
    )
    earth = solid("Potting soil", (0.035, 0.022, 0.014), 0.95)

    def soil(u: Field, v: Field) -> Field:
        r = 0.133 * v
        p = np.stack(
            [
                loc[0] + r * np.cos(u * TAU),
                loc[1] + r * np.sin(u * TAU),
                0 * u + loc[2] + rim - 0.032,
            ],
            axis=1,
        )
        p[:, 2] += (0.003 * waves(p, 111, 0.02) + 0.002 * waves(p, 112, 0.007)) * ramp(v, 1.0, 0.9)
        return p

    sheet("Soil", soil, 160, 60, earth, around=True)


def stool(loc: Triple, top: float, half: float) -> None:
    """A small oak side table that carries a plant."""
    oak = pbr("Side oak", "wood_table", 0.6, (0.32, 0.18, 0.09), 0.5, dyed=True)
    block("Side top", (loc[0], loc[1], top - 0.012), (2 * half, 2 * half, 0.024), oak, 0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            block(
                "Side leg",
                (loc[0] + sx * (half - 0.03), loc[1] + sy * (half - 0.03), (top - 0.024) / 2),
                (0.032, 0.032, top - 0.024),
                oak,
                0.004,
            )

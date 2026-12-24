"""The cat's short coat: fine undercoat and guard hairs on the Bear's root sampler."""

from __future__ import annotations

import bpy
import numpy as np
from bear_groom import Groom, K
from bear_mesh import H
from cat_fibres import nearest
from cat_fields import Field, near_mean, ramp, unit, waves
from cat_head import EAR_IN, EAR_OUT, ear_place, ear_share, tear_duct
from cat_markings import bare, darkness, flat_back, inner_ear, lengths
from cat_nose import leather
from cat_skin import Skin, areas, normals, points

WISP = 0.0019  # metres between the tips that neighbouring hairs share
STOPS = (
    (0.00, (0.640, 0.500, 0.365)),
    (0.28, (0.430, 0.298, 0.194)),
    (0.52, (0.190, 0.110, 0.061)),
    (0.76, (0.052, 0.028, 0.0165)),
    (1.00, (0.0062, 0.0046, 0.0042)),
)


class Short(Groom):
    """Sleek strands that leave the skin at an angle and lie down along the growth."""

    flow: Field
    metres: Field
    lay: Field
    single: Field  # true on the pale guard hairs that stand apart from their wisp

    def wisps(self) -> tuple[Field, Field]:
        """Hairs that lead a wisp about a millimetre wide, and the wisp of every hair."""
        count = int(self.surface_area / WISP**2)
        leads = np.random.default_rng(self.seed + 4).choice(self.n, size=count, replace=False)
        rows = nearest(self.root[leads], self.root, 3 * WISP)
        alone = np.flatnonzero(rows < 0)  # the few hairs inside an ear lead themselves
        rows[alone] = len(leads) + np.arange(len(alone))
        return np.concatenate([leads, alone]), rows

    def comb(self, boil: int = 0) -> Field:
        """Strand control points with shape ``(n, K + 1, 3)``."""
        if boil:
            raise ValueError("the still has one groom; boil belongs to clips")
        normal = self.normal
        swirl = np.stack([waves(self.root, 40 + i, 0.050) for i in range(3)], axis=1) * 0.10
        swirl += np.stack([waves(self.root, 50 + i, 0.014) for i in range(3)], axis=1) * 0.07
        lock = np.random.default_rng(self.seed + 5).normal(size=(len(self.guide), 3)) * 0.06
        wisps, wisp = self.wisps()
        rng = np.random.default_rng(self.seed + 6)
        way = self.flow + swirl + lock[self.clump] + self.frizz_dir * 0.025
        way += rng.normal(size=(len(wisps), 3))[wisp] * 0.06
        way = unit(way - normal * (way * normal).sum(axis=1, keepdims=True))
        size = self.metres * np.where(self.under, 0.62, 1.0) * (0.80 + 0.30 * self.rnd)
        size *= 0.82 + 0.36 * self.clump_rnd[self.clump]
        tilt = self.lay * np.where(self.under, 1.10, 0.92 + 0.18 * self.rnd)
        tilt *= 0.80 + 0.40 * self.clump_rnd[self.clump]
        tilt = np.where(self.stray, tilt * 1.5, tilt)
        gather = np.where(self.under, 0.26, 0.46 + 0.30 * self.rnd) * ramp(
            self.metres, 0.003, 0.010
        )
        gather *= np.where(self.single, 0.45, 1.0)
        toward = 0.12 * (self.root[self.guide][self.clump] - self.root)
        toward += 0.88 * (self.root[wisps][wisp] - self.root)
        toward -= normal * (toward * normal).sum(axis=1, keepdims=True)
        points = np.empty((self.n, K + 1, 3), dtype=np.float32)
        here = self.root.copy()
        points[:, 0] = here
        for i in range(K):
            t = (i + 0.5) / K
            angle = tilt * (1.0 - 0.66 * t**0.7)
            here = (
                here
                + (way * np.cos(angle)[:, None] + normal * np.sin(angle)[:, None])
                * (size / K)[:, None]
            )
            end = (i + 1) / K
            bend = (
                np.where(self.under, 0.045, 0.018)
                * size
                * np.sin(end * (4.0 + 5.0 * self.rnd) + 6.28 * self.rnd)
            )
            points[:, i + 1] = (
                here
                + toward * (gather * end**1.7)[:, None]
                + self.frizz_dir * (bend * end)[:, None]
            )
        return points


def _ramp_node(tree: bpy.types.NodeTree, attribute: str) -> bpy.types.Node:
    source = tree.nodes.new("ShaderNodeAttribute")
    source.attribute_name = attribute
    colors = tree.nodes.new("ShaderNodeValToRGB")
    elements = colors.color_ramp.elements
    elements[0].position, elements[0].color = STOPS[0][0], (*STOPS[0][1], 1)
    elements[1].position, elements[1].color = STOPS[-1][0], (*STOPS[-1][1], 1)
    for position, color in STOPS[1:-1]:
        elements.new(position).color = (*color, 1)
    tree.links.new(source.outputs["Fac"], colors.inputs["Fac"])
    return colors


def _math(tree: bpy.types.NodeTree, operation: str, b: float) -> bpy.types.Node:
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = operation
    node.inputs[1].default_value = b
    return node


def dyed_material(name: str) -> bpy.types.Material:
    """Fibres that carry their own dye in the ``ink`` attribute."""
    mat = hair_material(name, (0.5, 0.5, 0.5))
    tree = mat.node_tree
    hair = tree.nodes["Principled Hair BSDF"]  # wool and brushed fibre are dull beside fur
    hair.inputs["Roughness"].default_value, hair.inputs["Radial Roughness"].default_value = 0.6, 0.8
    ink = tree.nodes.new("ShaderNodeAttribute")
    ink.attribute_name = "ink"
    tree.links.new(ink.outputs["Color"], hair.inputs["Color"])
    return mat


def hair_material(name: str, fixed: tuple[float, float, float] | None = None) -> bpy.types.Material:
    """Principled Hair with pigment per follicle, paler tips and varied fibres."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    hair = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    hair.parametrization = "COLOR"
    hair.inputs["Roughness"].default_value = 0.30
    hair.inputs["Radial Roughness"].default_value = 0.42
    hair.inputs["Coat"].default_value = 0.0
    hair.inputs["IOR"].default_value = 1.33
    hair.inputs["Random Roughness"].default_value = 0.25
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(hair.outputs["BSDF"], out.inputs["Surface"])
    if fixed is not None:
        hair.inputs["Color"].default_value = (*fixed, 1)
        return mat
    colors = _ramp_node(tree, "seal")
    fibre = tree.nodes.new("ShaderNodeAttribute")
    fibre.attribute_name = "fibre"
    info = tree.nodes.new("ShaderNodeHairInfo")
    root = tree.nodes.new("ShaderNodeMapRange")
    root.inputs["To Min"].default_value = 0.72
    root.inputs["To Max"].default_value = 1.14
    both = tree.nodes.new("ShaderNodeMath")
    both.operation = "MULTIPLY"
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    tree.links.new(info.outputs["Intercept"], root.inputs["Value"])
    tree.links.new(root.outputs["Result"], both.inputs[0])
    tree.links.new(fibre.outputs["Fac"], both.inputs[1])
    tree.links.new(colors.outputs["Color"], scale.inputs[0])
    tree.links.new(both.outputs["Value"], scale.inputs["Scale"])
    tree.links.new(scale.outputs["Vector"], hair.inputs["Color"])
    return mat


def _sleek(mat: bpy.types.Material) -> bpy.types.Material:
    """The gloss of a cat's guard hairs: keratin's own refraction and a narrow highlight."""
    tree = mat.node_tree
    hair = tree.nodes["Principled Hair BSDF"]
    hair.inputs["Roughness"].default_value = 0.22
    hair.inputs["Radial Roughness"].default_value = 0.30
    # The full gloss would lie as a grey haze on the black mask, so it falls with the seal.
    seal = tree.nodes.new("ShaderNodeAttribute")
    seal.attribute_name = "seal"
    gloss = tree.nodes.new("ShaderNodeMapRange")
    for key, value in (("From Min", 0.60), ("From Max", 1.0), ("To Min", 1.42), ("To Max", 1.29)):
        gloss.inputs[key].default_value = value
    tree.links.new(seal.outputs["Fac"], gloss.inputs["Value"])
    tree.links.new(gloss.outputs["Result"], hair.inputs["IOR"])
    hair.inputs["Random Roughness"].default_value = 0.20
    return mat


def _skin_material() -> bpy.types.Material:
    """Skin below the hair, lid margins and the rosy cup of the ear."""
    mat = bpy.data.materials.new("Cat skin")
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    colors = _ramp_node(tree, "seal")
    dim = tree.nodes.new("ShaderNodeVectorMath")
    dim.operation = "SCALE"
    dim.inputs["Scale"].default_value = 0.62
    tree.links.new(colors.outputs["Color"], dim.inputs[0])
    last = dim.outputs["Vector"]
    for attribute, color in (("cup", (0.094, 0.041, 0.026)), ("bare", (0.0060, 0.0046, 0.0044))):
        source = tree.nodes.new("ShaderNodeAttribute")
        source.attribute_name = attribute
        mix = tree.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[7].default_value = (*color, 1)
        tree.links.new(source.outputs["Fac"], mix.inputs[0])
        tree.links.new(last, mix.inputs[6])
        last = mix.outputs[2]
    tree.links.new(last, shader.inputs["Base Color"])
    satin = _math(tree, "MULTIPLY_ADD", -0.16)  # the rim of the lids stays black, not grey
    satin.inputs[2].default_value = 0.20
    tree.links.new(source.outputs["Fac"], satin.inputs[0])
    tree.links.new(satin.outputs["Value"], shader.inputs["Specular IOR Level"])
    gloss = _math(tree, "MULTIPLY_ADD", -0.20)
    gloss.inputs[2].default_value = 0.74
    tree.links.new(source.outputs["Fac"], gloss.inputs[0])
    tree.links.new(gloss.outputs["Value"], shader.inputs["Roughness"])
    shader.inputs["Subsurface Weight"].default_value = 0.12
    shader.inputs["Subsurface Radius"].default_value = (0.004, 0.0015, 0.001)
    grain = tree.nodes.new("ShaderNodeTexVoronoi")
    grain.inputs["Scale"].default_value = 1500
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.0002
    tree.links.new(grain.outputs["Distance"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def strands(
    name: str, points: Field, radius: Field, mat: bpy.types.Material, **curve: Field
) -> bpy.types.Object:
    """Write ``(n, k, 3)`` points as native hair curves with scalar or RGB curve attributes."""
    n, k = points.shape[:2]
    data = bpy.data.hair_curves.new(name)
    data.add_curves([k] * n)
    data.attributes["position"].data.foreach_set("vector", points.astype(np.float32).ravel())
    data.attributes.new("radius", "FLOAT", "POINT").data.foreach_set(
        "value", radius.astype(np.float32).ravel()
    )
    for key, value in curve.items():
        if value.ndim == 2:
            rgba = np.column_stack([value, np.ones(n)]).astype(np.float32)
            data.attributes.new(key, "FLOAT_COLOR", "CURVE").data.foreach_set("color", rgba.ravel())
            continue
        data.attributes.new(key, "FLOAT", "CURVE").data.foreach_set(
            "value", value.astype(np.float32)
        )
    data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def coat(skin: Skin, count: int, seed: int) -> list[bpy.types.Object]:
    """Groom the skin and return the coat with the loose hairs of the ear cups."""
    p, normal = points(skin.obj), normals(skin.obj)
    shade, size = darkness(skin), lengths(skin)
    flow = skin.flow
    if skin.fold.any():
        # A fold brings markings side by side that lie apart when she stands: there they blend.
        area = areas(skin.obj)
        trunk = (1 - skin.head) * (1 - skin.leg) * (1 - skin.tail)
        # So do the hairs' directions, or light would catch one side of the bend and not the other.
        combed = np.stack([near_mean(p, part, area * trunk, 0.030) for part in flow.T], axis=1)
        combed -= normal * (combed * normal).sum(axis=1, keepdims=True)
        flow = unit(flow + (unit(combed) - flow) * trunk[:, None])
        soft = np.clip(2.5 * near_mean(p, skin.fold, area, 0.016), 0, 1)
        soft *= (1 - skin.head) * (1 - skin.tail) * ramp(skin.stand[:, 2], 0.09, 0.15)
        shade += (near_mean(p, shade, area * (1 - skin.tail), 0.016) - shade) * soft
    naked = bare(skin)
    cup = inner_ear(skin, normal)
    duct = tear_duct(skin.skull) * skin.head
    mesh = skin.obj.data
    for key, value in (
        ("seal", shade),
        ("bare", naked * (1 - duct)),
        ("cup", np.maximum(cup, duct)),
    ):
        mesh.attributes.new(key, "FLOAT", "POINT").data.foreach_set(
            "value", value.astype(np.float32)
        )
    mesh.materials.clear()
    mesh.materials.append(_skin_material())
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="Skin")
    dense = np.clip(0.0140 / size, 0.85, 2.6)
    seen = (1 - naked) * (1 - cup) * (1 - 0.15 * duct)
    seen *= 1 - leather(skin.skull[:, 0], skin.skull[:, 2]) * ramp(-skin.skull[:, 1], 0.050, 0.056)
    fold = np.clip(1 + 0.22 * waves(skin.skull, 51, 0.009), 0.4, 1.4)
    across, _ = ear_place(skin.skull)
    cup = cup * fold * (0.25 + 0.75 * ramp(skin.skull[:, 2], 0.056, 0.086))  # dark in its depth
    # Warmest along the middle of the shell, where light falls through it.
    warm = np.exp(-(((across - 0.34) / 0.34) ** 2)) * ramp(skin.skull[:, 2], 0.066, 0.084)
    cup *= 0.22 + 0.78 * warm * ramp(skin.skull[:, 2], 0.106, 0.096)
    mesh.attributes["cup"].data.foreach_set("value", np.maximum(cup, duct).astype(np.float32))
    fields = {"P": p / H, "mask": dense * np.where(naked > 0.5, 0, seen), "length": size}
    groom = Short(skin.obj, fields, count, seed)
    rows = nearest(p, groom.root, 0.0015)
    if (rows < 0).any():
        raise RuntimeError(f"{mesh.name}: hair roots away from the skin")
    groom.flow, groom.metres = flow[rows], groom.len_fac
    head, leg, tail = skin.head[rows], skin.leg[rows], skin.tail[rows]
    q = skin.skull[rows]
    # Lying quite flat, the coat of the back would turn black where one looks along its hairs.
    back = ramp(skin.stand[rows, 1], -0.185, -0.130) * (1 - head) * (1 - leg) * (1 - tail)
    groom.lay = 0.125 + 0.035 * head + 0.100 * back * ramp(skin.stand[rows, 2], 0.22, 0.30)
    groom.lay += 0.20 * flat_back(skin.stand[rows]) * (1 - head)
    rng = np.random.default_rng(seed + 9)
    tone = shade[rows] + rng.normal(0, 0.018, groom.n) + np.where(groom.under, 0.06, 0.0)
    leads, wisp = groom.wisps()
    # Long streaks along the growth, a few millimetres wide, break the bars into fur.
    run = groom.root - groom.flow * ((groom.root * groom.flow).sum(1, keepdims=True) * 0.8)
    streak = 0.09 * (groom.clump_rnd[groom.clump] - 0.5) + rng.normal(0, 0.075, len(leads))[wisp]
    streak += (0.055 * waves(run, 91, 0.010) + 0.045 * waves(run, 92, 0.005)) * (1 - head)
    tone += streak * (1 - shade[rows] ** 2)
    # What the eye reads as fur are single pale guard hairs, a pixel wide, over a calm ground.
    groom.single = (~groom.under) & (rng.random(groom.n) < 0.085)
    # The mask stays black; on legs, tail and the backs of the ears brown hairs show.
    face = head * (1 - ear_share(q))
    brown = 0.08 + 0.05 * leg + 0.02 * tail
    pale = brown + (0.42 - 0.18 * leg - brown) * ramp(shade[rows], 0.94, 0.60)
    y, z = skin.stand[rows, 1], skin.stand[rows, 2]
    # The face is calm; from the shoulder back the single hairs stand out clear and long.
    clear = (1 - head) * (1 - leg) * (1 - tail) * ramp(y, -0.17, -0.10)
    pale *= 1.0 + 0.25 * clear - 0.40 * head
    tone -= np.where(groom.single, pale, 0)
    tone += np.where(groom.single, 0.0, 0.045 + 0.030 * clear)
    # Longer than the rest they would be all one sees where body and legs turn out of view.
    groom.metres = np.where(groom.single, groom.metres * (0.94 + 0.27 * face), groom.metres)
    # A few long hairs leave the tip of each ear.
    tip = ear_share(q) * ramp(q[:, 2], 0.1045, 0.1070) * head * (groom.rnd < 0.022)
    groom.metres = np.where(tip > 0.5, 0.0085, groom.metres)
    tone = np.where(tip > 0.5, 1.0, tone)
    # Off the sleek flank a few hairs stand up and soften her outline.
    flank = clear * ramp(z, 0.18, 0.22) * ramp(y, 0.14, 0.10)
    stands = (~groom.under) & (rng.random(groom.n) < 0.10)
    groom.lay = groom.lay * np.where(stands, 1 + 1.0 * (1 - flank), 1)
    # On the flank every third single hair is a long one that crosses over the others.
    guard = groom.single * flank * ramp(z, 0.325, 0.300) * (rng.random(groom.n) < 0.34)
    groom.metres = groom.metres * (1 + 0.45 * guard)
    groom.lay = groom.lay * (1 + 0.60 * guard)
    fibre = np.where(groom.single, 1.05 + 0.25 * groom.rnd, 0.95 + 0.08 * groom.rnd)
    t = np.linspace(0, 1, K + 1)
    thick = np.where(groom.under, 0.000066, np.where(groom.single, 0.000170, 0.000096))
    # On the short hair of face and paws only the single ones are wide enough to be told apart.
    thick *= np.clip(size[rows] / 0.012, 0.50 + 0.30 * (face + leg) * groom.single, 1.0)
    radius = thick[:, None] * (1 - 0.86 * t**1.6)[None, :]
    fur = strands(
        "Cat coat",
        groom.comb(),
        radius,
        _sleek(hair_material("Seal point hair")),
        seal=np.clip(tone, 0, 1),
        fibre=fibre,
    )
    return [fur, _ear_tufts(skin, p, normal, cup, seed), _ear_fans(skin, p, normal, seed)]


def _ear_fans(skin: Skin, p: Field, normal: Field, seed: int) -> bpy.types.Object:
    """Fine brown hairs that sweep from the inner edge of each ear across its cup."""
    rng = np.random.default_rng(seed + 22)
    across, height = ear_place(skin.skull)
    here = inner_ear(skin, normal) > 0.02
    weight = here * (0.25 + 0.75 * ramp(across, 0.10, -0.55)) * ramp(height, 0.95, 0.70)
    weight *= ramp(across, 0.80, 0.60)  # on the outer rim they would stand off the ear
    pick = rng.choice(len(p), 4200, p=weight / weight.sum())
    n = len(pick)
    turn = skin.frame[:3, :3]
    way = np.tile(unit(EAR_OUT - EAR_IN) + np.array([0, 0, 0.55]), (n, 1))
    way += rng.normal(size=(n, 3)) * 0.13
    way[:, 0] *= np.sign(skin.skull[pick, 0])
    way = unit(way @ (turn / np.linalg.norm(turn[:, 0])).T)
    up = normal[pick]
    way = unit(way - up * (way * up).sum(axis=1, keepdims=True))
    room = np.clip((0.85 - across[pick]) / 1.2, 0.15, 1.0)  # none reaches past the outer edge
    size = (rng.uniform(0.006, 0.013, n) * room)[:, None, None]
    t = np.linspace(0, 1, K + 1)[None, :, None]
    lift = up[:, None] * (0.42 * t - 0.12 * t**2)
    points = p[pick][:, None] + (way[:, None] * t + lift) * size
    radius = np.tile(0.000050 * (1 - 0.85 * np.linspace(0, 1, K + 1) ** 1.5), (n, 1))
    return strands("Ear fans", points, radius, hair_material("Ear fans", (0.046, 0.029, 0.020)))


def _ear_tufts(skin: Skin, p: Field, normal: Field, cup: Field, seed: int) -> bpy.types.Object:
    rng = np.random.default_rng(seed + 21)
    side = np.abs(skin.skull[:, 0])
    inner = cup * ramp(side, 0.044, 0.030) * ramp(skin.skull[:, 2], 0.088, 0.070)
    pick = rng.choice(len(p), 260, p=inner / inner.sum())
    n = len(pick)
    up = np.array([0.0, -0.25, 0.75])
    outward = np.sign(skin.skull[pick, 0])[:, None] * np.array([1.0, 0, 0])
    turn = skin.frame[:3, :3] / np.linalg.norm(skin.frame[:3, 0])
    way = (up + outward * 0.20 + rng.normal(size=(n, 3)) * 0.16) @ turn.T
    way = unit(normal[pick] * 0.55 + way)
    size = rng.uniform(0.010, 0.027, n)
    t = np.linspace(0, 1, K + 1)
    sag = np.array([0, -0.15, -0.35])
    points = (
        p[pick][:, None]
        + (way[:, None] * t[None, :, None] + sag * (t**2)[None, :, None]) * (size[:, None, None])
    )
    radius = np.tile(0.000085 * (1 - 0.85 * t**1.5), (n, 1))
    mat = hair_material("Ear furnishings", (0.60, 0.49, 0.37))
    return strands("Ear furnishings", points, radius, mat)

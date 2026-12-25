"""Physically based room materials, mapped in metres from the CC0 source maps."""

from __future__ import annotations

from pathlib import Path

import bpy
from bear_mesh import make_principled
from cat_sources import verify_room_source

SOURCES = Path(__file__).resolve().parents[2] / "assets" / "room-sources"
Mat = bpy.types.Material
Triple = tuple[float, float, float]


def image(name: str, linear: bool = False) -> bpy.types.Image:
    """Load a source map once, verifying its SHA-256 and setting its colour space."""
    path = SOURCES / name
    verify_room_source(path)
    img = bpy.data.images.load(str(path), check_existing=True)
    if linear:
        img.colorspace_settings.name = "Non-Color"
    return img


def shader(mat: Mat) -> bpy.types.Node:
    """The material's Principled BSDF."""
    return mat.node_tree.nodes["Principled BSDF"]


def solid(name: str, color: Triple, rough: float, metal: float = 0.0) -> Mat:
    """One uniform surface."""
    mat = make_principled(name, color, rough)
    shader(mat).inputs["Metallic"].default_value = metal
    return mat


def pbr(
    name: str,
    asset: str,
    size: float,
    tint: Triple = (1, 1, 1),
    relief: float = 0.6,
    uv: bool = False,
    stretch: Triple = (1, 1, 1),
    dyed: bool = False,
) -> Mat:
    """Diffuse, roughness and normal maps repeating every ``size`` metres.

    ``dyed`` keeps only the weave of the diffuse map and takes the colour from ``tint``.
    """
    mat = make_principled(name, tint, 0.6)
    tree = mat.node_tree
    node = shader(mat)
    axes = tree.nodes.new("ShaderNodeTexCoord")
    coord = tree.nodes.new("ShaderNodeVectorMath")
    coord.operation = "MULTIPLY"
    coord.inputs[1].default_value = tuple(s / size for s in stretch)
    tree.links.new(axes.outputs["UV" if uv else "Object"], coord.inputs[0])
    for channel in ("Diffuse", "Rough", "nor_gl"):
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image(f"{asset}_{channel}.jpg", channel != "Diffuse")
        if not uv:
            tex.projection, tex.projection_blend = "BOX", 0.15
        tree.links.new(coord.outputs[0], tex.inputs[0])
        if channel == "Diffuse":
            mix = tree.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs[0].default_value = 1
            mix.inputs[7].default_value = (*tint, 1)
            weave = tex.outputs[0]
            if dyed:
                pale = tree.nodes.new("ShaderNodeHueSaturation")
                pale.inputs["Saturation"].default_value = 0.0
                pale.inputs["Value"].default_value = 2.2
                tree.links.new(weave, pale.inputs["Color"])
                weave = pale.outputs[0]
            tree.links.new(weave, mix.inputs[6])
            tree.links.new(mix.outputs[2], node.inputs["Base Color"])
        elif channel == "Rough":
            tree.links.new(tex.outputs[0], node.inputs["Roughness"])
        elif uv:
            normal = tree.nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value = relief
            tree.links.new(tex.outputs[0], normal.inputs["Color"])
            tree.links.new(normal.outputs[0], node.inputs["Normal"])
        else:
            # A tangent map has no frame on a box projection; its slope drives a bump instead.
            grey = tree.nodes.new("ShaderNodeRGBToBW")
            bump = tree.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = relief
            bump.inputs["Distance"].default_value = 0.0008
            tree.links.new(tex.outputs[0], grey.inputs[0])
            tree.links.new(grey.outputs[0], bump.inputs["Height"])
            tree.links.new(bump.outputs[0], node.inputs["Normal"])
    return mat


def painting(name: str, picture: bpy.types.Image, rough: float = 0.55) -> Mat:
    """A picture spread over the face's own UV map."""
    mat = make_principled(name, (1, 1, 1), rough)
    tree = mat.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = picture
    tree.links.new(tex.outputs[0], shader(mat).inputs["Base Color"])
    return mat


def glowing(name: str, color: Triple, strength: float) -> Mat:
    """A surface that emits; the lamp's own surfaces are driven by its control."""
    mat = make_principled(name, color, 0.5)
    shader(mat).inputs["Emission Color"].default_value = (*color, 1)
    shader(mat).inputs["Emission Strength"].default_value = strength
    return mat


def lit_linen(name: str, color: Triple, glow: Triple, tall: float, bulb: float) -> Mat:
    """Lampshade linen lit from within, brightest at the ``bulb``'s share of its height.

    The cloth itself emits what a bulb would send through it. Cycles then samples the shade as a
    light, where it would otherwise find the bulb behind the cloth only by chance.
    """
    mat = make_principled(name, color, 0.9)
    node, tree = shader(mat), mat.node_tree
    node.inputs["Emission Color"].default_value = (*glow, 1)
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    height = tree.nodes.new("ShaderNodeMath")
    height.operation, height.inputs[1].default_value = "DIVIDE", tall
    fall = tree.nodes.new("ShaderNodeValToRGB")
    fall.color_ramp.interpolation = "EASE"
    low, high = fall.color_ramp.elements
    low.position, low.color = 0.0, (0.40, 0.40, 0.40, 1)
    high.position, high.color = 1.0, (0.34, 0.34, 0.34, 1)
    fall.color_ramp.elements.new(bulb).color = (1, 1, 1, 1)
    weave = tree.nodes.new("ShaderNodeTexNoise")
    weave.inputs["Scale"].default_value, weave.inputs["Detail"].default_value = 900, 2
    threads = tree.nodes.new("ShaderNodeMapRange")
    threads.inputs["To Min"].default_value, threads.inputs["To Max"].default_value = 0.72, 1.28
    level = tree.nodes.new("ShaderNodeMath")
    level.operation = "MULTIPLY"
    power = tree.nodes.new("ShaderNodeMath")
    power.name = power.label = "Power"
    power.operation = "MULTIPLY"
    # The eye adapts to a lit shade: the camera sees its colour, the room gets its whole light.
    ray = tree.nodes.new("ShaderNodeLightPath")
    seen = tree.nodes.new("ShaderNodeMapRange")
    seen.inputs["To Min"].default_value = 1.0
    # Where it faces the eye one looks through the cloth at the bulb; the sides stay amber.
    rim = tree.nodes.new("ShaderNodeLayerWeight")
    glare = tree.nodes.new("ShaderNodeMapRange")
    glare.inputs["To Min"].default_value, glare.inputs["To Max"].default_value = 0.34, 0.014
    tree.links.new(rim.outputs["Facing"], glare.inputs["Value"])
    tree.links.new(glare.outputs["Result"], seen.inputs["To Max"])
    dimmed = tree.nodes.new("ShaderNodeMath")
    dimmed.operation = "MULTIPLY"
    axes = tree.nodes.new("ShaderNodeTexCoord")
    link = tree.links.new
    link(ray.outputs["Is Camera Ray"], seen.inputs["Value"])
    link(power.outputs[0], dimmed.inputs[0])
    link(seen.outputs["Result"], dimmed.inputs[1])
    link(axes.outputs["UV"], split.inputs[0])
    link(axes.outputs["UV"], weave.inputs["Vector"])
    link(split.outputs["Y"], height.inputs[0])
    link(height.outputs[0], fall.inputs["Fac"])
    link(weave.outputs["Fac"], threads.inputs["Value"])
    link(fall.outputs["Color"], level.inputs[0])
    link(threads.outputs["Result"], level.inputs[1])
    link(level.outputs[0], power.inputs[0])
    link(dimmed.outputs[0], node.inputs["Emission Strength"])
    return mat


def thin_cloth(name: str, color: Triple, through: float, holes: float) -> Mat:
    """Woven cloth that scatters light through and leaks some between its threads."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    diffuse = tree.nodes.new("ShaderNodeBsdfDiffuse")
    passing = tree.nodes.new("ShaderNodeBsdfTranslucent")
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    diffuse.inputs["Color"].default_value = (*color, 1)
    passing.inputs["Color"].default_value = (*color, 1)
    both, weave = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeMixShader")
    both.inputs[0].default_value = through
    axes = tree.nodes.new("ShaderNodeTexCoord")
    threads = []
    for direction in ("X", "Y"):
        wave = tree.nodes.new("ShaderNodeTexWave")
        wave.bands_direction = direction
        wave.inputs["Scale"].default_value = 420
        wave.inputs["Distortion"].default_value = 0.6
        tree.links.new(axes.outputs["UV"], wave.inputs["Vector"])
        threads.append(wave)
    gap = tree.nodes.new("ShaderNodeMath")
    gap.operation = "MULTIPLY"
    tree.links.new(threads[0].outputs["Fac"], gap.inputs[0])
    tree.links.new(threads[1].outputs["Fac"], gap.inputs[1])
    leak = tree.nodes.new("ShaderNodeMath")
    leak.operation = "MULTIPLY_ADD"
    leak.inputs[1].default_value, leak.inputs[2].default_value = holes * 2, holes * 0.5
    tree.links.new(gap.outputs[0], leak.inputs[0])
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(diffuse.outputs[0], both.inputs[1])
    tree.links.new(passing.outputs[0], both.inputs[2])
    tree.links.new(leak.outputs[0], weave.inputs[0])
    tree.links.new(both.outputs[0], weave.inputs[1])
    tree.links.new(clear.outputs[0], weave.inputs[2])
    tree.links.new(weave.outputs[0], out.inputs[0])
    return mat

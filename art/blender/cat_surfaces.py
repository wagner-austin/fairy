"""Room-only PBR materials, printed art and the window garden."""

from __future__ import annotations

from pathlib import Path

import bpy
from bear_mesh import make_principled
from cat_model import Point
from mathutils import Vector

SOURCES = Path(__file__).resolve().parents[2] / "assets" / "room-sources"
Mat = bpy.types.Material


def _image(name: str, linear: bool = False) -> bpy.types.Image:
    img = bpy.data.images.load(str(SOURCES / name), check_existing=True)
    if linear:
        img.colorspace_settings.name = "Non-Color"
    if not img.packed_file:
        img.pack()
    return img


def surface(
    name: str, asset: str, repeat: Point, tint: Point = (1, 1, 1), cloth: bool = False
) -> Mat:
    """Box-project a material across seams and expose physical roughness and relief."""
    mat = make_principled(name, tint, 0.58, sheen=0.19 if cloth else 0)
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    axes = tree.nodes.new("ShaderNodeTexCoord")
    coord = tree.nodes.new("ShaderNodeVectorMath")
    coord.operation = "MULTIPLY"
    coord.inputs[1].default_value = repeat
    tree.links.new(axes.outputs["Generated"], coord.inputs[0])
    for channel in ("Diffuse", "Rough", "nor_gl"):
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = _image(f"{asset}_{channel}.jpg", channel != "Diffuse")
        tex.projection = "BOX"
        tex.projection_blend = 0.19
        tree.links.new(coord.outputs[0], tex.inputs[0])
        if channel == "Rough":
            tree.links.new(tex.outputs[0], shader.inputs["Roughness"])
        elif channel == "nor_gl":
            normal = tree.nodes.new("ShaderNodeNormalMap")
            normal.space = "OBJECT"
            normal.inputs["Strength"].default_value = 0.14 if cloth else 0.085
            tree.links.new(tex.outputs[0], normal.inputs["Color"])
            tree.links.new(normal.outputs[0], shader.inputs["Normal"])
        else:
            multiply = tree.nodes.new("ShaderNodeMixRGB")
            multiply.blend_type = "MULTIPLY"
            multiply.inputs[0].default_value = 1
            multiply.inputs[2].default_value = (*tint, 1)
            tree.links.new(tex.outputs[0], multiply.inputs[1])
            tree.links.new(multiply.outputs[0], shader.inputs["Base Color"])
    return mat


def print_art(artwork: int, loc: Point, width: float, height: float, rotation: Point) -> None:
    """Place a UV-mapped reproduction inside a physical frame or on a cover."""
    mat = make_principled("Giclée", (0.87, 0.83, 0.71), 0.73)
    tree = mat.node_tree
    art = tree.nodes.new("ShaderNodeTexImage")
    art.image = _image(f"{artwork}.jpg")
    tree.links.new(art.outputs[0], tree.nodes["Principled BSDF"].inputs["Base Color"])
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rotation)
    canvas = bpy.context.object
    canvas.name = f"Print {artwork}"
    canvas.scale = (width, height, 1)
    canvas.data.materials.append(mat)


def plant(number: int, loc: Point, h: float, angle: float) -> None:
    """Keep the scanned leaves, stalks, soil and ceramic vessel in their authored pose."""
    name = f"potted_plant_{number:02}"
    existing = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(SOURCES / name / (name + ".gltf")))
    parts = set(bpy.context.scene.objects) - existing
    bounds = [
        (o.matrix_world @ Vector(c)).z for o in parts if o.type == "MESH" for c in o.bound_box
    ]
    scale = h / (max(bounds) - min(bounds))
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    for obj in parts:
        if obj.parent is None:
            obj.parent = root
    root.rotation_euler.z = angle
    root.scale = (scale,) * 3
    root.location = Vector(loc) - Vector((0, 0, min(bounds) * scale))
    for img in bpy.data.images:
        if img.source == "FILE" and not img.packed_file and img.filepath:
            img.pack()

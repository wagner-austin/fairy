"""Seated seal-point companion in the Bear studio's normalized height coordinates."""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from bear_groom import Groom, build_fur, fur_material
from bear_mesh import H, _add_part, _remeshed, make_principled, raycast_front
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from numpy.typing import NDArray

Point = tuple[float, float, float]
Field = NDArray[np.float64]
EYE_X, EYE_Z = 0.079, 0.738


def _ear(v: Vector) -> Vector:
    # Narrow the crown and scoop the front of the pinna.
    u = (v.z + 1) / 2
    return Vector((v.x * (1.38 - 1.08 * u), v.y + 0.76 * min(v.y, 0) ** 2, v.z))


def _skin() -> bpy.types.Object:
    bm = bmesh.new()
    _add_part(bm, (0, 0.068, 0.272), (0.184, 0.206, 0.261))
    _add_part(bm, (0, -0.019, 0.465), (0.151, 0.146, 0.207), (23, 0, 0))
    _add_part(bm, (0, -0.069, 0.714), (0.201, 0.162, 0.174))
    _add_part(bm, (0, -0.19, 0.637), (0.081, 0.063, 0.06))
    for s in (-1, 1):
        _add_part(bm, (s * 0.142, -0.046, 0.874), (0.085, 0.061, 0.135), (1, 19 * s, -14 * s), _ear)
        _add_part(bm, (s * 0.087, -0.127, 0.684), (0.106, 0.087, 0.092))
        _add_part(bm, (s * 0.041, -0.213, 0.664), (0.059, 0.051, 0.046))
        _add_part(bm, (s * 0.14, 0.079, 0.168), (0.102, 0.141, 0.166), (-22, 0, 0))
        _add_part(bm, (s * 0.165, -0.025, 0.059), (0.073, 0.118, 0.055))
        _add_part(bm, (s * 0.078, -0.106, 0.269), (0.065, 0.08, 0.211), (-12, s * 3, 0))
        _add_part(bm, (s * 0.071, -0.17, 0.065), (0.067, 0.088, 0.061))
        for toe in (-1, 0, 1):
            _add_part(
                bm,
                (s * 0.071 + toe * 0.036, -0.231 + 0.012 * abs(toe), 0.044),
                (0.028, 0.036, 0.037),
            )
    obj = _remeshed(bm, "Emma")
    for v in obj.data.vertices:
        v.co.z = max(0, v.co.z - 0.009 * H)
    return obj


def _tail() -> bpy.types.Object:
    bm = bmesh.new()
    # Tuck the root inside the haunch before the curve sweeps round the paw.
    for t in np.linspace(0, 1, 50):
        a = 2.18 * t - 0.67
        r = 0.055 - 0.014 * t
        _add_part(
            bm,
            (
                0.074 + 0.264 * math.cos(a) - 0.19 * (1 - t) ** 6,
                0.014 - 0.372 * math.sin(a) - 0.065 * (1 - t) ** 6,
                r + 0.077 * (1 - t) ** 5 - 0.003,
            ),
            (r, r, r),
        )
    return _remeshed(bm, "Curled tail")


def _seal(p: Field) -> Field:
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    mask = (x / 0.158) ** 2 + ((z - 0.703) / 0.13) ** 2
    face = np.clip((1.24 - mask) * 1.55, 0, 1) * np.clip((-y - 0.104) * 17, 0, 1)
    ears = np.clip((z - 0.762 + 0.39 * (x - 0.1)) * 10, 0, 1)
    paws = np.clip((0.204 - z) * 7, 0, 1) * np.clip((-y + 0.045) * 9, 0, 1)
    return np.maximum.reduce([face, ears, paws, np.clip(y + 0.05, 0, 0.34)])


def _coat(obj: bpy.types.Object, count: int, tail: bool) -> None:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = obj.data
    coords = np.array([v.co[:] for v in mesh.vertices])
    mesh.attributes.new("rest_position", "FLOAT_VECTOR", "POINT").data.foreach_set(
        "vector", coords.ravel()
    )
    p = coords / H
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    length = np.full(len(p), 0.63 if tail else 1.0)
    if not tail:
        face = np.clip((-y - 0.125) * 16, 0, 1) * np.clip((z - 0.56) * 15, 0, 1)
        length -= 0.69 * face + 0.46 * np.clip((z - 0.805) * 12, 0, 1)
        length -= 0.53 * np.clip((0.23 - z) * 14, 0, 1)
        length -= 0.28 * np.clip((0.44 - z) * 15, 0, 1)
        length += 0.32 * np.exp(-(((z - 0.55) / 0.09) ** 2))
        eye = ((x - EYE_X) / 0.055) ** 2 + ((z - EYE_Z) / 0.044) ** 2
        length[(eye < 1.12) & (y < -0.16)] = 0.055
    fields = {"P": p, "mask": np.clip(z * 80, 0, 1), "length": np.maximum(length, 0.045)}
    groom = Groom(obj, fields, count)
    base = make_principled("Undercoat", (0.5, 0.35, 0.21), 0.84)
    mesh.materials.append(base)
    hair = fur_material()
    fur = build_fur(obj, groom, hair)
    fur.name = obj.name + " guard hairs"
    for mat, data, domain, points in (
        (base, mesh, "POINT", p),
        (hair, fur.data, "CURVE", groom.root / H),
    ):
        shade = np.ones(len(points)) if tail else _seal(points)
        data.attributes.new("seal", "FLOAT", domain).data.foreach_set("value", shade)
        tree = mat.node_tree
        attr = tree.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "seal"
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.73, 0.53, 0.34, 1)
        ramp.color_ramp.elements.new(0.54).color = (0.3, 0.15, 0.074, 1)
        ramp.color_ramp.elements[2].color = (0.035, 0.013, 0.009, 1)
        tree.links.new(attr.outputs["Fac"], ramp.inputs["Fac"])
        if mat == base:
            dest = tree.nodes["Principled BSDF"].inputs["Base Color"]
        else:
            old = next(n for n in tree.nodes if n.type == "VALTORGB" and n != ramp)
            dest = old.outputs["Color"].links[0].to_socket
            tree.nodes.remove(old)
        tree.links.new(ramp.outputs["Color"], dest)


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


def _features(obj: bpy.types.Object) -> None:
    bvh = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    ink = make_principled("Sable", (0.006, 0.003, 0.003), 0.46)
    glass = make_principled("Pupil", (0.001, 0.002, 0.005), 0.14, coat=0.6)
    blue = make_principled("Iris", (0.025, 0.19, 0.33), 0.23, coat=0.35)
    tree = blue.node_tree
    coords = tree.nodes.new("ShaderNodeTexCoord")
    axis = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coords.outputs["Generated"], axis.inputs[0])
    gradient = tree.nodes.new("ShaderNodeValToRGB")
    gradient.color_ramp.elements[0].color = (0.06, 0.46, 0.7, 1)
    gradient.color_ramp.elements[1].color = (0.003, 0.015, 0.055, 1)
    tree.links.new(axis.outputs["Z"], gradient.inputs["Fac"])
    tree.links.new(gradient.outputs[0], tree.nodes["Principled BSDF"].inputs["Base Color"])
    whisker = make_principled("Whisker", (0.84, 0.66, 0.47), 0.44)
    rose = make_principled("Velvet", (0.19, 0.069, 0.054), 0.83, sheen=0.15)
    for s in (-1, 1):
        x = EYE_X * s
        y = raycast_front(bvh, x, EYE_Z).y / H - 0.004
        oval("Lid", (x, y, EYE_Z), (0.05, 0.021, 0.038), ink, -0.21 * s)
        oval("Iris", (x, y - 0.006, EYE_Z), (0.043, 0.021, 0.034), blue, -0.21 * s)
        oval("Pupil", (0.97 * x, y - 0.014, EYE_Z + 0.003), (0.029, 0.016, 0.031), glass)
        pinna = oval("Pinna", (0.15 * s, -0.064, 0.889), (0.047, 0.012, 0.073), rose, -0.34 * s)
        for v in pinna.data.vertices:
            v.co.x *= 0.85 - 0.48 * v.co.z
        _line(
            [
                (0, -0.265, 0.66),
                (0, -0.258, 0.639),
                (0.025 * s, -0.254, 0.63),
                (0.053 * s, -0.252, 0.642),
            ],
            0.0026,
            ink,
        )
        for i in range(5):
            z = 0.663 - 0.006 * i
            _line(
                [
                    (s * (0.043 + (i % 2) * 0.014), -0.248, z),
                    (s * 0.158, -0.285, z + 0.025 - 0.008 * i),
                    (s * (0.31 - 0.009 * i), -0.236, z + 0.024 - 0.025 * i),
                ],
                0.00069,
                whisker,
            )
    nose = oval(
        "Nose",
        (0, -0.266, 0.671),
        (0.028, 0.016, 0.017),
        make_principled("Nose leather", (0.048, 0.014, 0.013), 0.35),
    )
    for v in nose.data.vertices:
        v.co.x *= 0.9 + 0.6 * v.co.z


def build_cat(strands: int) -> None:
    """Build the mesh and bind the shared surface groom before placing facial details."""
    obj = _skin()
    tail_count = strands // 8
    _coat(obj, strands - tail_count, False)
    _features(obj)
    tail = _tail()
    deps = bpy.context.evaluated_depsgraph_get()
    if not BVHTree.FromObject(obj, deps).overlap(BVHTree.FromObject(tail, deps)):
        raise ValueError("Tail does not meet the haunch")
    _coat(tail, tail_count, True)

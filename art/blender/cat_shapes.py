"""Joinery and turned shapes for Emma's room, all in metres."""

from __future__ import annotations

import math
from collections.abc import Callable

import bpy
import numpy as np
from cat_materials import Mat, Triple
from mathutils import Vector

TAU = math.tau
Field = np.ndarray


def link(name: str, data: bpy.types.ID, mat: Mat | None = None) -> bpy.types.Object:
    """Put a new datablock into the scene with one material."""
    if mat is not None:
        data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def block(name: str, loc: Triple, size: Triple, mat: Mat, bevel: float = 0.004) -> bpy.types.Object:
    """A board or panel with softened edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    edge = obj.modifiers.new("Edge", "BEVEL")
    edge.width, edge.segments = min(bevel, min(size) * 0.49), 4
    obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    return obj


def tube(
    name: str, points: list[Triple] | Field, radius: float, mat: Mat, loop: bool = False
) -> bpy.types.Object:
    """A round bar, cord or seam along the given points."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", radius, 5
    curve.use_fill_caps = True
    path = np.asarray(points, dtype=float)
    line = curve.splines.new("POLY")
    line.points.add(len(path) - 1)
    line.points.foreach_set("co", np.column_stack([path, np.ones(len(path))]).ravel())
    line.use_cyclic_u, line.use_smooth = loop, True
    return link(name, curve, mat)


def sheet(
    name: str,
    shape: Callable[[Field, Field], Field],
    n: int,
    m: int,
    mat: Mat | None,
    size: tuple[float, float] = (1, 1),
    around: bool = False,
) -> bpy.types.Object:
    """A smooth grid of ``shape(u, v)`` with UVs in metres; ``around`` closes the u side."""
    u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1), indexing="ij")
    if around:
        u, v = u[:-1], v[:-1]
    points = shape(u.ravel(), v.ravel())
    rows = u.shape[0]
    i, j = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    i, j = i.ravel(), j.ravel()
    a, b = i * (m + 1) + j, (i + 1) % rows * (m + 1) + j
    faces = np.stack([a, b, b + 1, a + 1], axis=1)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    mesh.update()
    corner = np.stack(
        [np.stack([i + di, j + dj], axis=1) for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1))], axis=1
    )
    layer = mesh.uv_layers.new(name="UV")
    layer.data.foreach_set("uv", (corner / (n, m) * size).astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return link(name, mesh, mat)


def lathe(name: str, profile: list[tuple[float, float]], loc: Triple, mat: Mat) -> bpy.types.Object:
    """Turn ``(radius, height)`` points around a vertical axis."""
    path = np.array(profile)
    steps = np.linspace(0, len(path) - 1, 24 * (len(path) - 1) + 1)
    r = np.interp(steps, np.arange(len(path)), path[:, 0])
    z = np.interp(steps, np.arange(len(path)), path[:, 1])
    kernel = np.array([1, 2, 3, 2, 1]) / 9
    for _ in range(2):
        r[2:-2], z[2:-2] = np.convolve(r, kernel, "valid"), np.convolve(z, kernel, "valid")

    def turned(u: Field, v: Field) -> Field:
        k = np.rint(v * (len(r) - 1)).astype(int)
        a = u * TAU
        return np.stack([r[k] * np.cos(a), r[k] * np.sin(a), z[k]], axis=1) + np.array(loc)

    return sheet(name, turned, 128, len(r) - 1, mat, around=True)


def aim(obj: bpy.types.Object, target: Triple) -> None:
    """Turn a light or camera toward a point."""
    way = Vector(target) - obj.location
    obj.rotation_euler = way.to_track_quat("-Z", "Y").to_euler()


def freeze(obj: bpy.types.Object) -> bpy.types.Object:
    """Replace the object's mesh by its evaluated shape and drop its modifiers."""
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), depsgraph=graph)
    obj.modifiers.clear()
    obj.data = mesh
    return obj

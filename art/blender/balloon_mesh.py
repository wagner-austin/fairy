"""Watertight foil envelopes built from reference silhouettes, with welded hems."""

from __future__ import annotations

import bpy
import numpy as np
from balloon_contours import contour_displacements
from balloon_reference import Letter, edge_distance, membrane
from numpy.typing import NDArray

SURFACE_RELIEF = 0.65


def foil_material(
    name: str,
    roughness: float,
    color: tuple[float, float, float, float] = (0.95, 0.56, 0.008, 1),
    metallic: float = 1.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Coat Weight"].default_value = 0.03
    shader.inputs["Coat Roughness"].default_value = 0.08
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 850
    noise.inputs["Detail"].default_value = 2
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.015
    bump.inputs["Distance"].default_value = 0.00003
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def build_letter(
    letter: Letter,
    mask: NDArray[np.bool_],
    metres_per_pixel: float,
    body: bpy.types.Material,
    weld: bpy.types.Material,
    crease_guide: NDArray[np.float64],
) -> bpy.types.Object:
    h, w = mask.shape
    distance = edge_distance(mask)
    # Inflate to the outline: the former two-pixel flat flange read as a
    # pale border. Only the thin side wall is now the welded join.
    inflated = mask
    pressure = membrane(inflated)
    crown = np.sqrt(pressure) * 2.10
    gy, gx = np.gradient(pressure)
    yy, xx = np.indices(mask.shape)
    norm = np.maximum(np.hypot(gx, gy), 0.1)
    # Pleats run into the envelope from its perimeter; they taper out before
    # the broad crown. Unlike noise alone, their direction follows the seam.
    edge_x = xx - distance * gx / norm
    edge_y = yy - distance * gy / norm
    phase = edge_x * 1.61 + edge_y * 1.37
    # Slightly irregular gathered folds interrupt the continuous reflected
    # rim. Their relief dies away into the taut centre of each foil panel.
    phase += 0.35 * np.sin(edge_x * 0.19 - edge_y * 0.13)
    wrinkles = 0.35 * np.sin(phase) * np.exp(-distance / 9.0)
    wrinkles *= np.minimum(distance / 2, 1)
    # Shallow, broad unevenness changes reflections without looking dented
    # or giving the inflated letter a rubbery deformation.
    wrinkles += 0.06 * np.sin(xx * 0.24 + yy * 0.17) * np.sin(yy * 0.29)
    # Operator review retained the puff and finish but requested gentler
    # deformation. Scale the detail together without changing inflation.
    depth = np.where(inflated, np.maximum(0.25, crown + SURFACE_RELIEF * wrinkles), 0.18)
    crease_falloff = (0.25 + 0.75 * np.exp(-distance / 8)) * np.minimum(distance / 4, 1)
    depth += np.where(inflated, SURFACE_RELIEF * 1.6 * crease_guide * crease_falloff, 0)
    # Average cell depths at grid corners. Using shared corners closes both
    # panels and all interior counters without a triangulated-font shortcut.
    corner = np.zeros((h + 1, w + 1))
    counts = np.zeros_like(corner)
    for dy, dx in ((0, 0), (1, 0), (0, 1), (1, 1)):
        corner[dy : dy + h, dx : dx + w] += depth * mask
        counts[dy : dy + h, dx : dx + w] += mask
    corner /= np.maximum(counts, 1)
    corner[(counts > 0) & (counts < 4)] = 0.08
    ys, xs = np.nonzero(counts)
    indices = np.full(corner.shape, -1, dtype=np.int32)
    indices[ys, xs] = np.arange(len(xs))
    center_x, center_y = w / 2, h / 2
    vertices = [
        (
            (float(x) - center_x) * metres_per_pixel,
            sign * float(corner[y, x]) * metres_per_pixel,
            (center_y - float(y)) * metres_per_pixel,
        )
        for sign in (-1, 1)
        for y, x in zip(ys, xs, strict=True)
    ]
    n = len(xs)
    faces: list[tuple[int, ...]] = []
    material_indices: list[int] = []
    boundaries: dict[tuple[int, int], int] = {}
    for y, x in zip(*np.nonzero(mask), strict=True):
        a, b = int(indices[y, x]), int(indices[y, x + 1])
        c, d = int(indices[y + 1, x + 1]), int(indices[y + 1, x])
        faces.extend(((a, d, c, b), (a + n, b + n, c + n, d + n)))
        material_indices.extend([0, 0])
        for first, second in ((a, b), (b, c), (c, d), (d, a)):
            reverse = (second, first)
            if reverse in boundaries:
                del boundaries[reverse]
            else:
                boundaries[first, second] = 1
    for a, b in boundaries:
        faces.append((a, b, b + n, a + n))
        material_indices.append(1)
    offsets = contour_displacements(indices, boundaries)
    vertices = [
        (x + offsets[i % n, 0] * metres_per_pixel, y, z - offsets[i % n, 1] * metres_per_pixel)
        for i, (x, y, z) in enumerate(vertices)
    ]
    mesh = bpy.data.meshes.new(letter.name + "_sealed_envelope")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(body)
    mesh.materials.append(weld)
    mesh.update()
    obj = bpy.data.objects.new(letter.name, mesh)
    bpy.context.collection.objects.link(obj)
    x0, y0, _, _ = letter.bounds
    obj.location = (
        (x0 + center_x - 600) * metres_per_pixel,
        0,
        (600 - y0 - center_y) * metres_per_pixel,
    )
    for polygon, material_index in zip(mesh.polygons, material_indices, strict=True):
        polygon.use_smooth = True
        polygon.material_index = material_index
    # Preserve the traced silhouette; smooth normals, not the measured outline.
    obj["reference_bounds_px"] = list(letter.bounds)
    obj["reference_letter"] = letter.name.split("_", 1)[1]
    obj["scale_calibrated"] = False
    obj["depth_measured"] = False
    obj["construction"] = "two foil panels, perimeter weld, inferred inflated depth"
    # The closed-loop contour pass already rounds the outline. A subsequent
    # all-vertex smoother would pull it toward the interior pixel grid again.
    return obj

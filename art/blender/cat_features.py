"""The cat's icy eyes, wet lid margins and white whiskers, set in the skull's own frame."""

from __future__ import annotations

import math

import bpy
import numpy as np
from bear_mesh import make_principled
from cat_coat import hair_material, strands
from cat_fields import Field, curve, ramp
from cat_head import CORNER, LID, drowsy, eye_centers, eye_frame, lid_edges
from cat_lids import closed_lid_seam_curve
from cat_skin import Skin
from cat_skin import points as skin_points
from mathutils import Matrix, Vector

IRIS = 0.67


def _dome(
    name: str, radius: Field, frame: Field, center: Vector, limit: float
) -> tuple[bpy.types.Object, Field, Field]:
    """A polar grid around the pupil axis; returns polar angle and turn per vertex."""
    rings, spokes = radius.shape[0], 256
    polar = np.repeat(np.linspace(0, limit, rings), spokes)
    turn = np.tile(np.linspace(0, 2 * np.pi, spokes, endpoint=False), rings)
    r = np.repeat(radius, spokes)
    d = np.stack(
        [np.sin(polar) * np.cos(turn), np.cos(polar), np.sin(polar) * np.sin(turn)], axis=1
    )
    points = (d * r[:, None]) @ frame.T + np.array(center)
    i, j = np.meshgrid(np.arange(rings - 1), np.arange(spokes), indexing="ij")
    a, b = (i * spokes + j).ravel(), (i * spokes + (j + 1) % spokes).ravel()
    faces = np.stack([a, b, b + spokes, a + spokes], axis=1)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    mesh.update()
    if mesh.polygons[-1].normal.dot(mesh.polygons[-1].center - center) < 0:
        mesh.flip_normals()  # a cornea seen from its inside would mirror like glass under water
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj, polar, turn


def _iris_colors(polar: Field, turn: Field, seed: int, drop: float, close: float = 0.0) -> Field:
    """Icy blue with radial fibres, a paler collar, a dark limbal ring and an oval pupil."""
    rng = np.random.default_rng(seed)
    fibres = np.zeros_like(turn)
    for k in range(60):
        beat = rng.integers(9, 110)
        fibres += rng.normal() * np.sin(beat * turn + rng.uniform(0, 6.28) + 5 * polar * (k % 3))
    fibres = np.clip(fibres / 7.0, -1.6, 1.6)
    s = polar / IRIS
    # Slate blue threads round the pupil open into a pale icy ring towards the edge.
    inner, middle = np.array([0.112, 0.143, 0.208]), np.array([0.460, 0.508, 0.566])
    rim = np.array([0.430, 0.474, 0.515])
    thread = 0.03 * np.sin(23 * turn) + 0.03 * np.sin(41 * turn + 1.7) + 0.07 * fibres
    color = inner + (middle - inner) * ramp(s + thread, 0.42, 0.84)[:, None]
    color = color + (rim - color) * ramp(s, 0.86, 0.98)[:, None]
    # Fine crossing folds break the threads up, so the ring reads as tissue and not as rays.
    beats, rows = rng.integers(18, 64, 24), rng.normal(0, 26, 24)
    folds = np.cos(np.outer(turn, beats) + np.outer(s, rows) + rng.uniform(0, 6.28, 24)).sum(axis=1)
    color *= (1 + (0.055 * fibres + 0.040 * folds) * ramp(s, 0.2, 0.45))[:, None]
    # The upper lid and its hair keep the light off the top of the iris; only shadow follows close.
    lid_drop = drop + close * max(0.0, 0.985 - drop)
    shadow = ramp(np.sin(polar) * np.sin(turn), 0.40 - lid_drop, -0.36 - 0.5 * lid_drop)
    color *= (0.15 + 0.89 * shadow)[:, None]
    color *= (1 - 0.45 * ramp(s, 0.84, 0.97))[:, None]  # and it darkens towards its edge
    color += (np.array([0.010, 0.012, 0.016]) - color) * ramp(s, 0.955, 1.02)[:, None]
    white = np.array([0.045, 0.026, 0.024])
    color += (white - color) * ramp(s, 1.03, 1.12)[:, None]
    x, z = np.sin(polar) * np.cos(turn), np.sin(polar) * np.sin(turn)
    # Hold pupil width and glint at resting 0.16 during blinks so a blink never narrows the pupil.
    pupil_drop = min(drop, 0.16)
    oval = np.hypot(x / (0.285 - 0.35 * pupil_drop), z / 0.375)
    glint = max(0.0, 1 - 3.0 * pupil_drop)
    deep = glint * np.array([0.0095, 0.0050, 0.0036]) * ramp(z, 0.30, -0.25)[:, None] + 0.0010
    return np.clip(deep + (color - deep) * ramp(oval, 0.92, 1.05)[:, None], 0.001, 1)


def _iris_material() -> bpy.types.Material:
    mat = make_principled("Iris", (0.4, 0.6, 0.8), 0.55)
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    paint = tree.nodes.new("ShaderNodeAttribute")
    paint.attribute_name = "iris"
    tree.links.new(paint.outputs["Color"], shader.inputs["Base Color"])
    shader.inputs["Specular IOR Level"].default_value = 0.1
    return mat


def _cornea_material() -> bpy.types.Material:
    """Clear film: Fresnel reflection over full transparency, so the iris stays lit."""
    mat = bpy.data.materials.new("Cornea")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    mix = tree.nodes.new("ShaderNodeMixShader")
    fresnel = tree.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.42
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    gloss = tree.nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = 0.020
    tree.links.new(fresnel.outputs["Fac"], mix.inputs["Fac"])
    tree.links.new(clear.outputs["BSDF"], mix.inputs[1])
    tree.links.new(gloss.outputs["BSDF"], mix.inputs[2])
    tree.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def _rim(
    center: Vector,
    radius: float,
    frame: Field,
    mat: bpy.types.Material,
    drop: float,
    close: float = 0.0,
) -> bpy.types.Object:
    """A thin wet margin along both lids."""
    u = np.concatenate([np.linspace(-CORNER, LID, 60), np.linspace(LID, -CORNER, 60)[1:-1]])
    top, low = lid_edges(u)
    w = np.where(np.arange(len(u)) < 60, top, low)
    d = np.stack([np.sin(u) * np.cos(w), np.cos(u) * np.cos(w), np.sin(w)], axis=1)
    path = drowsy(d @ frame.T * (radius + 0.0009) + np.array(center), drop, close)
    data = bpy.data.curves.new("Lid margin", "CURVE")
    data.dimensions, data.bevel_depth, data.bevel_resolution = "3D", 0.00022, 4
    line = data.splines.new("POLY")
    line.points.add(len(path) - 1)
    line.points.foreach_set("co", np.column_stack([path, np.ones(len(path))]).ravel())
    line.use_cyclic_u = True
    data.materials.append(mat)
    obj = bpy.data.objects.new("Lid margin", data)
    bpy.context.collection.objects.link(obj)
    return obj


def _tear(center: Vector, radius: float, frame: Field) -> bpy.types.Object:
    """The film of tears that gathers on the lower lid and catches a thin line of light."""
    u = np.linspace(-0.92 * CORNER, 0.90 * LID, 70)
    _, low = lid_edges(u)
    w = low + 0.022
    d = np.stack([np.sin(u) * np.cos(w), np.cos(u) * np.cos(w), np.sin(w)], axis=1)
    path = d @ frame.T * (radius * 1.012) + np.array(center)
    thick = 0.00012 * np.sin(np.linspace(0.06, np.pi - 0.06, len(u))) ** 0.5
    mat = make_principled("Tear film", (0.55, 0.52, 0.50), 0.04)
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Transmission Weight"].default_value = 1.0
    shader.inputs["IOR"].default_value = 1.34
    return strands("Cornea tear", path[None], thick[None], mat)


def creases(skin: Skin, close: float = 0.0, drop: float = 0.16) -> bpy.types.Object:
    """The cleft below the nose, the mouth, and (when closed) the soft curved eyelid meeting line.

    Each is a dark thread laid on the skin through points in head millimetres (across, up)
    with its half width there.
    """
    mouth = [(0.0, 11.9, 0.30), (2.6, 10.9, 0.34), (6.0, 9.0, 0.28), (9.8, 6.6, 0.05)]
    lines = [[(side * x, z, r) for x, z, r in mouth] for side in (-1, 1)]
    lines.append([(0.0, 16.6, 0.10), (0.0, 15.2, 0.18), (0.0, 13.6, 0.20), (0.0, 11.9, 0.28)])
    front = np.flatnonzero((skin.head > 0.5) & (skin.skull[:, 1] < -0.036))
    rest = skin.skull[front]
    co = skin_points(skin.obj)[front]
    head = skin.frame[:3, :3]
    head_scale = float(np.linalg.norm(head[:, 0]))
    points, radius = [], []
    for line in lines:
        path = curve(np.array(line), np.linspace(0, 3, 28)) * 0.001
        gap = (rest[:, None, 0] - path[None, :, 0]) ** 2 + (
            rest[:, None, 2] - path[None, :, 1]
        ) ** 2
        share = np.exp(-gap / 0.0011**2)
        spot = share.T @ co / share.sum(axis=0)[:, None]
        points.append(spot + head @ np.array([0, -0.0005, 0]))
        radius.append(path[:, 2] * head_scale)
    if close > 0.0:
        for side in (-1.0, 1.0):
            seam = closed_lid_seam_curve(side, drop, close, steps=28)
            if seam is not None:
                local_pts, local_radii = seam
                points.append(local_pts @ head.T + skin.frame[:3, 3])
                radius.append(local_radii * head_scale)
    dark = make_principled("Crease", (0.0016, 0.0012, 0.0011), 0.85)
    dark.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.05
    return strands("Creases", np.array(points), np.array(radius), dark)


def eyes(place: Matrix, drop: float, close: float = 0.0) -> list[bpy.types.Object]:
    """Recessed iris, clear cornea and lid margin on either side, sunk by ``drop`` and ``close``."""
    made = []
    iris_mat, cornea_mat = _iris_material(), _cornea_material()
    wet = make_principled("Lid margin", (0.0060, 0.0040, 0.0036), 0.26)
    for side, (center, radius) in zip((-1.0, 1.0), eye_centers(), strict=True):
        frame = np.array(eye_frame(side))
        polar = np.linspace(0, 1.45, 150)
        plane = radius * 0.90 * math.cos(IRIS) / np.cos(np.minimum(polar, IRIS))
        inner = np.where(
            polar < IRIS, 0.35 * (plane + radius * 0.10) + 0.64 * radius, radius * 0.985
        )
        ball, angle, turn = _dome("Iris", inner, frame, center, 1.45)
        paint = np.column_stack([_iris_colors(angle, turn, 60, drop, close), np.ones(len(angle))])
        layer = ball.data.attributes.new("iris", "FLOAT_COLOR", "POINT")
        layer.data.foreach_set("color", paint.astype(np.float32).ravel())
        ball.data.materials.append(iris_mat)
        bulge = radius * (1 + 0.045 * np.clip(1 - (polar / 0.85) ** 2, 0, 1) ** 1.5)
        cornea, _, _ = _dome("Cornea", bulge, frame, center, 1.45)
        cornea.data.materials.append(cornea_mat)
        made += [
            ball,
            cornea,
            _rim(center, radius, frame, wet, drop, close),
            _tear(center, radius, frame),
        ]
    for obj in made:
        obj.matrix_world = place
    return made


def whiskers(skin: Skin, seed: int) -> bpy.types.Object:
    """White vibrissae in four staggered rows, with brow and cheek hairs."""
    rng = np.random.default_rng(seed + 33)
    head = np.flatnonzero(skin.head > 0.5)
    rest = skin.skull[head]
    roots, ways, sizes = [], [], []
    for side in (-1.0, 1.0):
        for row in range(4):
            for column in range(3):
                back = (column + 0.5 * (row % 2)) / 2.5
                roots.append((side * (1.05 + 0.62 * back), -5.45 + 1.05 * back, 2.20 - 0.33 * row))
                rise = 0.14 - 0.24 * row + rng.normal(0, 0.05)
                ways.append((side * (0.95 + 0.1 * back), -0.30 + 0.62 * back, rise))
                sizes.append(2.3 + 2.9 * back + rng.uniform(-0.6, 0.8))
        for k in range(5):
            roots.append((side * (1.5 + 0.28 * k), -3.6, 5.45 + 0.1 * (k % 2)))
            ways.append((side * (0.25 + 0.2 * k), -0.20, 1.0 - 0.08 * k))
            sizes.append(rng.uniform(3.4, 5.6))
        for k in range(2):
            roots.append((side * 3.3, -1.7 - 0.4 * k, 2.4))
            ways.append((side, -0.2, -0.12 - 0.2 * k))
            sizes.append(rng.uniform(2.2, 3.2))
    points = []
    steps = 24
    t = np.linspace(0, 1, steps)
    turn = skin.frame[:3, :3]
    for root, way, size in zip(roots, ways, sizes, strict=True):
        near = head[np.argmin(((rest - np.array(root) * 0.01) ** 2).sum(axis=1))]
        start = np.array(skin.obj.data.vertices[near].co)
        aim = np.array(way) / np.linalg.norm(way)
        droop = np.array([0, 0.10, -0.34]) + rng.normal(0, 0.07, 3)
        path = (aim * t[:, None] + droop * (t**2.2)[:, None]) * size * 0.01
        points.append(start + path @ turn.T)
    n = len(points)
    radius = np.tile(0.000175 * (1 - 0.94 * t**1.3), (n, 1))
    mat = hair_material("Whiskers", (0.98, 0.975, 0.96))
    mat.node_tree.nodes["Principled Hair BSDF"].inputs["Roughness"].default_value = 0.22
    return strands("Whiskers", np.array(points), radius, mat)

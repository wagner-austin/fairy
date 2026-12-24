"""Emma's continuous skin: two licensed sculpts posed, joined and remeshed.

Every vertex of the finished skin keeps its place on the standing cat (``rest``), its hair
direction (``flow``) and its part, so markings and comb are authored on the standing animal.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import bmesh
import bpy
import numpy as np
from cat_fields import Field, curve, moved, ramp, unit
from cat_head import (
    HEAD_SCALE,
    SOURCES,
    crown,
    ear,
    ear_place,
    ear_share,
    eye_gap,
    head_flow,
    head_points,
    lids,
)
from cat_skeleton import NAPE, Bone, Pose, skeleton, transforms
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

HEAD_GROW = 1.20  # against the standing trunk
HEAD_JOINT = np.array([0.0, 0.021, 0.047]) * HEAD_SCALE
BODY, HEAD, TAIL, PAW = 0, 1, 2, 3


@dataclass(frozen=True)
class Skin:
    """The finished surface and what each vertex remembers of the standing cat."""

    obj: bpy.types.Object
    rest: Field
    flow: Field
    part: Field
    head: Matrix
    claws: Field  # posed points of shape (claw, step, 3), from the toe outwards


def _mesh(name: str, v: Field, f: Field) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(v))
    mesh.vertices.foreach_set("co", v.astype(np.float32).ravel())
    mesh.loops.add(len(f) * 3)
    mesh.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
    mesh.polygons.add(len(f))
    mesh.polygons.foreach_set("loop_start", np.arange(0, len(f) * 3, 3, dtype=np.int32))
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _weights(obj: bpy.types.Object, bones: list[Bone]) -> Field:
    """Blender's bone heat on the closed standing sculpt, normalised per vertex."""
    data = bpy.data.armatures.new("Emma bones")
    rig = bpy.data.objects.new("Emma bones", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in bones:
        edit = data.edit_bones.new(bone.name)
        edit.head, edit.tail = bone.start, bone.end
        if bone.parent in data.edit_bones:
            edit.parent = data.edit_bones[bone.parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    weights = np.zeros((len(obj.data.vertices), len(bones)))
    names = {g.index: i for i, b in enumerate(bones) for g in obj.vertex_groups if g.name == b.name}
    for vertex in obj.data.vertices:
        for group in vertex.groups:
            weights[vertex.index, names[group.group]] = group.weight
    total = weights.sum(axis=1)
    if (total < 1e-4).mean() > 0.001:
        raise RuntimeError("bone heat left vertices of the sculpt without weights")
    bpy.data.objects.remove(rig)
    return weights / np.maximum(total, 1e-9)[:, None]


def _stiffen(weights: Field, bones: list[Bone], rest: Field) -> None:
    """Hand the bottom of every paw to its last bone, so the foot moves as one block."""
    low = 1 - ramp(rest[:, 2], 0.020, 0.042)
    order = [bone.name for bone in bones]
    for foot in [name for name in order if name[:4] in ("hind", "fore") and name[5] == "3"]:
        for i in "12":
            above = order.index(foot[:5] + i)
            given = weights[:, above] * low
            weights[:, above] -= given
            weights[:, order.index(foot)] += given


def _slender(v: Field) -> Field:
    """Take in the sculpt's lion ruff, deepen its belly and trim its columnar paws."""
    p = v.copy()
    ruff = ramp(-p[:, 1], 0.135, 0.205) * ramp(p[:, 2], 0.17, 0.25)
    p[:, 0] *= 1 - 0.34 * ruff
    p[:, 2] += (0.272 - p[:, 2]) * 0.40 * ruff
    belly = ramp(-p[:, 2], -0.225, -0.165) * ramp(p[:, 1], -0.100, -0.020)
    belly *= 1 - ramp(p[:, 1], 0.0, 0.05)
    p[:, 2] -= 0.024 * belly
    p[:, 0] *= 1 - 0.18 * ramp(p[:, 1], 0.0, 0.08) * ramp(p[:, 2], 0.13, 0.19)
    # Seen from the front the shoulder is widest high up and slimmer at the elbow.
    slope = ramp(p[:, 2], 0.200, 0.275)
    p[:, 0] *= 1 + ramp(-p[:, 1], 0.05, 0.12) * ramp(p[:, 2], 0.10, 0.16) * (0.130 * slope - 0.040)
    croup = 0.012 * ramp(p[:, 1], 0.085, 0.150)
    p[:, 2] -= croup * ramp(p[:, 2], 0.20, 0.27)  # it falls away before the tail begins
    # Shoulder and thigh stand out from the ribs, with a hollow before and behind them.
    flank = ramp(p[:, 2], 0.140, 0.170) * ramp(p[:, 2], 0.265, 0.225)
    for place, swell in ((0.020, -0.075), (0.072, 0.045), (-0.078, -0.055), (-0.128, 0.020)):
        lean = p[:, 1] - place - 0.30 * (p[:, 2] - 0.20)
        p[:, 0] *= 1 + swell * flank * np.exp(-((lean / (0.013 if swell < 0 else 0.030)) ** 2))
    # The buttocks stand out behind, under the root of the tail.
    seat = ramp(p[:, 1], 0.085, 0.130) * ramp(p[:, 2], 0.125, 0.185) * ramp(p[:, 2], 0.285, 0.250)
    beside = ramp(np.abs(p[:, 0]), 0.010, 0.022) * ramp(p[:, 2], 0.180, 0.205)
    p[:, 1] += (0.012 + 0.003 * beside) * seat * ramp(p[:, 1], 0.170, 0.150)
    # The tail leaves the body thick and tapers from there.
    root = ramp(p[:, 1], 0.142, 0.162) * ramp(p[:, 1], 0.225, 0.170)
    root *= ramp(np.abs(p[:, 0]), 0.034, 0.024) * (np.abs(p[:, 2] - 0.280) < 0.040)
    p[:, 0] *= 1 + 0.30 * root
    p[:, 2] += np.minimum(p[:, 2] - 0.280, 0) * 0.30 * root
    upper = ramp(-p[:, 1], 0.080, 0.125) * ramp(p[:, 2], 0.05, 0.09)
    p[:, 1] += (p[:, 1] + 0.148) * 0.06 * upper * (1 - ramp(p[:, 2], 0.14, 0.19))
    # Below the thigh the sculpt's hind legs are columns: draw them in to slender hocks.
    hock = (p[:, 1] > -0.01) * ramp(p[:, 2], 0.020, 0.050) * ramp(p[:, 2], 0.195, 0.105)
    side = np.sign(p[:, 0])
    p[:, 0] += (side * (0.045 + (np.abs(p[:, 0]) - 0.052) * 0.68) - p[:, 0]) * hock
    p[:, 1] += (0.066 - p[:, 1]) * 0.15 * hock
    for front, middle in ((True, -0.155), (False, 0.035)):
        limb = (p[:, 1] < -0.10) if front else (p[:, 1] > -0.03)
        low = limb * (1 - ramp(p[:, 2], 0.05, 0.11))
        side = np.sign(p[:, 0]) * 0.051
        p[:, 0] += (side - p[:, 0]) * (0.18 + 0.14 * ramp(p[:, 2], 0.042, 0.026)) * low
        p[:, 2] -= p[:, 2] * 0.24 * low
        p[:, 1] += (middle - p[:, 1]) * 0.18 * low
    # Above it the wrist stays nearly as wide as the leg.
    wrist = (p[:, 1] < -0.10) * ramp(p[:, 2], 0.026, 0.040) * ramp(p[:, 2], 0.100, 0.066)
    p[:, 0] += (p[:, 0] - np.sign(p[:, 0]) * 0.051) * 0.12 * wrist
    # The heel of the front paw does not stand out behind the wrist.
    heel = (p[:, 1] < -0.10) * (p[:, 1] > -0.150) * ramp(p[:, 2], 0.042, 0.016)
    p[:, 1] += (-0.150 - p[:, 1]) * 0.36 * heel
    return p


def _neck() -> tuple[Field, Field]:
    """A neck from inside the chest into the skull, as closed oval sections."""
    sections = np.array(
        [  # throat y and z, nape y and z, half width
            (-0.172, 0.178, -0.072, 0.314, 0.058),
            (-0.206, 0.218, -0.086, 0.324, 0.067),
            (-0.218, 0.258, -0.102, 0.337, 0.058),
            (-0.223, 0.284, -0.119, 0.352, 0.052),
            (-0.229, 0.306, -0.140, 0.373, 0.051),
            (-0.232, 0.326, -0.180, 0.404, 0.048),
        ]
    )
    rows, spokes = 41, 96
    ring = curve(sections, np.linspace(0, 5, rows))
    a = np.linspace(0, 2 * np.pi, spokes, endpoint=False)
    middle, reach = (ring[:, 0:2] + ring[:, 2:4]) / 2, (ring[:, 0:2] - ring[:, 2:4]) / 2
    # The nape is broad and fills the hollow behind the ears; the throat stays oval.
    full = np.where(np.cos(a) < 0, 0.62, 1.0)
    side = (np.sign(np.sin(a)) * np.abs(np.sin(a)) ** full)[None, :] * ring[:, 4:5]
    depth = np.cos(a)[None, :, None]
    wall = middle[:, None] + reach[:, None] * depth
    v = np.concatenate([side[..., None], wall], axis=2).reshape(-1, 3)
    ends = np.array([(0, *middle[0]), (0, *middle[-1])])
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(spokes), indexing="ij")
    p, q = (i * spokes + j).ravel(), (i * spokes + (j + 1) % spokes).ravel()
    n, k = len(v), np.arange(spokes)
    top = (rows - 1) * spokes
    f = [np.stack([p, q, q + spokes], axis=1), np.stack([p, q + spokes, p + spokes], axis=1)]
    f.append(np.stack([np.full(spokes, n), (k + 1) % spokes, k], axis=1))
    f.append(np.stack([np.full(spokes, n + 1), top + k, top + (k + 1) % spokes], axis=1))
    return np.concatenate([v, ends]), np.concatenate(f)


def _neck_flow(p: Field, chest: Matrix, nape: Matrix, high: Field) -> Field:
    """Down the throat and back over the nape, carried by the two bones the neck hangs on."""
    over = ramp(p[:, 1], -0.19, -0.15)[:, None]
    down = np.array([0, 0.45, -1.0]) + np.array([0, 0.75, 0.35]) * over
    down[:, 0] = 0.75 * np.sign(p[:, 0]) * ramp(np.abs(p[:, 0]), 0.001, 0.014) * (1 - over[:, 0])
    down = unit(down)
    return down @ np.array(chest)[:3, :3].T * (1 - high) + down @ np.array(nape)[:3, :3].T * high


def _toe_places(bones: list[Bone]) -> list[tuple[str, Field, float]]:
    """Bone, middle and height of the four toe pads of every paw on the standing cat."""
    return [
        (
            bone.name,
            np.array(bone.end) + np.array([across, 0.010 + back, 0.0022]),
            tall,
        )
        for bone in bones
        if bone.name.endswith("3") and bone.name[:4] in ("hind", "fore")
        for across, back, tall in (
            (-0.0115, 0.0050, 0.0108),
            (-0.0044, 0.0, 0.0124),
            (0.0044, 0.0, 0.0124),
            (0.0115, 0.0050, 0.0108),
        )
    ]


def toe_groove(rest: Field, part: Field) -> Field:
    """One in the furrows between the toes and beside the outer ones."""
    side, y = np.abs(rest[:, 0]) - 0.051, rest[:, 1]
    away = np.abs(side[:, None] - np.array([-0.0084, 0.0, 0.0084])).min(axis=1)
    ahead = np.maximum(ramp(y, -0.166, -0.174), ramp(y, 0.022, 0.012) * ramp(y, -0.08, -0.05))
    return (part == PAW) * np.exp(-((away / 0.0014) ** 2)) * ahead * ramp(rest[:, 2], 0.030, 0.020)


def _claws(bones: list[Bone], moves: dict[str, Matrix]) -> Field:
    """A drawn-in claw on each toe, of which only the tip leaves the fur."""
    hook = np.array([(0, -0.0100, 0.0002), (0, -0.0145, 0.0004), (0, -0.0176, -0.0010)])
    path = curve(np.concatenate([hook, [(0, -0.0190, -0.0034)]]), np.linspace(0, 3, 10))
    made = []
    for k, (name, middle, _) in enumerate(_toe_places(bones)):
        # No two are drawn in alike, and each leans a little to its own side.
        drawn, lean = 0.0008 + 0.0042 * ((k * 0.618) % 1), 0.0030 * ((k * 0.755) % 1 - 0.5)
        bend = np.linspace(0, 1, len(path))[:, None] * np.array([lean, 0, 0])
        made.append(moved(moves[name], path + bend + middle + np.array([0, drawn, 0])))
    return np.array(made)


def _planted(p: Field, standing: bool) -> Field:
    """Standing weight spreads soles and toes flat on the floor."""
    if standing:
        p[:, 2] = np.where(p[:, 2] < 0.0012, 0.0012 + (p[:, 2] - 0.0012) * 0.06, p[:, 2])
    return p


def _toes(
    bones: list[Bone], moves: dict[str, Matrix], standing: bool
) -> list[tuple[Field, Field, Field]]:
    """Four toe pads a paw, following the last bone of its limb."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
    ball = bpy.context.object
    v = np.array([x.co[:] for x in ball.data.vertices])
    f = np.array([p.vertices[:] for p in ball.data.polygons])
    bpy.data.objects.remove(ball)
    result = []
    for name, middle, tall in _toe_places(bones):
        p = v * np.array([0.0080, 0.0165, tall]) + middle
        result.append((_planted(moved(moves[name], p), standing), f, p))
    return result


def _flow(bones: list[Bone], weights: Field, rest: Field) -> Field:
    """Growth direction on the standing cat: tailward on the trunk, tipward elsewhere."""
    way = []
    for bone in bones:
        d = np.array(bone.end) - np.array(bone.start)
        way.append(-d if bone.name.startswith("spine") else d)
    flow = weights @ unit(np.array(way))
    trunk = weights[:, [b.name.startswith("spine") for b in bones]].sum(axis=1)
    flank = ramp(np.abs(rest[:, 0]), 0.015, 0.06)
    flow[:, 2] -= 0.38 * trunk * flank
    chest = trunk * ramp(-rest[:, 1], 0.14, 0.18)
    flow[:, 2] -= 0.9 * chest * ramp(0.27 - rest[:, 2], 0.0, 0.05)
    # The coat parts along the breastbone and the croup and fans out to either side.
    beside = np.sign(rest[:, 0]) * ramp(np.abs(rest[:, 0]), 0.001, 0.014)
    croup = trunk * ramp(rest[:, 1], 0.04, 0.11)
    flow[:, 0] += beside * (0.75 * chest + 0.35 * croup)
    tail = weights[:, [b.name.startswith("tail") for b in bones]].sum(axis=1)
    flow = unit(flow)
    # On the thigh it still runs back, and only behind does it fall over the buttocks.
    thigh = ramp(rest[:, 1], -0.01, 0.04) * ramp(rest[:, 2], 0.095, 0.150) * (1 - tail)
    behind = ramp(rest[:, 1], 0.118, 0.148)
    lie = np.stack([0.30 * beside, 1.0 - 0.75 * behind, -0.42 - 0.75 * behind], axis=1)
    flow += (unit(lie) - flow) * (0.90 * thigh)[:, None]
    # Over the withers it runs straight back, whichever leg pulls on the skin there.
    over = ramp(rest[:, 2], 0.250, 0.290) * ramp(rest[:, 1], -0.20, -0.15) * (1 - tail)
    back = unit(np.stack([0.80 * beside, np.ones(len(rest)), np.full(len(rest), -0.15)], axis=1))
    return unit(unit(flow) * (1 - over[:, None]) + back * over[:, None])


def _head_matrix(bones: dict[str, Matrix], pose: Pose) -> Matrix:
    """Set the skull on the last neck joint, facing the viewer in either pose."""
    joint = bones["spine4"] @ Vector(NAPE) + Vector(pose.reach)
    turn = Matrix.Identity(3)
    for degrees, axis in zip(pose.skull, "ZYX", strict=True):
        turn = turn @ Matrix.Rotation(math.radians(degrees), 3, axis)
    grown = (turn * HEAD_GROW).to_4x4()
    return Matrix.Translation(joint) @ grown @ Matrix.Translation(-Vector(HEAD_JOINT))


class _Pieces:
    """Solids waiting for the union, each with what its points remember."""

    def __init__(self) -> None:
        self.objects: list[bpy.types.Object] = []
        self.memory: list[tuple[Field, Field, Field, Field]] = []

    def add(self, name: str, v: Field, f: Field, rest: Field, flow: Field, part: Field) -> None:
        self.objects.append(_mesh(f"Emma {name}", v, f))
        self.memory.append((v, rest, flow, part))


def build_skin(pose: Pose, voxel: float = 0.0012) -> Skin:
    """Pose, join and remesh; the head's rest coordinates are its own scaled frame."""
    bones = skeleton(pose)
    moves = transforms(bones, pose)
    pieces = _Pieces()
    _add_trunk(pieces, bones, moves, pose)
    neck, ring = _neck()
    high = ramp(neck[:, 2], 0.24, 0.33)[:, None]
    chest, nape = moves["spine3"], moves["spine4"]
    column = moved(chest, neck) * (1 - high) + (moved(nape, neck) + np.array(pose.reach)) * high
    lie = _neck_flow(neck, chest, nape, high)
    pieces.add("neck", column, ring, neck, lie, np.full(len(neck), BODY))

    skull = np.load(SOURCES / "head.npz")
    place = _head_matrix(moves, pose)
    turn = np.array(place)[:3, :3]
    parts = [("skull", head_points(skull["v"]), skull["f"]), ("crown", *crown())]
    for side in (-1.0, 1.0):
        parts += [("lid", v, f) for v, f in lids(side)]
        parts.append(("ear", *ear(side)))
    for name, v, f in parts:
        pieces.add(name, moved(place, v), f, v, head_flow(v) @ turn.T, np.full(len(v), HEAD))
    for v, f, p in _toes(bones, moves, not pose.curled):
        lead = unit(v - v.mean(axis=0) + np.array([0.0036, -0.0048, -0.0012]))
        pieces.add("toe", v, f, p, lead, np.full(len(v), PAW))
    obj = _fuse(pieces.objects, voxel)
    return Skin(obj, *_recall(obj, pieces.memory), place, _claws(bones, moves))


def _add_trunk(pieces: _Pieces, bones: list[Bone], moves: dict[str, Matrix], pose: Pose) -> None:
    source = np.load(SOURCES / "body.npz")
    rest, faces = _slender(source["v"].astype(float)), source["f"]
    body = _mesh("Emma body", rest, faces)
    weights = _weights(body, bones)
    bpy.data.objects.remove(body)
    _stiffen(weights, bones, rest)
    posed, flow = np.zeros_like(rest), np.zeros_like(rest)
    grown = _flow(bones, weights, rest)
    for i, bone in enumerate(bones):
        m = np.array(moves[bone.name])
        posed += weights[:, i : i + 1] * moved(moves[bone.name], rest)
        flow += weights[:, i : i + 1] * (grown @ m[:3, :3].T)
    posed = _planted(posed, not pose.curled)
    keep = ~((rest[:, 1] < -0.198) & (rest[:, 2] > 0.21))
    tail = weights[:, [b.name.startswith("tail") for b in bones]].sum(axis=1) > 0.5
    paw = weights[:, [b.name[:4] in ("hind", "fore") for b in bones]].sum(axis=1) > 0.6
    part = np.where(tail, TAIL, np.where(paw, PAW, BODY))
    index = np.cumsum(keep) - 1
    kept = index[faces[keep[faces].all(axis=1)]]
    pieces.add("trunk", posed[keep], kept, rest[keep], flow[keep], part[keep])
    _close(pieces.objects[-1])


def _close(obj: bpy.types.Object) -> None:
    """Cap the cut neck with a fan and prove the trunk is a solid with outward normals."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for _ in range(4):
        tabs = [f for f in bm.faces if sum(e.is_boundary for e in f.edges) > 1]
        bmesh.ops.delete(bm, geom=tabs, context="FACES")
    border = [e for e in bm.edges if e.is_boundary]
    middle = sum((e.verts[0].co for e in border), Vector()) / len(border)
    hub = bm.verts.new(middle)
    for edge in border:
        bm.faces.new((edge.verts[1], edge.verts[0], hub))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    volume = bm.calc_volume(signed=True)
    if volume < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    if any(e.is_boundary for e in bm.edges) or abs(volume) < 0.002:
        raise RuntimeError(f"the trunk did not close: volume {volume:.5f} m3")
    bm.to_mesh(obj.data)
    bm.free()


def _fuse(pieces: list[bpy.types.Object], voxel: float) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    for piece in pieces:
        piece.select_set(True)
    obj = pieces[0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    obj.name = "Emma skin"
    remesh = obj.modifiers.new("Union", "REMESH")
    remesh.mode, remesh.voxel_size, remesh.adaptivity = "VOXEL", voxel, 0
    remesh.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier="Union")
    return obj


def _recall(
    obj: bpy.types.Object, memory: list[tuple[Field, Field, Field, Field]]
) -> tuple[Field, Field, Field]:
    """Copy rest place, flow and part from the nearest source points of the same facing."""
    posed, rest, flow, part = (np.concatenate(column) for column in zip(*memory, strict=True))
    tree = KDTree(len(posed))
    for i, p in enumerate(posed):
        tree.insert(p, i)
    tree.balance()
    mesh = obj.data
    n = len(mesh.vertices)
    out_rest, out_flow, out_part = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros(n, dtype=int)
    for i, vertex in enumerate(mesh.vertices):
        near = tree.find_n(vertex.co, 4)
        first = part[near[0][1]]
        same = [(j, 1 / (gap + 2e-4)) for _, j, gap in near if part[j] == first]
        w = np.array([s[1] for s in same])
        w /= w.sum()
        pick = [s[0] for s in same]
        out_rest[i], out_flow[i], out_part[i] = w @ rest[pick], w @ flow[pick], first
    return out_rest, unit(out_flow), out_part


def _edges(mesh: bpy.types.Mesh) -> Field:
    e = np.empty(len(mesh.edges) * 2, dtype=np.int32)
    mesh.edges.foreach_get("vertices", e)
    return e.reshape(-1, 2)


def _mean(e: Field, values: Field) -> Field:
    """The average of each vertex's neighbours, for values of shape ``(n, k)``."""
    n = len(values)
    degree = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]
    total = [
        np.bincount(e[:, 0], v[e[:, 1]], n) + np.bincount(e[:, 1], v[e[:, 0]], n) for v in values.T
    ]
    return np.stack(total, axis=1) / degree


def across_joint(skin: Skin, values: Field, part: int = HEAD) -> Field:
    """Blend values of shape ``(n, k)`` where ``part`` meets the body, so that no line shows."""
    e = _edges(skin.obj.data)
    inside = skin.part == part
    near = np.zeros((len(inside), 1))
    near[e[inside[e[:, 0]] != inside[e[:, 1]]].ravel()] = 1
    for _ in range(90):
        near = _mean(e, near)
    on_ear = (skin.part == HEAD) * ear_share(skin.rest)
    near = np.clip(near / 0.030, 0, 1) * (1 - on_ear)[:, None]
    for _ in range(240):
        values = values + (_mean(e, values) - values) * near * 0.8
    return values


def relax(skin: Skin, rounds: int = 14) -> None:
    """Melt the voxel steps and the neck joint without softening lids, nose or toes."""
    mesh = skin.obj.data
    n = len(mesh.vertices)
    p = np.empty(n * 3)
    mesh.vertices.foreach_get("co", p)
    p = across_joint(skin, p.reshape(n, 3))
    skin.flow[:] = unit(across_joint(skin, skin.flow))
    e = _edges(mesh)

    def pull() -> Field:
        return _mean(e, p) - p

    q, head = skin.rest, skin.part == HEAD
    on_ear = head * ear_share(q)
    joint = np.isin(skin.part, (BODY, PAW)) * ramp(-q[:, 1], 0.07, 0.12) * ramp(q[:, 2], 0.15, 0.20)
    throat = head * ramp(q[:, 1], -0.012, 0.012) * ramp(q[:, 2], 0.066, 0.050)
    # The sphynx sculpt is wrinkled over the skull, which a coat would show as knobs.
    top = head * ramp(q[:, 2], 0.055, 0.064) * (1 - on_ear)
    temple = np.exp(-(((np.abs(q[:, 0]) - 0.034) / 0.013) ** 2) - ((q[:, 2] - 0.062) / 0.013) ** 2)
    temple *= head * ramp(-q[:, 1], -0.022, -0.002) * ramp(-q[:, 1], 0.045, 0.030) * (1 - on_ear)
    # The back of the skull runs on into the nape.
    joint = np.maximum(
        joint, head * ramp(q[:, 1], 0.004, 0.022) * ramp(q[:, 2], 0.050, 0.060) * (1 - on_ear)
    )
    melt = np.maximum.reduce([joint, throat, 0.40 * top, 0.85 * temple])[:, None]
    for _ in range(170):
        p += pull() * melt * 0.6
    for _ in range(420):  # the neck flows into the shoulders without a crease
        p += pull() * joint[:, None] * 0.8
    root = np.exp(-(((q - np.array([0, 0.150, 0.255])) / 0.032) ** 2).sum(axis=1)) * (1 - head)
    for _ in range(80):  # and the tail grows out of the rump without a notch below it
        p += pull() * root[:, None] * 0.8
    rump = (skin.part == BODY) * ramp(q[:, 1], 0.085, 0.120) * ramp(q[:, 2], 0.170, 0.205)
    rump *= np.maximum(ramp(q[:, 1], 0.160, 0.145), 0.15)  # the thin tail would shrink
    for _ in range(220):  # and croup and buttocks make one round
        p += pull() * rump[:, None] * 0.8
    across, _ = ear_place(q)
    rim = on_ear * ramp(1 - np.abs(across), 0.10, 0.02)
    for i in range(60):  # a shell as thin as an ear shows every voxel step along its rim
        p += pull() * on_ear[:, None] * (0.6 if i % 2 == 0 else -0.55)
        p += pull() * rim[:, None] * 0.30
    face = head * ramp(-q[:, 1], -0.018, 0.012) * (1 - np.maximum(on_ear, top))
    amount = np.where(skin.part == PAW, 0.50, 1.0) * (1 - face)
    lid = head * ramp(eye_gap(q), 0.30, 0.10)  # voxel steps would show along the open eye
    amount = np.clip(np.maximum(amount, 0.6 * lid), 0.06, 1)[:, None]
    for i in range(rounds * 2):
        p += pull() * amount * (0.6 if i % 2 == 0 else -0.52)
    mesh.vertices.foreach_set("co", p.astype(np.float32).ravel())
    mesh.update()
    normal = np.empty(n * 3)
    mesh.vertex_normals.foreach_get("vector", normal)
    p -= normal.reshape(n, 3) * 0.0004 * toe_groove(q, skin.part)[:, None]
    mesh.vertices.foreach_set("co", p.astype(np.float32).ravel())
    mesh.update()

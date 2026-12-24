"""The cat's closed skin: her sculpt with modelled ears, lids and sockets, in a standing pose.

Every vertex keeps its place on the standing cat, so coat and markings never slip when she moves.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import bpy
import numpy as np
from cat_fields import Field, ramp, unit
from cat_head import (
    drowsy,
    ear,
    ear_place,
    ear_pocket,
    ear_share,
    eye_centers,
    eye_frame,
    eye_gap,
    head_flow,
    lid_gap,
    lids,
    open_eyes,
)
from cat_nose import under_leather
from cat_pose import curled
from cat_sculpt import HEAD_AT, HEAD_GROW, head_share, mean, tail_lead, tail_path, to_head, trimmed

VOXEL = 0.0010
NECK = np.array([0.0, -0.205, 0.315])  # she turns her head about the upright through here


@dataclass(frozen=True)
class Stance:
    """How a view differs from the sculpt: the standing head's turn, nod and rise, or lying down."""

    yaw: float = 0.0  # degrees to her left
    nod: float = 0.0  # degrees, chin up
    rise: float = 0.0  # metres
    curled: bool = False
    drowsy: float = 0.0  # radians on the ball by which the upper lids have sunk


@dataclass(frozen=True)
class Skin:
    """The surface, its place on the standing cat and how far each point belongs to a part."""

    obj: bpy.types.Object
    stand: Field  # standing metres
    skull: Field  # the same places in the head's own frame
    flow: Field  # growth of the coat, as posed
    head: Field  # shares, nought to one
    leg: Field
    tail: Field
    frame: Field  # four by four, from the head's own frame to the posed cat
    fold: Field  # where the pose has folded or pulled the skin, nought to one


def mesh_object(name: str, v: Field, f: Field) -> bpy.types.Object:
    """A triangle mesh in the scene."""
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


def points(obj: bpy.types.Object) -> Field:
    """Vertex places of shape ``(n, 3)``."""
    p = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", p)
    return p.reshape(-1, 3)


def normals(obj: bpy.types.Object) -> Field:
    """Vertex normals of shape ``(n, 3)``."""
    n = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertex_normals.foreach_get("vector", n)
    return n.reshape(-1, 3)


def areas(obj: bpy.types.Object) -> Field:
    """The skin that belongs to each vertex: an even share of every face it is a corner of."""
    mesh = obj.data
    corner = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", corner)
    size, sides = np.empty(len(mesh.polygons)), np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("area", size)
    mesh.polygons.foreach_get("loop_total", sides)
    return np.bincount(corner, np.repeat(size / sides, sides), len(mesh.vertices))


def _edges(obj: bpy.types.Object) -> Field:
    """The two vertices of every edge."""
    e = np.empty(len(obj.data.edges) * 2, dtype=np.int32)
    obj.data.edges.foreach_get("vertices", e)
    return e.reshape(-1, 2)


def _union(pieces: list[bpy.types.Object]) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    for piece in pieces:
        piece.select_set(True)
    obj = pieces[0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    obj.name = "Cat skin"
    remesh = obj.modifiers.new("Union", "REMESH")
    remesh.mode, remesh.voxel_size, remesh.adaptivity = "VOXEL", VOXEL, 0
    remesh.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier="Union")
    return obj


def _sockets(q: Field) -> Field:
    """Set the eyes under a brow: the skin runs over the lids and falls away behind the opening."""
    q = q.copy()
    side = np.sign(q[:, 0])
    wide = np.abs(q[:, 0])
    face = ramp(-q[:, 1], 0.020, 0.036)
    # The bone over the eye stands forward and out, the corner beside the nose lies deep.
    brow = np.exp(-(((wide - 0.0205) / 0.0085) ** 2) - ((q[:, 2] - 0.0572) / 0.0038) ** 2)
    q[:, 1] -= 0.0018 * brow * face
    cheekbone = np.exp(-(((wide - 0.0260) / 0.0080) ** 2) - ((q[:, 2] - 0.0335) / 0.0050) ** 2)
    q[:, 1] -= 0.0014 * cheekbone * face
    # The muzzle ends early, so that the cheek below the eye lies flat and open to the light.
    hollow = np.exp(-(((wide - 0.0175) / 0.0050) ** 2) - ((q[:, 2] - 0.0310) / 0.0075) ** 2)
    q[:, 1] += 0.0036 * hollow * face
    corner = np.exp(-(((wide - 0.0100) / 0.0034) ** 2) - ((q[:, 2] - 0.0400) / 0.0075) ** 2)
    q[:, 1] += 0.0020 * corner * face
    q[:, 0] -= side * 0.0008 * corner * face
    q = open_eyes(q)
    for s, (center, radius) in zip((-1.0, 1.0), eye_centers(), strict=True):
        axes = np.array(eye_frame(s))
        r = (q - np.array(center)) @ axes
        far = np.linalg.norm(r, axis=1)
        hollow = (r[:, 1] > 0) * (far < radius + 0.004) * ramp(lid_gap(r), 0.16, 0.06)
        r *= (1 + hollow * (np.minimum(far, 0.45 * radius) / np.maximum(far, 1e-9) - 1))[:, None]
        q = np.where((hollow > 0)[:, None], r @ axes.T + np.array(center), q)
    return q


def _legs(p: Field) -> Field:
    """One on the four limbs, from elbow and thigh down."""
    y, z = p[:, 1], p[:, 2]
    fore = ramp(y, -0.095, -0.112) * ramp(z, 0.172, 0.128)
    hind = ramp(y, 0.030, 0.075) * ramp(z, 0.200, 0.120)
    return np.maximum(fore, hind)


def _growth(p: Field, q: Field, head: Field, leg: Field, tail: Field) -> Field:
    """The way the coat lies: back over the trunk, down the chest and limbs, along the tail."""
    x, y, z = p.T
    beside = np.sign(x) * ramp(np.abs(x), 0.001, 0.016)
    flank = ramp(np.abs(x), 0.015, 0.060)
    chest = ramp(-y, 0.150, 0.195) * ramp(z, 0.330, 0.270)
    croup = ramp(y, 0.060, 0.130)
    way = np.stack(
        [
            0.70 * beside * chest + 0.30 * beside * croup,
            1.0 - 0.80 * chest - 0.35 * croup,
            -0.36 * flank - 1.10 * chest - 0.45 * croup * flank,
        ],
        axis=1,
    )
    throat = ramp(-y, 0.185, 0.215) * ramp(z, 0.375, 0.330)
    way += np.array([0.0, 0.25, -0.9]) * throat[:, None]
    down = np.stack([0.10 * beside, np.full(len(p), 0.22), np.full(len(p), -1.0)], axis=1)
    way = unit(way) * (1 - leg[:, None]) + down * leg[:, None]
    toes = ramp(z, 0.040, 0.020) * leg
    ahead = np.array([0.0, -1.0, -0.35])
    way = way * (1 - toes[:, None]) + ahead * toes[:, None]
    _, lead = tail_lead(p)
    way = unit(way) * (1 - tail[:, None]) + lead * tail[:, None]
    return unit(unit(way) * (1 - head[:, None]) + head_flow(q) * head[:, None])


def _settle(obj: bpy.types.Object, q: Field, head: Field) -> Field:
    """Take the voxel steps out of ears, lids and the seam round an ear's foot."""
    e, p = _edges(obj), points(obj)
    on_ear = ear_share(q) * head
    across, _ = ear_place(q)
    rim = on_ear * ramp(1 - np.abs(across), 0.10, 0.02)
    for i in range(60):  # a shell as thin as an ear shows every step along its rim
        p += (mean(e, p) - p) * on_ear[:, None] * (0.6 if i % 2 == 0 else -0.55)
        p += (mean(e, p) - p) * rim[:, None] * 0.30
    lid = head * ramp(eye_gap(q), 0.34, 0.12)
    calm = np.clip(np.maximum(0.7 * lid, 0.9 * (1 - on_ear)), 0, 1)[:, None]
    for i in range(16):
        p += (mean(e, p) - p) * calm * (0.6 if i % 2 == 0 else -0.55)
    return p


def _posed(p: Field, d: Field, stance: Stance) -> tuple[Field, Field, Field]:
    """Turn and lift the head on the neck; returns points, directions and the head's frame."""
    s = p[:, 2] - 0.90 * p[:, 1]
    share = ramp(s, 0.440, 0.555) * ramp(p[:, 1], -0.120, -0.185)
    yaw, nod = math.radians(stance.yaw), math.radians(stance.nod)

    def turned(v: Field, amount: Field) -> Field:
        a, b = yaw * amount, -nod * amount
        x, y, z = v.T
        y, z = y * np.cos(b) - z * np.sin(b), y * np.sin(b) + z * np.cos(b)
        return np.stack([x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a), z], axis=1)

    lift = np.array([0.0, 0.0, stance.rise])
    out = turned(p - NECK, share) + NECK + lift * share[:, None]
    corners = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
    whole = turned(corners * HEAD_GROW + HEAD_AT - NECK, np.ones(4)) + NECK + lift
    frame = np.eye(4)
    frame[:3, 3] = whole[0]
    frame[:3, :3] = (whole[1:] - whole[0]).T
    return out, turned(d, share), frame


def build_skin(stance: Stance) -> Skin:
    """Join sculpt, ears and lids into one skin and let her look where the view wants her to."""
    v, f = trimmed()
    share = head_share(v)[:, None]
    q = under_leather(_sockets(to_head(v)))
    pieces = [mesh_object("Sculpt", v * (1 - share) + (q * HEAD_GROW + HEAD_AT) * share, f)]
    for side in (-1.0, 1.0):
        for a, b in (*lids(side), ear(side), ear_pocket(side)):
            pieces.append(mesh_object("Part", a * HEAD_GROW + HEAD_AT, b))
    obj = _union(pieces)
    p = points(obj)
    p = _settle(obj, to_head(p), head_share(p))
    p[:, 2] = np.maximum(p[:, 2], 0.0)
    q, head = to_head(p), head_share(p)
    _, tail = tail_path(p)
    leg = _legs(p) * (1 - tail)
    flow = _growth(p, q, head, leg, tail)
    e = _edges(obj)
    for _ in range(14):
        flow = unit(flow + 0.6 * (mean(e, flow) - flow))
    sunk = np.where(head[:, None] > 0.5, (drowsy(q, stance.drowsy) - q) * HEAD_GROW, 0)
    if stance.curled:
        place, flow, frame, fold = curled(p + sunk, flow, tail, head, e)
    else:
        place, flow, frame = _posed(p + sunk, flow, stance)
        fold = np.zeros(len(p))
    obj.data.vertices.foreach_set("co", place.astype(np.float32).ravel())
    obj.data.update()
    return Skin(obj, p, q, flow, head, leg, tail, frame, fold)

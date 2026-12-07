"""Standing plush bear mesh, facial parts, vertex fields, and shoulder-isolated rig for Blender 5.1.

Proportions are measured off the operator's standing turnaround photos as fractions of
standing height ``H`` (0.46 m, an 18 inch bear). Arms are separate sewn pieces that meet
the torso at the shoulder so raising an arm never drags the flank with it.
"""

from __future__ import annotations

import math
from collections.abc import Callable

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

H = 0.46  # standing height in metres (an 18 inch bear)

HEAD_C, HEAD_R = (0.0, 0.014, 0.846), (0.156, 0.139, 0.150)
MUZ_C, MUZ_R = (0.0, -0.100, 0.788), (0.078, 0.064, 0.046)
EAR_C, EAR_R = (0.148, 0.020, 0.922), (0.080, 0.050, 0.076)
BODY_C, BODY_R = (0.0, 0.055, 0.503), (0.180, 0.150, 0.220)
ARM_C, ARM_R, ARM_TILT = (0.221, 0.025, 0.522), (0.052, 0.074, 0.170), 21.5
LEG_C, LEG_R = (0.133, 0.028, 0.180), (0.068, 0.068, 0.170)
FOOT_C, FOOT_R = (0.146, -0.034, 0.064), (0.086, 0.100, 0.068)
TAIL_C, TAIL_R = (0.0, 0.232, 0.410), 0.040
EYE_X, EYE_Z, EYE_R = 0.072, 0.826, 0.0090
NOSE_Z, NOSE_W, NOSE_H = 0.772, 0.0285, 0.0205

BONES: dict[str, tuple[tuple[float, float, float], tuple[float, float, float], str | None]] = {
    "pelvis": ((0.0, 0.01, 0.30), (0.0, 0.01, 0.46), None),
    "chest": ((0.0, 0.01, 0.46), (0.0, 0.0, 0.70), "pelvis"),
    "head": ((0.0, 0.0, 0.70), (0.0, 0.0, 0.97), "chest"),
    "tail": ((0.0, 0.13, 0.40), (0.0, 0.22, 0.40), "pelvis"),
}
for _side, _sx in (("L", 1.0), ("R", -1.0)):
    BONES[f"ear_{_side}"] = ((_sx * 0.10, 0.0, 0.90), (_sx * 0.18, 0.0, 1.0), "head")
    BONES[f"arm_{_side}"] = ((_sx * 0.145, -0.005, 0.665), (_sx * 0.285, -0.03, 0.33), "chest")
    BONES[f"leg_{_side}"] = ((_sx * 0.112, 0.005, 0.33), (_sx * 0.112, 0.005, 0.06), "pelvis")
    BONES[f"foot_{_side}"] = (
        (_sx * 0.112, 0.005, 0.06),
        (_sx * 0.12, -0.17, 0.04),
        f"leg_{_side}",
    )


def make_principled(
    name: str,
    color: tuple[float, float, float],
    rough: float,
    sheen: float = 0.0,
    coat: float = 0.0,
) -> bpy.types.Material:
    """Create a simple Principled BSDF material."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Sheen Weight"].default_value = sheen
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.03
    return mat


def _superquad(u: Vector, power: float) -> Vector:
    """Fatten a unit sphere toward a capsule along Z."""
    r = math.sqrt(max(1.0 - u.z * u.z, 1e-9))
    f = math.sqrt(max(1.0 - abs(u.z) ** power, 0.0)) / r
    return Vector((u.x * f, u.y * f, u.z))


def _add_part(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    radii: tuple[float, float, float],
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    shape: Callable[[Vector], Vector] | None = None,
) -> None:
    part = bmesh.new()
    bmesh.ops.create_uvsphere(part, u_segments=48, v_segments=32, radius=1.0)
    rmat = Euler([math.radians(a) for a in rot], "XYZ").to_matrix()
    for v in part.verts:
        u = shape(v.co.copy()) if shape else v.co.copy()
        scaled = Vector((u.x * radii[0], u.y * radii[1], u.z * radii[2]))
        v.co = (rmat @ scaled + Vector(center)) * H
    tmp = bpy.data.meshes.new("part")
    part.to_mesh(tmp)
    part.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def _remeshed(bm: bmesh.types.BMesh, name: str) -> bpy.types.Object:
    """One watertight smoothed skin from the overlapping parts in bm."""
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    mesh.remesh_voxel_size = 0.0034
    bpy.ops.object.voxel_remesh()
    sm = obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor, sm.iterations = 0.5, 8
    bpy.ops.object.modifier_apply(modifier=sm.name)
    return obj


def _shape_ear(u: Vector) -> Vector:
    if u.y < 0.0:
        u.y += 1.25 * max(0.0, 1.0 - u.x * u.x - u.z * u.z)
    return u


def _shape_paddle(u: Vector) -> Vector:
    u = _superquad(u, 3.2)
    return Vector((u.x * (1 - 0.24 * u.z), u.y * (1 - 0.20 * u.z), u.z))


def _shape_foot(u: Vector) -> Vector:
    if u.z < 0.0:
        u.z *= 0.75
    return u


def _build_body_bmesh() -> bmesh.types.BMesh:
    bm = bmesh.new()
    _add_part(
        bm,
        BODY_C,
        BODY_R,
        shape=lambda u: Vector((u.x * (1 - 0.07 * u.z), u.y * (1 - 0.14 * u.z), u.z)),
    )
    _add_part(bm, (0.0, 0.055, 0.705), (0.110, 0.100, 0.05))
    _add_part(bm, HEAD_C, HEAD_R, shape=lambda u: Vector((u.x * (1 + 0.13 * u.z), u.y, u.z)))
    _add_part(bm, MUZ_C, MUZ_R)
    _add_part(bm, TAIL_C, (TAIL_R, TAIL_R, TAIL_R))
    for s in (-1.0, 1.0):
        _add_part(
            bm,
            (s * EAR_C[0], EAR_C[1], EAR_C[2]),
            EAR_R,
            rot=(0.0, 0.0, s * 28.0),
            shape=_shape_ear,
        )
        _add_part(
            bm,
            (s * LEG_C[0], LEG_C[1], LEG_C[2]),
            LEG_R,
            shape=lambda u: _superquad(u, 3.5),
        )
        _add_part(bm, (s * FOOT_C[0], FOOT_C[1], FOOT_C[2]), FOOT_R, shape=_shape_foot)
    return bm


def _build_arms() -> list[bpy.types.Object]:
    arms: list[bpy.types.Object] = []
    for s in (1.0, -1.0):  # left (+X) then right
        am = bmesh.new()
        _add_part(
            am,
            (s * ARM_C[0], ARM_C[1] - 0.012, ARM_C[2]),
            ARM_R,
            rot=(-13.0, -s * ARM_TILT, 0.0),
            shape=_shape_paddle,
        )
        arms.append(_remeshed(am, "Arm"))
    return arms


def build_mesh() -> tuple[bpy.types.Object, np.ndarray]:
    """Build the bear skin and per-vertex piece index (0 body, 1 left arm, 2 right arm)."""
    obj = _remeshed(_build_body_bmesh(), "Bear")
    arms = _build_arms()
    piece = np.concatenate(
        [np.full(len(o.data.vertices), i, dtype=np.int32) for i, o in enumerate([obj, *arms])]
    )
    bpy.ops.object.select_all(action="DESELECT")
    for o in (*arms, obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    mesh = obj.data
    if len(mesh.vertices) != len(piece):
        raise RuntimeError("join reordered the pieces")
    if not all(mesh.vertices[i].co.x > 0 for i in np.where(piece == 1)[0][:50]):
        raise RuntimeError("left arm is not first")
    zmin = min(v.co.z for v in mesh.vertices)
    for v in mesh.vertices:
        v.co.z = max(v.co.z - zmin - 0.0015, 0.0)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    rest = mesh.attributes.new("rest_position", "FLOAT_VECTOR", "POINT")
    rest.data.foreach_set("vector", [c for v in mesh.vertices for c in v.co])
    return obj, piece


def raycast_front(bvh: BVHTree, x: float, z: float) -> Vector:
    """Raycast from -Y onto the front face of the bear mesh at (x, z) in H units."""
    hit = bvh.ray_cast(Vector((x * H, -1.0, z * H)), Vector((0.0, 1.0, 0.0)))[0]
    if hit is None:
        raise RuntimeError(f"raycast missed bear front at ({x}, {z})")
    return hit


def _dist(
    points: np.ndarray,
    c: tuple[float, float, float],
    r: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> np.ndarray:
    return np.linalg.norm((points - np.array(c)) / np.array(r), axis=1)


def vertex_fields(obj: bpy.types.Object, eyes: list[Vector], nose: Vector) -> dict[str, np.ndarray]:
    """Per-vertex fur density mask, length factor, sole flag and positions in H units."""
    mesh = obj.data
    n = len(mesh.vertices)
    pts = np.empty(n * 3)
    mesh.vertices.foreach_get("co", pts)
    pts = pts.reshape(n, 3) / H
    pm = np.column_stack([np.abs(pts[:, 0]), pts[:, 1], pts[:, 2]])

    toe = FOOT_C[1] - FOOT_R[1]
    sole = (pts[:, 2] < 0.012) | (
        (pts[:, 1] < toe + 0.045) & (pts[:, 2] < 0.012 + 0.9 * (toe + 0.045 - pts[:, 1]))
    )
    sole &= pts[:, 2] < 0.05
    length = np.ones(n)
    head = (_dist(pts, HEAD_C, HEAD_R) < 1.12) & (pts[:, 1] < 0.02)
    length[head] = 0.80
    length[_dist(pm, EAR_C, EAR_R) < 1.15] = 0.72
    inner = _dist(pm, (EAR_C[0] + 0.006, EAR_C[1] - 0.028, EAR_C[2] - 0.004)) < 0.046
    length[inner] = 0.30
    muz = _dist(pts, MUZ_C, MUZ_R)
    muz_len = 0.46 + 0.34 * np.clip((muz - 0.8) / 0.65, 0, 1)
    length = np.where(muz < 1.45, np.minimum(length, muz_len), length)
    feet = _dist(pm, FOOT_C, FOOT_R) < 1.15
    length[feet] = np.minimum(length[feet], 0.85)

    mask = np.ones(n)
    mask[sole] = 0.0
    for e in eyes:
        d = np.linalg.norm(pts - np.array(e) / H, axis=1)
        mask[d < EYE_R * 1.2] = 0.0
        near = 0.12 + 0.68 * np.clip((d - 0.013) / 0.032, 0, 1)
        length = np.where(d < 0.045, np.minimum(length, near), length)
    nx, ny, nz = np.array(nose) / H
    dz = (pts[:, 2] - nz) / NOSE_H
    half = NOSE_W * 0.75 * np.where(dz < 0, np.clip(1 + dz / 1.45, 0, 1) ** 0.62, 1.0)
    under_nose = (
        (np.abs(pts[:, 0]) < half)
        & (dz > -0.8)
        & (dz < 0.25)
        & (np.abs(pts[:, 1] - ny) < 0.03)
    )
    mask[under_nose] = 0.0
    dn = np.linalg.norm(pts - np.array([nx, ny, nz - 0.4 * NOSE_H]), axis=1)
    nose_len = 0.12 + 0.48 * np.clip((dn - 0.022) / 0.030, 0, 1)
    length = np.where(dn < 0.050, np.minimum(length, nose_len), length)
    return {"P": pts, "sole": sole, "length": length, "mask": mask}


def _add_eyes(eyes: list[Vector]) -> list[bpy.types.Object]:
    parts: list[bpy.types.Object] = []
    eye_mat = make_principled("GlassEye", (0.003, 0.0018, 0.001), 0.06)
    eye_mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.22
    socket_mat = make_principled("EyeSocket", (0.012, 0.005, 0.003), 1.0)
    for i, e in enumerate(eyes):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=32,
            ring_count=16,
            radius=EYE_R * H,
            location=e + Vector((0, -0.0030, 0)),
        )
        o = bpy.context.active_object
        o.name = f"Eye{i}"
        o.scale = (1.0, 0.8, 1.0)
        bpy.ops.object.shade_smooth()
        o.data.materials.append(eye_mat)
        parts.append(o)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=24,
            ring_count=12,
            radius=EYE_R * H * 1.3,
            location=e + Vector((0, 0.0012, 0)),
        )
        s = bpy.context.active_object
        s.name = f"Socket{i}"
        s.scale = (1.0, 0.22, 1.0)
        bpy.ops.object.shade_smooth()
        s.data.materials.append(socket_mat)
        parts.append(s)
    return parts


def _add_nose(nose: Vector) -> bpy.types.Object:
    nose_mat = make_principled("VelourNose", (0.003, 0.003, 0.003), 1.0, sheen=0.06)
    nose_mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.12
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32,
        ring_count=16,
        radius=1.0,
        location=(0, 0, 0),
    )
    o = bpy.context.active_object
    o.name = "Nose"
    for v in o.data.vertices:
        z = v.co.z
        taper = max(0.0, 1.0 + z) ** 0.62 if z < 0 else 1.0
        z_scale = 0.62 if z > 0 else 1.45
        v.co = Vector((v.co.x * NOSE_W * taper, v.co.y * 0.014, z * NOSE_H * z_scale)) * H
    o.location = nose + Vector((0.0, 0.004 * H, 0.0))
    o.rotation_euler = (math.radians(-12.0), 0.0, 0.0)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(nose_mat)
    return o


def add_face(eyes: list[Vector], nose: Vector) -> list[bpy.types.Object]:
    """Build glass eyes, felt eye sockets, and stitched velour triangular nose."""
    return [*_add_eyes(eyes), _add_nose(nose)]


def _isolate_arm_weights(obj: bpy.types.Object, piece: np.ndarray) -> None:
    arm_groups = {1: "arm_L", 2: "arm_R"}
    arm_verts = [int(i) for i in np.where(piece > 0)[0]]
    for g in obj.vertex_groups:
        g.remove(arm_verts)
    for code, name in arm_groups.items():
        obj.vertex_groups[name].add([int(i) for i in np.where(piece == code)[0]], 1.0, "REPLACE")
    body = [int(i) for i in np.where(piece == 0)[0]]
    arm_idx = {obj.vertex_groups[n].index for n in arm_groups.values()}
    chest = obj.vertex_groups["chest"]
    for i in body:
        lost = sum(ge.weight for ge in obj.data.vertices[i].groups if ge.group in arm_idx)
        if lost > 0.0:
            chest.add([i], lost, "ADD")
    for name in arm_groups.values():
        obj.vertex_groups[name].remove(body)


def build_rig(
    obj: bpy.types.Object,
    face: list[bpy.types.Object],
    piece: np.ndarray,
) -> bpy.types.Object:
    """Create the bear armature, bind with automatic weights, and isolate arm pieces."""
    arm = bpy.data.armatures.new("BearArmature")
    rig = bpy.data.objects.new("BearRig", arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (head, tail, parent) in BONES.items():
        b = arm.edit_bones.new(name)
        b.head, b.tail = Vector(head) * H, Vector(tail) * H
        if parent:
            b.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    rig.select_set(True)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    if len(obj.vertex_groups) < len(BONES):
        raise RuntimeError("automatic weights failed")
    _isolate_arm_weights(obj, piece)
    for part in face:
        world = part.matrix_world.copy()
        part.parent, part.parent_type, part.parent_bone = rig, "BONE", "head"
        part.matrix_world = world
    return rig

"""Pure-numpy spatial comb-jump and triangle-integrity gate with camera visibility."""

from __future__ import annotations

import atexit
import multiprocessing
import os
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path
from typing import Final

import numpy as np
from cat_comb_record import (
    COMB_MAX_ANGLE_DEG,
    COMB_MAX_FRACTION,
    COMB_NEIGHBOUR_REACH_M,
    TRIANGLE_MIN_AREA_RATIO,
    TRIANGLE_MIN_NORMAL_DOT,
    CombGateRecord,
    CombStepMetrics,
    build_comb_gate_record,
)
from cat_fields import BoolField, Field, IntField, near_mean, place_roots, triangle_frames, unit
from cat_fold import NeckFoldSummary
from cat_lids import drowsy_points
from cat_motion import RoomCamera, room_camera
from cat_pose import Pose
from cat_pose import apply as apply_pose
from cat_sculpt import HEAD_GROW
from cat_visibility import build_visibility_zbuf, points_seen_by_camera
from numpy.typing import NDArray

#: Upper cap on parallel worker processes for ``--comb-only`` (keeps peak RAM well under 16 GB).
COMB_MAX_WORKERS: Final[int] = 6

#: Type alias for one shared-memory numpy buffer descriptor ``(shm_name, shape, dtype_str)``.
_ShmSpec = tuple[str, tuple[int, ...], str]

_WORKER_SHMS: list[SharedMemory] = []
_WORKER_ARRAYS: dict[str, Field] = {}
_WORKER_EDGES: list[IntField] = []
_WORKER_EYE_FRAMES: list[tuple[Field, Field, float]] = []


@dataclass(frozen=True)
class CombFrame:
    """Per-frame triangle geometry, 3D trunk coat directions, and camera visibility."""

    centroids: Field  # (nt, 3) triangle centroids in posed cat-local space
    edge1: Field  # (nt, 3) unit triangle edge-1 basis vectors
    edge2: Field  # (nt, 3) unit triangle edge-2 basis vectors
    tri_normals: Field  # (nt, 3) unit triangle face normals
    tri_areas: Field  # (nt,) triangle areas in square metres
    trunk_dirs: Field  # (n_trunk, 3) unit 3D coat output directions for trunk hairs
    trunk_seen: BoolField  # (n_trunk,) True when root or tip is seen by camera
    tri_seen: BoolField  # (nt,) True when centroid or any corner is seen by camera
    vert_seen: BoolField  # (nv,) True when skin vertex is seen by camera


def tangent_hair_directions(hair_flow: Field, hair_normal: Field) -> Field:
    """Project 3D coat growth directions tangent to ``hair_normal`` and normalise."""
    if hair_flow.shape != hair_normal.shape or hair_flow.ndim != 2 or hair_flow.shape[1] != 3:
        raise ValueError(
            f"hair_flow {hair_flow.shape} and hair_normal {hair_normal.shape} must match as (n, 3)"
        )
    proj = hair_flow - hair_normal * (hair_flow * hair_normal).sum(axis=1, keepdims=True)
    return unit(proj)


def make_comb_frame(
    points: Field,
    normals: Field,
    triangles: IntField,
    pick: IntField,
    bary: Field,
    hair_flow: Field,
    trunk_mask: BoolField,
    *,
    camera: RoomCamera | None = None,
    hair_lengths: Field | None = None,
    occluders: Sequence[tuple[Field, IntField]] = (),
) -> CombFrame:
    """Extract per-triangle frames, tangent 3D trunk coat directions, and camera visibility."""
    if len(pick) != len(hair_flow) or len(pick) != len(trunk_mask):
        raise ValueError("pick, hair_flow, and trunk_mask must have the same length")
    if not bool(trunk_mask.any()):
        raise ValueError("trunk_mask selects zero trunk hairs")
    cam = room_camera() if camera is None else camera
    edge1, edge2, tri_normals, tri_areas = triangle_frames(points, triangles)
    v0, v1, v2 = points[triangles[:, 0]], points[triangles[:, 1]], points[triangles[:, 2]]
    centroids = np.asarray((v0 + v1 + v2) / 3.0, dtype=np.float64)
    trunk_roots, trunk_normals = place_roots(
        points, normals, triangles, pick[trunk_mask], bary[trunk_mask]
    )
    trunk_dirs = tangent_hair_directions(hair_flow[trunk_mask], trunk_normals)
    if hair_lengths is None:
        lengths_trunk = np.full(len(trunk_roots), 0.015, dtype=np.float64)
    else:
        if len(hair_lengths) != len(pick):
            raise ValueError("hair_lengths must match pick length")
        lengths_trunk = np.asarray(hair_lengths[trunk_mask], dtype=np.float64)
    zbuf = build_visibility_zbuf(points, triangles, cam, occluders=occluders)
    trunk_tips = trunk_roots + trunk_dirs * lengths_trunk[:, None]
    trunk_seen = np.asarray(
        points_seen_by_camera(trunk_roots, zbuf, cam)
        | points_seen_by_camera(trunk_tips, zbuf, cam),
        dtype=np.bool_,
    )
    tri_seen = np.asarray(
        points_seen_by_camera(centroids, zbuf, cam)
        | points_seen_by_camera(v0, zbuf, cam)
        | points_seen_by_camera(v1, zbuf, cam)
        | points_seen_by_camera(v2, zbuf, cam),
        dtype=np.bool_,
    )
    vert_seen = points_seen_by_camera(points, zbuf, cam)
    return CombFrame(
        centroids=centroids,
        edge1=edge1,
        edge2=edge2,
        tri_normals=tri_normals,
        tri_areas=tri_areas,
        trunk_dirs=trunk_dirs,
        trunk_seen=trunk_seen,
        tri_seen=tri_seen,
        vert_seen=vert_seen,
    )


def frame_rotation_vectors(
    e1_a: Field,
    e2_a: Field,
    n_a: Field,
    e1_b: Field,
    e2_b: Field,
    n_b: Field,
) -> Field:
    """Return the exact ``SO(3)`` rotation vector ``theta * axis`` of ``F_b @ F_a^T``."""
    trace = (e1_b * e1_a).sum(axis=1) + (e2_b * e2_a).sum(axis=1) + (n_b * n_a).sum(axis=1)
    skew = 0.5 * (np.cross(e1_a, e1_b) + np.cross(e2_a, e2_b) + np.cross(n_a, n_b))
    sin_t = np.linalg.norm(skew, axis=1)
    cos_t = np.clip(0.5 * (trace - 1.0), -1.0, 1.0)
    theta = np.arctan2(sin_t, cos_t)
    scale = np.where(sin_t > 1e-8, theta / np.maximum(sin_t, 1e-12), 1.0)
    return np.asarray(skew * scale[:, None], dtype=np.float64)


def rotate_vectors(omega: Field, vectors: Field) -> Field:
    """Rotate 3D ``vectors`` by axis-angle vectors ``omega`` via Rodrigues' formula."""
    if omega.shape != vectors.shape or omega.ndim != 2 or omega.shape[1] != 3:
        raise ValueError(f"omega {omega.shape} and vectors {vectors.shape} must match as (n, 3)")
    theta = np.linalg.norm(omega, axis=1, keepdims=True)
    axis = omega / np.maximum(theta, 1e-12)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    cross = np.cross(axis, vectors)
    dot = (axis * vectors).sum(axis=1, keepdims=True)
    return np.asarray(
        vectors * cos_t + cross * sin_t + axis * dot * (1.0 - cos_t),
        dtype=np.float64,
    )


def comb_step_metrics(
    frame_a: int,
    frame_b: int,
    state_a: CombFrame,
    state_b: CombFrame,
    ref_tri_areas: Field,
    trunk_pick: IntField,
    active_tris: IntField,
    *,
    max_angle_deg: float = COMB_MAX_ANGLE_DEG,
    max_fraction: float = COMB_MAX_FRACTION,
    neighbour_reach_m: float = COMB_NEIGHBOUR_REACH_M,
    min_area_ratio: float = TRIANGLE_MIN_AREA_RATIO,
) -> CombStepMetrics:
    """Compare two consecutive frames' 3D coat output against the ~10 mm skin turn, recording
    seen and unseen counts and enforcing all limits on what the real camera sees.
    """
    trunk_count = len(trunk_pick)
    if trunk_count <= 0:
        raise ValueError("trunk_pick selects zero trunk hairs")
    if len(state_a.trunk_dirs) != trunk_count or len(state_b.trunk_dirs) != trunk_count:
        raise ValueError("state_a.trunk_dirs, state_b.trunk_dirs, and trunk_pick must match")
    if len(active_tris) <= 0:
        raise ValueError("active_tris must be non-empty")
    if len(ref_tri_areas) != len(state_a.tri_areas) or len(ref_tri_areas) != len(state_b.tri_areas):
        raise ValueError("ref_tri_areas and frame triangle counts must match")

    omega_tri = frame_rotation_vectors(
        state_a.edge1,
        state_a.edge2,
        state_a.tri_normals,
        state_b.edge1,
        state_b.edge2,
        state_b.tri_normals,
    )
    omega_mean = np.stack(
        [
            near_mean(state_a.centroids, omega_tri[:, axis], state_a.tri_areas, neighbour_reach_m)
            for axis in range(3)
        ],
        axis=1,
    )
    expected_dirs = rotate_vectors(omega_mean[trunk_pick], state_a.trunk_dirs)
    dots = np.clip((state_b.trunk_dirs * expected_dirs).sum(axis=1), -1.0, 1.0)
    diff_deg = np.degrees(np.arccos(dots))

    hair_seen = state_a.trunk_seen | state_b.trunk_seen
    seen_trunk_hairs = int(hair_seen.sum())
    unseen_trunk_hairs = trunk_count - seen_trunk_hairs
    turned = diff_deg > max_angle_deg
    turned_seen_count = int((turned & hair_seen).sum())
    turned_unseen_count = int((turned & (~hair_seen)).sum())
    turned_seen_fraction = turned_seen_count / trunk_count
    turned_total_fraction = (turned_seen_count + turned_unseen_count) / trunk_count
    if seen_trunk_hairs > 0:
        seen_deg = diff_deg[hair_seen]
        max_seen_turn_deg = float(seen_deg.max())
        p999_seen_turn_deg = float(np.percentile(seen_deg, 99.9))
    else:
        max_seen_turn_deg = 0.0
        p999_seen_turn_deg = 0.0

    tri_seen_active = (state_a.tri_seen | state_b.tri_seen)[active_tris]
    seen_active_triangles = int(tri_seen_active.sum())
    unseen_active_triangles = len(active_tris) - seen_active_triangles
    normal_dots = (state_a.tri_normals[active_tris] * state_b.tri_normals[active_tris]).sum(axis=1)
    flipped = normal_dots <= TRIANGLE_MIN_NORMAL_DOT
    flipped_seen = int((flipped & tri_seen_active).sum())
    flipped_unseen = int((flipped & (~tri_seen_active)).sum())

    area_b = state_b.tri_areas[active_tris]
    area_ref = ref_tri_areas[active_tris]
    area_ratios = area_b / np.maximum(area_ref, 1e-12)
    collapsed = (area_ratios < min_area_ratio) | (area_b <= 1e-12)
    collapsed_seen = int((collapsed & tri_seen_active).sum())
    collapsed_unseen = int((collapsed & (~tri_seen_active)).sum())

    if seen_active_triangles > 0:
        min_seen_normal_dot = float(normal_dots[tri_seen_active].min())
        min_seen_area_ratio = float(area_ratios[tri_seen_active].min())
    else:
        min_seen_normal_dot = 0.0
        min_seen_area_ratio = 0.0

    passed = (
        seen_trunk_hairs > 0
        and seen_active_triangles > 0
        and turned_seen_fraction <= max_fraction
        and flipped_seen == 0
        and collapsed_seen == 0
    )
    return CombStepMetrics(
        frame_a=frame_a,
        frame_b=frame_b,
        trunk_count=trunk_count,
        seen_trunk_hairs=seen_trunk_hairs,
        unseen_trunk_hairs=unseen_trunk_hairs,
        turned_seen_count=turned_seen_count,
        turned_unseen_count=turned_unseen_count,
        turned_seen_fraction=turned_seen_fraction,
        turned_total_fraction=turned_total_fraction,
        max_seen_turn_deg=max_seen_turn_deg,
        p999_seen_turn_deg=p999_seen_turn_deg,
        seen_active_triangles=seen_active_triangles,
        unseen_active_triangles=unseen_active_triangles,
        flipped_triangles_seen=flipped_seen,
        flipped_triangles_unseen=flipped_unseen,
        collapsed_triangles_seen=collapsed_seen,
        collapsed_triangles_unseen=collapsed_unseen,
        min_seen_normal_dot=min_seen_normal_dot,
        min_seen_area_ratio=min_seen_area_ratio,
        passed=passed,
    )


def evaluate_comb_sequence(
    clip: str,
    frames: Sequence[CombFrame],
    ref_tri_areas: Field,
    trunk_pick: IntField,
    active_tris: IntField,
    *,
    cat_code_sha256: str,
    hairs: int,
    seed: int,
    commit: str,
    camera_name: str = "cat_motion.room_camera",
    max_angle_deg: float = COMB_MAX_ANGLE_DEG,
    max_fraction: float = COMB_MAX_FRACTION,
    neighbour_reach_m: float = COMB_NEIGHBOUR_REACH_M,
    min_area_ratio: float = TRIANGLE_MIN_AREA_RATIO,
    neck_fold: NeckFoldSummary | None = None,
) -> CombGateRecord:
    """Evaluate every consecutive frame pair of a clip and return a keyed ``CombGateRecord``."""
    if len(frames) < 2:
        raise ValueError(f"clip {clip!r} must have at least 2 frames, got {len(frames)}")
    steps = [
        comb_step_metrics(
            idx,
            idx + 1,
            frames[idx],
            frames[idx + 1],
            ref_tri_areas,
            trunk_pick,
            active_tris,
            max_angle_deg=max_angle_deg,
            max_fraction=max_fraction,
            neighbour_reach_m=neighbour_reach_m,
            min_area_ratio=min_area_ratio,
        )
        for idx in range(len(frames) - 1)
    ]
    return build_comb_gate_record(
        clip,
        steps,
        cat_code_sha256=cat_code_sha256,
        hairs=hairs,
        seed=seed,
        commit=commit,
        camera_name=camera_name,
        max_angle_deg=max_angle_deg,
        max_fraction=max_fraction,
        neighbour_reach_m=neighbour_reach_m,
        min_area_ratio=min_area_ratio,
        neck_fold=neck_fold,
    )


def resolve_comb_workers(
    pose_count: int,
    *,
    cpu_count: int | None = None,
    max_workers: int = COMB_MAX_WORKERS,
) -> int:
    """Return bounded worker process count for parallel ``--comb-only`` pose evaluation."""
    if pose_count < 1:
        raise ValueError(f"pose_count must be >= 1, got {pose_count}")
    if max_workers < 1:
        raise ValueError(f"max_workers must be >= 1, got {max_workers}")
    cores = os.cpu_count() if cpu_count is None else cpu_count
    usable = max(1, (cores or 1) // 2)
    return min(pose_count, usable, max_workers)


def pose_skin_vertices(
    pose: Pose,
    stand: Field,
    skull: Field,
    flow: Field,
    head: Field,
    tail: Field,
    edges: IntField,
    eye_frames: Sequence[tuple[Field, Field, float]],
) -> NDArray[np.float32]:
    """Compute float32-rounded skin vertex coordinates identically to ``cat_skin.pose_skin``."""
    on_head = head[:, None] > 0.5
    sunk = np.where(
        on_head,
        (drowsy_points(skull, pose.drowsy, pose.close, frames=eye_frames) - skull) * HEAD_GROW,
        0.0,
    )
    place, _, _, _ = apply_pose(pose, stand + sunk, flow, tail, head, edges)
    return np.asarray(place, dtype=np.float32)


def _close_worker_shms() -> None:
    for shm in _WORKER_SHMS:
        shm.close()
    _WORKER_SHMS.clear()


def _init_pose_worker(
    specs: dict[str, _ShmSpec],
    edge_spec: _ShmSpec,
    eye_frames: list[tuple[Field, Field, float]],
) -> None:
    _close_worker_shms()
    _WORKER_ARRAYS.clear()
    _WORKER_EDGES.clear()
    _WORKER_EYE_FRAMES[:] = eye_frames
    for key, (name, shape, dtype_str) in specs.items():
        shm = SharedMemory(name=name, create=False)
        _WORKER_SHMS.append(shm)
        arr: Field = np.ndarray(shape, dtype=np.dtype(dtype_str), buffer=shm.buf)
        arr.flags.writeable = False
        _WORKER_ARRAYS[key] = arr
    e_name, e_shape, e_dtype = edge_spec
    e_shm = SharedMemory(name=e_name, create=False)
    _WORKER_SHMS.append(e_shm)
    e_arr: IntField = np.ndarray(e_shape, dtype=np.dtype(e_dtype), buffer=e_shm.buf)
    e_arr.flags.writeable = False
    _WORKER_EDGES.append(e_arr)
    atexit.register(_close_worker_shms)


def _pose_worker_eval(pose: Pose) -> NDArray[np.float32]:
    return pose_skin_vertices(
        pose,
        _WORKER_ARRAYS["stand"],
        _WORKER_ARRAYS["skull"],
        _WORKER_ARRAYS["flow"],
        _WORKER_ARRAYS["head"],
        _WORKER_ARRAYS["tail"],
        _WORKER_EDGES[0],
        _WORKER_EYE_FRAMES,
    )


def _share_array(
    arr: Field | IntField,
    owned: list[SharedMemory],
) -> _ShmSpec:
    contig = np.ascontiguousarray(arr)
    shm = SharedMemory(create=True, size=max(1, contig.nbytes))
    owned.append(shm)
    dst: Field | IntField = np.ndarray(contig.shape, dtype=contig.dtype, buffer=shm.buf)
    np.copyto(dst, contig)
    return (shm.name, contig.shape, contig.dtype.str)


def compute_posed_vertices(
    poses: Sequence[Pose],
    stand: Field,
    skull: Field,
    flow: Field,
    head: Field,
    tail: Field,
    edges: IntField,
    eye_frames: Sequence[tuple[Field, Field, float]],
    *,
    max_workers: int | None = None,
) -> list[NDArray[np.float32]]:
    """Compute float32 skin vertices for ``poses`` in order across parallel worker processes."""
    if not poses:
        raise ValueError("poses must be non-empty")
    cap = COMB_MAX_WORKERS if max_workers is None else max_workers
    workers = resolve_comb_workers(len(poses), max_workers=cap)
    eye_list = [
        (np.asarray(f, dtype=np.float64), np.asarray(c, dtype=np.float64), float(r))
        for f, c, r in eye_frames
    ]
    if workers <= 1:
        return [
            pose_skin_vertices(pose, stand, skull, flow, head, tail, edges, eye_list)
            for pose in poses
        ]
    owned: list[SharedMemory] = []
    try:
        specs: dict[str, _ShmSpec] = {
            "stand": _share_array(stand, owned),
            "skull": _share_array(skull, owned),
            "flow": _share_array(flow, owned),
            "head": _share_array(head, owned),
            "tail": _share_array(tail, owned),
        }
        edge_spec = _share_array(edges, owned)
        exe_name = Path(sys.executable).name.lower()
        ctx_method = "spawn" if "python" in exe_name else "fork"
        ctx = multiprocessing.get_context(ctx_method)
        with ProcessPoolExecutor(
            max_workers=workers,
            mp_context=ctx,
            initializer=_init_pose_worker,
            initargs=(specs, edge_spec, eye_list),
        ) as pool:
            return list(pool.map(_pose_worker_eval, poses))
    finally:
        for shm in owned:
            shm.close()
            shm.unlink()

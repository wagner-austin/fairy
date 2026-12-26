"""Pure-numpy spatial comb-jump and triangle-integrity gate for Parker's motion clips."""

from __future__ import annotations

import hmac
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, TypedDict

import numpy as np
from cat_fields import BoolField, Field, IntField, near_mean, place_roots, triangle_frames, unit
from cat_motion import COMB_GATED_CLIPS

#: Maximum allowed angular turn of a trunk hair against its 10 mm skin neighbourhood.
COMB_MAX_ANGLE_DEG: Final[float] = 5.0

#: Maximum allowed fraction of trunk hairs exceeding ``COMB_MAX_ANGLE_DEG`` (1 in 1,000).
COMB_MAX_FRACTION: Final[float] = 0.001

#: Spatial neighbourhood radius in metres for averaging surrounding skin rotation.
COMB_NEIGHBOUR_REACH_M: Final[float] = 0.010

#: Minimum allowed consecutive-frame triangle normal dot product (``<= 0`` means turned over).
TRIANGLE_MIN_NORMAL_DOT: Final[float] = 0.0

#: Minimum allowed ratio of a hair-bearing triangle's area to its ``ROOT_POSE`` reference area.
TRIANGLE_MIN_AREA_RATIO: Final[float] = 0.05

#: Filename written by ``cat_clips.py --comb-only`` inside a clip output directory.
COMB_GATE_FILENAME: Final[str] = "comb-gate.json"


@dataclass(frozen=True)
class CombFrame:
    """Per-frame triangle geometry and 3D tangent coat directions for trunk hairs."""

    centroids: Field  # (nt, 3) triangle centroids in posed space
    edge1: Field  # (nt, 3) unit triangle edge-1 basis vectors
    edge2: Field  # (nt, 3) unit triangle edge-2 basis vectors
    tri_normals: Field  # (nt, 3) unit triangle face normals
    tri_areas: Field  # (nt,) triangle areas in square metres
    trunk_dirs: Field  # (n_trunk, 3) unit 3D coat output directions for trunk hairs


class CombStepMetrics(TypedDict):
    """Spatial comb-turn and triangle-integrity summary for frame pair ``(frame_a, frame_b)``."""

    frame_a: int
    frame_b: int
    trunk_count: int
    turned_count: int
    turned_fraction: float
    max_turn_deg: float
    p999_turn_deg: float
    flipped_triangles: int
    collapsed_triangles: int
    min_normal_dot: float
    min_area_ratio: float
    passed: bool


class CombGateRecord(TypedDict):
    """Persisted comb-gate verdict keyed by ``(clip, cat_code_sha256, hairs, seed)``."""

    clip: str
    cat_code_sha256: str
    hairs: int
    seed: int
    commit: str
    angle_deg: float
    threshold: float
    neighbour_reach_m: float
    min_area_ratio_limit: float
    max_fraction: float
    flipped_triangles: int
    collapsed_triangles: int
    min_normal_dot: float
    min_area_ratio: float
    passed: bool
    steps: list[CombStepMetrics]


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
) -> CombFrame:
    """Extract per-triangle frames and tangent 3D trunk coat output directions for one pose."""
    if len(pick) != len(hair_flow) or len(pick) != len(trunk_mask):
        raise ValueError("pick, hair_flow, and trunk_mask must have the same length")
    if not bool(trunk_mask.any()):
        raise ValueError("trunk_mask selects zero trunk hairs")
    edge1, edge2, tri_normals, tri_areas = triangle_frames(points, triangles)
    centroids = np.asarray(
        (points[triangles[:, 0]] + points[triangles[:, 1]] + points[triangles[:, 2]]) / 3.0,
        dtype=np.float64,
    )
    _, trunk_normals = place_roots(points, normals, triangles, pick[trunk_mask], bary[trunk_mask])
    trunk_dirs = tangent_hair_directions(hair_flow[trunk_mask], trunk_normals)
    return CombFrame(
        centroids=centroids,
        edge1=edge1,
        edge2=edge2,
        tri_normals=tri_normals,
        tri_areas=tri_areas,
        trunk_dirs=trunk_dirs,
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
    """Compare two consecutive frames' 3D coat output against the ~10 mm skin turn and check
    that no hair-bearing triangle flips over or collapses in area.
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
    turned_count = int((diff_deg > max_angle_deg).sum())
    turned_fraction = turned_count / trunk_count

    normal_dots = (state_a.tri_normals[active_tris] * state_b.tri_normals[active_tris]).sum(axis=1)
    flipped_triangles = int((normal_dots <= TRIANGLE_MIN_NORMAL_DOT).sum())
    area_b = state_b.tri_areas[active_tris]
    area_ref = ref_tri_areas[active_tris]
    area_ratios = area_b / np.maximum(area_ref, 1e-12)
    collapsed_triangles = int(((area_ratios < min_area_ratio) | (area_b <= 1e-12)).sum())
    passed = turned_fraction <= max_fraction and flipped_triangles == 0 and collapsed_triangles == 0
    return CombStepMetrics(
        frame_a=frame_a,
        frame_b=frame_b,
        trunk_count=trunk_count,
        turned_count=turned_count,
        turned_fraction=turned_fraction,
        max_turn_deg=float(diff_deg.max()),
        p999_turn_deg=float(np.percentile(diff_deg, 99.9)),
        flipped_triangles=flipped_triangles,
        collapsed_triangles=collapsed_triangles,
        min_normal_dot=float(normal_dots.min()),
        min_area_ratio=float(area_ratios.min()),
        passed=passed,
    )


def build_comb_gate_record(
    clip: str,
    steps: Sequence[CombStepMetrics],
    *,
    cat_code_sha256: str,
    hairs: int,
    seed: int,
    commit: str,
    max_angle_deg: float = COMB_MAX_ANGLE_DEG,
    max_fraction: float = COMB_MAX_FRACTION,
    neighbour_reach_m: float = COMB_NEIGHBOUR_REACH_M,
    min_area_ratio: float = TRIANGLE_MIN_AREA_RATIO,
) -> CombGateRecord:
    """Assemble a keyed ``CombGateRecord`` from evaluated consecutive frame steps."""
    if not steps:
        raise ValueError(f"clip {clip!r} must have at least 1 step")
    step_list = list(steps)
    return CombGateRecord(
        clip=clip,
        cat_code_sha256=cat_code_sha256,
        hairs=hairs,
        seed=seed,
        commit=commit,
        angle_deg=max_angle_deg,
        threshold=max_fraction,
        neighbour_reach_m=neighbour_reach_m,
        min_area_ratio_limit=min_area_ratio,
        max_fraction=max(step["turned_fraction"] for step in step_list),
        flipped_triangles=sum(step["flipped_triangles"] for step in step_list),
        collapsed_triangles=sum(step["collapsed_triangles"] for step in step_list),
        min_normal_dot=min(step["min_normal_dot"] for step in step_list),
        min_area_ratio=min(step["min_area_ratio"] for step in step_list),
        passed=all(step["passed"] for step in step_list),
        steps=step_list,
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
    max_angle_deg: float = COMB_MAX_ANGLE_DEG,
    max_fraction: float = COMB_MAX_FRACTION,
    neighbour_reach_m: float = COMB_NEIGHBOUR_REACH_M,
    min_area_ratio: float = TRIANGLE_MIN_AREA_RATIO,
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
        max_angle_deg=max_angle_deg,
        max_fraction=max_fraction,
        neighbour_reach_m=neighbour_reach_m,
        min_area_ratio=min_area_ratio,
    )


def write_comb_gate_record(out_dir: Path, record: CombGateRecord) -> Path:
    """Write ``comb-gate.json`` atomically into ``out_dir``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / COMB_GATE_FILENAME
    tmp = out_dir / f".{COMB_GATE_FILENAME}.tmp"
    tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, target)
    return target


def _require_float_field(gate_path: Path, raw: dict[object, object], field: str) -> float:
    """Return a required numeric field from ``comb-gate.json`` or refuse by field name."""
    val = raw.get(field)
    if not isinstance(val, int | float) or isinstance(val, bool):
        raise RuntimeError(f"{gate_path} is missing numeric {field!r}")
    return float(val)


def _require_int_field(gate_path: Path, raw: dict[object, object], field: str) -> int:
    """Return a required integer field from ``comb-gate.json`` or refuse by field name."""
    val = raw.get(field)
    if not isinstance(val, int) or isinstance(val, bool):
        raise RuntimeError(f"{gate_path} is missing integer {field!r}")
    return val


def _check_gate_identity(
    gate_path: Path,
    raw: dict[object, object],
    clip: str,
    cat_code_sha256: str,
    hairs: int,
    seed: int,
) -> str:
    """Verify key fields of ``comb-gate.json`` and return the stored cat digest."""
    if raw.get("clip") != clip:
        raise RuntimeError(f"{gate_path} mismatch on 'clip': {raw.get('clip')!r} != {clip!r}")
    stored_digest = raw.get("cat_code_sha256")
    if not isinstance(stored_digest, str) or not hmac.compare_digest(
        stored_digest, cat_code_sha256
    ):
        raise RuntimeError(
            f"{gate_path} mismatch on 'cat_code_sha256': {stored_digest!r} != {cat_code_sha256!r}"
        )
    if raw.get("hairs") != hairs:
        raise RuntimeError(f"{gate_path} mismatch on 'hairs': {raw.get('hairs')!r} != {hairs!r}")
    if raw.get("seed") != seed:
        raise RuntimeError(f"{gate_path} mismatch on 'seed': {raw.get('seed')!r} != {seed!r}")
    return stored_digest


def require_passing_comb_gate(
    out_dir: Path,
    clip: str,
    *,
    cat_code_sha256: str,
    hairs: int,
    seed: int,
) -> CombGateRecord | None:
    """Verify a passing ``comb-gate.json`` exists for ``(clip, cat_code_sha256, hairs, seed)``.

    Returns ``None`` for clips exempt from the trunk comb gate (``lids``). Refuses with the
    exact mismatched or missing field name otherwise.
    """
    if clip not in COMB_GATED_CLIPS:
        return None
    gate_path = out_dir / COMB_GATE_FILENAME
    if not gate_path.is_file():
        raise RuntimeError(f"missing {gate_path}: run cat_clips.py --comb-only --clip {clip} first")
    raw: object = json.loads(gate_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise RuntimeError(f"{gate_path} is not a JSON object")
    stored_digest = _check_gate_identity(gate_path, raw, clip, cat_code_sha256, hairs, seed)
    angle_deg = _require_float_field(gate_path, raw, "angle_deg")
    threshold = _require_float_field(gate_path, raw, "threshold")
    neighbour_reach_m = _require_float_field(gate_path, raw, "neighbour_reach_m")
    min_area_ratio_limit = _require_float_field(gate_path, raw, "min_area_ratio_limit")
    max_fraction = _require_float_field(gate_path, raw, "max_fraction")
    flipped_triangles = _require_int_field(gate_path, raw, "flipped_triangles")
    collapsed_triangles = _require_int_field(gate_path, raw, "collapsed_triangles")
    min_normal_dot = _require_float_field(gate_path, raw, "min_normal_dot")
    min_area_ratio = _require_float_field(gate_path, raw, "min_area_ratio")
    if angle_deg > COMB_MAX_ANGLE_DEG:
        raise RuntimeError(
            f"{gate_path} mismatch on 'angle_deg': {angle_deg!r} > {COMB_MAX_ANGLE_DEG!r}"
        )
    if threshold > COMB_MAX_FRACTION:
        raise RuntimeError(
            f"{gate_path} mismatch on 'threshold': {threshold!r} > {COMB_MAX_FRACTION!r}"
        )
    if min_area_ratio_limit < TRIANGLE_MIN_AREA_RATIO:
        raise RuntimeError(
            f"{gate_path} mismatch on 'min_area_ratio_limit': "
            f"{min_area_ratio_limit!r} < {TRIANGLE_MIN_AREA_RATIO!r}"
        )
    if (
        raw.get("passed") is not True
        or max_fraction > threshold
        or flipped_triangles > 0
        or collapsed_triangles > 0
    ):
        raise RuntimeError(
            f"{gate_path} did not pass comb gate "
            f"(max_fraction={max_fraction!r}, threshold={threshold!r}, "
            f"flipped_triangles={flipped_triangles!r}, collapsed_triangles={collapsed_triangles!r})"
        )
    commit = raw.get("commit")
    if not isinstance(commit, str) or not commit:
        raise RuntimeError(f"{gate_path} is missing non-empty 'commit'")
    steps_raw = raw.get("steps")
    if not isinstance(steps_raw, list) or not steps_raw:
        raise RuntimeError(f"{gate_path} is missing non-empty 'steps'")
    return CombGateRecord(
        clip=clip,
        cat_code_sha256=stored_digest,
        hairs=hairs,
        seed=seed,
        commit=commit,
        angle_deg=angle_deg,
        threshold=threshold,
        neighbour_reach_m=neighbour_reach_m,
        min_area_ratio_limit=min_area_ratio_limit,
        max_fraction=max_fraction,
        flipped_triangles=flipped_triangles,
        collapsed_triangles=collapsed_triangles,
        min_normal_dot=min_normal_dot,
        min_area_ratio=min_area_ratio,
        passed=True,
        steps=steps_raw,
    )

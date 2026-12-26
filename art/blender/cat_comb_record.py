"""Persistence and key/limit validation for ``comb-gate.json`` records."""

from __future__ import annotations

import hmac
import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Final, TypedDict

from cat_fold import NECK_MIN_SQUEEZE, NeckFoldSummary
from cat_motion import COMB_GATED_CLIPS, room_camera

#: Maximum allowed angular turn of a seen trunk hair against its 10 mm skin neighbourhood.
COMB_MAX_ANGLE_DEG: Final[float] = 5.0

#: Maximum allowed seen-turned share of trunk hairs exceeding ``COMB_MAX_ANGLE_DEG`` (1 in 1,000).
COMB_MAX_FRACTION: Final[float] = 0.001

#: Spatial neighbourhood radius in metres for averaging surrounding skin rotation.
COMB_NEIGHBOUR_REACH_M: Final[float] = 0.010

#: Minimum allowed consecutive-frame triangle normal dot product (``<= 0`` means turned over).
TRIANGLE_MIN_NORMAL_DOT: Final[float] = 0.0

#: Minimum allowed ratio of a seen hair-bearing triangle's area to its ``ROOT_POSE`` reference.
TRIANGLE_MIN_AREA_RATIO: Final[float] = 0.05

#: Minimum fraction of first-step seen hairs/triangles every later step must keep in view.
VISIBILITY_MIN_RATIO: Final[float] = 0.5

#: Filename written by ``cat_clips.py --comb-only`` inside a clip output directory.
COMB_GATE_FILENAME: Final[str] = "comb-gate.json"


class CombStepMetrics(TypedDict):
    """Spatial comb-turn, triangle-integrity, and visibility summary for one frame step."""

    frame_a: int
    frame_b: int
    trunk_count: int
    seen_trunk_hairs: int
    unseen_trunk_hairs: int
    turned_seen_count: int
    turned_unseen_count: int
    turned_seen_fraction: float
    turned_total_fraction: float
    max_seen_turn_deg: float
    p999_seen_turn_deg: float
    seen_active_triangles: int
    unseen_active_triangles: int
    flipped_triangles_seen: int
    flipped_triangles_unseen: int
    collapsed_triangles_seen: int
    collapsed_triangles_unseen: int
    min_seen_normal_dot: float
    min_seen_area_ratio: float
    passed: bool


class CombGateRecord(TypedDict):
    """Persisted comb-gate verdict keyed by ``(clip, cat_code_sha256, hairs, seed)``."""

    clip: str
    cat_code_sha256: str
    hairs: int
    seed: int
    commit: str
    camera: str
    angle_deg: float
    threshold: float
    neighbour_reach_m: float
    min_area_ratio_limit: float
    visibility_min_ratio: float
    first_seen_trunk_hairs: int
    min_seen_trunk_hairs: int
    first_seen_active_triangles: int
    min_seen_active_triangles: int
    max_seen_fraction: float
    max_total_fraction: float
    flipped_triangles_seen: int
    flipped_triangles_unseen: int
    collapsed_triangles_seen: int
    collapsed_triangles_unseen: int
    min_seen_normal_dot: float
    min_seen_area_ratio: float
    neck_fold: NeckFoldSummary | None
    passed: bool
    steps: list[CombStepMetrics]


def build_comb_gate_record(
    clip: str,
    steps: Sequence[CombStepMetrics],
    *,
    cat_code_sha256: str,
    hairs: int,
    seed: int,
    commit: str,
    camera_name: str,
    max_angle_deg: float = COMB_MAX_ANGLE_DEG,
    max_fraction: float = COMB_MAX_FRACTION,
    neighbour_reach_m: float = COMB_NEIGHBOUR_REACH_M,
    min_area_ratio: float = TRIANGLE_MIN_AREA_RATIO,
    visibility_min_ratio: float = VISIBILITY_MIN_RATIO,
    neck_fold: NeckFoldSummary | None = None,
) -> CombGateRecord:
    """Assemble a keyed ``CombGateRecord`` and enforce the non-zero / >=50% visibility floor."""
    if not steps:
        raise ValueError(f"clip {clip!r} must have at least 1 step")
    step_list = list(steps)
    first_hairs = step_list[0]["seen_trunk_hairs"]
    min_hairs = min(step["seen_trunk_hairs"] for step in step_list)
    first_tris = step_list[0]["seen_active_triangles"]
    min_tris = min(step["seen_active_triangles"] for step in step_list)
    visibility_ok = (
        first_hairs > 0
        and first_tris > 0
        and min_hairs >= visibility_min_ratio * first_hairs
        and min_tris >= visibility_min_ratio * first_tris
    )
    neck_ok = True if neck_fold is None else neck_fold["passed"]
    return CombGateRecord(
        clip=clip,
        cat_code_sha256=cat_code_sha256,
        hairs=hairs,
        seed=seed,
        commit=commit,
        camera=camera_name,
        angle_deg=max_angle_deg,
        threshold=max_fraction,
        neighbour_reach_m=neighbour_reach_m,
        min_area_ratio_limit=min_area_ratio,
        visibility_min_ratio=visibility_min_ratio,
        first_seen_trunk_hairs=first_hairs,
        min_seen_trunk_hairs=min_hairs,
        first_seen_active_triangles=first_tris,
        min_seen_active_triangles=min_tris,
        max_seen_fraction=max(step["turned_seen_fraction"] for step in step_list),
        max_total_fraction=max(step["turned_total_fraction"] for step in step_list),
        flipped_triangles_seen=sum(step["flipped_triangles_seen"] for step in step_list),
        flipped_triangles_unseen=sum(step["flipped_triangles_unseen"] for step in step_list),
        collapsed_triangles_seen=sum(step["collapsed_triangles_seen"] for step in step_list),
        collapsed_triangles_unseen=sum(step["collapsed_triangles_unseen"] for step in step_list),
        min_seen_normal_dot=min(step["min_seen_normal_dot"] for step in step_list),
        min_seen_area_ratio=min(step["min_seen_area_ratio"] for step in step_list),
        neck_fold=neck_fold,
        passed=visibility_ok and neck_ok and all(step["passed"] for step in step_list),
        steps=step_list,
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
    val = raw.get(field)
    if not isinstance(val, int | float) or isinstance(val, bool):
        raise RuntimeError(f"{gate_path} is missing numeric {field!r}")
    return float(val)


def _require_int_field(gate_path: Path, raw: dict[object, object], field: str) -> int:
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
    expected_camera = room_camera().name
    if raw.get("camera") != expected_camera:
        raise RuntimeError(
            f"{gate_path} mismatch on 'camera': {raw.get('camera')!r} != {expected_camera!r}"
        )
    return stored_digest


def _check_gate_limits(
    gate_path: Path,
    angle_deg: float,
    threshold: float,
    min_area_ratio_limit: float,
    visibility_min_ratio: float,
    first_seen_hairs: int,
    min_seen_hairs: int,
    first_seen_tris: int,
    min_seen_tris: int,
) -> None:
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
    if visibility_min_ratio < VISIBILITY_MIN_RATIO:
        raise RuntimeError(
            f"{gate_path} mismatch on 'visibility_min_ratio': "
            f"{visibility_min_ratio!r} < {VISIBILITY_MIN_RATIO!r}"
        )
    if (
        first_seen_hairs <= 0
        or first_seen_tris <= 0
        or min_seen_hairs < visibility_min_ratio * first_seen_hairs
        or min_seen_tris < visibility_min_ratio * first_seen_tris
    ):
        raise RuntimeError(
            f"{gate_path} failed camera visibility floor "
            f"(hairs={min_seen_hairs}/{first_seen_hairs}, tris={min_seen_tris}/{first_seen_tris})"
        )


def _validate_neck_fold(gate_path: Path, raw: dict[object, object]) -> NeckFoldSummary:
    nf = raw.get("neck_fold")
    if not isinstance(nf, dict):
        raise RuntimeError(f"{gate_path} is missing 'neck_fold' summary")
    limit = _require_float_field(gate_path, nf, "min_neck_squeeze_limit")
    if limit < NECK_MIN_SQUEEZE:
        raise RuntimeError(
            f"{gate_path} mismatch on 'min_neck_squeeze_limit': {limit!r} < {NECK_MIN_SQUEEZE!r}"
        )
    min_edges = _require_int_field(gate_path, nf, "min_seen_neck_edges")
    min_pairs = _require_int_field(gate_path, nf, "min_seen_neck_pairs")
    min_sq = _require_float_field(gate_path, nf, "min_seen_neck_squeeze")
    turned_seen = _require_int_field(gate_path, nf, "turned_neck_pairs_seen")
    turned_unseen = _require_int_field(gate_path, nf, "turned_neck_pairs_unseen")
    min_dot = _require_float_field(gate_path, nf, "min_seen_neck_pair_dot")
    if (
        nf.get("passed") is not True
        or min_edges <= 0
        or min_pairs <= 0
        or turned_seen > 0
        or min_sq < limit
    ):
        raise RuntimeError(
            f"{gate_path} did not pass neck-fold gate "
            f"(min_seen_neck_squeeze={min_sq!r}, limit={limit!r}, "
            f"turned_neck_pairs_seen={turned_seen!r}, seen={min_edges}/{min_pairs})"
        )
    return NeckFoldSummary(
        min_neck_squeeze_limit=limit,
        min_seen_neck_edges=min_edges,
        min_seen_neck_pairs=min_pairs,
        min_seen_neck_squeeze=min_sq,
        turned_neck_pairs_seen=turned_seen,
        turned_neck_pairs_unseen=turned_unseen,
        min_seen_neck_pair_dot=min_dot,
        passed=True,
    )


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
    visibility_min_ratio = _require_float_field(gate_path, raw, "visibility_min_ratio")
    first_seen_hairs = _require_int_field(gate_path, raw, "first_seen_trunk_hairs")
    min_seen_hairs = _require_int_field(gate_path, raw, "min_seen_trunk_hairs")
    first_seen_tris = _require_int_field(gate_path, raw, "first_seen_active_triangles")
    min_seen_tris = _require_int_field(gate_path, raw, "min_seen_active_triangles")
    max_seen_fraction = _require_float_field(gate_path, raw, "max_seen_fraction")
    max_total_fraction = _require_float_field(gate_path, raw, "max_total_fraction")
    flipped_seen = _require_int_field(gate_path, raw, "flipped_triangles_seen")
    flipped_unseen = _require_int_field(gate_path, raw, "flipped_triangles_unseen")
    collapsed_seen = _require_int_field(gate_path, raw, "collapsed_triangles_seen")
    collapsed_unseen = _require_int_field(gate_path, raw, "collapsed_triangles_unseen")
    min_seen_normal_dot = _require_float_field(gate_path, raw, "min_seen_normal_dot")
    min_seen_area_ratio = _require_float_field(gate_path, raw, "min_seen_area_ratio")
    _check_gate_limits(
        gate_path,
        angle_deg,
        threshold,
        min_area_ratio_limit,
        visibility_min_ratio,
        first_seen_hairs,
        min_seen_hairs,
        first_seen_tris,
        min_seen_tris,
    )
    if (
        raw.get("passed") is not True
        or max_seen_fraction > threshold
        or flipped_seen > 0
        or collapsed_seen > 0
    ):
        raise RuntimeError(
            f"{gate_path} did not pass comb gate "
            f"(max_seen_fraction={max_seen_fraction!r}, threshold={threshold!r}, "
            f"flipped_triangles_seen={flipped_seen!r}, collapsed_triangles_seen={collapsed_seen!r})"
        )
    neck_fold = _validate_neck_fold(gate_path, raw)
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
        camera=room_camera().name,
        angle_deg=angle_deg,
        threshold=threshold,
        neighbour_reach_m=neighbour_reach_m,
        min_area_ratio_limit=min_area_ratio_limit,
        visibility_min_ratio=visibility_min_ratio,
        first_seen_trunk_hairs=first_seen_hairs,
        min_seen_trunk_hairs=min_seen_hairs,
        first_seen_active_triangles=first_seen_tris,
        min_seen_active_triangles=min_seen_tris,
        max_seen_fraction=max_seen_fraction,
        max_total_fraction=max_total_fraction,
        flipped_triangles_seen=flipped_seen,
        flipped_triangles_unseen=flipped_unseen,
        collapsed_triangles_seen=collapsed_seen,
        collapsed_triangles_unseen=collapsed_unseen,
        min_seen_normal_dot=min_seen_normal_dot,
        min_seen_area_ratio=min_seen_area_ratio,
        neck_fold=neck_fold,
        passed=True,
        steps=steps_raw,
    )

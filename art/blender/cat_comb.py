"""Pure-numpy comb-direction jump gate for Parker's motion clips (zero Blender dependency)."""

from __future__ import annotations

import hmac
import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Final, TypedDict

import numpy as np
from cat_fields import BoolField, Field, IntField, unit
from cat_motion import COMB_GATED_CLIPS

#: Maximum allowed angular turn of a trunk hair's local comb direction between adjacent frames.
COMB_MAX_ANGLE_DEG: Final[float] = 5.0

#: Maximum allowed fraction of trunk hairs exceeding ``COMB_MAX_ANGLE_DEG`` (1 in 1,000).
COMB_MAX_FRACTION: Final[float] = 0.001

#: Filename written by ``cat_clips.py --comb-only`` inside a clip output directory.
COMB_GATE_FILENAME: Final[str] = "comb-gate.json"


class CombStepMetrics(TypedDict):
    """Comb-angle jump summary for one consecutive frame pair ``(frame_a, frame_b)``."""

    frame_a: int
    frame_b: int
    trunk_count: int
    turned_count: int
    turned_fraction: float
    max_turn_deg: float
    p999_turn_deg: float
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
    max_fraction: float
    passed: bool
    steps: list[CombStepMetrics]


def local_comb_angles(
    points: Field,
    triangles: IntField,
    pick: IntField,
    flow_at_roots: Field,
) -> Field:
    """Measure each hair's comb direction in the local orthonormal frame of its own triangle."""
    v0 = points[triangles[pick, 0]]
    v1 = points[triangles[pick, 1]]
    v2 = points[triangles[pick, 2]]
    edge1 = unit(v1 - v0)
    normal = unit(np.cross(v1 - v0, v2 - v0))
    edge2 = unit(np.cross(normal, edge1))
    cx = (flow_at_roots * edge1).sum(axis=1)
    cy = (flow_at_roots * edge2).sum(axis=1)
    return np.asarray(np.arctan2(cy, cx), dtype=np.float64)


def comb_step_metrics(
    frame_a: int,
    frame_b: int,
    angle_a: Field,
    angle_b: Field,
    trunk_mask: BoolField,
    *,
    max_angle_deg: float = COMB_MAX_ANGLE_DEG,
    max_fraction: float = COMB_MAX_FRACTION,
) -> CombStepMetrics:
    """Compare two consecutive frames' local comb angles over trunk hairs."""
    if len(angle_a) != len(angle_b) or len(angle_a) != len(trunk_mask):
        raise ValueError("angle_a, angle_b, and trunk_mask must have the same length")
    trunk_count = int(trunk_mask.sum())
    if trunk_count <= 0:
        raise ValueError("trunk_mask selects zero trunk hairs")
    delta = angle_b[trunk_mask] - angle_a[trunk_mask]
    diff_deg = np.degrees(np.abs(np.arctan2(np.sin(delta), np.cos(delta))))
    turned_count = int((diff_deg > max_angle_deg).sum())
    turned_fraction = turned_count / trunk_count
    return CombStepMetrics(
        frame_a=frame_a,
        frame_b=frame_b,
        trunk_count=trunk_count,
        turned_count=turned_count,
        turned_fraction=turned_fraction,
        max_turn_deg=float(diff_deg.max()),
        p999_turn_deg=float(np.percentile(diff_deg, 99.9)),
        passed=turned_fraction <= max_fraction,
    )


def evaluate_comb_sequence(
    clip: str,
    angles_by_frame: Sequence[Field],
    trunk_mask: BoolField,
    *,
    cat_code_sha256: str,
    hairs: int,
    seed: int,
    commit: str,
    max_angle_deg: float = COMB_MAX_ANGLE_DEG,
    max_fraction: float = COMB_MAX_FRACTION,
) -> CombGateRecord:
    """Evaluate every consecutive frame pair of a clip and return a keyed ``CombGateRecord``."""
    if len(angles_by_frame) < 2:
        raise ValueError(f"clip {clip!r} must have at least 2 frames, got {len(angles_by_frame)}")
    steps: list[CombStepMetrics] = [
        comb_step_metrics(
            idx,
            idx + 1,
            angles_by_frame[idx],
            angles_by_frame[idx + 1],
            trunk_mask,
            max_angle_deg=max_angle_deg,
            max_fraction=max_fraction,
        )
        for idx in range(len(angles_by_frame) - 1)
    ]
    worst = max(step["turned_fraction"] for step in steps)
    return CombGateRecord(
        clip=clip,
        cat_code_sha256=cat_code_sha256,
        hairs=hairs,
        seed=seed,
        commit=commit,
        angle_deg=max_angle_deg,
        threshold=max_fraction,
        max_fraction=worst,
        passed=all(step["passed"] for step in steps),
        steps=steps,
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
    max_fraction = _require_float_field(gate_path, raw, "max_fraction")
    if angle_deg > COMB_MAX_ANGLE_DEG:
        raise RuntimeError(
            f"{gate_path} mismatch on 'angle_deg': {angle_deg!r} > {COMB_MAX_ANGLE_DEG!r}"
        )
    if threshold > COMB_MAX_FRACTION:
        raise RuntimeError(
            f"{gate_path} mismatch on 'threshold': {threshold!r} > {COMB_MAX_FRACTION!r}"
        )
    if raw.get("passed") is not True or max_fraction > threshold:
        raise RuntimeError(
            f"{gate_path} did not pass comb gate "
            f"(max_fraction={max_fraction!r}, threshold={threshold!r})"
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
        max_fraction=max_fraction,
        passed=True,
        steps=steps_raw,
    )

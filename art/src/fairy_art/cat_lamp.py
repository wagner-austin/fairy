"""Pre-committed floor-lamp A1/A2 report validator (pure stdlib, zero Blender dependency)."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Final, TypedDict

from mcp_shared_py.file_io import read_file
from mcp_shared_py.validation import require_bool, require_float, require_int
from mcp_shared_py.validation_containers import require_list, require_mapping

from .errors import AnimationFileMissingError
from .record import RecordMalformedError, require_digest, require_exact_keys

#: Pre-committed limits locked in 0c33894a before any room render.
MAX_LINEAR_CONSERVATION_REL: Final[float] = 0.005
A1_PATCH_SIZE: Final[int] = 20
A1_THRESHOLD: Final[float] = 2.0
CHECK_A_MAX_MAE: Final[float] = 0.25
CHECK_A_MAX_P999: Final[float] = 1.0
CHECK_A_MAX_PIXEL: Final[float] = 2.0
CHECK_B_PATCH_SIZE: Final[int] = 16
CHECK_B_MAX_PATCH_MAE: Final[float] = 1.0
CHECK_B_MAX_PATCH_P99: Final[float] = 2.5
CHECK_B_MAX_PATCH_MAX: Final[float] = 6.0
CHECK_B_MAX_CHANNEL_BIAS: Final[float] = 0.5
CHECK_C_MIN_LAMP_DELTA: Final[float] = 20.0

REPORT_FIELDS: Final[tuple[str, ...]] = (
    "exr_sha256",
    "lamp_on_sha256",
    "lamp_off_sha256",
    "width",
    "height",
    "linear_conservation_mean_abs",
    "linear_conservation_max_abs",
    "linear_conservation_rel_max",
    "a1",
    "check_c",
    "check_a",
    "check_b",
)

A1_FIELDS: Final[tuple[str, ...]] = (
    "patch_size",
    "threshold",
    "parker_box",
    "parker_max_patch_diff",
    "parker_mean_patch_diff",
    "per_clip_max_patch_diff",
    "parker_needed_twice",
)
CHECK_A_FIELDS: Final[tuple[str, ...]] = ("mae", "p999", "max")
CHECK_B_FIELDS: Final[tuple[str, ...]] = (
    "patch_size",
    "patch_mae",
    "patch_p99",
    "patch_max",
    "channel_bias",
    "pixel_mae",
    "pixel_p99",
)
CHECK_C_FIELDS: Final[tuple[str, ...]] = ("patch_size", "lamp_half_max_patch_diff")


class LampVerificationSummary(TypedDict):
    """Typed verdict returned by :func:`verify_lamp_report`."""

    width: int
    height: int
    parker_needed_twice: bool
    parker_max_patch_diff: float
    lamp_half_max_patch_diff: float
    has_check_a: bool
    has_check_b: bool


def _require_finite_nonneg(value: object, field: str, source: str) -> float:
    num = require_float(value, field)
    if not math.isfinite(num) or num < 0.0:
        raise RecordMalformedError(source, f"{field} must be finite and >= 0, got {num}")
    return num


def _require_pos_int(value: object, field: str, source: str) -> int:
    num = require_int(value, field)
    if num <= 0:
        raise RecordMalformedError(source, f"{field} must be positive, got {num}")
    return num


def _verify_a1(raw: Mapping[str, object], source: str) -> tuple[bool, float]:
    require_exact_keys(raw, A1_FIELDS, source, "a1")
    patch_size = _require_pos_int(raw["patch_size"], "a1.patch_size", source)
    if patch_size not in (A1_PATCH_SIZE,):
        raise RecordMalformedError(
            source, f"a1.patch_size must be {A1_PATCH_SIZE}, got {patch_size}"
        )
    threshold = _require_finite_nonneg(raw["threshold"], "a1.threshold", source)
    if threshold not in (A1_THRESHOLD,):
        raise RecordMalformedError(
            source, f"a1.threshold must be {A1_THRESHOLD}, got {threshold}"
        )
    box = require_list(raw["parker_box"], "a1.parker_box")
    if len(box) not in (4,):
        raise RecordMalformedError(source, f"a1.parker_box must have 4 ints, got {len(box)}")
    for idx, coord in enumerate(box):
        require_int(coord, f"a1.parker_box[{idx}]")
    parker_max = _require_finite_nonneg(
        raw["parker_max_patch_diff"], "a1.parker_max_patch_diff", source
    )
    _require_finite_nonneg(raw["parker_mean_patch_diff"], "a1.parker_mean_patch_diff", source)
    per_clip = require_mapping(raw["per_clip_max_patch_diff"], "a1.per_clip_max_patch_diff")
    if not per_clip:
        raise RecordMalformedError(source, "a1.per_clip_max_patch_diff must be non-empty")
    for name, val in per_clip.items():
        _require_finite_nonneg(val, f"a1.per_clip_max_patch_diff.{name}", source)
    needed_twice = require_bool(raw["parker_needed_twice"], "a1.parker_needed_twice")
    expected_twice = parker_max >= A1_THRESHOLD
    if needed_twice != expected_twice:
        raise RecordMalformedError(
            source,
            f"a1.parker_needed_twice={needed_twice} disagrees with "
            f"parker_max_patch_diff={parker_max} (threshold {A1_THRESHOLD})",
        )
    return needed_twice, parker_max


def _verify_check_a(raw: Mapping[str, object], source: str) -> None:
    require_exact_keys(raw, CHECK_A_FIELDS, source, "check_a")
    mae = _require_finite_nonneg(raw["mae"], "check_a.mae", source)
    p999 = _require_finite_nonneg(raw["p999"], "check_a.p999", source)
    peak = _require_finite_nonneg(raw["max"], "check_a.max", source)
    if mae > CHECK_A_MAX_MAE:
        raise RecordMalformedError(
            source, f"check_a.mae={mae} exceeds pre-committed limit {CHECK_A_MAX_MAE}"
        )
    if p999 > CHECK_A_MAX_P999:
        raise RecordMalformedError(
            source, f"check_a.p999={p999} exceeds pre-committed limit {CHECK_A_MAX_P999}"
        )
    if peak > CHECK_A_MAX_PIXEL:
        raise RecordMalformedError(
            source, f"check_a.max={peak} exceeds pre-committed limit {CHECK_A_MAX_PIXEL}"
        )


def _verify_check_b(raw: Mapping[str, object], source: str) -> None:
    require_exact_keys(raw, CHECK_B_FIELDS, source, "check_b")
    patch_size = _require_pos_int(raw["patch_size"], "check_b.patch_size", source)
    if patch_size not in (CHECK_B_PATCH_SIZE,):
        raise RecordMalformedError(
            source, f"check_b.patch_size must be {CHECK_B_PATCH_SIZE}, got {patch_size}"
        )
    p_mae = _require_finite_nonneg(raw["patch_mae"], "check_b.patch_mae", source)
    p_p99 = _require_finite_nonneg(raw["patch_p99"], "check_b.patch_p99", source)
    p_max = _require_finite_nonneg(raw["patch_max"], "check_b.patch_max", source)
    _require_finite_nonneg(raw["pixel_mae"], "check_b.pixel_mae", source)
    _require_finite_nonneg(raw["pixel_p99"], "check_b.pixel_p99", source)
    if p_mae > CHECK_B_MAX_PATCH_MAE:
        raise RecordMalformedError(
            source, f"check_b.patch_mae={p_mae} exceeds limit {CHECK_B_MAX_PATCH_MAE}"
        )
    if p_p99 > CHECK_B_MAX_PATCH_P99:
        raise RecordMalformedError(
            source, f"check_b.patch_p99={p_p99} exceeds limit {CHECK_B_MAX_PATCH_P99}"
        )
    if p_max > CHECK_B_MAX_PATCH_MAX:
        raise RecordMalformedError(
            source, f"check_b.patch_max={p_max} exceeds limit {CHECK_B_MAX_PATCH_MAX}"
        )
    bias = require_list(raw["channel_bias"], "check_b.channel_bias")
    if len(bias) not in (3,):
        raise RecordMalformedError(
            source, f"check_b.channel_bias must have 3 values, got {len(bias)}"
        )
    for ch, item in enumerate(bias):
        val = require_float(item, f"check_b.channel_bias[{ch}]")
        if not math.isfinite(val) or abs(val) > CHECK_B_MAX_CHANNEL_BIAS:
            raise RecordMalformedError(
                source,
                f"check_b.channel_bias[{ch}]={val} exceeds limit +/-{CHECK_B_MAX_CHANNEL_BIAS}",
            )


def _verify_check_c(raw: Mapping[str, object], source: str) -> float:
    require_exact_keys(raw, CHECK_C_FIELDS, source, "check_c")
    patch_size = _require_pos_int(raw["patch_size"], "check_c.patch_size", source)
    if patch_size not in (A1_PATCH_SIZE,):
        raise RecordMalformedError(
            source, f"check_c.patch_size must be {A1_PATCH_SIZE}, got {patch_size}"
        )
    lamp_delta = _require_finite_nonneg(
        raw["lamp_half_max_patch_diff"], "check_c.lamp_half_max_patch_diff", source
    )
    if lamp_delta < CHECK_C_MIN_LAMP_DELTA:
        raise RecordMalformedError(
            source,
            f"check_c.lamp_half_max_patch_diff={lamp_delta} is below minimum "
            f"{CHECK_C_MIN_LAMP_DELTA}",
        )
    return lamp_delta


def verify_lamp_report(report_path: Path) -> LampVerificationSummary:
    """Validate a ``lamp-report.json`` produced by ``lamp_agx.py`` against A1/A2 limits."""
    source = str(report_path)
    if not report_path.is_file():
        raise AnimationFileMissingError(source, "lamp report JSON is missing")
    parsed: object = json.loads(read_file(source).decode("utf-8"))
    raw = require_mapping(parsed, "lamp report")
    require_exact_keys(raw, REPORT_FIELDS, source, "lamp report")
    for digest_key in ("exr_sha256", "lamp_on_sha256", "lamp_off_sha256"):
        require_digest(raw[digest_key], digest_key, source)
    width = _require_pos_int(raw["width"], "width", source)
    height = _require_pos_int(raw["height"], "height", source)
    _require_finite_nonneg(
        raw["linear_conservation_mean_abs"], "linear_conservation_mean_abs", source
    )
    _require_finite_nonneg(
        raw["linear_conservation_max_abs"], "linear_conservation_max_abs", source
    )
    rel_max = _require_finite_nonneg(
        raw["linear_conservation_rel_max"], "linear_conservation_rel_max", source
    )
    if rel_max > MAX_LINEAR_CONSERVATION_REL:
        raise RecordMalformedError(
            source,
            f"linear_conservation_rel_max={rel_max} exceeds limit {MAX_LINEAR_CONSERVATION_REL}",
        )
    needed_twice, parker_max = _verify_a1(require_mapping(raw["a1"], "a1"), source)
    lamp_delta = _verify_check_c(require_mapping(raw["check_c"], "check_c"), source)
    has_check_a = raw["check_a"] is not None
    if has_check_a:
        _verify_check_a(require_mapping(raw["check_a"], "check_a"), source)
    has_check_b = raw["check_b"] is not None
    if has_check_b:
        _verify_check_b(require_mapping(raw["check_b"], "check_b"), source)
    return LampVerificationSummary(
        width=width,
        height=height,
        parker_needed_twice=needed_twice,
        parker_max_patch_diff=parker_max,
        lamp_half_max_patch_diff=lamp_delta,
        has_check_a=has_check_a,
        has_check_b=has_check_b,
    )


__all__ = [
    "A1_PATCH_SIZE",
    "A1_THRESHOLD",
    "CHECK_A_MAX_MAE",
    "CHECK_A_MAX_P999",
    "CHECK_A_MAX_PIXEL",
    "CHECK_B_MAX_CHANNEL_BIAS",
    "CHECK_B_MAX_PATCH_MAE",
    "CHECK_B_MAX_PATCH_MAX",
    "CHECK_B_MAX_PATCH_P99",
    "CHECK_B_PATCH_SIZE",
    "CHECK_C_MIN_LAMP_DELTA",
    "MAX_LINEAR_CONSERVATION_REL",
    "LampVerificationSummary",
    "verify_lamp_report",
]

"""Tests for ``fairy_art.cat_lamp`` (pre-committed A1/A2 lamp report verification)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from mcp_shared_py.validation import JSONTypeError

from fairy_art.cat_lamp import (
    A1_PATCH_SIZE,
    A1_THRESHOLD,
    CHECK_A_MAX_MAE,
    CHECK_A_MAX_P999,
    CHECK_A_MAX_PIXEL,
    CHECK_B_MAX_CHANNEL_BIAS,
    CHECK_B_MAX_PATCH_MAE,
    CHECK_B_MAX_PATCH_MAX,
    CHECK_B_MAX_PATCH_P99,
    CHECK_B_PATCH_SIZE,
    CHECK_C_MIN_LAMP_DELTA,
    MAX_LINEAR_CONSERVATION_REL,
    verify_lamp_report,
)
from fairy_art.errors import AnimationFileMissingError
from fairy_art.record import RecordMalformedError

HEX_A = "a" * 64
HEX_B = "b" * 64
HEX_C = "c" * 64


def _valid_report(
    *,
    parker_max: float = 1.5,
    needed_twice: bool = False,
    include_a: bool = True,
    include_b: bool = True,
    at_ceiling: bool = True,
) -> dict[str, object]:
    check_a = (
        {"mae": 0.25, "p999": 1.0, "max": 2.0}
        if at_ceiling
        else {"mae": 0.1, "p999": 0.5, "max": 1.0}
    )
    check_b = (
        {
            "patch_size": 16,
            "patch_mae": 1.0,
            "patch_p99": 2.5,
            "patch_max": 6.0,
            "channel_bias": [-0.5, 0.0, 0.5],
            "pixel_mae": 3.2,
            "pixel_p99": 12.0,
        }
        if at_ceiling
        else {
            "patch_size": 16,
            "patch_mae": 0.4,
            "patch_p99": 1.2,
            "patch_max": 3.0,
            "channel_bias": [-0.1, 0.0, 0.1],
            "pixel_mae": 2.0,
            "pixel_p99": 8.0,
        }
    )
    return {
        "exr_sha256": HEX_A,
        "lamp_on_sha256": HEX_B,
        "lamp_off_sha256": HEX_C,
        "width": 3840,
        "height": 2160,
        "linear_conservation_mean_abs": 0.0001,
        "linear_conservation_max_abs": 0.001,
        "linear_conservation_rel_max": 0.005 if at_ceiling else 0.001,
        "a1": {
            "patch_size": 20,
            "threshold": 2.0,
            "parker_box": [2320, 880, 3420, 1480],
            "parker_max_patch_diff": parker_max,
            "parker_mean_patch_diff": 0.25,
            "per_clip_max_patch_diff": {"breathe": 0.5, "lids": parker_max},
            "parker_needed_twice": needed_twice,
        },
        "check_c": {
            "patch_size": 20,
            "lamp_half_max_patch_diff": 20.0 if at_ceiling else 45.0,
        },
        "check_a": check_a if include_a else None,
        "check_b": check_b if include_b else None,
    }


def _write_json(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _with_nested(section: str, key: str, value: object) -> dict[str, object]:
    report = _valid_report()
    sub = report[section]
    assert isinstance(sub, dict)
    sub[key] = value
    return report


def _with_top(key: str, value: object) -> dict[str, object]:
    report = _valid_report()
    report[key] = value
    return report


def test_precommitted_constants_match_plan_literals() -> None:
    """Exported pre-committed A1/A2 limits equal their exact locked values."""
    assert (
        A1_PATCH_SIZE,
        A1_THRESHOLD,
        CHECK_A_MAX_MAE,
        CHECK_A_MAX_P999,
        CHECK_A_MAX_PIXEL,
        CHECK_B_PATCH_SIZE,
        CHECK_B_MAX_PATCH_MAE,
        CHECK_B_MAX_PATCH_P99,
        CHECK_B_MAX_PATCH_MAX,
        CHECK_B_MAX_CHANNEL_BIAS,
        CHECK_C_MIN_LAMP_DELTA,
        MAX_LINEAR_CONSERVATION_REL,
    ) == (20, 2.0, 0.25, 1.0, 2.0, 16, 1.0, 2.5, 6.0, 0.5, 20.0, 0.005)


def test_verify_lamp_report_accepts_bounds_interior_and_optional_checks(tmp_path: Path) -> None:
    """Both exact ceiling and interior values pass for once/twice verdicts and omitted A/B."""
    p_once = _write_json(
        tmp_path / "once.json", _valid_report(parker_max=1.9999, needed_twice=False)
    )
    s_once = verify_lamp_report(p_once)
    assert s_once == {
        "width": 3840,
        "height": 2160,
        "parker_needed_twice": False,
        "parker_max_patch_diff": 1.9999,
        "lamp_half_max_patch_diff": 20.0,
        "has_check_a": True,
        "has_check_b": True,
    }

    p_interior = _write_json(
        tmp_path / "interior.json",
        _valid_report(parker_max=3.5, needed_twice=True, at_ceiling=False),
    )
    s_interior = verify_lamp_report(p_interior)
    assert s_interior["parker_needed_twice"] is True
    assert s_interior["has_check_a"] is True
    assert s_interior["has_check_b"] is True

    p_twice = _write_json(
        tmp_path / "twice.json",
        _valid_report(parker_max=2.0, needed_twice=True, include_a=False, include_b=False),
    )
    s_twice = verify_lamp_report(p_twice)
    assert s_twice["parker_needed_twice"] is True
    assert s_twice["has_check_a"] is False
    assert s_twice["has_check_b"] is False

    minimal = _valid_report(parker_max=0.0, needed_twice=False, include_a=False, include_b=False)
    minimal["width"] = 1
    minimal["height"] = 1
    minimal["linear_conservation_mean_abs"] = 0.0
    minimal["linear_conservation_max_abs"] = 0.0
    minimal["linear_conservation_rel_max"] = 0.0
    assert verify_lamp_report(_write_json(tmp_path / "min.json", minimal))["width"] == 1


@pytest.mark.parametrize(
    ("name", "payload", "match"),
    [
        ("bad_digest", _with_top("exr_sha256", "not-hex"), "exr_sha256"),
        ("zero_width", _with_top("width", 0), "width must be positive"),
        ("neg_width", _with_top("width", -2), "width must be positive"),
        ("neg_cons", _with_top("linear_conservation_rel_max", -0.1), ">= 0"),
        ("inf_cons", _with_top("linear_conservation_rel_max", float("inf")), "finite"),
        ("high_cons", _with_top("linear_conservation_rel_max", 0.0051), "exceeds limit 0.005"),
        ("a1_patch", _with_nested("a1", "patch_size", 16), "a1.patch_size must be 20"),
        ("a1_thresh", _with_nested("a1", "threshold", 3.0), "a1.threshold must be 2.0"),
        ("a1_box_len", _with_nested("a1", "parker_box", [0, 0, 1]), "must have 4 ints"),
        ("a1_clips_empty", _with_nested("a1", "per_clip_max_patch_diff", {}), "non-empty"),
        ("a1_clip_neg", _with_nested("a1", "per_clip_max_patch_diff", {"lids": -1.0}), ">= 0"),
        ("a1_lie_twice", _with_nested("a1", "parker_needed_twice", True), "disagrees with"),
        (
            "a1_lie_once",
            _valid_report(parker_max=3.5, needed_twice=False),
            "disagrees with",
        ),
        ("check_c_patch", _with_nested("check_c", "patch_size", 16), "check_c.patch_size"),
        (
            "check_c_low",
            _with_nested("check_c", "lamp_half_max_patch_diff", 19.99),
            "below minimum 20.0",
        ),
        ("check_a_mae", _with_nested("check_a", "mae", 0.2501), "check_a.mae"),
        ("check_a_p999", _with_nested("check_a", "p999", 1.0001), "check_a.p999"),
        ("check_a_max", _with_nested("check_a", "max", 2.0001), "check_a.max"),
        ("check_b_patch", _with_nested("check_b", "patch_size", 20), "check_b.patch_size"),
        ("check_b_mae", _with_nested("check_b", "patch_mae", 1.0001), "check_b.patch_mae"),
        ("check_b_p99", _with_nested("check_b", "patch_p99", 2.5001), "check_b.patch_p99"),
        ("check_b_max", _with_nested("check_b", "patch_max", 6.0001), "check_b.patch_max"),
        ("check_b_bias_len", _with_nested("check_b", "channel_bias", [0.0, 0.0]), "3 values"),
        (
            "check_b_bias_pos",
            _with_nested("check_b", "channel_bias", [0.5001, 0.0, 0.0]),
            r"limit \+/-0\.5",
        ),
        (
            "check_b_bias_neg",
            _with_nested("check_b", "channel_bias", [-0.5001, 0.0, 0.0]),
            r"limit \+/-0\.5",
        ),
        (
            "check_b_bias_nan",
            _with_nested("check_b", "channel_bias", [float("nan"), 0.0, 0.0]),
            r"limit \+/-0\.5",
        ),
    ],
)
def test_verify_lamp_report_refuses_limit_violations(
    tmp_path: Path, name: str, payload: dict[str, object], match: str
) -> None:
    """Every breached limit, mismatched A1 boolean, or malformed field fails closed."""
    path = _write_json(tmp_path / f"{name}.json", payload)
    with pytest.raises(RecordMalformedError, match=match):
        verify_lamp_report(path)


def test_verify_lamp_report_refuses_bad_box_type_and_missing_file(tmp_path: Path) -> None:
    """Non-integer parker_box coordinate and missing report file fail closed."""
    bad_box = _write_json(
        tmp_path / "bad_box.json", _with_nested("a1", "parker_box", [0, 0, "bad", 10])
    )
    with pytest.raises(JSONTypeError, match=r"parker_box\[2\]"):
        verify_lamp_report(bad_box)

    with pytest.raises(AnimationFileMissingError, match="lamp report JSON is missing"):
        verify_lamp_report(tmp_path / "absent.json")

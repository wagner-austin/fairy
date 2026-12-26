"""Tests for ``cat_comb_record`` persistence and key/visibility/limit validation."""

from __future__ import annotations

import json
from pathlib import Path

import cat_comb_record
import cat_fold
import cat_motion
import pytest

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64
COMMIT_1 = "1" * 40


def _step(
    frame_a: int = 0,
    frame_b: int = 1,
    *,
    seen_hairs: int = 2000,
    unseen_hairs: int = 0,
    turned_seen: int = 0,
    turned_unseen: int = 0,
    seen_tris: int = 2,
    flipped_seen: int = 0,
    collapsed_seen: int = 0,
    passed: bool = True,
) -> cat_comb_record.CombStepMetrics:
    total = seen_hairs + unseen_hairs
    return cat_comb_record.CombStepMetrics(
        frame_a=frame_a,
        frame_b=frame_b,
        trunk_count=total,
        seen_trunk_hairs=seen_hairs,
        unseen_trunk_hairs=unseen_hairs,
        turned_seen_count=turned_seen,
        turned_unseen_count=turned_unseen,
        turned_seen_fraction=turned_seen / total if total else 0.0,
        turned_total_fraction=(turned_seen + turned_unseen) / total if total else 0.0,
        max_seen_turn_deg=2.0 if seen_hairs else 0.0,
        p999_seen_turn_deg=2.0 if seen_hairs else 0.0,
        seen_active_triangles=seen_tris,
        unseen_active_triangles=0,
        flipped_triangles_seen=flipped_seen,
        flipped_triangles_unseen=0,
        collapsed_triangles_seen=collapsed_seen,
        collapsed_triangles_unseen=0,
        min_seen_normal_dot=1.0 if seen_tris else 0.0,
        min_seen_area_ratio=1.0 if seen_tris else 0.0,
        passed=passed,
    )


def _neck_fold(
    *,
    limit: float = cat_fold.NECK_MIN_SQUEEZE,
    seen_edges: int = 10,
    seen_pairs: int = 8,
    min_squeeze: float = 0.75,
    turned_seen: int = 0,
    turned_unseen: int = 0,
    min_dot: float = 0.9,
    passed: bool = True,
) -> cat_fold.NeckFoldSummary:
    return cat_fold.NeckFoldSummary(
        min_neck_squeeze_limit=limit,
        min_seen_neck_edges=seen_edges,
        min_seen_neck_pairs=seen_pairs,
        min_seen_neck_squeeze=min_squeeze,
        turned_neck_pairs_seen=turned_seen,
        turned_neck_pairs_unseen=turned_unseen,
        min_seen_neck_pair_dot=min_dot,
        passed=passed,
    )


def test_comb_gate_record_enforces_keys_camera_visibility_floor_and_limits(tmp_path: Path) -> None:
    """Exempt lids, missing files, bad keys/camera, blind or <50% visibility, and tampered limits
    all behave as specified.
    """
    cam_name = cat_motion.room_camera().name
    good_rec = cat_comb_record.build_comb_gate_record(
        "breathe",
        [_step()],
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
        camera_name=cam_name,
        neck_fold=_neck_fold(),
    )
    assert good_rec["passed"] is True

    # Exempt clip returns None without reading disk.
    assert (
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "lids", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )
        is None
    )
    with pytest.raises(RuntimeError, match="missing"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    # Failed comb step refuses.
    bad_rec = cat_comb_record.build_comb_gate_record(
        "breathe",
        [_step(turned_seen=3, passed=False)],
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
        camera_name=cam_name,
    )
    cat_comb_record.write_comb_gate_record(tmp_path, bad_rec)
    with pytest.raises(RuntimeError, match="did not pass comb gate"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    # Zero seen or <50% visibility drop refuses with visibility floor error.
    blind_rec = cat_comb_record.build_comb_gate_record(
        "breathe",
        [_step(seen_hairs=0, unseen_hairs=2000, seen_tris=0, passed=False)],
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
        camera_name=cam_name,
    )
    assert blind_rec["passed"] is False
    cat_comb_record.write_comb_gate_record(tmp_path, blind_rec)
    with pytest.raises(RuntimeError, match="failed camera visibility floor"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    drop_rec = cat_comb_record.build_comb_gate_record(
        "breathe",
        [_step(0, 1, seen_hairs=2000), _step(1, 2, seen_hairs=600, unseen_hairs=1400)],
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
        camera_name=cam_name,
    )
    assert drop_rec["passed"] is False
    cat_comb_record.write_comb_gate_record(tmp_path, drop_rec)
    with pytest.raises(RuntimeError, match="failed camera visibility floor"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    # Matching passing record loads cleanly.
    cat_comb_record.write_comb_gate_record(tmp_path, good_rec)
    loaded = cat_comb_record.require_passing_comb_gate(
        tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
    )
    assert loaded is not None
    assert loaded["passed"] is True
    assert loaded["camera"] == cam_name

    # Key mismatches refuse by exact field name.
    with pytest.raises(RuntimeError, match="mismatch on 'clip'"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "tail", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )
    with pytest.raises(RuntimeError, match="mismatch on 'cat_code_sha256'"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_B, hairs=2000, seed=7
        )
    with pytest.raises(RuntimeError, match="mismatch on 'hairs'"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=5000, seed=7
        )
    with pytest.raises(RuntimeError, match="mismatch on 'seed'"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=9
        )

    gate_file = tmp_path / cat_comb_record.COMB_GATE_FILENAME
    wrong_cam: dict[str, object] = dict(good_rec)
    wrong_cam["camera"] = "copied_camera"
    gate_file.write_text(json.dumps(wrong_cam), encoding="utf-8")
    with pytest.raises(RuntimeError, match="mismatch on 'camera'"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    for field in (
        "angle_deg",
        "threshold",
        "neighbour_reach_m",
        "min_area_ratio_limit",
        "visibility_min_ratio",
        "max_seen_fraction",
        "max_total_fraction",
        "min_seen_normal_dot",
        "min_seen_area_ratio",
    ):
        tampered = dict(good_rec)
        tampered.pop(field)
        gate_file.write_text(json.dumps(tampered), encoding="utf-8")
        with pytest.raises(RuntimeError, match=rf"missing numeric '{field}'"):
            cat_comb_record.require_passing_comb_gate(
                tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
            )
    for field in (
        "first_seen_trunk_hairs",
        "min_seen_trunk_hairs",
        "first_seen_active_triangles",
        "min_seen_active_triangles",
        "flipped_triangles_seen",
        "flipped_triangles_unseen",
        "collapsed_triangles_seen",
        "collapsed_triangles_unseen",
    ):
        tampered = dict(good_rec)
        tampered.pop(field)
        gate_file.write_text(json.dumps(tampered), encoding="utf-8")
        with pytest.raises(RuntimeError, match=rf"missing integer '{field}'"):
            cat_comb_record.require_passing_comb_gate(
                tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
            )
    for field in ("flipped_triangles_seen", "collapsed_triangles_seen"):
        bad_count: dict[str, object] = dict(good_rec)
        bad_count[field] = 1
        gate_file.write_text(json.dumps(bad_count), encoding="utf-8")
        with pytest.raises(RuntimeError, match="did not pass comb gate"):
            cat_comb_record.require_passing_comb_gate(
                tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
            )
    for field, bad_val in (
        ("angle_deg", 9.0),
        ("threshold", 0.5),
        ("min_area_ratio_limit", 0.001),
        ("visibility_min_ratio", 0.1),
    ):
        loosened: dict[str, object] = dict(good_rec)
        loosened[field] = bad_val
        gate_file.write_text(json.dumps(loosened), encoding="utf-8")
        with pytest.raises(RuntimeError, match=rf"mismatch on '{field}'"):
            cat_comb_record.require_passing_comb_gate(
                tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
            )

    # Missing, loosened, or failing neck_fold summary must be refused.
    no_nf = dict(good_rec)
    no_nf.pop("neck_fold")
    gate_file.write_text(json.dumps(no_nf), encoding="utf-8")
    with pytest.raises(RuntimeError, match="missing 'neck_fold'"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    loose_nf = dict(good_rec)
    loose_nf["neck_fold"] = dict(_neck_fold(limit=0.05))
    gate_file.write_text(json.dumps(loose_nf), encoding="utf-8")
    with pytest.raises(RuntimeError, match="mismatch on 'min_neck_squeeze_limit'"):
        cat_comb_record.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    for bad_nf in (
        _neck_fold(min_squeeze=0.10, passed=True),
        _neck_fold(turned_seen=1, passed=True),
        _neck_fold(seen_edges=0, passed=True),
        _neck_fold(seen_pairs=0, passed=True),
        _neck_fold(passed=False),
    ):
        bad_rec_nf = dict(good_rec)
        bad_rec_nf["neck_fold"] = dict(bad_nf)
        gate_file.write_text(json.dumps(bad_rec_nf), encoding="utf-8")
        with pytest.raises(RuntimeError, match="did not pass neck-fold gate"):
            cat_comb_record.require_passing_comb_gate(
                tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
            )

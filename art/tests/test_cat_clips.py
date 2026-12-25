"""Tests for ``cat_comb`` (comb-angle jump gate) and ``cat_clip_state`` (resume/budget/mem)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import cat_clip_state
import cat_comb
import cat_fields
import numpy as np
import pytest
from numpy.typing import NDArray

FloatArr = NDArray[np.float64]
IntArr = NDArray[np.intp]
BoolArr = NDArray[np.bool_]

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64
COMMIT_1 = "1" * 40
COMMIT_2 = "2" * 40


def _flat_sheet(n_hairs: int = 2000) -> tuple[FloatArr, IntArr, IntArr, BoolArr]:
    points = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 1.0, 0.0]],
        dtype=np.float64,
    )
    tris: IntArr = np.array([[0, 1, 2], [1, 3, 2]], dtype=np.intp)
    pick: IntArr = np.zeros(n_hairs, dtype=np.intp)
    pick[n_hairs // 2 :] = 1
    trunk: BoolArr = np.ones(n_hairs, dtype=np.bool_)
    return points, tris, pick, trunk


def test_comb_gate_passes_rigid_rotation_and_small_turn_and_refuses_jump(tmp_path: Path) -> None:
    """Rigid skin rotation gives 0 deg local comb turn; >1/1000 hairs over 5 deg fails."""
    points, tris, pick, trunk = _flat_sheet(2000)
    flow_a = np.tile(np.array([[1.0, 0.0, 0.0]], dtype=np.float64), (len(pick), 1))
    ang_a = cat_comb.local_comb_angles(points, tris, pick, flow_a)

    # Rotate BOTH the skin mesh and the hair flow rigidly by 40 degrees about Z:
    # local comb angle relative to each triangle must stay unchanged (0 deg).
    rad = math.radians(40.0)
    rot = np.array(
        [[math.cos(rad), -math.sin(rad), 0.0], [math.sin(rad), math.cos(rad), 0.0], [0.0, 0.0, 1.0]]
    )
    points_rot = points @ rot.T
    flow_rot = flow_a @ rot.T
    ang_rot = cat_comb.local_comb_angles(points_rot, tris, pick, flow_rot)
    step_rigid = cat_comb.comb_step_metrics(0, 1, ang_a, ang_rot, trunk)
    assert step_rigid["passed"] is True
    assert step_rigid["turned_count"] == 0
    assert step_rigid["max_turn_deg"] < 1e-10

    # Smooth 2 deg turn across all hairs passes; a made-up jump (3 of 2000 hairs = 0.0015 > 0.001
    # turning by 25 deg) fails the gate.
    small = math.radians(2.0)
    flow_small = np.tile(
        np.array([[math.cos(small), math.sin(small), 0.0]], dtype=np.float64), (len(pick), 1)
    )
    ang_small = cat_comb.local_comb_angles(points, tris, pick, flow_small)
    good_rec = cat_comb.evaluate_comb_sequence(
        "breathe",
        [ang_a, ang_small],
        trunk,
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
    )
    assert good_rec["passed"] is True
    assert good_rec["max_fraction"] == 0.0

    flow_jump = flow_a.copy()
    jump_rad = math.radians(25.0)
    flow_jump[:3] = np.array([math.cos(jump_rad), math.sin(jump_rad), 0.0], dtype=np.float64)
    ang_jump = cat_comb.local_comb_angles(points, tris, pick, flow_jump)
    bad_rec = cat_comb.evaluate_comb_sequence(
        "breathe",
        [ang_a, ang_jump],
        trunk,
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
    )
    assert bad_rec["passed"] is False
    assert bad_rec["steps"][0]["turned_count"] == 3
    assert bad_rec["max_fraction"] == pytest.approx(3 / 2000)

    # Gate file key enforcement: lids is exempt; missing/failed/key-mismatched gate refuses.
    assert (
        cat_comb.require_passing_comb_gate(
            tmp_path, "lids", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )
        is None
    )
    with pytest.raises(RuntimeError, match="missing"):
        cat_comb.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    cat_comb.write_comb_gate_record(tmp_path, bad_rec)
    with pytest.raises(RuntimeError, match="did not pass comb gate"):
        cat_comb.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )

    cat_comb.write_comb_gate_record(tmp_path, good_rec)
    loaded = cat_comb.require_passing_comb_gate(
        tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
    )
    assert loaded is not None
    assert loaded["passed"] is True

    with pytest.raises(RuntimeError, match="mismatch on 'clip'"):
        cat_comb.require_passing_comb_gate(
            tmp_path, "tail", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )
    with pytest.raises(RuntimeError, match="mismatch on 'cat_code_sha256'"):
        cat_comb.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_B, hairs=2000, seed=7
        )
    with pytest.raises(RuntimeError, match="mismatch on 'hairs'"):
        cat_comb.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=5000, seed=7
        )
    with pytest.raises(RuntimeError, match="mismatch on 'seed'"):
        cat_comb.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=9
        )

    # Missing required numeric fields (no silent defaults) or loosened limits refuse by field name.
    for field in ("angle_deg", "threshold", "max_fraction"):
        tampered = dict(good_rec)
        tampered.pop(field)
        (tmp_path / cat_comb.COMB_GATE_FILENAME).write_text(json.dumps(tampered), encoding="utf-8")
        with pytest.raises(RuntimeError, match=rf"missing numeric '{field}'"):
            cat_comb.require_passing_comb_gate(
                tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
            )
    loosened = {**good_rec, "threshold": 0.5}
    (tmp_path / cat_comb.COMB_GATE_FILENAME).write_text(json.dumps(loosened), encoding="utf-8")
    with pytest.raises(RuntimeError, match="mismatch on 'threshold'"):
        cat_comb.require_passing_comb_gate(
            tmp_path, "breathe", cat_code_sha256=DIGEST_A, hairs=2000, seed=7
        )


def _sample_key(frame: int = 0) -> dict[str, object]:
    return {
        "clip": "breathe",
        "frame": frame,
        "cat_code_sha256": DIGEST_A,
        "samples": 64,
        "crop": [2360, 980, 2940, 1380],
        "seed": 7,
        "hairs": 2_600_000,
        "width": 3840,
        "height": 2160,
        "sculpt_sha256": "c" * 64,
        "tones_sha256": "d" * 64,
        "sources_sha256": "e" * 64,
    }


def test_resume_inspect_frame_skips_matching_allows_commit_change_and_refuses_mismatch(
    tmp_path: Path,
) -> None:
    """Matching frames skip even across a commit change; any key or hash mismatch refuses."""
    key = _sample_key(0)
    png_tmp, exr_tmp, json_tmp = cat_clip_state.frame_tmp_paths(tmp_path, 0)
    png_tmp.write_bytes(b"half-written-png")
    exr_tmp.write_bytes(b"half-written-exr")
    json_tmp.write_text("partial", encoding="utf-8")

    # Missing frame JSON -> stray tmp files from a SIGKILL do not mark the frame finished.
    assert cat_clip_state.inspect_frame(tmp_path, 0, key) is False
    # Atomic writes replace any stray tmp files cleanly when the frame finishes.
    png_path, exr_path, json_path = cat_clip_state.frame_paths(tmp_path, 0)
    png_tmp.write_bytes(b"fake-png-bytes")
    png_tmp.replace(png_path)
    exr_tmp.write_bytes(b"fake-exr-bytes")
    exr_tmp.replace(exr_path)
    record: dict[str, object] = {
        **key,
        "commit": COMMIT_1,
        "seconds": 68.5,
        "peak_memory_bytes": 12_000_000_000,
        "swap_bytes": 0,
        "png_sha256": cat_clip_state.file_sha256(png_path),
        "exr_sha256": cat_clip_state.file_sha256(exr_path),
    }
    cat_clip_state.atomic_write_text(json_path, json.dumps(record, indent=2) + "\n")
    assert not png_tmp.exists()
    assert not exr_tmp.exists()
    assert cat_clip_state.inspect_frame(tmp_path, 0, key) is True
    assert "commit" not in cat_clip_state.FRAME_KEY_FIELDS

    # Every single key field mismatch refuses by field name rather than overwriting.
    for field, wrong in (
        ("samples", 192),
        ("hairs", 100_000),
        ("seed", 9),
        ("width", 1920),
        ("height", 1080),
        ("crop", [0, 0, 100, 100]),
        ("cat_code_sha256", DIGEST_B),
        ("sculpt_sha256", DIGEST_B),
        ("tones_sha256", DIGEST_B),
        ("sources_sha256", DIGEST_B),
    ):
        altered = {**key, field: wrong}
        with pytest.raises(RuntimeError, match=rf"mismatch on '{field}'"):
            cat_clip_state.inspect_frame(tmp_path, 0, altered)

    # Corrupt PNG or missing EXR refuses by digest field name.
    png_path.write_bytes(b"tampered")
    with pytest.raises(RuntimeError, match="mismatch on 'png_sha256'"):
        cat_clip_state.inspect_frame(tmp_path, 0, key)
    png_path.write_bytes(b"fake-png-bytes")
    exr_path.unlink()
    with pytest.raises(RuntimeError, match=r"frame_000_groups\.exr is missing"):
        cat_clip_state.inspect_frame(tmp_path, 0, key)

    # Restore frame 0 and confirm plan_clip_frames keeps frames outside [start, end) in completed.
    exr_path.write_bytes(b"fake-exr-bytes")
    base_key = {k: v for k, v in key.items() if k != "frame"}
    completed, pending = cat_clip_state.plan_clip_frames(
        tmp_path, 16, 8, 16, base_key, max_frames=4
    )
    assert completed == [0]
    assert pending == [8, 9, 10, 11]


def test_budget_stop_and_proc_memory_reader(tmp_path: Path) -> None:
    """Budget stops when longest frame will not fit; proc memory reads VmHWM and VmSwap."""
    assert cat_clip_state.should_stop_for_budget(100.0, 50.0, None) is False
    assert cat_clip_state.should_stop_for_budget(100.0, 50.0, 200.0) is False
    assert cat_clip_state.should_stop_for_budget(160.0, 50.0, 200.0) is True
    with pytest.raises(ValueError, match="max_seconds must be positive"):
        cat_clip_state.should_stop_for_budget(10.0, 5.0, 0.0)

    status = tmp_path / "status"
    status.write_text(
        "Name:\tblender\nVmHWM:\t  123456 kB\nVmSwap:\t     512 kB\n", encoding="utf-8"
    )
    assert cat_clip_state.read_proc_memory_bytes(status) == (123456 * 1024, 512 * 1024)

    live_peak, live_swap = cat_clip_state.read_proc_memory_bytes()
    assert live_peak > 0
    assert live_swap >= 0

    bad_status = tmp_path / "bad"
    bad_status.write_text("VmHWM:\tabc kB\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="malformed VmHWM"):
        cat_clip_state.read_proc_memory_bytes(bad_status)
    empty_status = tmp_path / "empty"
    empty_status.write_text("Name:\tblender\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="missing VmHWM or VmSwap"):
        cat_clip_state.read_proc_memory_bytes(empty_status)

    # Confirm cat_fields.unit stays consistent with comb angle normalization.
    vec = cat_fields.unit(np.array([[3.0, 4.0, 0.0]], dtype=np.float64))
    assert np.allclose(vec, [[0.6, 0.8, 0.0]])

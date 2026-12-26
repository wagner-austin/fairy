"""Tests for ``cat_comb`` (comb-angle jump gate) and ``cat_clip_state`` (resume/budget/mem)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import cat_clip_state
import cat_comb
import cat_comb_record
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


def _flat_sheet(
    n_hairs: int = 2000,
) -> tuple[FloatArr, FloatArr, IntArr, IntArr, FloatArr, BoolArr]:
    points = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.004, 0.0, 0.0],
            [0.0, 0.004, 0.0],
            [0.004, 0.004, 0.0],
        ],
        dtype=np.float64,
    )
    normals = np.tile(np.array([[0.0, 0.0, 1.0]], dtype=np.float64), (len(points), 1))
    tris: IntArr = np.array([[0, 1, 2], [1, 3, 2]], dtype=np.intp)
    pick: IntArr = np.zeros(n_hairs, dtype=np.intp)
    pick[n_hairs // 2 :] = 1
    bary = np.tile(np.array([[1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0]], dtype=np.float64), (n_hairs, 1))
    trunk: BoolArr = np.ones(n_hairs, dtype=np.bool_)
    return points, normals, tris, pick, bary, trunk


def test_comb_gate_passes_rigid_rotation_and_small_turn_and_refuses_jump() -> None:
    """Rigid rotation gives 0 deg turn; >1/1000 seen hairs over 5 deg, flips, collapses, or blind
    cameras fail while unseen occluded defects are still recorded separately.
    """
    from dataclasses import replace

    import cat_motion

    points, normals, tris, pick, bary, trunk = _flat_sheet(2000)
    active_tris = np.unique(pick)
    trunk_pick = pick[trunk]
    cam = cat_motion.room_camera()
    flow_a = np.tile(np.array([[1.0, 0.0, 0.0]], dtype=np.float64), (len(pick), 1))
    frame_a = cat_comb.make_comb_frame(points, normals, tris, pick, bary, flow_a, trunk, camera=cam)
    ref_areas = frame_a.tri_areas

    # Rotate BOTH the skin mesh and the hair flow rigidly by 40 degrees about Z:
    # 3D hair turn relative to its 10 mm neighbourhood skin turn must stay 0 deg.
    rad = math.radians(40.0)
    rot = np.array(
        [[math.cos(rad), -math.sin(rad), 0.0], [math.sin(rad), math.cos(rad), 0.0], [0.0, 0.0, 1.0]]
    )
    frame_rot = cat_comb.make_comb_frame(
        points @ rot.T, normals @ rot.T, tris, pick, bary, flow_a @ rot.T, trunk, camera=cam
    )
    step_rigid = cat_comb.comb_step_metrics(
        0, 1, frame_a, frame_rot, ref_areas, trunk_pick, active_tris
    )
    assert step_rigid["passed"] is True
    assert step_rigid["seen_trunk_hairs"] == 2000
    assert step_rigid["unseen_trunk_hairs"] == 0
    assert step_rigid["turned_seen_count"] == 0
    assert step_rigid["flipped_triangles_seen"] == 0
    assert step_rigid["collapsed_triangles_seen"] == 0
    assert step_rigid["max_seen_turn_deg"] < 1e-6

    # Smooth 2 deg turn across all hairs passes; a jump (3 of 2000 hairs = 0.0015 > 0.001
    # turning by 25 deg against the surrounding skin) fails the gate.
    small = math.radians(2.0)
    flow_small = np.tile(
        np.array([[math.cos(small), math.sin(small), 0.0]], dtype=np.float64), (len(pick), 1)
    )
    frame_small = cat_comb.make_comb_frame(
        points, normals, tris, pick, bary, flow_small, trunk, camera=cam
    )
    good_rec = cat_comb.evaluate_comb_sequence(
        "breathe",
        [frame_a, frame_small],
        ref_areas,
        trunk_pick,
        active_tris,
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
        camera_name=cam.name,
    )
    assert good_rec["passed"] is True
    assert good_rec["camera"] == "cat_motion.room_camera"
    assert good_rec["max_seen_fraction"] == 0.0
    assert good_rec["first_seen_trunk_hairs"] == 2000
    assert good_rec["first_seen_active_triangles"] == 2
    assert good_rec["flipped_triangles_seen"] == 0
    assert good_rec["collapsed_triangles_seen"] == 0

    flow_jump = flow_a.copy()
    jump_rad = math.radians(25.0)
    flow_jump[:3] = np.array([math.cos(jump_rad), math.sin(jump_rad), 0.0], dtype=np.float64)
    frame_jump = cat_comb.make_comb_frame(
        points, normals, tris, pick, bary, flow_jump, trunk, camera=cam
    )
    bad_rec = cat_comb.evaluate_comb_sequence(
        "breathe",
        [frame_a, frame_jump],
        ref_areas,
        trunk_pick,
        active_tris,
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
        camera_name=cam.name,
    )
    assert bad_rec["passed"] is False
    assert bad_rec["steps"][0]["turned_seen_count"] == 3
    assert bad_rec["steps"][0]["turned_unseen_count"] == 0
    assert bad_rec["max_seen_fraction"] == pytest.approx(3 / 2000)

    # Condition 2: a camera turned away sees zero hairs and zero triangles and MUST fail.
    away_cam = replace(cam, look=(0.0, -5.0, 1.10))
    away_a = cat_comb.make_comb_frame(
        points, normals, tris, pick, bary, flow_a, trunk, camera=away_cam
    )
    away_b = cat_comb.make_comb_frame(
        points, normals, tris, pick, bary, flow_small, trunk, camera=away_cam
    )
    away_rec = cat_comb.evaluate_comb_sequence(
        "breathe",
        [away_a, away_b],
        ref_areas,
        trunk_pick,
        active_tris,
        cat_code_sha256=DIGEST_A,
        hairs=2000,
        seed=7,
        commit=COMMIT_1,
        camera_name=cam.name,
    )
    assert away_rec["passed"] is False
    assert away_rec["first_seen_trunk_hairs"] == 0
    assert away_rec["first_seen_active_triangles"] == 0

    # Condition 2: losing >50% of first-step seen hairs on a later step also fails the gate.
    # Build a 10-triangle strip, hide 7 triangles on step 1->2 behind an opaque front blocker.
    grid_pts: list[list[float]] = []
    grid_tris: list[list[int]] = []
    for idx in range(10):
        x0 = idx * 0.002
        base = len(grid_pts)
        grid_pts.extend([[x0, 0.0, 0.0], [x0 + 0.0018, 0.0, 0.0], [x0, 0.0018, 0.0]])
        grid_tris.append([base, base + 1, base + 2])
    g_pts_a = np.array(grid_pts, dtype=np.float64)
    g_nrm = np.tile(np.array([[0.0, 0.0, 1.0]], dtype=np.float64), (len(g_pts_a), 1))
    g_tris = np.array(grid_tris, dtype=np.intp)
    g_pick = np.repeat(np.arange(len(g_tris), dtype=np.intp), 10)
    g_bary = np.tile(
        np.array([[1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0]], dtype=np.float64), (len(g_pick), 1)
    )
    g_trunk = np.ones(len(g_pick), dtype=np.bool_)
    g_flow_a = np.tile(np.array([[1.0, 0.0, 0.0]], dtype=np.float64), (len(g_pick), 1))
    g_local = cat_fields.encode_triangle_flow(g_pts_a, g_tris, g_pick, g_flow_a)

    # Broken-invariant check: twisting one seen triangle by 25 deg while nearby triangles stay
    # still is caught even when hair flow is rigidly transported by each hair's own triangle.
    g_pts_b = g_pts_a.copy()
    t5 = g_pts_b[15:18]
    c5 = t5.mean(axis=0, keepdims=True)
    tw = math.radians(25.0)
    r_tw = np.array(
        [[math.cos(tw), -math.sin(tw), 0.0], [math.sin(tw), math.cos(tw), 0.0], [0.0, 0.0, 1.0]]
    )
    g_pts_b[15:18] = (t5 - c5) @ r_tw.T + c5
    g_flow_b = cat_fields.transport_triangle_flow(g_pts_b, g_tris, g_pick, g_local)
    gf_a = cat_comb.make_comb_frame(
        g_pts_a, g_nrm, g_tris, g_pick, g_bary, g_flow_a, g_trunk, camera=cam
    )
    gf_b = cat_comb.make_comb_frame(
        g_pts_b, g_nrm, g_tris, g_pick, g_bary, g_flow_b, g_trunk, camera=cam
    )
    step_twist = cat_comb.comb_step_metrics(
        0, 1, gf_a, gf_b, gf_a.tri_areas, g_pick, np.unique(g_pick)
    )
    assert step_twist["passed"] is False
    assert step_twist["turned_seen_count"] == 10

    # Build a ray-aligned solid 2-triangle blocker right in front of [x_lo, x_hi].
    def _blocker_sheet(x_lo: float, x_hi: float) -> tuple[FloatArr, IntArr]:
        box = np.array(
            [
                [x_lo, -0.002, -0.004],
                [x_hi, -0.002, -0.004],
                [x_lo, 0.004, 0.004],
                [x_hi, 0.004, 0.004],
            ],
            dtype=np.float64,
        )
        eye_local = np.array(cam.eye, dtype=np.float64) - np.array(cam.seat, dtype=np.float64)
        ray = eye_local - box
        ray_u = ray / np.linalg.norm(ray, axis=1, keepdims=True)
        return box + ray_u * 0.03, np.array([[0, 1, 2], [1, 3, 2]], dtype=np.intp)

    # Occluding only triangle 5 (x=0.010..0.0118) while triangles 0..4 and 6..9 stay visible
    # moves its 10 twisted hairs into turned_unseen_count while recording both counts.
    tri5_blocker = _blocker_sheet(0.0098, 0.0120)
    short_len = np.full(len(g_pick), 0.0005, dtype=np.float64)
    gf_a_occ = cat_comb.make_comb_frame(
        g_pts_a,
        g_nrm,
        g_tris,
        g_pick,
        g_bary,
        g_flow_a,
        g_trunk,
        camera=cam,
        hair_lengths=short_len,
        occluders=(tri5_blocker,),
    )
    gf_b_occ = cat_comb.make_comb_frame(
        g_pts_b,
        g_nrm,
        g_tris,
        g_pick,
        g_bary,
        g_flow_b,
        g_trunk,
        camera=cam,
        hair_lengths=short_len,
        occluders=(tri5_blocker,),
    )
    step_occ = cat_comb.comb_step_metrics(
        0, 1, gf_a_occ, gf_b_occ, gf_a_occ.tri_areas, g_pick, np.unique(g_pick)
    )
    assert step_occ["turned_unseen_count"] == 10
    assert step_occ["turned_seen_count"] == 0
    assert step_occ["seen_trunk_hairs"] >= 50
    assert step_occ["passed"] is True

    big_blocker = _blocker_sheet(-0.002, 0.014)  # hides 7 of 10 triangles -> < 50% visibility!
    gf_drop = cat_comb.make_comb_frame(
        g_pts_a,
        g_nrm,
        g_tris,
        g_pick,
        g_bary,
        g_flow_a,
        g_trunk,
        camera=cam,
        hair_lengths=short_len,
        occluders=(big_blocker,),
    )
    drop_rec = cat_comb.evaluate_comb_sequence(
        "breathe",
        [gf_a, gf_drop, gf_drop],
        gf_a.tri_areas,
        g_pick,
        np.unique(g_pick),
        cat_code_sha256=DIGEST_A,
        hairs=len(g_pick),
        seed=7,
        commit=COMMIT_1,
        camera_name=cam.name,
    )
    assert drop_rec["first_seen_trunk_hairs"] == len(g_pick)
    assert drop_rec["min_seen_trunk_hairs"] < 0.5 * drop_rec["first_seen_trunk_hairs"]
    assert drop_rec["passed"] is False

    # Triangle turnover (flipped normal) and area collapse (<5% of reference area) each fail.
    pts_flip = points.copy()
    pts_flip[2] = np.array([0.0, -0.004, 0.0], dtype=np.float64)
    frame_flip = cat_comb.make_comb_frame(
        pts_flip, normals, tris, pick, bary, flow_a, trunk, camera=cam
    )
    step_flip = cat_comb.comb_step_metrics(
        0, 1, frame_a, frame_flip, ref_areas, trunk_pick, active_tris
    )
    assert step_flip["passed"] is False
    assert step_flip["flipped_triangles_seen"] >= 1
    assert step_flip["min_seen_normal_dot"] <= 0.0

    pts_collapse = points.copy()
    pts_collapse[2] = np.array([0.0, 0.00005, 0.0], dtype=np.float64)
    frame_collapse = cat_comb.make_comb_frame(
        pts_collapse, normals, tris, pick, bary, flow_a, trunk, camera=cam
    )
    step_collapse = cat_comb.comb_step_metrics(
        0, 1, frame_a, frame_collapse, ref_areas, trunk_pick, active_tris
    )
    assert step_collapse["passed"] is False
    assert step_collapse["collapsed_triangles_seen"] >= 1
    assert step_collapse["min_seen_area_ratio"] < cat_comb_record.TRIANGLE_MIN_AREA_RATIO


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


def _build_exr_part(channels: tuple[str, ...], *, include_channels: bool = True) -> bytes:
    """Build one OpenEXR 2.0 header part declaring ``channels``."""
    out = bytearray()
    out.extend(b"compression\x00compression\x00" + (1).to_bytes(4, "little") + b"\x03")
    if include_channels:
        chlist = bytearray()
        for name in channels:
            chlist.extend(name.encode("ascii") + b"\x00")
            chlist.extend((1).to_bytes(4, "little") + b"\x00\x00\x00\x00")
            chlist.extend((1).to_bytes(4, "little") + (1).to_bytes(4, "little"))
        chlist.append(0)
        out.extend(b"channels\x00chlist\x00" + len(chlist).to_bytes(4, "little") + chlist)
    out.append(0)
    return bytes(out)


def _build_exr_header(channels: tuple[str, ...], *, include_channels: bool = True) -> bytes:
    """Build a minimal valid single-part OpenEXR 2.0 header declaring ``channels``."""
    return (
        b"\x76\x2f\x31\x01"
        + (2).to_bytes(4, "little")
        + _build_exr_part(channels, include_channels=include_channels)
    )


def _build_multipart_exr_header(parts: tuple[tuple[str, ...], ...]) -> bytes:
    """Build a minimal valid OpenEXR 2.0 multipart header matching Blender 5.0.1 output."""
    out = bytearray(b"\x76\x2f\x31\x01")
    out.extend((0x00001402).to_bytes(4, "little"))
    for part_channels in parts:
        out.extend(_build_exr_part(part_channels))
    out.append(0)
    return bytes(out)


def test_require_exr_lightgroups_verifies_passes_and_preserves_prior_frames(tmp_path: Path) -> None:
    """EXR lightgroup guard accepts multipart & single-part passes and refuses missing groups."""
    groups = ("sun", "sky", "lamp")
    full_channels = (
        "ViewLayer.Combined.A",
        "ViewLayer.Combined.B",
        "ViewLayer.Combined.G",
        "ViewLayer.Combined.R",
        "ViewLayer.Combined_lamp.B",
        "ViewLayer.Combined_lamp.G",
        "ViewLayer.Combined_lamp.R",
        "ViewLayer.Combined_sky.B",
        "ViewLayer.Combined_sky.G",
        "ViewLayer.Combined_sky.R",
        "ViewLayer.Combined_sun.B",
        "ViewLayer.Combined_sun.G",
        "ViewLayer.Combined_sun.R",
    )
    # Blender 5.0.1 writes one OpenEXR 2.0 part per light group (ver=0x1402, multipart=True).
    multipart_exr = tmp_path / "multipart.exr"
    multipart_exr.write_bytes(
        _build_multipart_exr_header(
            (
                (
                    "ViewLayer.Combined.A",
                    "ViewLayer.Combined.B",
                    "ViewLayer.Combined.G",
                    "ViewLayer.Combined.R",
                ),
                (
                    "ViewLayer.Combined_sun.B",
                    "ViewLayer.Combined_sun.G",
                    "ViewLayer.Combined_sun.R",
                ),
                (
                    "ViewLayer.Combined_sky.B",
                    "ViewLayer.Combined_sky.G",
                    "ViewLayer.Combined_sky.R",
                ),
                (
                    "ViewLayer.Combined_lamp.B",
                    "ViewLayer.Combined_lamp.G",
                    "ViewLayer.Combined_lamp.R",
                ),
            )
        )
    )
    assert cat_clip_state.require_exr_lightgroups(multipart_exr, groups) == full_channels

    good_exr = tmp_path / "good.exr"
    good_exr.write_bytes(_build_exr_header(full_channels))
    assert cat_clip_state.require_exr_lightgroups(good_exr, groups) == full_channels

    # Truncated multipart header (missing trailing null byte) fails closed.
    trunc_multi = tmp_path / "trunc_multi.exr"
    trunc_multi.write_bytes(multipart_exr.read_bytes()[:-1])
    with pytest.raises(RuntimeError, match="unterminated multipart OpenEXR header"):
        cat_clip_state.exr_channel_names(trunc_multi)

    # Bare pass names without a ViewLayer prefix are also accepted.
    bare_exr = tmp_path / "bare.exr"
    bare_channels = tuple(name.removeprefix("ViewLayer.") for name in full_channels)
    bare_exr.write_bytes(_build_exr_header(bare_channels))
    assert cat_clip_state.require_exr_lightgroups(bare_exr, groups) == tuple(sorted(bare_channels))

    # Broken-invariant check: a 4-channel Combined-only EXR (what save_render wrote) is refused.
    flat_exr = tmp_path / "flat.exr"
    flat_exr.write_bytes(
        _build_exr_header(
            (
                "ViewLayer.Combined.A",
                "ViewLayer.Combined.B",
                "ViewLayer.Combined.G",
                "ViewLayer.Combined.R",
            )
        )
    )
    with pytest.raises(RuntimeError, match="Combined_sun, Combined_sky, Combined_lamp"):
        cat_clip_state.require_exr_lightgroups(flat_exr, groups)

    # Missing a single channel of one light group is refused by pass name.
    partial_exr = tmp_path / "partial.exr"
    partial_exr.write_bytes(
        _build_exr_header(tuple(ch for ch in full_channels if ch != "ViewLayer.Combined_lamp.B"))
    )
    with pytest.raises(RuntimeError, match="Combined_lamp"):
        cat_clip_state.require_exr_lightgroups(partial_exr, groups)

    # Malformed/missing EXR inputs fail closed with clear RuntimeError messages.
    with pytest.raises(RuntimeError, match="missing"):
        cat_clip_state.exr_channel_names(tmp_path / "absent.exr")
    bad_magic = tmp_path / "bad_magic.exr"
    bad_magic.write_bytes(b"NOT_EXR_HEADER")
    with pytest.raises(RuntimeError, match="invalid OpenEXR magic"):
        cat_clip_state.exr_channel_names(bad_magic)
    no_ch = tmp_path / "no_channels.exr"
    no_ch.write_bytes(_build_exr_header((), include_channels=False))
    with pytest.raises(RuntimeError, match="missing required 'channels'"):
        cat_clip_state.exr_channel_names(no_ch)
    empty_ch = tmp_path / "empty_ch.exr"
    empty_ch.write_bytes(_build_exr_header(()))
    with pytest.raises(RuntimeError, match="channels attribute is empty"):
        cat_clip_state.exr_channel_names(empty_ch)
    trunc_ch = tmp_path / "trunc_ch.exr"
    trunc_ch.write_bytes(
        b"\x76\x2f\x31\x01"
        + (2).to_bytes(4, "little")
        + b"channels\x00chlist\x00"
        + (8).to_bytes(4, "little")
        + b"A\x00123456"
    )
    with pytest.raises(RuntimeError, match="truncated OpenEXR channel descriptor"):
        cat_clip_state.exr_channel_names(trunc_ch)
    trunc_size = tmp_path / "trunc_size.exr"
    trunc_size.write_bytes(b"\x76\x2f\x31\x01" + (2).to_bytes(4, "little") + b"a\x00t\x00\x01")
    with pytest.raises(RuntimeError, match="truncated OpenEXR attribute size"):
        cat_clip_state.exr_channel_names(trunc_size)
    trunc_payload = tmp_path / "trunc_payload.exr"
    trunc_payload.write_bytes(
        b"\x76\x2f\x31\x01" + (2).to_bytes(4, "little") + b"a\x00t\x00" + (10).to_bytes(4, "little")
    )
    with pytest.raises(RuntimeError, match="truncated OpenEXR attribute payload"):
        cat_clip_state.exr_channel_names(trunc_payload)
    trunc_str = tmp_path / "trunc_str.exr"
    trunc_str.write_bytes(b"\x76\x2f\x31\x01" + (2).to_bytes(4, "little") + b"unterminated")
    with pytest.raises(RuntimeError, match="truncated OpenEXR header string"):
        cat_clip_state.exr_channel_names(trunc_str)
    unterminated = tmp_path / "unterminated.exr"
    unterminated.write_bytes(
        b"\x76\x2f\x31\x01"
        + (2).to_bytes(4, "little")
        + b"compression\x00compression\x00"
        + (1).to_bytes(4, "little")
        + b"\x03"
    )
    with pytest.raises(RuntimeError, match="unterminated OpenEXR header"):
        cat_clip_state.exr_channel_names(unterminated)

    # Prior completed frame stays intact when a later frame fails EXR verification and resumes.
    clip_dir = tmp_path / "clip"
    clip_dir.mkdir()
    key0 = _sample_key(0)
    png0, exr0, json0 = cat_clip_state.frame_paths(clip_dir, 0)
    png0.write_bytes(b"frame0-png")
    exr0.write_bytes(_build_exr_header(full_channels))
    cat_clip_state.atomic_write_text(
        json0,
        json.dumps(
            {
                **key0,
                "commit": COMMIT_1,
                "seconds": 10.0,
                "peak_memory_bytes": 100,
                "swap_bytes": 0,
                "png_sha256": cat_clip_state.file_sha256(png0),
                "exr_sha256": cat_clip_state.file_sha256(exr0),
            }
        ),
    )
    _, exr1_tmp, _ = cat_clip_state.frame_tmp_paths(clip_dir, 1)
    flat_rgb = ("ViewLayer.Combined.R", "ViewLayer.Combined.G", "ViewLayer.Combined.B")
    exr1_tmp.write_bytes(_build_exr_header(flat_rgb))
    with pytest.raises(RuntimeError, match="Combined_sun"):
        cat_clip_state.require_exr_lightgroups(exr1_tmp, groups)
    base_key = {k: v for k, v in key0.items() if k != "frame"}
    completed, pending = cat_clip_state.plan_clip_frames(clip_dir, 4, 0, 4, base_key)
    assert completed == [0]
    assert pending == [1, 2, 3]
    assert exr1_tmp.is_file()


def test_parallel_posed_vertices_matches_serial_bit_for_bit() -> None:
    """Parallel worker pose evaluation matches serial ``pose_skin_vertices`` bit-for-bit on two
    lying poses and validates worker-count bounds.
    """
    import cat_comb_worker
    import cat_motion
    import cat_pose
    import cat_sculpt

    assert cat_comb_worker.resolve_comb_workers(1, cpu_count=16) == 1
    assert (
        cat_comb_worker.resolve_comb_workers(80, cpu_count=16) == cat_comb_worker.COMB_MAX_WORKERS
    )
    assert cat_comb_worker.resolve_comb_workers(80, cpu_count=4) == 2
    assert cat_comb_worker.resolve_comb_workers(80, cpu_count=16, max_workers=2) == 2
    with pytest.raises(ValueError, match="pose_count"):
        cat_comb_worker.resolve_comb_workers(0)
    with pytest.raises(ValueError, match="max_workers"):
        cat_comb_worker.resolve_comb_workers(2, max_workers=0)
    with pytest.raises(ValueError, match="expected <work_dir>"):
        cat_comb_worker.main(["only-one"])

    stand = np.array(
        [
            [-0.01, -0.14, 0.20],
            [0.01, -0.14, 0.20],
            [-0.01, -0.17, 0.233],
            [0.01, -0.17, 0.233],
            [0.0, 0.10, 0.24],
            [0.0, -0.2415, 0.3119],
            [0.0, 0.16, 0.22],
        ],
        dtype=np.float64,
    )
    skull = cat_sculpt.to_head(stand)
    flow = np.tile(np.array([[0.0, 1.0, 0.0]], dtype=np.float64), (len(stand), 1))
    head = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0], dtype=np.float64)
    tail = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0], dtype=np.float64)
    edges: IntArr = np.array(
        [[0, 1], [2, 3], [0, 2], [1, 3], [0, 4], [2, 5], [4, 6]],
        dtype=np.intp,
    )
    eye_frames = [
        (
            np.eye(3, dtype=np.float64),
            np.array([side * 0.02, -0.04, 0.04], dtype=np.float64),
            0.011,
        )
        for side in (-1.0, 1.0)
    ]
    poses = [cat_pose.POSES["curled"], cat_motion.clip_by_name("head-down")[-1]]
    with pytest.raises(ValueError, match="non-empty"):
        cat_comb_worker.compute_posed_vertices(
            [], stand, skull, flow, head, tail, edges, eye_frames
        )

    serial = cat_comb_worker.compute_posed_vertices(
        poses, stand, skull, flow, head, tail, edges, eye_frames, max_workers=1
    )
    parallel = cat_comb_worker.compute_posed_vertices(
        poses, stand, skull, flow, head, tail, edges, eye_frames, max_workers=2
    )
    assert len(serial) == len(parallel) == 2
    for s_arr, p_arr in zip(serial, parallel, strict=True):
        assert s_arr.dtype == np.float32
        assert p_arr.dtype == np.float32
        assert np.array_equal(s_arr, p_arr)


def test_parallel_posed_vertices_survives_unimportable_main_with_large_arrays(
    tmp_path: Path,
) -> None:
    """Parallel pose evaluation succeeds with >6 MB arrays even when ``__main__`` raises at import
    (like ``cat_clips.py`` importing ``bpy`` outside Blender) and matches serial bit-for-bit.
    """
    import os
    import subprocess
    import sys

    blender_dir = Path(__file__).resolve().parents[1] / "blender"
    driver = tmp_path / "unimportable_main.py"
    driver.write_text(
        "import os, sys\n"
        "if os.environ.get('ALLOW_MAIN_ONCE') != '1':\n"
        "    raise ModuleNotFoundError(\"No module named '_bpy'\")\n"
        "if __name__ == '__main__':\n"
        "    del os.environ['ALLOW_MAIN_ONCE']\n"
        f"    sys.path.insert(0, {str(blender_dir)!r})\n"
        "    import numpy as np\n"
        "    import cat_comb_worker, cat_motion, cat_pose, cat_sculpt\n"
        "    n = 50000\n"
        "    stand = np.zeros((n, 3), dtype=np.float64)\n"
        "    stand[:, 0] = np.linspace(-0.04, 0.04, n)\n"
        "    stand[:, 1] = np.linspace(-0.24, 0.16, n)\n"
        "    stand[:, 2] = np.linspace(0.18, 0.32, n)\n"
        "    skull = cat_sculpt.to_head(stand)\n"
        "    flow = np.tile(np.array([[0.0, 1.0, 0.0]], dtype=np.float64), (n, 1))\n"
        "    head = cat_sculpt.head_share(stand)\n"
        "    tail = np.zeros(n, dtype=np.float64)\n"
        "    edges = np.column_stack(\n"
        "        [np.arange(n - 1, dtype=np.intp), np.arange(1, n, dtype=np.intp)]\n"
        "    )\n"
        "    eye_frames = [\n"
        "        (np.eye(3, dtype=np.float64), np.array([s * 0.02, -0.04, 0.04]), 0.011)\n"
        "        for s in (-1.0, 1.0)\n"
        "    ]\n"
        "    poses = [cat_pose.POSES['curled'], cat_motion.clip_by_name('head-down')[-1]]\n"
        "    ser = cat_comb_worker.compute_posed_vertices(\n"
        "        poses, stand, skull, flow, head, tail, edges, eye_frames, max_workers=1\n"
        "    )\n"
        "    par = cat_comb_worker.compute_posed_vertices(\n"
        "        poses, stand, skull, flow, head, tail, edges, eye_frames, max_workers=2\n"
        "    )\n"
        "    assert len(ser) == len(par) == 2\n"
        "    for a, b in zip(ser, par, strict=True):\n"
        "        assert np.array_equal(a, b)\n"
        "    print('BIT_FOR_BIT_OK')\n",
        encoding="utf-8",
    )
    env = dict(os.environ, ALLOW_MAIN_ONCE="1")
    proc = subprocess.run(
        [sys.executable, str(driver)],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, f"rc={proc.returncode} stderr={proc.stderr}"
    assert "BIT_FOR_BIT_OK" in proc.stdout


def test_parallel_posed_vertices_fails_fast_when_worker_dies_at_start(tmp_path: Path) -> None:
    """A worker dying immediately terminates siblings and raises a named error within seconds."""
    import time

    import cat_comb_worker
    import cat_motion
    import cat_pose
    import cat_sculpt

    crash_script = tmp_path / "crash_worker.py"
    crash_script.write_text(
        "import sys, time\n"
        "if sys.argv[2] == '0':\n"
        "    sys.stderr.write('worker-zero-died-at-start\\n')\n"
        "    sys.exit(17)\n"
        "time.sleep(30)\n",
        encoding="utf-8",
    )
    stand = np.zeros((16, 3), dtype=np.float64)
    stand[:, 1] = np.linspace(-0.24, 0.16, 16)
    stand[:, 2] = np.linspace(0.18, 0.32, 16)
    skull = cat_sculpt.to_head(stand)
    flow = np.tile(np.array([[0.0, 1.0, 0.0]], dtype=np.float64), (16, 1))
    head = cat_sculpt.head_share(stand)
    tail = np.zeros(16, dtype=np.float64)
    edges = np.column_stack([np.arange(15, dtype=np.intp), np.arange(1, 16, dtype=np.intp)])
    eye_frames = [
        (np.eye(3, dtype=np.float64), np.array([s * 0.02, -0.04, 0.04]), 0.011) for s in (-1.0, 1.0)
    ]
    poses = [cat_pose.POSES["curled"], cat_motion.clip_by_name("head-down")[-1]]
    t0 = time.monotonic()
    with pytest.raises(RuntimeError, match=r"exited with code 17.*worker-zero-died-at-start"):
        cat_comb_worker.compute_posed_vertices(
            poses,
            stand,
            skull,
            flow,
            head,
            tail,
            edges,
            eye_frames,
            max_workers=2,
            worker_script=crash_script,
        )
    assert time.monotonic() - t0 < 5.0

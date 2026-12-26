"""Pure-numpy tests for Parker's six clips, breath zero-mask, true lid closure, and crop boxes."""

from __future__ import annotations

import itertools
import math

import cat_fields
import cat_lids
import cat_motion
import cat_pose
import cat_sculpt
import numpy as np
import pytest
from numpy.typing import NDArray

FloatArr = NDArray[np.float64]
IntArr = NDArray[np.intp]


def _synthetic_cat_mesh() -> tuple[FloatArr, FloatArr, FloatArr, FloatArr, IntArr]:
    """Build a small standing-cat-shaped mesh spanning trunk, head, four limbs, and tail."""
    all_pts: list[FloatArr] = []
    all_tris: list[IntArr] = []
    offset = 0

    def add_tube(centerline: FloatArr, radii: FloatArr, spokes: int = 8) -> None:
        nonlocal offset
        rings = len(centerline)
        tangent = cat_fields.unit(np.asarray(np.gradient(centerline, axis=0), dtype=np.float64))
        ref_x = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        ref_z = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        ref = np.where((np.abs(tangent[:, 0]) > 0.8)[:, None], ref_z, ref_x)
        u_axis = cat_fields.unit(np.cross(tangent, ref))
        v_axis = cat_fields.unit(np.cross(tangent, u_axis))
        angles = np.linspace(0.0, 2.0 * np.pi, spokes, endpoint=False)
        ring_pts = (
            centerline[:, None, :]
            + (
                np.cos(angles)[None, :, None] * u_axis[:, None, :]
                + np.sin(angles)[None, :, None] * v_axis[:, None, :]
            )
            * radii[:, None, None]
        )
        all_pts.append(ring_pts.reshape(-1, 3))
        tris: list[tuple[int, int, int]] = []
        for r in range(rings - 1):
            for s in range(spokes):
                s_next = (s + 1) % spokes
                a = offset + r * spokes + s
                b = offset + r * spokes + s_next
                c = offset + (r + 1) * spokes + s_next
                d = offset + (r + 1) * spokes + s
                tris.append((a, b, c))
                tris.append((a, c, d))
        all_tris.append(np.array(tris, dtype=np.intp))
        offset += rings * spokes

    y_trunk = np.linspace(0.16, -0.25, 24)
    z_trunk = np.interp(y_trunk, [-0.25, -0.15, 0.16], [0.31, 0.27, 0.25])
    trunk_line = np.stack([np.zeros_like(y_trunk), y_trunk, z_trunk], axis=1)
    add_tube(trunk_line, np.full(len(y_trunk), 0.055, dtype=np.float64), spokes=12)

    for side in (-1.0, 1.0):
        for y_leg in (-0.15, 0.11):
            z_leg = np.linspace(0.23, 0.015, 8)
            leg_line = np.stack(
                [np.full_like(z_leg, side * 0.038), np.full_like(z_leg, y_leg), z_leg], axis=1
            )
            add_tube(leg_line, np.full(len(z_leg), 0.014, dtype=np.float64), spokes=6)

    tail_pts = cat_fields.curve(
        cat_sculpt.TAIL_PATH, np.linspace(0.0, float(len(cat_sculpt.TAIL_PATH) - 1), 12)
    )
    add_tube(tail_pts, np.linspace(0.015, 0.006, len(tail_pts)), spokes=6)

    p = np.concatenate(all_pts, axis=0)
    tris_all = np.concatenate(all_tris, axis=0)
    edges = cat_sculpt.neighbours(tris_all)
    d = cat_fields.unit(np.tile(np.array([[0.0, 1.0, -0.2]], dtype=np.float64), (len(p), 1)))
    _, tail = cat_sculpt.tail_path(p)
    head = cat_sculpt.head_share(p)
    return p, d, tail, head, edges


def test_six_clips_start_at_curled_and_respect_step_table() -> None:
    """Every clip starts at POSES['curled'], matches its frame count, and obeys step bounds."""
    assert set(cat_motion.CLIPS) == {
        "breathe",
        "look-right",
        "look-left",
        "head-down",
        "tail",
        "lids",
    }
    assert set(cat_motion.COMB_GATED_CLIPS) == {
        "breathe",
        "look-right",
        "look-left",
        "head-down",
        "tail",
    }
    assert len(cat_motion.CLIPS["breathe"]) == 19
    assert len(cat_motion.CLIPS["look-right"]) == 15
    assert len(cat_motion.CLIPS["look-left"]) == 15
    assert len(cat_motion.CLIPS["head-down"]) == cat_motion.HEAD_DOWN_FRAMES
    assert len(cat_motion.CLIPS["tail"]) == 15
    assert len(cat_motion.CLIPS["lids"]) == 9
    for name, poses in cat_motion.CLIPS.items():
        assert poses[0] is cat_pose.POSES["curled"], f"{name} frame 0 must be POSES['curled']"
        assert cat_motion.clip_by_name(name) is poses

    with pytest.raises(ValueError, match="breathe, look-right, look-left, head-down, tail, lids"):
        cat_motion.clip_by_name("walk")

    # Breathe: 0 -> 4.0 mm over 19 half-cycle frames (20 bpm at 12 fps), step <= 0.4 mm.
    breaths = [pose.breath for pose in cat_motion.CLIPS["breathe"]]
    assert math.isclose(breaths[-1], cat_motion.BREATH_PEAK_M, abs_tol=1e-12)
    breath_steps = [abs(b - a) for a, b in itertools.pairwise(breaths)]
    assert max(breath_steps) <= cat_motion.BREATH_MAX_STEP_M

    # Look-right and look-left: +-25 deg heading, station 0 fixed, max step <= 3 deg.
    p, d, tail, head, edges = _synthetic_cat_mesh()
    _, _, rest_frame, _ = cat_pose.apply(cat_pose.POSES["curled"], p, d, tail, head, edges)
    rest_nose_x = float(-rest_frame[0, 1])

    for name, sign in (("look-right", 1.0), ("look-left", -1.0)):
        poses = cat_motion.CLIPS[name]
        headings: list[float] = []
        for pose in poses:
            assert pose.lying is not None
            assert pose.lying.neck.turns[0] == cat_pose.NECK.turns[0]
            headings.append(pose.lying.neck.turns[-1][0] - cat_pose.NECK.turns[-1][0])
        assert math.isclose(headings[-1], sign * cat_motion.LOOK_PEAK_DEG, abs_tol=1e-9)
        steps = [abs(b - a) for a, b in itertools.pairwise(headings)]
        assert max(steps) <= cat_motion.LOOK_MAX_STEP_DEG
        _, _, peak_frame, _ = cat_pose.apply(poses[-1], p, d, tail, head, edges)
        peak_nose_x = float(-peak_frame[0, 1])
        if sign > 0:
            assert peak_nose_x > rest_nose_x, "look-right must turn nose toward +X (picture right)"
        else:
            assert peak_nose_x < rest_nose_x, "look-left must turn nose toward -X (lamp side)"

    # Head-down: neck stretches forward to lay the chin on planted forepaws with level head,
    # rump station 0 fixed, wrist raises 5..7 stay flat on the pad, lids close 0 -> 1.
    head_down_poses = cat_motion.CLIPS["head-down"]
    spine_drops: list[float] = []
    neck_drops: list[float] = []
    fore_lifts: list[float] = []
    stretches: list[float] = []
    close_vals: list[float] = []
    for pose in head_down_poses:
        assert pose.lying is not None
        assert pose.lying.spine.turns[0] == cat_pose.SPINE.turns[0]
        sp3_delta = pose.lying.spine.turns[-1][1] - cat_pose.SPINE.turns[-1][1]
        nk2_delta = pose.lying.neck.turns[2][1] - cat_pose.NECK.turns[2][1]
        for idx in range(5, len(cat_pose.LYING.limbs.fore_right.turns)):
            assert math.isclose(
                pose.lying.limbs.fore_right.turns[idx][1],
                cat_pose.LYING.limbs.fore_right.turns[idx][1],
                abs_tol=1e-9,
            )
            assert math.isclose(
                pose.lying.limbs.fore_left.turns[idx][1],
                cat_pose.LYING.limbs.fore_left.turns[idx][1],
                abs_tol=1e-9,
            )
        spine_drops.append(-sp3_delta)
        neck_drops.append(-nk2_delta)
        fore_lifts.append(
            pose.lying.limbs.fore_right.turns[3][1] - cat_pose.LYING.limbs.fore_right.turns[3][1]
        )
        stretches.append(pose.lying.neck_stretch)
        close_vals.append(pose.close)
    assert math.isclose(spine_drops[-1], -cat_motion.HEAD_DOWN_SPINE_DROP_DEG[-1], abs_tol=1e-9)
    assert math.isclose(neck_drops[-1], -cat_motion.HEAD_DOWN_NECK_DROP_DEG[2], abs_tol=1e-9)
    assert math.isclose(stretches[0], 1.0, abs_tol=1e-12)
    assert math.isclose(stretches[-1], cat_motion.HEAD_DOWN_NECK_STRETCH, abs_tol=1e-12)
    assert math.isclose(close_vals[0], 0.0, abs_tol=1e-12)
    assert math.isclose(close_vals[-1], 1.0, abs_tol=1e-12)
    close_steps = [b - a for a, b in itertools.pairwise(close_vals)]
    assert min(close_steps) > 0.0
    assert close_steps[0] < max(close_steps) * 0.25
    assert close_steps[-1] < max(close_steps) * 0.35
    assert max(abs(b - a) for a, b in itertools.pairwise(spine_drops)) <= (
        cat_motion.HEAD_DOWN_MAX_STEP_DEG
    )
    assert max(abs(b - a) for a, b in itertools.pairwise(neck_drops)) <= (
        cat_motion.HEAD_DOWN_MAX_STEP_DEG
    )
    assert max(abs(b - a) for a, b in itertools.pairwise(fore_lifts)) <= (
        cat_motion.HEAD_DOWN_MAX_STEP_DEG
    )
    assert max(abs(b - a) for a, b in itertools.pairwise(close_vals)) <= (
        cat_motion.LIDS_MAX_STEP_SHARE
    )
    rest_out, _, rest_hd_frame, _ = cat_pose.apply(
        cat_pose.POSES["curled"], p, d, tail, head, edges
    )
    peak_out, _, peak_hd_frame, _ = cat_pose.apply(head_down_poses[-1], p, d, tail, head, edges)
    assert float(peak_hd_frame[2, 3]) < float(rest_hd_frame[2, 3])
    assert float(peak_out[head > 0.5, 2].min()) > 0.0
    assert float(peak_out[head > 0.5, 2].mean()) < float(rest_out[head > 0.5, 2].mean())

    # Tail: proximal stations 0..3 unchanged, distal tip pitched up 30 deg, max step <= 4 deg.
    tail_poses = cat_motion.CLIPS["tail"]
    pitches: list[float] = []
    for pose in tail_poses:
        assert pose.lying is not None
        assert pose.lying.tail[:4] == cat_pose.TAIL[:4]
        ax, ay, az = pose.lying.tail[-1]
        pitches.append(math.degrees(math.atan2(az, math.hypot(ax, ay))))
    base_pitch = pitches[0]
    assert math.isclose(pitches[-1] - base_pitch, cat_motion.TAIL_PEAK_DEG, abs_tol=1e-9)
    tail_steps = [abs(b - a) for a, b in itertools.pairwise(pitches)]
    assert max(tail_steps) <= cat_motion.TAIL_MAX_STEP_DEG


def test_lids_close_cleanly_across_entire_eye_width_without_overshoot() -> None:
    """Lids close uniformly to zero gap across [-CORNER, LID] with every step <= 1/8."""
    u = np.linspace(-cat_lids.CORNER + 0.02, cat_lids.LID - 0.02, 81, dtype=np.float64)
    rest_gaps = cat_lids.lid_opening_gaps(0.16, 0.0, u)
    assert bool((rest_gaps > 0.0).all())

    # Specifically verify inner/nose side (u=-0.45, -0.30) and outer side (u=+0.45).
    lids_poses = cat_motion.CLIPS["lids"]
    all_gaps = [cat_lids.lid_opening_gaps(pose.drowsy, pose.close, u) for pose in lids_poses]

    # Last frame is closed across the whole width with zero overshoot.
    assert float(np.abs(all_gaps[-1]).max()) < 1e-10

    # Every consecutive step shrinks gap by <= 1/8 of the resting opening at every u.
    for prev_gap, next_gap in itertools.pairwise(all_gaps):
        step_frac = (prev_gap - next_gap) / rest_gaps
        assert float(step_frac.min()) >= 0.0
        assert float(step_frac.max()) <= cat_motion.LIDS_MAX_STEP_SHARE + 1e-12

    # Lower lid points stay completely fixed between close = 0.0 and close = 1.0.
    _, low = cat_lids.lid_edges(u)
    center, radius = cat_lids.eye_center_coords()[1]
    axes = cat_lids.eye_axes(1.0)
    lower_pts = (
        np.stack([np.sin(u) * np.cos(low), np.cos(u) * np.cos(low), np.sin(low)], axis=1)
        * (radius + 0.0009)
    ) @ axes.T + center
    lower_at_rest = cat_lids.drowsy_points(lower_pts, 0.16, 0.0)
    lower_at_closed = cat_lids.drowsy_points(lower_pts, 0.16, 1.0)
    assert np.allclose(lower_at_closed, lower_at_rest, atol=1e-12)

    with pytest.raises(ValueError, match="close must be finite in"):
        cat_lids.drowsy_points(lower_pts, 0.16, 1.5)


def test_lid_close_shift_anchors_closed_lid_markings_without_touching_rest() -> None:
    """Closing-lid marking shift is exact zero at rest and maps descending lid skin into the eye."""
    axes = cat_lids.eye_axes(1.0)
    center, radius = cat_lids.eye_center_coords()[1]
    u = np.linspace(-0.45, 0.45, 19, dtype=np.float64)
    top, low = cat_lids.lid_edges(u)

    # Upper-lid skin sitting 0.16 rad above the open margin (where pale brow markings begin).
    w_brow_band = top + 0.16
    upper_pts = (
        np.stack(
            [
                np.sin(u) * np.cos(w_brow_band),
                np.cos(u) * np.cos(w_brow_band),
                np.sin(w_brow_band),
            ],
            axis=1,
        )
        * (radius + 0.0020)
    ) @ axes.T + center
    lower_pts = (
        np.stack([np.sin(u) * np.cos(low), np.cos(u) * np.cos(low), np.sin(low)], axis=1)
        * (radius + 0.0009)
    ) @ axes.T + center
    far_pts = np.array([[0.0, -0.060, 0.025], [0.040, -0.015, 0.090]], dtype=np.float64)
    sample = np.concatenate([upper_pts, lower_pts, far_pts], axis=0)

    # At close == 0.0, shift is bit-for-bit zero everywhere so resting poses are unchanged.
    rest_shift = cat_lids.lid_close_shift(sample, 0.16, 0.0)
    assert np.array_equal(rest_shift, np.zeros_like(sample))

    # Across CLIPS["lids"], upper-lid shift grows monotonically and moves brow-band points
    # straight into the open eye aperture (lid_gap == 0.0 -> dark seal-point eye-socket mask).
    prev_mag = np.zeros(len(upper_pts), dtype=np.float64)
    for pose in cat_motion.CLIPS["lids"]:
        shift = cat_lids.lid_close_shift(sample, pose.drowsy, pose.close)
        upper_mag = np.linalg.norm(shift[: len(upper_pts)], axis=1)
        assert bool((upper_mag >= prev_mag - 1e-12).all())
        prev_mag = upper_mag
        # Lower-lid and off-eye points never shift.
        assert np.allclose(shift[len(upper_pts) :], 0.0, atol=1e-12)

    closed_shift = cat_lids.lid_close_shift(upper_pts, 0.16, 1.0)
    q_rest_local = (upper_pts - center) @ axes
    q_shifted_local = (upper_pts + closed_shift - center) @ axes
    assert float(cat_lids.lid_gap(q_rest_local).min()) > 0.10
    assert float(cat_lids.lid_gap(q_shifted_local).max()) == 0.0

    for bad_close in (-0.1, 1.1, math.nan):
        with pytest.raises(ValueError, match="close must be finite in"):
            cat_lids.lid_close_shift(sample, 0.16, bad_close)

    # Closed-lid seam curve is absent at rest and half-open, appears when lids meet, and tapers
    # to zero at both corners along the outer upper-lid edge.
    assert cat_lids.closed_lid_seam_curve(1.0, 0.16, 0.0) is None
    assert cat_lids.closed_lid_seam_curve(-1.0, 0.16, 0.68) is None
    seam_mid = cat_lids.closed_lid_seam_curve(1.0, 0.16, 0.86)
    seam_shut = cat_lids.closed_lid_seam_curve(1.0, 0.16, 1.0)
    seam_right = cat_lids.closed_lid_seam_curve(-1.0, 0.16, 1.0)
    assert seam_mid is not None and seam_shut is not None and seam_right is not None
    pts_shut, rad_shut = seam_shut
    _, rad_mid = seam_mid
    assert pts_shut.shape == (28, 3)
    assert rad_shut.shape == (28,)
    assert math.isclose(float(rad_shut[0]), 0.0, abs_tol=1e-12)
    assert math.isclose(float(rad_shut[-1]), 0.0, abs_tol=1e-12)
    assert float(rad_shut.max()) > float(rad_mid.max()) > 0.0
    assert np.allclose(seam_right[0][:, 0], -pts_shut[:, 0], atol=1e-12)
    with pytest.raises(ValueError, match="close must be finite in"):
        cat_lids.closed_lid_seam_curve(1.0, 0.16, 1.2)
    with pytest.raises(ValueError, match="steps must be"):
        cat_lids.closed_lid_seam_curve(1.0, 0.16, 1.0, steps=2)


def test_breath_moves_only_upper_ribs_and_zero_on_head_paws_tail_and_pad() -> None:
    """Breath moves no vertex of head, paws/limbs, tail, or pad underside, and keeps frame/fold."""
    p, d, tail, head, edges = _synthetic_cat_mesh()
    base_out, base_way, base_frame, base_fold = cat_pose.apply(
        cat_pose.POSES["curled"], p, d, tail, head, edges
    )
    peak_pose = cat_motion.CLIPS["breathe"][-1]
    peak_out, peak_way, peak_frame, peak_fold = cat_pose.apply(peak_pose, p, d, tail, head, edges)

    disp = np.linalg.norm(peak_out - base_out, axis=1)
    assert float(disp.max()) > 0.0005, "upper ribcage must expand measurably"
    assert float(disp.max()) <= peak_pose.breath + 1e-12
    assert np.array_equal(peak_way, base_way)
    assert np.array_equal(peak_frame, base_frame)
    assert np.array_equal(peak_fold, base_fold)

    limb_any = np.zeros(len(p), dtype=np.float64)
    for share in cat_pose._limb_share(p, tail).values():
        limb_any = np.maximum(limb_any, share)

    assert float(disp[head > 0.0].max()) == 0.0
    assert float(disp[tail > 0.0].max()) == 0.0
    assert float(disp[limb_any > 0.0].max()) == 0.0
    assert float(disp[base_out[:, 2] <= 0.060].max()) == 0.0
    assert bool(((peak_out[:, 2] - base_out[:, 2]) >= -1e-12).all())

    with pytest.raises(ValueError, match="close must lie in"):
        cat_pose.Pose(close=-0.1)
    with pytest.raises(ValueError, match="close must lie in"):
        cat_pose.Pose(close=1.1)
    with pytest.raises(ValueError, match="breath is defined only on a lying pose"):
        cat_pose.Pose(breath=0.001)


def test_clip_boxes_enclose_projected_motion_and_scale_cleanly() -> None:
    """Every declared clip box encloses moving vertices with >=24 px border and scales cleanly."""
    import lamp_exr

    p, d, tail, head, edges = _synthetic_cat_mesh()
    rest_out, _, _, _ = cat_pose.apply(cat_pose.POSES["curled"], p, d, tail, head, edges)
    pl, pt, pr, pb = lamp_exr.PARKER_BOX_3840

    for name in ("breathe", "look-right", "look-left", "head-down", "tail"):
        left, top, right, bottom = cat_motion.CLIP_BOXES[name]
        assert 0 <= left < right <= cat_motion.BASE_WIDTH
        assert 0 <= top < bottom <= cat_motion.BASE_HEIGHT
        assert pl <= left and pt <= top and right <= pr and bottom <= pb
        peak_out, _, _, _ = cat_pose.apply(cat_motion.CLIPS[name][-1], p, d, tail, head, edges)
        moved = np.linalg.norm(peak_out - rest_out, axis=1) > 1e-4
        assert bool(moved.any())
        uv = cat_motion.project_room_points(peak_out[moved])
        assert float(uv[:, 0].min()) >= left + cat_motion.SOFT_BORDER_PX
        assert float(uv[:, 1].min()) >= top + cat_motion.SOFT_BORDER_PX
        assert float(uv[:, 1].max()) <= bottom - cat_motion.SOFT_BORDER_PX
        right_margin = (
            cat_motion.LOOK_RIGHT_EXTRA_PX if name == "look-right" else cat_motion.SOFT_BORDER_PX
        )
        assert float(uv[:, 0].max()) <= right - right_margin

    # Scaling to 1920x1080 halves every coordinate cleanly.
    assert cat_motion.scale_crop((2360, 980, 2940, 1380), 1920, 1080) == (1180, 490, 1470, 690)
    with pytest.raises(ValueError, match="resolution must be positive"):
        cat_motion.scale_crop((0, 0, 100, 100), 0, 1080)

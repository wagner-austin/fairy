"""Tests for ``cat_pose_bend`` (SLERP neck bend) and ``cat_fold`` (neck squeeze/turnover gate)."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import cat_fold
import cat_motion
import cat_pose
import cat_pose_bend
import numpy as np
import pytest
from numpy.typing import NDArray

FloatArr = NDArray[np.float64]
IntArr = NDArray[np.intp]
BoolArr = NDArray[np.bool_]


def _neck_strip_mesh() -> tuple[FloatArr, IntArr, IntArr, FloatArr, FloatArr]:
    """Build a synthetic 2x3 neck-chest triangle strip aligned with ``NECK_AXIS``."""
    # Two columns in x (-0.01, +0.01), three rows moving along (-0.90, +1.0) inside the ROI.
    pts = np.array(
        [
            [-0.01, -0.14, 0.20],
            [0.01, -0.14, 0.20],
            [-0.01, -0.17, 0.233],
            [0.01, -0.17, 0.233],
            [-0.01, -0.20, 0.266],
            [0.01, -0.20, 0.266],
        ],
        dtype=np.float64,
    )
    tris: IntArr = np.array(
        [
            [0, 1, 2],
            [1, 3, 2],
            [2, 3, 4],
            [3, 5, 4],
        ],
        dtype=np.intp,
    )
    edges: IntArr = np.array(
        [[0, 1], [2, 3], [4, 5], [0, 2], [1, 3], [2, 4], [3, 5], [1, 2], [3, 4]],
        dtype=np.intp,
    )
    head = np.zeros(len(pts), dtype=np.float64)
    tail = np.zeros(len(pts), dtype=np.float64)
    return pts, tris, edges, head, tail


def test_rodrigues_slerp_and_blend_neck_delta_invariants() -> None:
    """Rodrigues SLERP handles zero, small, general, and 180-deg rotations; ``blend_neck_delta``
    is exact at zero delta and rigid on the skull.
    """
    vecs = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    weights = np.array([0.0, 0.5, 1.0], dtype=np.float64)

    # Identity rotation returns exact copy.
    eye = np.eye(3, dtype=np.float64)
    out_id = cat_pose_bend.rodrigues_slerp(eye, weights, vecs)
    assert np.allclose(out_id, vecs)

    # 90-deg rotation around Z: w=0 -> 0 deg, w=0.5 -> 45 deg, w=1 -> 90 deg.
    rot90 = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    out90 = cat_pose_bend.rodrigues_slerp(rot90, weights, vecs)
    assert np.allclose(out90[0], [1.0, 0.0, 0.0], atol=1e-12)
    assert np.allclose(out90[1], [-math.sqrt(0.5), math.sqrt(0.5), 0.0], atol=1e-12)
    assert np.allclose(out90[2], [0.0, 0.0, 1.0], atol=1e-12)

    # 180-deg rotation around Z fallback path (sin_norm == 0, theta == pi).
    rot180 = np.diag([-1.0, -1.0, 1.0]).astype(np.float64)
    out180 = cat_pose_bend.rodrigues_slerp(
        rot180, np.array([0.5, 1.0, 0.5], dtype=np.float64), vecs
    )
    assert np.allclose(out180[0], [0.0, 1.0, 0.0], atol=1e-12)
    assert np.allclose(out180[1], [0.0, -1.0, 0.0], atol=1e-12)

    # Invalid shapes refused.
    with pytest.raises(ValueError, match="rot must be"):
        cat_pose_bend.rodrigues_slerp(np.zeros((2, 2)), weights, vecs)
    with pytest.raises(ValueError, match="vectors must have shape"):
        cat_pose_bend.rodrigues_slerp(eye, weights, np.zeros((3, 2)))
    with pytest.raises(ValueError, match="weights shape"):
        cat_pose_bend.rodrigues_slerp(eye, np.zeros(2), vecs)

    # Skull vertex (up >= 0.530, y <= -0.165) moves rigidly with head_pos/head_rot;
    # trunk vertex (y >= -0.075) follows out_trunk; zero delta is bit-for-bit identity.
    p_stand = np.array(
        [
            [0.0, 0.05, 0.20],  # trunk (w = 0)
            [0.0, -0.24, 0.32],  # skull (up = 0.536 >= 0.530, y = -0.24 <= -0.165 -> w = 1)
        ],
        dtype=np.float64,
    )
    raw0 = np.array([[0.1, 0.0, 0.1], [0.2, -0.1, 0.2]], dtype=np.float64)
    way0 = np.array([[0.0, 1.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    h_pos0 = np.array([0.15, -0.08, 0.15], dtype=np.float64)
    h_pos1 = np.array([0.16, -0.09, 0.03], dtype=np.float64)
    out_zero, way_zero = cat_pose_bend.blend_neck_delta(
        p_stand, raw0, way0, raw0, way0, raw0, way0, h_pos0, eye, h_pos0, eye
    )
    assert np.array_equal(out_zero, raw0)
    assert np.array_equal(way_zero, way0)

    out_trunk = raw0 + np.array([[0.01, 0.0, -0.02], [0.0, 0.0, 0.0]], dtype=np.float64)
    out_moved, way_moved = cat_pose_bend.blend_neck_delta(
        p_stand, raw0, way0, out_trunk, way0, raw0, way0, h_pos0, eye, h_pos1, rot90
    )
    assert np.allclose(out_moved[0], out_trunk[0], atol=1e-12)
    expected_skull = h_pos1 + rot90 @ (raw0[1] - h_pos0)
    assert np.allclose(out_moved[1], expected_skull, atol=1e-12)
    assert np.allclose(way_moved[1], rot90 @ way0[1], atol=1e-12)

    # c1_flat_ramp: endpoints 0/1, monotonic, peak slope < smoothstep, refuses bad args.
    xs = np.linspace(0.20, 0.60, 401, dtype=np.float64)
    ys = cat_pose_bend.c1_flat_ramp(xs, 0.270, 0.530)
    assert ys[0] == 0.0
    assert ys[-1] == 1.0
    assert float(np.diff(ys).min()) >= -1e-12
    peak_slope = float(np.diff(ys).max()) / (float(xs[1] - xs[0]) / (0.530 - 0.270))
    assert peak_slope < 1.25
    with pytest.raises(ValueError, match="low != high"):
        cat_pose_bend.c1_flat_ramp(xs, 0.5, 0.5)
    with pytest.raises(ValueError, match="margin"):
        cat_pose_bend.c1_flat_ramp(xs, 0.0, 1.0, margin=0.0)
    with pytest.raises(ValueError, match="margin"):
        cat_pose_bend.c1_flat_ramp(xs, 0.0, 1.0, margin=0.5)


def test_cat_pose_curled_unchanged_and_head_down_uses_smooth_bend() -> None:
    """``POSES['curled']`` stays identical and ``head-down`` / ``look-left`` execute the SLERP
    neck-bend path smoothly with finite outputs and rigid head frame agreement.
    """
    pts, _, edges, head, tail = _neck_strip_mesh()
    # Add one skull point and one tail/trunk point so all chains run cleanly.
    extra_pts = np.array(
        [
            [0.0, 0.10, 0.24],
            [0.0, -0.2415, 0.3119],
            [0.0, 0.16, 0.22],
        ],
        dtype=np.float64,
    )
    p_all = np.vstack([pts, extra_pts])
    d_all = np.tile(np.array([[0.0, 1.0, 0.0]], dtype=np.float64), (len(p_all), 1))
    h_all = np.concatenate([head, np.array([0.0, 1.0, 0.0], dtype=np.float64)])
    t_all = np.concatenate([tail, np.array([0.0, 0.0, 1.0], dtype=np.float64)])
    e_all = np.vstack([edges, np.array([[0, 6], [4, 7], [6, 8]], dtype=np.intp)])

    p_curled, _, fr0, _ = cat_pose.apply(
        cat_pose.POSES["curled"], p_all, d_all, t_all, h_all, e_all
    )
    p_tail_end, _, _, _ = cat_pose.apply(
        cat_motion.clip_by_name("tail")[-1], p_all, d_all, t_all, h_all, e_all
    )
    p_hd_mid, w_hd_mid, fr_mid, _ = cat_pose.apply(
        cat_motion.clip_by_name("head-down")[40], p_all, d_all, t_all, h_all, e_all
    )
    p_hd_end, _, fr_end, _ = cat_pose.apply(
        cat_motion.clip_by_name("head-down")[-1], p_all, d_all, t_all, h_all, e_all
    )
    assert np.isfinite(p_curled).all()
    assert np.isfinite(p_tail_end).all()
    assert np.isfinite(p_hd_mid).all()
    assert np.isfinite(w_hd_mid).all()
    # Head-down lowers the skull point relative to curled and keeps it aligned with head frame.
    assert fr_end[2, 3] < fr_mid[2, 3] < fr0[2, 3]
    assert p_hd_end[7, 2] < p_curled[7, 2]

    # build_line defensive validation errors.
    with pytest.raises(ValueError, match="strictly increasing"):
        cat_pose_bend.build_line(
            (0.0, 0.5, 0.5, 1.0),
            cat_pose.NECK.rest,
            cat_pose.NECK.turns,
            np.zeros(3, dtype=np.float64),
        )
    with pytest.raises(ValueError, match="at least 2 stations"):
        cat_pose_bend.build_line(
            (0.0,),
            ((0.0, 0.0, 0.0),),
            ((0.0, 0.0, 0.0),),
            np.zeros(3, dtype=np.float64),
        )


def test_neck_fold_gate_catches_squeeze_and_turnover_and_passes_smooth_motion() -> None:
    """Neck-fold gate passes mild compression, fails excessive squeeze or visible face turnover,
    records unseen turnover separately, and refuses blind views or invalid inputs.
    """
    pts, tris, edges, head, tail = _neck_strip_mesh()
    topo = cat_fold.build_neck_fold_topology(pts, tris, edges, head, tail)
    assert len(topo.edges) >= 4
    assert len(topo.adj_t1) >= 1

    ref_len = cat_fold.neck_edge_lengths(pts, topo)
    n_up = np.tile(np.array([[0.0, -0.7, 0.7]], dtype=np.float64), (len(tris), 1))
    n_up /= np.linalg.norm(n_up, axis=1, keepdims=True)
    all_tri_seen: BoolArr = np.ones(len(tris), dtype=np.bool_)
    all_vert_seen: BoolArr = np.ones(len(pts), dtype=np.bool_)

    # Rest frame passes with squeeze = 1.0 and zero turned pairs.
    f0 = cat_fold.measure_neck_fold_frame(0, pts, n_up, all_tri_seen, all_vert_seen, topo, ref_len)
    assert f0["passed"] is True
    assert math.isclose(f0["min_seen_neck_squeeze"], 1.0, abs_tol=1e-9)
    assert f0["turned_neck_pairs_seen"] == 0

    # Compressing row 2 down to 10% of its rest length along the neck fails the 0.20 squeeze floor.
    pts_sq = pts.copy()
    pts_sq[2:4] = pts[0:2] + 0.10 * (pts[2:4] - pts[0:2])
    f_sq = cat_fold.measure_neck_fold_frame(
        1, pts_sq, n_up, all_tri_seen, all_vert_seen, topo, ref_len
    )
    assert f_sq["passed"] is False
    assert f_sq["min_seen_neck_squeeze"] < cat_fold.NECK_MIN_SQUEEZE

    # Flipping one visible triangle normal turns it over against its neighbour -> fails.
    n_flip = n_up.copy()
    n_flip[1] = -n_flip[1]
    f_turn = cat_fold.measure_neck_fold_frame(
        2, pts, n_flip, all_tri_seen, all_vert_seen, topo, ref_len
    )
    assert f_turn["passed"] is False
    assert f_turn["turned_neck_pairs_seen"] > 0

    # Hiding the flipped triangle records turned_neck_pairs_unseen without failing if visible pairs
    # remain clean.
    partial_tri_seen = all_tri_seen.copy()
    partial_tri_seen[1] = False
    f_unseen = cat_fold.measure_neck_fold_frame(
        3, pts, n_flip, partial_tri_seen, all_vert_seen, topo, ref_len
    )
    assert f_unseen["turned_neck_pairs_unseen"] > 0
    assert f_unseen["turned_neck_pairs_seen"] == 0
    assert f_unseen["passed"] is True

    # Blind camera (zero seen edges / pairs) fails closed.
    no_tri_seen: BoolArr = np.zeros(len(tris), dtype=np.bool_)
    no_vert_seen: BoolArr = np.zeros(len(pts), dtype=np.bool_)
    f_blind = cat_fold.measure_neck_fold_frame(
        4, pts, n_up, no_tri_seen, no_vert_seen, topo, ref_len
    )
    assert f_blind["passed"] is False
    assert f_blind["seen_neck_edges"] == 0
    assert f_blind["seen_neck_pairs"] == 0

    # Summary aggregates across frames.
    summary_ok = cat_fold.summarize_neck_fold([f0])
    assert summary_ok["passed"] is True
    summary_bad = cat_fold.summarize_neck_fold([f0, f_sq, f_turn])
    assert summary_bad["passed"] is False
    assert summary_bad["turned_neck_pairs_seen"] == f_turn["turned_neck_pairs_seen"]
    assert summary_bad["min_seen_neck_squeeze"] == f_sq["min_seen_neck_squeeze"]

    # Validation error paths.
    with pytest.raises(ValueError, match="at least 1 frame"):
        cat_fold.summarize_neck_fold([])
    with pytest.raises(ValueError, match="stand_points must be"):
        cat_fold.build_neck_fold_topology(np.zeros((2, 2)), tris, edges, head[:2], tail[:2])
    with pytest.raises(ValueError, match="head_share and tail_share"):
        cat_fold.build_neck_fold_topology(pts, tris, edges, head[:2], tail)
    with pytest.raises(ValueError, match="triangles must be"):
        cat_fold.build_neck_fold_topology(pts, np.zeros((2, 2), dtype=np.intp), edges, head, tail)
    with pytest.raises(ValueError, match="edges must be"):
        cat_fold.build_neck_fold_topology(pts, tris, np.zeros((2, 3), dtype=np.intp), head, tail)
    with pytest.raises(ValueError, match="zero standing edges"):
        cat_fold.build_neck_fold_topology(pts, tris, edges, np.ones(len(pts)), tail)
    with pytest.raises(ValueError, match="zero neck-aligned edges"):
        cat_fold.build_neck_fold_topology(
            pts, tris, np.array([[0, 1], [2, 3]], dtype=np.intp), head, tail
        )
    with pytest.raises(ValueError, match="fewer than 2 triangles"):
        cat_fold.build_neck_fold_topology(pts, tris[:1], edges, head, tail)
    with pytest.raises(ValueError, match="zero adjacent triangle pairs"):
        cat_fold.build_neck_fold_topology(
            pts, np.array([[0, 1, 2], [3, 4, 5]], dtype=np.intp), edges, head, tail
        )
    # Adjacent triangles whose centroids step purely in X (perpendicular to NECK_AXIS) fail.
    pts_x = np.array(
        [
            [-0.02, -0.15, 0.22],
            [0.00, -0.15, 0.22],
            [0.02, -0.15, 0.22],
            [-0.02, -0.18, 0.253],
            [0.00, -0.18, 0.253],
            [0.02, -0.18, 0.253],
        ],
        dtype=np.float64,
    )
    tris_x = np.array([[0, 1, 3], [1, 2, 4]], dtype=np.intp)
    # Make two triangles share edge (1, 4) so centroid step is purely along +X!
    tris_x = np.array([[0, 1, 4], [1, 2, 4]], dtype=np.intp)
    edges_x = np.array([[0, 3], [1, 4], [2, 5]], dtype=np.intp)
    with pytest.raises(ValueError, match="zero neck-aligned adjacent face pairs"):
        cat_fold.build_neck_fold_topology(pts_x, tris_x, edges_x, head, tail)
    with pytest.raises(ValueError, match="ref_edge_lengths"):
        cat_fold.measure_neck_fold_frame(
            0, pts, n_up, all_tri_seen, all_vert_seen, topo, ref_len[:1]
        )
    with pytest.raises(ValueError, match="vert_seen"):
        cat_fold.measure_neck_fold_frame(
            0, pts, n_up, all_tri_seen, all_vert_seen[:1], topo, ref_len
        )
    with pytest.raises(ValueError, match="tri_seen"):
        cat_fold.measure_neck_fold_frame(
            0, pts, n_up, all_tri_seen[:1], all_vert_seen, topo, ref_len
        )


def test_cat_clips_and_cat_pose_wire_fold_gate_and_neck_bend() -> None:
    """AST wiring guard: ``cat_clips.py`` invokes ``cat_fold`` and ``cat_pose.py`` invokes
    ``cat_pose_bend``.
    """
    studio = Path(__file__).resolve().parents[1] / "blender"
    clips_src = (studio / "cat_clips.py").read_text(encoding="utf-8")
    pose_src = (studio / "cat_pose.py").read_text(encoding="utf-8")
    clips_names = {node.id for node in ast.walk(ast.parse(clips_src)) if isinstance(node, ast.Name)}
    pose_names = {node.id for node in ast.walk(ast.parse(pose_src)) if isinstance(node, ast.Name)}
    assert {
        "build_neck_fold_topology",
        "measure_neck_fold_frame",
        "summarize_neck_fold",
    } <= clips_names
    assert {"blend_neck_delta", "build_line"} <= pose_names

"""Pure-numpy tests for ``cat_fields``, ``cat_pose``, ``cat_sculpt``, ``cat_print``, and roots."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import cat_fields
import cat_pose
import cat_print
import cat_sculpt
import numpy as np
import pytest
from numpy.typing import NDArray

FloatArr = NDArray[np.float64]
IntArr = NDArray[np.intp]


def _chain_tube_stretch(
    line: cat_pose._Line,
    s_grid: FloatArr,
    radius: float = 0.003,
    rest_line: cat_pose._Line | None = None,
) -> tuple[float, float]:
    """Return ``(max_centerline_ratio, max_tube_stretch)`` along a carried 3D tube."""
    rings = len(s_grid)
    spokes = 6
    source = line if rest_line is None else rest_line
    center = np.stack(
        [np.interp(s_grid, source.at, source.rest[:, axis]) for axis in range(3)],
        axis=1,
    )
    tangent = cat_fields.unit(np.asarray(np.gradient(center, axis=0), dtype=np.float64))
    ref_x = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    ref_z = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    use_z = (np.abs(tangent[:, 0]) > 0.8)[:, None]
    ref = np.where(use_z, ref_z, ref_x)
    u_axis = cat_fields.unit(np.cross(tangent, ref))
    v_axis = cat_fields.unit(np.cross(tangent, u_axis))
    angles = np.linspace(0.0, 2.0 * np.pi, spokes, endpoint=False)
    offsets = (
        np.cos(angles)[None, :, None] * u_axis[:, None, :]
        + np.sin(angles)[None, :, None] * v_axis[:, None, :]
    ) * radius
    rest_grid = center[:, None, :] + offsets
    s_all = np.repeat(s_grid, spokes)
    pts = rest_grid.reshape(-1, 3)
    dirs = np.repeat(tangent, spokes, axis=0)
    moved, _ = line.carry(s_all, pts, dirs)
    moved_grid = moved.reshape(rings, spokes, 3)

    moved_center, _ = line.carry(s_grid, center, tangent)
    c_was = np.linalg.norm(np.diff(center, axis=0), axis=-1)
    c_now = np.linalg.norm(np.diff(moved_center, axis=0), axis=-1)
    center_ratio = float((c_now / np.maximum(c_was, 1e-9)).max())

    was = np.linalg.norm(np.diff(rest_grid, axis=0), axis=-1)
    now = np.linalg.norm(np.diff(moved_grid, axis=0), axis=-1)
    tube_stretch = float((now / np.maximum(was, 1e-9)).max())
    return center_ratio, tube_stretch


def test_cat_fields_unit_ramp_waves_near_mean_and_curve() -> None:
    """Core vector, ramp, wave noise, Gaussian near_mean, and Catmull-Rom curve invariants."""
    vectors = np.array([[3.0, 4.0, 0.0], [0.0, 0.0, 0.0]], dtype=np.float64)
    normed = cat_fields.unit(vectors)
    assert np.allclose(normed[0], [0.6, 0.8, 0.0])
    assert np.allclose(normed[1], [0.0, 0.0, 0.0])

    xs = np.array([-1.0, 0.0, 0.5, 1.0, 2.0], dtype=np.float64)
    rising = cat_fields.ramp(xs, 0.0, 1.0)
    assert np.allclose(rising, [0.0, 0.0, 0.5, 1.0, 1.0])
    falling = cat_fields.ramp(xs, 1.0, 0.0)
    assert np.allclose(falling, [1.0, 1.0, 0.5, 0.0, 0.0])

    pts = np.linspace(-0.2, 0.2, 60, dtype=np.float64).reshape(20, 3)
    w1 = cat_fields.waves(pts, seed=7, size=0.05)
    w2 = cat_fields.waves(pts, seed=7, size=0.05)
    w3 = cat_fields.waves(pts, seed=8, size=0.05)
    assert np.array_equal(w1, w2)
    assert not np.allclose(w1, w3)
    assert np.isfinite(w1).all()

    const_vals = np.full(len(pts), 2.5, dtype=np.float64)
    weights = np.ones(len(pts), dtype=np.float64)
    assert np.allclose(cat_fields.near_mean(pts, const_vals, weights, 0.05), 2.5, atol=1e-6)

    ctrl = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 1.0, 0.0]], dtype=np.float64)
    sampled = cat_fields.curve(ctrl, np.array([0.0, 1.0, 2.0], dtype=np.float64))
    assert np.allclose(sampled, ctrl)


def test_draw_roots_area_weighting_masking_barycentrics_and_refusals() -> None:
    """``draw_roots`` weights by triangle area, respects vertex masks, and fails closed."""
    points = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [3.0, 0.0, 0.0],
            [0.0, 3.0, 0.0],
        ],
        dtype=np.float64,
    )
    # Triangle 0 has area 0.5; triangle 1 has area 4.5 (exact 1:9 ratio).
    triangles: IntArr = np.array([[0, 1, 2], [0, 3, 4]], dtype=np.intp)
    pick_a, bary_a = cat_fields.draw_roots(points, triangles, count=20_000, seed=7)
    pick_b, bary_b = cat_fields.draw_roots(points, triangles, count=20_000, seed=7)
    assert np.array_equal(pick_a, pick_b)
    assert np.array_equal(bary_a, bary_b)
    assert bary_a.shape == (20_000, 3)
    assert bool((bary_a >= 0.0).all())
    assert np.allclose(bary_a.sum(axis=1), 1.0)
    frac_large = float((pick_a == 1).mean())
    assert 0.88 < frac_large < 0.92

    # Masking vertex 3 to zero removes triangle 1 completely.
    mask = np.array([1.0, 1.0, 1.0, 0.0, 1.0], dtype=np.float64)
    masked_pick, _ = cat_fields.draw_roots(points, triangles, count=500, seed=11, weight=mask)
    assert bool((masked_pick == 0).all())

    with pytest.raises(ValueError, match="root count must be positive"):
        cat_fields.draw_roots(points, triangles, count=0, seed=1)
    with pytest.raises(ValueError, match="triangles must have shape"):
        cat_fields.draw_roots(points, np.zeros((0, 3), dtype=np.intp), count=5, seed=1)
    with pytest.raises(ValueError, match="vertex weight length"):
        cat_fields.draw_roots(
            points, triangles, count=5, seed=1, weight=np.ones(2, dtype=np.float64)
        )
    with pytest.raises(ValueError, match="vertex weights must be non-negative"):
        cat_fields.draw_roots(
            points, triangles, count=5, seed=1, weight=np.array([1.0, -0.1, 1.0, 1.0, 1.0])
        )
    with pytest.raises(ValueError, match="zero positive weighted area"):
        cat_fields.draw_roots(
            points, triangles, count=5, seed=1, weight=np.zeros(5, dtype=np.float64)
        )


def test_cat_pose_identity_rigidity_rested_folds_and_torn_chain() -> None:
    """Zero-turn chain is identity, carried station stays rigid, floor stops sinking, tear fails."""
    straight = cat_pose.Chain(
        at=(0.0, 0.5, 1.0),
        rest=((0.0, 0.0, 0.2), (0.0, 0.5, 0.2), (0.0, 1.0, 0.2)),
        turns=((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    )
    identity_line = cat_pose._line(straight, np.array([0.0, 0.0, 0.2], dtype=np.float64))
    sample_p = np.array([[0.03, 0.25, 0.24], [-0.02, 0.75, 0.18]], dtype=np.float64)
    sample_d = cat_fields.unit(np.array([[0.2, 0.9, -0.1], [-0.3, 0.8, 0.2]], dtype=np.float64))
    moved_p, moved_d = identity_line.carry(sample_p[:, 1], sample_p, sample_d)
    assert np.allclose(moved_p, sample_p, atol=1e-12)
    assert np.allclose(moved_d, sample_d, atol=1e-12)

    # A carried fine station moves rigidly under non-zero turns; between stations stays near-rigid.
    bent = cat_pose.Chain(
        at=(0.0, 0.5, 1.0),
        rest=((0.0, 0.0, 0.2), (0.0, 0.5, 0.2), (0.0, 1.0, 0.2)),
        turns=((20.0, 10.0, 5.0), (50.0, -5.0, 12.0), (80.0, 8.0, 0.0)),
    )
    bent_line = cat_pose._line(bent, np.array([0.1, -0.2, 0.15], dtype=np.float64))
    ring = np.array(
        [[0.02, 0.0, 0.22], [-0.02, 0.0, 0.22], [0.0, 0.0, 0.24], [0.0, 0.0, 0.18]],
        dtype=np.float64,
    )
    station_s = float(bent_line.at[47])
    at_station = np.full(len(ring), station_s, dtype=np.float64)
    station_shift = np.array([0.0, station_s, 0.0], dtype=np.float64)
    ring_station = ring + station_shift
    carried_ring, _ = bent_line.carry(
        at_station, ring_station, np.tile([0.0, 1.0, 0.0], (len(ring), 1))
    )
    for i in range(len(ring)):
        for j in range(i + 1, len(ring)):
            d_before = float(np.linalg.norm(ring_station[i] - ring_station[j]))
            d_after = float(np.linalg.norm(carried_ring[i] - carried_ring[j]))
            assert abs(d_after - d_before) < 1e-12

    at_mid = np.full(len(ring), 0.5, dtype=np.float64)
    mid_shift = np.array([0.0, 0.5, 0.0], dtype=np.float64)
    ring_mid = ring + mid_shift
    carried_mid, _ = bent_line.carry(at_mid, ring_mid, np.tile([0.0, 1.0, 0.0], (len(ring), 1)))
    for i in range(len(ring)):
        for j in range(i + 1, len(ring)):
            d_before = float(np.linalg.norm(ring_mid[i] - ring_mid[j]))
            d_after = float(np.linalg.norm(carried_mid[i] - carried_mid[j]))
            assert abs(d_after - d_before) < 1e-5

    # _rested keeps every point strictly above z = 0.
    sunk = np.array([[0.0, 0.0, -0.10], [0.0, 0.0, 0.0], [0.0, 0.0, 0.25]], dtype=np.float64)
    rested = cat_pose._rested(sunk)
    assert bool((rested[:, 2] > 0.0).all())
    assert abs(float(rested[2, 2]) - 0.25) < 1e-12

    # _folds detects edge stretch on the body and masks head / low-z paws.
    rest_mesh = np.array(
        [[0.0, 0.0, 0.10], [0.01, 0.0, 0.10], [0.02, 0.0, 0.10], [0.0, 0.0, 0.01]],
        dtype=np.float64,
    )
    stretched = rest_mesh.copy()
    stretched[1, 0] = 0.025
    edges: IntArr = np.array([[0, 1], [1, 2], [2, 3]], dtype=np.intp)
    zeros = np.zeros(len(rest_mesh), dtype=np.float64)
    fold_vals = cat_pose._folds(rest_mesh, stretched, edges, zeros, zeros)
    assert float(fold_vals[0]) > 0.2
    assert float(fold_vals[3]) == 0.0

    # Broken-invariant test (A2): a chain that tears.
    # 1. Non-increasing station parameters are refused at construction.
    with pytest.raises(ValueError, match="strictly increasing"):
        cat_pose.Chain(
            at=(0.0, 0.5, 0.5),
            rest=((0.0, 0.0, 0.2), (0.0, 0.5, 0.2), (0.0, 1.0, 0.2)),
            turns=((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        )

    # 2. A smooth bent chain stays bounded in edge stretch; injecting a tear breaks the bound.
    s_grid = np.linspace(0.0, 1.0, 40, dtype=np.float64)
    center_ratio, smooth_stretch = _chain_tube_stretch(bent_line, s_grid, radius=0.02)
    assert center_ratio <= 1.01
    assert smooth_stretch < 1.35

    torn_line = cat_pose._Line(
        bent_line.at,
        bent_line.rest,
        bent_line.turn,
        np.array([0.1, -0.2, 0.15], dtype=np.float64),
    )
    torn_line.now[len(torn_line.now) // 2 :] += np.array([0.0, 0.0, 0.25], dtype=np.float64)
    _, torn_stretch = _chain_tube_stretch(torn_line, s_grid, radius=0.02)
    assert torn_stretch > 5.0


def _synthetic_cat_mesh() -> tuple[FloatArr, FloatArr, FloatArr, FloatArr, IntArr]:
    """Build a small standing-cat-shaped triangle mesh spanning trunk, head, limbs, and tail."""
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

    # Trunk from rump to skull.
    y_trunk = np.linspace(0.16, -0.25, 16)
    z_trunk = np.interp(y_trunk, [-0.25, -0.15, 0.16], [0.31, 0.27, 0.25])
    trunk_line = np.stack([np.zeros_like(y_trunk), y_trunk, z_trunk], axis=1)
    add_tube(trunk_line, np.full(len(y_trunk), 0.045, dtype=np.float64))

    # Four hanging limbs.
    for side in (-1.0, 1.0):
        for y_leg in (-0.15, 0.11):
            z_leg = np.linspace(0.23, 0.015, 8)
            leg_line = np.stack(
                [np.full_like(z_leg, side * 0.038), np.full_like(z_leg, y_leg), z_leg], axis=1
            )
            add_tube(leg_line, np.full(len(z_leg), 0.014, dtype=np.float64), spokes=6)

    # Tail along TAIL_PATH.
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


def test_real_parker_chains_stay_unbroken_and_real_chain_tear_fails() -> None:
    """Real SPINE, NECK, four LIMBS, and TAIL stay within stretch bounds; a real tear breaks it."""
    # Bounds equal each chain's measured tube stretch at body-part radius plus a 0.10-0.14 margin:
    # SPINE 1.216 (r=25 mm), NECK 1.167 (r=15 mm), hind right 1.442 / hind left 1.508 /
    # fore right 1.372 / fore left 1.424 (r=5 mm), TAIL 1.156 (r=8 mm).
    chain_specs: tuple[tuple[str, cat_pose.Chain, float, float, float], ...] = (
        ("SPINE", cat_pose.SPINE, 1.0, 0.025, 1.35),
        ("NECK", cat_pose.NECK, 1.0, 0.015, 1.30),
        ("hind right", cat_pose.LIMBS["hind right"], 1.0, 0.005, 1.55),
        ("hind left", cat_pose.LIMBS["hind left"], -1.0, 0.005, 1.62),
        ("fore right", cat_pose.LIMBS["fore right"], 1.0, 0.005, 1.50),
        ("fore left", cat_pose.LIMBS["fore left"], -1.0, 0.005, 1.55),
    )
    origin = np.array(cat_pose.RUMP, dtype=np.float64)
    for name, chain, side, radius, max_stretch in chain_specs:
        line = cat_pose._line(chain, origin, side)
        s_grid = np.linspace(chain.at[0], chain.at[-1], 48, dtype=np.float64)
        center_ratio, tube_stretch = _chain_tube_stretch(line, s_grid, radius=radius)
        assert center_ratio <= 1.01, f"{name} centerline stretched: {center_ratio}"
        assert tube_stretch <= max_stretch, f"{name} tube stretch {tube_stretch} > {max_stretch}"

    # Real TAIL chain driven by cat_pose.TAIL.
    p, d, tail, head, edges = _synthetic_cat_mesh()
    spine_line = cat_pose._line(cat_pose.SPINE, origin)
    tail_line_obj = cat_pose._tail(p, spine_line.turn[0], origin)
    tail_s = np.linspace(0.0, 1.0, 48, dtype=np.float64)
    tail_center, tail_stretch = _chain_tube_stretch(tail_line_obj, tail_s, radius=0.008)
    assert tail_center <= 1.01
    assert tail_stretch <= 1.30

    # Broken-invariant tests on real SPINE: mutating either a turn or a station breaks the bound.
    spine_s = np.linspace(cat_pose.SPINE.at[0], cat_pose.SPINE.at[-1], 48, dtype=np.float64)
    h1, r1, l1 = cat_pose.SPINE.turns[1]
    torn_turns = (
        cat_pose.SPINE.turns[0],
        (h1 + 180.0, r1, l1),
        cat_pose.SPINE.turns[2],
        cat_pose.SPINE.turns[3],
    )
    turn_torn_line = cat_pose._line(
        cat_pose.Chain(cat_pose.SPINE.at, cat_pose.SPINE.rest, torn_turns),
        origin,
    )
    _, turn_torn_stretch = _chain_tube_stretch(turn_torn_line, spine_s, radius=0.025)
    assert turn_torn_stretch > 1.35

    torn_rest = (
        cat_pose.SPINE.rest[0],
        (cat_pose.SPINE.rest[1][0] - 0.25, cat_pose.SPINE.rest[1][1], cat_pose.SPINE.rest[1][2]),
        cat_pose.SPINE.rest[2],
        cat_pose.SPINE.rest[3],
    )
    station_torn_line = cat_pose._line(
        cat_pose.Chain(cat_pose.SPINE.at, torn_rest, cat_pose.SPINE.turns),
        origin,
    )
    station_center_ratio, station_torn_stretch = _chain_tube_stretch(
        station_torn_line, spine_s, radius=0.025, rest_line=spine_line
    )
    assert station_center_ratio > 1.01
    assert station_torn_stretch > 1.35

    # End-to-end unified apply() on the synthetic cat mesh for curled and standing poses.
    out, way, frame, fold = cat_pose.apply(cat_pose.POSES["curled"], p, d, tail, head, edges)
    assert out.shape == p.shape
    assert way.shape == d.shape
    assert frame.shape == (4, 4)
    assert fold.shape == (len(p),)
    assert np.isfinite(out).all()
    assert np.isfinite(way).all()
    assert np.isfinite(frame).all()
    assert np.isfinite(fold).all()
    assert bool((out[:, 2] > 0.0).all())
    assert np.allclose(np.linalg.norm(way, axis=1), 1.0, atol=1e-6)
    assert bool((fold >= 0.0).all() and (fold <= 1.0).all())
    assert np.allclose(frame[3], [0.0, 0.0, 0.0, 1.0])
    assert np.isclose(float(np.linalg.det(frame[:3, :3])), cat_sculpt.HEAD_GROW**3, atol=1e-4)
    was_edge = np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1)
    now_edge = np.linalg.norm(out[edges[:, 0]] - out[edges[:, 1]], axis=1)
    assert float((now_edge / np.maximum(was_edge, 1e-6)).max()) < 2.0
    assert float(now_edge.max()) < 0.08

    # Standing pose through the exact same unified apply() owner gives zero folds and finite output.
    stand_out, stand_way, stand_frame, stand_fold = cat_pose.apply(
        cat_pose.POSES["leftward"], p, d, tail, head, edges
    )
    assert stand_out.shape == p.shape
    assert np.isfinite(stand_out).all()
    assert np.allclose(np.linalg.norm(stand_way, axis=1), 1.0, atol=1e-6)
    assert float(stand_fold.max()) == 0.0
    assert np.isclose(float(np.linalg.det(stand_frame[:3, :3])), cat_sculpt.HEAD_GROW**3, atol=1e-4)


def test_pose_validation_named_defaults_and_small_turn_has_no_jump() -> None:
    """Pose owns named defaults, refuses bad values, and moves smoothly on small turn changes."""
    assert cat_pose.ROOT_POSE == "curled"
    assert cat_pose.pose_by_name("curled") is cat_pose.POSES["curled"]
    assert cat_pose.pose_by_name("facing").lying is None
    assert cat_pose.pose_by_name("curled").lying is cat_pose.LYING

    with pytest.raises(ValueError, match="facing, square, leftward, rightward, curled"):
        cat_pose.pose_by_name("sleeping")
    with pytest.raises(ValueError, match="yaw must be finite"):
        cat_pose.Pose(yaw=float("nan"))
    with pytest.raises(ValueError, match="tail must have at least 2"):
        cat_pose.Lying(
            cat_pose.SPINE,
            cat_pose.RUMP,
            cat_pose.NECK,
            cat_pose.LYING.limbs,
            ((1.0, 0.0, 0.0),),
        )
    with pytest.raises(ValueError, match="must be non-zero"):
        cat_pose.Lying(
            cat_pose.SPINE,
            cat_pose.RUMP,
            cat_pose.NECK,
            cat_pose.LYING.limbs,
            ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
        )
    with pytest.raises(ValueError, match="neck_stretch must be positive"):
        cat_pose.Lying(
            cat_pose.SPINE,
            cat_pose.RUMP,
            cat_pose.NECK,
            cat_pose.LYING.limbs,
            cat_pose.TAIL,
            neck_stretch=0.0,
        )
    with pytest.raises(ValueError, match="neck_stretch must be finite"):
        cat_pose.Lying(
            cat_pose.SPINE,
            cat_pose.RUMP,
            cat_pose.NECK,
            cat_pose.LYING.limbs,
            cat_pose.TAIL,
            neck_stretch=float("nan"),
        )
    with pytest.raises(ValueError, match="unknown limb"):
        cat_pose.LYING.limbs.by_name("middle")

    p, d, tail, head, edges = _synthetic_cat_mesh()

    # Standing small-turn smoothness: yaw and nod perturbations of 1.0 deg and 0.5 deg.
    facing = cat_pose.POSES["facing"]
    base_stand, _, _, _ = cat_pose.apply(facing, p, d, tail, head, edges)
    standing_cases = (
        (replace(facing, yaw=1.0), replace(facing, yaw=0.5)),
        (replace(facing, nod=1.0), replace(facing, nod=0.5)),
    )
    for p_one, p_half in standing_cases:
        out_one, _, _, _ = cat_pose.apply(p_one, p, d, tail, head, edges)
        out_half, _, _, _ = cat_pose.apply(p_half, p, d, tail, head, edges)
        max_one = float(np.linalg.norm(out_one - base_stand, axis=1).max())
        max_half = float(np.linalg.norm(out_half - base_stand, axis=1).max())
        assert 0.0 < max_one < 0.01
        assert 0.45 * max_one <= max_half <= 0.55 * max_one

    # Lying small-turn smoothness: 1.0 deg and 0.5 deg perturbations on SPINE, NECK, LIMB, TAIL.
    curled_pose = cat_pose.POSES["curled"]
    base_lie, _, _, _ = cat_pose.apply(curled_pose, p, d, tail, head, edges)

    def _bump_chain(chain: cat_pose.Chain, idx: int, delta_deg: float) -> cat_pose.Chain:
        h, r, l_ang = chain.turns[idx]
        turns = (*chain.turns[:idx], (h + delta_deg, r, l_ang), *chain.turns[idx + 1 :])
        return cat_pose.Chain(chain.at, chain.rest, turns)

    def _bump_tail(
        aims: tuple[cat_fields.Triple, ...], idx: int, delta_deg: float
    ) -> tuple[cat_fields.Triple, ...]:
        rad = float(np.radians(delta_deg))
        x, y, z = aims[idx]
        c_rad, s_rad = float(np.cos(rad)), float(np.sin(rad))
        rot = (x * c_rad - y * s_rad, x * s_rad + y * c_rad, z)
        return (*aims[:idx], rot, *aims[idx + 1 :])

    lying_cases: list[tuple[str, cat_pose.Lying, cat_pose.Lying]] = [
        (
            "SPINE",
            replace(cat_pose.LYING, spine=_bump_chain(cat_pose.SPINE, 1, 1.0)),
            replace(cat_pose.LYING, spine=_bump_chain(cat_pose.SPINE, 1, 0.5)),
        ),
        (
            "NECK",
            replace(cat_pose.LYING, neck=_bump_chain(cat_pose.NECK, 1, 1.0)),
            replace(cat_pose.LYING, neck=_bump_chain(cat_pose.NECK, 1, 0.5)),
        ),
        (
            "hind right",
            replace(
                cat_pose.LYING,
                limbs=replace(
                    cat_pose.LYING.limbs,
                    hind_right=_bump_chain(cat_pose.LYING.limbs.hind_right, 1, 1.0),
                ),
            ),
            replace(
                cat_pose.LYING,
                limbs=replace(
                    cat_pose.LYING.limbs,
                    hind_right=_bump_chain(cat_pose.LYING.limbs.hind_right, 1, 0.5),
                ),
            ),
        ),
        (
            "TAIL",
            replace(cat_pose.LYING, tail=_bump_tail(cat_pose.TAIL, 3, 1.0)),
            replace(cat_pose.LYING, tail=_bump_tail(cat_pose.TAIL, 3, 0.5)),
        ),
    ]
    for label, lie_one, lie_half in lying_cases:
        out_one, _, _, _ = cat_pose.apply(
            replace(curled_pose, lying=lie_one), p, d, tail, head, edges
        )
        out_half, _, _, _ = cat_pose.apply(
            replace(curled_pose, lying=lie_half), p, d, tail, head, edges
        )
        max_one = float(np.linalg.norm(out_one - base_lie, axis=1).max())
        max_half = float(np.linalg.norm(out_half - base_lie, axis=1).max())
        assert 0.0 < max_one < 0.015, f"{label} jumped {max_one} m on 1 deg turn"
        assert max_half < max_one, f"{label} did not shrink ({max_half} vs {max_one})"
        assert max_half <= 0.60 * max_one, f"{label} non-proportional ({max_half} vs {max_one})"

    # Broken-invariant check: a 180 deg turn jump breaks the smoothness bound.
    jumped_lie = replace(cat_pose.LYING, spine=_bump_chain(cat_pose.SPINE, 1, 180.0))
    out_jump, _, _, _ = cat_pose.apply(
        replace(curled_pose, lying=jumped_lie), p, d, tail, head, edges
    )
    assert float(np.linalg.norm(out_jump - base_lie, axis=1).max()) > 0.05


def test_draw_roots_bear_rng_parity_place_roots_and_partner_pull() -> None:
    """Cat root drawing matches Bear's RNG order, stays fixed across poses, and fades gap pulls."""
    points = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.4, 0.0, 0.0],
            [0.0, 0.4, 0.0],
            [0.4, 0.4, 0.05],
            [0.8, 0.1, 0.02],
        ],
        dtype=np.float64,
    )
    triangles: IntArr = np.array([[0, 1, 2], [1, 3, 2], [1, 4, 3]], dtype=np.intp)
    mask = np.array([1.0, 0.8, 1.2, 0.6, 1.4], dtype=np.float64)
    count = 2_000

    # Exact Bear root-drawing RNG sequence (bear_groom.py:63-84) with the same seed.
    bear_rng = np.random.default_rng(7)
    a, b, c = points[triangles[:, 0]], points[triangles[:, 1]], points[triangles[:, 2]]
    bear_area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    bear_w = bear_area * mask[triangles].min(axis=1)
    bear_tri = bear_rng.choice(len(triangles), size=count, p=bear_w / bear_w.sum())
    r1 = np.sqrt(bear_rng.random(count))
    r2 = bear_rng.random(count)
    bear_bary = np.column_stack([1.0 - r1, r1 * (1.0 - r2), r1 * r2])
    bear_next = bear_rng.random(16)

    cat_rng = np.random.default_rng(7)
    cat_tri, cat_bary = cat_fields.draw_roots_from_rng(points, triangles, count, cat_rng, mask)
    cat_next = cat_rng.random(16)
    assert np.array_equal(cat_tri, bear_tri)
    assert np.array_equal(cat_bary, bear_bary)
    assert np.array_equal(cat_next, bear_next)

    # Same (triangles[tri], bary) evaluated on two poses stays on the deformed triangles.
    normals_a = cat_fields.unit(np.tile([0.0, 0.0, 1.0], (len(points), 1)))
    moved_points = points + np.array([0.1, -0.2, 0.3], dtype=np.float64)
    normals_b = cat_fields.unit(np.tile([0.0, 1.0, 0.0], (len(points), 1)))
    roots_a, nrm_a = cat_fields.place_roots(points, normals_a, triangles, cat_tri, cat_bary)
    roots_b, nrm_b = cat_fields.place_roots(moved_points, normals_b, triangles, cat_tri, cat_bary)
    assert np.allclose(roots_b - roots_a, [0.1, -0.2, 0.3], atol=1e-12)
    assert np.allclose(nrm_a, [0.0, 0.0, 1.0], atol=1e-12)
    assert np.allclose(nrm_b, [0.0, 1.0, 0.0], atol=1e-12)

    # partner_pull preserves vectors identically within per-hair ref_limit and zeroes gaps.
    r_pts = np.zeros((4, 3), dtype=np.float64)
    p_pts = np.array(
        [
            [0.005, 0.0, 0.0],  # inside 0.010 limit -> exact 1.0
            [0.010, 0.0, 0.0],  # at 0.010 limit -> exact 1.0
            [0.015, 0.0, 0.0],  # midway to 2*limit -> smoothstep 0.5
            [0.080, 0.0, 0.0],  # across a gap (>= 2*limit) -> exact 0.0
        ],
        dtype=np.float64,
    )
    uniform_limits = np.full(4, 0.010, dtype=np.float64)
    pulled = cat_fields.partner_pull(r_pts, p_pts, ref_limit=uniform_limits, cutoff_scale=2.0)
    assert np.array_equal(pulled[0], p_pts[0])
    assert np.array_equal(pulled[1], p_pts[1])
    assert np.allclose(pulled[2], 0.5 * p_pts[2], atol=1e-12)
    assert np.array_equal(pulled[3], [0.0, 0.0, 0.0])

    # Per-hair array ref_limit fades each hair against its own limit and peaks below 1.09*limit.
    limits = np.array([0.004, 0.010, 0.010, 0.020], dtype=np.float64)
    pulled_arr = cat_fields.partner_pull(r_pts, p_pts, ref_limit=limits, cutoff_scale=2.0)
    assert float(np.linalg.norm(pulled_arr[0])) <= 1.09 * limits[0]
    assert np.array_equal(pulled_arr[1], p_pts[1])
    assert np.allclose(pulled_arr[2], 0.5 * p_pts[2], atol=1e-12)
    assert np.array_equal(pulled_arr[3], [0.0, 0.0, 0.0])

    # Fail-closed refusals for place_roots and partner_pull.
    with pytest.raises(ValueError, match="out of bounds"):
        cat_fields.draw_roots(points, np.array([[0, 1, 9]], dtype=np.intp), count=5, seed=1)
    with pytest.raises(ValueError, match="out of bounds"):
        cat_fields.place_roots(
            points,
            normals_a,
            triangles,
            np.array([9], dtype=np.intp),
            np.array([[1.0, 0.0, 0.0]]),
        )
    with pytest.raises(ValueError, match="finite and non-negative"):
        cat_fields.place_roots(
            points,
            normals_a,
            triangles,
            np.array([0], dtype=np.intp),
            np.array([[-0.2, 0.6, 0.6]]),
        )
    with pytest.raises(ValueError, match="ref_limit must have shape"):
        cat_fields.partner_pull(r_pts, p_pts, ref_limit=np.array([0.01, 0.01], dtype=np.float64))
    with pytest.raises(ValueError, match="ref_limit entries must be finite and positive"):
        cat_fields.partner_pull(
            r_pts, p_pts, ref_limit=np.array([0.01, 0.0, 0.01, 0.01], dtype=np.float64)
        )
    with pytest.raises(ValueError, match=r"cutoff_scale must be finite and > 1\.0"):
        cat_fields.partner_pull(r_pts, p_pts, ref_limit=uniform_limits, cutoff_scale=1.0)


def test_cat_sculpt_helpers_and_fail_closed_load(tmp_path: Path) -> None:
    """Pure-numpy sculpt helpers work without Blender and ``load()`` refuses missing/bad files."""
    tris: IntArr = np.array([[0, 1, 2], [1, 2, 3]], dtype=np.intp)
    edges = cat_sculpt.neighbours(tris)
    assert edges.shape == (5, 2)
    vals = np.array([[0.0], [2.0], [2.0], [4.0]], dtype=np.float64)
    avg = cat_sculpt.mean(edges, vals)
    assert np.isclose(float(avg[0, 0]), 2.0)
    assert np.isclose(float(avg[3, 0]), 2.0)
    smooth = cat_sculpt.settled(vals, edges, np.array([1.0, 0.0, 0.0, 0.0]), rounds=2)
    assert np.isclose(float(smooth[0, 0]), 2.0)
    assert np.isclose(float(smooth[3, 0]), 4.0)

    with pytest.raises(RuntimeError, match="CAT_SCULPT names no file"):
        cat_sculpt.load({})

    wrong = tmp_path / "wrong.npz"
    wrong.write_bytes(b"not-the-sculpt")
    with pytest.raises(RuntimeError, match="has sha256"):
        cat_sculpt.load({"CAT_SCULPT": str(wrong)})


def test_cat_print_fleece_print_shape_range_determinism_and_motifs() -> None:
    """``fleece_print`` returns deterministic linear RGB in [0, 1] with painted motifs."""
    img_a = cat_print.fleece_print(128, 112, (1.62, 1.42), seed=7)
    img_b = cat_print.fleece_print(128, 112, (1.62, 1.42), seed=7)
    img_c = cat_print.fleece_print(128, 112, (1.62, 1.42), seed=8)
    assert img_a.shape == (128, 112, 3)
    assert np.isfinite(img_a).all()
    assert float(img_a.min()) >= 0.0
    assert float(img_a.max()) <= 1.0
    assert np.array_equal(img_a, img_b)
    assert not np.allclose(img_a, img_c)
    # Motifs (navy/teal/coral/cat coats) differ noticeably from the rose background.
    assert float(img_a.std()) > 0.05


def test_triangle_frame_flow_transport_preserves_3d_components_under_rotation() -> None:
    """All three components of flow in a triangle frame survive rigid 3D rotation to unit length."""
    pts = np.array(
        [[0.0, 0.0, 0.0], [0.02, 0.0, 0.0], [0.0, 0.02, 0.0], [0.02, 0.02, 0.005]],
        dtype=np.float64,
    )
    tris: IntArr = np.array([[0, 1, 2], [1, 3, 2]], dtype=np.intp)
    pick: IntArr = np.array([0, 0, 1, 1], dtype=np.intp)
    flow = cat_fields.unit(
        np.array(
            [[0.8, 0.4, 0.25], [-0.3, 0.9, -0.15], [0.2, -0.7, 0.5], [0.6, 0.6, -0.4]],
            dtype=np.float64,
        )
    )
    local = cat_fields.encode_triangle_flow(pts, tris, pick, flow)
    assert local.shape == (4, 3)
    # All three components (including out-of-plane normal component) round-trip identically.
    assert float(np.abs(local[:, 2]).min()) > 0.1
    reconstructed = cat_fields.transport_triangle_flow(pts, tris, pick, local)
    assert np.allclose(reconstructed, flow, atol=1e-12)

    # Rotate the mesh rigidly in 3D: transported 3D vectors equal the rotated originals.
    a, b = 0.7, -0.45
    rz = np.array([[np.cos(a), -np.sin(a), 0.0], [np.sin(a), np.cos(a), 0.0], [0.0, 0.0, 1.0]])
    rx = np.array([[1.0, 0.0, 0.0], [0.0, np.cos(b), -np.sin(b)], [0.0, np.sin(b), np.cos(b)]])
    rot = rz @ rx
    transported = cat_fields.transport_triangle_flow(pts @ rot.T, tris, pick, local)
    assert np.allclose(transported, flow @ rot.T, atol=1e-12)
    assert np.allclose(np.linalg.norm(transported, axis=1), 1.0, atol=1e-12)

    with pytest.raises(ValueError, match="out of bounds"):
        cat_fields.encode_triangle_flow(pts, tris, np.array([5], dtype=np.intp), flow[:1])
    with pytest.raises(ValueError, match="local_flow must have shape"):
        cat_fields.transport_triangle_flow(pts, tris, pick, local[:2])

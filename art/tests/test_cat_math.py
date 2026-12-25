"""Pure-numpy tests for ``cat_fields``, ``cat_pose``, ``cat_sculpt``, ``cat_print``, and roots."""

from __future__ import annotations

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


def _max_chain_stretch(line: cat_pose._Line, s_grid: FloatArr, ring: FloatArr) -> float:
    """Measure the worst edge-length ratio across stations carried by ``line``."""
    rings = len(s_grid)
    spokes = len(ring)
    s_all = np.repeat(s_grid, spokes)
    base_y = np.repeat(np.interp(s_grid, line.at, line.rest[:, 1]), spokes)
    pts = np.tile(ring, (rings, 1))
    pts[:, 1] += base_y
    dirs = np.tile(np.array([[0.0, 1.0, 0.0]], dtype=np.float64), (len(pts), 1))
    moved, _ = line.carry(s_all, pts, dirs)
    rest_grid = pts.reshape(rings, spokes, 3)
    moved_grid = moved.reshape(rings, spokes, 3)
    was = np.linalg.norm(np.diff(rest_grid, axis=0), axis=-1)
    now = np.linalg.norm(np.diff(moved_grid, axis=0), axis=-1)
    ratios = now / np.maximum(was, 1e-9)
    return float(ratios.max())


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
    bad_chain = cat_pose.Chain(
        at=(0.0, 0.5, 0.5),
        rest=((0.0, 0.0, 0.2), (0.0, 0.5, 0.2), (0.0, 1.0, 0.2)),
        turns=((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    )
    with pytest.raises(ValueError, match="strictly increasing"):
        cat_pose._line(bad_chain, np.zeros(3, dtype=np.float64))

    # 2. A smooth bent chain stays bounded in edge stretch; injecting a tear breaks the bound.
    s_grid = np.linspace(0.0, 1.0, 40, dtype=np.float64)
    smooth_stretch = _max_chain_stretch(bent_line, s_grid, ring)
    assert smooth_stretch < 1.35

    torn_line = cat_pose._Line(
        bent_line.at, bent_line.rest, bent_line.turn, np.array([0.1, -0.2, 0.15], dtype=np.float64)
    )
    torn_line.now[len(torn_line.now) // 2 :] += np.array([0.0, 0.0, 0.25], dtype=np.float64)
    torn_stretch = _max_chain_stretch(torn_line, s_grid, ring)
    assert torn_stretch > 5.0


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

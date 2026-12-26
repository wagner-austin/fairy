"""Tests for ``cat_visibility`` solid camera z-buffer occlusion."""

from __future__ import annotations

from dataclasses import replace

import cat_motion
import cat_visibility
import numpy as np
from numpy.typing import NDArray

FloatArr = NDArray[np.float64]
IntArr = NDArray[np.intp]


def _ray_quad(
    camera: cat_motion.RoomCamera,
    target_pts: FloatArr,
    pull_m: float = 0.04,
) -> tuple[FloatArr, IntArr]:
    """Place a solid 2-triangle quad ``pull_m`` in front of ``target_pts`` along camera rays."""
    eye_local = np.array(camera.eye, dtype=np.float64) - np.array(camera.seat, dtype=np.float64)
    ray = eye_local - target_pts
    ray_u = ray / np.linalg.norm(ray, axis=1, keepdims=True)
    front = target_pts + ray_u * pull_m
    tris = np.array([[0, 1, 2], [1, 3, 2]], dtype=np.intp)
    return front, tris


def test_solid_zbuf_hides_behind_large_quad_with_zero_holes_and_rejects_blind_camera() -> None:
    """Large single-quad occluders rasterize solidly with no pixel gaps; turned-away sees 0."""
    cam = cat_motion.room_camera()
    # Two small triangles side by side (left at x=0.0, right at x=0.025).
    cat_pts = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.002, 0.0, 0.0],
            [0.0, 0.002, 0.0],
            [0.025, 0.0, 0.0],
            [0.027, 0.0, 0.0],
            [0.025, 0.002, 0.0],
        ],
        dtype=np.float64,
    )
    cat_tris = np.array([[0, 1, 2], [3, 4, 5]], dtype=np.intp)
    probes = np.array([[0.0006, 0.0006, 0.0], [0.0256, 0.0006, 0.0]], dtype=np.float64)

    zbuf_open = cat_visibility.build_visibility_zbuf(cat_pts, cat_tris, cam)
    assert cat_visibility.points_seen_by_camera(probes, zbuf_open, cam).tolist() == [True, True]

    # One large 2-triangle quad (~100 px across!) placed strictly in front of the left triangle.
    left_box = np.array(
        [
            [-0.006, -0.006, -0.006],
            [0.008, -0.006, -0.006],
            [-0.006, 0.008, 0.006],
            [0.008, 0.008, 0.006],
        ],
        dtype=np.float64,
    )
    occ_pts, occ_tris = _ray_quad(cam, left_box, pull_m=0.05)
    zbuf_occ = cat_visibility.build_visibility_zbuf(
        cat_pts, cat_tris, cam, occluders=((occ_pts, occ_tris),)
    )
    assert cat_visibility.points_seen_by_camera(probes, zbuf_occ, cam).tolist() == [False, True]

    # Turned-away camera produces an empty z-buffer and sees nothing.
    away_cam = replace(cam, look=(0.0, -5.0, 1.10))
    zbuf_away = cat_visibility.build_visibility_zbuf(cat_pts, cat_tris, away_cam)
    assert zbuf_away.depth.size == 0
    assert cat_visibility.points_seen_by_camera(probes, zbuf_away, away_cam).tolist() == [
        False,
        False,
    ]

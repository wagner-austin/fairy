"""Solid camera z-buffer visibility for cat comb-gate measurements (no fleece credit)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from cat_fields import BoolField, Field, IntField, unit
from cat_motion import RoomCamera

#: Depth tolerance in metres for visibility z-buffer comparisons.
VISIBILITY_DEPTH_TOL_M: Final[float] = 0.003

#: Triangle screen-span cutoffs in pixels for fast barycentric vs exact bbox rasterization.
_SMALL_SPAN_PX: Final[float] = 3.0
_MEDIUM_SPAN_PX: Final[float] = 8.0


def _bary_grid(steps: int) -> tuple[tuple[float, float, float], ...]:
    inv = 1.0 / steps
    return tuple(
        (i * inv, j * inv, (steps - i - j) * inv)
        for i in range(steps + 1)
        for j in range(steps + 1 - i)
    )


_BARY_SMALL: Final[tuple[tuple[float, float, float], ...]] = _bary_grid(5)
_BARY_MEDIUM: Final[tuple[tuple[float, float, float], ...]] = _bary_grid(12)


@dataclass(frozen=True)
class VisibilityBuffer:
    """Cropped camera z-buffer built from posed cat skin and solid pad backing (no fleece)."""

    left: int
    top: int
    depth: Field  # (ch, cw) camera-forward depths in metres; empty (0, 0) if nothing in view


def _camera_axes(camera: RoomCamera) -> tuple[Field, Field, Field, Field, Field, float]:
    eye = np.array(camera.eye, dtype=np.float64)
    look = np.array(camera.look, dtype=np.float64)
    seat = np.array(camera.seat, dtype=np.float64)
    fwd = unit((look - eye)[None])[0]
    right = unit(np.cross(fwd, np.array([0.0, 0.0, 1.0], dtype=np.float64))[None])[0]
    up = np.cross(right, fwd)
    fx = camera.width * (camera.lens_mm / camera.sensor_mm)
    return eye, seat, fwd, right, up, fx


def _project_uvz(pts_local: Field, camera: RoomCamera) -> tuple[Field, Field, Field]:
    eye, seat, fwd, right, up, fx = _camera_axes(camera)
    rel = pts_local + seat - eye
    z = np.asarray(rel @ fwd, dtype=np.float64)
    safe_z = np.where(z > 1e-4, z, 1.0)
    u = np.asarray(camera.width / 2.0 + fx * ((rel @ right) / safe_z), dtype=np.float64)
    v = np.asarray(camera.height / 2.0 - fx * ((rel @ up) / safe_z), dtype=np.float64)
    return u, v, z


def _raster_barycentric(
    buf: Field,
    u0: Field,
    u1: Field,
    u2: Field,
    v0: Field,
    v1: Field,
    v2: Field,
    z0: Field,
    z1: Field,
    z2: Field,
    samples: tuple[tuple[float, float, float], ...],
) -> None:
    ch, cw = buf.shape
    iz0, iz1, iz2 = 1.0 / z0, 1.0 / z1, 1.0 / z2
    for a, b, c in samples:
        uu = np.rint(a * u0 + b * u1 + c * u2).astype(np.intp)
        vv = np.rint(a * v0 + b * v1 + c * v2).astype(np.intp)
        zz = 1.0 / (a * iz0 + b * iz1 + c * iz2)
        mask = (uu >= 0) & (uu < cw) & (vv >= 0) & (vv < ch)
        if bool(mask.any()):
            np.minimum.at(buf, (vv[mask], uu[mask]), zz[mask])


def _raster_exact_bbox(
    buf: Field,
    u0: float,
    u1: float,
    u2: float,
    v0: float,
    v1: float,
    v2: float,
    z0: float,
    z1: float,
    z2: float,
) -> None:
    denom = (v1 - v2) * (u0 - u2) + (u2 - u1) * (v0 - v2)
    if abs(denom) < 1e-9:
        return
    ch, cw = buf.shape
    u_lo = max(0, math.floor(min(u0, u1, u2)))
    u_hi = min(cw - 1, math.ceil(max(u0, u1, u2)))
    v_lo = max(0, math.floor(min(v0, v1, v2)))
    v_hi = min(ch - 1, math.ceil(max(v0, v1, v2)))
    if u_lo > u_hi or v_lo > v_hi:
        return
    uu = np.arange(u_lo, u_hi + 1, dtype=np.float64)[None, :]
    vv = np.arange(v_lo, v_hi + 1, dtype=np.float64)[:, None]
    w0 = ((v1 - v2) * (uu - u2) + (u2 - u1) * (vv - v2)) / denom
    w1 = ((v2 - v0) * (uu - u2) + (u0 - u2) * (vv - v2)) / denom
    w2 = 1.0 - w0 - w1
    inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
    if not bool(inside.any()):
        return
    inv_z = w0 / z0 + w1 / z1 + w2 / z2
    zz = 1.0 / np.maximum(inv_z, 1e-12)
    sub = buf[v_lo : v_hi + 1, u_lo : u_hi + 1]
    sub[inside] = np.minimum(sub[inside], zz[inside])


def _raster_triangles(
    buf: Field,
    left: int,
    top: int,
    pts_local: Field,
    triangles: IntField,
    camera: RoomCamera,
) -> None:
    ch, cw = buf.shape
    u, v, z = _project_uvz(pts_local, camera)
    u = u - left
    v = v - top
    z0, z1, z2 = z[triangles[:, 0]], z[triangles[:, 1]], z[triangles[:, 2]]
    in_front = (z0 > 1e-4) & (z1 > 1e-4) & (z2 > 1e-4)
    if not bool(in_front.any()):
        return
    tris = triangles[in_front]
    u0, u1, u2 = u[tris[:, 0]], u[tris[:, 1]], u[tris[:, 2]]
    v0, v1, v2 = v[tris[:, 0]], v[tris[:, 1]], v[tris[:, 2]]
    z0, z1, z2 = z[tris[:, 0]], z[tris[:, 1]], z[tris[:, 2]]
    u_lo = np.minimum(np.minimum(u0, u1), u2)
    u_hi = np.maximum(np.maximum(u0, u1), u2)
    v_lo = np.minimum(np.minimum(v0, v1), v2)
    v_hi = np.maximum(np.maximum(v0, v1), v2)
    on_screen = (u_hi >= 0.0) & (u_lo < cw) & (v_hi >= 0.0) & (v_lo < ch)
    if not bool(on_screen.any()):
        return
    u0, u1, u2 = u0[on_screen], u1[on_screen], u2[on_screen]
    v0, v1, v2 = v0[on_screen], v1[on_screen], v2[on_screen]
    z0, z1, z2 = z0[on_screen], z1[on_screen], z2[on_screen]
    span = np.maximum(u_hi[on_screen] - u_lo[on_screen], v_hi[on_screen] - v_lo[on_screen])

    small = span <= _SMALL_SPAN_PX
    if bool(small.any()):
        _raster_barycentric(
            buf,
            u0[small],
            u1[small],
            u2[small],
            v0[small],
            v1[small],
            v2[small],
            z0[small],
            z1[small],
            z2[small],
            _BARY_SMALL,
        )
    medium = (~small) & (span <= _MEDIUM_SPAN_PX)
    if bool(medium.any()):
        _raster_barycentric(
            buf,
            u0[medium],
            u1[medium],
            u2[medium],
            v0[medium],
            v1[medium],
            v2[medium],
            z0[medium],
            z1[medium],
            z2[medium],
            _BARY_MEDIUM,
        )
    for idx in np.flatnonzero(span > _MEDIUM_SPAN_PX):
        _raster_exact_bbox(
            buf,
            float(u0[idx]),
            float(u1[idx]),
            float(u2[idx]),
            float(v0[idx]),
            float(v1[idx]),
            float(v2[idx]),
            float(z0[idx]),
            float(z1[idx]),
            float(z2[idx]),
        )


def build_visibility_zbuf(
    cat_points: Field,
    cat_triangles: IntField,
    camera: RoomCamera,
    *,
    occluders: Sequence[tuple[Field, IntField]] = (),
) -> VisibilityBuffer:
    """Build a cropped camera depth buffer over ``cat_points`` plus solid ``occluders``."""
    u, v, z = _project_uvz(cat_points, camera)
    valid = (z > 1e-4) & (u >= 0.0) & (u < camera.width) & (v >= 0.0) & (v < camera.height)
    if not bool(valid.any()):
        return VisibilityBuffer(0, 0, np.empty((0, 0), dtype=np.float64))
    margin = 32
    left = max(0, int(np.floor(u[valid].min())) - margin)
    top = max(0, int(np.floor(v[valid].min())) - margin)
    right = min(camera.width, int(np.ceil(u[valid].max())) + margin)
    bottom = min(camera.height, int(np.ceil(v[valid].max())) + margin)
    buf = np.full((bottom - top, right - left), np.inf, dtype=np.float64)
    _raster_triangles(buf, left, top, cat_points, cat_triangles, camera)
    for occ_pts, occ_tris in occluders:
        _raster_triangles(buf, left, top, occ_pts, occ_tris, camera)
    return VisibilityBuffer(left, top, buf)


def points_seen_by_camera(
    points_local: Field,
    zbuf: VisibilityBuffer,
    camera: RoomCamera,
    *,
    tol_m: float = VISIBILITY_DEPTH_TOL_M,
) -> BoolField:
    """Return True for each 3D cat-local point in front of ``camera`` and unoccluded in ``zbuf``."""
    ch, cw = zbuf.depth.shape
    if ch == 0 or cw == 0:
        return np.zeros(len(points_local), dtype=np.bool_)
    u, v, z = _project_uvz(points_local, camera)
    ui = np.rint(u).astype(np.intp) - zbuf.left
    vi = np.rint(v).astype(np.intp) - zbuf.top
    inside = (z > 1e-4) & (ui >= 0) & (ui < cw) & (vi >= 0) & (vi < ch)
    seen = np.zeros(len(points_local), dtype=np.bool_)
    idx = np.flatnonzero(inside)
    if len(idx):
        seen[idx] = z[idx] <= zbuf.depth[vi[idx], ui[idx]] + tol_m
    return seen

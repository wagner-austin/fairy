"""Small vector and surface-sampling tools on numpy arrays shared by the cat and her room."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

Field = NDArray[np.float64]
IntField = NDArray[np.intp]
BoolField = NDArray[np.bool_]
Triple = tuple[float, float, float]


def unit(v: Field) -> Field:
    """Normalise the last axis."""
    norms = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.asarray(v / np.maximum(norms, 1e-9), dtype=np.float64)


def ramp(x: Field, low: float | Field, high: float | Field) -> Field:
    """Smooth step from ``low`` to ``high``; reversed bounds fall instead of rise."""
    t = np.clip((x - low) / (high - low), 0.0, 1.0)
    return np.asarray(t * t * (3.0 - 2.0 * t), dtype=np.float64)


def waves(p: Field, seed: int, size: float, count: int = 18) -> Field:
    """Smooth scalar noise of feature ``size`` in metres with about unit spread."""
    rng = np.random.default_rng(seed)
    w = rng.normal(size=(count, 3))
    w *= (
        (2.0 * np.pi / size)
        * rng.uniform(0.6, 1.4, (count, 1))
        / np.linalg.norm(w, axis=1, keepdims=True)
    )
    phase = p @ w.T + rng.uniform(0.0, 2.0 * np.pi, count)
    return np.asarray(np.cos(phase) @ rng.normal(size=count) * math.sqrt(2.0 / count), np.float64)


def near_mean(p: Field, values: Field, weight: Field, reach: float) -> Field:
    """Weighted mean of ``values`` in a soft ball of radius ``reach`` round each point."""
    cell = reach / 2.0
    q = (p - p.min(axis=0)) / cell + 4.0
    size = np.ceil(q.max(axis=0)).astype(np.intp) + 5
    low = q.astype(np.intp)
    part = q - low
    dims = (int(size[0]), int(size[1]), int(size[2]))
    total_cells = dims[0] * dims[1] * dims[2]
    corners: list[tuple[IntField, Field]] = []
    for cx in (0, 1):
        for cy in (0, 1):
            for cz in (0, 1):
                corner = np.array([cx, cy, cz], dtype=np.intp)
                share = np.prod(np.where(corner, part, 1.0 - part), axis=1)
                coords = low + corner
                flat_idx = (coords[:, 0] * dims[1] + coords[:, 1]) * dims[2] + coords[:, 2]
                corners.append((np.asarray(flat_idx, dtype=np.intp), np.asarray(share, np.float64)))
    bell = np.exp(-0.5 * (np.arange(-4, 5, dtype=np.float64) / 2.0) ** 2)

    def spread(amount: Field) -> Field:
        grid = np.zeros(total_cells, dtype=np.float64)
        for at, share in corners:
            grid = grid + np.bincount(at, weights=amount * share, minlength=total_cells)
        grid3 = grid.reshape(dims)
        for axis in range(3):
            blurred = np.zeros_like(grid3)
            for k, b in enumerate(bell):
                blurred = blurred + float(b) * np.roll(grid3, k - 4, axis)
            grid3 = blurred
        flat_grid = grid3.ravel()
        out = np.zeros(len(p), dtype=np.float64)
        for at, share in corners:
            out = out + flat_grid[at] * share
        return out

    return np.asarray(spread(values * weight) / np.maximum(spread(weight), 1e-12), dtype=np.float64)


def curve(points: Field, at: Field) -> Field:
    """Catmull-Rom through ``points`` at parameters counted in points."""
    ends = np.concatenate(
        [2.0 * points[:1] - points[1:2], points, 2.0 * points[-1:] - points[-2:-1]]
    )
    i = np.minimum(at.astype(np.intp), len(points) - 2)
    t = (at - i)[:, None]
    a: Field = np.asarray(ends[i], dtype=np.float64)
    b: Field = np.asarray(ends[i + 1], dtype=np.float64)
    c: Field = np.asarray(ends[i + 2], dtype=np.float64)
    d: Field = np.asarray(ends[i + 3], dtype=np.float64)
    square = 2.0 * a - 5.0 * b + 4.0 * c - d
    cube = 3.0 * b - a - 3.0 * c + d
    return np.asarray(0.5 * (2.0 * b + (c - a) * t + square * t**2 + cube * t**3), dtype=np.float64)


def draw_roots_from_rng(
    points: Field,
    triangles: IntField,
    count: int,
    rng: np.random.Generator,
    weight: Field | None = None,
) -> tuple[IntField, Field]:
    """Draw ``count`` area-weighted triangle indices and uniform barycentrics from ``rng``.

    Matches the exact RNG draw order of ``bear_groom.Groom`` and ``cat_fibres.scatter``:
    ``rng.choice`` over area-weighted triangles, then ``sqrt(rng.random)`` and ``rng.random``.
    """
    if count <= 0:
        raise ValueError(f"root count must be positive, got {count}")
    if triangles.ndim != 2 or triangles.shape[1] != 3 or len(triangles) == 0:
        raise ValueError(f"triangles must have shape (nt, 3) with nt > 0, got {triangles.shape}")
    if int(triangles.min()) < 0 or int(triangles.max()) >= len(points):
        raise ValueError(f"triangle vertex index out of bounds for {len(points)} points")
    a = points[triangles[:, 0]]
    b = points[triangles[:, 1]]
    c = points[triangles[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if weight is not None:
        if len(weight) != len(points):
            raise ValueError(
                f"vertex weight length {len(weight)} does not match points length {len(points)}"
            )
        if bool((weight < 0.0).any()):
            raise ValueError("vertex weights must be non-negative")
        area = area * weight[triangles].min(axis=1)
    total = float(area.sum())
    if not math.isfinite(total) or total <= 0.0:
        raise ValueError("surface has zero positive weighted area")
    pick = np.asarray(rng.choice(len(triangles), size=count, p=area / total), dtype=np.intp)
    r1 = np.sqrt(rng.random(count))
    r2 = rng.random(count)
    bary = np.column_stack([1.0 - r1, r1 * (1.0 - r2), r1 * r2])
    return pick, np.asarray(bary, dtype=np.float64)


def draw_roots(
    points: Field,
    triangles: IntField,
    count: int,
    seed: int,
    weight: Field | None = None,
) -> tuple[IntField, Field]:
    """Draw ``count`` area-weighted triangle indices and uniform barycentric weights."""
    return draw_roots_from_rng(points, triangles, count, np.random.default_rng(seed), weight)


def place_roots(
    points: Field,
    normals: Field,
    triangles: IntField,
    pick: IntField,
    bary: Field,
) -> tuple[Field, Field]:
    """Evaluate fixed ``(triangles[pick], bary)`` roots and unit normals on any posed mesh."""
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError(f"points must have shape (nv, 3), got {points.shape}")
    if normals.shape != points.shape:
        raise ValueError(f"normals shape {normals.shape} does not match points {points.shape}")
    if triangles.ndim != 2 or triangles.shape[1] != 3 or len(triangles) == 0:
        raise ValueError(f"triangles must have shape (nt, 3) with nt > 0, got {triangles.shape}")
    if pick.ndim != 1 or len(pick) == 0:
        raise ValueError(f"pick must be a non-empty 1D array, got shape {pick.shape}")
    if int(pick.min()) < 0 or int(pick.max()) >= len(triangles):
        raise ValueError(f"pick index out of bounds for {len(triangles)} triangles")
    if bary.shape != (len(pick), 3):
        raise ValueError(f"bary must have shape ({len(pick)}, 3), got {bary.shape}")
    if not bool(np.isfinite(bary).all()) or bool((bary < -1e-9).any()):
        raise ValueError("barycentric weights must be finite and non-negative")
    tri_verts = triangles[pick]
    w = bary[:, :, None]
    root = np.asarray((points[tri_verts] * w).sum(axis=1), dtype=np.float64)
    normal = unit(np.asarray((normals[tri_verts] * w).sum(axis=1), dtype=np.float64))
    return root, normal


def partner_pull(
    root: Field,
    partner: Field,
    ref_limit: Field,
    cutoff_scale: float = 2.0,
) -> Field:
    """Vector from ``root`` to ``partner``, smoothly fading to zero past per-hair ``ref_limit``.

    Preserves the full vector identically (factor ``1.0``) whenever ``||partner - root|| <=
    ref_limit`` and fades smoothly to ``0.0`` by ``cutoff_scale * ref_limit`` so a partner
    picked across a touching fold in the root pose cannot pull hair across an open gap.
    """
    if root.shape != partner.shape or root.ndim != 2 or root.shape[1] != 3:
        raise ValueError(f"root {root.shape} and partner {partner.shape} must match as (n, 3)")
    if ref_limit.shape != (len(root),):
        raise ValueError(f"ref_limit must have shape ({len(root)},), got {ref_limit.shape}")
    if not bool(np.isfinite(ref_limit).all()) or bool((ref_limit <= 0.0).any()):
        raise ValueError("ref_limit entries must be finite and positive")
    if not math.isfinite(cutoff_scale) or cutoff_scale <= 1.0:
        raise ValueError(f"cutoff_scale must be finite and > 1.0, got {cutoff_scale}")
    delta = np.asarray(partner - root, dtype=np.float64)
    dist = np.linalg.norm(delta, axis=1)
    fade = ramp(dist, cutoff_scale * ref_limit, ref_limit)
    return np.asarray(delta * fade[:, None], dtype=np.float64)


def triangle_frames(
    points: Field,
    triangles: IntField,
) -> tuple[Field, Field, Field, Field]:
    """Return per-triangle orthonormal ``(e1, e2, normal)`` frames and areas."""
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError(f"points must have shape (nv, 3), got {points.shape}")
    if triangles.ndim != 2 or triangles.shape[1] != 3 or len(triangles) == 0:
        raise ValueError(f"triangles must have shape (nt, 3) with nt > 0, got {triangles.shape}")
    if int(triangles.min()) < 0 or int(triangles.max()) >= len(points):
        raise ValueError(f"triangle vertex index out of bounds for {len(points)} points")
    v0 = points[triangles[:, 0]]
    v1 = points[triangles[:, 1]]
    v2 = points[triangles[:, 2]]
    d1 = v1 - v0
    d2 = v2 - v0
    cross = np.cross(d1, d2)
    area = np.asarray(0.5 * np.linalg.norm(cross, axis=1), dtype=np.float64)
    e1 = unit(d1)
    normal = unit(cross)
    e2 = unit(np.cross(normal, e1))
    return e1, e2, normal, area


def encode_triangle_flow(
    points: Field,
    triangles: IntField,
    pick: IntField,
    flow: Field,
) -> Field:
    """Express each hair's 3D ``flow`` in its own triangle's orthonormal ``(e1, e2, normal)``."""
    e1_t, e2_t, n_t, _ = triangle_frames(points, triangles)
    if pick.ndim != 1 or len(pick) == 0:
        raise ValueError(f"pick must be a non-empty 1D array, got shape {pick.shape}")
    if int(pick.min()) < 0 or int(pick.max()) >= len(triangles):
        raise ValueError(f"pick index out of bounds for {len(triangles)} triangles")
    if flow.shape != (len(pick), 3):
        raise ValueError(f"flow must have shape ({len(pick)}, 3), got {flow.shape}")
    c0 = (flow * e1_t[pick]).sum(axis=1)
    c1 = (flow * e2_t[pick]).sum(axis=1)
    c2 = (flow * n_t[pick]).sum(axis=1)
    return np.asarray(np.column_stack([c0, c1, c2]), dtype=np.float64)


def transport_triangle_flow(
    points: Field,
    triangles: IntField,
    pick: IntField,
    local_flow: Field,
) -> Field:
    """Reconstruct each hair's 3D unit flow from ``local_flow`` in its posed triangle frame."""
    e1_t, e2_t, n_t, _ = triangle_frames(points, triangles)
    if pick.ndim != 1 or len(pick) == 0:
        raise ValueError(f"pick must be a non-empty 1D array, got shape {pick.shape}")
    if int(pick.min()) < 0 or int(pick.max()) >= len(triangles):
        raise ValueError(f"pick index out of bounds for {len(triangles)} triangles")
    if local_flow.shape != (len(pick), 3):
        raise ValueError(f"local_flow must have shape ({len(pick)}, 3), got {local_flow.shape}")
    out = local_flow[:, 0:1] * e1_t[pick]
    out = out + local_flow[:, 1:2] * e2_t[pick]
    out = out + local_flow[:, 2:3] * n_t[pick]
    return unit(out)

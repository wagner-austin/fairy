"""Fibre pile for fleece, nap, rug and rope: real curves rooted on any mesh."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import pairwise

import bpy
import numpy as np
from cat_fields import Field, unit, waves

THREADS = 6


@dataclass(frozen=True)
class Pile:
    """How one textile's fibres stand: metres, except ratios."""

    count: int
    length: float
    lock: float  # distance between neighbouring tufts
    curl: float  # radius of the crimp helix
    turns: float
    gather: float  # how far a tuft closes at its tip
    lean: float  # tuft tilt against the surface normal
    radius: float = 0.000045
    down: float = 0.0  # pull of gravity on the tips


def nearest(points: Field, queries: Field, cell: float) -> Field:
    """Index of the closest point within about one cell, or -1 where there is none."""
    low = np.minimum(points.min(axis=0), queries.min(axis=0)) - 2 * cell
    high = np.maximum(points.max(axis=0), queries.max(axis=0))
    shape = np.ceil((high - low) / cell).astype(np.int64) + 4

    def key(q: Field) -> Field:
        i = ((q - low) / cell).astype(np.int64)
        return (i[:, 0] * shape[1] + i[:, 1]) * shape[2] + i[:, 2]

    keys = key(points)
    order = np.argsort(keys, kind="stable")
    keys = keys[order]
    best = np.full(len(queries), np.inf)
    row = np.full(len(queries), -1, dtype=np.int64)
    steps = np.array([-1, 0, 1]) * cell
    shifts = np.stack(np.meshgrid(steps, steps, steps), axis=-1).reshape(-1, 3)

    def search(part: slice) -> None:
        asked, near, found = queries[part], best[part], row[part]
        for shift in shifts:
            wanted = key(asked + shift)
            start = np.searchsorted(keys, wanted, "left")
            stop = np.searchsorted(keys, wanted, "right")
            for k in range(int((stop - start).max())):
                valid = np.flatnonzero(start + k < stop)
                candidate = order[start[valid] + k]
                gap = ((points[candidate] - asked[valid]) ** 2).sum(axis=1)
                closer = gap < near[valid]
                near[valid[closer]], found[valid[closer]] = gap[closer], candidate[closer]

    # Each part writes only its own rows, so the answer does not depend on the threads.
    cuts = np.linspace(0, len(queries), 25).astype(int)
    parts = [slice(a, b) for a, b in pairwise(cuts) if b > a]
    with ThreadPoolExecutor(THREADS) as pool:
        list(pool.map(search, parts))
    return row


@dataclass(frozen=True)
class Roots:
    """Random places on a mesh, in world space."""

    point: Field
    normal: Field
    uv: Field


def scatter(obj: bpy.types.Object, count: int, seed: int, weight: Field | None = None) -> Roots:
    """Area-weighted roots over the evaluated mesh, optionally weighted per vertex."""
    graph = bpy.context.evaluated_depsgraph_get()
    held = obj.evaluated_get(graph)
    mesh = held.to_mesh()
    mesh.calc_loop_triangles()
    n, nt = len(mesh.vertices), len(mesh.loop_triangles)
    p, normal = np.empty(n * 3), np.empty(n * 3)
    mesh.vertices.foreach_get("co", p)
    mesh.vertex_normals.foreach_get("vector", normal)
    tv, tl = np.empty(nt * 3, dtype=np.int32), np.empty(nt * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tv)
    mesh.loop_triangles.foreach_get("loops", tl)
    uv = np.zeros(len(mesh.loops) * 2)
    if mesh.uv_layers:
        mesh.uv_layers[0].data.foreach_get("uv", uv)
    held.to_mesh_clear()
    m = np.array(obj.matrix_world)
    p = p.reshape(n, 3) @ m[:3, :3].T + m[:3, 3]
    normal = unit(normal.reshape(n, 3) @ np.linalg.inv(m[:3, :3]))
    tv, tl, uv = tv.reshape(nt, 3), tl.reshape(nt, 3), uv.reshape(-1, 2)
    a, b, c = p[tv[:, 0]], p[tv[:, 1]], p[tv[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if weight is not None:
        area = area * weight[tv].min(axis=1)
    rng = np.random.default_rng(seed)
    pick = rng.choice(nt, size=count, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(count)), rng.random(count)
    w = np.column_stack([1 - r1, r1 * (1 - r2), r1 * r2])[:, :, None]
    return Roots(
        (p[tv[pick]] * w).sum(axis=1),
        unit((normal[tv[pick]] * w).sum(axis=1)),
        (uv[tl[pick]] * w).sum(axis=1),
    )


def shades(roots: Roots, color: tuple[float, float, float], seed: int) -> Field:
    """The dye of each strand: neighbours differ, and so do tufts a centimetre apart."""
    own = np.random.default_rng(seed).uniform(0.58, 1.14, len(roots.point))
    tuft = (
        1 + 0.07 * waves(roots.point, seed + 1, 0.022) + 0.05 * waves(roots.point, seed + 2, 0.09)
    )
    return np.clip(np.array(color) * (own * tuft)[:, None], 0.02, 0.95)


def tufts(roots: Roots, pile: Pile, seed: int, steps: int = 9) -> Field:
    """Curled strands that close into tufts, shape ``(n, steps, 3)``."""
    n = len(roots.point)
    rng = np.random.default_rng(seed + 1)
    # Uniform roots leave about one guide per lock-sized cell of their bounding shape.
    cells = np.unique((roots.point / pile.lock).astype(np.int64), axis=0)
    guides = rng.choice(n, size=max(8, int(len(cells) * 0.8)), replace=False)
    own = nearest(roots.point[guides], roots.point, pile.lock * 1.6)
    own = np.where(own < 0, 0, own)
    lone = np.linalg.norm(roots.point[guides][own] - roots.point, axis=1) > pile.lock * 3
    tilt = rng.normal(size=(len(guides), 3)) * pile.lean
    size = pile.length * (0.72 + 0.5 * rng.random(len(guides)))
    phase, spin = rng.uniform(0, 6.283, len(guides)), rng.choice([-1.0, 1.0], len(guides))
    normal = roots.normal
    way = unit(normal + tilt[own] + rng.normal(size=(n, 3)) * 0.12)
    side = unit(np.cross(way, np.array([0.31, 0.17, 0.94]) + tilt[own]))
    other = np.cross(way, side)
    length = size[own] * rng.uniform(0.70, 1.08, n)
    toward = np.where(lone[:, None], 0, roots.point[guides][own] - roots.point)
    toward -= normal * (toward * normal).sum(axis=1, keepdims=True)
    twist = phase[own] + rng.normal(0, 0.55, n)
    turns = pile.turns * rng.uniform(0.8, 1.2, n) * spin[own]
    points = np.empty((n, steps, 3), dtype=np.float32)
    for i in range(steps):
        t = i / (steps - 1)
        angle = twist + 6.283 * turns * t
        helix = side * (np.cos(angle) - np.cos(twist))[:, None]
        helix = helix + other * (np.sin(angle) - np.sin(twist))[:, None]
        points[:, i] = (
            roots.point
            + way * (length * t)[:, None]
            + helix * (pile.curl * t**0.6)
            + toward * (pile.gather * t**1.4)
            + np.array([0, 0, -pile.down * pile.length * t**2])
        )
    return points

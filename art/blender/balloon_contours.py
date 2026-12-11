"""Round raster-traced perimeter loops without flattening the inflated panels."""

from __future__ import annotations

from collections.abc import Mapping
from math import cos, radians

import numpy as np
from numpy.typing import NDArray


def contour_displacements(
    indices: NDArray[np.int32], boundaries: Mapping[tuple[int, int], int]
) -> NDArray[np.float64]:
    """Smooth each closed contour, then extend its displacement into the panel.

    Coordinates and output are in reference pixels. Both panels receive the
    same planar displacement; their inflation and wrinkle depths stay intact.
    """
    valid = indices >= 0
    ys, xs = np.nonzero(valid)
    points = np.column_stack((xs, ys)).astype(np.float64)
    successor = dict(boundaries.keys())
    assert len(successor) == len(boundaries), "Branching traced contour"
    remaining = set(successor)
    delta = np.zeros((*indices.shape, 2), dtype=np.float64)
    fixed = np.zeros(indices.shape, dtype=np.bool_)
    while remaining:
        first = min(remaining)
        loop = [first]
        current = successor[first]
        while current != first:
            assert current in remaining, "Open or branching traced contour"
            loop.append(current)
            current = successor[current]
        remaining.difference_update(loop)
        original = points[loop]
        rounded = original.copy()
        for iteration in range(16):
            rounded = 0.5 * rounded + 0.25 * (
                np.roll(rounded, 1, axis=0) + np.roll(rounded, -1, axis=0)
            )
            if iteration >= 9:
                edges = np.roll(rounded, -1, axis=0) - rounded
                tangent = edges / np.maximum(np.linalg.norm(edges, axis=1)[:, None], 1e-12)
                turns = np.sum(tangent * np.roll(tangent, 1, axis=0), axis=1)
                if float(np.min(turns)) >= cos(radians(30)):
                    break
        delta[ys[loop], xs[loop]] = rounded - original
        fixed[ys[loop], xs[loop]] = True

    # A moved boundary alone could cross the next grid row. Harmonic extension
    # moves neighbouring vertices with it, tapering smoothly into the panel.
    padded_valid = np.pad(valid, 1)
    neighbors = sum(
        part.astype(np.float64)
        for part in (
            padded_valid[:-2, 1:-1],
            padded_valid[2:, 1:-1],
            padded_valid[1:-1, :-2],
            padded_valid[1:-1, 2:],
        )
    )
    for _ in range(32):
        padded = np.pad(delta, ((1, 1), (1, 1), (0, 0)))
        average = (
            padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]
        ) / np.maximum(neighbors[..., None], 1)
        delta[valid & ~fixed] = average[valid & ~fixed]
    return delta[ys, xs]

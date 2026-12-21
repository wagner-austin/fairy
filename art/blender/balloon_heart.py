"""The ice-blue foil heart's designed silhouette, crease guide and film colour.

balloon_banner builds and renders the heart (15_HEART) through the same SDF
cushion path as the letters; balloon_heart_verify checks the delivered heart.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

ICE_BLUE = (0.55, 0.84, 1.0, 1.0)
HEART_BOUNDS = (490, 100, 710, 310)


def heart_mask() -> NDArray[np.bool_]:
    """An original symmetric heart silhouette, independent of the letter photo."""
    x0, y0, x1, y1 = HEART_BOUNDS
    y, x = np.indices((y1 - y0, x1 - x0), dtype=np.float64)
    x = (x + 0.5 - (x1 - x0) / 2) / ((x1 - x0) / 2) * 1.3
    y = 1.4 - (y + 0.5) / (y1 - y0) * 2.6
    return (x * x + y * y - 1) ** 3 - x * x * y**3 <= 0


# Tapered seam folds and shallow panel creases interrupt perfect reflections.
HEART_CREASES: tuple[tuple[float, float, float, float], ...] = (
    (43, 25, 0.9, 22),
    (169, 27, -0.8, 25),
    (27, 87, 0.25, 19),
    (191, 83, -0.3, 23),
    (82, 160, -0.8, 20),
    (132, 157, 0.85, 23),
    (65, 62, 0.45, 18),
    (145, 59, -0.6, 15),
    (71, 115, -0.35, 24),
    (152, 121, 0.7, 21),
    (110, 92, 1.1, 27),
    (105, 29, 1.3, 9),
    (117, 29, 1.8, 11),
    (54, 12, 1.0, 8),
    (165, 12, 2.1, 9),
)


def heart_creases(shape: tuple[int, int]) -> NDArray[np.float64]:
    """Tapered gathers at the seam and shallow creases across the crown."""
    y, x = np.indices(shape, dtype=np.float64)
    guide = np.zeros(shape, dtype=np.float64)
    for cx, cy, angle, length in HEART_CREASES:
        dx, dy = x - cx, y - cy
        along = dx * np.cos(angle) + dy * np.sin(angle)
        across = -dx * np.sin(angle) + dy * np.cos(angle)
        guide -= 0.75 * np.exp(-((across / 1.8) ** 2) - (along / length) ** 2)
    return guide

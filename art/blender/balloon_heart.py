"""The ice-blue foil heart's designed silhouette, crease guide and film colour.

balloon_banner builds and renders the heart (15_HEART) through the same SDF
cushion path as the letters; balloon_heart_verify checks the delivered heart.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

ICE_BLUE = (0.62, 0.90, 1.0, 1.0)
HEART_BOUNDS = (490, 100, 710, 310)


def heart_mask() -> NDArray[np.bool_]:
    """An original symmetric heart silhouette, independent of the letter photo."""
    x0, y0, x1, y1 = HEART_BOUNDS
    y, x = np.indices((y1 - y0, x1 - x0), dtype=np.float64)
    x = (x + 0.5 - (x1 - x0) / 2) / ((x1 - x0) / 2) * 1.3
    y = 1.4 - (y + 0.5) / (y1 - y0) * 2.6
    return (x * x + y * y - 1) ** 3 - x * x * y**3 <= 0


# (centre x, centre y, angle in radians, half length, depth) in heart-mask pixels.
# Six long folds at the shoulders and lower seam, then short sharp Mylar
# crinkles running in from the welded edge and faint folds across the dome,
# so the foil breaks the softbox reflection into crisp highlights and shading.
HEART_CREASES: tuple[tuple[float, float, float, float, float], ...] = (
    (43, 25, 0.9, 22, 0.75),
    (169, 27, -0.8, 25, 0.75),
    (27, 87, 0.25, 19, 0.75),
    (191, 83, -0.3, 23, 0.75),
    (82, 160, -0.8, 20, 0.75),
    (132, 157, 0.85, 23, 0.75),
    (20, 46, 0.6, 13, 0.55),
    (76, 12, 1.35, 11, 0.55),
    (141, 12, 1.8, 11, 0.55),
    (199, 47, -0.65, 12, 0.55),
    (11, 116, 0.05, 14, 0.55),
    (209, 118, -0.08, 14, 0.55),
    (47, 140, -0.7, 13, 0.55),
    (173, 140, 0.75, 13, 0.55),
    (110, 52, 1.57, 10, 0.5),
    (99, 186, -1.1, 11, 0.55),
    (123, 186, 1.1, 11, 0.55),
    (80, 92, 0.3, 18, 0.35),
    (146, 112, -0.5, 16, 0.35),
    (122, 70, 0.15, 22, 0.35),
    (62, 118, -0.4, 20, 0.35),
    (163, 78, 1.0, 18, 0.35),
    (114, 142, 0.6, 20, 0.35),
)


def heart_creases(shape: tuple[int, int]) -> NDArray[np.float64]:
    """Tapered folds and crinkles from the welded edge, with a taut inflated crown."""
    y, x = np.indices(shape, dtype=np.float64)
    guide = np.zeros(shape, dtype=np.float64)
    for cx, cy, angle, length, depth in HEART_CREASES:
        dx, dy = x - cx, y - cy
        along = dx * np.cos(angle) + dy * np.sin(angle)
        across = -dx * np.sin(angle) + dy * np.cos(angle)
        guide -= depth * np.exp(-((across / 1.8) ** 2) - (along / length) ** 2)
    return guide

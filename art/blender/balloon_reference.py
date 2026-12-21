"""Trace the thirteen photographed balloons; never substitute a typeface.

Run inside Blender, which supplies numpy and the lossless image reader.
Image coordinates refer to the unscaled 1200-square S23 reference.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path

import bpy
import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class Letter:
    name: str
    bounds: tuple[int, int, int, int]
    holes: int


@dataclass(frozen=True)
class CollisionRectangle:
    x: int
    y: int
    width: int
    height: int


def collision_rectangles(mask: NDArray[np.bool_]) -> list[CollisionRectangle]:
    """Shared eight-pixel row proxy for native Bullet and the touch scene."""
    rectangles: list[CollisionRectangle] = []
    for y in range(4, mask.shape[0], 8):
        columns = np.nonzero(mask[y])[0]
        if len(columns) == 0:
            continue
        runs = np.split(columns, np.where(np.diff(columns) > 1)[0] + 1)
        for run in runs:
            left, right = int(run[0]), int(run[-1]) + 1
            rectangles.append(CollisionRectangle(left, y - 4, right - left, 8))
    return rectangles


LETTERS = (
    Letter("01_H", (250, 338, 413, 543), 0),
    Letter("02_A", (395, 386, 534, 565), 1),
    Letter("03_P", (546, 395, 679, 576), 1),
    Letter("04_P", (684, 381, 814, 572), 1),
    Letter("05_Y", (799, 334, 946, 525), 0),
    Letter("06_B", (98, 509, 252, 701), 2),
    Letter("07_I", (209, 572, 331, 753), 0),
    Letter("08_R", (317, 598, 458, 790), 1),
    Letter("09_T", (448, 624, 598, 807), 0),
    Letter("10_H", (601, 634, 729, 829), 0),
    Letter("11_D", (730, 615, 871, 803), 1),
    Letter("12_A", (874, 574, 1020, 760), 1),
    Letter("13_Y", (949, 503, 1110, 697), 0),
)


def components(mask: NDArray[np.bool_]) -> list[list[tuple[int, int]]]:
    """Four-connected pixel components, largest first."""
    remaining = set(zip(*np.nonzero(mask), strict=True))
    result: list[list[tuple[int, int]]] = []
    while remaining:
        first = remaining.pop()
        pending = deque([first])
        found = [first]
        while pending:
            y, x = pending.popleft()
            for p in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if p in remaining:
                    remaining.remove(p)
                    pending.append(p)
                    found.append(p)
        result.append(found)
    return sorted(result, key=len, reverse=True)


def close_mask(mask: NDArray[np.bool_]) -> NDArray[np.bool_]:
    """Close one-pixel gaps in specular highlights without filling letter counters."""
    padded = np.pad(mask, 2)
    grown = np.zeros_like(padded)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            grown |= np.roll(np.roll(padded, dy, axis=0), dx, axis=1)
    closed = np.ones_like(padded)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            closed &= np.roll(np.roll(grown, dy, axis=0), dx, axis=1)
    return closed[2:-2, 2:-2]


def reference_pixels(path: Path) -> NDArray[np.float32]:
    im = bpy.data.images.load(str(path), check_existing=False)
    if tuple(im.size) != (1200, 1200):
        raise ValueError("Reference must be the original 1200 x 1200 image")
    pixels = np.empty(1200 * 1200 * 4, dtype=np.float32)
    im.pixels.foreach_get(pixels)
    rgb = pixels.reshape(1200, 1200, 4)[::-1, :, :3]
    bpy.data.images.remove(im)
    return rgb


def trace(path: Path) -> list[NDArray[np.bool_]]:
    rgb = reference_pixels(path)
    masks: list[NDArray[np.bool_]] = []
    for letter in LETTERS:
        x0, y0, x1, y1 = letter.bounds
        r, g, b = np.moveaxis(rgb[y0:y1, x0:x1], 2, 0)
        mask = close_mask((r > g * 1.05) & (g > b * 1.45) & (r > 0.025))
        groups = components(mask)
        if not groups or len(groups[0]) < 1000:
            raise ValueError(f"Reference trace missing {letter.name}")
        mask[:] = False
        for y, x in groups[0]:
            mask[y, x] = True
        # Fill enclosed photographic highlight gaps, but retain the largest
        # real counters explicitly declared by each photographed letter.
        voids = components(~mask)
        enclosed = [
            group
            for group in voids
            if all(0 < y < mask.shape[0] - 1 and 0 < x < mask.shape[1] - 1 for y, x in group)
        ]
        if len(enclosed) < letter.holes:
            raise ValueError(f"Counter missing in {letter.name}")
        for group in enclosed[letter.holes :]:
            for y, x in group:
                mask[y, x] = True
        masks.append(mask)
    return masks


def crease_guides(path: Path) -> list[NDArray[np.float64]]:
    """Photo-guided fine relief, explicitly an inference from lighting, not a scan."""
    rgb = reference_pixels(path)
    grey = np.mean(rgb, axis=2, dtype=np.float64)
    broad = grey.copy()
    for _ in range(30):
        p = np.pad(broad, 1, mode="edge")
        broad = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 4 * p[1:-1, 1:-1]) / 8
    fine = np.clip((grey - broad) * 1.4, -0.45, 0.45)
    return [fine[y0:y1, x0:x1] for x0, y0, x1, y1 in (item.bounds for item in LETTERS)]


def membrane(mask: NDArray[np.bool_]) -> NDArray[np.float64]:
    """Poisson membrane solution: rounded crowns throughout non-font letter shapes."""
    u = np.zeros(mask.shape, dtype=np.float64)
    for _ in range(12000):
        p = np.pad(u, 1)
        updated = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 1) / 4
        updated *= mask
        if np.max(np.abs(updated - u)) < 0.002:
            return updated
        u = updated
    return u


def edge_distance(mask: NDArray[np.bool_]) -> NDArray[np.float64]:
    """Eight-neighbor chamfer distance, in reference pixels."""
    d = np.where(mask, 1000.0, 0.0)
    for _ in range(max(mask.shape)):
        old = d.copy()
        p = np.pad(d, 1)
        for dy, dx, cost in (
            (0, 1, 1.0),
            (0, -1, 1.0),
            (1, 0, 1.0),
            (-1, 0, 1.0),
            (1, 1, 1.414),
            (1, -1, 1.414),
            (-1, 1, 1.414),
            (-1, -1, 1.414),
        ):
            neighbor = p[1 + dy : 1 + dy + d.shape[0], 1 + dx : 1 + dx + d.shape[1]]
            d = np.minimum(d, neighbor + cost)
        if np.array_equal(d, old):
            break
    return d

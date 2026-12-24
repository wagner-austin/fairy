"""Estimate a scalar seal pigment at each root from a local generated turnaround."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import bpy
import numpy as np
from cat_anatomy import HEIGHT
from numpy.typing import NDArray

Field = NDArray[np.float64]


def _read(path: Path) -> Field:
    image = bpy.data.images.load(str(path.resolve()), check_existing=False)
    try:
        if tuple(image.size) != (2048, 2048):
            raise ValueError(f"Expected square 2048 px turnaround, got {tuple(image.size)}")
        rgb = np.empty(2048 * 2048 * 4, dtype=np.float32)
        image.pixels.foreach_get(rgb)
        # Reject blue irises and white sweep. Retain only warm-coat luminance.
        r, g, b = rgb.reshape(2048, 2048, 4)[::-1, :, :3].transpose(2, 0, 1)
        return np.where((b > r * 1.1) | (r > 0.69), np.nan, 0.47 * r + 0.53 * g).astype(np.float64)
    finally:
        bpy.data.images.remove(image)


def _sample(field: Field, u: Field, v: Field) -> Field:
    values = field[np.clip(v, 0, 2047).astype(np.int32), np.clip(u, 0, 2047).astype(np.int32)]
    return np.interp(
        values,
        [0, 0.053, 0.116, 0.221, 0.34, 0.495, 0.70],
        [1, 1, 0.98, 0.812, 0.627, 0.43, 0.23],
    )


@dataclass(frozen=True)
class Pigment:
    """The same rest-space markings are evaluated independently of the active camera."""

    left: Field
    right: Field
    front: Field
    back: Field

    @classmethod
    def read(cls, paths: list[Path]) -> Pigment:
        """Read generated profiles in left, right, front, rear order."""
        left, right, front, back = paths
        return cls(_read(left), _read(right), _read(front), _read(back))

    def tint(self, p: Field, yaw: float, base: Field) -> Field:
        """Blend by anatomical region, using procedural markings on occluded surfaces."""
        x = p[:, 0] * HEIGHT + 1024
        y = p[:, 1] * HEIGHT
        z = 1660 - p[:, 2] * HEIGHT
        head = np.clip((552 - x) / 120, 0, 1) * np.clip((938 - z) / 134, 0, 1)
        local = (x - 351) * math.cos(yaw) + y * math.sin(yaw)
        across = y * math.cos(yaw) - (x - 351) * math.sin(yaw)
        side_x = x * (1 - head) + (351 + 0.875 * local + 0.485 * np.abs(across)) * head
        side_row = z - 0.128 * y + np.where(y > 0, -8, 8)
        left = _sample(self.left, side_x, side_row)
        right = _sample(self.right, 2047 - side_x, z + 0.128 * y)
        flank = np.where(y < 0, left, right)
        # Front art has a centred head and planted feet, with the shoulders set behind.
        front_x = 1024 - 1.33 * (head * across + (1 - head) * y)
        front_z = 492 + 1.41 * (z - 655)
        front = _sample(self.front, front_x, front_z)
        back = _sample(self.back, 1024 + 1.35 * y, 506 + 1.35 * (z - 655))
        longitudinal = np.where(x < 935, front, back)
        facing = np.maximum(
            head * np.clip((-local - 42) / 82, 0, 1),
            np.clip((np.abs(x - 948) - 374) / 130, 0, 1) * np.clip((z - 778) / 161, 0, 1),
        )
        facing = np.where(x > 1450, 0.36 * facing, facing)
        flank = np.where(np.isfinite(flank), flank, base)
        longitudinal = np.where(np.isfinite(longitudinal), longitudinal, flank)
        mix = flank * (1 - facing) + longitudinal * facing
        return np.clip(0.16 * base + 0.84 * mix, 0, 1)

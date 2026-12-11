"""Uniform photo-preserving scale relative to the canonical bear height."""

from __future__ import annotations

import math
from statistics import median

import bpy
from bear_mesh import H

TRACE_METRES_PER_PIXEL = 0.002


def letter_height(obj: bpy.types.Object) -> float:
    """Local vertical extent after smoothing, independent of the animated pose."""
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    heights = [point[2] for point in evaluated.bound_box]
    return max(heights) - min(heights)


def resize_letters(objects: list[bpy.types.Object], height_ratio: float) -> float:
    """Set the median height, retaining every photographed size difference."""
    if not math.isfinite(height_ratio) or height_ratio <= 0:
        raise ValueError("letter-height-ratio must be positive and finite")
    if not objects:
        raise ValueError("Cannot size an empty letter set")
    bpy.context.view_layer.update()
    current_height = median(letter_height(obj) for obj in objects)
    if current_height <= 0:
        raise ValueError("Letter geometry must have positive height")
    factor = H * height_ratio / current_height
    for obj in objects:
        for vertex in obj.data.vertices:
            vertex.co *= factor
        obj.data.update()
        obj.location *= factor
        obj["letter_height_ratio"] = height_ratio
    bpy.context.view_layer.update()
    return TRACE_METRES_PER_PIXEL * factor

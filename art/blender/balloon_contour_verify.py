"""Measure actual evaluated outline turns and reject folded panel faces."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import bpy
import numpy as np
from balloon_reference import LETTERS, Letter


@dataclass(frozen=True)
class ContourMeasurement:
    letter: str
    loop: int
    segments: int
    maximum_turn_degrees: float
    absolute_turn_degrees: float
    maximum_x_reference_pixels: float
    maximum_y_reference_pixels: float


def verify_weld(obj: bpy.types.Object) -> None:
    """Bound the shared thin join for birthday, banner and heart envelopes."""
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    weld_faces = [face for face in mesh.polygons if face.material_index == 1]
    assert weld_faces, (obj.name, "Missing sealed join")
    scale = float(bpy.context.scene["metres_per_pixel"])
    assert scale > 0
    for face in weld_faces:
        ys = [mesh.vertices[index].co.y for index in face.vertices]
        assert max(ys) - min(ys) < 0.001, (obj.name, "Thick welded join")
        assert max(abs(y) for y in ys) < 0.5 * scale, (obj.name, "Inflated heat seal")


def verify_contours(
    output: Path, letters: tuple[Letter, ...] = LETTERS, *, report_name: str = "contour-report.json"
) -> None:
    graph = bpy.context.evaluated_depsgraph_get()
    measurements: list[ContourMeasurement] = []
    for letter in letters:
        obj = bpy.data.objects[letter.name]
        mesh = obj.evaluated_get(graph).data
        assert all(vertex.co.y != 0 for vertex in mesh.vertices), (
            letter.name,
            "Panel vertex lies on the weld midplane",
        )
        adjacency: dict[int, list[int]] = {}
        for face in mesh.polygons:
            front = [index for index in face.vertices if mesh.vertices[index].co.y < 0]
            if 0 < len(front) < len(face.vertices):
                assert face.material_index == 1, (letter.name, "Unwelded side wall")
                assert len(front) == 2, (letter.name, "Invalid seal edge")
                a, b = front
                adjacency.setdefault(a, []).append(b)
                adjacency.setdefault(b, []).append(a)
            else:
                assert len(front) in (0, len(face.vertices))
                expected_sign = -1 if front else 1
                assert face.normal.y * expected_sign > 0, (letter.name, "Folded panel")
        assert all(len(neighbors) == 2 for neighbors in adjacency.values())
        remaining = set(adjacency)
        loop_number = 0
        while remaining:
            first = min(remaining)
            loop = [first]
            previous, current = first, adjacency[first][0]
            while current != first:
                assert current in remaining and current not in loop
                loop.append(current)
                following = next(index for index in adjacency[current] if index != previous)
                previous, current = current, following
            remaining.difference_update(loop)
            points = np.array([(mesh.vertices[i].co.x, mesh.vertices[i].co.z) for i in loop])
            edges = np.roll(points, -1, axis=0) - points
            lengths = np.linalg.norm(edges, axis=1)
            assert np.all(lengths > 1e-9), (letter.name, "Collapsed contour segment")
            tangent = edges / lengths[:, None]
            cosine = np.sum(tangent * np.roll(tangent, 1, axis=0), axis=1)
            turns = np.degrees(np.arccos(np.clip(cosine, -1, 1)))
            maximum = float(np.max(turns))
            peak = points[int(np.argmax(turns))]
            x0, y0, x1, y1 = letter.bounds
            scale = bpy.context.scene["metres_per_pixel"]
            measurements.append(
                ContourMeasurement(
                    letter.name,
                    loop_number,
                    len(loop),
                    maximum,
                    float(sum(turns)),
                    (x0 + x1) / 2 + float(peak[0]) / scale,
                    (y0 + y1) / 2 - float(peak[1]) / scale,
                )
            )
            loop_number += 1
        assert loop_number == 1 + letter.holes, (letter.name, loop_number)
    (output / report_name).write_text(
        json.dumps([asdict(item) for item in measurements], indent=2) + "\n"
    )
    # Raster steps create abrupt tangent jumps. This bound tests the evaluated
    # delivered curves, independently of the smoothing implementation/settings.
    assert all(math.isfinite(item.maximum_turn_degrees) for item in measurements)
    maximum = max(item.maximum_turn_degrees for item in measurements)
    assert maximum < 45, f"Abrupt contour turn: {maximum:.3f} degrees"
    # The reported P curves must be gentler still; other silhouettes retain
    # small photographed attachment features with tighter local corners.
    assert all(item.maximum_turn_degrees < 25 for item in measurements if item.letter.endswith("P"))
    print(f"Evaluated outlines: {len(measurements)} loops, maximum turn {maximum:.3f} degrees")

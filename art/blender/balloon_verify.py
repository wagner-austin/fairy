"""Blender integration checks of balloon topology and force/constraint behavior.

blender -b happy-birthday.blend --python balloon_verify.py -- --physics-libs PATH
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from statistics import median

import bpy
import numpy as np
from numpy.typing import NDArray


def contact_trial(
    libraries: Path,
    masks: list[NDArray[np.bool_]],
    specimens: tuple[tuple[int, str, float, float], ...] = (
        (0, "01_H", -0.25, 0.3),
        (2, "03_P", 0.25, -0.3),
    ),
) -> list[tuple[float, ...]]:
    sys.path.insert(0, str(libraries))
    import pybullet as bullet
    from balloon_physics import collision_shape, configure_solver

    client = bullet.connect(bullet.DIRECT)
    configure_solver()
    bullet.setGravity(0, 0, 0)
    bodies: list[int] = []
    for index, name, x, speed in specimens:
        shape = collision_shape(
            masks[index], bpy.data.objects[name], bpy.context.scene["metres_per_pixel"]
        )
        body = bullet.createMultiBody(
            baseMass=0.005, baseCollisionShapeIndex=shape, basePosition=(x, 0, 0)
        )
        bullet.changeDynamics(
            body, -1, linearDamping=0, angularDamping=0, restitution=0.05, collisionMargin=0.0005
        )
        bullet.resetBaseVelocity(body, linearVelocity=(speed, 0, 0))
        bodies.append(body)
    samples: list[tuple[float, ...]] = []
    contacts = 0
    penetration = 0.0
    for _ in range(480):
        bullet.stepSimulation()
        rows = bullet.getContactPoints()
        contacts += len(rows)
        for contact in rows:
            penetration = max(penetration, -float(contact[8]))
        samples.append(
            tuple(
                value for body in bodies for value in bullet.getBasePositionAndOrientation(body)[0]
            )
        )
    assert contacts > 0, "Contact trial never made contact"
    assert penetration < 0.002, penetration
    assert samples[-1][0] < samples[-1][3], "Letters tunneled through each other"
    bullet.disconnect(client)
    return samples


def silhouette_check(reference: Path, output: Path) -> None:
    from balloon_reference import LETTERS, trace

    scene = bpy.context.scene
    scene.frame_set(1)
    for obj in scene.objects:
        obj.hide_render = obj.name not in {letter.name for letter in LETTERS}
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 1200
    scene.cycles.samples = 16
    scene.render.filepath = str(output / "silhouette.png")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(output / "silhouette.png"))
    pixels = np.empty(1200 * 1200 * 4, dtype=np.float32)
    im.pixels.foreach_get(pixels)
    actual = pixels.reshape(1200, 1200, 4)[::-1, :, 3] > 0.5
    expected = np.zeros((1200, 1200), dtype=np.bool_)
    for letter, mask in zip(LETTERS, trace(reference), strict=True):
        x0, y0, x1, y1 = letter.bounds
        expected[y0:y1, x0:x1] |= mask
    iou = int(np.count_nonzero(actual & expected)) / int(np.count_nonzero(actual | expected))
    assert iou > 0.985, f"Rendered silhouette IoU {iou} below 0.985"
    report = {
        "silhouette_iou_vs_source_trace": iou,
        "criterion": "> 0.985",
        "reference_pixels": 1200,
        "scope": "Rendered silhouette versus automated source trace, not manual ground truth",
    }
    (output / "silhouette-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Rendered silhouette/source-trace intersection over union: {iou:.6f}")


def verify_studio_materials() -> None:
    # Viewport diffuse_color does not color Cycles materials in Blender 5.
    for name, expected_color in (
        ("Matte white background", (0.38, 0.40, 0.42, 1)),
        ("Warm amber bounce card", (0.035, 0.018, 0.003, 1)),
        ("Warm perimeter reflection", (0.22, 0.14, 0.045, 1)),
    ):
        shader = bpy.data.materials[name].node_tree.nodes["Principled BSDF"]
        actual_color = shader.inputs["Base Color"].default_value
        assert all(
            math.isclose(actual, expected, abs_tol=1e-6)
            for actual, expected in zip(actual_color, expected_color, strict=True)
        ), f"Cycles material differs from studio target: {name}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--physics-libs", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expected-height-ratio", type=float, default=0.60)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    sys.path.insert(0, str(args.physics_libs))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import pybullet as bullet
    from balloon_contour_verify import verify_contours
    from balloon_physics import AIR_DENSITY, GRAVITY, Envelope, drag
    from balloon_reference import LETTERS, trace
    from balloon_scale import resize_letters
    from bear_mesh import H

    heights = []
    graph = bpy.context.evaluated_depsgraph_get()
    for letter in LETTERS:
        evaluated = bpy.data.objects[letter.name].evaluated_get(graph)
        z = [vertex.co.z for vertex in evaluated.data.vertices]
        heights.append(max(z) - min(z))
    measured_height = median(heights)
    assert math.isclose(measured_height, args.expected_height_ratio * H, abs_tol=1e-6)
    for invalid in (0.0, -0.6, math.nan, math.inf):
        try:
            resize_letters([], invalid)
        except ValueError as error:
            assert error.args == ("letter-height-ratio must be positive and finite",)
        else:
            raise AssertionError(f"Invalid ratio accepted: {invalid}")
    print(
        f"Measured median letter height: {measured_height:.6f} m ({measured_height / H:.3f} bear)"
    )
    verify_studio_materials()
    verify_contours(args.out)

    for letter in LETTERS:
        obj = bpy.data.objects.get(letter.name)
        if obj is None:
            raise AssertionError(f"Missing {letter.name}")
        mesh = obj.data
        euler = len(mesh.vertices) - len(mesh.edges) + len(mesh.polygons)
        assert euler == 2 - 2 * letter.holes, (letter.name, euler)
        assert len(mesh.materials) == 2
        assert obj["scale_calibrated"] is False
        assert obj["depth_measured"] is False
        evaluated = obj.evaluated_get(graph)
        weld_faces = [face for face in evaluated.data.polygons if face.material_index == 1]
        assert weld_faces, f"Missing sealed join: {letter.name}"
        for face in weld_faces:
            vertices = [evaluated.data.vertices[index].co for index in face.vertices]
            assert max(v.y for v in vertices) - min(v.y for v in vertices) < 0.001
            # A weld belongs only to the edge joining front and back panels.
            # A flattened front-face band would have every y on the same side.
            assert min(v.y for v in vertices) < 0 < max(v.y for v in vertices)
    assert drag((0.0, 0.0, 0.0), 0.04) == (0.0, 0.0, 0.0)
    assert drag((-1.0, 0.0, 0.0), 0.04)[0] < 0
    assert math.isclose(drag((2.0, 0.0, 0.0), 0.04)[0], 4 * drag((1.0, 0.0, 0.0), 0.04)[0])
    balloon = Envelope(0.04, 0.002, 0.002)
    assert balloon.mass > AIR_DENSITY * balloon.volume
    helium = Envelope(0.04, 0.002, 0.0005, 0.166)
    assert helium.buoyancy > helium.mass * GRAVITY
    # Real Bullet integration: an air-filled shell accelerates downward,
    # a light helium-filled shell upward, with independently calculated signs.
    for specimen, expected_sign in ((balloon, -1), (helium, 1)):
        client = bullet.connect(bullet.DIRECT)
        bullet.setGravity(0, 0, -GRAVITY)
        bullet.setTimeStep(1 / 240)
        body = bullet.createMultiBody(baseMass=specimen.mass)
        bullet.changeDynamics(body, -1, linearDamping=0, angularDamping=0)
        for _ in range(240):
            position, _ = bullet.getBasePositionAndOrientation(body)
            bullet.applyExternalForce(
                body, -1, (0, 0, specimen.buoyancy), position, bullet.WORLD_FRAME
            )
            bullet.stepSimulation()
        velocity, _ = bullet.getBaseVelocity(body)
        acceleration = (AIR_DENSITY * specimen.volume / specimen.mass - 1) * GRAVITY
        assert expected_sign * velocity[2] > 0
        assert abs(velocity[2] - acceleration) < 1e-8
        bullet.disconnect(client)
    masks = trace(args.reference)
    assert contact_trial(args.physics_libs, masks) == contact_trial(args.physics_libs, masks)
    silhouette_check(args.reference, args.out)
    print(
        "BALLOON VERIFY PASSED: actual bear-relative height; 13 letter topologies; "
        "submillimetre edge-only welds; actual studio shader colors; "
        "drag; air and helium integration; "
        "real letter contact; deterministic repeat; rendered silhouette"
    )


if __name__ == "__main__":
    main()

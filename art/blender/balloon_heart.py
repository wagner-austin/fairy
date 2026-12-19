"""Add an original ice-blue foil heart to the approved, unchanged letter studio."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import bpy
import numpy as np
from numpy.typing import NDArray

ICE_BLUE = (0.38, 0.78, 0.99, 1.0)
HEART_BOUNDS = (490, 100, 710, 310)


def heart_mask() -> NDArray[np.bool_]:
    """An original symmetric heart silhouette, independent of the letter photo."""
    x0, y0, x1, y1 = HEART_BOUNDS
    y, x = np.indices((y1 - y0, x1 - x0), dtype=np.float64)
    x = (x + 0.5 - (x1 - x0) / 2) / ((x1 - x0) / 2) * 1.3
    y = 1.4 - (y + 0.5) / (y1 - y0) * 2.6
    return (x * x + y * y - 1) ** 3 - x * x * y**3 <= 0


def heart_creases(shape: tuple[int, int]) -> NDArray[np.float64]:
    """Short tapered folds at the shoulders and lower seam, with a smooth crown."""
    y, x = np.indices(shape, dtype=np.float64)
    guide = np.zeros(shape, dtype=np.float64)
    for cx, cy, angle, length in (
        (43, 25, 0.9, 22),
        (169, 27, -0.8, 25),
        (27, 87, 0.25, 19),
        (191, 83, -0.3, 23),
        (82, 160, -0.8, 20),
        (132, 157, 0.85, 23),
    ):
        dx, dy = x - cx, y - cy
        along = dx * np.cos(angle) + dy * np.sin(angle)
        across = -dx * np.sin(angle) + dy * np.cos(angle)
        guide -= 0.75 * np.exp(-((across / 1.8) ** 2) - (along / length) ** 2)
    return guide


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_mesh import build_letter, foil_material
    from balloon_reference import LETTERS, Letter
    from balloon_sprites import render_sprite

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_set(1)
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    assert any(device.use for device in prefs.devices), "OptiX GPU unavailable"
    scene.cycles.device = "GPU"
    print("Heart OptiX GPU:", ", ".join(d.name for d in prefs.devices if d.use))
    scene.cycles.samples = 128
    letter = Letter("14_HEART", HEART_BOUNDS, 0)
    mask = heart_mask()
    body = foil_material("Ice blue metallized film", 0.075, ICE_BLUE)
    weld = foil_material("Ice blue heat weld", 0.10, ICE_BLUE)
    heart = build_letter(
        letter, mask, scene["metres_per_pixel"], body, weld, heart_creases(mask.shape)
    )
    heart["construction"] = "original heart silhouette; same inflated foil envelope as letters"
    heart["photo_traced"] = False
    bpy.ops.object.select_all(action="DESELECT")
    heart.select_set(True)
    bpy.context.view_layer.objects.active = heart
    location = heart.location.copy()
    heart.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(
        filepath=str(args.out / "14_HEART.glb"),
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_animations=False,
    )
    heart.location = location
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out / "birthday-with-heart.blend"), compress=True)
    scene.render.filepath = str(args.out / "heart-front.png")
    bpy.ops.render.render(write_still=True)
    camera = scene.camera
    original_position, original_rotation = camera.location.copy(), camera.rotation_euler.copy()
    camera.location = (2.7, -6, 1)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(args.out / "heart-three-quarter.png")
    bpy.ops.render.render(write_still=True)
    camera.location, camera.rotation_euler = original_position, original_rotation
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 2400
    scene.render.use_border = scene.render.use_crop_to_border = True
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.visible_camera = False
    sprite, iou = render_sprite(letter, mask, args.out)
    manifest = json.loads(args.manifest.read_text())
    manifest["letters"] = [item for item in manifest["letters"] if item["id"] != letter.name]
    assert [item["id"] for item in manifest["letters"]] == [item.name for item in LETTERS]
    manifest["letters"].append(asdict(sprite))
    (args.out / "sprites.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"HEART SPRITE VERIFIED: alpha IoU={iou:.6f}")


if __name__ == "__main__":
    main()

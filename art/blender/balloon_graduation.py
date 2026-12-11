"""Build and render the HAPPY GRADUATION gold foil banner + plum heart.

Run on assets/balloons/birthday-with-heart.blend inside Blender 5.0.1 with OptiX:
  blender -b assets/balloons/birthday-with-heart.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_graduation.py -- \
    --out assets/balloons --baseline-manifest assets/balloons/sprites.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import bpy
import numpy as np
from numpy.typing import NDArray

STAGE_SIZE = 1800
CANVAS_W = 144
CANVAS_H = 184
STUDIO_CENTER_BOUNDS = (528, 468, 528 + CANVAS_W, 468 + CANVAS_H)
PADDING = 6


def _is_studio_prop(name: str) -> bool:
    return name in ("Backdrop", "Perimeter reflection card") or name.startswith("Reflection flag")


@dataclass(frozen=True)
class GraduationSlot:
    id: str
    role: str
    row: int | None
    source_id: str | None
    holes: int


GRADUATION_SLOTS: tuple[GraduationSlot, ...] = (
    GraduationSlot("01_H", "letter", 0, "01_H", 0),
    GraduationSlot("02_A", "letter", 0, "02_A", 1),
    GraduationSlot("03_P", "letter", 0, "03_P", 1),
    GraduationSlot("04_P", "letter", 0, "04_P", 1),
    GraduationSlot("05_Y", "letter", 0, "05_Y", 0),
    GraduationSlot("06_G", "letter", 1, None, 0),
    GraduationSlot("07_R", "letter", 1, "08_R", 1),
    GraduationSlot("08_A", "letter", 1, "12_A", 1),
    GraduationSlot("09_D", "letter", 1, "11_D", 1),
    GraduationSlot("10_U", "letter", 1, None, 0),
    GraduationSlot("11_A", "letter", 1, "02_A", 1),
    GraduationSlot("12_T", "letter", 1, "09_T", 0),
    GraduationSlot("13_I", "letter", 1, "07_I", 0),
    GraduationSlot("14_O", "letter", 1, None, 1),
    GraduationSlot("15_N", "letter", 1, None, 0),
    GraduationSlot("16_HEART", "heart", None, "14_HEART", 0),
)

NEW_LETTER_IDS: tuple[str, ...] = ("06_G", "10_U", "14_O", "15_N")


def _grid() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    y, x = np.indices((CANVAS_H, CANVAS_W), dtype=np.float64)
    return x + 0.5, y + 0.5


def _segment_sdf(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> NDArray[np.float64]:
    dx, dy = x1 - x0, y1 - y0
    denom = dx * dx + dy * dy
    t = np.clip(((x - x0) * dx + (y - y0) * dy) / denom, 0.0, 1.0)
    return np.hypot(x - (x0 + t * dx), y - (y0 + t * dy))


def _smin(a: NDArray[np.float64], b: NDArray[np.float64], k: float) -> NDArray[np.float64]:
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def _superellipse_arc_sdf(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    start_deg: float,
    end_deg: float,
    power: float = 2.2,
    samples: int = 120,
) -> NDArray[np.float64]:
    angles = np.linspace(math.radians(start_deg), math.radians(end_deg), samples)
    exp = 2.0 / power
    cos_a, sin_a = np.cos(angles), np.sin(angles)
    px = cx + rx * np.sign(cos_a) * (np.abs(cos_a) ** exp)
    py = cy + ry * np.sign(sin_a) * (np.abs(sin_a) ** exp)
    dist = np.full_like(x, 1e6)
    for idx in range(samples - 1):
        seg = _segment_sdf(
            x, y, float(px[idx]), float(py[idx]), float(px[idx + 1]), float(py[idx + 1])
        )
        dist = np.minimum(dist, seg)
    return dist


def _mask_g() -> NDArray[np.bool_]:
    x, y = _grid()
    arc = _superellipse_arc_sdf(x, y, 72.0, 92.0, 42.0, 62.5, -52.0, -328.0, power=2.2) - 20.5
    stem = _segment_sdf(x, y, 113.0, 102.0, 113.0, 132.0) - 20.0
    bar = _segment_sdf(x, y, 76.0, 102.0, 113.0, 102.0) - 16.5
    combined = _smin(_smin(arc, stem, 6.0), bar, 5.0)
    return combined <= 0.0


def _mask_u() -> NDArray[np.bool_]:
    x, y = _grid()
    left = _segment_sdf(x, y, 30.0, 29.0, 30.0, 113.0) - 20.5
    right = _segment_sdf(x, y, 114.0, 29.0, 114.0, 113.0) - 20.5
    arch = _superellipse_arc_sdf(x, y, 72.0, 113.0, 42.0, 42.5, 0.0, 180.0, power=2.1) - 20.5
    return _smin(_smin(left, right, 4.0), arch, 5.0) <= 0.0


def _mask_o() -> NDArray[np.bool_]:
    x, y = _grid()
    outer = (np.abs((x - 72.0) / 63.0) ** 2.3 + np.abs((y - 92.0) / 84.0) ** 2.3) <= 1.0
    inner = (np.abs((x - 72.0) / 23.0) ** 2.3 + np.abs((y - 92.0) / 43.0) ** 2.3) < 1.0
    return outer & ~inner


def _mask_n() -> NDArray[np.bool_]:
    x, y = _grid()
    left = _segment_sdf(x, y, 30.0, 29.0, 30.0, 155.0) - 20.0
    right = _segment_sdf(x, y, 114.0, 29.0, 114.0, 155.0) - 20.0
    diag = _segment_sdf(x, y, 32.0, 32.0, 112.0, 152.0) - 18.0
    return _smin(_smin(left, right, 4.0), diag, 5.0) <= 0.0


def new_letter_mask(letter_id: str) -> NDArray[np.bool_]:
    """Return the designed binary mask for one new graduation letter."""
    builders = {"06_G": _mask_g, "10_U": _mask_u, "14_O": _mask_o, "15_N": _mask_n}
    return builders[letter_id]()


def new_letter_creases(letter_id: str) -> NDArray[np.float64]:
    """Subtle tapered perimeter creases matching the approved foil family."""
    y, x = np.indices((CANVAS_H, CANVAS_W), dtype=np.float64)
    guide = np.zeros((CANVAS_H, CANVAS_W), dtype=np.float64)
    specs: dict[str, tuple[tuple[float, float, float, float], ...]] = {
        "06_G": (
            (32.0, 44.0, 0.8, 16.0),
            (22.0, 118.0, -0.4, 18.0),
            (68.0, 156.0, 0.15, 16.0),
            (116.0, 126.0, -0.7, 15.0),
        ),
        "10_U": (
            (24.0, 72.0, 0.25, 16.0),
            (120.0, 76.0, -0.25, 16.0),
            (46.0, 148.0, 0.8, 17.0),
            (98.0, 148.0, -0.8, 17.0),
        ),
        "14_O": (
            (32.0, 42.0, 0.85, 16.0),
            (112.0, 44.0, -0.85, 16.0),
            (32.0, 142.0, -0.85, 16.0),
            (112.0, 140.0, 0.85, 16.0),
        ),
        "15_N": (
            (24.0, 86.0, 0.2, 16.0),
            (120.0, 96.0, -0.2, 16.0),
            (54.0, 62.0, 0.95, 17.0),
            (90.0, 122.0, 0.95, 17.0),
        ),
    }
    for cx, cy, angle, length in specs[letter_id]:
        dx, dy = x - cx, y - cy
        along = dx * math.cos(angle) + dy * math.sin(angle)
        across = -dx * math.sin(angle) + dy * math.cos(angle)
        guide -= 0.45 * np.exp(-((across / 1.9) ** 2) - (along / length) ** 2)
    return guide


def _enable_optix(scene: bpy.types.Scene) -> None:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    assert any(device.use for device in prefs.devices), "OptiX GPU unavailable"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 128
    print("Graduation OptiX GPU:", ", ".join(d.name for d in prefs.devices if d.use))


def _layout_diagnostic_manifest(
    entries: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Arrange all 16 sprites cleanly inside the 1800x1800 diagnostic stage."""
    placed: list[dict[str, object]] = []
    row_tops = {0: 470, 1: 780}
    row_gaps = {0: 18, 1: 12}
    for row_index in (0, 1):
        row_items = [
            item for item in entries if item["role"] == "letter" and item["row"] == row_index
        ]
        gap = row_gaps[row_index]
        total_w = sum(int(item["width"]) for item in row_items) + gap * (len(row_items) - 1)
        left = (STAGE_SIZE - total_w) // 2
        top = row_tops[row_index]
        for item in row_items:
            width = int(item["width"])
            placed.append({**item, "x": left, "y": top})
            left += width + gap
    for item in entries:
        if item["role"] == "heart":
            width = int(item["width"])
            placed.append({**item, "x": (STAGE_SIZE - width) // 2, "y": 140})
    return placed


def _export_glb(obj: bpy.types.Object, filepath: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    saved = obj.location.copy()
    obj.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(
        filepath=str(filepath),
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_animations=False,
    )
    obj.location = saved


def _render_new_sprites(
    scene: bpy.types.Scene,
    body: bpy.types.Material,
    weld: bpy.types.Material,
    out_dir: Path,
) -> tuple[dict[str, bpy.types.Object], dict[str, dict[str, object]], dict[str, float]]:
    from balloon_mesh import build_letter
    from balloon_reference import Letter
    from balloon_sprites import render_sprite

    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 2400
    scene.render.use_border = scene.render.use_crop_to_border = True
    scene.render.use_persistent_data = True
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.visible_camera = False
            if not _is_studio_prop(obj.name):
                obj.visible_shadow = False
                obj.visible_glossy = False
                obj.visible_diffuse = False
    built: dict[str, bpy.types.Object] = {}
    rendered_entries: dict[str, dict[str, object]] = {}
    ious: dict[str, float] = {}
    scale = float(scene["metres_per_pixel"])
    for slot in GRADUATION_SLOTS:
        if slot.source_id is not None:
            continue
        letter = Letter(slot.id, STUDIO_CENTER_BOUNDS, slot.holes)
        mask = new_letter_mask(slot.id)
        obj = build_letter(letter, mask, scale, body, weld, new_letter_creases(slot.id))
        obj["construction"] = "authored gold foil graduation letter; same inflated envelope"
        obj["photo_traced"] = False
        _export_glb(obj, out_dir / f"{slot.id}.glb")
        obj.visible_camera = False
        sprite, iou = render_sprite(letter, mask, out_dir, padding=PADDING)
        obj.visible_shadow = False
        obj.visible_glossy = False
        obj.visible_diffuse = False
        built[slot.id] = obj
        entry = asdict(sprite)
        entry["role"] = slot.role
        entry["row"] = slot.row
        rendered_entries[slot.id] = entry
        ious[slot.id] = iou
        print(f"NEW LETTER {slot.id}: alpha IoU={iou:.6f}")
    return built, rendered_entries, ious


def _assemble_studio_scene(
    scene: bpy.types.Scene,
    built: dict[str, bpy.types.Object],
    placed_manifest: list[dict[str, object]],
    out_dir: Path,
) -> None:
    scale = float(scene["metres_per_pixel"])
    templates: dict[str, bpy.types.Object] = {
        obj.name: obj for obj in list(scene.objects) if obj.type == "MESH"
    }
    final_objects: list[bpy.types.Object] = []
    manifest_by_id = {str(item["id"]): item for item in placed_manifest}
    for slot in GRADUATION_SLOTS:
        entry = manifest_by_id[slot.id]
        if slot.source_id is None:
            obj = built[slot.id]
        else:
            src = templates[slot.source_id]
            obj = src.copy()
            obj.data = src.data.copy()
            obj.animation_data_clear()
            obj.name = f"grad_{slot.id}"
            bpy.context.collection.objects.link(obj)
        cx = float(entry["x"]) + float(entry["width"]) / 2.0
        cy = float(entry["y"]) + float(entry["height"]) / 2.0
        obj.location = (
            (cx - STAGE_SIZE / 2.0) * scale,
            0.0,
            (STAGE_SIZE / 2.0 - cy) * scale,
        )
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.visible_camera = True
        obj.visible_shadow = True
        obj.visible_glossy = True
        obj.visible_diffuse = True
        final_objects.append(obj)
    final_set = set(final_objects)
    for obj in list(scene.objects):
        if obj.type == "MESH" and obj not in final_set and not _is_studio_prop(obj.name):
            bpy.data.objects.remove(obj, do_unlink=True)
    for slot, obj in zip(GRADUATION_SLOTS, final_objects, strict=True):
        obj.name = slot.id
    scene.render.film_transparent = False
    scene.render.use_border = scene.render.use_crop_to_border = False
    scene.render.resolution_x = scene.render.resolution_y = 1200
    scene.camera.data.ortho_scale = STAGE_SIZE * scale
    bpy.data.objects["Backdrop"].visible_camera = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "happy-graduation.blend"), compress=True)
    scene.render.filepath = str(out_dir / "graduation-front.png")
    bpy.ops.render.render(write_still=True)
    cam = scene.camera
    saved_loc, saved_rot = cam.location.copy(), cam.rotation_euler.copy()
    cam.location = (2.7 * scale / 0.002, -6.0 * scale / 0.002, 1.0 * scale / 0.002)
    cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_dir / "graduation-three-quarter.png")
    bpy.ops.render.render(write_still=True)
    cam.location, cam.rotation_euler = saved_loc, saved_rot


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--baseline-manifest", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_set(1)
    _enable_optix(scene)
    baseline = json.loads(args.baseline_manifest.read_text())
    baseline_by_id = {str(item["id"]): item for item in baseline["letters"]}
    src_sprites = args.baseline_manifest.parent / "sprites"
    cached_pngs: dict[str, bytes] = {
        slot.source_id: (src_sprites / f"{slot.source_id}.png").read_bytes()
        for slot in GRADUATION_SLOTS
        if slot.source_id is not None
    }
    dst_sprites = args.out / "sprites"
    dst_sprites.mkdir(parents=True, exist_ok=True)
    ref_h = bpy.data.objects["01_H"]
    body, weld = ref_h.data.materials[0], ref_h.data.materials[1]
    built, new_entries, ious = _render_new_sprites(scene, body, weld, args.out)
    assembled: list[dict[str, object]] = []
    for slot in GRADUATION_SLOTS:
        if slot.source_id is None:
            assembled.append(new_entries[slot.id])
            continue
        source_entry = baseline_by_id[slot.source_id]
        (dst_sprites / f"{slot.id}.png").write_bytes(cached_pngs[slot.source_id])
        assembled.append(
            {
                "id": slot.id,
                "image": f"sprites/{slot.id}.png",
                "role": slot.role,
                "row": slot.row,
                "x": source_entry["x"],
                "y": source_entry["y"],
                "width": source_entry["width"],
                "height": source_entry["height"],
                "colliders": source_entry["colliders"],
            }
        )
    expected_pngs = {f"{slot.id}.png" for slot in GRADUATION_SLOTS}
    for existing in list(dst_sprites.glob("*.png")):
        if existing.name not in expected_pngs:
            existing.unlink()
    placed = _layout_diagnostic_manifest(assembled)
    manifest = {
        "version": 1,
        "stageWidth": STAGE_SIZE,
        "stageHeight": STAGE_SIZE,
        "pixelRatio": 2,
        "letters": placed,
    }
    (args.out / "sprites.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.out / "graduation-sprites-verification.json").write_text(
        json.dumps({"new_letter_alpha_iou": ious}, indent=2) + "\n"
    )
    _assemble_studio_scene(scene, built, placed, args.out)
    print(f"GRADUATION STUDIO COMPLETE: {len(placed)} sprites written")


if __name__ == "__main__":
    main()

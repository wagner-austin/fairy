"""Verify the silver MERRY CHRISTMAS letters: studio, meshes, shaders, contours, sprites, manifest.

Run on the delivered assets/balloons/merry-christmas.blend; the heart is checked by
balloon_heart_verify.py.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import deque
from pathlib import Path

import bpy
import numpy as np
from numpy.typing import NDArray

# Satin silver foil: smooth mid-bright metallic body with crisp highlights,
# deep metallic contrast and no blown-out white chrome. Luminance is Rec. 709
# over 8-bit sRGB opaque pixels.
LETTER_MIN_MEDIAN_LUMINANCE = 115.0
LETTER_MAX_MEDIAN_LUMINANCE = 235.0
LETTER_MIN_P95_LUMINANCE = 205.0
LETTER_MAX_P95_LUMINANCE = 245.0
LETTER_MIN_CONTRAST_RANGE = 60.0
LETTER_BLACK_LUMINANCE = 40.0
# Measured max across all 14 letters is 0.01258 (13_A inner counter shadow);
# 0.02 (~1.6x) gives margin for render noise while blocking any charcoal rim.
LETTER_MAX_BLACK_FRACTION = 0.02


def _count_alpha_components(alpha: NDArray[np.float32], threshold: float) -> int:
    """Count 4-connected foreground islands in a sprite alpha plane."""
    mask = alpha > threshold
    h, w = mask.shape
    visited = np.zeros((h, w), dtype=np.bool_)
    ys, xs = np.nonzero(mask)
    components = 0
    for y0, x0 in zip(ys.tolist(), xs.tolist(), strict=True):
        if visited[y0, x0]:
            continue
        components += 1
        visited[y0, x0] = True
        queue: deque[tuple[int, int]] = deque([(y0, x0)])
        while queue:
            y, x = queue.popleft()
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    queue.append((ny, nx))
    return components


def opaque_luminance(rgba: NDArray[np.float32]) -> NDArray[np.float64]:
    """Rec. 709 luminance (0-255) of a sprite's opaque (alpha > 200/255) pixels."""
    opaque = rgba[:, :, 3] > (200.0 / 255.0)
    srgb = rgba[opaque, :3].astype(np.float64) * 255.0
    assert len(srgb) > 0, "empty opaque mask"
    return srgb @ np.array([0.2126, 0.7152, 0.0722])


def load_rgba(path: Path) -> NDArray[np.float32]:
    """Top-down float RGBA pixels of one PNG."""
    image = bpy.data.images.load(str(path), check_existing=False)
    width, height = int(image.size[0]), int(image.size[1])
    flat = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(flat)
    bpy.data.images.remove(image)
    return flat.reshape(height, width, 4)[::-1]


def _verify_cool_studio() -> None:
    from balloon_banner import (
        BANNER_SLOTS,
        COOL_FLAG,
        COOL_LIGHT,
        COOL_PERIMETER,
        COOL_SOFTBOXES,
        STUDIO_MATTE_BG,
        WORLD_STRENGTH,
        is_studio_prop,
    )
    from balloon_scale import TRACE_METRES_PER_PIXEL

    scene = bpy.context.scene
    for name, expected_color in (
        ("Matte white background", STUDIO_MATTE_BG),
        ("Warm perimeter reflection", COOL_PERIMETER),
        ("Warm amber bounce card", COOL_FLAG),
    ):
        shader = bpy.data.materials[name].node_tree.nodes["Principled BSDF"]
        actual_color = shader.inputs["Base Color"].default_value
        assert all(
            math.isclose(a, b, abs_tol=1e-6)
            for a, b in zip(actual_color, expected_color, strict=True)
        ), f"Studio material mismatch: {name}"
    background = scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value
    assert math.isclose(background, WORLD_STRENGTH, rel_tol=1e-6), background
    assert math.isclose(scene.view_settings.exposure, -0.45, abs_tol=1e-6)
    environments = [node for node in scene.world.node_tree.nodes if node.type == "TEX_ENVIRONMENT"]
    assert len(environments) == 1
    packed = environments[0].image.packed_file
    assert packed is not None, "Outdoor environment must be packed"
    assert hashlib.sha256(packed.data).hexdigest() == (
        "45e89a95fef6a77878dd0e7035ad3471a92bcdd6bc5bec81cdc18c5f4cc38bf5"
    ), "Wrong outdoor reflection environment"
    for obj in scene.objects:
        if obj.name == "Perimeter reflection card" or obj.name.startswith("Reflection flag"):
            assert not obj.visible_glossy, (obj.name, "Indoor reflection card is visible")
    factor = float(scene["metres_per_pixel"]) / TRACE_METRES_PER_PIXEL
    lights = {obj.name: obj for obj in scene.objects if obj.type == "LIGHT"}
    assert "Front softbox" not in lights, "Head-on Front softbox blows out silver and heart"
    assert sorted(lights) == sorted(box.name for box in COOL_SOFTBOXES), sorted(lights)
    for box in COOL_SOFTBOXES:
        light = lights[box.name]
        assert not light.visible_camera, box.name
        assert all(
            math.isclose(a, b, abs_tol=1e-6)
            for a, b in zip(light.data.color, COOL_LIGHT, strict=True)
        ), f"Studio light color mismatch: {box.name}"
        assert math.isclose(light.data.energy, box.energy * factor * factor, rel_tol=1e-5)
        assert math.isclose(light.data.size, box.width * factor, rel_tol=1e-5)
        assert math.isclose(light.data.size_y, box.height * factor, rel_tol=1e-5)
        expected = [v * factor for v in box.location]
        assert all(
            math.isclose(a, b, abs_tol=1e-6) for a, b in zip(light.location, expected, strict=True)
        ), box.name
    # Only the studio cards and the fifteen balloons may sit in the scene: no
    # extra emitter or diffusion plane may wash out the foil reflections.
    slot_ids = {slot.id for slot in BANNER_SLOTS}
    extras = [
        obj.name
        for obj in scene.objects
        if obj.type == "MESH" and obj.name not in slot_ids and not is_studio_prop(obj.name)
    ]
    assert not extras, f"Unexpected meshes in the studio: {extras}"


def _verify_foil_object(
    obj_id: str,
    holes: int,
    expected_color: tuple[float, float, float, float],
    roughness_pair: tuple[float, float],
) -> dict[str, str | int | bool | float]:
    from balloon_studio import inspect_mesh

    obj = bpy.data.objects[obj_id]
    mesh = obj.data
    report = inspect_mesh(obj)
    euler = len(mesh.vertices) - len(mesh.edges) + len(mesh.polygons)
    expected_euler = 2 - 2 * holes
    assert euler == expected_euler, (obj_id, euler, expected_euler)
    assert obj["photo_traced"] is False, obj_id
    for material, roughness in zip(mesh.materials, roughness_pair, strict=True):
        shader = material.node_tree.nodes["Principled BSDF"]
        assert all(
            math.isclose(a, b, abs_tol=1e-6)
            for a, b in zip(shader.inputs["Base Color"].default_value, expected_color, strict=True)
        ), (obj_id, tuple(shader.inputs["Base Color"].default_value), expected_color)
        assert shader.inputs["Metallic"].default_value == 1
        assert math.isclose(shader.inputs["Roughness"].default_value, roughness, abs_tol=1e-6)
        assert math.isclose(shader.inputs["Coat Weight"].default_value, 0.03, abs_tol=1e-6)
    for face in mesh.polygons:
        if face.material_index == 1:
            ys = [mesh.vertices[i].co.y for i in face.vertices]
            if min(ys) < 0 < max(ys):
                assert max(ys) - min(ys) < 0.001
            else:
                assert max(abs(y) for y in ys) < 5 * bpy.context.scene["metres_per_pixel"]
    return {
        **report,
        "euler": euler,
        "height_m": max(v.co.z for v in mesh.vertices) - min(v.co.z for v in mesh.vertices),
        "depth_m": max(v.co.y for v in mesh.vertices) - min(v.co.y for v in mesh.vertices),
    }


def _assert_non_overlapping(items: list[dict[str, object]]) -> None:
    for idx, a in enumerate(items):
        for b in items[idx + 1 :]:
            overlap_x = a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"]
            overlap_y = a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"]
            assert not (overlap_x and overlap_y), (a["id"], b["id"])


def _verify_letter_gleam(slot_id: str, rgba: NDArray[np.float32]) -> dict[str, float]:
    lum = opaque_luminance(rgba)
    p5, median, p95 = (float(np.percentile(lum, q)) for q in (5, 50, 95))
    black = float(np.mean(lum < LETTER_BLACK_LUMINANCE))
    assert median >= LETTER_MIN_MEDIAN_LUMINANCE, (slot_id, "dull silver", median)
    assert median <= LETTER_MAX_MEDIAN_LUMINANCE, (slot_id, "blown-out white chrome", median)
    assert p95 >= LETTER_MIN_P95_LUMINANCE, (slot_id, "no crisp highlight", p95)
    assert p95 <= LETTER_MAX_P95_LUMINANCE, (slot_id, "broad white chrome reflection", p95)
    assert p95 - p5 >= LETTER_MIN_CONTRAST_RANGE, (slot_id, "washed-out low contrast", p5, p95)
    assert black <= LETTER_MAX_BLACK_FRACTION, (slot_id, "excessive black streaks", black)
    return {
        "p5": round(p5, 2),
        "median": round(median, 2),
        "p95": round(p95, 2),
        "black_fraction": round(black, 5),
    }


def _verify_sprite_item(
    slot_id: str,
    role: str,
    row: int | None,
    item: dict[str, object],
    sprites_dir: Path,
    stage_size: int,
) -> tuple[int, dict[str, float] | None]:
    assert item["role"] == role
    assert item["row"] == row
    assert item["image"] == f"sprites/{slot_id}.png"
    assert item["x"] >= 0 and item["x"] + item["width"] <= stage_size
    assert item["y"] >= 0 and item["y"] + item["height"] <= stage_size
    assert item["colliders"]
    rgba = load_rgba(sprites_dir / f"{slot_id}.png")
    height, width = rgba.shape[:2]
    assert (width, height) == (item["width"] * 2, item["height"] * 2), (slot_id, (width, height))
    alpha = rgba[:, :, 3]
    components_any = _count_alpha_components(alpha, 0.0)
    components_half = _count_alpha_components(alpha, 0.5)
    assert components_any == 1, f"{slot_id}: stray alpha>0 islands ({components_any})"
    assert components_half == 1, f"{slot_id}: stray alpha>128 islands ({components_half})"
    gleam = _verify_letter_gleam(slot_id, rgba) if role == "letter" else None
    for box in item["colliders"]:
        assert 0 <= box["x"] < box["x"] + box["width"] <= item["width"]
        assert 0 <= box["y"] < box["y"] + box["height"] <= item["height"]
    return components_any, gleam


def _verify_manifest(out_dir: Path) -> dict[str, object]:
    from balloon_banner import BANNER_SLOTS, STAGE_SIZE

    manifest = json.loads((out_dir / "sprites.json").read_text())
    assert manifest["version"] == 1
    assert manifest["stageWidth"] == STAGE_SIZE
    assert manifest["stageHeight"] == STAGE_SIZE
    assert manifest["pixelRatio"] == 2
    items = manifest["letters"]
    assert len(items) == len(BANNER_SLOTS) == 15
    assert [item["id"] for item in items] == [slot.id for slot in BANNER_SLOTS]
    sprites_dir = out_dir / "sprites"
    actual_pngs = sorted(p.name for p in sprites_dir.glob("*.png"))
    expected_pngs = sorted(f"{slot.id}.png" for slot in BANNER_SLOTS)
    assert actual_pngs == expected_pngs, (actual_pngs, expected_pngs)
    alpha_components: dict[str, int] = {}
    gleam: dict[str, dict[str, float]] = {}
    for slot, item in zip(BANNER_SLOTS, items, strict=True):
        count, letter_gleam = _verify_sprite_item(
            slot.id, slot.role, slot.row, item, sprites_dir, STAGE_SIZE
        )
        alpha_components[slot.id] = count
        if letter_gleam is not None:
            gleam[slot.id] = letter_gleam
    _assert_non_overlapping(items)
    row0 = "".join(item["id"].split("_", 1)[1] for item in items if item["row"] == 0)
    row1 = "".join(item["id"].split("_", 1)[1] for item in items if item["row"] == 1)
    assert row0 == "MERRY", row0
    assert row1 == "CHRISTMAS", row1
    return {
        "row0": row0,
        "row1": row1,
        "sprite_count": len(items),
        "stage_size": STAGE_SIZE,
        "alpha_components": alpha_components,
        "letter_luminance": gleam,
    }


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_banner import (
        BANNER_SLOTS,
        LETTER_ROUGHNESS,
        LETTER_WELD_ROUGHNESS,
        SILVER,
        canonical_slots,
        slot_padding,
        slot_shape,
    )
    from balloon_contour_verify import verify_contours
    from balloon_sprites import verify_sprite

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    _verify_cool_studio()
    letter_slots = tuple(slot for slot in BANNER_SLOTS if slot.role == "letter")
    contour_letters = tuple(
        slot_shape(slot)[0] for slot in canonical_slots() if slot.role == "letter"
    )
    verify_contours(args.out, contour_letters, report_name="banner-contour-report.json")
    roughness_pair = (LETTER_ROUGHNESS, LETTER_WELD_ROUGHNESS)
    mesh_reports = [
        _verify_foil_object(slot.id, slot.holes, SILVER, roughness_pair) for slot in letter_slots
    ]
    alpha_ious: dict[str, float] = {}
    for slot in letter_slots:
        _, mask, _ = slot_shape(slot)
        assert mask[0].any() and mask[-1].any() and mask[:, 0].any() and mask[:, -1].any(), (
            slot.id,
            "letter mask is not tight-cropped",
        )
        alpha_ious[slot.id] = verify_sprite(
            args.out / "sprites" / f"{slot.id}.png", mask, slot_padding(slot.role)
        )
    manifest_summary = _verify_manifest(args.out)
    report = {
        "manifest": manifest_summary,
        "silver_color_linear_rgba": SILVER,
        "letter_roughness": [LETTER_ROUGHNESS, LETTER_WELD_ROUGHNESS],
        "slots": mesh_reports,
        "alpha_iou": alpha_ious,
    }
    (args.out / "banner-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print("BANNER VERIFY PASSED: studio rig, meshes, satin silver, tight crop, contours, alpha")


if __name__ == "__main__":
    main()

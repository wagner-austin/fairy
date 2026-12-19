"""Verify the silver MERRY CHRISTMAS + ice-blue heart meshes, shaders, contours, and manifest."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path

import bpy
import numpy as np
from numpy.typing import NDArray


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


def _verify_cool_studio() -> None:
    from balloon_banner import COOL_FLAG, COOL_LIGHT, COOL_PERIMETER, STUDIO_MATTE_BG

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
    lights = [obj for obj in bpy.context.scene.objects if obj.type == "LIGHT"]
    assert lights, "No studio lights present"
    for light_obj in lights:
        assert all(
            math.isclose(a, b, abs_tol=1e-6)
            for a, b in zip(light_obj.data.color, COOL_LIGHT, strict=True)
        ), f"Studio light color mismatch: {light_obj.name}"


def _verify_foil_object(
    obj_id: str,
    holes: int,
    expected_color: tuple[float, float, float, float],
    *,
    require_authored: bool,
) -> dict[str, str | int | bool | float]:
    from balloon_studio import inspect_mesh

    obj = bpy.data.objects[obj_id]
    mesh = obj.data
    report = inspect_mesh(obj)
    euler = len(mesh.vertices) - len(mesh.edges) + len(mesh.polygons)
    expected_euler = 2 - 2 * holes
    assert euler == expected_euler, (obj_id, euler, expected_euler)
    if require_authored:
        assert obj["photo_traced"] is False
    for material, roughness in zip(mesh.materials, (0.075, 0.10), strict=True):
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
            assert min(ys) < 0 < max(ys) and max(ys) - min(ys) < 0.001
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


def _verify_sprite_item(
    slot_id: str,
    role: str,
    row: int | None,
    item: dict[str, object],
    sprites_dir: Path,
    stage_size: int,
) -> tuple[int, tuple[float, float, float] | None]:
    assert item["role"] == role
    assert item["row"] == row
    assert item["image"] == f"sprites/{slot_id}.png"
    assert item["x"] >= 0 and item["x"] + item["width"] <= stage_size
    assert item["y"] >= 0 and item["y"] + item["height"] <= stage_size
    assert item["colliders"]
    image = bpy.data.images.load(str(sprites_dir / f"{slot_id}.png"), check_existing=False)
    width, height = int(image.size[0]), int(image.size[1])
    assert (width, height) == (item["width"] * 2, item["height"] * 2), (slot_id, (width, height))
    flat = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(flat)
    rgba = flat.reshape(height, width, 4)[::-1]
    alpha = rgba[:, :, 3]
    components_any = _count_alpha_components(alpha, 0.0)
    components_half = _count_alpha_components(alpha, 0.5)
    assert components_any == 1, f"{slot_id}: stray alpha>0 islands ({components_any})"
    assert components_half == 1, f"{slot_id}: stray alpha>128 islands ({components_half})"
    heart_rgb: tuple[float, float, float] | None = None
    if role == "heart":
        opaque = alpha > (200.0 / 255.0)
        assert int(np.count_nonzero(opaque)) > 0, f"{slot_id}: empty opaque mask"
        srgb = rgba[opaque, :3].astype(np.float64) * 255.0
        mean_r, mean_g, mean_b = (
            float(srgb[:, 0].mean()),
            float(srgb[:, 1].mean()),
            float(srgb[:, 2].mean()),
        )
        assert mean_r >= 155.0 and mean_g >= 195.0 and mean_b >= 210.0, (
            slot_id,
            (mean_r, mean_g, mean_b),
        )
        assert mean_b > mean_g > mean_r, (slot_id, (mean_r, mean_g, mean_b))
        heart_rgb = (round(mean_r, 2), round(mean_g, 2), round(mean_b, 2))
    bpy.data.images.remove(image)
    for box in item["colliders"]:
        assert 0 <= box["x"] < box["x"] + box["width"] <= item["width"]
        assert 0 <= box["y"] < box["y"] + box["height"] <= item["height"]
    return components_any, heart_rgb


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
    heart_opaque_mean_rgb: tuple[float, float, float] | None = None
    for slot, item in zip(BANNER_SLOTS, items, strict=True):
        count, heart_rgb = _verify_sprite_item(
            slot.id, slot.role, slot.row, item, sprites_dir, STAGE_SIZE
        )
        alpha_components[slot.id] = count
        if heart_rgb is not None:
            heart_opaque_mean_rgb = heart_rgb
    assert heart_opaque_mean_rgb is not None, "Heart sprite missing from manifest"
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
        "heart_opaque_mean_srgb_255": list(heart_opaque_mean_rgb),
    }


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_banner import BANNER_SLOTS, NEW_LETTER_CANONICAL_IDS, PADDING, SILVER
    from balloon_banner_masks import new_letter_bounds, new_letter_mask
    from balloon_contour_verify import verify_contours
    from balloon_heart import HEART_BOUNDS, ICE_BLUE, heart_mask
    from balloon_reference import Letter
    from balloon_sprites import verify_sprite

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    _verify_cool_studio()
    new_slots = tuple(slot for slot in BANNER_SLOTS if slot.id in NEW_LETTER_CANONICAL_IDS)
    contour_letters = (
        *(Letter(slot.id, new_letter_bounds(slot.letter_char), slot.holes) for slot in new_slots),
        Letter("15_HEART", HEART_BOUNDS, 0),
    )
    verify_contours(args.out, contour_letters, report_name="banner-contour-report.json")
    mesh_reports: list[dict[str, str | int | bool | float]] = []
    for slot in BANNER_SLOTS:
        color = ICE_BLUE if slot.role == "heart" else SILVER
        mesh_reports.append(
            _verify_foil_object(
                slot.id,
                slot.holes,
                color,
                require_authored=(slot.source_id is None or slot.role == "heart"),
            )
        )
    alpha_ious: dict[str, float] = {}
    for slot in new_slots:
        mask = new_letter_mask(slot.letter_char)
        alpha_ious[slot.id] = verify_sprite(args.out / "sprites" / f"{slot.id}.png", mask, PADDING)
    alpha_ious["15_HEART"] = verify_sprite(
        args.out / "sprites" / "15_HEART.png", heart_mask(), PADDING
    )
    manifest_summary = _verify_manifest(args.out)
    report = {
        "manifest": manifest_summary,
        "silver_color_linear_rgba": SILVER,
        "ice_blue_color_linear_rgba": ICE_BLUE,
        "slots": mesh_reports,
        "alpha_iou": alpha_ious,
    }
    (args.out / "banner-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print("BANNER VERIFY PASSED: meshes, silver/ice-blue shaders, contours, alpha, manifest")


if __name__ == "__main__":
    main()

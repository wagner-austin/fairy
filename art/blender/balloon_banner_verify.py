"""Verify the silver MERRY CHRISTMAS + ice-blue heart meshes, shaders, contours, and manifest."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy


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
) -> None:
    assert item["role"] == role
    assert item["row"] == row
    assert item["image"] == f"sprites/{slot_id}.png"
    assert item["x"] >= 0 and item["x"] + item["width"] <= stage_size
    assert item["y"] >= 0 and item["y"] + item["height"] <= stage_size
    assert item["colliders"]
    image = bpy.data.images.load(str(sprites_dir / f"{slot_id}.png"), check_existing=False)
    assert tuple(image.size) == (item["width"] * 2, item["height"] * 2), (
        slot_id,
        tuple(image.size),
    )
    bpy.data.images.remove(image)
    for box in item["colliders"]:
        assert 0 <= box["x"] < box["x"] + box["width"] <= item["width"]
        assert 0 <= box["y"] < box["y"] + box["height"] <= item["height"]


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
    for slot, item in zip(BANNER_SLOTS, items, strict=True):
        _verify_sprite_item(slot.id, slot.role, slot.row, item, sprites_dir, STAGE_SIZE)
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
    }


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_banner import (
        BANNER_SLOTS,
        NEW_LETTER_CANONICAL_IDS,
        PADDING,
        SILVER,
        new_letter_bounds,
        new_letter_mask,
    )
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

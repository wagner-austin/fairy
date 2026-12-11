"""Verify the HAPPY GRADUATION meshes, contours, sprites and manifest."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy

GOLD = (0.95, 0.56, 0.008, 1.0)


def _verify_new_letter_mesh(letter_id: str, holes: int) -> dict[str, str | int | bool | float]:
    from balloon_studio import inspect_mesh

    obj = bpy.data.objects[letter_id]
    mesh = obj.data
    report = inspect_mesh(obj)
    euler = len(mesh.vertices) - len(mesh.edges) + len(mesh.polygons)
    expected_euler = 2 - 2 * holes
    assert euler == expected_euler, (letter_id, euler, expected_euler)
    assert obj["photo_traced"] is False
    for material, roughness in zip(mesh.materials, (0.075, 0.10), strict=True):
        shader = material.node_tree.nodes["Principled BSDF"]
        assert all(
            math.isclose(a, b, abs_tol=1e-6)
            for a, b in zip(shader.inputs["Base Color"].default_value, GOLD, strict=True)
        )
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
    from balloon_graduation import GRADUATION_SLOTS, STAGE_SIZE

    manifest = json.loads((out_dir / "sprites.json").read_text())
    assert manifest["version"] == 1
    assert manifest["stageWidth"] == STAGE_SIZE
    assert manifest["stageHeight"] == STAGE_SIZE
    assert manifest["pixelRatio"] == 2
    items = manifest["letters"]
    assert len(items) == len(GRADUATION_SLOTS) == 16
    assert [item["id"] for item in items] == [slot.id for slot in GRADUATION_SLOTS]
    sprites_dir = out_dir / "sprites"
    actual_pngs = sorted(p.name for p in sprites_dir.glob("*.png"))
    expected_pngs = sorted(f"{slot.id}.png" for slot in GRADUATION_SLOTS)
    assert actual_pngs == expected_pngs, (actual_pngs, expected_pngs)
    for slot, item in zip(GRADUATION_SLOTS, items, strict=True):
        _verify_sprite_item(slot.id, slot.role, slot.row, item, sprites_dir, STAGE_SIZE)
    _assert_non_overlapping(items)
    row0 = "".join(item["id"].split("_", 1)[1] for item in items if item["row"] == 0)
    row1 = "".join(item["id"].split("_", 1)[1] for item in items if item["row"] == 1)
    assert row0 == "HAPPY", row0
    assert row1 == "GRADUATION", row1
    return {
        "row0": row0,
        "row1": row1,
        "sprite_count": len(items),
        "stage_size": STAGE_SIZE,
    }


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_contour_verify import verify_contours
    from balloon_graduation import (
        GRADUATION_SLOTS,
        NEW_LETTER_IDS,
        PADDING,
        STUDIO_CENTER_BOUNDS,
        new_letter_mask,
    )
    from balloon_reference import Letter
    from balloon_sprites import verify_sprite
    from balloon_verify import verify_studio_materials

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    verify_studio_materials()
    new_slots = tuple(slot for slot in GRADUATION_SLOTS if slot.id in NEW_LETTER_IDS)
    new_letters = tuple(Letter(slot.id, STUDIO_CENTER_BOUNDS, slot.holes) for slot in new_slots)
    verify_contours(args.out, new_letters, report_name="graduation-contour-report.json")
    mesh_reports: list[dict[str, str | int | bool | float]] = []
    alpha_ious: dict[str, float] = {}
    for slot in new_slots:
        mesh_reports.append(_verify_new_letter_mesh(slot.id, slot.holes))
        mask = new_letter_mask(slot.id)
        alpha_ious[slot.id] = verify_sprite(args.out / "sprites" / f"{slot.id}.png", mask, PADDING)
    manifest_summary = _verify_manifest(args.out)
    report = {
        "manifest": manifest_summary,
        "new_letters": mesh_reports,
        "new_letter_alpha_iou": alpha_ious,
    }
    (args.out / "graduation-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print("GRADUATION VERIFY PASSED: meshes, gold shader, contours, alpha, manifest")


if __name__ == "__main__":
    main()

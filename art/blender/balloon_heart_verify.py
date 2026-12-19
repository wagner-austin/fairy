"""Verify the delivered heart mesh, material, alpha and native collision pair."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_contour_verify import verify_contours
    from balloon_heart import HEART_BOUNDS, ICE_BLUE, heart_mask
    from balloon_reference import Letter, trace
    from balloon_sprites import verify_sprite
    from balloon_studio import inspect_mesh
    from balloon_verify import contact_trial, verify_studio_materials

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--baseline-manifest", required=True, type=Path)
    parser.add_argument("--physics-libs", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    obj = bpy.data.objects["14_HEART"]
    mesh = obj.data
    mesh_report = inspect_mesh(obj)
    assert len(mesh.vertices) - len(mesh.edges) + len(mesh.polygons) == 2
    assert obj["photo_traced"] is False
    for material, roughness in zip(mesh.materials, (0.075, 0.10), strict=True):
        shader = material.node_tree.nodes["Principled BSDF"]
        assert all(
            math.isclose(a, b, abs_tol=1e-6)
            for a, b in zip(shader.inputs["Base Color"].default_value, ICE_BLUE, strict=True)
        )
        assert shader.inputs["Metallic"].default_value == 1
        assert math.isclose(shader.inputs["Roughness"].default_value, roughness, abs_tol=1e-6)
        assert math.isclose(shader.inputs["Coat Weight"].default_value, 0.03, abs_tol=1e-6)
    verify_studio_materials()
    verify_contours(
        args.out, (Letter("14_HEART", HEART_BOUNDS, 0),), report_name="heart-contour-report.json"
    )
    for face in mesh.polygons:
        if face.material_index == 1:
            ys = [mesh.vertices[i].co.y for i in face.vertices]
            assert min(ys) < 0 < max(ys) and max(ys) - min(ys) < 0.001
    mask = heart_mask()
    iou = verify_sprite(args.out / "sprites/14_HEART.png", mask, 6)
    manifest = json.loads((args.out / "sprites.json").read_text())
    baseline = json.loads(args.baseline_manifest.read_text())
    baseline["letters"] = [item for item in baseline["letters"] if item["id"] != "14_HEART"]
    assert manifest["letters"][:-1] == baseline["letters"]
    assert len(manifest["letters"]) == 14
    sprite = manifest["letters"][-1]
    assert sprite["id"] == "14_HEART"
    assert sprite["x"] + sprite["width"] <= 1200 and sprite["y"] >= 0
    assert sprite["y"] + sprite["height"] < min(item["y"] for item in baseline["letters"])
    assert sprite["colliders"]
    for collider in sprite["colliders"]:
        assert 0 <= collider["x"] < collider["x"] + collider["width"] <= sprite["width"]
        assert 0 <= collider["y"] < collider["y"] + collider["height"] <= sprite["height"]
    masks = [mask, trace(args.reference)[2]]
    pair = ((0, "14_HEART", -0.3, 0.3), (1, "03_P", 0.3, -0.3))
    assert contact_trial(args.physics_libs, masks, pair) == contact_trial(
        args.physics_libs, masks, pair
    )
    report = {
        **mesh_report,
        "alpha_iou_vs_original_heart_mask": iou,
        "body_color_linear_rgba": ICE_BLUE,
        "bounds_reference_pixels": HEART_BOUNDS,
        "height_m": max(v.co.z for v in mesh.vertices) - min(v.co.z for v in mesh.vertices),
        "depth_m": max(v.co.y for v in mesh.vertices) - min(v.co.y for v in mesh.vertices),
        "original_thirteen_manifest_entries_unchanged": True,
        "native_heart_letter_contact": "passed; <2mm penetration; deterministic repeat",
    }
    (args.out / "heart-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print("HEART VERIFY PASSED: sealed mesh, foil shader, smooth contour, alpha, layout, contact")


if __name__ == "__main__":
    main()

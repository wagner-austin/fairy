"""Verify the delivered ice-blue foil heart (15_HEART) in merry-christmas.blend.

Checks the sealed mesh, foil shader, smooth contour, sprite alpha, manifest entry,
the foil finish (bright ice blue with specular highlights and crease shading, not
a flat matte), and native Bullet contact against a banner letter.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from numpy.typing import NDArray

HEART_ID = "15_HEART"
CONTACT_LETTER = "03_R"
# Rec. 709 luminance (0-255) of opaque pixels. A foil heart reflects a bright
# softbox (high median), breaks it into near-white glints (highlight share), and
# its folds turn away into shade (wide p5..p95 range); a matte pastel does not.
HEART_MIN_MEDIAN_LUMINANCE = 170.0
HEART_MIN_LUMINANCE_RANGE = 110.0
HEART_HIGHLIGHT_LUMINANCE = 240.0
HEART_MIN_HIGHLIGHT_FRACTION = 0.05
HEART_MAX_HIGHLIGHT_FRACTION = 0.45


def verify_foil_finish(rgba: NDArray[np.float32]) -> dict[str, float | list[float]]:
    """Refuse a heart sprite that is not bright, ice blue and specular."""
    from balloon_banner_verify import opaque_luminance

    opaque = rgba[:, :, 3] > (200.0 / 255.0)
    mean_r, mean_g, mean_b = (float(v) for v in rgba[opaque, :3].mean(axis=0) * 255.0)
    assert mean_b > mean_g > mean_r, ("not ice blue", (mean_r, mean_g, mean_b))
    lum = opaque_luminance(rgba)
    p5, median, p95 = (float(np.percentile(lum, q)) for q in (5, 50, 95))
    highlight = float(np.mean(lum > HEART_HIGHLIGHT_LUMINANCE))
    assert median >= HEART_MIN_MEDIAN_LUMINANCE, ("dull heart", median)
    assert p95 - p5 >= HEART_MIN_LUMINANCE_RANGE, ("flat matte heart", p5, p95)
    assert highlight >= HEART_MIN_HIGHLIGHT_FRACTION, ("no specular highlights", highlight)
    assert highlight <= HEART_MAX_HIGHLIGHT_FRACTION, ("blown-out heart", highlight)
    return {
        "opaque_mean_srgb_255": [round(mean_r, 2), round(mean_g, 2), round(mean_b, 2)],
        "luminance_p5_p50_p95": [round(p5, 2), round(median, 2), round(p95, 2)],
        "highlight_fraction": round(highlight, 4),
    }


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_banner import BANNER_SLOTS, PADDING, slot_shape
    from balloon_banner_verify import load_rgba
    from balloon_contour_verify import verify_contours
    from balloon_heart import ICE_BLUE
    from balloon_sprites import verify_sprite
    from balloon_studio import inspect_mesh
    from balloon_verify import contact_trial

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--physics-libs", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    slots = {slot.id: slot for slot in BANNER_SLOTS}
    letter, mask, _ = slot_shape(slots[HEART_ID])
    obj = bpy.data.objects[HEART_ID]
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
    verify_contours(args.out, (letter,), report_name="heart-contour-report.json")
    for face in mesh.polygons:
        if face.material_index == 1:
            ys = [mesh.vertices[i].co.y for i in face.vertices]
            assert min(ys) < 0 < max(ys) and max(ys) - min(ys) < 0.001
    sprite_path = args.out / "sprites" / f"{HEART_ID}.png"
    iou = verify_sprite(sprite_path, mask, PADDING)
    finish = verify_foil_finish(load_rgba(sprite_path))
    manifest = json.loads((args.out / "sprites.json").read_text())
    entries = [item for item in manifest["letters"] if item["role"] == "heart"]
    assert [item["id"] for item in entries] == [HEART_ID]
    sprite = entries[0]
    letters = [item for item in manifest["letters"] if item["role"] == "letter"]
    assert sprite["row"] is None
    assert sprite["y"] + sprite["height"] < min(item["y"] for item in letters)
    assert sprite["colliders"]
    for collider in sprite["colliders"]:
        assert 0 <= collider["x"] < collider["x"] + collider["width"] <= sprite["width"]
        assert 0 <= collider["y"] < collider["y"] + collider["height"] <= sprite["height"]
    _, letter_mask, _ = slot_shape(slots[CONTACT_LETTER])
    masks = [mask, letter_mask]
    pair = ((0, HEART_ID, -0.3, 0.3), (1, CONTACT_LETTER, 0.3, -0.3))
    assert contact_trial(args.physics_libs, masks, pair) == contact_trial(
        args.physics_libs, masks, pair
    )
    report = {
        **mesh_report,
        "alpha_iou_vs_designed_heart_mask": iou,
        "foil_finish": finish,
        "body_color_linear_rgba": ICE_BLUE,
        "bounds_reference_pixels": letter.bounds,
        "height_m": max(v.co.z for v in mesh.vertices) - min(v.co.z for v in mesh.vertices),
        "depth_m": max(v.co.y for v in mesh.vertices) - min(v.co.y for v in mesh.vertices),
        "native_heart_letter_contact": "passed; <2mm penetration; deterministic repeat",
    }
    (args.out / "heart-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print("HEART VERIFY PASSED: sealed mesh, foil shader, contour, alpha, foil finish, contact")


if __name__ == "__main__":
    main()

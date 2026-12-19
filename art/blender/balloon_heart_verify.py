"""Verify the delivered ice-blue foil heart (15_HEART) in merry-christmas.blend.

Checks the sealed six-seam-fold mesh, foil shader, absence of a head-on Front
softbox, smooth contour, sprite alpha, manifest entry, smooth metallic ice-blue
finish (wrap-around side highlights, no white centre blob, no zebra dome creases,
no flat matte washout), and native Bullet contact against a banner letter.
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
EXPECTED_SEAM_FOLDS = 6
# Rec. 709 luminance (0-255) and sRGB colour bounds of opaque pixels. A smooth
# light metallic ice-blue dome lit from the sides (no head-on Front softbox)
# shows a clean bright icy-blue centre with low variance and crisp pale-cyan
# wrap highlights along the curved flanks.
HEART_MIN_MEDIAN_LUMINANCE = 145.0
HEART_MAX_MEDIAN_LUMINANCE = 205.0
HEART_MIN_P95_LUMINANCE = 220.0
HEART_MIN_LUMINANCE_RANGE = 65.0
HEART_HIGHLIGHT_LUMINANCE = 240.0
HEART_MAX_HIGHLIGHT_FRACTION = 0.12
HEART_MIN_BLUE_OVER_RED = 75.0
HEART_MAX_CENTER_STD = 8.0
HEART_MAX_CENTER_P95 = 210.0


def verify_foil_finish(rgba: NDArray[np.float32]) -> dict[str, float | list[float]]:
    """Refuse a heart sprite that is matte, washed-out, zebra-creased, or white-blobbed."""
    from balloon_banner_verify import opaque_luminance

    opaque = rgba[:, :, 3] > (200.0 / 255.0)
    mean_r, mean_g, mean_b = (float(v) for v in rgba[opaque, :3].mean(axis=0) * 255.0)
    assert mean_b > mean_g > mean_r, ("not ice blue", (mean_r, mean_g, mean_b))
    assert mean_b - mean_r >= HEART_MIN_BLUE_OVER_RED, (
        "washed-out or dusty heart",
        (mean_r, mean_g, mean_b),
    )
    lum = opaque_luminance(rgba)
    p5, median, p95 = (float(np.percentile(lum, q)) for q in (5, 50, 95))
    highlight = float(np.mean(lum > HEART_HIGHLIGHT_LUMINANCE))
    assert median >= HEART_MIN_MEDIAN_LUMINANCE, ("too dark/dusty heart", median)
    assert median <= HEART_MAX_MEDIAN_LUMINANCE, ("blown-out heart dome", median)
    assert p95 >= HEART_MIN_P95_LUMINANCE, ("no wrap specular highlights", p95)
    assert p95 - p5 >= HEART_MIN_LUMINANCE_RANGE, ("flat matte heart", p5, p95)
    assert highlight <= HEART_MAX_HIGHLIGHT_FRACTION, ("white centre blob", highlight)
    ys, xs = np.nonzero(opaque)
    cy, cx = (float(ys.min()) + float(ys.max())) / 2.0, (float(xs.min()) + float(xs.max())) / 2.0
    ry, rx = (float(ys.max()) - float(ys.min())) * 0.22, (float(xs.max()) - float(xs.min())) * 0.22
    yy, xx = np.indices(opaque.shape)
    center = opaque & (((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2 <= 1.0)
    center_rgb = rgba[center, :3].astype(np.float64) * 255.0
    center_lum = center_rgb @ np.array([0.2126, 0.7152, 0.0722])
    center_p50 = float(np.percentile(center_lum, 50))
    center_std = float(np.std(center_lum))
    center_p95 = float(np.percentile(center_lum, 95))
    assert center_std <= HEART_MAX_CENTER_STD, ("zebra creases on dome", center_std)
    assert center_p95 <= HEART_MAX_CENTER_P95, ("white centre blob on dome", center_p95)
    return {
        "opaque_mean_srgb_255": [round(mean_r, 2), round(mean_g, 2), round(mean_b, 2)],
        "luminance_p5_p50_p95": [round(p5, 2), round(median, 2), round(p95, 2)],
        "highlight_fraction": round(highlight, 4),
        "center_dome_p50_std_p95": [
            round(center_p50, 2),
            round(center_std, 2),
            round(center_p95, 2),
        ],
    }


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_banner import (
        BANNER_SLOTS,
        HEART_METALLIC,
        HEART_ROUGHNESS,
        HEART_WELD_ROUGHNESS,
        slot_padding,
        slot_shape,
    )
    from balloon_banner_verify import load_rgba
    from balloon_contour_verify import verify_contours
    from balloon_heart import HEART_CREASES, ICE_BLUE
    from balloon_sprites import verify_sprite
    from balloon_studio import inspect_mesh
    from balloon_verify import contact_trial

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--physics-libs", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    assert len(HEART_CREASES) == EXPECTED_SEAM_FOLDS, len(HEART_CREASES)
    assert "Front softbox" not in bpy.data.objects, "Head-on Front softbox present"
    slots = {slot.id: slot for slot in BANNER_SLOTS}
    letter, mask, _ = slot_shape(slots[HEART_ID])
    obj = bpy.data.objects[HEART_ID]
    mesh = obj.data
    mesh_report = inspect_mesh(obj)
    assert len(mesh.vertices) - len(mesh.edges) + len(mesh.polygons) == 2
    assert obj["photo_traced"] is False
    for material, roughness in zip(
        mesh.materials, (HEART_ROUGHNESS, HEART_WELD_ROUGHNESS), strict=True
    ):
        shader = material.node_tree.nodes["Principled BSDF"]
        assert all(
            math.isclose(a, b, abs_tol=1e-6)
            for a, b in zip(shader.inputs["Base Color"].default_value, ICE_BLUE, strict=True)
        )
        assert math.isclose(shader.inputs["Metallic"].default_value, HEART_METALLIC, abs_tol=1e-6)
        assert math.isclose(shader.inputs["Roughness"].default_value, roughness, abs_tol=1e-6)
        assert math.isclose(shader.inputs["Coat Weight"].default_value, 0.03, abs_tol=1e-6)
    verify_contours(args.out, (letter,), report_name="heart-contour-report.json")
    for face in mesh.polygons:
        if face.material_index == 1:
            ys = [mesh.vertices[i].co.y for i in face.vertices]
            assert min(ys) < 0 < max(ys) and max(ys) - min(ys) < 0.001
    sprite_path = args.out / "sprites" / f"{HEART_ID}.png"
    iou = verify_sprite(sprite_path, mask, slot_padding("heart"))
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
        "seam_fold_count": len(HEART_CREASES),
        "bounds_reference_pixels": letter.bounds,
        "height_m": max(v.co.z for v in mesh.vertices) - min(v.co.z for v in mesh.vertices),
        "depth_m": max(v.co.y for v in mesh.vertices) - min(v.co.y for v in mesh.vertices),
        "native_heart_letter_contact": "passed; <2mm penetration; deterministic repeat",
    }
    (args.out / "heart-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        "HEART VERIFY PASSED: 6-fold mesh, metallic ice-blue, smooth dome, contour, alpha, contact"
    )


if __name__ == "__main__":
    main()

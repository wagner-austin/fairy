"""Derive lamp-on and lamp-off AgX PNGs from one multilayer light-group EXR with zero re-render.

Runs under Blender 5.0.1 so both lamp states pass independently through the exact
``AgX - Base Contrast`` + ``exposure = 0.55`` view transform configured in ``cat_room.py``.
Supports both a single room EXR (with optional A1/A2 report generation) and a clip directory
of ``frame_NNN_groups.exr`` files (A3).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments after Blender's ``--``."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--exr", type=Path, default=None, help="single multilayer EXR input")
    parser.add_argument("--out-on", type=Path, default=None, help="lamp-on AgX PNG output")
    parser.add_argument("--out-off", type=Path, default=None, help="lamp-off AgX PNG output")
    parser.add_argument("--native-png", type=Path, default=None, help="native frame PNG (Check A)")
    parser.add_argument(
        "--approved-png", type=Path, default=None, help="area-scaled approved room PNG (Check B)"
    )
    parser.add_argument("--report", type=Path, default=None, help="JSON metrics report output")
    parser.add_argument("--clip-dir", type=Path, default=None, help="clip folder with *_groups.exr")
    parser.add_argument("--out-on-dir", type=Path, default=None, help="lamp-on PNG dir (A3 batch)")
    parser.add_argument(
        "--out-off-dir", type=Path, default=None, help="lamp-off PNG dir (A3 batch)"
    )
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    single = args.exr is not None
    batch = args.clip_dir is not None
    if single == batch:
        parser.error("pass either --exr (single mode) or --clip-dir (batch mode), not both")
    if single and (args.out_on is None or args.out_off is None):
        parser.error("--exr requires --out-on and --out-off")
    if batch and (args.out_on_dir is None or args.out_off_dir is None):
        parser.error("--clip-dir requires --out-on-dir and --out-off-dir")
    return args


def _configure_agx(scene: bpy.types.Scene) -> None:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.55


def _save_agx_png(scene: bpy.types.Scene, linear_rgb: np.ndarray, out_path: Path) -> None:
    height, width, _ = linear_rgb.shape
    rgba = np.ones((height, width, 4), dtype=np.float32)
    # OpenEXR scanlines run top-to-bottom; Blender Image.pixels runs bottom-to-top.
    rgba[:, :, :3] = np.clip(linear_rgb[::-1, :, :], 0.0, None)
    img = bpy.data.images.new(
        "LampAgX", width=width, height=height, alpha=True, float_buffer=True
    )
    try:
        img.colorspace_settings.name = "Linear Rec.709"
        img.pixels.foreach_set(rgba.ravel())
        settings = scene.render.image_settings
        settings.media_type = "IMAGE"
        settings.file_format = "PNG"
        settings.color_mode = "RGBA"
        settings.color_depth = "8"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.parent / f".{out_path.name}.tmp.png"
        img.save_render(str(tmp), scene=scene)
        os.replace(tmp, out_path)
    finally:
        bpy.data.images.remove(img)


def _load_srgb_u8(png_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(png_path), check_existing=False)
    try:
        img.colorspace_settings.name = "Non-Color"
        width, height = int(img.size[0]), int(img.size[1])
        buf = np.empty(width * height * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        rgba = buf.reshape(height, width, 4)[::-1, :, :3]
        return np.asarray(np.clip(np.rint(rgba * 255.0), 0, 255), dtype=np.uint8)
    finally:
        bpy.data.images.remove(img)


def _process_one(
    scene: bpy.types.Scene, exr_path: Path, out_on: Path, out_off: Path
) -> dict[str, object]:
    from cat_clip_state import file_sha256
    from lamp_exr import read_lamp_groups

    groups = read_lamp_groups(exr_path)
    linear_on = groups.sun + groups.sky + groups.lamp
    linear_off = groups.sun + groups.sky
    _save_agx_png(scene, linear_on, out_on)
    _save_agx_png(scene, linear_off, out_off)
    return {
        "exr_sha256": file_sha256(exr_path),
        "lamp_on_sha256": file_sha256(out_on),
        "lamp_off_sha256": file_sha256(out_off),
        "width": groups.width,
        "height": groups.height,
        "linear_conservation_mean_abs": round(groups.conservation_mean_abs, 6),
        "linear_conservation_max_abs": round(groups.conservation_max_abs, 6),
        "linear_conservation_rel_max": round(groups.conservation_max_rel, 6),
    }


def main() -> None:
    """Convert one room EXR or a clip directory of EXRs into lamp-on and lamp-off AgX PNGs."""
    studio_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(studio_dir))
    from cat_clip_state import atomic_write_text
    from lamp_exr import (
        evaluate_lamp_on_vs_approved,
        evaluate_lamp_on_vs_native,
        evaluate_parker_lamp_reach,
    )

    args = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    _configure_agx(scene)

    if args.exr is not None:
        report = _process_one(scene, args.exr, args.out_on, args.out_off)
        on_u8 = _load_srgb_u8(args.out_on)
        off_u8 = _load_srgb_u8(args.out_off)
        reach = evaluate_parker_lamp_reach(on_u8, off_u8)
        report["a1"] = reach["a1"]
        report["check_c"] = reach["check_c"]
        report["check_a"] = (
            evaluate_lamp_on_vs_native(on_u8, _load_srgb_u8(args.native_png))
            if args.native_png is not None
            else None
        )
        report["check_b"] = (
            evaluate_lamp_on_vs_approved(on_u8, _load_srgb_u8(args.approved_png))
            if args.approved_png is not None
            else None
        )
        if args.report is not None:
            atomic_write_text(args.report, json.dumps(report, indent=2) + "\n")
        print("LAMP_DERIVED", json.dumps(report))
        return

    exrs = sorted(args.clip_dir.glob("frame_*_groups.exr"))
    if not exrs:
        raise RuntimeError(f"no frame_*_groups.exr files found in {args.clip_dir}")
    derived: list[dict[str, object]] = []
    for exr_path in exrs:
        stem = exr_path.name.removesuffix("_groups.exr")
        out_on = args.out_on_dir / f"{stem}.png"
        out_off = args.out_off_dir / f"{stem}.png"
        entry = _process_one(scene, exr_path, out_on, out_off)
        entry["frame_stem"] = stem
        derived.append(entry)
    print("LAMP_BATCH_DERIVED", json.dumps({"count": len(derived), "frames": derived}))


if __name__ == "__main__":
    main()

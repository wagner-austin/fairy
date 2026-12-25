"""Render the cat on the shared Bear studio or in her room, whole or as a 1:1 crop.

No denoiser runs in either scene: single hairs and fibres are what the picture is for.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

# view: (pose, point looked at, elevation, turn about her, distance, height of the frame)
VIEWS = {
    "left": ("leftward", (0.0, -0.005, 0.232), 3.0, 90.0, 1.70, 0.719),
    "right": ("rightward", (0.0, -0.005, 0.232), 3.0, -90.0, 1.70, 0.719),
    "front": ("facing", (0.0, 0.0, 0.219), 5.0, 0.0, 1.45, 0.555),
    "back": ("square", (0.0, 0.0, 0.222), 5.0, 180.0, 2.20, 0.540),
    "portrait": ("facing", (0.0, -0.28, 0.362), 5.0, 0.0, 1.17, 0.190),
    "lie": ("curled", (0.015, -0.01, 0.135), 14.0, 0.0, 1.45, 0.500),
    "face": ("curled", (0.166, -0.080, 0.182), 6.0, 0.0, 1.17, 0.200),
}


def parse_args() -> argparse.Namespace:
    """Read the arguments after Blender's ``--``."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scene", choices=("studio", "room"), required=True)
    parser.add_argument("--views", default="lie", help=f"studio cameras, of {','.join(VIEWS)}")
    parser.add_argument("--device", choices=("optix", "cuda"), default="optix")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--hairs", type=int, default=2_600_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--width", type=int, default=3840)
    parser.add_argument("--height", type=int, default=2160)
    parser.add_argument("--crop", default="", help="left,top,right,bottom in final pixels")
    parser.add_argument("--save", action="store_true", help="also write the editable scene")
    parser.add_argument(
        "--record-only",
        action="store_true",
        help="build the selected pose without rendering and write build.json",
    )
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.scene == "room" and args.views != "lie":
        parser.error("the room has one camera; --views belongs to the studio")
    if not set(args.views.split(",")) <= set(VIEWS):
        parser.error(f"--views takes {','.join(VIEWS)}")
    if not args.record_only and len({VIEWS[view][0] for view in args.views.split(",")}) > 1:
        parser.error("one render run builds one pose; ask for standing and curled views apart")
    return args


def _border(scene: bpy.types.Scene, crop: str, width: int, height: int) -> None:
    if not crop:
        return
    left, top, right, bottom = (int(v) for v in crop.split(","))
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError(f"crop {crop} is outside {width}x{height}")
    render = scene.render
    render.use_border = render.use_crop_to_border = True
    render.border_min_x, render.border_max_x = left / width, right / width
    render.border_min_y, render.border_max_y = 1 - bottom / height, 1 - top / height


def _studio_camera(camera: bpy.types.Object, view: str) -> None:
    _, center, elevation, turn, distance, tall = VIEWS[view]
    a, e = math.radians(turn), math.radians(elevation)
    way = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    camera.location = Vector(center) + way * distance
    camera.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
    camera.data.sensor_fit = "VERTICAL"
    camera.data.lens = camera.data.sensor_height * distance / tall
    camera.data.dof.use_dof = False  # the sheets are sharp from whiskers to tail


def _write_record_only(
    out: Path,
    poses: list[str],
    hairs: int,
    seed: int,
    provenance: dict[str, str],
) -> None:
    """Build one or more poses from one skin without rendering and write ``build.json``."""
    from cat_record import record_stances

    recorded = record_stances(poses, hairs, seed)
    summary = {
        **provenance,
        "blender": bpy.app.version_string,
        "hairs": hairs,
        "seed": seed,
        **recorded,
    }
    (out / "build.json").write_text(json.dumps(summary, indent=2) + "\n")
    pose_map = recorded["poses"]
    if not isinstance(pose_map, dict):
        raise RuntimeError("recorded poses payload is not a mapping")
    print("RECORDED", json.dumps({k: v["root_array_sha256"] for k, v in pose_map.items()}))
    bound_errors = recorded["bound_errors"]
    if isinstance(bound_errors, list) and bound_errors:
        raise RuntimeError("; ".join(str(err) for err in bound_errors))


def main() -> None:
    """Build the chosen scene, render it on the GPU and record how."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from bear_studio import setup_studio
    from cat_markings import TONES
    from cat_model import build_cat
    from cat_pose import pose_by_name
    from cat_sculpt import SHA256
    from cat_sources import render_provenance
    from cat_studio import light_sheet, on_white, turn_lights

    for entry in VIEWS.values():
        pose_by_name(entry[0])
    args = parse_args()
    selected_poses = list(dict.fromkeys(VIEWS[view][0] for view in args.views.split(",")))
    args.out.mkdir(parents=True, exist_ok=False)
    pose = selected_poses[0]
    provenance = render_provenance(SHA256, TONES)
    if args.record_only:
        _write_record_only(args.out, selected_poses, args.hairs, args.seed, provenance)
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = setup_studio(
        "white" if args.scene == "studio" else "black", args.height, args.samples, args.device
    )
    scene = bpy.context.scene
    scene.cycles.seed = args.seed
    scene.cycles.use_adaptive_sampling = False  # it stops early on black fur and leaves grain
    scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
    if args.scene == "room":
        from cat_room import dress_room, layer

        with layer("seat"):
            cat = build_cat(pose, args.hairs, args.seed)
        dress_room(scene, cat, args.seed)
    else:
        build_cat(pose, args.hairs, args.seed)
        light_sheet(scene)
    _border(scene, args.crop, args.width, args.height)
    if scene.cycles.device != "GPU" or scene.cycles.use_denoising:
        raise RuntimeError("the cat renders on a GPU without a denoiser")
    if args.save:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(args.out / "emma.blend"))
    hashes = {}
    for view in args.views.split(","):
        target = args.out / ("emma.png" if args.scene == "room" else f"{view}.png")
        if args.scene == "studio":
            _studio_camera(camera, view)
            turn_lights(VIEWS[view][3])
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        if args.scene == "studio":
            on_white(target)
        hashes[target.name] = hashlib.sha256(target.read_bytes()).hexdigest()
    preferences = bpy.context.preferences.addons["cycles"].preferences
    facts = {
        **provenance,
        "blender": bpy.app.version_string,
        "command": sys.argv[sys.argv.index("--") + 1 :],
        "backend": preferences.compute_device_type,
        "devices": [d.name for d in preferences.devices if d.use],
        "samples": scene.cycles.samples,
        "seed": scene.cycles.seed,
        "hairs": args.hairs,
        "denoised": scene.cycles.use_denoising,
        "sha256": hashes,
    }
    (args.out / "render.json").write_text(json.dumps(facts, indent=1) + "\n")
    print("RENDERED", json.dumps(facts))


if __name__ == "__main__":
    main()

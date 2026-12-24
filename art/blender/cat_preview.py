"""Review one 16-sample view of Emma with the shared Bear camera and groom."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    """Render a still in a fresh directory and optionally retain an editable studio."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from bear_studio import aim_camera, setup_studio
    from cat_model import build_cat

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--view", choices=("front", "three", "side"), default="front")
    parser.add_argument("--device", choices=("cpu", "optix", "cuda"), required=True)
    parser.add_argument("--room", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.room and args.view != "front":
        parser.error("The room is framed for the front view")
    if bpy.app.version != (5, 0, 1):
        raise RuntimeError("Emma requires Blender 5.0.1")
    args.out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = setup_studio("black" if args.room else "white", 640, 16, args.device)
    aim_camera(cam, args.view)
    scene = bpy.context.scene
    scene.cycles.seed = 7
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    cam.location *= 1.13
    target = Vector((0, 0, 0.21))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.focus_distance = 1.29 if args.view != "side" else 1.39
    sources = ROOT / "assets/balloon-sources"
    hdri = json.loads((sources / "source.json").read_text())["environment"]
    path = sources / hdri["file"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != hdri["sha256"]:
        raise ValueError("Studio environment hash mismatch")
    world = scene.world.node_tree
    env = world.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(path))
    env.image.pack()
    bg = world.nodes["Background"]
    world.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.34
    build_cat(480000)
    if args.room:
        from cat_room import dress_room

        dress_room(scene)
    scene.render.filepath = str(args.out.resolve() / "emma.png")
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve() / "emma.blend"), compress=True)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()

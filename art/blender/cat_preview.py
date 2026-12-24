"""Review one 16-sample view of Emma with the shared Bear camera and groom."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]


def _detail(scene: bpy.types.Scene) -> None:
    """Leave a small share of the fine original strands in the denoised preview."""
    scene.cycles.use_denoising = False
    bpy.context.view_layer.cycles.denoising_store_passes = True
    tree = bpy.data.node_groups.new("Strand detail", "CompositorNodeTree")
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    source = tree.nodes.new("CompositorNodeRLayers")
    smooth = tree.nodes.new("CompositorNodeDenoise")
    mix = tree.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[0].default_value = 0.13
    out = tree.nodes.new("NodeGroupOutput")
    for layer, socket in (
        ("Image", "Image"),
        ("Denoising Normal", "Normal"),
        ("Denoising Albedo", "Albedo"),
    ):
        tree.links.new(source.outputs[layer], smooth.inputs[socket])
    tree.links.new(smooth.outputs["Image"], mix.inputs[6])
    tree.links.new(source.outputs["Image"], mix.inputs[7])
    tree.links.new(mix.outputs[2], out.inputs["Image"])
    scene.compositing_node_group = tree


def main() -> None:
    """Render a still in a fresh directory and optionally retain an editable studio."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from bear_studio import aim_camera, setup_studio
    from cat_model import build_cat
    from cat_pigment import Pigment

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--view", choices=("front", "three", "side", "back", "opposite"), default="front"
    )
    parser.add_argument("--device", choices=("cpu", "optix", "cuda"), required=True)
    parser.add_argument("--room", action="store_true")
    parser.add_argument("--pigment", nargs=4, type=Path, metavar=("LEFT", "RIGHT", "FRONT", "BACK"))
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.room and args.view != "front":
        parser.error("The room is framed for the front view")
    if bpy.app.version != (5, 0, 1):
        raise RuntimeError("Emma requires Blender 5.0.1")
    args.out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = setup_studio("black" if args.room else "white", 1024, 16, args.device)
    aim_camera(cam, "front")
    scene = bpy.context.scene
    scene.cycles.seed = 7
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if not args.room:
        from bear_mesh import H
        from cat_anatomy import HEIGHT

        angle = math.radians(
            {"side": 0, "opposite": 180, "back": 90, "front": -90, "three": -52}[args.view]
        )
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = H * (1455 if args.view in {"front", "back"} else 2048) / HEIGHT
        cam.data.dof.use_dof = False
        target = Vector((0 if args.view in {"side", "opposite"} else -0.061, 0, 636 * H / HEIGHT))
        cam.location = target + Vector(
            (
                2 * math.sin(angle),
                -2 * math.cos(angle),
                0.20 if args.view in {"front", "back"} else 0.26,
            )
        )
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.data.objects["LightRig"].rotation_euler.z = angle
        bpy.data.objects["Floor"].scale = (3, 3, 3)
        scene.view_settings.look = "AgX - Medium High Contrast"
        floor = bpy.data.objects["Floor"].data.materials[0].node_tree.nodes["Principled BSDF"]
        floor.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        tree = bpy.data.objects["Floor"].data.materials[0].node_tree
        path = tree.nodes.new("ShaderNodeLightPath")
        tree.links.new(path.outputs["Is Camera Ray"], floor.inputs["Emission Strength"])
        bpy.data.objects["Rim"].data.energy = 10
        _detail(scene)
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
    bg.inputs["Strength"].default_value = 0.21
    yaw = math.radians({"side": 29, "opposite": -29, "three": 14}.get(args.view, 0))
    if args.room:
        yaw = math.radians(58)
    pigment = Pigment.read(args.pigment) if args.pigment else None
    cat = build_cat(1450000, args.room, yaw, pigment)
    if args.room:
        from cat_room import dress_room

        dress_room(scene, cat)
    scene.render.filepath = str(args.out.resolve() / "emma.png")
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve() / "emma.blend"), compress=True)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()

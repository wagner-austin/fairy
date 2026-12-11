"""Build and render the reference-matched foil balloon models in Blender Cycles.

blender -b --python art/blender/balloon_studio.py -- --out assets/balloons
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from statistics import median

import bmesh
import bpy
from mathutils import Vector


def light(
    name: str, location: tuple[float, float, float], energy: float, size: float, height: float
) -> None:
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = (1.0, 0.94, 0.83)
    data.shape = "RECTANGLE"
    data.size, data.size_y = size, height
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (-Vector(location)).to_track_quat("-Z", "Y").to_euler()


def studio(
    resolution: int, samples: int, device: str, metres_per_pixel: float, environment: Path
) -> None:
    from balloon_scale import TRACE_METRES_PER_PIXEL

    scene = bpy.context.scene
    existing = set(scene.objects)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 10
    if device != "CPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = device
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = dev.type == device
        if not any(dev.use for dev in prefs.devices):
            raise RuntimeError(f"No {device} device available")
        scene.cycles.device = "GPU"
        print(f"Cycles {device} GPU: {', '.join(dev.name for dev in prefs.devices if dev.use)}")
    scene.render.resolution_x = scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = -0.3
    scene.world.color = (0.08, 0.08, 0.08)
    world = bpy.data.worlds.new("Neutral photographic studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    environment_node = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    environment_node.image = bpy.data.images.load(str(environment))
    environment_node.image.pack()
    ambient = world.node_tree.nodes.new("ShaderNodeMixRGB")
    ambient.blend_type = "ADD"
    ambient.inputs[0].default_value = 1
    ambient.inputs[2].default_value = (0.2, 0.2, 0.2, 1)
    world.node_tree.links.new(environment_node.outputs["Color"], ambient.inputs[1])
    world.node_tree.links.new(
        ambient.outputs["Color"], world.node_tree.nodes["Background"].inputs["Color"]
    )
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.2
    scene.world = world
    wall_mat = bpy.data.materials.new("Matte white background")
    wall_mat.diffuse_color = (0.38, 0.40, 0.42, 1)
    wall_mat.use_nodes = True
    wall_shader = wall_mat.node_tree.nodes["Principled BSDF"]
    wall_shader.inputs["Base Color"].default_value = wall_mat.diffuse_color
    wall_shader.inputs["Roughness"].default_value = 1
    bpy.ops.mesh.primitive_plane_add(
        size=200, location=(0, 0.075, 0), rotation=(1.5707963267948966, 0, 0)
    )
    wall = bpy.context.object
    wall.name = "Backdrop"
    wall.data.materials.append(wall_mat)
    # A warm reflection card replaces the pale sweep in glossy rays, like
    # the camera-hidden studio flags below. This removes the uniform halo
    # without painting a dark border into the foil or its transparent sprites.
    wall.visible_glossy = False
    perimeter_mat = bpy.data.materials.new("Warm perimeter reflection")
    perimeter_mat.use_nodes = True
    perimeter_shader = perimeter_mat.node_tree.nodes["Principled BSDF"]
    perimeter_shader.inputs["Base Color"].default_value = (0.22, 0.14, 0.045, 1)
    perimeter_shader.inputs["Roughness"].default_value = 1
    bpy.ops.mesh.primitive_plane_add(
        size=200, location=(0, 0.073, 0), rotation=(1.5707963267948966, 0, 0)
    )
    perimeter_card = bpy.context.object
    perimeter_card.name = "Perimeter reflection card"
    perimeter_card.data.materials.append(perimeter_mat)
    perimeter_card.visible_camera = False
    perimeter_card.visible_shadow = False
    perimeter_card.visible_diffuse = False
    light("Large window left", (-1.4, -2.1, 2.2), 90, 1.0, 2.5)
    light("Narrow white strip right", (1.6, -1.5, 0.6), 55, 0.25, 2.8)
    light("Ceiling softbox", (0, -0.5, 2.4), 45, 2.4, 0.35)
    light("Front window", (-1.6, -3, 0.5), 50, 0.7, 3.0)
    # Dark warm cards place deep reflection bands beside the white softboxes,
    # preserving contrast instead of filling the foil uniformly with yellow.
    dark = bpy.data.materials.new("Warm amber bounce card")
    dark.diffuse_color = (0.035, 0.018, 0.003, 1)
    dark.use_nodes = True
    card_shader = dark.node_tree.nodes["Principled BSDF"]
    card_shader.inputs["Base Color"].default_value = dark.diffuse_color
    card_shader.inputs["Roughness"].default_value = 1
    for x in (-0.65, 0.7):
        bpy.ops.mesh.primitive_plane_add(
            size=1, location=(x, -1.1, 0), rotation=(1.5707963267948966, 0, 0)
        )
        flag = bpy.context.object
        flag.name = "Reflection flag"
        flag.scale = (0.275, 2.2, 1)
        flag.data.materials.append(dark)
        flag.visible_camera = False
        flag.visible_shadow = False
    camera_data = bpy.data.cameras.new("Reference orthographic camera")
    camera = bpy.data.objects.new("Reference camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = (0, -6, 0)
    camera.rotation_euler = (
        (Vector((0, 0, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 1200 * metres_per_pixel
    scene.camera = camera
    # Keep the same photographic lighting when the entire banner is resized.
    factor = metres_per_pixel / TRACE_METRES_PER_PIXEL
    for obj in set(scene.objects) - existing:
        obj.location *= factor
        if obj.type == "LIGHT":
            obj.data.energy *= factor * factor
            obj.data.size *= factor
            obj.data.size_y *= factor
        elif obj.type == "MESH":
            obj.scale *= factor


def inspect_mesh(obj: bpy.types.Object) -> dict[str, str | int | bool]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = sum(not edge.is_manifold for edge in bm.edges)
    bm.free()
    if bad:
        raise ValueError(f"{obj.name}: {bad} nonmanifold edges")
    return {
        "name": obj.name,
        "vertices": len(obj.data.vertices),
        "faces": len(obj.data.polygons),
        "nonmanifold_edges": bad,
        "scale_calibrated": False,
        "depth_measured": False,
    }


def main() -> None:
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    from balloon_mesh import build_letter, foil_material
    from balloon_reference import LETTERS, crease_guides, trace
    from balloon_scale import TRACE_METRES_PER_PIXEL, letter_height, resize_letters
    from bear_mesh import H

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--reference",
        type=Path,
        default=here.parent.parent / "assets/balloon-sources/happy-birthday.png",
    )
    parser.add_argument("--res", type=int, default=1200)
    parser.add_argument("--samples", type=int, default=128)
    parser.add_argument("--device", choices=("CPU", "CUDA", "OPTIX"), default="OPTIX")
    parser.add_argument(
        "--letter-height-ratio",
        type=float,
        default=0.60,
        help="Median letter height divided by bear height (default: 0.60)",
    )
    parser.add_argument("--physics-libs", type=Path)
    parser.add_argument(
        "--environment",
        type=Path,
        default=here.parent.parent / "assets/balloon-sources/studio_small_03_1k.hdr",
    )
    parser.add_argument("--frames", type=int, default=96)
    parser.add_argument("--render-motion", action="store_true")
    parser.add_argument("--export-letters", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not (64 <= args.res <= 4096 and 1 <= args.samples <= 4096 and 2 <= args.frames <= 720):
        parser.error("Require resolution 64..4096, samples 1..4096, frames 2..720")
    if not math.isfinite(args.letter_height_ratio) or args.letter_height_ratio <= 0:
        parser.error("letter-height-ratio must be positive and finite")
    args.out.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    masks = trace(args.reference)
    creases = crease_guides(args.reference)
    body, weld = foil_material("Gold metallized film", 0.075), foil_material("Heat weld", 0.10)
    objects = [
        build_letter(letter, mask, TRACE_METRES_PER_PIXEL, body, weld, guide)
        for letter, mask, guide in zip(LETTERS, masks, creases, strict=True)
    ]
    metres_per_pixel = resize_letters(objects, args.letter_height_ratio)
    report = {
        "reference_sha256": hashlib.sha256(args.reference.read_bytes()).hexdigest(),
        "reference_dimensions": [1200, 1200],
        "metres_per_pixel": metres_per_pixel,
        "bear_height_m": H,
        "letter_height_ratio": args.letter_height_ratio,
        "nominal_letter_height_m": median(letter_height(obj) for obj in objects),
        "size_basis": "Median evaluated local height; uniform photo-preserving scale",
        "scale_calibrated": False,
        "depth_measured": False,
        "note": "Frontal photo trace; unobserved depth and back construction inferred.",
        "letters": [inspect_mesh(obj) for obj in objects],
    }
    studio(args.res, args.samples, args.device, metres_per_pixel, args.environment)
    if args.physics_libs is not None:
        sys.path.insert(0, str(args.physics_libs.resolve()))
        from balloon_physics import bake

        physics = bake(objects, masks, metres_per_pixel, args.frames)
        (args.out / "physics-report.json").write_text(json.dumps(physics, indent=2) + "\n")
    bpy.context.scene["scale_calibrated"] = False
    bpy.context.scene["metres_per_pixel"] = metres_per_pixel
    bpy.context.scene["letter_height_ratio"] = args.letter_height_ratio
    bpy.context.scene["reference"] = str(args.reference.name)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out / "happy-birthday.blend"), compress=True)
    if args.export_letters:
        for obj in objects:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            original_location = obj.location.copy()
            obj.location = (0, 0, 0)
            bpy.ops.export_scene.gltf(
                filepath=str(args.out / (obj.name + ".glb")),
                use_selection=True,
                export_format="GLB",
                export_apply=True,
                export_animations=False,
            )
            obj.location = original_location
    (args.out / "geometry-report.json").write_text(json.dumps(report, indent=2) + "\n")
    bpy.context.scene.render.filepath = str(args.out / "front.png")
    bpy.ops.render.render(write_still=True)
    camera = bpy.context.scene.camera
    camera.location = (2.7, -6, 1)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = str(args.out / "three-quarter.png")
    bpy.ops.render.render(write_still=True)
    camera.location = (0, -6, 0)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    if args.render_motion:
        if args.physics_libs is None:
            raise ValueError("Motion render requires --physics-libs")
        scene = bpy.context.scene
        scene.render.resolution_x = scene.render.resolution_y = args.res
        scene.cycles.samples = args.samples
        scene.render.use_persistent_data = True
        scene.render.filepath = str(args.out / "motion" / "frame_")
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()

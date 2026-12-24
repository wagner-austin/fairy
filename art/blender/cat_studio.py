"""White seamless studio for the cat's four sides: soft boxes that turn with the camera."""

from __future__ import annotations

import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

# name: place seen from the camera, watts, width, height, colour
BOXES = {
    "Key": ((-0.60, -1.52, 1.50), 48.0, 1.10, 1.10, (1.0, 0.985, 0.965)),
    "Top": ((0.10, 0.05, 1.90), 20.0, 1.60, 1.40, (1.0, 0.99, 0.98)),
    "Fill": ((0.75, -1.55, 0.50), 9.5, 1.20, 1.20, (0.97, 0.985, 1.0)),
}


def light_sheet(scene: bpy.types.Scene) -> None:
    """Replace the Bear's lamps by soft boxes and leave the floor to shadows alone."""
    rig = bpy.data.objects["LightRig"]
    for lamp in list(rig.children):
        bpy.data.objects.remove(lamp)
    target = Vector((0, 0, 0.22))
    for name, (place, watts, width, height, color) in BOXES.items():
        data = bpy.data.lights.new(name, "AREA")
        data.shape, data.size, data.size_y = "RECTANGLE", width, height
        data.energy, data.color = watts, color
        lamp = bpy.data.objects.new(name, data)
        scene.collection.objects.link(lamp)
        lamp.location = place
        lamp.rotation_euler = (target - Vector(place)).to_track_quat("-Z", "Y").to_euler()
        lamp.parent = rig
    _catch_light(scene, rig)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.46
    # A white room mirrored in pupils, nose and dark hair would lift every black to grey.
    scene.world.cycles_visibility.glossy = False
    # Shining through the outermost hairs, it would draw a pale fringe around her.
    scene.world.cycles_visibility.transmission = False
    floor = bpy.data.objects["Floor"]
    _wash(scene, floor)
    floor.is_shadow_catcher = True
    floor.visible_glossy = False  # a white floor would lie as a haze on eyes and black fur
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"


def _wash(scene: bpy.types.Scene, floor: bpy.types.Object) -> None:
    """Light the floor alone and without shadows, so hers lies on it as faintly as in the sheets."""
    ground = bpy.data.collections.new("Seamless floor")
    ground.objects.link(floor)
    for name, energy in (("Wash", 8.0), ("Side wash", 0.0)):
        data = bpy.data.lights.new(name, "SUN")
        data.energy, data.angle, data.use_shadow = energy, 1.0, False
        lamp = bpy.data.objects.new(name, data)
        scene.collection.objects.link(lamp)
        lamp.light_linking.receiver_collection = ground
    data.cycles.max_bounces = 0  # seen on the floor, but not thrown back up at her


def _catch_light(scene: bpy.types.Scene, rig: bpy.types.Object) -> None:
    """Let the wet eyes mirror one small window in place of the broad boxes."""
    eyes = bpy.data.collections.new("Wet eyes")
    others = bpy.data.collections.new("All but wet eyes")
    for part in [o for o in scene.objects if o.name.startswith("Cornea")]:
        eyes.objects.link(part)
        others.objects.link(part)
    for link in others.collection_objects:
        link.light_linking.link_state = "EXCLUDE"
    # Only the box overhead shades the floor, so her shadow gathers under the paws.
    beside = bpy.data.collections.new("All but wet eyes and floor")
    for part in [*eyes.objects, bpy.data.objects["Floor"]]:
        beside.objects.link(part)
    for link in beside.collection_objects:
        link.light_linking.link_state = "EXCLUDE"
    for lamp in rig.children:
        lamp.light_linking.receiver_collection = others if lamp.name == "Top" else beside
    data = bpy.data.lights.new("Window", "AREA")
    data.shape, data.size, data.size_y, data.energy = "RECTANGLE", 0.60, 0.72, 32.0
    lamp = bpy.data.objects.new("Window", data)
    scene.collection.objects.link(lamp)
    lamp.light_linking.receiver_collection = eyes
    lamp.parent = rig


def turn_lights(degrees: float) -> None:
    """Keep the boxes where they are for the camera while it walks around her."""
    bpy.data.objects["LightRig"].rotation_euler = (0, 0, math.radians(degrees))
    # From the side the eyes look past the camera, so their window stands ahead of her.
    window, side = bpy.data.objects["Window"], math.sin(math.radians(degrees))
    # All of her length shades the floor there, which the sheets keep nearly white.
    bpy.data.lights["Side wash"].energy = 9.0 * abs(side)
    window.location = (0.16 * (1 - abs(side)) - 1.50 * side, -1.75 + 0.60 * abs(side), 1.02)
    way = Vector((-0.25 * side, -0.25 * (1 - abs(side)), 0.35)) - window.location
    window.rotation_euler = way.to_track_quat("-Z", "Y").to_euler()


def on_white(path: Path) -> None:
    """Lay the finished picture and its floor shadow on plain white."""
    image = bpy.data.images.load(str(path))
    image.alpha_mode = "STRAIGHT"
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(-1, 4)
    pixels[:, :3] = pixels[:, :3] * pixels[:, 3:] + 1 - pixels[:, 3:]
    pixels[:, 3] = 1
    image.pixels.foreach_set(pixels.ravel())
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)

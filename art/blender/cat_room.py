"""Emma's living room: four depth layers, three light groups and the camera.

``foreground``, ``seat``, ``window`` and ``wall`` are collections a clip can render as
layers. ``sun``, ``sky`` and ``lamp`` are Cycles light groups; the lamp's brightness is the
``glow`` property on the empty named ``Lamp``.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import bpy
from cat_chair import papasan, seat_height
from cat_materials import Triple, glowing
from cat_props import lamp, post, pothos, rug, stool, table, tall_plant
from cat_shapes import aim, block, link
from cat_sofa import sofa
from cat_studio import BOXES
from cat_window import SIDE, WALL, perch, picture, shell, windows

EYE: Triple = (0.0, -2.40, 1.10)
LOOK: Triple = (0.0, 0.0, 0.762)
BOWL_CENTER: Triple = (0.47, -0.36, 1.000)
GROUPS = ("sun", "sky", "lamp")


@contextmanager
def _layer(name: str) -> Iterator[None]:
    """Everything made inside goes into one named collection."""
    root = bpy.context.scene.collection
    holder = bpy.data.collections.new(name)
    root.children.link(holder)
    view = bpy.context.view_layer
    view.active_layer_collection = view.layer_collection.children[name]
    yield
    view.active_layer_collection = view.layer_collection


def _area(
    name: str, loc: Triple, target: Triple, size: tuple[float, float], watts: float, color: Triple
) -> bpy.types.Object:
    data = bpy.data.lights.new(name, "AREA")
    data.shape, data.size, data.size_y = "RECTANGLE", *size
    data.energy, data.color = watts, color
    obj = link(name, data)
    obj.location = loc
    aim(obj, target)
    obj.visible_camera = False
    return obj


def _daylight() -> None:
    """Low sun through the slats, sky beyond the glass and its bounce off the unseen room."""
    data = bpy.data.lights.new("Sun", "SUN")
    data.energy, data.angle, data.color = 14.0, 0.0055, (1.0, 0.77, 0.52)
    sun = link("Sun", data)
    sun.location = (1.78, 5.02, 5.10)
    aim(sun, (-0.1, 1.5, 1.5))
    sun.lightgroup = "sun"
    sky = block(
        "Sky", (0.4, WALL + 1.1, 1.5), (5.0, 0.02, 3.0), glowing("Sky glow", (0.66, 0.80, 1.0), 0.8)
    )
    sky.visible_shadow = False
    sky.lightgroup = "sky"
    for x in (-0.085, 0.885):
        pane = _area(
            "Window sky",
            (x, WALL - 0.16, 1.5),
            (x, -2.0, 0.6),
            (0.74, 1.2),
            7.0,
            (0.80, 0.89, 1.0),
        )
        pane.lightgroup = "sky"
    bounce = _area(
        "Room bounce", (-0.7, -2.9, 2.1), (0.45, 0.1, 0.6), (2.0, 1.3), 70.0, (1.0, 0.91, 0.80)
    )
    bounce.lightgroup = "sky"


def _key(cat: bpy.types.Object, seat: Triple) -> None:
    """Light the cat alone as in her studio, with a cool edge from the windows behind her.

    Her dark coat takes in most light and would sink into brown under the room's own. Nothing but
    herself shades her from these lights, for some of them stand beyond wall and ceiling. Broad
    panels stand on both sides and none by the camera: from there only hairs that lie across the
    view would gleam, with a hard edge wherever the body bends.
    """
    films = [part for part in cat.children if part.name.startswith("Cornea")]
    balls = [part for part in cat.children if part.name.startswith("Iris")]
    if len(films) != 4 or len(balls) != 2:  # a cornea and a line of tears on each side
        raise RuntimeError("the cat's eyes have other names now")
    fur = [part for part in cat.children if part not in (*films, *balls)]
    lit = {}
    for name, parts in (("coat", fur), ("coat and eyes", [*fur, *balls]), ("wet eyes", films)):
        lit[name] = bpy.data.collections.new(f"Lit: {name}")
        for part in parts:
            lit[name].objects.link(part)
    white, cool = (1.0, 1.0, 1.0), (0.82, 0.90, 1.0)
    boxes = [
        (name, "coat and eyes", spot, (w, h), watts, hue)
        for name, (spot, watts, w, h, hue) in BOXES.items()
        if name != "Top"  # the crown of her head has light enough from the room
    ]
    boxes += [
        ("Left", "coat", (-1.90, -0.90, 0.90), (2.0, 1.8), 75.0, white),
        ("Right", "coat", (1.90, -0.90, 0.90), (2.0, 1.8), 75.0, white),
        ("Rim", "coat", (-0.35, 1.15, 1.00), (1.1, 0.7), 8.0, cool),
        ("Window", "wet eyes", (-0.45, -1.75, 1.02), (0.60, 0.72), 20.0, white),
    ]
    x, y, z = seat
    for name, parts, (dx, dy, dz), size, watts, hue in boxes:
        box = _area(
            f"Cat {name}", (x + dx, y + dy, z + dz), (x + 0.05, y, z + 0.15), size, watts, hue
        )
        box.lightgroup = "sky"
        box.light_linking.receiver_collection = lit[parts]
        box.light_linking.blocker_collection = lit[parts]
    _spare(bpy.data.objects["Room bounce"], [*films, *balls])


def _spare(lamp: bpy.types.Object, parts: list[bpy.types.Object]) -> None:
    """Let a lamp light everything except these parts."""
    others = bpy.data.collections.new(f"Not lit by {lamp.name}")
    for obj in parts:
        others.objects.link(obj)
    for entry in others.collection_objects:
        entry.light_linking.link_state = "EXCLUDE"
    lamp.light_linking.receiver_collection = others


def _sun_misses(scene: bpy.types.Scene, cat: bpy.types.Object) -> None:
    """Spare the sun what stands in the shade of the wall: it would only add grain there."""
    names = ("Chair fleece", "Fleece pad", "Wall", "Wall below", "Wall above", "Far side wall")
    parts = [obj for obj in scene.objects if obj.name.split(".")[0] in names]
    if len({obj.name.split(".")[0] for obj in parts}) != len(names):
        raise RuntimeError("a part that the sun misses has another name now")
    _spare(scene.objects["Sun"], [*parts, *cat.children])


def _camera(scene: bpy.types.Scene) -> None:
    camera = scene.camera
    camera.location = EYE
    aim(camera, LOOK)
    camera.data.sensor_fit = "HORIZONTAL"
    camera.data.lens, camera.data.sensor_width = 32.0, 36.0
    camera.data.dof.use_dof = True
    camera.data.dof.focus_distance = 2.06
    camera.data.dof.aperture_fstop = 25.0  # fibres stay sharp from throw to window


def dress_room(scene: bpy.types.Scene, cat: bpy.types.Object, seed: int) -> None:
    """Replace the studio by the room and lay the cat in her chair."""
    for obj in list(scene.objects):
        if obj.type == "LIGHT" or obj.name in ("Floor", "LightRig"):
            bpy.data.objects.remove(obj)
    for name in GROUPS:
        bpy.context.view_layer.lightgroups.add(name=name)
    with _layer("wall"):
        shell()
        picture("109314", (SIDE, 0.62, 1.60), (0.62, 0.78), True, (0.0, 0.0, 1.0, 1.0))
        picture("28560", (-1.29, WALL, 1.60), (0.52, 0.70), False, (0.15, 0.0, 0.85, 1.0))
        picture("16568", (1.97, WALL, 1.62), (0.46, 0.60), False, (0.2, 0.0, 0.8, 1.0))
        for part in lamp((-0.93, 1.02, 0), 0.215, 1.475):
            part.lightgroup = "lamp"
        post((-0.56, 0.94, 0), seed)
        tall_plant((1.40, 0.62, 0), 0.98, 0.4)
    with _layer("window"):
        windows(seed)
        perch(seed)
        _daylight()
    with _layer("seat"):
        sofa(seed)
        rug((-0.85, 1.55), (-1.9, 0.10), seed)
        seat = (BOWL_CENTER[0], BOWL_CENTER[1] - 0.005, seat_height(BOWL_CENTER) - 0.016)
        body = next(part for part in cat.children if part.name == "Cat skin")
        papasan(BOWL_CENTER, body, seat, seed)
        cat.location = seat
    with _layer("foreground"):
        table((-0.30, 0.62), (-1.61, -0.88), 0.50)
        stool((-0.76, -0.90, 0), 0.40, 0.17)
        pothos((-0.76, -0.90, 0.40), 0.50, 2.2)
        stool((0.92, -0.86, 0), 0.36, 0.16)
        pothos((0.92, -0.86, 0.36), 0.50, 0.4)
    for collection in list(cat.users_collection):
        collection.objects.unlink(cat)
    seats = bpy.data.collections["seat"]
    seats.objects.link(cat)
    for part in cat.children:
        for collection in list(part.users_collection):
            collection.objects.unlink(part)
        seats.objects.link(part)
    _key(cat, seat)  # after her parts have found their collection, which empties every other one
    _sun_misses(scene, cat)
    _camera(scene)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.55
    # Bounced lamp light that finds the bulb by chance would leave single white pixels.
    scene.cycles.sample_clamp_indirect = 6.0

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
        "Room bounce", (-0.7, -2.9, 2.1), (0.45, 0.1, 0.6), (2.0, 1.3), 100.0, (1.0, 0.91, 0.80)
    )
    bounce.lightgroup = "sky"


def _key(cat: bpy.types.Object, seat: Triple) -> None:
    """Three wide panels that light the cat alone; her dark coat takes in most of it.

    One small lamp by the camera would gleam on the hairs that lie across its light and leave the
    others dark, with a hard edge between them wherever the coat turns.
    """
    lit = bpy.data.collections.new("Lit by the keys")
    for part in cat.children:
        if not part.name.startswith("Cornea"):  # her eyes mirror the room and not the panels
            lit.objects.link(part)
    for name, place, size, watts in (
        ("above", (0.3, -1.2, 2.9), (3.0, 2.4), 300.0),
        ("left", (-1.9, -1.4, 1.3), (2.2, 2.0), 450.0),
        ("right", (2.4, -1.7, 1.5), (2.2, 2.0), 200.0),
    ):
        key = _area(
            f"Cat key {name}",
            place,
            (seat[0] + 0.05, seat[1], seat[2] + 0.14),
            size,
            watts,
            (0.96, 0.97, 1.0),
        )
        key.lightgroup = "sky"
        key.light_linking.receiver_collection = lit


def _sun_misses(scene: bpy.types.Scene, cat: bpy.types.Object) -> None:
    """Spare the sun what stands in the shade of the wall: it would only add grain there."""
    shaded = bpy.data.collections.new("Out of the sun")
    names = ("Chair fleece", "Fleece pad", "Wall", "Wall below", "Wall above", "Far side wall")
    parts = [obj for obj in scene.objects if obj.name.split(".")[0] in names]
    if len({obj.name.split(".")[0] for obj in parts}) != len(names):
        raise RuntimeError("a part that the sun misses has another name now")
    for obj in (*parts, *cat.children):
        shaded.objects.link(obj)
    for entry in shaded.collection_objects:
        entry.light_linking.link_state = "EXCLUDE"
    scene.objects["Sun"].light_linking.receiver_collection = shaded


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
        seat = (BOWL_CENTER[0], BOWL_CENTER[1] - 0.005, seat_height(BOWL_CENTER) + 0.008)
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

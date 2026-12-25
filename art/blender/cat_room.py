"""Emma's living room: four scene collections, three light groups and the camera.

``foreground``, ``seat``, ``window`` and ``wall`` organize scene objects (not rendered as
separate layers). ``sun``, ``sky`` and ``lamp`` are Cycles light groups saved apart in
multilayer EXRs by ``cat_clips.py`` (``cat_preview.py`` writes one flat PNG); ``Lamp["glow"]``
drives the floor lamp alone.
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
def layer(name: str) -> Iterator[None]:
    """Everything made inside goes into one named collection, which may be opened again."""
    if name not in bpy.data.collections:
        bpy.context.scene.collection.children.link(bpy.data.collections.new(name))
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


_SUN_MISSED_ROOM_NAMES = (
    "Chair fleece",
    "Fleece pad",
    "Wall",
    "Wall below",
    "Wall above",
    "Far side wall",
)


def room_seat() -> Triple:
    """Resting world position of the cat inside the papasan bowl."""
    return (BOWL_CENTER[0], BOWL_CENTER[1] - 0.005, seat_height(BOWL_CENTER) - 0.016)


def _cat_lighting_groups(
    cat: bpy.types.Object,
) -> tuple[list[bpy.types.Object], list[bpy.types.Object], list[bpy.types.Object]]:
    films = [part for part in cat.children if part.name.startswith("Cornea")]
    balls = [part for part in cat.children if part.name.startswith("Iris")]
    if len(films) != 4 or len(balls) != 2:  # a cornea and a line of tears on each side
        raise RuntimeError("the cat's eyes have other names now")
    fur = [part for part in cat.children if part not in (*films, *balls)]
    return fur, films, balls


def _populate_collection(
    name: str,
    desired: list[bpy.types.Object],
    *,
    exclude: bool = False,
) -> bpy.types.Collection:
    """Create or refill ``name`` in place so every lamp keeps its collection pointer."""
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
    desired_names = {obj.name for obj in desired}
    stale = [obj.name for obj in collection.objects if obj.name not in desired_names]
    if stale:
        raise RuntimeError(
            f"light-linking collection {name!r} still holds stale objects: {', '.join(stale)}"
        )
    current_names = {obj.name for obj in collection.objects}
    for obj in desired:
        if obj.name not in current_names:
            collection.objects.link(obj)
            current_names.add(obj.name)
    if exclude:
        for entry in collection.collection_objects:
            entry.light_linking.link_state = "EXCLUDE"
    return collection


def _cat_lit_collections(
    fur: list[bpy.types.Object],
    films: list[bpy.types.Object],
    balls: list[bpy.types.Object],
) -> dict[str, bpy.types.Collection]:
    """Create or refill the cat's three ``Lit: *`` light-linking collections in place."""
    return {
        name: _populate_collection(f"Lit: {name}", parts)
        for name, parts in (("coat", fur), ("coat and eyes", [*fur, *balls]), ("wet eyes", films))
    }


def _key(cat: bpy.types.Object, seat: Triple) -> None:
    """Light the cat alone as in her studio, with a cool edge from the windows behind her.

    Her dark coat takes in most light and would sink into brown under the room's own. Nothing but
    herself shades her from these lights, for some of them stand beyond wall and ceiling. Broad
    panels stand on both sides and none by the camera: from there only hairs that lie across the
    view would gleam, with a hard edge wherever the body bends.
    """
    fur, films, balls = _cat_lighting_groups(cat)
    lit = _cat_lit_collections(fur, films, balls)
    white, cool = (1.0, 1.0, 1.0), (0.82, 0.90, 1.0)
    boxes = [
        (name, "coat and eyes", spot, (w, h), watts, hue)
        for name, (spot, watts, w, h, hue) in BOXES.items()
        if name != "Top"  # the crown of her head has light enough from the room
    ]
    boxes += [
        ("Left", "coat", (-1.90, -0.90, 0.90), (2.0, 1.8), 65.0, white),
        ("Right", "coat", (1.90, -0.90, 0.90), (2.0, 1.8), 65.0, white),
        # From low on the right it finds mouth, chin and throat, which the others leave in shade.
        ("Low", "coat", (0.95, -1.00, -0.05), (0.8, 0.6), 34.0, white),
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
    lamp.light_linking.receiver_collection = _populate_collection(
        f"Not lit by {lamp.name}", parts, exclude=True
    )


def _sun_misses(scene: bpy.types.Scene, cat: bpy.types.Object) -> None:
    """Spare the sun what stands in the shade of the wall: it would only add grain there."""
    parts = [obj for obj in scene.objects if obj.name.split(".")[0] in _SUN_MISSED_ROOM_NAMES]
    if len({obj.name.split(".")[0] for obj in parts}) != len(_SUN_MISSED_ROOM_NAMES):
        raise RuntimeError("a part that the sun misses has another name now")
    _spare(scene.objects["Sun"], [*parts, *cat.children])


def rebind_cat(scene: bpy.types.Scene, cat: bpy.types.Object, seat: Triple) -> None:
    """Place a rebuilt ``cat`` at ``seat`` and refill room light-linking collections in place."""
    cat.location = seat
    fur, films, balls = _cat_lighting_groups(cat)
    _cat_lit_collections(fur, films, balls)
    _spare(scene.objects["Room bounce"], [*films, *balls])
    _sun_misses(scene, cat)


def _camera(scene: bpy.types.Scene) -> None:
    camera = scene.camera
    camera.location = EYE
    aim(camera, LOOK)
    camera.data.sensor_fit = "HORIZONTAL"
    camera.data.lens, camera.data.sensor_width = 32.0, 36.0
    camera.data.dof.use_dof = True
    camera.data.dof.focus_distance = 2.06
    camera.data.dof.aperture_fstop = 25.0  # fibres stay sharp from throw to window


def dress_room(scene: bpy.types.Scene, cat: bpy.types.Object, seed: int) -> Triple:
    """Replace the studio by the room and lay the cat, built in the layer ``seat``, in her chair."""
    for obj in list(scene.objects):
        if obj.type == "LIGHT" or obj.name in ("Floor", "LightRig"):
            bpy.data.objects.remove(obj)
    for name in GROUPS:
        bpy.context.view_layer.lightgroups.add(name=name)
    with layer("wall"):
        shell()
        picture("109314", (SIDE, 0.62, 1.60), (0.62, 0.78), True, (0.0, 0.0, 1.0, 1.0))
        picture("28560", (-1.29, WALL, 1.60), (0.52, 0.70), False, (0.15, 0.0, 0.85, 1.0))
        picture("16568", (1.97, WALL, 1.62), (0.46, 0.60), False, (0.2, 0.0, 0.8, 1.0))
        for part in lamp((-0.93, 1.02, 0), 0.215, 1.475):
            part.lightgroup = "lamp"
        post((-0.56, 0.94, 0), seed)
        tall_plant((1.40, 0.62, 0), 0.98, 0.4)
    with layer("window"):
        windows(seed)
        perch(seed)
        _daylight()
    with layer("seat"):
        sofa(seed)
        rug((-0.85, 1.55), (-1.9, 0.10), seed)
        seat = room_seat()
        body = next(part for part in cat.children if part.name == "Cat skin")
        papasan(BOWL_CENTER, body, seat, seed)
        cat.location = seat
    with layer("foreground"):
        table((-0.30, 0.62), (-1.61, -0.88), 0.50)
        stool((-0.76, -0.90, 0), 0.40, 0.17)
        pothos((-0.76, -0.90, 0.40), 0.50, 2.2)
        stool((0.92, -0.86, 0), 0.36, 0.16)
        pothos((0.92, -0.86, 0.36), 0.50, 0.4)
    _key(cat, seat)
    _sun_misses(scene, cat)
    _camera(scene)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.55
    # Bounced lamp light that finds the bulb by chance would leave single white pixels.
    scene.cycles.sample_clamp_indirect = 6.0
    return seat

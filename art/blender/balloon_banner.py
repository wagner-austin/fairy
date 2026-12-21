"""Build and render the silver MERRY CHRISTMAS foil banner + ice-blue heart.

Every balloon (ten distinct letters and the heart) is built by one procedural
path: an SDF cushion mask from balloon_banner_masks (or balloon_heart for the
heart) inflated by balloon_mesh.build_letter. Nothing is traced from a photo.
The input scene supplies only the studio (backdrop, cards, camera, world); its
own balloons are deleted before anything is built.

Run on the studio scene assets/balloons/happy-birthday.blend in Blender 5.0.1 with OptiX:
  blender -b assets/balloons/happy-birthday.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_banner.py -- \
    --out assets/balloons
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import bpy
from mathutils import Vector

if TYPE_CHECKING:
    import numpy as np
    from balloon_reference import Letter
    from balloon_sprites import Sprite
    from numpy.typing import NDArray

STAGE_SIZE = 1800
LETTER_PADDING = 4
HEART_PADDING = 6
GLB_DIR = "banner"

# Satin neutral silver (no blown-out white chrome) and light metallic ice-blue heart.
SILVER = (0.62, 0.63, 0.65, 1.0)
LETTER_ROUGHNESS = 0.23
LETTER_WELD_ROUGHNESS = 0.29
LETTER_SURFACE_RELIEF = 0.28
HEART_ROUGHNESS = 0.13
HEART_WELD_ROUGHNESS = 0.125
HEART_METALLIC = 1.0
# Retained studio props are matte in diagnostics and hidden from reflections.
COOL_PERIMETER = (0.11, 0.115, 0.122, 1.0)
COOL_FLAG = (0.10, 0.104, 0.110, 1.0)
COOL_LIGHT = (0.98, 0.99, 1.0)
STUDIO_MATTE_BG = (0.38, 0.40, 0.42, 1.0)
# Outdoor sky and snow provide the main reflected illumination.
WORLD_STRENGTH = 1.15
STUDIO_PROPS = ("Backdrop", "Perimeter reflection card")


@dataclass(frozen=True)
class Softbox:
    """One rectangular area light, in the unscaled trace studio's metres and watts."""

    name: str
    location: tuple[float, float, float]
    energy: float
    width: float
    height: float


# Broad sky fill avoids the former indoor strip-light reflections.
COOL_SOFTBOXES: tuple[Softbox, ...] = (Softbox("Snow sky fill", (-1.4, -2.1, 3.2), 35.0, 5.0, 5.0),)


def slot_padding(role: str) -> int:
    """Uniform small pad for tight-cropped letters; original 1b3c347 pad for heart."""
    return HEART_PADDING if role == "heart" else LETTER_PADDING


def is_studio_prop(name: str) -> bool:
    """Whether a mesh is one of the input scene's studio cards, kept in every pass."""
    return name in STUDIO_PROPS or name.startswith("Reflection flag")


@dataclass(frozen=True)
class BannerSlot:
    id: str
    role: str
    row: int | None
    letter_char: str
    holes: int


BANNER_SLOTS: tuple[BannerSlot, ...] = (
    BannerSlot("01_M", "letter", 0, "M", 0),
    BannerSlot("02_E", "letter", 0, "E", 0),
    BannerSlot("03_R", "letter", 0, "R", 1),
    BannerSlot("04_R", "letter", 0, "R", 1),
    BannerSlot("05_Y", "letter", 0, "Y", 0),
    BannerSlot("06_C", "letter", 1, "C", 0),
    BannerSlot("07_H", "letter", 1, "H", 0),
    BannerSlot("08_R", "letter", 1, "R", 1),
    BannerSlot("09_I", "letter", 1, "I", 0),
    BannerSlot("10_S", "letter", 1, "S", 0),
    BannerSlot("11_T", "letter", 1, "T", 0),
    BannerSlot("12_M", "letter", 1, "M", 0),
    BannerSlot("13_A", "letter", 1, "A", 1),
    BannerSlot("14_S", "letter", 1, "S", 0),
    BannerSlot("15_HEART", "heart", None, "HEART", 0),
)


def canonical_slots() -> tuple[BannerSlot, ...]:
    """The first slot of each distinct shape; repeated letters copy its mesh and sprite."""
    seen: set[str] = set()
    firsts: list[BannerSlot] = []
    for slot in BANNER_SLOTS:
        if slot.letter_char not in seen:
            seen.add(slot.letter_char)
            firsts.append(slot)
    return tuple(firsts)


def slot_shape(slot: BannerSlot) -> tuple[Letter, NDArray[np.bool_], NDArray[np.float64]]:
    """The reference bounds, SDF mask and crease guide every balloon is built from."""
    from balloon_banner_masks import letter_bounds, letter_creases, letter_mask
    from balloon_heart import HEART_BOUNDS, heart_creases, heart_mask
    from balloon_reference import Letter

    if slot.role == "heart":
        mask = heart_mask()
        return Letter(slot.id, HEART_BOUNDS, slot.holes), mask, heart_creases(mask.shape)
    return (
        Letter(slot.id, letter_bounds(slot.letter_char), slot.holes),
        letter_mask(slot.letter_char),
        letter_creases(slot.letter_char),
    )


def _enable_optix(scene: bpy.types.Scene) -> None:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    assert any(device.use for device in prefs.devices), "OptiX GPU unavailable"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 128
    print("Banner OptiX GPU:", ", ".join(d.name for d in prefs.devices if d.use))


def _configure_cool_studio(scene: bpy.types.Scene) -> None:
    """Replace indoor reflections with the snowy clearing's sky and canopy."""
    from balloon_scale import TRACE_METRES_PER_PIXEL

    for name, color in (
        ("Matte white background", STUDIO_MATTE_BG),
        ("Warm perimeter reflection", COOL_PERIMETER),
        ("Warm amber bounce card", COOL_FLAG),
    ):
        shader = bpy.data.materials[name].node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = color
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = WORLD_STRENGTH
    scene.view_settings.exposure = -0.45
    bpy.data.objects["Perimeter reflection card"].visible_glossy = False
    for obj in scene.objects:
        if obj.name.startswith("Reflection flag"):
            obj.visible_glossy = False
    for node in scene.world.node_tree.nodes:
        if node.type == "TEX_ENVIRONMENT":
            environment = (
                Path(__file__).resolve().parents[2]
                / "assets/balloon-sources/snowy_forest_path_01_1k.hdr"
            )
            node.image = bpy.data.images.load(str(environment), check_existing=True)
            node.image.pack()
        if node.type == "MIX_RGB":
            node.inputs[2].default_value = (0.15, 0.17, 0.20, 1.0)
    for obj in [obj for obj in scene.objects if obj.type == "LIGHT"]:
        bpy.data.objects.remove(obj, do_unlink=True)
    factor = float(scene["metres_per_pixel"]) / TRACE_METRES_PER_PIXEL
    for box in COOL_SOFTBOXES:
        data = bpy.data.lights.new(box.name, "AREA")
        data.energy = box.energy * factor * factor
        data.color = COOL_LIGHT
        data.shape = "RECTANGLE"
        data.size, data.size_y = box.width * factor, box.height * factor
        obj = bpy.data.objects.new(box.name, data)
        obj.visible_camera = False
        scene.collection.objects.link(obj)
        obj.location = Vector(box.location) * factor
        obj.rotation_euler = (-Vector(box.location)).to_track_quat("-Z", "Y").to_euler()


def _layout_diagnostic_manifest(
    entries: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Arrange all 15 banner sprites cleanly inside the 1800x1800 diagnostic stage."""
    placed: list[dict[str, object]] = []
    row_tops = {0: 470, 1: 720}
    row_gaps = {0: 4, 1: 4}
    for row_index in (0, 1):
        row_items = [
            item for item in entries if item["role"] == "letter" and item["row"] == row_index
        ]
        gap = row_gaps[row_index]
        total_w = sum(int(item["width"]) for item in row_items) + gap * (len(row_items) - 1)
        left = (STAGE_SIZE - total_w) // 2
        top = row_tops[row_index]
        for item in row_items:
            width = int(item["width"])
            placed.append({**item, "x": left, "y": top})
            left += width + gap
    for item in entries:
        if item["role"] == "heart":
            width = int(item["width"])
            placed.append({**item, "x": (STAGE_SIZE - width) // 2, "y": 140})
    return placed


def _export_glb(obj: bpy.types.Object, filepath: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    saved = obj.location.copy()
    obj.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(
        filepath=str(filepath),
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_animations=False,
    )
    obj.location = saved


def _prepare_sprite_pass(scene: bpy.types.Scene, preserve_heart: bool = False) -> None:
    """Clear the studio's balloons except an explicitly retained approved heart."""
    scene.render.film_transparent = True
    scene.camera.data.ortho_scale = 1200 * float(scene["metres_per_pixel"])
    scene.render.resolution_x = scene.render.resolution_y = 2400
    scene.render.use_border = scene.render.use_crop_to_border = True
    scene.render.use_persistent_data = True
    for obj in list(scene.objects):
        if (
            obj.type == "MESH"
            and not is_studio_prop(obj.name)
            and not (preserve_heart and obj.name == "15_HEART")
        ):
            bpy.data.objects.remove(obj, do_unlink=True)
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.visible_camera = False
        if preserve_heart and obj.name == "15_HEART":
            obj.visible_shadow = obj.visible_glossy = obj.visible_diffuse = False


def _render_templates(
    materials: dict[str, tuple[bpy.types.Material, bpy.types.Material]],
    glb_dir: Path,
    metres_per_pixel: float,
    retained_heart: tuple[Sprite, bytes, float] | None = None,
) -> tuple[
    dict[str, bpy.types.Object],
    dict[str, tuple[dict[str, object], bytes]],
    dict[str, float],
]:
    from balloon_mesh import SURFACE_RELIEF, build_letter
    from balloon_sprites import render_sprite

    built: dict[str, bpy.types.Object] = {}
    templates: dict[str, tuple[dict[str, object], bytes]] = {}
    ious: dict[str, float] = {}
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp_dir = Path(tmp_name)
        for slot in canonical_slots():
            if slot.role == "heart" and retained_heart is not None:
                sprite, png_bytes, iou = retained_heart
                built[slot.letter_char] = bpy.data.objects[slot.id]
                templates[slot.letter_char] = (asdict(sprite), png_bytes)
                ious[slot.id] = iou
                print(f"RETAINED WITHOUT RENDER: {slot.id}")
                continue
            letter, mask, creases = slot_shape(slot)
            body, weld = materials[slot.role]
            relief = LETTER_SURFACE_RELIEF if slot.role == "letter" else SURFACE_RELIEF
            obj = build_letter(letter, mask, metres_per_pixel, body, weld, creases, relief)
            obj["construction"] = "procedural SDF cushion; two foil panels, perimeter weld"
            obj["photo_traced"] = False
            _export_glb(obj, glb_dir / f"{slot.id}.glb")
            obj.visible_camera = False
            sprite, iou = render_sprite(letter, mask, tmp_dir, padding=slot_padding(slot.role))
            obj.visible_shadow = False
            obj.visible_glossy = False
            obj.visible_diffuse = False
            png_bytes = (tmp_dir / "sprites" / f"{slot.id}.png").read_bytes()
            built[slot.letter_char] = obj
            templates[slot.letter_char] = (asdict(sprite), png_bytes)
            ious[slot.id] = iou
            print(f"BALLOON {slot.id}: alpha IoU={iou:.6f}")
    return built, templates, ious


def _retain_heart(out_dir: Path) -> tuple[Sprite, bytes, float]:
    """Require an existing heart mesh, GLB and alpha-valid sprite before a letter-only run."""
    from balloon_sprites import sprite_definition, verify_sprite

    if "15_HEART" not in bpy.data.objects:
        raise ValueError("LETTER_ONLY_HEART_MISSING: load the approved Christmas scene")
    if not (out_dir / GLB_DIR / "15_HEART.glb").is_file():
        raise ValueError("LETTER_ONLY_GLB_MISSING: retain the approved heart GLB")
    slot = next(slot for slot in BANNER_SLOTS if slot.role == "heart")
    letter, mask, _ = slot_shape(slot)
    sprite = sprite_definition(letter, mask, HEART_PADDING)
    filename = out_dir / sprite.image
    iou = verify_sprite(filename, mask, HEART_PADDING)
    return sprite, filename.read_bytes(), iou


def _assemble_studio_scene(
    scene: bpy.types.Scene,
    built: dict[str, bpy.types.Object],
    placed_manifest: list[dict[str, object]],
    out_dir: Path,
) -> None:
    scale = float(scene["metres_per_pixel"])
    manifest_by_id = {str(item["id"]): item for item in placed_manifest}
    used: set[str] = set()
    for slot in BANNER_SLOTS:
        entry = manifest_by_id[slot.id]
        src = built[slot.letter_char]
        if slot.letter_char in used:
            obj = src.copy()
            obj.data = src.data.copy()
            obj.animation_data_clear()
            bpy.context.collection.objects.link(obj)
        else:
            obj = src
            used.add(slot.letter_char)
        obj.name = slot.id
        cx = float(entry["x"]) + float(entry["width"]) / 2.0
        cy = float(entry["y"]) + float(entry["height"]) / 2.0
        obj.location = (
            (cx - STAGE_SIZE / 2.0) * scale,
            0.0,
            (STAGE_SIZE / 2.0 - cy) * scale,
        )
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.visible_camera = True
        obj.visible_shadow = True
        obj.visible_glossy = True
        obj.visible_diffuse = True
    scene.render.film_transparent = False
    scene.render.use_border = scene.render.use_crop_to_border = False
    scene.render.resolution_x = scene.render.resolution_y = 1200
    scene.camera.data.ortho_scale = STAGE_SIZE * scale
    bpy.data.objects["Backdrop"].visible_camera = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "merry-christmas.blend"), compress=True)
    scene.render.filepath = str(out_dir / "banner-front.png")
    bpy.ops.render.render(write_still=True)
    cam = scene.camera
    saved_loc, saved_rot = cam.location.copy(), cam.rotation_euler.copy()
    cam.location = (2.7 * scale / 0.002, -6.0 * scale / 0.002, 1.0 * scale / 0.002)
    cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_dir / "banner-three-quarter.png")
    bpy.ops.render.render(write_still=True)
    cam.location, cam.rotation_euler = saved_loc, saved_rot


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from balloon_heart import ICE_BLUE
    from balloon_mesh import foil_material

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--preview", choices=[slot.id for slot in canonical_slots()])
    parser.add_argument("--letters-only", action="store_true")
    parser.add_argument("--samples", type=int, default=128)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not 1 <= args.samples <= 4096:
        parser.error("samples must be between 1 and 4096")
    if args.letters_only and args.preview:
        parser.error("letters-only and preview are separate modes")
    retained_heart = _retain_heart(args.out) if args.letters_only else None
    dst_sprites = args.out / "sprites"
    dst_sprites.mkdir(parents=True, exist_ok=True)
    glb_dir = args.out / GLB_DIR
    glb_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_set(1)
    _enable_optix(scene)
    scene.cycles.samples = args.samples
    _configure_cool_studio(scene)
    materials = {
        "letter": (
            foil_material("Silver metallized film", LETTER_ROUGHNESS, SILVER),
            foil_material("Silver heat weld", LETTER_WELD_ROUGHNESS, SILVER),
        ),
        "heart": (
            foil_material("Ice blue metallized film", HEART_ROUGHNESS, ICE_BLUE, HEART_METALLIC),
            foil_material("Ice blue heat weld", HEART_WELD_ROUGHNESS, ICE_BLUE, HEART_METALLIC),
        ),
    }
    _prepare_sprite_pass(scene, preserve_heart=args.letters_only)
    if args.preview:
        from balloon_mesh import SURFACE_RELIEF, build_letter
        from balloon_sprites import render_sprite

        slot = next(slot for slot in canonical_slots() if slot.id == args.preview)
        letter, mask, creases = slot_shape(slot)
        body, weld = materials[slot.role]
        relief = LETTER_SURFACE_RELIEF if slot.role == "letter" else SURFACE_RELIEF
        build_letter(letter, mask, float(scene["metres_per_pixel"]), body, weld, creases, relief)
        render_sprite(letter, mask, args.out, padding=slot_padding(slot.role))
        print(f"PREVIEW ONLY: {slot.id}, {args.samples} samples; no full sprite set")
        return
    built, templates, ious = _render_templates(
        materials, glb_dir, float(scene["metres_per_pixel"]), retained_heart
    )
    assembled: list[dict[str, object]] = []
    for slot in BANNER_SLOTS:
        tpl_entry, png_bytes = templates[slot.letter_char]
        if slot.role != "heart" or retained_heart is None:
            (dst_sprites / f"{slot.id}.png").write_bytes(png_bytes)
        assembled.append(
            {
                "id": slot.id,
                "image": f"sprites/{slot.id}.png",
                "role": slot.role,
                "row": slot.row,
                "x": tpl_entry["x"],
                "y": tpl_entry["y"],
                "width": tpl_entry["width"],
                "height": tpl_entry["height"],
                "colliders": tpl_entry["colliders"],
            }
        )
    placed = _layout_diagnostic_manifest(assembled)
    manifest = {
        "version": 1,
        "stageWidth": STAGE_SIZE,
        "stageHeight": STAGE_SIZE,
        "pixelRatio": 2,
        "letters": placed,
    }
    (args.out / "sprites.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.out / "banner-sprites-verification.json").write_text(
        json.dumps({"alpha_iou": ious}, indent=2) + "\n"
    )
    _assemble_studio_scene(scene, built, placed, args.out)
    print(f"CHRISTMAS BANNER STUDIO COMPLETE: {len(placed)} sprites available")


if __name__ == "__main__":
    main()

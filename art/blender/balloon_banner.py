"""Build and render the silver MERRY CHRISTMAS foil banner + ice-blue heart.

Run on assets/balloons/birthday-with-heart.blend inside Blender 5.0.1 with OptiX:
  blender -b assets/balloons/birthday-with-heart.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_banner.py -- \
    --out assets/balloons --reference assets/balloon-sources/happy-birthday.png
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import bpy

STAGE_SIZE = 1800
PADDING = 6

SILVER = (0.90, 0.91, 0.94, 1.0)
COOL_PERIMETER = (0.15, 0.16, 0.18, 1.0)
COOL_FLAG = (0.020, 0.022, 0.026, 1.0)
COOL_LIGHT = (0.98, 0.99, 1.0)
STUDIO_MATTE_BG = (0.38, 0.40, 0.42, 1.0)
HEART_SCRIM_TINT = (0.86, 0.96, 1.0, 1.0)
HEART_SCRIM_CENTER_STRENGTH = 2.55
HEART_SCRIM_EDGE_STRENGTH = 0.90


def _is_studio_prop(name: str) -> bool:
    return name in ("Backdrop", "Perimeter reflection card", "Heart front scrim") or (
        name.startswith("Reflection flag")
    )


@dataclass(frozen=True)
class BannerSlot:
    id: str
    role: str
    row: int | None
    source_id: str | None
    letter_char: str
    holes: int


BANNER_SLOTS: tuple[BannerSlot, ...] = (
    BannerSlot("01_M", "letter", 0, None, "M", 0),
    BannerSlot("02_E", "letter", 0, None, "E", 0),
    BannerSlot("03_R", "letter", 0, "08_R", "R", 1),
    BannerSlot("04_R", "letter", 0, "08_R", "R", 1),
    BannerSlot("05_Y", "letter", 0, "05_Y", "Y", 0),
    BannerSlot("06_C", "letter", 1, None, "C", 0),
    BannerSlot("07_H", "letter", 1, "01_H", "H", 0),
    BannerSlot("08_R", "letter", 1, "08_R", "R", 1),
    BannerSlot("09_I", "letter", 1, "07_I", "I", 0),
    BannerSlot("10_S", "letter", 1, None, "S", 0),
    BannerSlot("11_T", "letter", 1, "09_T", "T", 0),
    BannerSlot("12_M", "letter", 1, None, "M", 0),
    BannerSlot("13_A", "letter", 1, "02_A", "A", 1),
    BannerSlot("14_S", "letter", 1, None, "S", 0),
    BannerSlot("15_HEART", "heart", None, "14_HEART", "HEART", 0),
)

NEW_LETTER_CANONICAL_IDS: tuple[str, ...] = ("01_M", "02_E", "06_C", "10_S")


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
    """Retune reflection cards and softboxes for crisp silver and ice-blue foil."""
    for name, color in (
        ("Matte white background", STUDIO_MATTE_BG),
        ("Warm perimeter reflection", COOL_PERIMETER),
        ("Warm amber bounce card", COOL_FLAG),
    ):
        shader = bpy.data.materials[name].node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = color
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.data.color = COOL_LIGHT


def _make_heart_scrim_material(name: str) -> bpy.types.Material:
    """Build a soft studio diffusion scrim so the wide heart dome reads pale frosty ice blue."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = HEART_SCRIM_TINT
    tex = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Location"].default_value = (-0.42, -0.58, 0.0)
    mapping.inputs["Scale"].default_value = (1.65, 1.65, 1.0)
    grad = nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE"
    map_range = nodes.new("ShaderNodeMapRange")
    map_range.inputs["From Min"].default_value = 0.0
    map_range.inputs["From Max"].default_value = 1.0
    map_range.inputs["To Min"].default_value = HEART_SCRIM_EDGE_STRENGTH
    map_range.inputs["To Max"].default_value = HEART_SCRIM_CENTER_STRENGTH
    links.new(tex.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], grad.inputs["Vector"])
    links.new(grad.outputs["Fac"], map_range.inputs["Value"])
    links.new(map_range.outputs["Result"], emit.inputs["Strength"])
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def _add_heart_front_scrim(
    scene: bpy.types.Scene,
    heart_z: float,
    size_scale: float,
    y_offset: float,
) -> bpy.types.Object:
    from balloon_scale import TRACE_METRES_PER_PIXEL

    factor = float(scene["metres_per_pixel"]) / TRACE_METRES_PER_PIXEL
    bpy.ops.mesh.primitive_plane_add(
        size=size_scale * factor,
        location=(0.0, y_offset * factor, heart_z + 0.08 * factor),
        rotation=(math.pi / 2.0, 0.0, 0.0),
    )
    scrim = bpy.context.object
    scrim.name = "Heart front scrim"
    scrim.data.materials.append(_make_heart_scrim_material("Heart front diffusion scrim"))
    scrim.visible_camera = False
    scrim.visible_shadow = False
    scrim.visible_diffuse = False
    scrim.visible_glossy = True
    return scrim


def _layout_diagnostic_manifest(
    entries: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Arrange all 15 banner sprites cleanly inside the 1800x1800 diagnostic stage."""
    placed: list[dict[str, object]] = []
    row_tops = {0: 470, 1: 780}
    row_gaps = {0: 18, 1: 12}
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


def _prepare_sprite_pass(scene: bpy.types.Scene) -> None:
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 2400
    scene.render.use_border = scene.render.use_crop_to_border = True
    scene.render.use_persistent_data = True
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.visible_camera = False
            if not _is_studio_prop(obj.name):
                obj.visible_shadow = False
                obj.visible_glossy = False
                obj.visible_diffuse = False


def _replace_materials(
    obj: bpy.types.Object, body: bpy.types.Material, weld: bpy.types.Material
) -> None:
    assert len(obj.data.materials) == 2, (obj.name, len(obj.data.materials))
    obj.data.materials[0] = body
    obj.data.materials[1] = weld


def _render_reused_templates(
    scene: bpy.types.Scene,
    reference_path: Path,
    silver_body: bpy.types.Material,
    silver_weld: bpy.types.Material,
    ice_body: bpy.types.Material,
    ice_weld: bpy.types.Material,
    out_dir: Path,
) -> tuple[dict[str, tuple[dict[str, object], bytes]], dict[str, float]]:
    from balloon_heart import HEART_BOUNDS, heart_mask
    from balloon_reference import LETTERS, Letter, trace
    from balloon_sprites import render_sprite

    needed_sources = sorted({slot.source_id for slot in BANNER_SLOTS if slot.source_id is not None})
    ref_letters = {letter.name: letter for letter in LETTERS}
    ref_masks = {
        letter.name: mask for letter, mask in zip(LETTERS, trace(reference_path), strict=True)
    }
    flags = [obj for obj in scene.objects if obj.name.startswith("Reflection flag")]
    templates: dict[str, tuple[dict[str, object], bytes]] = {}
    ious: dict[str, float] = {}
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp_dir = Path(tmp_name)
        for source_id in needed_sources:
            obj = bpy.data.objects[source_id]
            if source_id == "14_HEART":
                _replace_materials(obj, ice_body, ice_weld)
                _export_glb(obj, out_dir / "14_HEART.glb")
                letter = Letter("14_HEART", HEART_BOUNDS, 0)
                mask = heart_mask()
                for flag in flags:
                    flag.visible_glossy = False
                scrim = _add_heart_front_scrim(scene, float(obj.location.z), 5.6, -1.55)
                try:
                    sprite, iou = render_sprite(letter, mask, tmp_dir, padding=PADDING)
                finally:
                    bpy.data.objects.remove(scrim, do_unlink=True)
                    for flag in flags:
                        flag.visible_glossy = True
            else:
                _replace_materials(obj, silver_body, silver_weld)
                letter = ref_letters[source_id]
                mask = ref_masks[source_id]
                sprite, iou = render_sprite(letter, mask, tmp_dir, padding=PADDING)
            png_bytes = (tmp_dir / "sprites" / f"{source_id}.png").read_bytes()
            templates[source_id] = (asdict(sprite), png_bytes)
            ious[source_id] = iou
            print(f"REUSED {source_id}: alpha IoU={iou:.6f}")
    return templates, ious


def _render_new_templates(
    scene: bpy.types.Scene,
    silver_body: bpy.types.Material,
    silver_weld: bpy.types.Material,
    out_dir: Path,
) -> tuple[
    dict[str, bpy.types.Object],
    dict[str, tuple[dict[str, object], bytes]],
    dict[str, float],
]:
    from balloon_banner_masks import new_letter_bounds, new_letter_creases, new_letter_mask
    from balloon_mesh import build_letter
    from balloon_reference import Letter
    from balloon_sprites import render_sprite

    scale = float(scene["metres_per_pixel"])
    built: dict[str, bpy.types.Object] = {}
    templates: dict[str, tuple[dict[str, object], bytes]] = {}
    ious: dict[str, float] = {}
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp_dir = Path(tmp_name)
        for slot in BANNER_SLOTS:
            if slot.id not in NEW_LETTER_CANONICAL_IDS:
                continue
            bounds = new_letter_bounds(slot.letter_char)
            letter = Letter(slot.id, bounds, slot.holes)
            mask = new_letter_mask(slot.letter_char)
            obj = build_letter(
                letter,
                mask,
                scale,
                silver_body,
                silver_weld,
                new_letter_creases(slot.letter_char),
            )
            obj["construction"] = "authored silver foil Christmas letter; same inflated envelope"
            obj["photo_traced"] = False
            _export_glb(obj, out_dir / f"{slot.id}.glb")
            obj.visible_camera = False
            sprite, iou = render_sprite(letter, mask, tmp_dir, padding=PADDING)
            obj.visible_shadow = False
            obj.visible_glossy = False
            obj.visible_diffuse = False
            png_bytes = (tmp_dir / "sprites" / f"{slot.id}.png").read_bytes()
            built[slot.letter_char] = obj
            templates[slot.letter_char] = (asdict(sprite), png_bytes)
            ious[slot.id] = iou
            print(f"NEW LETTER {slot.id}: alpha IoU={iou:.6f}")
    return built, templates, ious


def _assemble_studio_scene(
    scene: bpy.types.Scene,
    built_new: dict[str, bpy.types.Object],
    placed_manifest: list[dict[str, object]],
    out_dir: Path,
) -> None:
    scale = float(scene["metres_per_pixel"])
    scene_templates: dict[str, bpy.types.Object] = {
        obj.name: obj for obj in list(scene.objects) if obj.type == "MESH"
    }
    final_objects: list[bpy.types.Object] = []
    manifest_by_id = {str(item["id"]): item for item in placed_manifest}
    used_canonical: set[str] = set()
    for slot in BANNER_SLOTS:
        entry = manifest_by_id[slot.id]
        if slot.source_id is None and slot.letter_char not in used_canonical:
            obj = built_new[slot.letter_char]
            used_canonical.add(slot.letter_char)
        else:
            src = (
                built_new[slot.letter_char]
                if slot.source_id is None
                else scene_templates[slot.source_id]
            )
            obj = src.copy()
            obj.data = src.data.copy()
            obj.animation_data_clear()
            obj.name = f"banner_{slot.id}"
            bpy.context.collection.objects.link(obj)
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
        final_objects.append(obj)
    final_set = set(final_objects)
    for obj in list(scene.objects):
        if obj.type == "MESH" and obj not in final_set and not _is_studio_prop(obj.name):
            bpy.data.objects.remove(obj, do_unlink=True)
    for slot, obj in zip(BANNER_SLOTS, final_objects, strict=True):
        obj.name = slot.id
    heart_obj = bpy.data.objects["15_HEART"]
    _add_heart_front_scrim(scene, float(heart_obj.location.z), 2.4, -1.25)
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
    parser.add_argument("--reference", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.out.mkdir(parents=True, exist_ok=True)
    dst_sprites = args.out / "sprites"
    dst_sprites.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_set(1)
    _enable_optix(scene)
    _configure_cool_studio(scene)
    silver_body = foil_material("Silver metallized film", 0.075, SILVER)
    silver_weld = foil_material("Silver heat weld", 0.10, SILVER)
    ice_body = foil_material("Ice blue metallized film", 0.075, ICE_BLUE)
    ice_weld = foil_material("Ice blue heat weld", 0.10, ICE_BLUE)
    _prepare_sprite_pass(scene)
    reused_templates, reused_ious = _render_reused_templates(
        scene, args.reference, silver_body, silver_weld, ice_body, ice_weld, args.out
    )
    built_new, new_templates, new_ious = _render_new_templates(
        scene, silver_body, silver_weld, args.out
    )
    assembled: list[dict[str, object]] = []
    for slot in BANNER_SLOTS:
        if slot.source_id is None:
            tpl_entry, png_bytes = new_templates[slot.letter_char]
        else:
            tpl_entry, png_bytes = reused_templates[slot.source_id]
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
        json.dumps(
            {"new_letter_alpha_iou": new_ious, "reused_source_alpha_iou": reused_ious},
            indent=2,
        )
        + "\n"
    )
    _assemble_studio_scene(scene, built_new, placed, args.out)
    print(f"CHRISTMAS BANNER STUDIO COMPLETE: {len(placed)} sprites written")


if __name__ == "__main__":
    main()

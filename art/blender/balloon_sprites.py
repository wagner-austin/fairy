"""Render independent transparent Cycles birthday letters and contact proxies.

Run on the generated happy-birthday.blend with --reference PNG --out DIRECTORY
(use a dedicated birthday directory such as assets/balloons/birthday; writing
into the shipped Christmas banner directory is refused). The manifest uses
photo-stage pixels; PNGs have twice that pixel density.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np
    from balloon_reference import Letter
    from numpy.typing import NDArray

BANNER_MANIFEST_MARKER = "merry-christmas.blend"
BIRTHDAY_OUT_SUBDIR = "birthday"


def _has_banner_manifest(sprites_json: Path) -> bool:
    """Return True when ``sprites.json`` carries shipped banner role entries."""
    if not sprites_json.is_file():
        return False
    parsed = json.loads(sprites_json.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        return False
    letters = parsed.get("letters")
    if not isinstance(letters, list):
        return False
    return any(isinstance(entry, dict) and "role" in entry for entry in letters)


def assert_birthday_output_dir(out_dir: Path) -> None:
    """Refuse writing birthday sprites into a directory that owns the shipped banner."""
    if (out_dir / BANNER_MANIFEST_MARKER).exists() or _has_banner_manifest(
        out_dir / "sprites.json"
    ):
        raise ValueError(
            "FAIRY_BIRTHDAY_OVERWRITES_BANNER: "
            f"{out_dir} holds the shipped Christmas banner; write birthday sprites to a "
            f"dedicated directory such as {out_dir / BIRTHDAY_OUT_SUBDIR}"
        )


@dataclass(frozen=True)
class SpriteRectangle:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Sprite:
    id: str
    image: str
    x: int
    y: int
    width: int
    height: int
    colliders: list[SpriteRectangle]


def verify_sprite(filename: Path, mask: NDArray[np.bool_], padding: int) -> float:
    """Check the delivered PNG's alpha against its independent source trace."""
    import bpy
    import numpy as np

    expected = np.pad(mask, padding)
    height, width = expected.shape
    image = bpy.data.images.load(str(filename), check_existing=False)
    assert tuple(image.size) == (width * 2, height * 2), (filename, tuple(image.size))
    pixels = np.empty(width * height * 16, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    alpha = pixels.reshape(height * 2, width * 2, 4)[::-1, :, 3]
    actual = alpha.reshape(height, 2, width, 2).mean(axis=(1, 3)) > 0.5
    iou = int(np.count_nonzero(actual & expected)) / int(np.count_nonzero(actual | expected))
    assert iou > 0.985, (filename, iou)
    assert np.max(alpha[:2]) == np.max(alpha[-2:]) == 0
    assert np.max(alpha[:, :2]) == np.max(alpha[:, -2:]) == 0
    bpy.data.images.remove(image)
    return iou


def sprite_definition(letter: Letter, mask: NDArray[np.bool_], padding: int) -> Sprite:
    """Describe the crop and collider contract independently of rendering."""
    from balloon_reference import collision_rectangles

    x0, y0, x1, y1 = letter.bounds
    left, top, right, bottom = x0 - padding, y0 - padding, x1 + padding, y1 + padding
    colliders = [
        SpriteRectangle(r.x + padding, r.y + padding, r.width, r.height)
        for r in collision_rectangles(mask)
    ]
    return Sprite(
        letter.name,
        f"sprites/{letter.name}.png",
        left,
        top,
        right - left,
        bottom - top,
        colliders,
    )


def render_sprite(
    letter: Letter, mask: NDArray[np.bool_], output: Path, padding: int = 6
) -> tuple[Sprite, float]:
    """Render one envelope in the loaded studio with shared crop/proxy rules."""
    import bpy

    scene = bpy.context.scene
    sprite = sprite_definition(letter, mask, padding)
    left, top = sprite.x, sprite.y
    right, bottom = left + sprite.width, top + sprite.height
    obj = bpy.data.objects[letter.name]
    obj.visible_camera = True
    # Blender truncates borders; stay inside each exact integer boundary.
    scene.render.border_min_x = (left + 0.001) / 1200
    scene.render.border_max_x = (right + 0.001) / 1200
    scene.render.border_min_y = (1200 - bottom + 0.001) / 1200
    scene.render.border_max_y = (1200 - top + 0.001) / 1200
    filename = output / "sprites" / f"{letter.name}.png"
    filename.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(filename)
    bpy.ops.render.render(write_still=True)
    correspondence = verify_sprite(filename, mask, padding)
    obj.visible_camera = False
    return sprite, correspondence


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    assert_birthday_output_dir(args.out)

    import bpy

    blender_dir = str(Path(__file__).resolve().parent)
    if blender_dir not in sys.path:
        sys.path.append(blender_dir)
    from balloon_reference import LETTERS, trace

    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 2400
    scene.render.resolution_percentage = 100
    scene.render.use_border = True
    scene.render.use_crop_to_border = True
    scene.render.use_persistent_data = True
    scene.render.image_settings.color_mode = "RGBA"
    # Retain the actual studio in reflections while removing it from the
    # transparent picture. Other letters likewise remain reflection partners.
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.visible_camera = False
    sprites: list[Sprite] = []
    correspondence: dict[str, float] = {}
    for letter, mask in zip(LETTERS, trace(args.reference), strict=True):
        sprite, iou = render_sprite(letter, mask, args.out)
        sprites.append(sprite)
        correspondence[letter.name] = iou
    manifest = {
        "version": 1,
        "stageWidth": 1200,
        "stageHeight": 1200,
        "pixelRatio": 2,
        "letters": [asdict(sprite) for sprite in sprites],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "sprites.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.out / "sprites-verification.json").write_text(
        json.dumps({"alpha_iou_vs_source_trace": correspondence}, indent=2) + "\n"
    )
    print(f"BALLOON SPRITES: rendered {len(sprites)} independent transparent letters at 2x")


if __name__ == "__main__":
    main()

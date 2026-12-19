"""Shipped Christmas balloon manifest and birthday-studio isolation verification.

The bear site ships fifteen sprites from ``assets/balloons/``: fourteen silver
foil letters spelling ``MERRY`` (row 0) and ``CHRISTMAS`` (row 1) plus the
ice-blue foil heart (``15_HEART``). ``art/blender/balloon_banner.py`` is the
sole owner of ``assets/balloons/sprites.json`` and ``assets/balloons/sprites/``.
This module validates that manifest and proves ``art/blender/balloon_sprites.py``
refuses to write birthday sprites into the shipped banner directory.
"""

from __future__ import annotations

import hmac
import json
import subprocess
import sys
from pathlib import Path
from typing import Final, TypedDict

from mcp_shared_py.file_io import read_file
from mcp_shared_py.validation import require_int, require_str
from mcp_shared_py.validation_containers import require_list

from .errors import AnimationFileMissingError, AssetFileChangedError
from .record import RecordMalformedError, require_exact_keys, sha256_hex

#: Manifest file name shipped under ``assets/balloons/``.
BALLOON_MANIFEST_NAME: Final[str] = "sprites.json"

#: Subdirectory holding the shipped balloon sprite PNGs.
BALLOON_SPRITES_DIR: Final[str] = "sprites"

#: Blender script that renders the separate birthday letter sprites.
BIRTHDAY_SPRITES_SCRIPT: Final[str] = "balloon_sprites.py"

#: Refusal code emitted when birthday sprites are pointed at the shipped banner.
BIRTHDAY_OVERWRITE_CODE: Final[str] = "FAIRY_BIRTHDAY_OVERWRITES_BANNER"

#: Exact top-level keys of the shipped balloon manifest.
BALLOON_MANIFEST_KEYS: Final[tuple[str, ...]] = (
    "version",
    "stageWidth",
    "stageHeight",
    "pixelRatio",
    "letters",
)

#: Exact keys of each letter or heart entry in the shipped balloon manifest.
BALLOON_ENTRY_KEYS: Final[tuple[str, ...]] = (
    "id",
    "image",
    "role",
    "row",
    "x",
    "y",
    "width",
    "height",
    "colliders",
)

#: Exact keys of each row-strip collider rectangle.
COLLIDER_KEYS: Final[tuple[str, ...]] = ("x", "y", "width", "height")

#: Expected manifest metadata for the shipped MERRY CHRISTMAS + heart banner.
EXPECTED_VERSION: Final[int] = 1
EXPECTED_STAGE_SIZE: Final[int] = 1800
EXPECTED_PIXEL_RATIO: Final[int] = 2

#: Exact ordered ``(id, role, row)`` slots of the shipped Christmas banner.
EXPECTED_BANNER_SLOTS: Final[tuple[tuple[str, str, int | None], ...]] = (
    ("01_M", "letter", 0),
    ("02_E", "letter", 0),
    ("03_R", "letter", 0),
    ("04_R", "letter", 0),
    ("05_Y", "letter", 0),
    ("06_C", "letter", 1),
    ("07_H", "letter", 1),
    ("08_R", "letter", 1),
    ("09_I", "letter", 1),
    ("10_S", "letter", 1),
    ("11_T", "letter", 1),
    ("12_M", "letter", 1),
    ("13_A", "letter", 1),
    ("14_S", "letter", 1),
    ("15_HEART", "heart", None),
)

#: Standard 8-byte PNG file signature.
PNG_SIGNATURE: Final[bytes] = b"\x89PNG\r\n\x1a\n"


class BalloonSlotEntry(TypedDict):
    """One verified entry in the shipped balloon ``sprites.json``."""

    id: str
    image: str
    role: str
    row: int | None
    x: int
    y: int
    width: int
    height: int
    collider_count: int


class BalloonSpriteManifest(TypedDict):
    """Decoded contents of the shipped ``assets/balloons/sprites.json``."""

    version: int
    stage_width: int
    stage_height: int
    pixel_ratio: int
    slots: tuple[BalloonSlotEntry, ...]


def _require_exact_int(value: object, expected: int, field: str, source: str) -> int:
    number = require_int(value, field)
    if number not in (expected,):
        raise RecordMalformedError(source, f"{field} is {number}, not {expected}")
    return number


def _require_exact_str(value: object, expected: str, field: str, source: str) -> str:
    text = require_str(value, field)
    if text not in (expected,):
        raise RecordMalformedError(source, f"{field} is {text!r}, not {expected!r}")
    return text


def _require_positive_int(value: object, field: str, source: str) -> int:
    number = require_int(value, field)
    if number < 1:
        raise RecordMalformedError(source, f"{field} must be positive, got {number}")
    return number


def _require_row(value: object, expected: int | None, field: str, source: str) -> int | None:
    if expected is None:
        if value is not None:
            raise RecordMalformedError(source, f"{field} must be null, got {value!r}")
        return None
    return _require_exact_int(value, expected, field, source)


def _decode_colliders(raw: object, field: str, source: str) -> int:
    items = require_list(raw, field)
    if not items:
        raise RecordMalformedError(source, f"{field} must be non-empty")
    for idx, item in enumerate(items):
        rect = require_exact_keys(item, COLLIDER_KEYS, f"{field}[{idx}]", source)
        require_int(rect["x"], f"{field}[{idx}].x")
        require_int(rect["y"], f"{field}[{idx}].y")
        _require_positive_int(rect["width"], f"{field}[{idx}].width", source)
        _require_positive_int(rect["height"], f"{field}[{idx}].height", source)
    return len(items)


def _decode_slot(
    raw: object,
    expected_id: str,
    expected_role: str,
    expected_row: int | None,
    index: int,
    source: str,
) -> BalloonSlotEntry:
    prefix = f"letters[{index}]"
    entry = require_exact_keys(raw, BALLOON_ENTRY_KEYS, prefix, source)
    slot_id = _require_exact_str(entry["id"], expected_id, f"{prefix}.id", source)
    expected_image = f"{BALLOON_SPRITES_DIR}/{slot_id}.png"
    return BalloonSlotEntry(
        id=slot_id,
        image=_require_exact_str(entry["image"], expected_image, f"{prefix}.image", source),
        role=_require_exact_str(entry["role"], expected_role, f"{prefix}.role", source),
        row=_require_row(entry["row"], expected_row, f"{prefix}.row", source),
        x=require_int(entry["x"], f"{prefix}.x"),
        y=require_int(entry["y"], f"{prefix}.y"),
        width=_require_positive_int(entry["width"], f"{prefix}.width", source),
        height=_require_positive_int(entry["height"], f"{prefix}.height", source),
        collider_count=_decode_colliders(entry["colliders"], f"{prefix}.colliders", source),
    )


def decode_balloon_manifest(text: str, source: str) -> BalloonSpriteManifest:
    """Decode and strictly validate the shipped Christmas balloon ``sprites.json``."""
    parsed: object = json.loads(text)
    root = require_exact_keys(parsed, BALLOON_MANIFEST_KEYS, "balloons", source)
    raw_letters = require_list(root["letters"], "letters")
    if len(raw_letters) not in (len(EXPECTED_BANNER_SLOTS),):
        raise RecordMalformedError(
            source,
            f"letters has {len(raw_letters)} entries, not {len(EXPECTED_BANNER_SLOTS)}",
        )
    slots = tuple(
        _decode_slot(raw_item, slot_id, role, row, index, source)
        for index, (raw_item, (slot_id, role, row)) in enumerate(
            zip(raw_letters, EXPECTED_BANNER_SLOTS, strict=True)
        )
    )
    return BalloonSpriteManifest(
        version=_require_exact_int(root["version"], EXPECTED_VERSION, "version", source),
        stage_width=_require_exact_int(
            root["stageWidth"], EXPECTED_STAGE_SIZE, "stageWidth", source
        ),
        stage_height=_require_exact_int(
            root["stageHeight"], EXPECTED_STAGE_SIZE, "stageHeight", source
        ),
        pixel_ratio=_require_exact_int(
            root["pixelRatio"], EXPECTED_PIXEL_RATIO, "pixelRatio", source
        ),
        slots=slots,
    )


def _snapshot_shipped_digests(
    balloons_dir: Path, slots: tuple[BalloonSlotEntry, ...]
) -> dict[str, str]:
    digests: dict[str, str] = {
        BALLOON_MANIFEST_NAME: sha256_hex(read_file(str(balloons_dir / BALLOON_MANIFEST_NAME)))
    }
    for slot in slots:
        digests[slot["image"]] = sha256_hex(read_file(str(balloons_dir / slot["image"])))
    return digests


def verify_balloon_directory(balloons_dir: Path) -> BalloonSpriteManifest:
    """Verify the shipped 15-slot Christmas banner manifest and sprite PNGs."""
    manifest_path = balloons_dir / BALLOON_MANIFEST_NAME
    if not manifest_path.is_file():
        raise AnimationFileMissingError(
            str(balloons_dir), f"{BALLOON_MANIFEST_NAME} is not present"
        )
    sprites_dir = balloons_dir / BALLOON_SPRITES_DIR
    if not sprites_dir.is_dir():
        raise AnimationFileMissingError(
            str(balloons_dir), f"{BALLOON_SPRITES_DIR} directory is not present"
        )
    manifest = decode_balloon_manifest(
        read_file(str(manifest_path)).decode("utf-8"), str(manifest_path)
    )
    expected_pngs: set[str] = set()
    for slot in manifest["slots"]:
        png_name = f"{slot['id']}.png"
        expected_pngs.add(png_name)
        png_path = sprites_dir / png_name
        if not png_path.is_file():
            raise AnimationFileMissingError(str(balloons_dir), f"{slot['image']} is not present")
        header = read_file(str(png_path))[: len(PNG_SIGNATURE)]
        if header not in (PNG_SIGNATURE,):
            raise RecordMalformedError(str(png_path), "does not start with a PNG signature")
    extra = sorted(path.name for path in sprites_dir.iterdir() if path.name not in expected_pngs)
    if extra:
        raise RecordMalformedError(str(sprites_dir), f"unexpected sprite files: {extra}")
    return manifest


def verify_birthday_isolation(studio_dir: Path, balloons_dir: Path) -> Path:
    """Prove ``balloon_sprites.py`` refuses overwriting ``balloons_dir`` and leaves it untouched."""
    script_path = studio_dir / BIRTHDAY_SPRITES_SCRIPT
    if not script_path.is_file():
        raise AnimationFileMissingError(
            str(studio_dir), f"{BIRTHDAY_SPRITES_SCRIPT} is not present"
        )
    manifest = verify_balloon_directory(balloons_dir)
    before = _snapshot_shipped_digests(balloons_dir, manifest["slots"])
    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--",
            "--reference",
            str(balloons_dir / "front.png"),
            "--out",
            str(balloons_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode in (0,) or BIRTHDAY_OVERWRITE_CODE not in result.stderr:
        raise RecordMalformedError(
            str(script_path),
            f"did not refuse shipped banner directory {balloons_dir} with "
            f"{BIRTHDAY_OVERWRITE_CODE} (exit {result.returncode})",
        )
    after = _snapshot_shipped_digests(balloons_dir, manifest["slots"])
    for rel_path, expected_sha in before.items():
        actual_sha = after[rel_path]
        if not hmac.compare_digest(actual_sha, expected_sha):
            raise AssetFileChangedError(
                str(balloons_dir), f"{rel_path} changed from {expected_sha} to {actual_sha}"
            )
    return script_path


__all__ = [
    "BALLOON_ENTRY_KEYS",
    "BALLOON_MANIFEST_KEYS",
    "BALLOON_MANIFEST_NAME",
    "BALLOON_SPRITES_DIR",
    "BIRTHDAY_OVERWRITE_CODE",
    "BIRTHDAY_SPRITES_SCRIPT",
    "COLLIDER_KEYS",
    "EXPECTED_BANNER_SLOTS",
    "EXPECTED_PIXEL_RATIO",
    "EXPECTED_STAGE_SIZE",
    "EXPECTED_VERSION",
    "PNG_SIGNATURE",
    "BalloonSlotEntry",
    "BalloonSpriteManifest",
    "decode_balloon_manifest",
    "verify_balloon_directory",
    "verify_birthday_isolation",
]

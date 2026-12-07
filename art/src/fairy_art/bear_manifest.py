"""Stop-motion bear sprite manifest, provenance, and Blender studio verification.

The Blender Cycles studio (:file:`art/blender/bear_studio.py`) renders 254
stop-motion frames across seventeen clips (``idle``, ``look``, ``wave``,
``turnR``, ``turnL``, ``stopR``, ``stopL``, ``walkR``, ``walkL``,
``sitDown``, ``standUp``, ``sitIdle``, ``sitLookL``, ``sitLookR``,
``sitFeet``, ``sitPat``, ``sitWave``) and writes ``sprites.json``. This module
decodes and encodes that manifest strictly, verifies every shipped WebP frame
and SHA-256 digest in ``app/static/bear/provenance.json``, and verifies that
the modular Blender studio sources parse cleanly and expose the studio entry
points.
"""

from __future__ import annotations

import ast
import hmac
import json
import math
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Final, TypedDict

from mcp_shared_py.file_io import read_file
from mcp_shared_py.validation import require_float, require_int, require_str
from mcp_shared_py.validation_containers import require_list, require_mapping

from .errors import AnimationFileMissingError, AssetFileChangedError
from .pipeline import sha256_hex
from .record import RecordMalformedError, require_digest, require_keys

#: Manifest file name written by the Blender studio.
SPRITES_MANIFEST_NAME: Final[str] = "sprites.json"

#: Provenance file name carried beside the bear sprites.
PROVENANCE_NAME: Final[str] = "provenance.json"

#: Exact top-level keys of ``sprites.json``, in order.
MANIFEST_FIELDS: Final[tuple[str, ...]] = (
    "fps",
    "frame_heights_per_bear",
    "frame_aspect",
    "ground_in_frame",
    "walk_advance",
    "turn_advance",
    "stop_advance",
    "clips",
)

#: Required keys inside ``provenance.json["sprites"]``.
PROVENANCE_SPRITE_FIELDS: Final[tuple[str, ...]] = (
    "file",
    "frames",
    "manifestSha256",
    "framesSha256",
)

#: Required Blender studio modules under ``art/blender/``.
STUDIO_MODULES: Final[tuple[str, ...]] = (
    "bear_mesh.py",
    "bear_groom.py",
    "bear_poses.py",
    "bear_studio.py",
)

#: Required top-level functions in ``bear_studio.py``.
STUDIO_ENTRYPOINTS: Final[tuple[str, ...]] = ("main", "render_sprites")


class BearClipName(StrEnum):
    """The seventeen stop-motion clip names rendered by the bear studio."""

    IDLE = "idle"
    LOOK = "look"
    WAVE = "wave"
    TURN_R = "turnR"
    TURN_L = "turnL"
    STOP_R = "stopR"
    STOP_L = "stopL"
    WALK_R = "walkR"
    WALK_L = "walkL"
    SIT_DOWN = "sitDown"
    STAND_UP = "standUp"
    SIT_IDLE = "sitIdle"
    SIT_LOOK_L = "sitLookL"
    SIT_LOOK_R = "sitLookR"
    SIT_FEET = "sitFeet"
    SIT_PAT = "sitPat"
    SIT_WAVE = "sitWave"


#: Expected clip keys in canonical order.
CLIP_NAMES: Final[tuple[str, ...]] = tuple(clip.value for clip in BearClipName)


class BearSpriteManifest(TypedDict):
    """Decoded contents of ``app/static/bear/sprites.json``.

    Attributes:
        fps: Stop-motion playback rate in frames per second.
        frame_heights_per_bear: Camera frame height in bear-height units.
        frame_aspect: Width divided by height of each sprite frame.
        ground_in_frame: Vertical fraction from top to the bear's ground plane.
        walk_advance: Horizontal bear-height advance for each walk frame.
        turn_advance: Horizontal bear-height advance for each start-turn frame.
        stop_advance: Horizontal bear-height advance for each stop-turn frame.
        clips: Frame count for each of the seventeen named clips.
    """

    fps: int
    frame_heights_per_bear: float
    frame_aspect: float
    ground_in_frame: float
    walk_advance: tuple[float, ...]
    turn_advance: tuple[float, ...]
    stop_advance: tuple[float, ...]
    clips: dict[BearClipName, int]


class BearProvenanceSprites(TypedDict):
    """Verified ``sprites`` record extracted from ``provenance.json``.

    Attributes:
        file: The manifest filename, always ``sprites.json``.
        frames: Total number of rendered sprite frames.
        manifest_sha256: Lowercase SHA-256 of ``sprites.json``.
        frames_sha256: Lowercase SHA-256 of the sorted ``sha256sum`` table.
    """

    file: str
    frames: int
    manifest_sha256: str
    frames_sha256: str


def _require_positive_int(value: object, field: str, source: str) -> int:
    """Require an integer strictly greater than zero."""
    number = require_int(value, field)
    if number <= 0:
        raise RecordMalformedError(source, f"{field} must be positive, got {number}")
    return number


def _require_finite_float(value: object, field: str, source: str) -> float:
    """Require a finite JSON number as ``float``."""
    number = require_float(value, field)
    if not math.isfinite(number):
        raise RecordMalformedError(source, f"{field} must be finite, got {number}")
    return number


def _require_positive_float(value: object, field: str, source: str) -> float:
    """Require a finite JSON number strictly greater than zero."""
    number = _require_finite_float(value, field, source)
    if number <= 0.0:
        raise RecordMalformedError(source, f"{field} must be positive, got {number}")
    return number


def _require_unit_fraction(value: object, field: str, source: str) -> float:
    """Require a finite JSON number strictly between zero and one."""
    number = _require_finite_float(value, field, source)
    if number <= 0.0 or number >= 1.0:
        raise RecordMalformedError(source, f"{field} must lie in (0, 1), got {number}")
    return number


def _require_non_negative_float(value: object, field: str, source: str) -> float:
    """Require a finite JSON number greater than or equal to zero."""
    number = _require_finite_float(value, field, source)
    if number < 0.0:
        raise RecordMalformedError(source, f"{field} must be non-negative, got {number}")
    return number


def encode_bear_manifest(manifest: BearSpriteManifest) -> str:
    """Encode a bear sprite manifest as formatted JSON.

    Args:
        manifest: The manifest to encode.

    Returns:
        Two-space indented JSON ending in a newline, with fields in
        :data:`MANIFEST_FIELDS` order.
    """
    document: dict[str, object] = {
        "fps": manifest["fps"],
        "frame_heights_per_bear": manifest["frame_heights_per_bear"],
        "frame_aspect": manifest["frame_aspect"],
        "ground_in_frame": manifest["ground_in_frame"],
        "walk_advance": list(manifest["walk_advance"]),
        "turn_advance": list(manifest["turn_advance"]),
        "stop_advance": list(manifest["stop_advance"]),
        "clips": {clip.value: manifest["clips"][clip] for clip in BearClipName},
    }
    return json.dumps(document, indent=2) + "\n"


def _decode_advance_pair(
    document: Mapping[str, object],
    clips: dict[BearClipName, int],
    field: str,
    clip_r: BearClipName,
    clip_l: BearClipName,
    source: str,
) -> tuple[float, ...]:
    """Decode one non-negative per-frame advance table and verify it matches both clips."""
    raw = require_list(document[field], field)
    values = tuple(
        _require_non_negative_float(item, f"{field}[{index}]", source)
        for index, item in enumerate(raw)
    )
    for clip in (clip_r, clip_l):
        expected = clips[clip]
        if len(values) not in (expected,):
            raise RecordMalformedError(
                source,
                f"{field} has {len(values)} entries, not {clip.value}'s {expected}",
            )
    return values


def decode_bear_manifest(text: str, source: str) -> BearSpriteManifest:
    """Decode and validate ``sprites.json``.

    Args:
        text: The JSON text.
        source: Path or label for refusal messages.

    Returns:
        The validated manifest.

    Raises:
        RecordMalformedError: When keys, bounds, or advance counts fail.
        JSONTypeError: When a field has the wrong JSON type.
    """
    parsed: object = json.loads(text)
    document = require_mapping(parsed, source)
    if tuple(document) not in (MANIFEST_FIELDS,):
        raise RecordMalformedError(source, f"holds {list(document)}, not {list(MANIFEST_FIELDS)}")
    clips_raw = require_keys(document["clips"], CLIP_NAMES, "clips", source)
    clips: dict[BearClipName, int] = {
        clip: _require_positive_int(clips_raw[clip.value], f"clips.{clip.value}", source)
        for clip in BearClipName
    }
    walk_advance = _decode_advance_pair(
        document, clips, "walk_advance", BearClipName.WALK_R, BearClipName.WALK_L, source
    )
    turn_advance = _decode_advance_pair(
        document, clips, "turn_advance", BearClipName.TURN_R, BearClipName.TURN_L, source
    )
    stop_advance = _decode_advance_pair(
        document, clips, "stop_advance", BearClipName.STOP_R, BearClipName.STOP_L, source
    )
    return BearSpriteManifest(
        fps=_require_positive_int(document["fps"], "fps", source),
        frame_heights_per_bear=_require_positive_float(
            document["frame_heights_per_bear"], "frame_heights_per_bear", source
        ),
        frame_aspect=_require_positive_float(document["frame_aspect"], "frame_aspect", source),
        ground_in_frame=_require_unit_fraction(
            document["ground_in_frame"], "ground_in_frame", source
        ),
        walk_advance=walk_advance,
        turn_advance=turn_advance,
        stop_advance=stop_advance,
        clips=clips,
    )


def decode_provenance_sprites(text: str, source: str) -> BearProvenanceSprites:
    """Extract and validate the ``sprites`` entry from ``provenance.json``.

    Args:
        text: The provenance JSON text.
        source: Path or label for refusal messages.

    Returns:
        The validated sprites provenance record.

    Raises:
        RecordMalformedError: When required keys, filename, or digests are invalid.
        JSONTypeError: When a field has the wrong JSON type.
    """
    parsed: object = json.loads(text)
    root = require_mapping(parsed, source)
    if "sprites" not in root:
        raise RecordMalformedError(source, "is missing 'sprites'")
    sprites = require_mapping(root["sprites"], "sprites")
    for key in PROVENANCE_SPRITE_FIELDS:
        if key not in sprites:
            raise RecordMalformedError(source, f"sprites is missing {key!r}")
    manifest_file = require_str(sprites["file"], "sprites.file")
    if manifest_file not in (SPRITES_MANIFEST_NAME,):
        raise RecordMalformedError(
            source, f"sprites.file is {manifest_file!r}, not {SPRITES_MANIFEST_NAME!r}"
        )
    return BearProvenanceSprites(
        file=manifest_file,
        frames=_require_positive_int(sprites["frames"], "sprites.frames", source),
        manifest_sha256=require_digest(sprites["manifestSha256"], "sprites.manifestSha256", source),
        frames_sha256=require_digest(sprites["framesSha256"], "sprites.framesSha256", source),
    )


def expected_sprite_files(manifest: BearSpriteManifest) -> tuple[str, ...]:
    """Return all expected ``spr_<clip>_<nn>.webp`` filenames in sorted order."""
    names = [
        f"spr_{clip.value}_{index:02d}.webp"
        for clip in BearClipName
        for index in range(manifest["clips"][clip])
    ]
    return tuple(sorted(names))


def compute_frames_digest(bear_dir: Path, names: tuple[str, ...]) -> str:
    """Compute the SHA-256 of the sorted ``<sha256>  <name>\\n`` table."""
    lines: list[str] = []
    for name in names:
        frame_path = bear_dir / name
        if not frame_path.is_file():
            raise AnimationFileMissingError(str(bear_dir), f"{name} is not present")
        digest = sha256_hex(read_file(str(frame_path)))
        lines.append(f"{digest}  {name}\n")
    return sha256_hex("".join(lines).encode("utf-8"))


def verify_bear_directory(bear_dir: Path) -> BearSpriteManifest:
    """Verify ``sprites.json``, ``provenance.json``, and all shipped bear WebP frames.

    Args:
        bear_dir: Directory containing ``sprites.json``, ``provenance.json``,
            and ``spr_*.webp`` frames.

    Returns:
        The verified :class:`BearSpriteManifest`.

    Raises:
        AnimationFileMissingError: When ``sprites.json``, ``provenance.json``,
            or any expected sprite frame is missing.
        RecordMalformedError: When the manifest, provenance, frame count, or
            set of ``spr_*.webp`` files is inconsistent.
        AssetFileChangedError: When ``sprites.json`` or the sprite frames
            digest does not match ``provenance.json``.
    """
    manifest_path = bear_dir / SPRITES_MANIFEST_NAME
    if not manifest_path.is_file():
        raise AnimationFileMissingError(str(bear_dir), f"{SPRITES_MANIFEST_NAME} is not present")
    provenance_path = bear_dir / PROVENANCE_NAME
    if not provenance_path.is_file():
        raise AnimationFileMissingError(str(bear_dir), f"{PROVENANCE_NAME} is not present")
    manifest_bytes = read_file(str(manifest_path))
    manifest = decode_bear_manifest(manifest_bytes.decode("utf-8"), str(manifest_path))
    provenance = decode_provenance_sprites(
        read_file(str(provenance_path)).decode("utf-8"), str(provenance_path)
    )
    expected = expected_sprite_files(manifest)
    if provenance["frames"] not in (len(expected),):
        raise RecordMalformedError(
            str(provenance_path),
            f"sprites.frames is {provenance['frames']}, not manifest total {len(expected)}",
        )
    actual_manifest_sha = sha256_hex(manifest_bytes)
    expected_manifest_sha = provenance["manifest_sha256"]
    if not hmac.compare_digest(actual_manifest_sha, expected_manifest_sha):
        raise AssetFileChangedError(
            str(bear_dir),
            f"{SPRITES_MANIFEST_NAME} is {actual_manifest_sha}, not {expected_manifest_sha}",
        )
    expected_set = set(expected)
    extra = sorted(
        path.name for path in bear_dir.glob("spr_*.webp") if path.name not in expected_set
    )
    if extra:
        raise RecordMalformedError(str(bear_dir), f"unexpected sprite frames: {extra}")
    actual_frames_sha = compute_frames_digest(bear_dir, expected)
    expected_frames_sha = provenance["frames_sha256"]
    if not hmac.compare_digest(actual_frames_sha, expected_frames_sha):
        raise AssetFileChangedError(
            str(bear_dir),
            f"sprite frames digest is {actual_frames_sha}, not {expected_frames_sha}",
        )
    return manifest


def _check_studio_entrypoints(tree: ast.Module, module_path: Path) -> None:
    """Require ``bear_studio.py`` to define its public CLI entry points."""
    defined = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    missing = [entry for entry in STUDIO_ENTRYPOINTS if entry not in defined]
    if missing:
        raise RecordMalformedError(str(module_path), f"missing studio entry points: {missing}")


def verify_blender_studio(studio_dir: Path) -> tuple[Path, ...]:
    """Verify the modular Blender studio files exist, parse cleanly, and define entry points.

    Args:
        studio_dir: Directory containing ``bear_{mesh,groom,poses,studio}.py``.

    Returns:
        The verified module paths, in :data:`STUDIO_MODULES` order.

    Raises:
        AnimationFileMissingError: When any required studio module is missing.
        SyntaxError: When a studio module does not parse as valid Python.
        RecordMalformedError: When ``bear_studio.py`` omits a required entry point.
    """
    verified: list[Path] = []
    for name in STUDIO_MODULES:
        module_path = studio_dir / name
        if not module_path.is_file():
            raise AnimationFileMissingError(str(studio_dir), f"{name} is not present")
        source = read_file(str(module_path)).decode("utf-8")
        tree = ast.parse(source, filename=str(module_path))
        if name in ("bear_studio.py",):
            _check_studio_entrypoints(tree, module_path)
        verified.append(module_path)
    return tuple(verified)


__all__ = [
    "CLIP_NAMES",
    "MANIFEST_FIELDS",
    "PROVENANCE_NAME",
    "PROVENANCE_SPRITE_FIELDS",
    "SPRITES_MANIFEST_NAME",
    "STUDIO_ENTRYPOINTS",
    "STUDIO_MODULES",
    "BearClipName",
    "BearProvenanceSprites",
    "BearSpriteManifest",
    "compute_frames_digest",
    "decode_bear_manifest",
    "decode_provenance_sprites",
    "encode_bear_manifest",
    "expected_sprite_files",
    "verify_bear_directory",
    "verify_blender_studio",
]

"""Stop-motion bear sprite manifest, provenance, and Blender studio verification.

The Blender Cycles studio (:file:`art/blender/bear_studio.py`) renders 362
stop-motion frames across twenty-seven clips (seventeen base clips plus ten
grab/carry clips) and writes ``sprites.json`` with rig-projected per-frame
``paw_anchors`` and authored ``grip_events``. This module decodes and encodes
that manifest strictly, verifies every shipped WebP frame and SHA-256 digest in
``app/static/bear/provenance.json``, and verifies that the modular Blender
studio sources parse cleanly and expose the studio entry points.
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
from .record import RecordMalformedError, require_digest, require_exact_keys, sha256_hex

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
    "paw_anchors",
    "grip_events",
)

#: Exact keys of ``sprites.json["grip_events"]``, in order.
GRIP_EVENT_FIELDS: Final[tuple[str, ...]] = (
    "grab_contact_frame",
    "release_frame",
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
    """The twenty-seven stop-motion clip names rendered by the bear studio."""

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
    GRAB_R = "grabR"
    GRAB_L = "grabL"
    CARRY_WALK_R = "carryWalkR"
    CARRY_WALK_L = "carryWalkL"
    CARRY_TURN_R = "carryTurnR"
    CARRY_TURN_L = "carryTurnL"
    CARRY_STOP_R = "carryStopR"
    CARRY_STOP_L = "carryStopL"
    CARRY_IDLE = "carryIdle"
    CARRY_RELEASE = "carryRelease"


#: Expected clip keys in canonical order.
CLIP_NAMES: Final[tuple[str, ...]] = tuple(clip.value for clip in BearClipName)

#: Grab and carry clips that carry projected per-frame paw anchors.
CARRY_CLIPS: Final[tuple[BearClipName, ...]] = (
    BearClipName.GRAB_R,
    BearClipName.GRAB_L,
    BearClipName.CARRY_WALK_R,
    BearClipName.CARRY_WALK_L,
    BearClipName.CARRY_TURN_R,
    BearClipName.CARRY_TURN_L,
    BearClipName.CARRY_STOP_R,
    BearClipName.CARRY_STOP_L,
    BearClipName.CARRY_IDLE,
    BearClipName.CARRY_RELEASE,
)

#: Expected keys of ``paw_anchors`` in canonical order.
CARRY_CLIP_NAMES: Final[tuple[str, ...]] = tuple(clip.value for clip in CARRY_CLIPS)


class BearGripEvents(TypedDict):
    """Authored frame indices for grabbing and releasing the balloon string."""

    grab_contact_frame: int
    release_frame: int


class BearSpriteManifest(TypedDict):
    """Decoded contents of ``app/static/bear/sprites.json``."""

    fps: int
    frame_heights_per_bear: float
    frame_aspect: float
    ground_in_frame: float
    walk_advance: tuple[float, ...]
    turn_advance: tuple[float, ...]
    stop_advance: tuple[float, ...]
    clips: dict[BearClipName, int]
    paw_anchors: dict[BearClipName, tuple[tuple[float, float], ...]]
    grip_events: BearGripEvents


class BearProvenanceSprites(TypedDict):
    """Verified ``sprites`` record extracted from ``provenance.json``."""

    file: str
    frames: int
    manifest_sha256: str
    frames_sha256: str


def _require_positive_int(value: object, field: str, source: str) -> int:
    number = require_int(value, field)
    if number <= 0:
        raise RecordMalformedError(source, f"{field} must be positive, got {number}")
    return number


def _require_index_in_range(value: object, limit: int, field: str, source: str) -> int:
    number = require_int(value, field)
    if number < 0 or number >= limit:
        raise RecordMalformedError(source, f"{field} must lie in [0, {limit}), got {number}")
    return number


def _require_finite_float(value: object, field: str, source: str) -> float:
    number = require_float(value, field)
    if not math.isfinite(number):
        raise RecordMalformedError(source, f"{field} must be finite, got {number}")
    return number


def _require_positive_float(value: object, field: str, source: str) -> float:
    number = _require_finite_float(value, field, source)
    if number <= 0.0:
        raise RecordMalformedError(source, f"{field} must be positive, got {number}")
    return number


def _require_unit_fraction(value: object, field: str, source: str) -> float:
    number = _require_finite_float(value, field, source)
    if number <= 0.0 or number >= 1.0:
        raise RecordMalformedError(source, f"{field} must lie in (0, 1), got {number}")
    return number


def _require_non_negative_float(value: object, field: str, source: str) -> float:
    number = _require_finite_float(value, field, source)
    if number < 0.0:
        raise RecordMalformedError(source, f"{field} must be non-negative, got {number}")
    return number


def encode_bear_manifest(manifest: BearSpriteManifest) -> str:
    """Encode a bear sprite manifest as formatted JSON."""
    document: dict[str, object] = {
        "fps": manifest["fps"],
        "frame_heights_per_bear": manifest["frame_heights_per_bear"],
        "frame_aspect": manifest["frame_aspect"],
        "ground_in_frame": manifest["ground_in_frame"],
        "walk_advance": list(manifest["walk_advance"]),
        "turn_advance": list(manifest["turn_advance"]),
        "stop_advance": list(manifest["stop_advance"]),
        "clips": {clip.value: manifest["clips"][clip] for clip in BearClipName},
        "paw_anchors": {
            clip.value: [[u, v] for u, v in manifest["paw_anchors"][clip]] for clip in CARRY_CLIPS
        },
        "grip_events": {
            "grab_contact_frame": manifest["grip_events"]["grab_contact_frame"],
            "release_frame": manifest["grip_events"]["release_frame"],
        },
    }
    return json.dumps(document, indent=2) + "\n"


def _decode_advance_group(
    document: Mapping[str, object],
    clips: dict[BearClipName, int],
    field: str,
    group: tuple[BearClipName, ...],
    source: str,
) -> tuple[float, ...]:
    raw = require_list(document[field], field)
    values = tuple(
        _require_non_negative_float(item, f"{field}[{index}]", source)
        for index, item in enumerate(raw)
    )
    for clip in group:
        expected = clips[clip]
        if len(values) not in (expected,):
            raise RecordMalformedError(
                source,
                f"{field} has {len(values)} entries, not {clip.value}'s {expected}",
            )
    return values


def _decode_paw_anchors(
    raw: object,
    clips: dict[BearClipName, int],
    source: str,
) -> dict[BearClipName, tuple[tuple[float, float], ...]]:
    anchors_raw = require_exact_keys(raw, CARRY_CLIP_NAMES, "paw_anchors", source)
    anchors: dict[BearClipName, tuple[tuple[float, float], ...]] = {}
    for clip in CARRY_CLIPS:
        entries = require_list(anchors_raw[clip.value], f"paw_anchors.{clip.value}")
        expected = clips[clip]
        if len(entries) not in (expected,):
            raise RecordMalformedError(
                source,
                f"paw_anchors.{clip.value} has {len(entries)} entries, not {expected}",
            )
        parsed_points: list[tuple[float, float]] = []
        for idx, pair_raw in enumerate(entries):
            pair = require_list(pair_raw, f"paw_anchors.{clip.value}[{idx}]")
            if len(pair) not in (2,):
                raise RecordMalformedError(
                    source,
                    f"paw_anchors.{clip.value}[{idx}] must have 2 coordinates, got {len(pair)}",
                )
            u = _require_unit_fraction(pair[0], f"paw_anchors.{clip.value}[{idx}][0]", source)
            v = _require_unit_fraction(pair[1], f"paw_anchors.{clip.value}[{idx}][1]", source)
            parsed_points.append((u, v))
        anchors[clip] = tuple(parsed_points)
    return anchors


def _decode_grip_events(
    raw: object,
    clips: dict[BearClipName, int],
    source: str,
) -> BearGripEvents:
    if clips[BearClipName.GRAB_R] not in (clips[BearClipName.GRAB_L],):
        raise RecordMalformedError(
            source,
            f"grabR ({clips[BearClipName.GRAB_R]}) and grabL ({clips[BearClipName.GRAB_L]}) differ",
        )
    events_raw = require_exact_keys(raw, GRIP_EVENT_FIELDS, "grip_events", source)
    return BearGripEvents(
        grab_contact_frame=_require_index_in_range(
            events_raw["grab_contact_frame"],
            clips[BearClipName.GRAB_R],
            "grip_events.grab_contact_frame",
            source,
        ),
        release_frame=_require_index_in_range(
            events_raw["release_frame"],
            clips[BearClipName.CARRY_RELEASE],
            "grip_events.release_frame",
            source,
        ),
    )


def decode_bear_manifest(text: str, source: str) -> BearSpriteManifest:
    """Decode and validate ``sprites.json``."""
    parsed: object = json.loads(text)
    document = require_mapping(parsed, source)
    if tuple(document) not in (MANIFEST_FIELDS,):
        raise RecordMalformedError(source, f"holds {list(document)}, not {list(MANIFEST_FIELDS)}")
    clips_raw = require_exact_keys(document["clips"], CLIP_NAMES, "clips", source)
    clips: dict[BearClipName, int] = {
        clip: _require_positive_int(clips_raw[clip.value], f"clips.{clip.value}", source)
        for clip in BearClipName
    }
    walk_advance = _decode_advance_group(
        document,
        clips,
        "walk_advance",
        (
            BearClipName.WALK_R,
            BearClipName.WALK_L,
            BearClipName.CARRY_WALK_R,
            BearClipName.CARRY_WALK_L,
        ),
        source,
    )
    turn_advance = _decode_advance_group(
        document,
        clips,
        "turn_advance",
        (
            BearClipName.TURN_R,
            BearClipName.TURN_L,
            BearClipName.CARRY_TURN_R,
            BearClipName.CARRY_TURN_L,
        ),
        source,
    )
    stop_advance = _decode_advance_group(
        document,
        clips,
        "stop_advance",
        (
            BearClipName.STOP_R,
            BearClipName.STOP_L,
            BearClipName.CARRY_STOP_R,
            BearClipName.CARRY_STOP_L,
        ),
        source,
    )
    paw_anchors = _decode_paw_anchors(document["paw_anchors"], clips, source)
    grip_events = _decode_grip_events(document["grip_events"], clips, source)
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
        paw_anchors=paw_anchors,
        grip_events=grip_events,
    )


def decode_provenance_sprites(text: str, source: str) -> BearProvenanceSprites:
    """Extract and validate the ``sprites`` entry from ``provenance.json``."""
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
    """Verify ``sprites.json``, ``provenance.json``, and all shipped bear WebP frames."""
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
    defined = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    missing = [entry for entry in STUDIO_ENTRYPOINTS if entry not in defined]
    if missing:
        raise RecordMalformedError(str(module_path), f"missing studio entry points: {missing}")


def verify_blender_studio(studio_dir: Path) -> tuple[Path, ...]:
    """Verify the modular Blender studio files exist, parse cleanly, and define entry points."""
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
    "CARRY_CLIPS",
    "CARRY_CLIP_NAMES",
    "CLIP_NAMES",
    "GRIP_EVENT_FIELDS",
    "MANIFEST_FIELDS",
    "PROVENANCE_NAME",
    "PROVENANCE_SPRITE_FIELDS",
    "SPRITES_MANIFEST_NAME",
    "STUDIO_ENTRYPOINTS",
    "STUDIO_MODULES",
    "BearClipName",
    "BearGripEvents",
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

"""The record of an asset made outside this pipeline, by a tool that kept no request of its own.

Some assets were painted by a hosted tool this package does not drive (Codex's
built-in image generation, board task faf7facb), so there is no Gemini request
to record or replay. Their ``asset.json`` holds this record instead of
:class:`fairy_art.record.AssetRecord`: what made it, the prompt, the pictures
it was shown, the master it returned and the plate made from it, each named by
SHA-256, with the pixel size of every picture. The two kinds are told apart by
their exact field lists, :data:`IMPORTED_FIELDS` and
:data:`fairy_art.record.RECORD_FIELDS`, which share no order.

A reference in another repository is recorded, never fetched: its digest says
which bytes were shown, for the reader who fetches them.
"""

from __future__ import annotations

import json
import re
from typing import Final, TypedDict

from mcp_shared_py.validation import require_int, require_str
from mcp_shared_py.validation_containers import require_list, require_mapping

from .record import (
    FileRef,
    RecordMalformedError,
    decode_ref,
    encode_ref,
    require_digest,
    require_keys,
)

#: The fields an imported record holds, in the order it is written.
IMPORTED_FIELDS: Final[tuple[str, ...]] = (
    "name",
    "note",
    "generator",
    "model",
    "created",
    "prompt",
    "references",
    "requested_size",
    "master",
    "plate",
    "derivation",
)

#: The keys of a size, a picture and a reference, in the order each is written.
SIZE_KEYS: Final[tuple[str, ...]] = ("width", "height")
IMAGE_KEYS: Final[tuple[str, ...]] = ("file", "sha256", "width", "height")
REFERENCE_KEYS: Final[tuple[str, ...]] = ("repository", "file", "sha256", "purpose")

#: An ISO calendar day, as ``created`` holds it.
_DAY: Final[re.Pattern[str]] = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class Size(TypedDict):
    """A picture's size in pixels.

    Attributes:
        width: Its width.
        height: Its height.
    """

    width: int
    height: int


class ImageRef(TypedDict):
    """A picture in the asset's directory, by name, content and size.

    Attributes:
        file: Its path relative to the asset's directory.
        sha256: The SHA-256 of its bytes, in lowercase hex.
        width: Its width in pixels.
        height: Its height in pixels.
    """

    file: str
    sha256: str
    width: int
    height: int


class Reference(TypedDict):
    """A picture the tool was shown.

    Attributes:
        repository: The repository holding it, or ``None`` for this one, in
            which case ``file`` is relative to the asset's directory.
        file: Its path in that repository.
        sha256: The SHA-256 of its bytes, in lowercase hex.
        purpose: What it was shown for, or ``None`` where that was not recorded.
    """

    repository: str | None
    file: str
    sha256: str
    purpose: str | None


class ImportedRecord(TypedDict):
    """One imported asset's record.

    Attributes:
        name: The asset's name, its directory's name.
        note: How it came to be, for the next reader.
        generator: The tool that painted it.
        model: The model behind that tool, or ``None`` where the tool named none.
        created: The day it was made, ``YYYY-MM-DD``.
        prompt: The prompt's text file.
        references: The pictures the tool was shown, in order.
        requested_size: The size asked for, or ``None`` where none was asked.
        master: What the tool returned, kept byte for byte.
        plate: What was delivered from the master, or ``None`` where the
            master is used as it is.
        derivation: How the plate, or the master's use, comes from the master:
            the command run from the repository's root, or what the runtime
            does with it.
    """

    name: str
    note: str
    generator: str
    model: str | None
    created: str
    prompt: FileRef
    references: tuple[Reference, ...]
    requested_size: Size | None
    master: ImageRef
    plate: ImageRef | None
    derivation: str


def image_file(image: ImageRef) -> FileRef:
    """A picture as the file reference that :func:`fairy_art.pipeline.read_checked` reads.

    Args:
        image: The picture.

    Returns:
        Its file and digest.
    """
    return FileRef(file=image["file"], sha256=image["sha256"])


def _encode_size(size: Size | None) -> dict[str, int] | None:
    """A size as JSON, ``None`` as ``null``."""
    if size is None:
        return None
    return {"width": size["width"], "height": size["height"]}


def _encode_image(image: ImageRef | None) -> dict[str, object] | None:
    """A picture as JSON, ``None`` as ``null``."""
    if image is None:
        return None
    return {**encode_ref(image_file(image)), "width": image["width"], "height": image["height"]}


def _encode_reference(reference: Reference) -> dict[str, object]:
    """A reference as JSON."""
    return {
        "repository": reference["repository"],
        "file": reference["file"],
        "sha256": reference["sha256"],
        "purpose": reference["purpose"],
    }


def encode_imported(record: ImportedRecord) -> str:
    """Write an imported record as ``asset.json`` holds it.

    Args:
        record: The record.

    Returns:
        Its JSON, two-space indented and ending in a newline, fields in
        :data:`IMPORTED_FIELDS` order.
    """
    document: dict[str, object] = {
        "name": record["name"],
        "note": record["note"],
        "generator": record["generator"],
        "model": record["model"],
        "created": record["created"],
        "prompt": encode_ref(record["prompt"]),
        "references": [_encode_reference(reference) for reference in record["references"]],
        "requested_size": _encode_size(record["requested_size"]),
        "master": _encode_image(record["master"]),
        "plate": _encode_image(record["plate"]),
        "derivation": record["derivation"],
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def _optional_str(value: object, field: str) -> str | None:
    """A string, or ``null``."""
    if value is None:
        return None
    return require_str(value, field)


def _pixels(value: object, field: str, source: str) -> int:
    """A positive pixel count."""
    count = require_int(value, field)
    if count < 1:
        raise RecordMalformedError(source, f"{field} is {count}, not a positive pixel count")
    return count


def _decode_size(value: object, field: str, source: str) -> Size | None:
    """A size, or ``null`` where none was asked."""
    if value is None:
        return None
    size = require_keys(value, SIZE_KEYS, field, source)
    return Size(
        width=_pixels(size["width"], f"{field}.width", source),
        height=_pixels(size["height"], f"{field}.height", source),
    )


def _decode_image(value: object, field: str, source: str) -> ImageRef:
    """A picture, by file, digest and size."""
    image = require_keys(value, IMAGE_KEYS, field, source)
    ref = decode_ref({"file": image["file"], "sha256": image["sha256"]}, field, source)
    return ImageRef(
        file=ref["file"],
        sha256=ref["sha256"],
        width=_pixels(image["width"], f"{field}.width", source),
        height=_pixels(image["height"], f"{field}.height", source),
    )


def _decode_reference(value: object, field: str, source: str) -> Reference:
    """A picture the tool was shown."""
    reference = require_keys(value, REFERENCE_KEYS, field, source)
    return Reference(
        repository=_optional_str(reference["repository"], f"{field}.repository"),
        file=require_str(reference["file"], f"{field}.file"),
        sha256=require_digest(reference["sha256"], f"{field}.sha256", source),
        purpose=_optional_str(reference["purpose"], f"{field}.purpose"),
    )


def holds_imported_fields(text: str, source: str) -> bool:
    """Whether a record's fields are an imported record's, in order.

    Args:
        text: The record's text.
        source: Its path, for refusals.

    Returns:
        ``True`` when its fields are exactly :data:`IMPORTED_FIELDS`.

    Raises:
        JSONTypeError: When it is not a JSON object.
    """
    parsed: object = json.loads(text)
    return tuple(require_mapping(parsed, source)) == IMPORTED_FIELDS


def decode_imported(text: str, source: str) -> ImportedRecord:
    """Read an imported record from ``asset.json``.

    Args:
        text: The file's text.
        source: Its path, for refusals.

    Returns:
        The record.

    Raises:
        RecordMalformedError: When its fields are not :data:`IMPORTED_FIELDS`,
            a nested object holds other keys, a digest is not a lowercase
            SHA-256, a pixel count is not positive, or ``created`` is not a day.
        JSONTypeError: When a field is of the wrong type.
    """
    parsed: object = json.loads(text)
    document = require_mapping(parsed, source)
    if tuple(document) != IMPORTED_FIELDS:
        raise RecordMalformedError(source, f"holds {list(document)}, not {list(IMPORTED_FIELDS)}")
    created = require_str(document["created"], "created")
    if _DAY.fullmatch(created) is None:
        raise RecordMalformedError(source, f"created {created!r} is not a YYYY-MM-DD day")
    plate = document["plate"]
    return ImportedRecord(
        name=require_str(document["name"], "name"),
        note=require_str(document["note"], "note"),
        generator=require_str(document["generator"], "generator"),
        model=_optional_str(document["model"], "model"),
        created=created,
        prompt=decode_ref(document["prompt"], "prompt", source),
        references=tuple(
            _decode_reference(raw, f"references[{index}]", source)
            for index, raw in enumerate(require_list(document["references"], "references"))
        ),
        requested_size=_decode_size(document["requested_size"], "requested_size", source),
        master=_decode_image(document["master"], "master", source),
        plate=None if plate is None else _decode_image(plate, "plate", source),
        derivation=require_str(document["derivation"], "derivation"),
    )


__all__ = [
    "IMAGE_KEYS",
    "IMPORTED_FIELDS",
    "REFERENCE_KEYS",
    "SIZE_KEYS",
    "ImageRef",
    "ImportedRecord",
    "Reference",
    "Size",
    "decode_imported",
    "encode_imported",
    "holds_imported_fields",
    "image_file",
]

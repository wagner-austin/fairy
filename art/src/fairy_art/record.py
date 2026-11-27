"""An asset's record: what was asked of Gemini, what it returned, and what was made of it.

Each asset is a directory under ``assets/`` holding ``asset.json`` and the
files it names (docs/ART_BIBLE.md, section 8): the prompt, the input images
sent with it, the master Gemini returned (kept byte for byte) and the plate
derived from it. Every file is named with its SHA-256, so a changed byte is
found rather than carried. A master not yet painted, or a plate not yet
derived, is ``null``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Final, TypedDict

from mcp_shared_py.gemini_image import AspectRatio, ImageSize
from mcp_shared_py.validation import require_member, require_str
from mcp_shared_py.validation_containers import require_list, require_mapping

#: The record's file name inside an asset's directory.
RECORD_NAME: Final[str] = "asset.json"

#: The fields a record holds, in the order it is written.
RECORD_FIELDS: Final[tuple[str, ...]] = (
    "name",
    "note",
    "model",
    "aspect_ratio",
    "image_size",
    "prompt",
    "inputs",
    "master",
    "plate",
)


class RecordMalformedError(ValueError):
    """A record that is not one this module writes. Error code ``FAIRY_RECORD_MALFORMED``."""

    code: str = "FAIRY_RECORD_MALFORMED"

    def __init__(self, source: str, reason: str) -> None:
        """Build the refusal.

        Args:
            source: Where the record was read from.
            reason: What about it rules it out.
        """
        super().__init__(f"{self.code}: {source} {reason}")


class FileRef(TypedDict):
    """A file in the asset's directory, by name and content.

    Attributes:
        file: Its path relative to the asset's directory.
        sha256: The SHA-256 of its bytes, in lowercase hex.
    """

    file: str
    sha256: str


class AssetRecord(TypedDict):
    """One asset's record.

    Attributes:
        name: The asset's name, its directory's name.
        note: How it came to be, for the next reader.
        model: The Gemini model asked.
        aspect_ratio: The aspect ratio asked.
        image_size: The size asked.
        prompt: The prompt's text file.
        inputs: The images sent with the prompt, in order.
        master: What Gemini returned, or ``None`` until it is painted.
        plate: The frame's plate made from the master, or ``None``.
    """

    name: str
    note: str
    model: str
    aspect_ratio: AspectRatio
    image_size: ImageSize
    prompt: FileRef
    inputs: tuple[FileRef, ...]
    master: FileRef | None
    plate: FileRef | None


def encode_ref(ref: FileRef) -> dict[str, str]:
    """A file reference as JSON.

    Args:
        ref: The reference.

    Returns:
        Its ``file`` and ``sha256``, in that order.
    """
    return {"file": ref["file"], "sha256": ref["sha256"]}


def _encode_optional_ref(ref: FileRef | None) -> dict[str, str] | None:
    """A file reference as JSON, ``None`` as ``null``."""
    if ref is None:
        return None
    return encode_ref(ref)


def encode_record(record: AssetRecord) -> str:
    """Write a record as ``asset.json`` holds it.

    Args:
        record: The record.

    Returns:
        Its JSON, two-space indented and ending in a newline, fields in
        :data:`RECORD_FIELDS` order.
    """
    document: dict[str, object] = {
        "name": record["name"],
        "note": record["note"],
        "model": record["model"],
        "aspect_ratio": record["aspect_ratio"].value,
        "image_size": record["image_size"].value,
        "prompt": encode_ref(record["prompt"]),
        "inputs": [encode_ref(ref) for ref in record["inputs"]],
        "master": _encode_optional_ref(record["master"]),
        "plate": _encode_optional_ref(record["plate"]),
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def require_digest(value: object, field: str, source: str) -> str:
    """A SHA-256 read from JSON.

    Args:
        value: The JSON value.
        field: Its field, for refusals.
        source: Where it was read from, for refusals.

    Returns:
        The digest.

    Raises:
        RecordMalformedError: When it is not 64 lowercase hex digits.
        JSONTypeError: When it is not a string.
    """
    digest = require_str(value, field)
    if len(digest) != 64 or digest.strip("0123456789abcdef"):
        raise RecordMalformedError(source, f"{field} {digest!r} is not a lowercase SHA-256")
    return digest


def require_keys(
    value: object, keys: tuple[str, ...], field: str, source: str
) -> Mapping[str, object]:
    """A JSON object holding exactly the keys given, in any order.

    Args:
        value: The JSON value.
        keys: The keys it must hold.
        field: Its field, for refusals.
        source: Where it was read from, for refusals.

    Returns:
        The object.

    Raises:
        RecordMalformedError: When it holds a key not given, or lacks one.
        JSONTypeError: When it is not an object.
    """
    document = require_mapping(value, field)
    if sorted(document) != sorted(keys):
        raise RecordMalformedError(
            source, f"{field} holds {sorted(document)}, not {' and '.join(keys)}"
        )
    return document


def decode_ref(value: object, field: str, source: str) -> FileRef:
    """A file reference read from JSON.

    Args:
        value: The JSON value.
        field: Its field, for refusals.
        source: Where it was read from, for refusals.

    Returns:
        The reference.

    Raises:
        RecordMalformedError: When it holds keys other than ``file`` and
            ``sha256``, or the digest is not a lowercase SHA-256.
        JSONTypeError: When a value is of the wrong type.
    """
    ref = require_keys(value, ("file", "sha256"), field, source)
    return FileRef(
        file=require_str(ref["file"], f"{field}.file"),
        sha256=require_digest(ref["sha256"], f"{field}.sha256", source),
    )


def _decode_optional_ref(value: object, field: str, source: str) -> FileRef | None:
    """A file reference, or ``null`` for one not yet made."""
    if value is None:
        return None
    return decode_ref(value, field, source)


def decode_record(text: str, source: str) -> AssetRecord:
    """Read a record from ``asset.json``.

    Args:
        text: The file's text.
        source: Its path, for refusals.

    Returns:
        The record.

    Raises:
        RecordMalformedError: When its fields are not :data:`RECORD_FIELDS`,
            a file reference is not a file and a lowercase SHA-256, or a plate
            is named with no master to make it from.
        JSONTypeError: When a field is of the wrong type.
    """
    parsed: object = json.loads(text)
    document = require_mapping(parsed, source)
    if tuple(document) != RECORD_FIELDS:
        raise RecordMalformedError(source, f"holds {list(document)}, not {list(RECORD_FIELDS)}")
    master = _decode_optional_ref(document["master"], "master", source)
    plate = _decode_optional_ref(document["plate"], "plate", source)
    if master is None and plate is not None:
        raise RecordMalformedError(source, "names a plate but no master to make it from")
    return AssetRecord(
        name=require_str(document["name"], "name"),
        note=require_str(document["note"], "note"),
        model=require_str(document["model"], "model"),
        aspect_ratio=require_member(document["aspect_ratio"], "aspect_ratio", AspectRatio),
        image_size=require_member(document["image_size"], "image_size", ImageSize),
        prompt=decode_ref(document["prompt"], "prompt", source),
        inputs=tuple(
            decode_ref(raw, f"inputs[{index}]", source)
            for index, raw in enumerate(require_list(document["inputs"], "inputs"))
        ),
        master=master,
        plate=plate,
    )


__all__ = [
    "RECORD_FIELDS",
    "RECORD_NAME",
    "AssetRecord",
    "FileRef",
    "RecordMalformedError",
    "decode_record",
    "decode_ref",
    "encode_record",
    "encode_ref",
    "require_digest",
    "require_keys",
]

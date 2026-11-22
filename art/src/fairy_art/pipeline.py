"""Paint, derive and verify an asset, from its record (docs/ART_BIBLE.md, section 8).

Three steps, each from the asset's directory:

- :func:`paint_asset` asks Gemini for the master the record describes and keeps
  it byte for byte, once; a master is never painted over.
- :func:`derive_asset` makes the frame's plate from the master.
- :func:`verify_asset` reads every file the record names, refuses any whose
  bytes changed, and re-derives the plate from the master to prove the
  committed plate is still exactly what its master makes.

Files are read and written through :mod:`mcp_shared_py.file_io`, whose write
is atomic, and hashes are compared in constant time, which also leaves no
ordering comparison for a mutant to turn.
"""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
from typing import Final

from mcp_shared_py.event_poster import HttpPostFn
from mcp_shared_py.file_io import read_file, write_file
from mcp_shared_py.gemini_image import GeminiImageRequest, ImageMime, generate_image

from .errors import (
    AssetAlreadyPaintedError,
    AssetFileChangedError,
    AssetNameMismatchError,
    AssetPlateStaleError,
    AssetUnpaintedError,
)
from .frame import derive_plate
from .record import RECORD_NAME, AssetRecord, FileRef, decode_record, encode_record

#: The plate's file name in an asset's directory.
PLATE_NAME: Final[str] = "plate.png"

#: The master's file name, by the type Gemini returned it as.
MASTER_NAMES: Final[dict[ImageMime, str]] = {
    ImageMime.JPEG: "master.jpg",
    ImageMime.PNG: "master.png",
    ImageMime.WEBP: "master.webp",
}


def sha256_hex(data: bytes) -> str:
    """The SHA-256 of ``data`` in lowercase hex."""
    return hashlib.sha256(data).hexdigest()


def load_record(asset_dir: Path) -> AssetRecord:
    """Read an asset's record and check it names its own directory.

    Args:
        asset_dir: The asset's directory.

    Returns:
        The record.

    Raises:
        AssetNameMismatchError: When the record's name is not the directory's.
        RecordMalformedError: When the record is not one this pipeline writes.
    """
    path = asset_dir / RECORD_NAME
    record = decode_record(read_file(str(path)).decode("utf-8"), str(path))
    if record["name"] not in (asset_dir.name,):
        raise AssetNameMismatchError(
            str(asset_dir), f"its record is named {record['name']!r}, not its directory's"
        )
    return record


def read_checked(asset_dir: Path, ref: FileRef) -> bytes:
    """Read a file the record names and require the bytes it names.

    Args:
        asset_dir: The asset's directory.
        ref: The file, by name and SHA-256.

    Returns:
        The file's bytes.

    Raises:
        AssetFileChangedError: When the bytes' SHA-256 is not the record's.
    """
    data = read_file(str(asset_dir / ref["file"]))
    actual = sha256_hex(data)
    if not hmac.compare_digest(actual, ref["sha256"]):
        raise AssetFileChangedError(
            str(asset_dir), f"{ref['file']} is {actual}, not the {ref['sha256']} its record names"
        )
    return data


def _write_record(asset_dir: Path, record: AssetRecord) -> None:
    """Write the record into the asset's directory."""
    write_file(str(asset_dir / RECORD_NAME), encode_record(record).encode("utf-8"))


def verify_asset(asset_dir: Path) -> AssetRecord:
    """Prove every file an asset names is unchanged and its plate is its master's.

    Args:
        asset_dir: The asset's directory.

    Returns:
        The record verified.

    Raises:
        AssetFileChangedError: When a named file's bytes changed.
        AssetPlateStaleError: When the master no longer derives to the plate.
    """
    record = load_record(asset_dir)
    read_checked(asset_dir, record["prompt"])
    for ref in record["inputs"]:
        read_checked(asset_dir, ref)
    master = record["master"]
    plate = record["plate"]
    if master is not None:
        master_bytes = read_checked(asset_dir, master)
        if plate is not None:
            read_checked(asset_dir, plate)
            derived = sha256_hex(derive_plate(master_bytes))
            if not hmac.compare_digest(derived, plate["sha256"]):
                raise AssetPlateStaleError(
                    str(asset_dir), f"its master derives to {derived}, not {plate['sha256']}"
                )
    return record


def derive_asset(asset_dir: Path) -> AssetRecord:
    """Make the asset's plate from its master and record it.

    Args:
        asset_dir: The asset's directory.

    Returns:
        The record, naming the plate.

    Raises:
        AssetUnpaintedError: When the asset has no master yet.
        AssetFileChangedError: When the master's bytes changed.
    """
    record = load_record(asset_dir)
    master = record["master"]
    if master is None:
        raise AssetUnpaintedError(str(asset_dir), "it has no master to make a plate from")
    plate = derive_plate(read_checked(asset_dir, master))
    write_file(str(asset_dir / PLATE_NAME), plate)
    derived = AssetRecord(
        name=record["name"],
        note=record["note"],
        model=record["model"],
        aspect_ratio=record["aspect_ratio"],
        image_size=record["image_size"],
        prompt=record["prompt"],
        inputs=record["inputs"],
        master=master,
        plate=FileRef(file=PLATE_NAME, sha256=sha256_hex(plate)),
    )
    _write_record(asset_dir, derived)
    return derived


def paint_asset(
    asset_dir: Path,
    *,
    api_key: str,
    models_url: str,
    http_post: HttpPostFn,
) -> AssetRecord:
    """Ask Gemini for the master the record describes, and keep it.

    Args:
        asset_dir: The asset's directory.
        api_key: The Gemini API key.
        models_url: Gemini's models root.
        http_post: The transport.

    Returns:
        The record, naming the master and no plate.

    Raises:
        AssetAlreadyPaintedError: When the asset has a master already.
        AssetFileChangedError: When the prompt or an input changed.
    """
    record = load_record(asset_dir)
    if record["master"] is not None:
        raise AssetAlreadyPaintedError(str(asset_dir), "its master is kept, never painted over")
    request = GeminiImageRequest(
        model=record["model"],
        aspect_ratio=record["aspect_ratio"],
        image_size=record["image_size"],
        prompt=read_checked(asset_dir, record["prompt"]).decode("utf-8"),
        inputs=tuple(read_checked(asset_dir, ref) for ref in record["inputs"]),
    )
    image = generate_image(request, api_key=api_key, models_url=models_url, http_post=http_post)
    name = MASTER_NAMES[image["mime"]]
    write_file(str(asset_dir / name), image["data"])
    painted = AssetRecord(
        name=record["name"],
        note=record["note"],
        model=record["model"],
        aspect_ratio=record["aspect_ratio"],
        image_size=record["image_size"],
        prompt=record["prompt"],
        inputs=record["inputs"],
        master=FileRef(file=name, sha256=sha256_hex(image["data"])),
        plate=None,
    )
    _write_record(asset_dir, painted)
    return painted


__all__ = [
    "MASTER_NAMES",
    "PLATE_NAME",
    "derive_asset",
    "load_record",
    "paint_asset",
    "read_checked",
    "sha256_hex",
    "verify_asset",
]

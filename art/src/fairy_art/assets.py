"""Verify any committed asset, whichever kind of record its ``asset.json`` holds.

An asset painted by this pipeline holds :class:`fairy_art.record.AssetRecord`
and is verified by :func:`fairy_art.pipeline.verify_asset`, which also
re-derives its plate. An asset made outside it holds
:class:`fairy_art.imported.ImportedRecord`, verified here: its prompt, every
reference in this repository, its master and its plate must be the bytes the
record names, and every picture the pixel size it names. A reference in
another repository is recorded, not fetched, so it is not read.
"""

from __future__ import annotations

import io
from pathlib import Path

from mcp_shared_py.file_io import read_file
from PIL import Image

from .errors import AssetImageSizeError, AssetNameMismatchError
from .imported import (
    ImageRef,
    ImportedRecord,
    decode_imported,
    holds_imported_fields,
    image_file,
)
from .pipeline import read_checked, verify_asset
from .record import RECORD_NAME, AssetRecord, FileRef


def _check_image(asset_dir: Path, image: ImageRef) -> None:
    """Require a picture's bytes and its pixel size to be the ones its record names."""
    data = read_checked(asset_dir, image_file(image))
    with Image.open(io.BytesIO(data)) as picture:
        size = picture.size
    if size != (image["width"], image["height"]):
        raise AssetImageSizeError(
            str(asset_dir),
            f"{image['file']} is {size[0]}x{size[1]}, "
            f"not the {image['width']}x{image['height']} its record names",
        )


def verify_imported(asset_dir: Path) -> ImportedRecord:
    """Prove every file an imported asset names is unchanged and of the size it names.

    Args:
        asset_dir: The asset's directory.

    Returns:
        The record verified.

    Raises:
        AssetNameMismatchError: When the record's name is not the directory's.
        AssetFileChangedError: When a named file's bytes changed.
        AssetImageSizeError: When the master or plate is not the size named.
        RecordMalformedError: When the record is not an imported record.
    """
    path = asset_dir / RECORD_NAME
    record = decode_imported(read_file(str(path)).decode("utf-8"), str(path))
    if record["name"] not in (asset_dir.name,):
        raise AssetNameMismatchError(
            str(asset_dir), f"its record is named {record['name']!r}, not its directory's"
        )
    read_checked(asset_dir, record["prompt"])
    for reference in record["references"]:
        if reference["repository"] is None:
            read_checked(asset_dir, FileRef(file=reference["file"], sha256=reference["sha256"]))
    _check_image(asset_dir, record["master"])
    plate = record["plate"]
    if plate is not None:
        _check_image(asset_dir, plate)
    return record


def verify_any(asset_dir: Path) -> AssetRecord | ImportedRecord:
    """Verify an asset by the kind of record it holds.

    Args:
        asset_dir: The asset's directory.

    Returns:
        The record verified.

    Raises:
        AssetError: When the asset does not hold, as :func:`verify_imported`
            or :func:`fairy_art.pipeline.verify_asset` refuses it.
        RecordMalformedError: When the record is neither kind.
    """
    path = asset_dir / RECORD_NAME
    if holds_imported_fields(read_file(str(path)).decode("utf-8"), str(path)):
        return verify_imported(asset_dir)
    return verify_asset(asset_dir)


__all__ = ["verify_any", "verify_imported"]

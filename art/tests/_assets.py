"""Asset directories made for a test, written as the pipeline would find them on disk."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

from mcp_shared_py.gemini_image import AspectRatio, ImageSize
from PIL import Image

from fairy_art.record import RECORD_NAME, AssetRecord, FileRef, encode_record


def picture(size: tuple[int, int], colour: str, image_format: str) -> bytes:
    """A one-colour picture's file bytes."""
    written = io.BytesIO()
    Image.new("RGB", size, colour).save(written, format=image_format)
    return written.getvalue()


def write_ref(asset_dir: Path, name: str, data: bytes) -> FileRef:
    """Write ``data`` into the asset's directory and name it by its SHA-256."""
    path = asset_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return FileRef(file=name, sha256=hashlib.sha256(data).hexdigest())


def make_asset(
    root: Path,
    name: str,
    *,
    master: bytes | None,
    inputs: tuple[bytes, ...] = (),
) -> Path:
    """An asset directory holding a prompt, its inputs and, given one, a master.

    Returns:
        The directory.
    """
    asset_dir = root / name
    asset_dir.mkdir(parents=True)
    record = AssetRecord(
        name=name,
        note="made by the test",
        model="gemini-3-pro-image",
        aspect_ratio=AspectRatio.LANDSCAPE_21_9,
        image_size=ImageSize.FOUR_K,
        prompt=write_ref(asset_dir, "prompt.txt", b"a soft watercolor room"),
        inputs=tuple(
            write_ref(asset_dir, f"inputs/{index}.png", data) for index, data in enumerate(inputs)
        ),
        master=None if master is None else write_ref(asset_dir, "master.jpg", master),
        plate=None,
    )
    (asset_dir / RECORD_NAME).write_text(encode_record(record), encoding="utf-8")
    return asset_dir

"""Winter clearing master, derived plates, and provenance verification.

Verifies ``app/static/winter/provenance.json``, the native 16:9 master image,
its prompt, the three derived clearing plates (bear site 3200x1440, TV
1920x1080, TV dock blur 1920x1080), and the hosted winter first-paint poster
(2400x1080). Both SHA-256 digests and actual encoded image header dimensions
are checked without external imaging dependencies.
"""

from __future__ import annotations

import hmac
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Final, TypedDict

from mcp_shared_py.file_io import read_file
from mcp_shared_py.validation import require_int, require_str

from .errors import AnimationFileMissingError, AssetFileChangedError
from .record import RecordMalformedError, require_digest, require_exact_keys, sha256_hex

#: Provenance filename carried inside ``app/static/winter/``.
WINTER_PROVENANCE_NAME: Final[str] = "provenance.json"

#: Required top-level keys of ``app/static/winter/provenance.json``.
WINTER_PROVENANCE_KEYS: Final[tuple[str, ...]] = (
    "master",
    "clearing",
    "clearingTv",
    "clearingTvBlur",
    "poster",
)

#: Exact keys required on the ``master`` provenance record.
MASTER_FIELDS: Final[tuple[str, ...]] = (
    "file",
    "width",
    "height",
    "prompt",
    "promptSha256",
    "method",
    "created",
    "sha256",
)

#: Exact keys required on each derived winter plate record.
DERIVED_FIELDS: Final[tuple[str, ...]] = (
    "file",
    "source",
    "width",
    "height",
    "method",
    "created",
    "sha256",
)

#: Expected filenames and pixel dimensions for each derived plate key.
DERIVED_SPECS: Final[tuple[tuple[str, str, int, int], ...]] = (
    ("clearing", "winter-clearing.webp", 3200, 1440),
    ("clearingTv", "winter-clearing-tv.webp", 1920, 1080),
    ("clearingTvBlur", "winter-clearing-tv-blur.webp", 1920, 1080),
    ("poster", "winter-poster.webp", 2400, 1080),
)

#: JPEG Start-of-Frame markers carrying frame height and width.
_JPEG_SOF_MARKERS: Final[frozenset[int]] = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)


class WinterMasterRecord(TypedDict):
    """Decoded ``master`` entry from winter ``provenance.json``."""

    file: str
    width: int
    height: int
    prompt: str
    prompt_sha256: str
    sha256: str


class WinterDerivedRecord(TypedDict):
    """Decoded derived plate entry from winter ``provenance.json``."""

    file: str
    source: str
    width: int
    height: int
    sha256: str


class WinterProvenance(TypedDict):
    """Decoded contents of ``app/static/winter/provenance.json``."""

    master: WinterMasterRecord
    clearing: WinterDerivedRecord
    clearing_tv: WinterDerivedRecord
    clearing_tv_blur: WinterDerivedRecord
    poster: WinterDerivedRecord


def _require_positive_int(value: object, field: str, source: str) -> int:
    number = require_int(value, field)
    if number <= 0:
        raise RecordMalformedError(source, f"{field} must be positive, got {number}")
    return number


def _webp_dimensions(data: bytes, source: str) -> tuple[int, int]:
    chunk = data[12:16]
    if chunk == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
        width = int.from_bytes(data[26:28], "little") & 0x3FFF
        height = int.from_bytes(data[28:30], "little") & 0x3FFF
        return width, height
    if chunk == b"VP8X" and len(data) >= 30:
        width = int.from_bytes(data[24:27], "little") + 1
        height = int.from_bytes(data[27:30], "little") + 1
        return width, height
    if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    raise RecordMalformedError(source, "has an unsupported or truncated WebP header")


def _jpeg_dimensions(data: bytes, source: str) -> tuple[int, int]:
    offset = 2
    size = len(data)
    while offset + 1 < size:
        if data[offset] != 0xFF:
            raise RecordMalformedError(source, "has a malformed JPEG marker stream")
        while offset < size and data[offset] == 0xFF:
            offset += 1
        if offset >= size:
            break
        marker = data[offset]
        offset += 1
        if marker in _JPEG_SOF_MARKERS:
            if offset + 7 > size:
                break
            height = int.from_bytes(data[offset + 3 : offset + 5], "big")
            width = int.from_bytes(data[offset + 5 : offset + 7], "big")
            return width, height
        if marker in (0xD9, 0xDA) or offset + 2 > size:
            break
        seg_len = int.from_bytes(data[offset : offset + 2], "big")
        if seg_len < 2:
            break
        offset += seg_len
    raise RecordMalformedError(source, "has no JPEG SOF frame header")


def read_image_dimensions(data: bytes, source: str) -> tuple[int, int]:
    """Read pixel ``(width, height)`` from JPEG or WebP header bytes."""
    if len(data) >= 16 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return _webp_dimensions(data, source)
    if len(data) >= 2 and data[:2] == b"\xff\xd8":
        return _jpeg_dimensions(data, source)
    raise RecordMalformedError(source, "is neither a JPEG nor a WebP image")


def _decode_master(raw: object, source: str) -> WinterMasterRecord:
    entry = require_exact_keys(raw, MASTER_FIELDS, "master", source)
    width = _require_positive_int(entry["width"], "master.width", source)
    height = _require_positive_int(entry["height"], "master.height", source)
    if width * 9 != height * 16:
        raise RecordMalformedError(source, f"master size {width}x{height} is not 16:9")
    require_str(entry["method"], "master.method")
    require_str(entry["created"], "master.created")
    return WinterMasterRecord(
        file=require_str(entry["file"], "master.file"),
        width=width,
        height=height,
        prompt=require_str(entry["prompt"], "master.prompt"),
        prompt_sha256=require_digest(entry["promptSha256"], "master.promptSha256", source),
        sha256=require_digest(entry["sha256"], "master.sha256", source),
    )


def _decode_derived(
    root: Mapping[str, object],
    key: str,
    expected_file: str,
    expected_width: int,
    expected_height: int,
    source: str,
) -> WinterDerivedRecord:
    entry = require_exact_keys(root[key], DERIVED_FIELDS, key, source)
    filename = require_str(entry["file"], f"{key}.file")
    if filename != expected_file:
        raise RecordMalformedError(source, f"{key}.file is {filename!r}, not {expected_file!r}")
    width = _require_positive_int(entry["width"], f"{key}.width", source)
    height = _require_positive_int(entry["height"], f"{key}.height", source)
    if (width, height) != (expected_width, expected_height):
        raise RecordMalformedError(
            source,
            f"{key} size is {width}x{height}, not {expected_width}x{expected_height}",
        )
    require_str(entry["method"], f"{key}.method")
    require_str(entry["created"], f"{key}.created")
    return WinterDerivedRecord(
        file=filename,
        source=require_str(entry["source"], f"{key}.source"),
        width=width,
        height=height,
        sha256=require_digest(entry["sha256"], f"{key}.sha256", source),
    )


def decode_winter_provenance(text: str, source: str) -> WinterProvenance:
    """Decode and strictly validate ``app/static/winter/provenance.json``."""
    parsed: object = json.loads(text)
    root = require_exact_keys(parsed, WINTER_PROVENANCE_KEYS, "provenance", source)
    master = _decode_master(root["master"], source)
    derived = {
        key: _decode_derived(root, key, filename, width, height, source)
        for key, filename, width, height in DERIVED_SPECS
    }
    return WinterProvenance(
        master=master,
        clearing=derived["clearing"],
        clearing_tv=derived["clearingTv"],
        clearing_tv_blur=derived["clearingTvBlur"],
        poster=derived["poster"],
    )


def _verify_file_digest(
    winter_dir: Path,
    filename: str,
    expected_sha: str,
) -> bytes:
    path = winter_dir / filename
    if not path.is_file():
        raise AnimationFileMissingError(str(winter_dir), f"{filename} is not present")
    data = read_file(str(path))
    actual_sha = sha256_hex(data)
    if not hmac.compare_digest(actual_sha, expected_sha):
        raise AssetFileChangedError(
            str(winter_dir),
            f"{filename} is {actual_sha}, not {expected_sha}",
        )
    return data


def _verify_image_asset(
    winter_dir: Path,
    filename: str,
    expected_sha: str,
    expected_width: int,
    expected_height: int,
) -> None:
    data = _verify_file_digest(winter_dir, filename, expected_sha)
    actual_width, actual_height = read_image_dimensions(data, str(winter_dir / filename))
    if (actual_width, actual_height) != (expected_width, expected_height):
        raise RecordMalformedError(
            str(winter_dir / filename),
            f"dimensions are {actual_width}x{actual_height}, not "
            f"{expected_width}x{expected_height}",
        )


def verify_winter_directory(winter_dir: Path) -> WinterProvenance:
    """Verify winter provenance, prompt, master, derived plates, and directory cleanliness."""
    provenance_path = winter_dir / WINTER_PROVENANCE_NAME
    if not provenance_path.is_file():
        raise AnimationFileMissingError(str(winter_dir), f"{WINTER_PROVENANCE_NAME} is not present")
    provenance = decode_winter_provenance(
        read_file(str(provenance_path)).decode("utf-8"), str(provenance_path)
    )
    master = provenance["master"]
    _verify_file_digest(winter_dir, master["prompt"], master["prompt_sha256"])
    _verify_image_asset(
        winter_dir, master["file"], master["sha256"], master["width"], master["height"]
    )
    derived_records: tuple[WinterDerivedRecord, ...] = (
        provenance["clearing"],
        provenance["clearing_tv"],
        provenance["clearing_tv_blur"],
        provenance["poster"],
    )
    for record in derived_records:
        _verify_image_asset(
            winter_dir, record["file"], record["sha256"], record["width"], record["height"]
        )
    expected_files = {
        WINTER_PROVENANCE_NAME,
        master["file"],
        master["prompt"],
        *(record["file"] for record in derived_records),
    }
    extra = sorted(path.name for path in winter_dir.iterdir() if path.name not in expected_files)
    if extra:
        raise RecordMalformedError(str(winter_dir), f"unexpected winter files: {extra}")
    return provenance


__all__ = [
    "DERIVED_FIELDS",
    "DERIVED_SPECS",
    "MASTER_FIELDS",
    "WINTER_PROVENANCE_KEYS",
    "WINTER_PROVENANCE_NAME",
    "WinterDerivedRecord",
    "WinterMasterRecord",
    "WinterProvenance",
    "decode_winter_provenance",
    "read_image_dimensions",
    "verify_winter_directory",
]

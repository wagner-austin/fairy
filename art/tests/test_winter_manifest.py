"""Winter clearing provenance, image header dimension, and directory verification tests."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from fairy_art.errors import AnimationFileMissingError, AssetFileChangedError
from fairy_art.record import RecordMalformedError, sha256_hex
from fairy_art.winter_manifest import (
    DERIVED_SPECS,
    WINTER_PROVENANCE_NAME,
    decode_winter_provenance,
    read_image_dimensions,
    verify_winter_directory,
)

ART = Path(__file__).resolve().parents[1]
REAL_WINTER = ART.parent / "app" / "static" / "winter"


def _make_vp8(width: int, height: int) -> bytes:
    header = bytearray(30)
    header[0:4] = b"RIFF"
    header[8:12] = b"WEBP"
    header[12:16] = b"VP8 "
    header[23:26] = b"\x9d\x01\x2a"
    header[26:28] = width.to_bytes(2, "little")
    header[28:30] = height.to_bytes(2, "little")
    return bytes(header)


def _make_vp8x(width: int, height: int) -> bytes:
    header = bytearray(30)
    header[0:4] = b"RIFF"
    header[8:12] = b"WEBP"
    header[12:16] = b"VP8X"
    header[24:27] = (width - 1).to_bytes(3, "little")
    header[27:30] = (height - 1).to_bytes(3, "little")
    return bytes(header)


def _make_vp8l(width: int, height: int) -> bytes:
    header = bytearray(25)
    header[0:4] = b"RIFF"
    header[8:12] = b"WEBP"
    header[12:16] = b"VP8L"
    header[20] = 0x2F
    bits = (width - 1) | ((height - 1) << 14)
    header[21:25] = bits.to_bytes(4, "little")
    return bytes(header)


def _make_jpeg(width: int, height: int, *, marker: int = 0xC0) -> bytes:
    app0 = b"\xff\xe0" + (4).to_bytes(2, "big") + b"\x00\x00"
    sof = (
        bytes([0xFF, 0xFF, marker])
        + (11).to_bytes(2, "big")
        + bytes([8])
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
        + b"\x03\x01\x11\x00"
    )
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def _build_fixture_dir(target: Path) -> dict[str, dict[str, object]]:
    target.mkdir(parents=True, exist_ok=True)
    prompt_bytes = b"winter prompt\n"
    master_bytes = _make_jpeg(1344, 756)
    (target / "winter-clearing-prompt.txt").write_bytes(prompt_bytes)
    (target / "winter-clearing-master.jpg").write_bytes(master_bytes)
    doc: dict[str, dict[str, object]] = {
        "master": {
            "file": "winter-clearing-master.jpg",
            "width": 1344,
            "height": 756,
            "prompt": "winter-clearing-prompt.txt",
            "promptSha256": sha256_hex(prompt_bytes),
            "method": "native 1344x756",
            "created": "2026-12-19",
            "sha256": sha256_hex(master_bytes),
        }
    }
    for key, filename, width, height in DERIVED_SPECS:
        img = _make_vp8x(width, height) if key == "poster" else _make_vp8(width, height)
        (target / filename).write_bytes(img)
        doc[key] = {
            "file": filename,
            "source": "winter-clearing-master.jpg",
            "width": width,
            "height": height,
            "method": "derived",
            "created": "2026-12-19",
            "sha256": sha256_hex(img),
        }
    (target / WINTER_PROVENANCE_NAME).write_text(json.dumps(doc), encoding="utf-8")
    return doc


def _copy_doc(doc: dict[str, dict[str, object]]) -> dict[str, dict[str, object]]:
    return {section: dict(fields) for section, fields in doc.items()}


def test_real_shipped_winter_directory_verifies() -> None:
    """The committed app/static/winter directory passes SHA-256 and header dimension checks."""
    prov = verify_winter_directory(REAL_WINTER)
    assert (prov["master"]["width"], prov["master"]["height"]) == (1344, 756)
    assert (prov["clearing"]["width"], prov["clearing"]["height"]) == (3200, 1440)
    assert (prov["clearing_tv"]["width"], prov["clearing_tv"]["height"]) == (1920, 1080)
    assert (prov["clearing_tv_blur"]["width"], prov["clearing_tv_blur"]["height"]) == (1920, 1080)
    assert (prov["poster"]["width"], prov["poster"]["height"]) == (2400, 1080)


def test_read_image_dimensions_parses_webp_and_jpeg_variants() -> None:
    """Header parser handles VP8, VP8X, VP8L, and JPEG SOF0/SOF2 frames."""
    assert read_image_dimensions(_make_vp8(3200, 1440), "a.webp") == (3200, 1440)
    assert read_image_dimensions(_make_vp8x(2400, 1080), "b.webp") == (2400, 1080)
    assert read_image_dimensions(_make_vp8l(1920, 1080), "c.webp") == (1920, 1080)
    assert read_image_dimensions(_make_jpeg(1344, 756, marker=0xC2), "d.jpg") == (1344, 756)


@pytest.mark.parametrize(
    ("payload", "match"),
    [
        (b"", "neither a JPEG nor a WebP"),
        (b"RIFF\x00\x00\x00\x00AVI     ", "neither a JPEG nor a WebP"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "unsupported or truncated WebP"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8X" + b"\x00" * 4, "unsupported or truncated WebP"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8L" + b"\x00" * 10, "unsupported or truncated WebP"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8Z" + b"\x00" * 20, "unsupported or truncated WebP"),
        (b"\xff\xd8\x00\x00", "malformed JPEG marker stream"),
        (b"\xff\xd8\xff\xff", "no JPEG SOF frame header"),
        (b"\xff\xd8\xff\xc0\x00\x04", "no JPEG SOF frame header"),
        (b"\xff\xd8\xff\xd9", "no JPEG SOF frame header"),
        (b"\xff\xd8\xff\xda\x00\x04\x00\x00", "no JPEG SOF frame header"),
        (b"\xff\xd8\xff\xe0\x00", "no JPEG SOF frame header"),
        (b"\xff\xd8\xff\xe0\x00\x01\x00", "no JPEG SOF frame header"),
        (b"\xff\xd8\xff\xe0\x00\x02", "no JPEG SOF frame header"),
    ],
)
def test_read_image_dimensions_rejects_malformed_headers(payload: bytes, match: str) -> None:
    """Truncated or non-JPEG/WebP payloads fail with RecordMalformedError."""
    with pytest.raises(RecordMalformedError, match=match):
        read_image_dimensions(payload, "broken.img")


def test_decode_winter_provenance_rejects_invalid_records(tmp_path: Path) -> None:
    """Schema, positive-size, aspect-ratio, filename, and expected-dimension errors fail loud."""
    base = _build_fixture_dir(tmp_path / "base")

    bad_aspect = _copy_doc(base)
    bad_aspect["master"]["width"] = 1000
    with pytest.raises(RecordMalformedError, match="not 16:9"):
        decode_winter_provenance(json.dumps(bad_aspect), "provenance.json")

    bad_zero = _copy_doc(base)
    bad_zero["master"]["width"] = 0
    with pytest.raises(RecordMalformedError, match="must be positive"):
        decode_winter_provenance(json.dumps(bad_zero), "provenance.json")

    bad_file = _copy_doc(base)
    bad_file["clearing"]["file"] = "wrong.webp"
    with pytest.raises(RecordMalformedError, match=r"clearing\.file is 'wrong\.webp'"):
        decode_winter_provenance(json.dumps(bad_file), "provenance.json")

    bad_size = _copy_doc(base)
    bad_size["clearing"]["width"] = 1600
    with pytest.raises(RecordMalformedError, match="clearing size is 1600x1440, not 3200x1440"):
        decode_winter_provenance(json.dumps(bad_size), "provenance.json")


def test_verify_winter_directory_catches_missing_tampered_resized_and_extra_files(
    tmp_path: Path,
) -> None:
    """Missing provenance/asset, byte tamper, header size mismatch, and stray files fail loud."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    with pytest.raises(AnimationFileMissingError, match=r"provenance\.json is not present"):
        verify_winter_directory(empty_dir)

    good = tmp_path / "good"
    _build_fixture_dir(good)
    assert verify_winter_directory(good)["master"]["width"] == 1344

    missing = tmp_path / "missing"
    shutil.copytree(good, missing)
    (missing / "winter-clearing.webp").unlink()
    with pytest.raises(AnimationFileMissingError, match=r"winter-clearing\.webp is not present"):
        verify_winter_directory(missing)

    tampered = tmp_path / "tampered"
    shutil.copytree(good, tampered)
    (tampered / "winter-clearing-tv.webp").write_bytes(_make_vp8(1920, 1080) + b"x")
    with pytest.raises(AssetFileChangedError, match=r"winter-clearing-tv\.webp is"):
        verify_winter_directory(tampered)

    wrong_dim = tmp_path / "wrong-dim"
    doc = _build_fixture_dir(wrong_dim)
    bad_plate = _make_vp8(1600, 720)
    (wrong_dim / "winter-clearing.webp").write_bytes(bad_plate)
    clearing_doc = doc["clearing"]
    assert isinstance(clearing_doc, dict)
    clearing_doc["sha256"] = sha256_hex(bad_plate)
    (wrong_dim / WINTER_PROVENANCE_NAME).write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(RecordMalformedError, match="dimensions are 1600x720, not 3200x1440"):
        verify_winter_directory(wrong_dim)

    extra = tmp_path / "extra"
    shutil.copytree(good, extra)
    (extra / "stray.txt").write_text("oops", encoding="utf-8")
    with pytest.raises(RecordMalformedError, match=r"unexpected winter files: \['stray.txt'\]"):
        verify_winter_directory(extra)

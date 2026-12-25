"""Tests for ``lamp_exr`` (OpenEXR 2.0 multipart ZIP reader and A1/A2 evaluators)."""

from __future__ import annotations

import zlib
from pathlib import Path

import lamp_exr
import numpy as np
import pytest
from cat_motion import scale_crop
from numpy.typing import NDArray


def _compress_exr_zip(raw: bytes) -> bytes:
    """Apply OpenEXR byte-interleave, horizontal predictor, and zlib compression."""
    src = np.frombuffer(raw, dtype=np.uint8)
    reordered = np.concatenate([src[0::2], src[1::2]])
    pred = reordered.copy()
    if len(pred) > 1:
        diff = reordered[1:].astype(np.int32) - reordered[:-1].astype(np.int32) + 128
        pred[1:] = (diff & 0xFF).astype(np.uint8)
    return zlib.compress(pred.tobytes())


def _encode_exr_part_header(
    ordered: list[tuple[str, NDArray[np.float32]]],
    w: int,
    h: int,
    compression: int,
    pixel_type: int,
    nchunks: int,
) -> bytes:
    """Encode one OpenEXR 2.0 part header."""
    out = bytearray()
    chlist = bytearray()
    for cname, _ in ordered:
        chlist.extend(cname.encode("ascii") + b"\x00")
        chlist.extend(pixel_type.to_bytes(4, "little") + b"\x00\x00\x00\x00")
        chlist.extend((1).to_bytes(4, "little") + (1).to_bytes(4, "little"))
    chlist.append(0)
    out.extend(b"channels\x00chlist\x00" + len(chlist).to_bytes(4, "little") + chlist)
    comp_attr = b"compression\x00compression\x00" + (1).to_bytes(4, "little")
    out.extend(comp_attr + bytes([compression]))
    dw = (
        (0).to_bytes(4, "little", signed=True)
        + (0).to_bytes(4, "little", signed=True)
        + (w - 1).to_bytes(4, "little", signed=True)
        + (h - 1).to_bytes(4, "little", signed=True)
    )
    out.extend(b"dataWindow\x00box2i\x00" + (16).to_bytes(4, "little") + dw)
    cc_attr = b"chunkCount\x00int\x00" + (4).to_bytes(4, "little")
    out.extend(cc_attr + nchunks.to_bytes(4, "little"))
    out.append(0)
    return bytes(out)


def _encode_exr_chunk(
    ordered: list[tuple[str, NDArray[np.float32]]],
    y0: int,
    nlines: int,
    compression: int,
    dtype: str,
) -> bytes:
    """Encode one OpenEXR 2.0 scanline chunk payload."""
    raw_chunk = bytearray()
    for r in range(nlines):
        for _cname, arr in ordered:
            raw_chunk.extend(arr[y0 + r].astype(dtype).tobytes())
    raw_bytes = bytes(raw_chunk)
    if compression == 0:
        return raw_bytes
    z = _compress_exr_zip(raw_bytes)
    return z if len(z) < len(raw_bytes) else raw_bytes


def _write_synthetic_exr(
    path: Path,
    parts: list[dict[str, NDArray[np.float32]]],
    *,
    compression: int = 3,
    pixel_type: int = 1,
    multipart: bool = True,
) -> None:
    """Write a valid single-part or multipart OpenEXR 2.0 scanline file for testing."""
    out = bytearray(b"\x76\x2f\x31\x01")
    out.extend((0x00001402 if multipart else 2).to_bytes(4, "little"))

    part_meta: list[tuple[list[tuple[str, NDArray[np.float32]]], int, int, int, int]] = []
    for part in parts:
        ordered = sorted(part.items())
        first_arr = ordered[0][1]
        h, w = int(first_arr.shape[0]), int(first_arr.shape[1])
        lpb = 16 if compression == 3 else 1
        nchunks = (h + lpb - 1) // lpb
        part_meta.append((ordered, w, h, lpb, nchunks))
        out.extend(_encode_exr_part_header(ordered, w, h, compression, pixel_type, nchunks))
    if multipart:
        out.append(0)

    offset_table_pos = len(out)
    total_chunks = sum(meta[4] for meta in part_meta)
    out.extend(b"\x00" * (8 * total_chunks))

    offsets: list[int] = []
    dtype = "<f2" if pixel_type == 1 else "<f4"
    for p_idx, (ordered, _w, h, lpb, _nchunks) in enumerate(part_meta):
        for y0 in range(0, h, lpb):
            offsets.append(len(out))
            payload = _encode_exr_chunk(ordered, y0, min(lpb, h - y0), compression, dtype)
            if multipart:
                out.extend(p_idx.to_bytes(4, "little"))
            out.extend(y0.to_bytes(4, "little", signed=True))
            out.extend(len(payload).to_bytes(4, "little"))
            out.extend(payload)

    for idx, off in enumerate(offsets):
        pos = offset_table_pos + 8 * idx
        out[pos : pos + 8] = off.to_bytes(8, "little")
    path.write_bytes(bytes(out))


def test_read_lamp_groups_multipart_zip_and_conservation_guard(tmp_path: Path) -> None:
    """Multipart ZIP 16-bit EXR decodes exact passes and refuses ungrouped light."""
    h, w = 20, 24
    sun = np.full((h, w, 3), [0.4, 0.2, 0.1], dtype=np.float32)
    sky = np.full((h, w, 3), [0.1, 0.3, 0.5], dtype=np.float32)
    lamp = np.full((h, w, 3), [0.25, 0.15, 0.05], dtype=np.float32)
    combined = sun + sky + lamp

    parts = [
        {
            "ViewLayer.Combined.R": combined[:, :, 0],
            "ViewLayer.Combined.G": combined[:, :, 1],
            "ViewLayer.Combined.B": combined[:, :, 2],
            "ViewLayer.Combined.A": np.ones((h, w), dtype=np.float32),
        },
        {
            "ViewLayer.Combined_sun.R": sun[:, :, 0],
            "ViewLayer.Combined_sun.G": sun[:, :, 1],
            "ViewLayer.Combined_sun.B": sun[:, :, 2],
        },
        {
            "ViewLayer.Combined_sky.R": sky[:, :, 0],
            "ViewLayer.Combined_sky.G": sky[:, :, 1],
            "ViewLayer.Combined_sky.B": sky[:, :, 2],
        },
        {
            "ViewLayer.Combined_lamp.R": lamp[:, :, 0],
            "ViewLayer.Combined_lamp.G": lamp[:, :, 1],
            "ViewLayer.Combined_lamp.B": lamp[:, :, 2],
        },
    ]
    exr_path = tmp_path / "groups.exr"
    _write_synthetic_exr(exr_path, parts, compression=3, pixel_type=1, multipart=True)

    loaded = lamp_exr.read_lamp_groups(exr_path)
    assert (loaded.width, loaded.height) == (w, h)
    assert np.allclose(loaded.sun, sun, atol=1e-3)
    assert np.allclose(loaded.sky, sky, atol=1e-3)
    assert np.allclose(loaded.lamp, lamp, atol=1e-3)
    assert loaded.conservation_max_rel < 0.005

    # Single-part uncompressed float32 EXR also decodes cleanly.
    merged: dict[str, NDArray[np.float32]] = {}
    for p in parts:
        merged.update(p)
    flat_exr = tmp_path / "single.exr"
    _write_synthetic_exr(flat_exr, [merged], compression=0, pixel_type=2, multipart=False)
    loaded_flat = lamp_exr.read_lamp_groups(flat_exr)
    assert loaded_flat.conservation_max_abs < 1e-6

    # Broken-invariant check: ungrouped residual light in Combined fails conservation guard.
    leaked = dict(merged)
    leaked["ViewLayer.Combined.R"] = combined[:, :, 0] + 0.25
    leaked_exr = tmp_path / "leaked.exr"
    _write_synthetic_exr(leaked_exr, [leaked], compression=2, pixel_type=1, multipart=False)
    with pytest.raises(RuntimeError, match="light-group sum disagrees with Combined"):
        lamp_exr.read_lamp_groups(leaked_exr)


def test_evaluate_a1_lamp_reach_and_a2_checks() -> None:
    """A1 decides once vs twice at 2/255 over Parker's box; A2 computes checks A, B, and C."""
    h, w = 540, 960
    base = np.full((h, w, 3), 100, dtype=np.uint8)
    lamp_on_once = base.copy()
    # Bright lamp on left half (Check C >= 20), subtle 1/255 change on Parker's box (< 2).
    lamp_on_once[40:120, 40:120] = 160
    pl, pt, _pr, _pb = scale_crop(lamp_exr.PARKER_BOX_3840, w, h)
    lamp_on_once[pt : pt + 20, pl : pl + 20] = 101

    res_once = lamp_exr.evaluate_parker_lamp_reach(lamp_on_once, base)
    a1_once = res_once["a1"]
    check_c = res_once["check_c"]
    assert isinstance(a1_once, dict)
    assert isinstance(check_c, dict)
    assert a1_once["parker_needed_twice"] is False
    assert a1_once["parker_max_patch_diff"] == pytest.approx(1.0)
    assert check_c["lamp_half_max_patch_diff"] == pytest.approx(60.0)

    # Raising one 20x20 patch inside Parker's box by 2/255 flips the decision to twice.
    lamp_on_twice = lamp_on_once.copy()
    lamp_on_twice[pt : pt + 20, pl : pl + 20] = 102
    res_twice = lamp_exr.evaluate_parker_lamp_reach(lamp_on_twice, base)
    a1_twice = res_twice["a1"]
    assert isinstance(a1_twice, dict)
    assert a1_twice["parker_needed_twice"] is True
    assert a1_twice["parker_max_patch_diff"] == pytest.approx(2.0)

    # Check A (vs native PNG) and Check B (16x16 patches + channel bias vs approved).
    native = lamp_on_once.copy()
    native[0, 0, 0] = 101
    check_a = lamp_exr.evaluate_lamp_on_vs_native(lamp_on_once, native)
    assert check_a["max"] == pytest.approx(1.0)
    assert check_a["mae"] < 0.01

    approved = base.copy()
    approved[40:120, 40:120] = 160
    approved[pt : pt + 20, pl : pl + 20] = 101
    shifted = np.clip(approved.astype(np.int16) + np.array([1, 0, -1]), 0, 255).astype(np.uint8)
    check_b = lamp_exr.evaluate_lamp_on_vs_approved(shifted, approved)
    assert check_b["patch_size"] == 16
    assert check_b["channel_bias"] == [1.0, 0.0, -1.0]
    assert check_b["patch_max"] == pytest.approx(1.0)

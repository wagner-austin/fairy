"""Pure-numpy OpenEXR 2.0 multipart light-group reader and A1/A2 lamp evaluators.

Reads single-part and multipart OpenEXR 2.0 files written by Blender 5.0.1
(``NONE``, ``ZIPS``, and ``ZIP`` compressions; ``HALF`` and ``FLOAT`` channels)
without external OpenEXR bindings or ``bpy``, and implements the pre-committed
A1 (20x20 Parker lamp-reach) and A2 (Checks A, B, C) measurements.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
from cat_motion import BASE_HEIGHT, BASE_WIDTH, CLIP_BOXES, scale_crop
from numpy.typing import NDArray

FloatImage = NDArray[np.float32]
Uint8Image = NDArray[np.uint8]

_EXR_MAGIC: Final[bytes] = b"\x76\x2f\x31\x01"
_EXR_MULTIPART_BIT: Final[int] = 0x1000
_EXR_CHLIST_ENTRY_BYTES: Final[int] = 16
_EXR_COMP_NONE: Final[int] = 0
_EXR_COMP_ZIPS: Final[int] = 2
_EXR_COMP_ZIP: Final[int] = 3
_EXR_TYPE_HALF: Final[int] = 1
_EXR_TYPE_FLOAT: Final[int] = 2

#: Union of all five Parker clip boxes at 3840x2160 (tail left .. look-right, head .. paws/tail).
PARKER_BOX_3840: Final[tuple[int, int, int, int]] = (2320, 880, 3420, 1480)
#: Maximum allowed relative error between ``Combined`` and ``sun + sky + lamp`` in linear space.
MAX_LINEAR_CONSERVATION_REL: Final[float] = 0.005


@dataclass(frozen=True)
class _ExrPart:
    channels: tuple[tuple[str, int], ...]
    data_window: tuple[int, int, int, int]
    compression: int
    chunk_count: int | None


@dataclass(frozen=True)
class LampGroupArrays:
    """Decoded linear RGB ``(H, W, 3)`` float32 arrays for Combined and the three light groups."""

    width: int
    height: int
    combined: FloatImage
    sun: FloatImage
    sky: FloatImage
    lamp: FloatImage
    conservation_mean_abs: float
    conservation_max_abs: float
    conservation_max_rel: float


def _read_cstr(data: bytes, pos: int, path: Path) -> tuple[bytes, int]:
    end = data.find(b"\x00", pos)
    if end < 0:
        raise RuntimeError(f"{path}: truncated OpenEXR string at {pos}")
    return data[pos:end], end + 1


def _parse_chlist(val: bytes, path: Path) -> tuple[tuple[str, int], ...]:
    pos = 0
    channels: list[tuple[str, int]] = []
    while pos < len(val):
        raw_name, pos = _read_cstr(val, pos, path)
        if not raw_name:
            break
        if pos + _EXR_CHLIST_ENTRY_BYTES > len(val):
            raise RuntimeError(f"{path}: truncated chlist entry")
        pixel_type = int.from_bytes(val[pos : pos + 4], "little")
        if pixel_type not in (_EXR_TYPE_HALF, _EXR_TYPE_FLOAT):
            raise RuntimeError(f"{path}: unsupported EXR pixel type {pixel_type}")
        channels.append((raw_name.decode("ascii"), pixel_type))
        pos += _EXR_CHLIST_ENTRY_BYTES
    if not channels:
        raise RuntimeError(f"{path}: empty chlist")
    return tuple(channels)


def _parse_part_header(data: bytes, pos: int, path: Path) -> tuple[_ExrPart, int]:
    attrs: dict[bytes, bytes] = {}
    while pos < len(data):
        name, pos = _read_cstr(data, pos, path)
        if not name:
            break
        _atype, pos = _read_cstr(data, pos, path)
        size = int.from_bytes(data[pos : pos + 4], "little")
        pos += 4
        attrs[name] = data[pos : pos + size]
        pos += size
    for req in (b"channels", b"dataWindow", b"compression"):
        if req not in attrs:
            raise RuntimeError(f"{path}: EXR header missing {req.decode('ascii')!r}")
    channels = _parse_chlist(attrs[b"channels"], path)
    dw = attrs[b"dataWindow"]
    if len(dw) != 16:
        raise RuntimeError(f"{path}: invalid dataWindow length {len(dw)}")
    x0 = int.from_bytes(dw[0:4], "little", signed=True)
    y0 = int.from_bytes(dw[4:8], "little", signed=True)
    x1 = int.from_bytes(dw[8:12], "little", signed=True)
    y1 = int.from_bytes(dw[12:16], "little", signed=True)
    comp = attrs[b"compression"][0]
    if comp not in (_EXR_COMP_NONE, _EXR_COMP_ZIPS, _EXR_COMP_ZIP):
        raise RuntimeError(f"{path}: unsupported EXR compression {comp}")
    cc_val = attrs.get(b"chunkCount")
    chunk_count = int.from_bytes(cc_val, "little") if cc_val is not None else None
    return _ExrPart(channels, (x0, y0, x1, y1), comp, chunk_count), pos


def _uncompress_zip_block(payload: bytes) -> bytes:
    raw_u8 = np.frombuffer(zlib.decompress(payload), dtype=np.uint8)
    shifted = raw_u8.astype(np.int32)
    shifted[1:] -= 128
    reconstructed = (np.cumsum(shifted) & 0xFF).astype(np.uint8)
    half = (len(reconstructed) + 1) // 2
    out = np.empty_like(reconstructed)
    out[0::2] = reconstructed[:half]
    out[1::2] = reconstructed[half:]
    return out.tobytes()


def _decode_part_chunks(
    data: bytes,
    part_idx: int,
    part: _ExrPart,
    offsets: list[int],
    *,
    multipart: bool,
    exr_path: Path,
) -> dict[str, FloatImage]:
    x0, y0, x1, y1 = part.data_window
    pw, ph = x1 - x0 + 1, y1 - y0 + 1
    lines_per_block = 16 if part.compression == _EXR_COMP_ZIP else 1
    part_out: dict[str, FloatImage] = {
        cname: np.empty((ph, pw), dtype=np.float32) for cname, _ in part.channels
    }
    bytes_per_line = sum(2 if pt == _EXR_TYPE_HALF else 4 for _, pt in part.channels) * pw
    for off in offsets:
        cur = off
        if multipart:
            pnum = int.from_bytes(data[cur : cur + 4], "little")
            if pnum != part_idx:
                raise RuntimeError(f"{exr_path}: chunk part {pnum} != {part_idx}")
            cur += 4
        cy = int.from_bytes(data[cur : cur + 4], "little", signed=True)
        psz = int.from_bytes(data[cur + 4 : cur + 8], "little")
        cur += 8
        row0 = cy - y0
        nlines = min(lines_per_block, ph - row0)
        raw_size = nlines * bytes_per_line
        payload = data[cur : cur + psz]
        raw = (
            payload
            if part.compression == _EXR_COMP_NONE or psz == raw_size
            else _uncompress_zip_block(payload)
        )
        rcur = 0
        for r in range(nlines):
            for cname, ptype in part.channels:
                bpp = 2 if ptype == _EXR_TYPE_HALF else 4
                nb = pw * bpp
                dtype = "<f2" if ptype == _EXR_TYPE_HALF else "<f4"
                part_out[cname][row0 + r] = np.frombuffer(
                    raw[rcur : rcur + nb], dtype=dtype
                ).astype(np.float32)
                rcur += nb
    return part_out


def read_exr_channels(exr_path: Path) -> tuple[int, int, dict[str, FloatImage]]:
    """Decode every channel in a single-part or multipart OpenEXR 2.0 scanline file."""
    data = exr_path.read_bytes()
    if len(data) < 8 or data[:4] != _EXR_MAGIC:
        raise RuntimeError(f"{exr_path}: invalid OpenEXR magic")
    version_flags = int.from_bytes(data[4:8], "little")
    multipart = bool(version_flags & _EXR_MULTIPART_BIT)
    pos = 8
    parts: list[_ExrPart] = []
    while True:
        part, pos = _parse_part_header(data, pos, exr_path)
        parts.append(part)
        if not multipart:
            break
        if pos >= len(data):
            raise RuntimeError(f"{exr_path}: unterminated multipart header")
        if data[pos] == 0:
            pos += 1
            break

    decoded: dict[str, FloatImage] = {}
    width = 0
    height = 0
    for part_idx, part in enumerate(parts):
        x0, y0, x1, y1 = part.data_window
        pw, ph = x1 - x0 + 1, y1 - y0 + 1
        if part_idx == 0:
            width, height = pw, ph
        elif (pw, ph) != (width, height):
            raise RuntimeError(f"{exr_path}: part {part_idx} size {pw}x{ph} != {width}x{height}")
        lines_per_block = 16 if part.compression == _EXR_COMP_ZIP else 1
        num_chunks = (
            part.chunk_count
            if part.chunk_count is not None
            else (ph + lines_per_block - 1) // lines_per_block
        )
        offsets = [
            int.from_bytes(data[pos + 8 * i : pos + 8 * (i + 1)], "little")
            for i in range(num_chunks)
        ]
        pos += 8 * num_chunks
        decoded.update(
            _decode_part_chunks(
                data, part_idx, part, offsets, multipart=multipart, exr_path=exr_path
            )
        )
    return width, height, decoded


def _extract_rgb_pass(
    channels: dict[str, FloatImage], pass_name: str, exr_path: Path
) -> FloatImage:
    planes: list[FloatImage] = []
    for axis in ("R", "G", "B"):
        matches = [
            arr
            for name, arr in channels.items()
            if name == f"{pass_name}.{axis}" or name.endswith(f".{pass_name}.{axis}")
        ]
        if len(matches) != 1:
            raise RuntimeError(
                f"{exr_path}: expected 1 channel for {pass_name}.{axis}, found {len(matches)}"
            )
        planes.append(matches[0])
    return np.asarray(np.stack(planes, axis=-1), dtype=np.float32)


def read_lamp_groups(
    exr_path: Path,
    *,
    max_conservation_rel: float = MAX_LINEAR_CONSERVATION_REL,
) -> LampGroupArrays:
    """Read ``Combined``, ``sun``, ``sky``, and ``lamp`` RGB passes and check linear sum."""
    width, height, channels = read_exr_channels(exr_path)
    combined = _extract_rgb_pass(channels, "Combined", exr_path)
    sun = _extract_rgb_pass(channels, "Combined_sun", exr_path)
    sky = _extract_rgb_pass(channels, "Combined_sky", exr_path)
    lamp = _extract_rgb_pass(channels, "Combined_lamp", exr_path)
    diff = np.abs(combined - (sun + sky + lamp))
    rel = diff / np.maximum(1.0, np.abs(combined))
    max_rel = float(rel.max())
    if max_rel > max_conservation_rel:
        raise RuntimeError(
            f"{exr_path}: light-group sum disagrees with Combined "
            f"(max_rel={max_rel:.6f} > {max_conservation_rel:.6f})"
        )
    return LampGroupArrays(
        width=width,
        height=height,
        combined=combined,
        sun=sun,
        sky=sky,
        lamp=lamp,
        conservation_mean_abs=float(diff.mean()),
        conservation_max_abs=float(diff.max()),
        conservation_max_rel=max_rel,
    )


def _patch_diffs(img_a: Uint8Image, img_b: Uint8Image, patch_size: int) -> NDArray[np.float64]:
    """Return ``(ny, nx, 3)`` absolute patch-mean RGB differences on ``[0, 255]``."""
    h, w, _ = img_a.shape
    ny = h // patch_size
    nx = w // patch_size
    if ny <= 0 or nx <= 0:
        raise ValueError(f"region {w}x{h} is smaller than patch_size {patch_size}")
    a_crop = img_a[: ny * patch_size, : nx * patch_size, :3].astype(np.float64)
    b_crop = img_b[: ny * patch_size, : nx * patch_size, :3].astype(np.float64)
    a_mean = a_crop.reshape(ny, patch_size, nx, patch_size, 3).mean(axis=(1, 3))
    b_mean = b_crop.reshape(ny, patch_size, nx, patch_size, 3).mean(axis=(1, 3))
    return np.asarray(np.abs(a_mean - b_mean), dtype=np.float64)


def evaluate_parker_lamp_reach(
    lamp_on: Uint8Image,
    lamp_off: Uint8Image,
    *,
    patch_size: int = 20,
    threshold: float = 2.0,
) -> dict[str, object]:
    """Apply ``docs/PARKER-MOTION.md`` 20x20-patch lamp-reach rule over Parker and clip boxes."""
    if lamp_on.shape != lamp_off.shape:
        raise ValueError(f"shape mismatch: {lamp_on.shape} != {lamp_off.shape}")
    height, width, _ = lamp_on.shape
    parker_box = scale_crop(PARKER_BOX_3840, width, height)
    pl, pt, pr, pb = parker_box
    parker_diffs = _patch_diffs(lamp_on[pt:pb, pl:pr], lamp_off[pt:pb, pl:pr], patch_size)
    parker_max = float(parker_diffs.max())
    parker_mean = float(parker_diffs.mean())

    per_clip: dict[str, float] = {}
    for clip_name, box_3840 in CLIP_BOXES.items():
        cl, ct, cr, cb = scale_crop(box_3840, width, height)
        cdiffs = _patch_diffs(lamp_on[ct:cb, cl:cr], lamp_off[ct:cb, cl:cr], patch_size)
        per_clip[clip_name] = round(float(cdiffs.max()), 4)

    lamp_half_diffs = _patch_diffs(
        lamp_on[:, : width // 2], lamp_off[:, : width // 2], patch_size
    )
    lamp_half_max = float(lamp_half_diffs.max())

    return {
        "a1": {
            "patch_size": patch_size,
            "threshold": threshold,
            "parker_box": list(parker_box),
            "parker_max_patch_diff": round(parker_max, 4),
            "parker_mean_patch_diff": round(parker_mean, 4),
            "per_clip_max_patch_diff": per_clip,
            "parker_needed_twice": parker_max >= threshold,
        },
        "check_c": {
            "patch_size": patch_size,
            "lamp_half_max_patch_diff": round(lamp_half_max, 4),
        },
    }


def evaluate_lamp_on_vs_native(lamp_on: Uint8Image, native: Uint8Image) -> dict[str, float]:
    """Check A: zero-grain pixel comparison of EXR-summed ``lamp_on`` against native PNG."""
    if lamp_on.shape != native.shape:
        raise ValueError(f"shape mismatch: {lamp_on.shape} != {native.shape}")
    diff = np.abs(lamp_on[:, :, :3].astype(np.float64) - native[:, :, :3].astype(np.float64))
    return {
        "mae": round(float(diff.mean()), 4),
        "p999": round(float(np.percentile(diff, 99.9)), 4),
        "max": round(float(diff.max()), 4),
    }


def evaluate_lamp_on_vs_approved(
    lamp_on: Uint8Image,
    approved: Uint8Image,
    *,
    patch_size: int = 16,
) -> dict[str, object]:
    """Check B: 16x16 patch and global channel bias comparison against approved room picture."""
    if lamp_on.shape != approved.shape:
        raise ValueError(f"shape mismatch: {lamp_on.shape} != {approved.shape}")
    pdiffs = _patch_diffs(lamp_on, approved, patch_size)
    signed = lamp_on[:, :, :3].astype(np.float64) - approved[:, :, :3].astype(np.float64)
    raw_abs = np.abs(signed)
    bias = [round(float(signed[:, :, ch].mean()), 4) for ch in range(3)]
    return {
        "patch_size": patch_size,
        "patch_mae": round(float(pdiffs.mean()), 4),
        "patch_p99": round(float(np.percentile(pdiffs, 99.0)), 4),
        "patch_max": round(float(pdiffs.max()), 4),
        "channel_bias": bias,
        "pixel_mae": round(float(raw_abs.mean()), 4),
        "pixel_p99": round(float(np.percentile(raw_abs, 99.0)), 4),
    }


__all__ = [
    "BASE_HEIGHT",
    "BASE_WIDTH",
    "MAX_LINEAR_CONSERVATION_REL",
    "PARKER_BOX_3840",
    "LampGroupArrays",
    "evaluate_lamp_on_vs_approved",
    "evaluate_lamp_on_vs_native",
    "evaluate_parker_lamp_reach",
    "read_exr_channels",
    "read_lamp_groups",
]

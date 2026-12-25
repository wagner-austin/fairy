"""Pure-Python resume validation, atomic writes, time budget, and process memory helpers."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Final

#: Frame identity fields that must match exactly when resuming finished frames (commit excluded).
FRAME_KEY_FIELDS: Final[tuple[str, ...]] = (
    "clip",
    "frame",
    "cat_code_sha256",
    "samples",
    "crop",
    "seed",
    "hairs",
    "width",
    "height",
    "sculpt_sha256",
    "tones_sha256",
    "sources_sha256",
)

#: OpenEXR 2.0 file signature (little-endian 0x01312f76).
_EXR_MAGIC: Final[bytes] = b"\x76\x2f\x31\x01"
#: OpenEXR 2.0 version flag bit indicating a multipart header sequence.
_EXR_MULTIPART_BIT: Final[int] = 0x1000
#: Maximum header prefix read when inspecting OpenEXR channel declarations.
_EXR_HEADER_MAX_BYTES: Final[int] = 1_048_576
#: Size of each OpenEXR ``chlist`` channel descriptor after its null-terminated name.
_EXR_CHLIST_ENTRY_BYTES: Final[int] = 16


def _read_cstring(buf: bytes, pos: int, exr_path: Path) -> tuple[bytes, int]:
    """Read one null-terminated ASCII string starting at ``pos``."""
    end = buf.find(b"\x00", pos)
    if end < 0:
        raise RuntimeError(f"{exr_path}: truncated OpenEXR header string at byte {pos}")
    return buf[pos:end], end + 1


def _parse_exr_chlist(val: bytes, exr_path: Path) -> list[str]:
    """Parse channel names from an OpenEXR ``channels`` (``chlist``) attribute payload."""
    pos = 0
    names: list[str] = []
    while pos < len(val):
        raw_name, pos = _read_cstring(val, pos, exr_path)
        if not raw_name:
            break
        if pos + _EXR_CHLIST_ENTRY_BYTES > len(val):
            raise RuntimeError(f"{exr_path}: truncated OpenEXR channel descriptor")
        names.append(raw_name.decode("ascii", errors="strict"))
        pos += _EXR_CHLIST_ENTRY_BYTES
    if not names:
        raise RuntimeError(f"{exr_path}: OpenEXR channels attribute is empty")
    return names


def _parse_exr_header_part(data: bytes, pos: int, exr_path: Path) -> tuple[list[str], int]:
    """Parse one OpenEXR header part starting at ``pos`` and return ``(channels, next_pos)``."""
    part_channels: list[str] | None = None
    while pos < len(data):
        attr_name, pos = _read_cstring(data, pos, exr_path)
        if not attr_name:
            if part_channels is None:
                raise RuntimeError(f"{exr_path}: OpenEXR header is missing required 'channels'")
            return part_channels, pos
        _attr_type, pos = _read_cstring(data, pos, exr_path)
        if pos + 4 > len(data):
            raise RuntimeError(f"{exr_path}: truncated OpenEXR attribute size")
        size = int.from_bytes(data[pos : pos + 4], "little")
        pos += 4
        if pos + size > len(data):
            raise RuntimeError(f"{exr_path}: truncated OpenEXR attribute payload")
        payload = data[pos : pos + size]
        pos += size
        if attr_name == b"channels":
            part_channels = _parse_exr_chlist(payload, exr_path)
    raise RuntimeError(f"{exr_path}: unterminated OpenEXR header")


def exr_channel_names(exr_path: Path) -> tuple[str, ...]:
    """Return sorted channel names across every header part of an OpenEXR file."""
    if not exr_path.is_file():
        raise RuntimeError(f"{exr_path}: OpenEXR file is missing")
    with exr_path.open("rb") as handle:
        data = handle.read(_EXR_HEADER_MAX_BYTES)
    if len(data) < 8 or data[:4] != _EXR_MAGIC:
        raise RuntimeError(f"{exr_path}: invalid OpenEXR magic header")
    version_flags = int.from_bytes(data[4:8], "little")
    multipart = bool(version_flags & _EXR_MULTIPART_BIT)
    pos = 8
    channels: list[str] = []
    while True:
        part_channels, pos = _parse_exr_header_part(data, pos, exr_path)
        channels.extend(part_channels)
        if not multipart:
            break
        if pos >= len(data):
            raise RuntimeError(f"{exr_path}: unterminated multipart OpenEXR header")
        if data[pos] == 0:
            break
    return tuple(sorted(channels))


def _has_rgb_pass(channels: tuple[str, ...], pass_name: str) -> bool:
    """Return True when ``channels`` holds R, G, and B channels for ``pass_name``."""
    return all(
        any(ch == f"{pass_name}.{axis}" or ch.endswith(f".{pass_name}.{axis}") for ch in channels)
        for axis in ("R", "G", "B")
    )


def require_exr_lightgroups(exr_path: Path, groups: tuple[str, ...]) -> tuple[str, ...]:
    """Verify ``exr_path`` contains ``Combined`` and every ``Combined_<group>`` RGB pass."""
    channels = exr_channel_names(exr_path)
    required = ("Combined", *(f"Combined_{group}" for group in groups))
    missing = [pass_name for pass_name in required if not _has_rgb_pass(channels, pass_name)]
    if missing:
        found = ", ".join(channels)
        raise RuntimeError(
            f"{exr_path}: missing required OpenEXR light-group pass(es) "
            f"{', '.join(missing)} (found channels: {found})"
        )
    return channels


def frame_paths(out_dir: Path, frame_idx: int) -> tuple[Path, Path, Path]:
    """Return canonical ``(png_path, exr_path, json_path)`` for ``frame_idx``."""
    stem = f"frame_{frame_idx:03d}"
    return (
        out_dir / f"{stem}.png",
        out_dir / f"{stem}_groups.exr",
        out_dir / f"{stem}.json",
    )


def frame_tmp_paths(out_dir: Path, frame_idx: int) -> tuple[Path, Path, Path]:
    """Return atomic staging ``(png_tmp, exr_tmp, json_tmp)`` paths for ``frame_idx``."""
    stem = f"frame_{frame_idx:03d}"
    return (
        out_dir / f".{stem}.tmp.png",
        out_dir / f".{stem}_groups.tmp.exr",
        out_dir / f".{stem}.tmp.json",
    )


def atomic_write_text(target: Path, content: str) -> None:
    """Write ``content`` to a sibling ``.tmp`` file and replace ``target`` atomically."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.parent / f".{target.name}.tmp"
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, target)


def file_sha256(path: Path) -> str:
    """Return lowercase SHA-256 hex digest of ``path``."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_key_fields(
    json_path: Path,
    raw: dict[object, object],
    expected_key: Mapping[str, object],
) -> None:
    """Verify every required resume key field in ``raw`` matches ``expected_key``."""
    for field in FRAME_KEY_FIELDS:
        if field not in expected_key:
            raise RuntimeError(f"internal error: expected_key missing required field {field!r}")
        if field not in raw:
            raise RuntimeError(f"{json_path}: missing required key field {field!r}")
        actual_val = raw[field]
        expected_val = expected_key[field]
        if isinstance(expected_val, str) and isinstance(actual_val, str):
            matched = hmac.compare_digest(actual_val, expected_val)
        else:
            matched = actual_val == expected_val
        if not matched:
            raise RuntimeError(
                f"{json_path}: mismatch on {field!r} ({actual_val!r} != {expected_val!r})"
            )


def _check_artifact_hashes(
    json_path: Path,
    raw: dict[object, object],
    png_path: Path,
    exr_path: Path,
) -> None:
    """Verify both PNG and EXR artifacts exist and match their recorded SHA-256 digests."""
    for artifact_path, digest_field in ((png_path, "png_sha256"), (exr_path, "exr_sha256")):
        recorded_sha = raw.get(digest_field)
        if not isinstance(recorded_sha, str) or len(recorded_sha) != 64:
            raise RuntimeError(f"{json_path}: missing valid {digest_field!r}")
        if not artifact_path.is_file():
            raise RuntimeError(
                f"{json_path}: recorded {digest_field!r} but {artifact_path.name} is missing"
            )
        actual_sha = file_sha256(artifact_path)
        if not hmac.compare_digest(actual_sha, recorded_sha):
            raise RuntimeError(
                f"{json_path}: mismatch on {digest_field!r} for {artifact_path.name} "
                f"({actual_sha} != {recorded_sha})"
            )


def inspect_frame(
    out_dir: Path,
    frame_idx: int,
    expected_key: Mapping[str, object],
) -> bool:
    """Return ``True`` if ``frame_idx`` is finished and matches ``expected_key``.

    Returns ``False`` when no ``frame_NNN.json`` exists. Refuses with ``RuntimeError`` naming
    the exact field or file if an existing frame record disagrees on any key field or its
    PNG/EXR artifacts are missing or altered.
    """
    png_path, exr_path, json_path = frame_paths(out_dir, frame_idx)
    if not json_path.is_file():
        return False
    raw: object = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise RuntimeError(f"{json_path}: frame record is not a JSON object")
    _check_key_fields(json_path, raw, expected_key)
    _check_artifact_hashes(json_path, raw, png_path, exr_path)
    return True


def plan_clip_frames(
    out_dir: Path,
    total_frames: int,
    start: int,
    end: int,
    base_key: Mapping[str, object],
    *,
    max_frames: int | None = None,
) -> tuple[list[int], list[int]]:
    """Inspect all frames for ``completed`` and select pending ones in ``[start, end)``."""
    completed: list[int] = []
    pending: list[int] = []
    for idx in range(total_frames):
        expected_key: dict[str, object] = {**base_key, "frame": idx}
        if inspect_frame(out_dir, idx, expected_key):
            completed.append(idx)
        elif start <= idx < end:
            pending.append(idx)
    if max_frames is not None:
        pending = pending[:max_frames]
    return completed, pending


def should_stop_for_budget(
    elapsed_seconds: float,
    longest_frame_seconds: float,
    max_seconds: float | None,
) -> bool:
    """Return ``True`` when starting another frame would exceed ``max_seconds``."""
    if max_seconds is None:
        return False
    if max_seconds <= 0.0:
        raise ValueError(f"max_seconds must be positive, got {max_seconds!r}")
    return elapsed_seconds + longest_frame_seconds > max_seconds


def read_proc_memory_bytes(status_path: Path = Path("/proc/self/status")) -> tuple[int, int]:
    """Read ``(peak_memory_bytes, swap_bytes)`` from ``VmHWM`` and ``VmSwap`` in ``status_path``."""
    if not status_path.is_file():
        raise RuntimeError(f"process memory status file missing: {status_path}")
    values: dict[str, int] = {}
    for line in status_path.read_text(encoding="utf-8").splitlines():
        key, sep, rest = line.partition(":")
        if sep != ":" or key not in ("VmHWM", "VmSwap"):
            continue
        parts = rest.strip().split()
        if len(parts) != 2 or parts[1] != "kB" or not parts[0].isdigit():
            raise RuntimeError(f"malformed {key} line in {status_path}: {line!r}")
        values[key] = int(parts[0]) * 1024
    if "VmHWM" not in values or "VmSwap" not in values:
        raise RuntimeError(f"{status_path} missing VmHWM or VmSwap")
    return values["VmHWM"], values["VmSwap"]

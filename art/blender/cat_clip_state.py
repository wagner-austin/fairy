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

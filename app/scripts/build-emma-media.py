#!/usr/bin/env python3
"""Build Emma's stripped 20:9 breathing MP4 and WebP poster from local private renders.

Verifies the approved still room SHA-256 and every ``breathe`` frame JSON/PNG SHA-256,
blends each frame onto the 3840x2160 still room with a 24 px raised-cosine feather,
crops the full-width 20:9 stage band (`3840x1728` from `y=180`, matching Bear's 20:9
stage on every screen with no phone crop), slows the breath cycle to 4.5 s (13.33 bpm)
by linearly blending consecutive rendered frames at 12 fps (54 frames per cycle),
encodes a metadata-free H.264 `yuv420p` Main/L4.0 `+faststart` MP4 (`1920x864`) and
WebP poster, verifies `ffprobe` carries zero metadata tags, and writes
`.emma-build-provenance.json` with input/output hashes and zero private paths.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import subprocess
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

APPROVED_STILL_SHA256: Final[str] = (
    "18da9127e04e1235fa326daca005738daa2480377f1c84d4c7a7644b12d50dee"
)
BASE_WIDTH: Final[int] = 3840
BASE_HEIGHT: Final[int] = 2160
CLIP_FPS: Final[int] = 12
TARGET_CYCLE_FRAMES: Final[int] = 54  # 54 / 12 fps = 4.50 s per breath (13.33 bpm)
FEATHER_PX: Final[int] = 24
LOOP_CYCLES: Final[int] = 1

# Single full-width 20:9 stage band in 4K coordinates (lamp shade, sofa, window, whole chair
# with legs, Parker, mug) -> encoded 1920x864 (exact 20:9, H.264 Main/L4.0, matching Bear).
STAGE_CROP: Final[tuple[int, int, int, int]] = (0, 180, 3840, 1908)
STAGE_SIZE: Final[tuple[int, int]] = (1920, 864)

U8Img = NDArray[np.uint8]
F32Img = NDArray[np.float32]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    hdr = path.read_bytes()[:24]
    if hdr[:8] != b"\x89PNG\r\n\x1a\n" or hdr[12:16] != b"IHDR":
        raise RuntimeError(f"{path} is not a valid PNG")
    w, h = struct.unpack(">II", hdr[16:24])
    return int(w), int(h)


def load_rgb_u8(path: Path, *, scale: tuple[int, int] | None = None) -> U8Img:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path)]
    if scale is not None:
        w, h = scale
        cmd += ["-vf", f"scale={w}:{h}:flags=lanczos"]
    else:
        w, h = png_dimensions(path)
    cmd += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3).copy()


def feather_mask(width: int, height: int, border: int = FEATHER_PX) -> F32Img:
    bx = min(border, width // 2)
    by = min(border, height // 2)
    wx = np.ones(width, dtype=np.float32)
    wy = np.ones(height, dtype=np.float32)
    ramp_x = (0.5 * (1.0 - np.cos(np.pi * (np.arange(bx, dtype=np.float32) + 0.5) / bx))).astype(
        np.float32
    )
    ramp_y = (0.5 * (1.0 - np.cos(np.pi * (np.arange(by, dtype=np.float32) + 0.5) / by))).astype(
        np.float32
    )
    wx[:bx] = ramp_x
    wx[width - bx :] = ramp_x[::-1]
    wy[:by] = ramp_y
    wy[height - by :] = ramp_y[::-1]
    return (wy[:, None] * wx[None, :])[:, :, None]


def load_breathe_frames(
    breathe_dir: Path,
) -> tuple[list[tuple[tuple[int, int, int, int], F32Img]], list[dict[str, object]], str]:
    json_paths = sorted(breathe_dir.glob("frame_*.json"))
    if len(json_paths) < 2:
        raise RuntimeError(f"expected at least 2 breathe frames in {breathe_dir}")
    frames: list[tuple[tuple[int, int, int, int], F32Img]] = []
    records: list[dict[str, object]] = []
    code_hashes: set[str] = set()
    for idx, json_path in enumerate(json_paths):
        png_path = breathe_dir / f"frame_{idx:03d}.png"
        if json_path.name != f"frame_{idx:03d}.json" or not png_path.is_file():
            raise RuntimeError(f"missing contiguous breathe frame {idx} in {breathe_dir}")
        rec = json.loads(json_path.read_text(encoding="utf-8"))
        if rec.get("clip") != "breathe" or rec.get("frame") != idx:
            raise RuntimeError(f"{json_path}: unexpected clip/frame metadata")
        if rec.get("width") != BASE_WIDTH or rec.get("height") != BASE_HEIGHT:
            raise RuntimeError(f"{json_path}: expected {BASE_WIDTH}x{BASE_HEIGHT}")
        actual_sha = sha256_file(png_path)
        if actual_sha != rec.get("png_sha256"):
            raise RuntimeError(f"{png_path}: sha256 mismatch against {json_path}")
        crop_raw = rec["crop"]
        crop = (int(crop_raw[0]), int(crop_raw[1]), int(crop_raw[2]), int(crop_raw[3]))
        rgb = load_rgb_u8(png_path).astype(np.float32)
        expected_shape = (crop[3] - crop[1], crop[2] - crop[0], 3)
        if rgb.shape != expected_shape:
            raise RuntimeError(f"{png_path}: shape {rgb.shape} != crop {expected_shape}")
        code_sha = str(rec["cat_code_sha256"])
        code_hashes.add(code_sha)
        frames.append((crop, rgb))
        records.append(
            {
                "frame": idx,
                "commit": str(rec["commit"]),
                "samples": int(rec["samples"]),
                "png_sha256": actual_sha,
            }
        )
    if len(code_hashes) != 1:
        raise RuntimeError(f"non-uniform cat_code_sha256 across breathe frames: {sorted(code_hashes)}")
    return frames, records, next(iter(code_hashes))


def compose_sequence(
    base_rgb: F32Img,
    frames: list[tuple[tuple[int, int, int, int], F32Img]],
    crop: tuple[int, int, int, int],
) -> list[F32Img]:
    left, top, right, bottom = crop
    composed: list[F32Img] = []
    masks: dict[tuple[int, int], F32Img] = {}
    for patch_crop, patch in frames:
        pl, pt, pr, pb = patch_crop
        key = (pr - pl, pb - pt)
        alpha = masks.get(key)
        if alpha is None:
            alpha = feather_mask(key[0], key[1])
            masks[key] = alpha
        canvas = base_rgb.copy()
        region = canvas[pt:pb, pl:pr, :]
        canvas[pt:pb, pl:pr, :] = region * (1.0 - alpha) + patch * alpha
        composed.append(np.ascontiguousarray(canvas[top:bottom, left:right, :]))
    return composed


def resample_cycle(composed_frames: list[F32Img], target_frames: int) -> list[U8Img]:
    """Stretch the seamless ping-pong cycle to ``target_frames`` via linear blending in float32."""
    n = len(composed_frames)
    raw_cycle = [*range(n), *range(n - 2, 0, -1)]
    raw_len = len(raw_cycle)
    out: list[U8Img] = []
    for k in range(target_frames):
        pos = (k * raw_len) / target_frames
        i0 = int(math.floor(pos)) % raw_len
        i1 = (i0 + 1) % raw_len
        alpha = float(pos - math.floor(pos))
        if alpha == 0.0:
            blended = composed_frames[raw_cycle[i0]]
        else:
            blended = (
                composed_frames[raw_cycle[i0]] * (1.0 - alpha)
                + composed_frames[raw_cycle[i1]] * alpha
            )
        out.append(np.clip(np.rint(blended), 0, 255).astype(np.uint8))
    return out


def encode_stage(
    cycle_frames: list[U8Img],
    crop: tuple[int, int, int, int],
    out_size: tuple[int, int],
    mp4_path: Path,
    poster_path: Path,
) -> None:
    left, top, right, bottom = crop
    crop_w = right - left
    crop_h = bottom - top
    out_w, out_h = out_size
    mp4_path.parent.mkdir(parents=True, exist_ok=True)

    # First frame poster WebP (stripped metadata).
    poster_proc = subprocess.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{crop_w}x{crop_h}",
            "-i",
            "-",
            "-vf",
            f"scale={out_w}:{out_h}:flags=lanczos",
            "-c:v",
            "libwebp",
            "-quality",
            "88",
            "-map_metadata",
            "-1",
            str(poster_path),
        ],
        stdin=subprocess.PIPE,
    )
    poster_proc.communicate(np.ascontiguousarray(cycle_frames[0]).tobytes())
    if poster_proc.returncode != 0:
        raise RuntimeError(f"ffmpeg WebP poster encode failed for {poster_path}")

    mp4_proc = subprocess.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{crop_w}x{crop_h}",
            "-r",
            str(CLIP_FPS),
            "-i",
            "-",
            "-vf",
            f"scale={out_w}:{out_h}:flags=lanczos",
            "-c:v",
            "libx264",
            "-profile:v",
            "main",
            "-level:v",
            "4.0",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            "-preset",
            "slow",
            "-g",
            str(len(cycle_frames)),
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            "-metadata:s:v:0",
            "encoder=",
            "-x264-params",
            "no-info=1",
            "-fflags",
            "+bitexact",
            "-flags:v",
            "+bitexact",
            "-an",
            str(mp4_path),
        ],
        stdin=subprocess.PIPE,
    )
    assert mp4_proc.stdin is not None
    for _ in range(LOOP_CYCLES):
        for frame in cycle_frames:
            mp4_proc.stdin.write(np.ascontiguousarray(frame).tobytes())
    mp4_proc.stdin.close()
    if mp4_proc.wait() != 0:
        raise RuntimeError(f"ffmpeg MP4 encode failed for {mp4_path}")

    verify_stripped_mp4(mp4_path)


def verify_stripped_mp4(mp4_path: Path) -> None:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-hide_banner",
            "-loglevel",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(mp4_path),
        ],
        text=True,
    )
    info = json.loads(raw)
    allowed_format_tags = {"major_brand", "minor_version", "compatible_brands"}
    fmt_tags = set((info.get("format") or {}).get("tags") or {})
    extra_fmt = fmt_tags - allowed_format_tags
    if extra_fmt:
        raise RuntimeError(f"{mp4_path}: unexpected format metadata tags: {sorted(extra_fmt)}")
    streams = info.get("streams") or []
    if len(streams) != 1 or streams[0].get("codec_type") != "video":
        raise RuntimeError(f"{mp4_path}: expected exactly one video stream and zero audio streams")
    allowed_stream_tags = {"language", "handler_name", "vendor_id"}
    stream_tags = set((streams[0].get("tags") or {}).keys())
    extra_stream = stream_tags - allowed_stream_tags
    if extra_stream:
        raise RuntimeError(f"{mp4_path}: unexpected stream metadata tags: {sorted(extra_stream)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--still", type=Path, required=True)
    parser.add_argument("--breathe-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    still_sha = sha256_file(args.still)
    if still_sha != APPROVED_STILL_SHA256:
        raise RuntimeError(f"still room sha256 {still_sha} != approved {APPROVED_STILL_SHA256}")

    base_rgb = load_rgb_u8(args.still, scale=(BASE_WIDTH, BASE_HEIGHT)).astype(np.float32)
    frames, frame_records, cat_code_sha256 = load_breathe_frames(args.breathe_dir)
    composed = compose_sequence(base_rgb, frames, STAGE_CROP)
    cycle_frames = resample_cycle(composed, TARGET_CYCLE_FRAMES)

    media_dir = args.out / "emma"
    media_dir.mkdir(parents=True, exist_ok=True)
    encode_stage(
        cycle_frames,
        STAGE_CROP,
        STAGE_SIZE,
        media_dir / "parker.mp4",
        media_dir / "poster.webp",
    )

    n = len(frames)
    rendered_cycle = 2 * n - 2
    provenance = {
        "still_sha256": still_sha,
        "cat_code_sha256": cat_code_sha256,
        "fps": CLIP_FPS,
        "half_cycle_frames": n,
        "rendered_cycle_frames": rendered_cycle,
        "output_cycle_frames": TARGET_CYCLE_FRAMES,
        "cycle_seconds": round(TARGET_CYCLE_FRAMES / CLIP_FPS, 2),
        "bpm": round(60.0 * CLIP_FPS / TARGET_CYCLE_FRAMES, 2),
        "blended": True,
        "loop_cycles": LOOP_CYCLES,
        "stage_crop_4k": list(STAGE_CROP),
        "stage_size": list(STAGE_SIZE),
        "breathe_frames": frame_records,
    }
    prov_path = args.out / ".emma-build-provenance.json"
    prov_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

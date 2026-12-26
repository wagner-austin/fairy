#!/usr/bin/env python3
"""Build Emma's stripped 20:9 MP4 and WebP poster from local private renders.

Verifies the approved still room SHA-256, every supplied clip's ``comb-gate.json``
(``passed: true`` and matching ``cat_code_sha256``), and every frame JSON/PNG SHA-256.
Streams frames one at a time onto the 3840x1728 20:9 stage band (`y=180..1908`,
matching Bear's 20:9 stage on every screen) with a 24 px raised-cosine feather:

- ``breathe`` (required): 4.5 s (54-frame, 13.33 bpm) blended ping-pong cycle.
- ``tail`` (optional): full lift-and-lower ping-pong (1:1 frames, 12 fps).
- ``head-down`` (optional): lower to rest, configurable bottom hold (default 3.0 s),
  and raise back through the same frames (1:1 frames, 12 fps), separated from ``tail``
  by a calm breathing cycle so every transition meets seamlessly at ``POSES["curled"]``.

Encodes a metadata-free H.264 ``yuv420p`` Main/L4.0 ``+faststart`` MP4 (``1920x864``)
and WebP poster, verifies ``ffprobe`` carries zero extra metadata tags, and writes
``.emma-build-provenance.json`` with input/output hashes and zero private paths.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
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
TARGET_BREATHE_CYCLE_FRAMES: Final[int] = 54  # 54 / 12 fps = 4.50 s per breath (13.33 bpm)
DEFAULT_HEAD_DOWN_HOLD_SECONDS: Final[float] = 3.0
FEATHER_PX: Final[int] = 24

# Single full-width 20:9 stage band in 4K coordinates -> encoded 1920x864 (exact 20:9).
STAGE_CROP: Final[tuple[int, int, int, int]] = (0, 180, 3840, 1908)
STAGE_SIZE: Final[tuple[int, int]] = (1920, 864)

CropBox = tuple[int, int, int, int]
U8Img = NDArray[np.uint8]
F32Img = NDArray[np.float32]


@dataclass(frozen=True)
class ClipPack:
    """Verified metadata and file paths for one rendered clip directory."""

    clip: str
    cat_code_sha256: str
    comb_gate_sha256: str
    crop: CropBox
    png_paths: tuple[Path, ...]
    records: tuple[dict[str, object], ...]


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


def _verify_comb_gate(clip_dir: Path, expected_clip: str, cat_code_sha256: str) -> str:
    """Verify ``comb-gate.json`` passed for ``expected_clip`` at ``cat_code_sha256``."""
    gate_path = clip_dir / "comb-gate.json"
    if not gate_path.is_file():
        raise RuntimeError(f"missing comb-gate.json for {expected_clip!r} in {clip_dir}")
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    if gate.get("clip") != expected_clip or gate.get("passed") is not True:
        raise RuntimeError(f"{gate_path}: comb gate did not pass for {expected_clip!r}")
    if gate.get("cat_code_sha256") != cat_code_sha256:
        actual = gate.get("cat_code_sha256")
        raise RuntimeError(f"{gate_path}: cat_code_sha256 {actual} != frames {cat_code_sha256}")
    return sha256_file(gate_path)


def _verify_frame_entry(
    clip_dir: Path, expected_clip: str, idx: int, json_path: Path
) -> tuple[Path, CropBox, str, dict[str, object]]:
    """Verify one frame's JSON metadata, PNG SHA-256, and crop dimensions."""
    png_path = clip_dir / f"frame_{idx:03d}.png"
    if json_path.name != f"frame_{idx:03d}.json" or not png_path.is_file():
        raise RuntimeError(f"missing contiguous {expected_clip!r} frame {idx} in {clip_dir}")
    rec = json.loads(json_path.read_text(encoding="utf-8"))
    if rec.get("clip") != expected_clip or rec.get("frame") != idx:
        raise RuntimeError(f"{json_path}: unexpected clip/frame metadata")
    if rec.get("width") != BASE_WIDTH or rec.get("height") != BASE_HEIGHT:
        raise RuntimeError(f"{json_path}: expected {BASE_WIDTH}x{BASE_HEIGHT}")
    actual_sha = sha256_file(png_path)
    if actual_sha != rec.get("png_sha256"):
        raise RuntimeError(f"{png_path}: sha256 mismatch against {json_path}")
    crop_raw = rec["crop"]
    crop: CropBox = (int(crop_raw[0]), int(crop_raw[1]), int(crop_raw[2]), int(crop_raw[3]))
    w, h = png_dimensions(png_path)
    if (w, h) != (crop[2] - crop[0], crop[3] - crop[1]):
        raise RuntimeError(f"{png_path}: size {(w, h)} != crop {crop}")
    record: dict[str, object] = {
        "frame": idx,
        "commit": str(rec["commit"]),
        "samples": int(rec["samples"]),
        "png_sha256": actual_sha,
    }
    return png_path, crop, str(rec["cat_code_sha256"]), record


def load_clip_pack(clip_dir: Path, expected_clip: str) -> ClipPack:
    """Verify comb-gate.json and every contiguous frame JSON/PNG SHA-256."""
    json_paths = sorted(clip_dir.glob("frame_*.json"))
    if len(json_paths) < 2:
        raise RuntimeError(f"expected at least 2 {expected_clip!r} frames in {clip_dir}")

    png_paths: list[Path] = []
    records: list[dict[str, object]] = []
    code_hashes: set[str] = set()
    crops: set[CropBox] = set()

    for idx, json_path in enumerate(json_paths):
        png_path, crop, code_sha, record = _verify_frame_entry(
            clip_dir, expected_clip, idx, json_path
        )
        crops.add(crop)
        code_hashes.add(code_sha)
        png_paths.append(png_path)
        records.append(record)

    if len(code_hashes) != 1:
        raise RuntimeError(f"non-uniform cat_code_sha256 in {clip_dir}: {sorted(code_hashes)}")
    if len(crops) != 1:
        raise RuntimeError(f"non-uniform crop box in {clip_dir}: {sorted(crops)}")

    cat_code_sha256 = next(iter(code_hashes))
    comb_gate_sha256 = _verify_comb_gate(clip_dir, expected_clip, cat_code_sha256)
    return ClipPack(
        clip=expected_clip,
        cat_code_sha256=cat_code_sha256,
        comb_gate_sha256=comb_gate_sha256,
        crop=next(iter(crops)),
        png_paths=tuple(png_paths),
        records=tuple(records),
    )


class StageCompositor:
    """Low-memory single-buffer compositor stamping feathered patches onto the 20:9 stage."""

    def __init__(self, base_full_u8: U8Img, stage_crop: CropBox = STAGE_CROP) -> None:
        sl, st, sr, sb = stage_crop
        self.stage_crop = stage_crop
        self.base_u8: U8Img = np.ascontiguousarray(base_full_u8[st:sb, sl:sr, :])
        self.base_f32: F32Img = self.base_u8.astype(np.float32)
        self.canvas_u8: U8Img = self.base_u8.copy()
        self._masks: dict[tuple[int, int], F32Img] = {}

    def render_patch(self, patch_crop: CropBox, patch_f32: F32Img) -> bytes:
        sl, st, sr, sb = self.stage_crop
        pl, pt, pr, pb = patch_crop
        if pl < sl or pt < st or pr > sr or pb > sb:
            raise RuntimeError(f"patch crop {patch_crop} lies outside stage crop {self.stage_crop}")
        x0, y0, x1, y1 = pl - sl, pt - st, pr - sl, pb - st
        key = (pr - pl, pb - pt)
        alpha = self._masks.get(key)
        if alpha is None:
            alpha = feather_mask(key[0], key[1])
            self._masks[key] = alpha
        region_f32 = self.base_f32[y0:y1, x0:x1, :]
        blended = np.clip(np.rint(region_f32 * (1.0 - alpha) + patch_f32 * alpha), 0, 255).astype(
            np.uint8
        )
        self.canvas_u8[y0:y1, x0:x1, :] = blended
        frame_bytes = self.canvas_u8.tobytes()
        self.canvas_u8[y0:y1, x0:x1, :] = self.base_u8[y0:y1, x0:x1, :]
        return frame_bytes


def iter_breathe_cycle(pack: ClipPack, target_frames: int) -> Iterator[tuple[CropBox, F32Img]]:
    """Yield ``target_frames`` linearly blended patches for one seamless breath ping-pong."""
    patches = [load_rgb_u8(p).astype(np.float32) for p in pack.png_paths]
    n = len(patches)
    raw_cycle = [*range(n), *range(n - 2, 0, -1)]
    raw_len = len(raw_cycle)
    for k in range(target_frames):
        pos = (k * raw_len) / target_frames
        i0 = math.floor(pos) % raw_len
        i1 = (i0 + 1) % raw_len
        alpha = float(pos - math.floor(pos))
        if alpha == 0.0:
            yield pack.crop, patches[raw_cycle[i0]]
        else:
            blended = patches[raw_cycle[i0]] * (1.0 - alpha) + patches[raw_cycle[i1]] * alpha
            yield pack.crop, blended


def iter_ping_pong_exact(
    pack: ClipPack, *, hold_frames: int = 0
) -> Iterator[tuple[CropBox, F32Img]]:
    """Stream exact 1:1 rendered frames out, optional bottom hold, and back to frame 1."""
    n = len(pack.png_paths)
    # Forward 0..n-1
    last_patch: F32Img | None = None
    for idx in range(n):
        patch = load_rgb_u8(pack.png_paths[idx]).astype(np.float32)
        if idx == n - 1:
            last_patch = patch
        yield pack.crop, patch
    # Optional hold at the resting peak frame
    assert last_patch is not None
    for _ in range(hold_frames):
        yield pack.crop, last_patch
    # Return n-2..1 (so the next segment starting at frame 0 closes the loop cleanly)
    for idx in range(n - 2, 0, -1):
        yield pack.crop, load_rgb_u8(pack.png_paths[idx]).astype(np.float32)


def encode_stream(
    compositor: StageCompositor,
    frame_iter: Iterator[tuple[CropBox, F32Img]],
    out_size: tuple[int, int],
    mp4_path: Path,
    poster_path: Path,
    *,
    gop_frames: int,
) -> int:
    sl, st, sr, sb = compositor.stage_crop
    crop_w = sr - sl
    crop_h = sb - st
    out_w, out_h = out_size
    mp4_path.parent.mkdir(parents=True, exist_ok=True)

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
            str(gop_frames),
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

    first_frame_bytes: bytes | None = None
    total_written = 0
    for patch_crop, patch_f32 in frame_iter:
        raw_bytes = compositor.render_patch(patch_crop, patch_f32)
        if first_frame_bytes is None:
            first_frame_bytes = raw_bytes
        mp4_proc.stdin.write(raw_bytes)
        total_written += 1

    mp4_proc.stdin.close()
    if mp4_proc.wait() != 0:
        raise RuntimeError(f"ffmpeg MP4 encode failed for {mp4_path}")
    if first_frame_bytes is None or total_written == 0:
        raise RuntimeError("no frames written to Emma MP4")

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
    poster_proc.communicate(first_frame_bytes)
    if poster_proc.returncode != 0:
        raise RuntimeError(f"ffmpeg WebP poster encode failed for {poster_path}")

    verify_stripped_mp4(mp4_path)
    return total_written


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
    parser.add_argument("--tail-dir", type=Path, default=None)
    parser.add_argument("--head-down-dir", type=Path, default=None)
    parser.add_argument(
        "--head-down-hold-seconds",
        type=float,
        default=DEFAULT_HEAD_DOWN_HOLD_SECONDS,
        help="hold duration at the bottom of head-down in seconds (>= 0)",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if not math.isfinite(args.head_down_hold_seconds) or args.head_down_hold_seconds < 0.0:
        raise RuntimeError(
            f"--head-down-hold-seconds must be finite and >= 0, got {args.head_down_hold_seconds!r}"
        )

    still_sha = sha256_file(args.still)
    if still_sha != APPROVED_STILL_SHA256:
        raise RuntimeError(f"still room sha256 {still_sha} != approved {APPROVED_STILL_SHA256}")

    breathe = load_clip_pack(args.breathe_dir, "breathe")
    tail = load_clip_pack(args.tail_dir, "tail") if args.tail_dir is not None else None
    head_down = (
        load_clip_pack(args.head_down_dir, "head-down") if args.head_down_dir is not None else None
    )
    hold_frames = round(args.head_down_hold_seconds * CLIP_FPS)

    base_full_u8 = load_rgb_u8(args.still, scale=(BASE_WIDTH, BASE_HEIGHT))
    compositor = StageCompositor(base_full_u8, STAGE_CROP)
    del base_full_u8

    segments: list[dict[str, object]] = []

    def all_frames() -> Iterator[tuple[CropBox, F32Img]]:
        segments.append({"clip": "breathe", "frames": TARGET_BREATHE_CYCLE_FRAMES})
        yield from iter_breathe_cycle(breathe, TARGET_BREATHE_CYCLE_FRAMES)
        if tail is not None:
            tail_out = 2 * len(tail.png_paths) - 2
            segments.append({"clip": "tail", "frames": tail_out})
            yield from iter_ping_pong_exact(tail)
        if head_down is not None:
            if tail is not None:
                segments.append({"clip": "breathe", "frames": TARGET_BREATHE_CYCLE_FRAMES})
                yield from iter_breathe_cycle(breathe, TARGET_BREATHE_CYCLE_FRAMES)
            hd_out = 2 * len(head_down.png_paths) - 2 + hold_frames
            segments.append(
                {
                    "clip": "head-down",
                    "frames": hd_out,
                    "hold_frames": hold_frames,
                }
            )
            yield from iter_ping_pong_exact(head_down, hold_frames=hold_frames)

    media_dir = args.out / "emma"
    media_dir.mkdir(parents=True, exist_ok=True)
    total_frames = encode_stream(
        compositor,
        all_frames(),
        STAGE_SIZE,
        media_dir / "parker.mp4",
        media_dir / "poster.webp",
        gop_frames=TARGET_BREATHE_CYCLE_FRAMES,
    )

    provenance: dict[str, object] = {
        "still_sha256": still_sha,
        "fps": CLIP_FPS,
        "total_frames": total_frames,
        "duration_seconds": round(total_frames / CLIP_FPS, 2),
        "stage_crop_4k": list(STAGE_CROP),
        "stage_size": list(STAGE_SIZE),
        "segments": segments,
        "clips": {
            "breathe": {
                "cat_code_sha256": breathe.cat_code_sha256,
                "comb_gate_sha256": breathe.comb_gate_sha256,
                "crop": list(breathe.crop),
                "frames": list(breathe.records),
            },
            **(
                {
                    "tail": {
                        "cat_code_sha256": tail.cat_code_sha256,
                        "comb_gate_sha256": tail.comb_gate_sha256,
                        "crop": list(tail.crop),
                        "frames": list(tail.records),
                    }
                }
                if tail is not None
                else {}
            ),
            **(
                {
                    "head-down": {
                        "cat_code_sha256": head_down.cat_code_sha256,
                        "comb_gate_sha256": head_down.comb_gate_sha256,
                        "crop": list(head_down.crop),
                        "hold_seconds": args.head_down_hold_seconds,
                        "hold_frames": hold_frames,
                        "frames": list(head_down.records),
                    }
                }
                if head_down is not None
                else {}
            ),
        },
    }
    prov_path = args.out / ".emma-build-provenance.json"
    prov_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

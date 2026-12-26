"""Standalone pure-numpy parallel worker for ``cat_clips.py --comb-only`` pose evaluation.

Launched directly as a subprocess script so child processes never re-import ``cat_clips.py``
(which imports ``bpy``) and exchange arrays via a temporary directory instead of pipes.
"""

from __future__ import annotations

import os
import pickle
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Final

import numpy as np
from cat_fields import Field, IntField
from cat_lids import drowsy_points
from cat_pose import Pose
from cat_pose import apply as apply_pose
from cat_sculpt import HEAD_GROW
from numpy.typing import NDArray

#: Upper cap on parallel worker processes for ``--comb-only`` (keeps peak RAM well under 16 GB).
COMB_MAX_WORKERS: Final[int] = 6

_POLL_INTERVAL_S: Final[float] = 0.05


def resolve_comb_workers(
    pose_count: int,
    *,
    cpu_count: int | None = None,
    max_workers: int = COMB_MAX_WORKERS,
) -> int:
    """Return bounded worker process count for parallel ``--comb-only`` pose evaluation."""
    if pose_count < 1:
        raise ValueError(f"pose_count must be >= 1, got {pose_count}")
    if max_workers < 1:
        raise ValueError(f"max_workers must be >= 1, got {max_workers}")
    cores = os.cpu_count() if cpu_count is None else cpu_count
    usable = max(1, (cores or 1) // 2)
    return min(pose_count, usable, max_workers)


def pose_skin_vertices(
    pose: Pose,
    stand: Field,
    skull: Field,
    flow: Field,
    head: Field,
    tail: Field,
    edges: IntField,
    eye_frames: Sequence[tuple[Field, Field, float]],
) -> NDArray[np.float32]:
    """Compute float32-rounded skin vertex coordinates identically to ``cat_skin.pose_skin``."""
    on_head = head[:, None] > 0.5
    sunk = np.where(
        on_head,
        (drowsy_points(skull, pose.drowsy, pose.close, frames=eye_frames) - skull) * HEAD_GROW,
        0.0,
    )
    place, _, _, _ = apply_pose(pose, stand + sunk, flow, tail, head, edges)
    return np.asarray(place, dtype=np.float32)


def _partition_ranges(total: int, workers: int) -> list[tuple[int, int]]:
    base, extra = divmod(total, workers)
    ranges: list[tuple[int, int]] = []
    start = 0
    for idx in range(workers):
        end = start + base + (1 if idx < extra else 0)
        if end > start:
            ranges.append((start, end))
        start = end
    return ranges


def _terminate_remaining(procs: Sequence[subprocess.Popen[bytes]]) -> None:
    for proc in procs:
        if proc.poll() is None:
            proc.terminate()
    for proc in procs:
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5.0)


def _run_worker_slice(work_dir: Path, worker_idx: int, start: int, end: int) -> None:
    with np.load(work_dir / "inputs.npz") as data:
        stand: Field = np.asarray(data["stand"], dtype=np.float64)
        skull: Field = np.asarray(data["skull"], dtype=np.float64)
        flow: Field = np.asarray(data["flow"], dtype=np.float64)
        head: Field = np.asarray(data["head"], dtype=np.float64)
        tail: Field = np.asarray(data["tail"], dtype=np.float64)
        edges: IntField = np.asarray(data["edges"], dtype=np.intp)
    with (work_dir / "poses.pkl").open("rb") as fh:
        payload: tuple[list[Pose], list[tuple[Field, Field, float]]] = pickle.load(fh)
    poses, eye_frames = payload
    out = np.stack(
        [
            pose_skin_vertices(poses[idx], stand, skull, flow, head, tail, edges, eye_frames)
            for idx in range(start, end)
        ],
        axis=0,
    )
    np.save(work_dir / f"out_{worker_idx}.npy", out)


def _wait_for_workers(
    procs: Sequence[subprocess.Popen[bytes]],
    ranges: Sequence[tuple[int, int]],
    log_paths: Sequence[Path],
) -> None:
    done = [False] * len(procs)
    while not all(done):
        for w_idx, proc in enumerate(procs):
            if done[w_idx]:
                continue
            rc = proc.poll()
            if rc is None:
                continue
            done[w_idx] = True
            if rc != 0:
                _terminate_remaining(procs)
                start, end = ranges[w_idx]
                tail_txt = log_paths[w_idx].read_text(encoding="utf-8", errors="replace")[-800:]
                raise RuntimeError(
                    f"comb pose worker {w_idx} (frames {start}..{end}) "
                    f"exited with code {rc}: {tail_txt.strip()}"
                )
        if not all(done):
            time.sleep(_POLL_INTERVAL_S)


def _launch_workers(
    script_path: Path,
    work_dir: Path,
    ranges: Sequence[tuple[int, int]],
    child_env: dict[str, str],
) -> tuple[list[subprocess.Popen[bytes]], list[Path]]:
    procs: list[subprocess.Popen[bytes]] = []
    log_paths: list[Path] = []
    for w_idx, (start, end) in enumerate(ranges):
        log_path = work_dir / f"worker_{w_idx}.log"
        log_paths.append(log_path)
        with log_path.open("wb") as log_fh:
            proc = subprocess.Popen(
                [
                    sys.executable,
                    str(script_path),
                    str(work_dir),
                    str(w_idx),
                    str(start),
                    str(end),
                ],
                stdin=subprocess.DEVNULL,
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                env=child_env,
            )
        procs.append(proc)
    return procs, log_paths


def compute_posed_vertices(
    poses: Sequence[Pose],
    stand: Field,
    skull: Field,
    flow: Field,
    head: Field,
    tail: Field,
    edges: IntField,
    eye_frames: Sequence[tuple[Field, Field, float]],
    *,
    max_workers: int | None = None,
    worker_script: Path | None = None,
) -> list[NDArray[np.float32]]:
    """Compute float32 skin vertices for ``poses`` in order across isolated subprocess workers."""
    if not poses:
        raise ValueError("poses must be non-empty")
    cap = COMB_MAX_WORKERS if max_workers is None else max_workers
    workers = resolve_comb_workers(len(poses), max_workers=cap)
    eye_list = [
        (np.asarray(f, dtype=np.float64), np.asarray(c, dtype=np.float64), float(r))
        for f, c, r in eye_frames
    ]
    if workers <= 1:
        return [
            pose_skin_vertices(pose, stand, skull, flow, head, tail, edges, eye_list)
            for pose in poses
        ]

    script_path = Path(__file__).resolve() if worker_script is None else worker_script
    studio_dir = str(Path(__file__).resolve().parent)
    child_env = dict(os.environ)
    child_env["OMP_NUM_THREADS"] = "1"
    child_env["OPENBLAS_NUM_THREADS"] = "1"
    child_env["MKL_NUM_THREADS"] = "1"
    prev_py = child_env.get("PYTHONPATH", "")
    child_env["PYTHONPATH"] = f"{studio_dir}{os.pathsep}{prev_py}" if prev_py else studio_dir

    ranges = _partition_ranges(len(poses), workers)
    with tempfile.TemporaryDirectory(prefix="cat-comb-") as tmp:
        work_dir = Path(tmp)
        np.savez(
            work_dir / "inputs.npz",
            stand=np.ascontiguousarray(stand, dtype=np.float64),
            skull=np.ascontiguousarray(skull, dtype=np.float64),
            flow=np.ascontiguousarray(flow, dtype=np.float64),
            head=np.ascontiguousarray(head, dtype=np.float64),
            tail=np.ascontiguousarray(tail, dtype=np.float64),
            edges=np.ascontiguousarray(edges, dtype=np.intp),
        )
        with (work_dir / "poses.pkl").open("wb") as fh:
            pickle.dump((list(poses), eye_list), fh, protocol=pickle.HIGHEST_PROTOCOL)

        procs: list[subprocess.Popen[bytes]] = []
        try:
            procs, log_paths = _launch_workers(script_path, work_dir, ranges, child_env)
            _wait_for_workers(procs, ranges, log_paths)
        except BaseException:
            _terminate_remaining(procs)
            raise

        results: list[NDArray[np.float32]] = []
        for w_idx in range(len(ranges)):
            arr = np.load(work_dir / f"out_{w_idx}.npy")
            for row in range(arr.shape[0]):
                results.append(np.asarray(arr[row], dtype=np.float32))
        return results


def main(argv: Sequence[str]) -> int:
    """CLI entrypoint for one isolated pose worker slice."""
    if len(argv) != 4:
        raise ValueError("expected <work_dir> <worker_idx> <start> <end>")
    studio_dir = str(Path(__file__).resolve().parent)
    if studio_dir not in sys.path:
        sys.path.insert(0, studio_dir)
    _run_worker_slice(Path(argv[0]), int(argv[1]), int(argv[2]), int(argv[3]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

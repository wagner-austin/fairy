"""Render a bounded, resumable range of Parker's clip frames in one kept-in-memory room.

Refuses before building if the live cat Blender code digest disagrees with ``build-record.json``
or if a comb-gated clip lacks a matching passing ``comb-gate.json``. Writes each frame's AgX PNG
and multilayer light-group EXR atomically with its JSON record last, and never logs private paths.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import bpy
import numpy as np


def parse_args() -> argparse.Namespace:
    """Read CLI arguments after Blender's ``--``."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--clip", required=True, help="clip name from cat_motion.CLIPS")
    parser.add_argument("--out", type=Path, required=True, help="output directory for the clip")
    parser.add_argument("--start", type=int, default=0, help="first frame index (inclusive)")
    parser.add_argument("--end", type=int, default=None, help="last frame index (exclusive)")
    parser.add_argument("--max-frames", type=int, default=None, help="maximum frames in this run")
    parser.add_argument(
        "--max-seconds", type=float, default=None, help="soft wall-clock budget in seconds"
    )
    parser.add_argument("--device", choices=("optix", "cuda"), default="optix")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--hairs", type=int, default=2_600_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--width", type=int, default=3840)
    parser.add_argument("--height", type=int, default=2160)
    parser.add_argument("--crop", default="", help="left,top,right,bottom override in pixels")
    parser.add_argument(
        "--comb-only",
        action="store_true",
        help="run the trunk comb-direction gate without rendering and write comb-gate.json",
    )
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.start < 0:
        parser.error("--start must be non-negative")
    if args.max_frames is not None and args.max_frames <= 0:
        parser.error("--max-frames must be positive")
    if args.max_seconds is not None and args.max_seconds <= 0:
        parser.error("--max-seconds must be positive")
    if args.samples <= 0 or args.hairs <= 0 or args.width <= 0 or args.height <= 0:
        parser.error("--samples, --hairs, --width, and --height must be positive")
    return args


def _resolve_crop(
    crop_arg: str, clip_name: str, width: int, height: int
) -> tuple[int, int, int, int]:
    from cat_motion import CLIP_BOXES, scale_crop

    if not crop_arg:
        return scale_crop(CLIP_BOXES[clip_name], width, height)
    parts = [int(v) for v in crop_arg.split(",")]
    if len(parts) != 4:
        raise ValueError(f"--crop must be left,top,right,bottom, got {crop_arg!r}")
    left, top, right, bottom = parts
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError(f"--crop {crop_arg} is outside {width}x{height}")
    return (left, top, right, bottom)


def _run_comb_only(
    clip_name: str,
    out_dir: Path,
    hairs: int,
    seed: int,
    provenance: dict[str, str],
) -> None:
    from cat_chair import build_pressed_pad
    from cat_comb import (
        CombFrame,
        comb_step_metrics,
        compute_posed_vertices,
        make_comb_frame,
        resolve_comb_workers,
    )
    from cat_comb_record import CombStepMetrics, build_comb_gate_record, write_comb_gate_record
    from cat_fold import (
        NeckFoldFrameMetrics,
        build_neck_fold_topology,
        measure_neck_fold_frame,
        neck_edge_lengths,
        summarize_neck_fold,
    )
    from cat_head import eye_centers, eye_frame
    from cat_model import prepare_cat
    from cat_motion import clip_by_name, room_camera
    from cat_pose import POSES, ROOT_POSE
    from cat_room import BOWL_CENTER
    from cat_roots import pose_hair_flow
    from cat_skin import normals, points, pose_skin

    poses = clip_by_name(clip_name)
    cam = room_camera()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    session = prepare_cat(hairs, seed)
    roots = session.roots
    rows = roots.rows
    trunk_mask = np.asarray(
        ((1.0 - session.rest.head) * (1.0 - session.rest.leg) * (1.0 - session.rest.tail))[rows]
        > 0.5,
        dtype=np.bool_,
    )
    trunk_pick = roots.tri[trunk_mask]
    active_tris = np.unique(roots.tri)

    # Build the exact solid pressed pad backing (zero fleece pile) for real-camera occlusion.
    ref_skin = pose_skin(session.rest, POSES[ROOT_POSE])
    pad_obj = build_pressed_pad(ref_skin.obj, cam.seat, BOWL_CENTER)
    pad_pts_local = points(pad_obj) - np.array(cam.seat, dtype=np.float64)
    pad_mesh = pad_obj.data
    pad_mesh.calc_loop_triangles()
    pad_tv = np.empty(len(pad_mesh.loop_triangles) * 3, dtype=np.int32)
    pad_mesh.loop_triangles.foreach_get("vertices", pad_tv)
    pad_tris = pad_tv.reshape(-1, 3).astype(np.intp)
    pad_occluders = ((pad_pts_local, pad_tris),)

    neck_topology = build_neck_fold_topology(
        session.rest.stand,
        roots.triangles,
        session.rest.edges.astype(np.intp),
        session.rest.head,
        session.rest.tail,
    )
    if any(pose.lying is None for pose in poses):
        raise ValueError(f"comb-gated clip {clip_name!r} must contain only lying poses")
    eye_frames = [
        (np.array(eye_frame(side)), np.array(center), radius)
        for side, (center, radius) in zip((-1.0, 1.0), eye_centers(), strict=True)
    ]
    workers = resolve_comb_workers(len(poses))
    t_pose_all = time.monotonic()
    posed_coords = compute_posed_vertices(
        poses,
        session.rest.stand,
        session.rest.skull,
        session.rest.flow,
        session.rest.head,
        session.rest.tail,
        session.rest.edges.astype(np.intp),
        eye_frames,
    )
    print(
        f"COMB_POSES_DONE clip={clip_name} frames={len(poses)} workers={workers} "
        f"seconds={time.monotonic() - t_pose_all:.2f}",
        flush=True,
    )
    ref_neck_edges = np.empty(0, dtype=np.float64)
    neck_frames: list[NeckFoldFrameMetrics] = []
    prev_frame: CombFrame | None = None
    ref_tri_areas = np.empty(0, dtype=np.float64)
    steps: list[CombStepMetrics] = []
    for idx, (pose, coords_f32) in enumerate(zip(poses, posed_coords, strict=True)):
        t0 = time.monotonic()
        session.rest.obj.data.vertices.foreach_set("co", coords_f32.ravel())
        session.rest.obj.data.update()
        p_now = points(session.rest.obj)
        n_now = normals(session.rest.obj)
        hair_flow = pose_hair_flow(ref_skin, p_now, roots, pose)
        curr_frame = make_comb_frame(
            p_now,
            n_now,
            roots.triangles,
            roots.tri,
            roots.bary,
            hair_flow,
            trunk_mask,
            camera=cam,
            hair_lengths=roots.len_fac,
            occluders=pad_occluders,
        )
        if idx == 0:
            ref_tri_areas = curr_frame.tri_areas
            ref_neck_edges = neck_edge_lengths(p_now, neck_topology)
        neck_frames.append(
            measure_neck_fold_frame(
                idx,
                p_now,
                curr_frame.tri_normals,
                curr_frame.tri_seen,
                curr_frame.vert_seen,
                neck_topology,
                ref_neck_edges,
            )
        )
        if prev_frame is not None:
            steps.append(
                comb_step_metrics(
                    idx - 1,
                    idx,
                    prev_frame,
                    curr_frame,
                    ref_tri_areas,
                    trunk_pick,
                    active_tris,
                )
            )
        prev_frame = curr_frame
        print(
            f"COMB_POSE clip={clip_name} frame={idx} seconds={time.monotonic() - t0:.2f}",
            flush=True,
        )

    neck_summary = summarize_neck_fold(neck_frames)
    record = build_comb_gate_record(
        clip_name,
        steps,
        cat_code_sha256=provenance["cat_code_sha256"],
        hairs=hairs,
        seed=seed,
        commit=provenance["commit"],
        camera_name=cam.name,
        neck_fold=neck_summary,
    )
    gate_path = write_comb_gate_record(out_dir, record)
    print(
        "COMB_GATE",
        json.dumps(
            {
                "clip": clip_name,
                "camera": record["camera"],
                "passed": record["passed"],
                "max_seen_fraction": record["max_seen_fraction"],
                "max_total_fraction": record["max_total_fraction"],
                "threshold": record["threshold"],
                "first_seen_trunk_hairs": record["first_seen_trunk_hairs"],
                "min_seen_trunk_hairs": record["min_seen_trunk_hairs"],
                "first_seen_active_triangles": record["first_seen_active_triangles"],
                "min_seen_active_triangles": record["min_seen_active_triangles"],
                "flipped_triangles_seen": record["flipped_triangles_seen"],
                "flipped_triangles_unseen": record["flipped_triangles_unseen"],
                "collapsed_triangles_seen": record["collapsed_triangles_seen"],
                "collapsed_triangles_unseen": record["collapsed_triangles_unseen"],
                "min_seen_normal_dot": record["min_seen_normal_dot"],
                "min_seen_area_ratio": record["min_seen_area_ratio"],
                "neck_fold": neck_summary,
                "path": str(gate_path),
            }
        ),
    )
    if not record["passed"]:
        raise RuntimeError(
            f"comb gate failed for clip {clip_name!r}: "
            f"max_seen_fraction={record['max_seen_fraction']:.6f} "
            f"(limit {record['threshold']:.6f}), "
            f"seen_hairs={record['min_seen_trunk_hairs']}/{record['first_seen_trunk_hairs']}, "
            f"seen_tris={record['min_seen_active_triangles']}/"
            f"{record['first_seen_active_triangles']}, "
            f"flipped_seen={record['flipped_triangles_seen']}, "
            f"collapsed_seen={record['collapsed_triangles_seen']}, "
            f"neck_squeeze={neck_summary['min_seen_neck_squeeze']:.4f} "
            f"(limit {neck_summary['min_neck_squeeze_limit']:.4f}), "
            f"neck_turned_seen={neck_summary['turned_neck_pairs_seen']}"
        )


def _render_frame_and_save(
    scene: bpy.types.Scene,
    png_tmp: Path,
    exr_tmp: Path,
    png_path: Path,
    exr_path: Path,
    groups: tuple[str, ...],
) -> None:
    """Render once, save AgX PNG and multipart light-group EXR, verify passes, then promote.

    Saves both temporary files from the active ``Render Result`` and verifies ``exr_tmp`` holds
    ``Combined`` and every light group in ``groups`` before calling ``os.replace`` on either
    file, so previously finished frames stay intact if verification fails.
    """
    from cat_clip_state import require_exr_lightgroups

    bpy.ops.render.render(write_still=False)
    result_img = bpy.data.images["Render Result"]
    settings = scene.render.image_settings

    settings.media_type = "IMAGE"
    settings.file_format = "PNG"
    settings.color_mode = "RGBA"
    settings.color_depth = "8"
    result_img.save_render(str(png_tmp), scene=scene)

    settings.media_type = "MULTI_LAYER_IMAGE"
    settings.file_format = "OPEN_EXR_MULTILAYER"
    settings.color_mode = "RGBA"
    settings.color_depth = "16"
    settings.exr_codec = "ZIP"
    result_img.save_render(str(exr_tmp), scene=scene)

    settings.media_type = "IMAGE"
    settings.file_format = "PNG"

    require_exr_lightgroups(exr_tmp, groups)
    os.replace(png_tmp, png_path)
    os.replace(exr_tmp, exr_path)


def _write_clip_summary(
    out_dir: Path,
    clip_name: str,
    total_frames: int,
    crop: list[int],
    args: argparse.Namespace,
    provenance: dict[str, str],
    completed: list[int],
) -> None:
    from cat_clip_state import atomic_write_text

    summary = {
        **provenance,
        "blender": bpy.app.version_string,
        "clip": clip_name,
        "total_frames": total_frames,
        "completed_frames": sorted(completed),
        "samples": args.samples,
        "seed": args.seed,
        "hairs": args.hairs,
        "width": args.width,
        "height": args.height,
        "crop": crop,
    }
    atomic_write_text(out_dir / "clip.json", json.dumps(summary, indent=2) + "\n")


def main() -> None:
    """Validate digest/comb gate, render unfinished clip frames in one room, and record each."""
    studio_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(studio_dir))
    from bear_studio import setup_studio
    from cat_clip_state import (
        atomic_write_text,
        file_sha256,
        frame_paths,
        frame_tmp_paths,
        plan_clip_frames,
        read_proc_memory_bytes,
        should_stop_for_budget,
    )
    from cat_comb_record import require_passing_comb_gate
    from cat_markings import TONES
    from cat_model import prepare_cat
    from cat_motion import clip_by_name
    from cat_pose import POSES
    from cat_preview import _border
    from cat_room import GROUPS, dress_room, layer, rebind_cat
    from cat_sculpt import SHA256
    from cat_sources import DEFAULT_BUILD_RECORD, render_provenance, require_matching_cat_digest

    args = parse_args()
    # Fail closed BEFORE building skin or room if cat Blender sources differ from build-record.json.
    require_matching_cat_digest(studio_dir, DEFAULT_BUILD_RECORD)
    provenance = render_provenance(SHA256, TONES, studio_dir=studio_dir)

    poses = clip_by_name(args.clip)
    if args.comb_only:
        _run_comb_only(args.clip, args.out, args.hairs, args.seed, provenance)
        return

    end = len(poses) if args.end is None else args.end
    if not (0 <= args.start <= end <= len(poses)):
        raise ValueError(
            f"frame range [{args.start}, {end}) outside clip {args.clip!r} (0..{len(poses)})"
        )

    require_passing_comb_gate(
        args.out,
        args.clip,
        cat_code_sha256=provenance["cat_code_sha256"],
        hairs=args.hairs,
        seed=args.seed,
    )

    crop_box = _resolve_crop(args.crop, args.clip, args.width, args.height)
    crop_list = list(crop_box)
    crop_str = ",".join(str(v) for v in crop_box)
    args.out.mkdir(parents=True, exist_ok=True)

    base_key: dict[str, object] = {
        "clip": args.clip,
        "cat_code_sha256": provenance["cat_code_sha256"],
        "samples": args.samples,
        "crop": crop_list,
        "seed": args.seed,
        "hairs": args.hairs,
        "width": args.width,
        "height": args.height,
        "sculpt_sha256": provenance["sculpt_sha256"],
        "tones_sha256": provenance["tones_sha256"],
        "sources_sha256": provenance["sources_sha256"],
    }

    completed, pending = plan_clip_frames(
        args.out,
        len(poses),
        args.start,
        end,
        base_key,
        max_frames=args.max_frames,
    )

    if not pending:
        _write_clip_summary(args.out, args.clip, len(poses), crop_list, args, provenance, completed)
        print("CLIP_SKIPPED_ALL_DONE", json.dumps({"clip": args.clip, "completed": completed}))
        return

    run_start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_studio("black", args.height, args.samples, args.device)
    scene = bpy.context.scene
    scene.cycles.seed = args.seed
    scene.cycles.use_adaptive_sampling = False
    scene.render.resolution_x, scene.render.resolution_y = args.width, args.height

    with layer("seat"):
        session = prepare_cat(args.hairs, args.seed)
        resting_cat = session.build_pose(POSES["curled"])
    seat = dress_room(scene, resting_cat, args.seed)
    _border(scene, crop_str, args.width, args.height)
    if scene.cycles.device != "GPU" or scene.cycles.use_denoising:
        raise RuntimeError("the cat renders on a GPU without a denoiser")

    longest_frame_s = 0.0
    for idx in pending:
        elapsed_s = time.monotonic() - run_start
        if longest_frame_s > 0.0 and should_stop_for_budget(
            elapsed_s, longest_frame_s, args.max_seconds
        ):
            print(
                "CLIP_BUDGET_STOP",
                json.dumps(
                    {
                        "clip": args.clip,
                        "next_frame": idx,
                        "elapsed_seconds": round(elapsed_s, 3),
                        "longest_frame_seconds": round(longest_frame_s, 3),
                        "max_seconds": args.max_seconds,
                    }
                ),
            )
            break

        frame_start = time.monotonic()
        with layer("seat"):
            cat = session.build_pose(poses[idx])
        rebind_cat(scene, cat, seat)

        png_path, exr_path, json_path = frame_paths(args.out, idx)
        png_tmp, exr_tmp, _ = frame_tmp_paths(args.out, idx)
        _render_frame_and_save(scene, png_tmp, exr_tmp, png_path, exr_path, GROUPS)

        frame_seconds = time.monotonic() - frame_start
        longest_frame_s = max(longest_frame_s, frame_seconds)
        peak_mem_bytes, swap_bytes = read_proc_memory_bytes()
        frame_record: dict[str, object] = {
            **base_key,
            "frame": idx,
            "commit": provenance["commit"],
            "blender": bpy.app.version_string,
            "seconds": round(frame_seconds, 3),
            "peak_memory_bytes": peak_mem_bytes,
            "swap_bytes": swap_bytes,
            "png_sha256": file_sha256(png_path),
            "exr_sha256": file_sha256(exr_path),
        }
        atomic_write_text(json_path, json.dumps(frame_record, indent=2) + "\n")
        completed.append(idx)
        _write_clip_summary(args.out, args.clip, len(poses), crop_list, args, provenance, completed)
        print(
            "FRAME_RENDERED",
            json.dumps(
                {
                    "clip": args.clip,
                    "frame": idx,
                    "seconds": frame_record["seconds"],
                    "peak_memory_bytes": peak_mem_bytes,
                    "swap_bytes": swap_bytes,
                    "png_sha256": frame_record["png_sha256"],
                }
            ),
        )


if __name__ == "__main__":
    main()

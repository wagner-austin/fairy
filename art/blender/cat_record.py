"""Build the cat without rendering and record counts, object names, hashes and means."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np


def _object_summary(obj: bpy.types.Object) -> dict[str, int | str]:
    """Count vertices or curve points for one scene object."""
    if obj.type == "MESH":
        return {
            "type": "MESH",
            "points": len(obj.data.vertices),
            "polygons": len(obj.data.polygons),
        }
    if obj.type == "CURVES":
        return {
            "type": "CURVES",
            "curves": len(obj.data.curves),
            "points": len(obj.data.points),
        }
    if obj.type == "CURVE":
        points = sum(len(spline.points) for spline in obj.data.splines)
        return {"type": "CURVE", "splines": len(obj.data.splines), "points": points}
    return {"type": str(obj.type)}


def _digest_f32(array: np.ndarray) -> str:
    """SHA-256 of an array serialized as contiguous little-endian float32."""
    raw = np.ascontiguousarray(array, dtype="<f4")
    return hashlib.sha256(raw.tobytes()).hexdigest()


def _mean_xyz(array: np.ndarray) -> list[float]:
    """Mean (x, y, z) in float64 rounded to full IEEE-754 representation."""
    flat = array.reshape(-1, 3).astype(np.float64)
    return [float(value) for value in flat.mean(axis=0)]


def record_stance(stance: str, hairs: int, seed: int) -> dict[str, object]:
    """Build ``stance`` in a clean Blender scene without rendering and hash its geometry."""
    from cat_model import build_cat

    bpy.ops.wm.read_factory_settings(use_empty=True)
    cat = build_cat(stance, hairs, seed)
    children = sorted(cat.children, key=lambda item: item.name)
    by_name = {part.name: part for part in children}
    if "Cat skin" not in by_name or "Cat coat" not in by_name:
        raise RuntimeError(f"{stance}: expected Cat skin and Cat coat, got {sorted(by_name)}")

    skin_obj = by_name["Cat skin"]
    skin_count = len(skin_obj.data.vertices)
    skin_pts = np.empty(skin_count * 3, dtype=np.float32)
    skin_obj.data.vertices.foreach_get("co", skin_pts)
    skin_pts = skin_pts.reshape(skin_count, 3)

    coat_obj = by_name["Cat coat"]
    coat_data = coat_obj.data
    hair_count = len(coat_data.curves)
    total_hair_points = len(coat_data.points)
    if hair_count <= 0 or total_hair_points % hair_count != 0:
        raise RuntimeError(
            f"{stance}: irregular Cat coat curves={hair_count} points={total_hair_points}"
        )
    points_per_hair = total_hair_points // hair_count
    hair_pts = np.empty(total_hair_points * 3, dtype=np.float32)
    coat_data.attributes["position"].data.foreach_get("vector", hair_pts)
    hair_pts = hair_pts.reshape(hair_count, points_per_hair, 3)
    root_pts = hair_pts[:, 0, :]

    return {
        "stance": stance,
        "object_names": [part.name for part in children],
        "objects": {part.name: _object_summary(part) for part in children},
        "skin_points_count": skin_count,
        "skin_polygons_count": len(skin_obj.data.polygons),
        "skin_points_sha256": _digest_f32(skin_pts),
        "skin_points_mean": _mean_xyz(skin_pts),
        "hair_count": hair_count,
        "hair_points_per_strand": points_per_hair,
        "hair_points_count": total_hair_points,
        "root_array_sha256": _digest_f32(root_pts),
        "root_array_mean": _mean_xyz(root_pts),
        "hair_points_sha256": _digest_f32(hair_pts),
        "hair_points_mean": _mean_xyz(hair_pts),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--studio",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Directory holding cat_model.py and its modules.",
    )
    parser.add_argument("--stances", default="facing,curled")
    parser.add_argument("--hairs", type=int, default=2_600_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])


def main() -> None:
    """Run build-only pose measurements and write JSON output."""
    args = _parse_args()
    sys.path.insert(0, str(args.studio.resolve()))
    from cat_markings import TONES
    from cat_sculpt import SHA256

    poses: dict[str, dict[str, object]] = {}
    for stance in args.stances.split(","):
        poses[stance] = record_stance(stance, args.hairs, args.seed)
    payload = {
        "blender": bpy.app.version_string,
        "hairs": args.hairs,
        "seed": args.seed,
        "sculpt_sha256": SHA256,
        "tones_sha256": TONES,
        "poses": poses,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print("RECORDED", json.dumps({k: v["root_array_sha256"] for k, v in poses.items()}))


if __name__ == "__main__":
    main()

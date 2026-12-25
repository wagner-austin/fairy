"""Build the cat without rendering and record counts, object names, hashes and checks."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import bpy
import numpy as np

if TYPE_CHECKING:
    from cat_model import CatSession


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


def _digest_i32(array: np.ndarray) -> str:
    """SHA-256 of an integer array serialized as contiguous little-endian int32."""
    raw = np.ascontiguousarray(array, dtype="<i4")
    return hashlib.sha256(raw.tobytes()).hexdigest()


def _mean_xyz(array: np.ndarray) -> list[float]:
    """Mean (x, y, z) in float64 rounded to full IEEE-754 representation."""
    flat = array.reshape(-1, 3).astype(np.float64)
    return [float(value) for value in flat.mean(axis=0)]


def verify_bear_rng_parity(seed: int = 7) -> dict[str, bool | int]:
    """Compare ``bear_groom.Groom`` and ``cat_fields.draw_roots_from_rng`` on one synthetic mesh."""
    from bear_groom import Groom
    from bear_mesh import H
    from cat_fields import draw_roots_from_rng, place_roots

    bpy.ops.wm.read_factory_settings(use_empty=True)
    verts = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.04, 0.0, 0.0],
            [0.0, 0.04, 0.0],
            [0.04, 0.04, 0.008],
            [0.08, 0.015, 0.004],
        ],
        dtype=np.float64,
    )
    faces = [(0, 1, 2), (1, 3, 2), (1, 4, 3)]
    mesh = bpy.data.meshes.new("ParityMesh")
    mesh.from_pydata(verts.tolist(), [], faces)
    mesh.uv_layers.new(name="UVMap")
    mesh.update()
    obj = bpy.data.objects.new("ParityMesh", mesh)
    bpy.context.collection.objects.link(obj)

    mask = np.array([1.0, 0.8, 1.2, 0.6, 1.4], dtype=np.float64)
    lengths_arr = np.full(len(verts), 0.015, dtype=np.float64)
    count = 500
    groom = Groom(obj, {"P": verts / H, "mask": mask, "length": lengths_arr}, count, seed=seed)

    mesh.calc_loop_triangles()
    nt = len(mesh.loop_triangles)
    tv = np.empty(nt * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tv)
    tv_idx = tv.reshape(nt, 3).astype(np.intp)
    nrm = np.empty(len(verts) * 3, dtype=np.float64)
    mesh.vertex_normals.foreach_get("vector", nrm)
    nrm = nrm.reshape(len(verts), 3)

    rng = np.random.default_rng(seed)
    tri, bary = draw_roots_from_rng(verts, tv_idx, count, rng, mask)
    cat_root, _ = place_roots(verts, nrm, tv_idx, tri, bary)
    a, b, c = verts[tv_idx[:, 0]], verts[tv_idx[:, 1]], verts[tv_idx[:, 2]]
    area = float((0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)).sum())
    ng = int(area / (0.0085 * H) ** 2)
    cat_guide = rng.choice(count, size=ng, replace=False)
    cat_rnd = rng.random(count)
    roots_equal = bool(np.allclose(groom.root, cat_root, atol=1e-12, rtol=0.0))
    guides_equal = bool(np.array_equal(groom.guide, cat_guide))
    rnd_equal = bool(np.array_equal(groom.rnd, cat_rnd))
    if not (roots_equal and guides_equal and rnd_equal):
        raise RuntimeError(
            f"Bear/Cat RNG parity failed: roots={roots_equal} guides={guides_equal} rnd={rnd_equal}"
        )
    return {
        "strands": count,
        "roots_equal": roots_equal,
        "guides_equal": guides_equal,
        "rnd_equal": rnd_equal,
    }


def _measure_pose(
    session: CatSession,
    rest_obj: bpy.types.Object,
    stance: str,
    *,
    fade_partners: bool,
    check_hair_bound: bool,
) -> tuple[dict[str, object], bool, str | None]:
    """Build one pose on ``session`` and return ``(summary, reused_skin, bound_error)``."""
    metrics: dict[str, int | float] = {}
    cat = session.build_pose(stance, fade_partners=fade_partners, metrics=metrics)
    children = sorted(cat.children, key=lambda item: item.name)
    by_name = {part.name: part for part in children}
    if "Cat skin" not in by_name or "Cat coat" not in by_name:
        raise RuntimeError(f"{stance}: expected Cat skin and Cat coat, got {sorted(by_name)}")

    skin_obj = by_name["Cat skin"]
    reused_skin = skin_obj is rest_obj
    skin_count = len(skin_obj.data.vertices)
    skin_pts = np.empty(skin_count * 3, dtype=np.float32)
    skin_obj.data.vertices.foreach_get("co", skin_pts)
    skin_pts = skin_pts.reshape(skin_count, 3)

    coat_data = by_name["Cat coat"].data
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

    # Verify the Blender curves' written roots sit on the fixed (triangles[tri], bary).
    expected_roots = (
        skin_pts[session.roots.triangles[session.roots.tri]].astype(np.float64)
        * session.roots.bary[:, :, None]
    ).sum(axis=1)
    root_placement_max_err = float(
        np.linalg.norm(root_pts.astype(np.float64) - expected_roots, axis=1).max()
    )
    if root_placement_max_err > 1e-5:
        raise RuntimeError(
            f"{stance}: coat roots drifted from fixed triangles/weights "
            f"(max err {root_placement_max_err:.3e} m)"
        )

    bound_error: str | None = None
    if check_hair_bound and int(metrics.get("over_bound_hairs", 0)) > 0:
        bound_error = (
            f"{stance}: {metrics['over_bound_hairs']} hairs exceed length bound "
            f"(longest chord {metrics['longest_chord_m']:.5f} m, "
            f"worst {metrics['worst_chord_m']:.5f} m > "
            f"allowed {metrics['max_allowed_chord_m']:.5f} m)"
        )

    summary: dict[str, object] = {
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
        "hair_tri_index_sha256": _digest_i32(session.roots.tri),
        "hair_triangles_sha256": _digest_i32(session.roots.triangles[session.roots.tri]),
        "hair_weights_sha256": _digest_f32(session.roots.bary),
        "root_placement_max_err_m": root_placement_max_err,
        **metrics,
    }
    return summary, reused_skin, bound_error


def _check_rows_on_own_triangles(session: CatSession) -> tuple[bool, float]:
    """Verify every hair's ``rows`` vertex belongs to its own triangle within 3 mm standing."""
    tri_v = session.roots.triangles[session.roots.tri]
    rows_in_own_triangle = bool((session.roots.rows[:, None] == tri_v).any(axis=1).all())
    stand_root = (session.rest.stand[tri_v] * session.roots.bary[:, :, None]).sum(axis=1)
    max_rows_stand_dist_m = float(
        np.linalg.norm(session.rest.stand[session.roots.rows] - stand_root, axis=1).max()
    )
    if not rows_in_own_triangle or max_rows_stand_dist_m > 0.003:
        raise RuntimeError(
            f"rows vertex left own triangle: in_own={rows_in_own_triangle} "
            f"max_stand_dist={max_rows_stand_dist_m:.5f} m"
        )
    return rows_in_own_triangle, max_rows_stand_dist_m


def record_stances(
    stances: list[str],
    hairs: int,
    seed: int,
    *,
    fade_partners: bool = True,
    check_hair_bound: bool = True,
) -> dict[str, object]:
    """Build every stance in ``stances`` from one skin and one root atlas in a single run."""
    from cat_model import prepare_cat
    from cat_pose import pose_by_name

    if not stances:
        raise ValueError("at least one pose name is required")
    for stance in stances:
        pose_by_name(stance)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    session = prepare_cat(hairs, seed)
    rest_obj = session.rest.obj
    tri_index_sha = _digest_i32(session.roots.tri)
    triangles_sha = _digest_i32(session.roots.triangles[session.roots.tri])
    weights_sha = _digest_f32(session.roots.bary)

    poses: dict[str, dict[str, object]] = {}
    one_skin_reused = True
    bound_errors: list[str] = []

    for stance in stances:
        summary, reused_skin, bound_error = _measure_pose(
            session,
            rest_obj,
            stance,
            fade_partners=fade_partners,
            check_hair_bound=check_hair_bound,
        )
        one_skin_reused = one_skin_reused and reused_skin
        if bound_error is not None:
            bound_errors.append(bound_error)
        poses[stance] = summary

    roots_equal_across_poses = all(
        row["hair_tri_index_sha256"] == tri_index_sha
        and row["hair_triangles_sha256"] == triangles_sha
        and row["hair_weights_sha256"] == weights_sha
        for row in poses.values()
    )
    if not roots_equal_across_poses:
        raise RuntimeError("hair triangle or weight arrays differed across poses")
    if not one_skin_reused:
        raise RuntimeError("expected one Cat skin object reused across all poses")

    rows_in_own_triangle, max_rows_stand_dist_m = _check_rows_on_own_triangles(session)
    return {
        "root_pose": session.roots.pose_name,
        "one_skin_reused": one_skin_reused,
        "roots_equal_across_poses": roots_equal_across_poses,
        "rows_in_own_triangle": rows_in_own_triangle,
        "max_rows_stand_dist_m": max_rows_stand_dist_m,
        "hair_curves_blocks_after_run": len(bpy.data.hair_curves),
        "mesh_blocks_after_run": len(bpy.data.meshes),
        "curve_blocks_after_run": len(bpy.data.curves),
        "material_blocks_after_run": len(bpy.data.materials),
        "fade_partners": fade_partners,
        "bound_errors": bound_errors,
        "poses": poses,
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
    parser.add_argument("--no-partner-fade", action="store_true")
    parser.add_argument("--verify-bear-rng", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])


def main() -> None:
    """Run build-only pose measurements from one skin and write JSON output."""
    args = _parse_args()
    sys.path.insert(0, str(args.studio.resolve()))
    from cat_markings import TONES
    from cat_sculpt import SHA256

    stances = [s for s in args.stances.split(",") if s]
    recorded = record_stances(
        stances,
        args.hairs,
        args.seed,
        fade_partners=not args.no_partner_fade,
        check_hair_bound=True,
    )
    payload: dict[str, object] = {
        "blender": bpy.app.version_string,
        "hairs": args.hairs,
        "seed": args.seed,
        "sculpt_sha256": SHA256,
        "tones_sha256": TONES,
        **recorded,
    }
    if args.verify_bear_rng:
        payload["bear_rng_parity"] = verify_bear_rng_parity(args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    poses = recorded["poses"]
    if not isinstance(poses, dict):
        raise RuntimeError("recorded poses payload is not a mapping")
    print("RECORDED", json.dumps({k: v["root_array_sha256"] for k, v in poses.items()}))
    bound_errors = recorded["bound_errors"]
    if isinstance(bound_errors, list) and bound_errors:
        raise RuntimeError("; ".join(str(err) for err in bound_errors))


if __name__ == "__main__":
    main()

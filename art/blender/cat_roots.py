"""Fixed follicle atlas drawn once on ``ROOT_POSE`` and reused across every cat pose."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np
from bear_mesh import H
from cat_fibres import nearest
from cat_fields import (
    BoolField,
    Field,
    IntField,
    draw_roots_from_rng,
    encode_triangle_flow,
    near_mean,
    place_roots,
    ramp,
    transport_triangle_flow,
    unit,
    waves,
)
from cat_head import ear_place, tear_duct
from cat_markings import bare, inner_ear, lengths
from cat_nose import leather
from cat_pose import POSES, ROOT_POSE, Pose
from cat_skin import RestSkin, Skin, areas, normals, points, pose_skin
from mathutils import Vector
from mathutils.kdtree import KDTree

GUIDE_GAP: Final[float] = 0.0085 * H  # metres between clump guides
WISP: Final[float] = 0.0019  # metres between the tips that neighbouring hairs share


@dataclass(frozen=True)
class CoatRoots:
    """Follicles, guides, wisps and RNG draws sampled once on ``ROOT_POSE``."""

    pose_name: str
    triangles: IntField  # (nt, 3) loop-triangle vertex indices frozen in ROOT_POSE
    tri: IntField  # (n,) triangle index per hair
    bary: Field  # (n, 3) barycentric weights per hair
    ref_root: Field  # (n, 3) root positions in ROOT_POSE
    ref_flow: Field  # (nv, 3) smoothed coat growth in ROOT_POSE
    ref_flow_local: Field  # (n, 3) ref_flow[rows] in each hair's ROOT_POSE triangle frame
    surface_area: float
    guide: IntField  # (ng,) guide hair indices
    clump: IntField  # (n,) nearest guide index per hair in ROOT_POSE
    guide_ref_dist: Field  # (n,) root-to-guide distance in ROOT_POSE
    guide_limit: Field  # (n,) per-hair fade start max(guide_ref_dist, GUIDE_GAP)
    guide_max_dist: float
    wisps: IntField  # (nw,) wisp lead hair indices
    wisp: IntField  # (n,) nearest wisp lead index per hair in ROOT_POSE
    wisp_ref_dist: Field  # (n,) root-to-wisp-lead distance in ROOT_POSE
    wisp_limit: Field  # (n,) per-hair fade start max(wisp_ref_dist, WISP)
    wisp_max_dist: float
    rows: IntField  # (n,) nearest corner of hair's own triangle in ROOT_POSE
    len_fac: Field  # (n,) interpolated guard-hair length in metres
    rnd: Field
    clump_rnd: Field
    frizz_dir: Field
    stray: BoolField
    under: BoolField
    fan_pick: IntField  # (4200,) skin vertex indices for ear fans
    fan_jitter: Field  # (4200, 3) ear-fan direction jitter drawn on ROOT_POSE
    fan_size_raw: Field  # (4200,) ear-fan unclipped lengths drawn on ROOT_POSE
    tuft_pick: IntField  # (260,) skin vertex indices for ear furnishings
    tuft_jitter: Field  # (260, 3) ear-furnishing direction jitter drawn on ROOT_POSE
    tuft_size: Field  # (260,) ear-furnishing lengths drawn on ROOT_POSE
    seed: int

    @property
    def count(self) -> int:
        """Number of coat strands."""
        return len(self.tri)


def fold_smooth_flow(skin: Skin, p: Field, normal: Field) -> Field:
    """Blend trunk growth directions where a lying pose folds skin parts together."""
    flow = skin.flow
    if not skin.fold.any():
        return flow
    area = areas(skin.obj)
    trunk = (1 - skin.head) * (1 - skin.leg) * (1 - skin.tail)
    # So do the hairs' directions, or light would catch one side of the bend and not the other.
    combed = np.stack([near_mean(p, part, area * trunk, 0.030) for part in flow.T], axis=1)
    combed -= normal * (combed * normal).sum(axis=1, keepdims=True)
    return unit(flow + (unit(combed) - flow) * trunk[:, None])


def fold_smooth_shade(skin: Skin, p: Field, shade: Field) -> Field:
    """Blend markings where a lying pose folds skin parts together."""
    if not skin.fold.any():
        return shade
    # A fold brings markings side by side that lie apart when she stands: there they blend.
    area = areas(skin.obj)
    soft = np.clip(2.5 * near_mean(p, skin.fold, area, 0.016), 0, 1)
    soft *= (1 - skin.head) * (1 - skin.tail) * ramp(skin.stand[:, 2], 0.09, 0.15)
    return np.asarray(
        shade + (near_mean(p, shade, area * (1 - skin.tail), 0.016) - shade) * soft,
        dtype=np.float64,
    )


def pose_hair_flow(skin: Skin, p: Field, roots: CoatRoots, pose: Pose) -> Field:
    """Return per-hair 3D comb flow: stored at ``ROOT_POSE``, transported on lying poses,
    and ``skin.flow[roots.rows]`` on standing poses.
    """
    if pose == POSES[ROOT_POSE]:
        return roots.ref_flow[roots.rows]
    if pose.lying is not None:
        return transport_triangle_flow(p, roots.triangles, roots.tri, roots.ref_flow_local)
    return skin.flow[roots.rows]


def cup_field(skin: Skin, normal: Field) -> tuple[Field, Field]:
    """Raw and shaded inner-ear cup masks for ``skin``."""
    raw_cup = inner_ear(skin, normal)
    fold = np.clip(1 + 0.22 * waves(skin.skull, 51, 0.009), 0.4, 1.4)
    across, _ = ear_place(skin.skull)
    cup = raw_cup * fold * (0.25 + 0.75 * ramp(skin.skull[:, 2], 0.056, 0.086))
    # Warmest along the middle of the shell, where light falls through it.
    warm = np.exp(-(((across - 0.34) / 0.34) ** 2)) * ramp(skin.skull[:, 2], 0.066, 0.084)
    cup *= 0.22 + 0.78 * warm * ramp(skin.skull[:, 2], 0.106, 0.096)
    return raw_cup, cup


def draw_coat_roots(rest: RestSkin, count: int, seed: int) -> CoatRoots:
    """Pose ``rest`` to ``ROOT_POSE`` and draw all hair roots, guides and wisps once."""
    ref_skin = pose_skin(rest, POSES[ROOT_POSE])
    p_ref = points(ref_skin.obj)
    n_ref = normals(ref_skin.obj)
    size_ref = lengths(ref_skin)
    flow_ref = fold_smooth_flow(ref_skin, p_ref, n_ref)
    naked = bare(ref_skin)
    raw_cup, cup = cup_field(ref_skin, n_ref)
    duct = tear_duct(ref_skin.skull) * ref_skin.head
    dense = np.clip(0.0140 / size_ref, 0.85, 2.6)
    seen = (1 - naked) * (1 - raw_cup) * (1 - 0.15 * duct)
    seen *= 1 - leather(ref_skin.skull[:, 0], ref_skin.skull[:, 2]) * ramp(
        -ref_skin.skull[:, 1], 0.050, 0.056
    )
    mask = dense * np.where(naked > 0.5, 0, seen)

    mesh = ref_skin.obj.data
    mesh.calc_loop_triangles()
    nt = len(mesh.loop_triangles)
    tv = np.empty(nt * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tv)
    ref_tv = tv.reshape(nt, 3).astype(np.intp)

    rng = np.random.default_rng(seed)
    tri, bary = draw_roots_from_rng(p_ref, ref_tv, count, rng, mask)
    ref_root, _ = place_roots(p_ref, n_ref, ref_tv, tri, bary)
    a, b, c = p_ref[ref_tv[:, 0]], p_ref[ref_tv[:, 1]], p_ref[ref_tv[:, 2]]
    surface_area = float((0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)).sum())
    ng = int(surface_area / GUIDE_GAP**2)
    guide = np.asarray(rng.choice(count, size=ng, replace=False), dtype=np.intp)
    kd = KDTree(ng)
    for idx, guide_idx in enumerate(guide):
        kd.insert(Vector(ref_root[guide_idx]), idx)
    kd.balance()
    clump = np.fromiter(
        (kd.find(Vector(pt))[1] for pt in ref_root),
        dtype=np.intp,
        count=count,
    )
    rnd = np.asarray(rng.random(count), dtype=np.float64)
    clump_rnd = np.asarray(rng.random(ng), dtype=np.float64)
    _ = rng.uniform(0.58, 1.15, count)  # keep Bear RNG stream order before frizz_dir
    frizz_dir = unit(np.asarray(rng.normal(size=(count, 3)), dtype=np.float64))
    stray = np.asarray(rng.random(count) < 0.03, dtype=np.bool_)
    under = np.asarray(rng.random(count) < 0.55, dtype=np.bool_)

    wisp_count = int(surface_area / WISP**2)
    leads = np.asarray(
        np.random.default_rng(seed + 4).choice(count, size=wisp_count, replace=False), dtype=np.intp
    )
    wisp_rows = np.asarray(nearest(ref_root[leads], ref_root, 3 * WISP), dtype=np.intp)
    alone = np.flatnonzero(wisp_rows < 0)  # the few hairs inside an ear lead themselves
    wisp_rows[alone] = len(leads) + np.arange(len(alone))
    wisps = np.concatenate([leads, alone])

    guide_ref_dist = np.asarray(
        np.linalg.norm(ref_root[guide][clump] - ref_root, axis=1), dtype=np.float64
    )
    guide_limit = np.asarray(np.maximum(guide_ref_dist, GUIDE_GAP), dtype=np.float64)
    wisp_ref_dist = np.asarray(
        np.linalg.norm(ref_root[wisps][wisp_rows] - ref_root, axis=1), dtype=np.float64
    )
    wisp_limit = np.asarray(np.maximum(wisp_ref_dist, WISP), dtype=np.float64)
    # Pick the nearest corner of each hair's own triangle in ROOT_POSE so no fold can borrow
    # a vertex from another body part.
    tri_verts = ref_tv[tri]
    corner_dist = np.linalg.norm(p_ref[tri_verts] - ref_root[:, None, :], axis=2)
    rows = np.asarray(tri_verts[np.arange(count), np.argmin(corner_dist, axis=1)], dtype=np.intp)
    ref_flow_local = encode_triangle_flow(p_ref, ref_tv, tri, flow_ref[rows])
    len_fac = np.asarray((size_ref[tri_verts] * bary).sum(axis=1), dtype=np.float64)

    fan_rng = np.random.default_rng(seed + 22)
    across, height = ear_place(ref_skin.skull)
    fan_weight = (
        (raw_cup > 0.02) * (0.25 + 0.75 * ramp(across, 0.10, -0.55)) * ramp(height, 0.95, 0.70)
    )
    fan_weight *= ramp(across, 0.80, 0.60)
    fan_pick = np.asarray(
        fan_rng.choice(len(p_ref), 4200, p=fan_weight / fan_weight.sum()), dtype=np.intp
    )
    fan_jitter = np.asarray(fan_rng.normal(size=(len(fan_pick), 3)) * 0.13, dtype=np.float64)
    fan_size_raw = np.asarray(fan_rng.uniform(0.006, 0.013, len(fan_pick)), dtype=np.float64)

    tuft_rng = np.random.default_rng(seed + 21)
    side = np.abs(ref_skin.skull[:, 0])
    tuft_weight = cup * ramp(side, 0.044, 0.030) * ramp(ref_skin.skull[:, 2], 0.088, 0.070)
    tuft_pick = np.asarray(
        tuft_rng.choice(len(p_ref), 260, p=tuft_weight / tuft_weight.sum()), dtype=np.intp
    )
    tuft_jitter = np.asarray(tuft_rng.normal(size=(len(tuft_pick), 3)) * 0.16, dtype=np.float64)
    tuft_size = np.asarray(tuft_rng.uniform(0.010, 0.027, len(tuft_pick)), dtype=np.float64)

    return CoatRoots(
        pose_name=ROOT_POSE,
        triangles=ref_tv,
        tri=tri,
        bary=bary,
        ref_root=ref_root,
        ref_flow=flow_ref,
        ref_flow_local=ref_flow_local,
        surface_area=surface_area,
        guide=guide,
        clump=clump,
        guide_ref_dist=guide_ref_dist,
        guide_limit=guide_limit,
        guide_max_dist=float(guide_ref_dist.max()),
        wisps=wisps,
        wisp=wisp_rows,
        wisp_ref_dist=wisp_ref_dist,
        wisp_limit=wisp_limit,
        wisp_max_dist=float(wisp_ref_dist.max()),
        rows=rows,
        len_fac=len_fac,
        rnd=rnd,
        clump_rnd=clump_rnd,
        frizz_dir=frizz_dir,
        stray=stray,
        under=under,
        fan_pick=fan_pick,
        fan_jitter=fan_jitter,
        fan_size_raw=fan_size_raw,
        tuft_pick=tuft_pick,
        tuft_jitter=tuft_jitter,
        tuft_size=tuft_size,
        seed=seed,
    )


def measure_partner_gaps(roots: CoatRoots, posed_root: Field) -> dict[str, int | float]:
    """Count guide and wisp pairs whose distance in ``posed_root`` more than doubled."""
    guide_now = np.linalg.norm(posed_root[roots.guide][roots.clump] - posed_root, axis=1)
    wisp_now = np.linalg.norm(posed_root[roots.wisps][roots.wisp] - posed_root, axis=1)
    guide_doubled = guide_now > 2.0 * roots.guide_ref_dist
    wisp_doubled = wisp_now > 2.0 * roots.wisp_ref_dist
    return {
        "guide_doubled_count": int(guide_doubled.sum()),
        "guide_doubled_below_limit": int((guide_doubled & (guide_now <= roots.guide_limit)).sum()),
        "guide_ref_max_m": roots.guide_max_dist,
        "guide_now_max_m": float(guide_now.max()),
        "wisp_doubled_count": int(wisp_doubled.sum()),
        "wisp_doubled_below_limit": int((wisp_doubled & (wisp_now <= roots.wisp_limit)).sum()),
        "wisp_ref_max_m": roots.wisp_max_dist,
        "wisp_now_max_m": float(wisp_now.max()),
    }

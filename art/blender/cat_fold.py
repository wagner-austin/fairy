"""Pure-numpy camera-visible neck-chest skin squeeze and fold-turnover gate.

Runs beside the hair comb gate on every gated clip so no neck bend can pinch a sharp chest
crease or fold visible skin triangles back over their neighbours along the neck line.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, TypedDict

import numpy as np
from cat_fields import BoolField, Field, IntField, unit

#: Standing chest-to-neck axis direction (unnormalized ``(0, -0.90, 1.0)``).
NECK_AXIS: Final[tuple[float, float, float]] = (0.0, -0.90, 1.0)

#: Front neck-chest standing ROI bounds (excludes armpit crease at z~0.16, skull, and tail).
NECK_CHEST_MAX_Y: Final[float] = -0.09
NECK_CHEST_MIN_Z: Final[float] = 0.175
NECK_CHEST_MAX_HEAD: Final[float] = 0.5
NECK_CHEST_MAX_TAIL: Final[float] = 0.1

#: Minimum cosine alignment with ``NECK_AXIS`` for neck-line edges and adjacent face pairs.
NECK_EDGE_ALIGNMENT: Final[float] = 0.6
NECK_PAIR_ALIGNMENT: Final[float] = 0.5

#: Minimum allowed normal dot product between adjacent visible neck-line faces (``<= 0`` turned).
NECK_MIN_NORMAL_DOT: Final[float] = 0.0

#: Minimum allowed visible edge squeeze ratio ``L_now / L_f0`` along the neck line.
#: Guards against a sharp pale-over-dark collar-scar pinch across the ventral chest/neck
#: (unrepaired rigid-arm neck crank collapsed to 0.127 while smooth flexion stays above 0.16).
NECK_MIN_SQUEEZE: Final[float] = 0.16

#: Minimum posed height above seat contact (2.5x ``cat_pose._rested`` soft=0.006 m) for squeeze.
NECK_FLOOR_CLEARANCE_M: Final[float] = 0.015


@dataclass(frozen=True)
class NeckFoldTopology:
    """Standing neck-chest ROI edges and adjacent triangle pairs aligned with the neck line."""

    edges: IntField  # (m, 2) intp vertex pairs aligned with NECK_AXIS
    adj_t1: IntField  # (k,) intp first triangle index of adjacent neck-line pair
    adj_t2: IntField  # (k,) intp second triangle index of adjacent neck-line pair


class NeckFoldFrameMetrics(TypedDict):
    """Per-frame camera-visible neck-chest squeeze and face-turnover metrics."""

    frame: int
    seen_neck_edges: int
    seen_neck_pairs: int
    min_seen_neck_squeeze: float
    turned_neck_pairs_seen: int
    turned_neck_pairs_unseen: int
    min_seen_neck_pair_dot: float
    passed: bool


class NeckFoldSummary(TypedDict):
    """Clip-wide camera-visible neck-chest squeeze and fold-turnover verdict."""

    min_neck_squeeze_limit: float
    min_seen_neck_edges: int
    min_seen_neck_pairs: int
    min_seen_neck_squeeze: float
    turned_neck_pairs_seen: int
    turned_neck_pairs_unseen: int
    min_seen_neck_pair_dot: float
    passed: bool


def _neck_axis_unit() -> Field:
    vec = np.array(NECK_AXIS, dtype=np.float64)
    return np.asarray(vec / float(np.linalg.norm(vec)), dtype=np.float64)


def _neck_roi_edges(
    stand_points: Field, edges: IntField, roi_v: BoolField, axis: Field
) -> IntField:
    roi_edges = edges[roi_v[edges[:, 0]] & roi_v[edges[:, 1]]]
    if len(roi_edges) == 0:
        raise ValueError("neck-chest ROI selects zero standing edges")
    diff_e = stand_points[roi_edges[:, 1]] - stand_points[roi_edges[:, 0]]
    len_e = np.linalg.norm(diff_e, axis=1)
    valid_e = len_e > 1e-6
    roi_edges = roi_edges[valid_e]
    dir_e = diff_e[valid_e] / len_e[valid_e, None]
    along_e = np.abs(dir_e @ axis) > NECK_EDGE_ALIGNMENT
    neck_edges = np.asarray(roi_edges[along_e], dtype=np.intp)
    if len(neck_edges) == 0:
        raise ValueError("neck-chest ROI selects zero neck-aligned edges")
    return neck_edges


def _neck_roi_pairs(
    stand_points: Field, triangles: IntField, roi_v: BoolField, axis: Field
) -> tuple[IntField, IntField]:
    roi_tri = roi_v[triangles[:, 0]] & roi_v[triangles[:, 1]] & roi_v[triangles[:, 2]]
    roi_tidx = np.flatnonzero(roi_tri)
    if len(roi_tidx) < 2:
        raise ValueError("neck-chest ROI selects fewer than 2 triangles")
    stride = len(stand_points) + 1
    key_parts: list[IntField] = []
    tid_parts: list[IntField] = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        u = triangles[roi_tidx, a]
        v = triangles[roi_tidx, b]
        lo = np.minimum(u, v)
        hi = np.maximum(u, v)
        key_parts.append(np.asarray(lo * stride + hi, dtype=np.intp))
        tid_parts.append(roi_tidx)
    keys = np.concatenate(key_parts)
    tids = np.concatenate(tid_parts)
    order = np.argsort(keys, kind="mergesort")
    keys_s = keys[order]
    tids_s = tids[order]
    same = keys_s[:-1] == keys_s[1:]
    adj_t1 = tids_s[:-1][same]
    adj_t2 = tids_s[1:][same]
    if len(adj_t1) == 0:
        raise ValueError("neck-chest ROI selects zero adjacent triangle pairs")

    centroids = (
        stand_points[triangles[:, 0]]
        + stand_points[triangles[:, 1]]
        + stand_points[triangles[:, 2]]
    ) / 3.0
    pair_dir = unit(centroids[adj_t2] - centroids[adj_t1])
    along_p = np.abs(pair_dir @ axis) > NECK_PAIR_ALIGNMENT
    adj_t1 = np.asarray(adj_t1[along_p], dtype=np.intp)
    adj_t2 = np.asarray(adj_t2[along_p], dtype=np.intp)
    if len(adj_t1) == 0:
        raise ValueError("neck-chest ROI selects zero neck-aligned adjacent face pairs")
    return adj_t1, adj_t2


def build_neck_fold_topology(
    stand_points: Field,
    triangles: IntField,
    edges: IntField,
    head_share: Field,
    tail_share: Field,
) -> NeckFoldTopology:
    """Extract standing neck-chest edges and adjacent face pairs aligned with the neck line."""
    if stand_points.ndim != 2 or stand_points.shape[1] != 3:
        raise ValueError(f"stand_points must be (n, 3), got {stand_points.shape}")
    if len(head_share) != len(stand_points) or len(tail_share) != len(stand_points):
        raise ValueError("head_share and tail_share must match stand_points length")
    if triangles.ndim != 2 or triangles.shape[1] != 3:
        raise ValueError(f"triangles must be (nt, 3), got {triangles.shape}")
    if edges.ndim != 2 or edges.shape[1] != 2:
        raise ValueError(f"edges must be (ne, 2), got {edges.shape}")

    axis = _neck_axis_unit()
    roi_v = np.asarray(
        (stand_points[:, 1] < NECK_CHEST_MAX_Y)
        & (stand_points[:, 2] > NECK_CHEST_MIN_Z)
        & (head_share < NECK_CHEST_MAX_HEAD)
        & (tail_share < NECK_CHEST_MAX_TAIL),
        dtype=np.bool_,
    )
    neck_edges = _neck_roi_edges(stand_points, edges, roi_v, axis)
    adj_t1, adj_t2 = _neck_roi_pairs(stand_points, triangles, roi_v, axis)
    return NeckFoldTopology(edges=neck_edges, adj_t1=adj_t1, adj_t2=adj_t2)


def neck_edge_lengths(posed_points: Field, topology: NeckFoldTopology) -> Field:
    """Return posed lengths of every edge in ``topology.edges``."""
    return np.asarray(
        np.linalg.norm(
            posed_points[topology.edges[:, 1]] - posed_points[topology.edges[:, 0]],
            axis=1,
        ),
        dtype=np.float64,
    )


def measure_neck_fold_frame(
    frame: int,
    posed_points: Field,
    tri_normals: Field,
    tri_seen: BoolField,
    vert_seen: BoolField,
    topology: NeckFoldTopology,
    ref_edge_lengths: Field,
    *,
    min_squeeze: float = NECK_MIN_SQUEEZE,
) -> NeckFoldFrameMetrics:
    """Measure camera-visible neck-line squeeze and adjacent face turnover for one frame."""
    if len(ref_edge_lengths) != len(topology.edges):
        raise ValueError("ref_edge_lengths must match topology.edges length")
    if len(vert_seen) != len(posed_points):
        raise ValueError("vert_seen must match posed_points length")
    if len(tri_seen) != len(tri_normals):
        raise ValueError("tri_seen must match tri_normals length")

    edge_vis = (
        vert_seen[topology.edges[:, 0]]
        & vert_seen[topology.edges[:, 1]]
        & (posed_points[topology.edges[:, 0], 2] > NECK_FLOOR_CLEARANCE_M)
        & (posed_points[topology.edges[:, 1], 2] > NECK_FLOOR_CLEARANCE_M)
    )
    seen_edges = int(edge_vis.sum())
    if seen_edges > 0:
        now_len = neck_edge_lengths(posed_points, topology)
        ratios = now_len[edge_vis] / np.maximum(ref_edge_lengths[edge_vis], 1e-6)
        min_sq = float(ratios.min())
    else:
        min_sq = 0.0

    pair_vis = tri_seen[topology.adj_t1] & tri_seen[topology.adj_t2]
    seen_pairs = int(pair_vis.sum())
    dots = (tri_normals[topology.adj_t1] * tri_normals[topology.adj_t2]).sum(axis=1)
    turned = dots <= NECK_MIN_NORMAL_DOT
    turned_seen = int((turned & pair_vis).sum())
    turned_unseen = int((turned & (~pair_vis)).sum())
    min_pair_dot = float(dots[pair_vis].min()) if seen_pairs > 0 else 0.0

    passed = seen_edges > 0 and seen_pairs > 0 and turned_seen == 0 and min_sq >= min_squeeze
    return NeckFoldFrameMetrics(
        frame=frame,
        seen_neck_edges=seen_edges,
        seen_neck_pairs=seen_pairs,
        min_seen_neck_squeeze=min_sq,
        turned_neck_pairs_seen=turned_seen,
        turned_neck_pairs_unseen=turned_unseen,
        min_seen_neck_pair_dot=min_pair_dot,
        passed=passed,
    )


def summarize_neck_fold(
    frames: Sequence[NeckFoldFrameMetrics],
    *,
    min_squeeze: float = NECK_MIN_SQUEEZE,
) -> NeckFoldSummary:
    """Aggregate per-frame neck-fold metrics into one fail-closed clip summary."""
    if not frames:
        raise ValueError("neck-fold summary requires at least 1 frame")
    return NeckFoldSummary(
        min_neck_squeeze_limit=min_squeeze,
        min_seen_neck_edges=min(item["seen_neck_edges"] for item in frames),
        min_seen_neck_pairs=min(item["seen_neck_pairs"] for item in frames),
        min_seen_neck_squeeze=min(item["min_seen_neck_squeeze"] for item in frames),
        turned_neck_pairs_seen=sum(item["turned_neck_pairs_seen"] for item in frames),
        turned_neck_pairs_unseen=sum(item["turned_neck_pairs_unseen"] for item in frames),
        min_seen_neck_pair_dot=min(item["min_seen_neck_pair_dot"] for item in frames),
        passed=all(item["passed"] for item in frames),
    )

"""Assemble the cat: one skin and one root atlas reused across poses under one handle."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import bpy
from cat_coat import coat
from cat_features import creases, eyes, whiskers
from cat_nose import nose
from cat_pose import Pose, pose_by_name
from cat_roots import CoatRoots, draw_coat_roots
from cat_skin import RestSkin, build_rest_skin, pose_skin
from mathutils import Matrix


def _resolve_pose(pose: str | Pose) -> Pose:
    return pose_by_name(pose) if isinstance(pose, str) else pose


def _purge_unused(remove_fn: Callable[[bpy.types.ID], None], blocks: list[bpy.types.ID]) -> None:
    seen: set[int] = set()
    for block in blocks:
        if id(block) in seen:
            continue
        seen.add(id(block))
        if block.users == 0:
            remove_fn(block)


def _drop_transient_objects(objects: list[bpy.types.Object]) -> None:
    """Remove transient pose objects and any data-blocks or materials left without users."""
    buckets: dict[str, list[bpy.types.ID]] = {"CURVES": [], "MESH": [], "CURVE": []}
    materials: list[bpy.types.ID] = []
    for old in objects:
        data: bpy.types.ID | None = old.data
        if data is not None:
            if hasattr(data, "materials"):
                materials.extend(mat for mat in data.materials if mat is not None)
            if old.type in buckets:
                buckets[old.type].append(data)
        bpy.data.objects.remove(old, do_unlink=True)
    removers: dict[str, Callable[[bpy.types.ID], None]] = {
        "CURVES": bpy.data.hair_curves.remove,
        "MESH": bpy.data.meshes.remove,
        "CURVE": bpy.data.curves.remove,
    }
    for kind, remove_fn in removers.items():
        _purge_unused(remove_fn, buckets[kind])
    _purge_unused(bpy.data.materials.remove, materials)


@dataclass
class CatSession:
    """One remeshed skin and one root atlas reused to build any number of poses in one run."""

    rest: RestSkin
    roots: CoatRoots
    seed: int
    _handle: bpy.types.Object | None = field(default=None, init=False, repr=False)
    _transient: list[bpy.types.Object] = field(default_factory=list, init=False, repr=False)

    def build_pose(
        self,
        pose: str | Pose,
        *,
        fade_partners: bool = True,
        metrics: dict[str, int | float] | None = None,
    ) -> bpy.types.Object:
        """Pose the shared skin, comb the fixed roots and return the cat handle."""
        _drop_transient_objects(self._transient)
        self._transient.clear()
        if self._handle is not None:
            self.rest.obj.parent = None
            bpy.data.objects.remove(self._handle, do_unlink=True)
            self._handle = None

        resolved = _resolve_pose(pose)
        skin = pose_skin(self.rest, resolved)
        accessories: list[bpy.types.Object] = [
            *coat(
                skin, self.roots, self.seed, resolved, fade_partners=fade_partners, metrics=metrics
            ),
            *eyes(Matrix(skin.frame.tolist()), resolved.drowsy, resolved.close),
            nose(skin.skull[skin.head > 0.5], skin.frame),
            creases(skin, resolved.close, resolved.drowsy),
            whiskers(skin, self.seed),
        ]
        handle = bpy.data.objects.new("Cat", None)
        bpy.context.collection.objects.link(handle)
        skin.obj.parent = handle
        for part in accessories:
            part.parent = handle
        self._handle = handle
        self._transient = accessories
        return handle


def prepare_cat(hairs: int, seed: int) -> CatSession:
    """Build one standing skin and draw hair roots once on ``ROOT_POSE``."""
    rest = build_rest_skin()
    roots = draw_coat_roots(rest, hairs, seed)
    return CatSession(rest=rest, roots=roots, seed=seed)


def build_cat(pose: str | Pose, hairs: int, seed: int) -> bpy.types.Object:
    """Build the cat on ``z = 0`` in one pose and return the empty that carries her."""
    session = prepare_cat(hairs, seed)
    return session.build_pose(pose)

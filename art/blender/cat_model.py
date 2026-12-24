"""Assemble Emma: skin, coat, eyes and whiskers under one handle."""

from __future__ import annotations

import bpy
from cat_anatomy import build_skin, relax
from cat_coat import coat
from cat_features import claws, creases, eyes, whiskers
from cat_skeleton import POSES


def build_cat(pose: str, hairs: int, seed: int) -> bpy.types.Object:
    """Build the posed cat on ``z = 0`` and return the empty that carries her."""
    skin = build_skin(POSES[pose])
    relax(skin)
    parts = [skin.obj, *coat(skin, hairs, seed), *eyes(skin.head)]
    parts += [creases(skin), whiskers(skin, seed), claws(skin)]
    handle = bpy.data.objects.new("Emma", None)
    bpy.context.collection.objects.link(handle)
    for part in parts:
        part.parent = handle
    return handle

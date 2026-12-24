"""Assemble the cat: skin, coat, nose, eyes and whiskers under one handle."""

from __future__ import annotations

import bpy
from cat_coat import coat
from cat_features import creases, eyes, whiskers
from cat_nose import nose
from cat_skin import Stance, build_skin
from mathutils import Matrix

STANCES = {
    "facing": Stance(rise=-0.006),
    "square": Stance(rise=-0.002),
    "leftward": Stance(yaw=48.0, rise=-0.007),
    "rightward": Stance(yaw=-48.0, rise=-0.007),
    "curled": Stance(curled=True, drowsy=0.09),
}


def build_cat(stance: str, hairs: int, seed: int) -> bpy.types.Object:
    """Build the cat on ``z = 0`` in one of her stances and return the empty that carries her."""
    skin = build_skin(STANCES[stance])
    parts = [skin.obj, *coat(skin, hairs, seed)]
    parts += eyes(Matrix(skin.frame.tolist()), STANCES[stance].drowsy)
    parts += [nose(skin.skull[skin.head > 0.5], skin.frame), creases(skin), whiskers(skin, seed)]
    handle = bpy.data.objects.new("Cat", None)
    bpy.context.collection.objects.link(handle)
    for part in parts:
        part.parent = handle
    return handle

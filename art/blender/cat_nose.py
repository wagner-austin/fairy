"""Nose leather with wings, comma nostrils and the cleft below them, as a fine sheet of its own.

The sheet is a height field over the head's own frame, a tenth of a millimetre fine. Its border
sinks into the skin, where the short hair of the muzzle closes over it.
"""

from __future__ import annotations

import bpy
import numpy as np
from bear_mesh import make_principled
from cat_fields import Field, curve, ramp, waves

STEP = 0.00012
# Half width of the leather by height, both in millimetres.
_HIGH = (15.6, 16.4, 17.6, 18.8, 20.0, 21.4, 23.0, 24.6, 25.8, 26.8)
_WIDE = (0.25, 0.85, 1.55, 2.90, 5.60, 7.45, 7.55, 6.60, 5.00, 2.40)
_NOSTRIL = np.array(
    [(2.5, 18.75, 0.80), (3.7, 19.35, 1.45), (5.3, 20.35, 1.15), (7.1, 21.70, 0.25)]
)


def leather(x: Field, z: Field) -> Field:
    """One on the bare leather, falling to nought within half a millimetre of its edge."""
    wide = np.interp(z * 1000, _HIGH, _WIDE, left=-2.0, right=-2.0)
    return ramp(np.abs(x) * 1000 - wide, 0.35, -0.25)


def _drawn(q: Field) -> Field:
    """How far the skin stands back behind the leather and, further, behind the nostrils."""
    pit, _ = _nostrils(q[:, 0], q[:, 2])
    back = 0.0030 * leather(q[:, 0] * 1.08, q[:, 2]) + 0.0070 * pit
    return back * ramp(-q[:, 1], 0.040, 0.048)


def under_leather(q: Field) -> Field:
    """Draw the skin back behind the leather, so that only the fine sheet is seen there."""
    q = q.copy()
    a, h = np.abs(q[:, 0]) * 1000, q[:, 2] * 1000
    front = ramp(-q[:, 1], 0.036, 0.050)
    # Whisker pads swell on both sides of the cleft and hang over the lip.
    pads = np.exp(-(((a - 7.6) / 4.6) ** 2) - ((h - 13.4) / 3.6) ** 2)
    q[:, 1] -= (0.0017 * pads - 0.0009 * np.exp(-((a / 1.1) ** 2)) * ramp(h, 17.0, 15.0)) * front
    q[:, 1] += _drawn(q)
    return q


def _nostrils(x: Field, z: Field) -> tuple[Field, Field]:
    """Depth share of the two commas and of the soft hollow round them."""
    path = curve(_NOSTRIL, np.linspace(0, 3, 40))
    gap = np.full(x.shape, 1e9)
    for a, b, r in path:
        gap = np.minimum(gap, np.hypot(np.abs(x) * 1000 - a, z * 1000 - b) / r)
    return ramp(gap, 1.12, 0.72), ramp(gap, 2.1, 0.9)


def _front(x: Field, z: Field, skin: Field) -> Field:
    """How far the leather stands forward, in metres."""
    a, h = np.abs(x) * 1000, z * 1000
    out = skin + 0.0014 * np.exp(-((a / 5.4) ** 4) - ((h - 22.8) / 3.0) ** 2)  # the blunt tip
    out += 0.0013 * np.exp(-(((a - 6.3) / 1.5) ** 2) - ((h - 21.0) / 2.1) ** 2)  # wings
    out += 0.0005 * np.exp(-(((a - 3.4) / 2.0) ** 2) - ((h - 17.6) / 0.7) ** 2)  # sill below
    pit, round_it = _nostrils(x, z)
    out -= 0.0004 * round_it + 0.0060 * pit
    cleft = np.exp(-((a / 0.30) ** 2)) * ramp(h, 22.6, 19.5)
    out -= 0.0007 * cleft
    return out


def nose(skin: Field, frame: Field) -> bpy.types.Object:
    """The leather over ``skin``, points of the head in its own frame, set in place by ``frame``."""
    x, z = np.meshgrid(np.arange(-0.0096, 0.00961, STEP), np.arange(0.0138, 0.0286, STEP))
    front = skin[(skin[:, 1] < -0.045) & (np.abs(skin[:, 0]) < 0.014) & (skin[:, 2] < 0.034)]
    front = front[front[:, 2] > 0.008]
    front = front - np.stack([0 * front[:, 0], _drawn(front - [0, 0.006, 0]), 0 * front[:, 0]], 1)
    flat = np.zeros(x.shape)
    for i in range(len(x)):  # the surface the sculpt has there, without its own small features
        gap = (x[i, :, None] - front[None, :, 0]) ** 2 + (z[i, :, None] - front[None, :, 2]) ** 2
        w = np.exp(-gap / 0.0017**2) + 1e-12
        flat[i] = -(w @ front[:, 1]) / w.sum(axis=1)
    here = leather(x, z)
    out = _front(x, z, flat)
    # Above, the leather rises out of the fur of the bridge without an edge.
    out -= 0.0012 * ramp(z, 0.0236, 0.0272) + 0.0030 * (1 - here)
    v = np.stack([x.ravel(), -out.ravel(), z.ravel()], axis=1)
    # Fine pebbles, strongest where the leather is broad.
    grain = waves(v, 71, 0.00055, 40) * 0.5 + waves(v, 72, 0.00036, 40) * 0.5
    v[:, 1] -= 0.000048 * np.clip(grain, -1.5, 1.5) * here.ravel()
    rows, columns = x.shape
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(columns - 1), indexing="ij")
    a = (i * columns + j).ravel()
    f = np.concatenate(
        [np.stack([a, a + 1, a + columns + 1], 1), np.stack([a, a + columns + 1, a + columns], 1)]
    )
    mesh = bpy.data.meshes.new("Nose leather")
    mesh.from_pydata((v @ frame[:3, :3].T + frame[:3, 3]).tolist(), [], f.tolist())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(f), dtype=bool))
    mesh.update()
    shade = 1 - 0.93 * _nostrils(x, z)[0].ravel()
    mesh.attributes.new("open", "FLOAT", "POINT").data.foreach_set(
        "value", shade.astype(np.float32)
    )
    mesh.materials.append(_material())
    obj = bpy.data.objects.new("Nose leather", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _material() -> bpy.types.Material:
    """Damp charcoal: a soft broad sheen under a thin wet film."""
    mat = make_principled("Nose leather", (0.0078, 0.0063, 0.0061), 0.50)
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Coat Weight"].default_value = 0.14
    shader.inputs["Coat Roughness"].default_value = 0.24
    source = tree.nodes.new("ShaderNodeAttribute")
    source.attribute_name = "open"
    tint = tree.nodes.new("ShaderNodeVectorMath")
    tint.operation = "SCALE"
    tint.inputs[0].default_value = (0.0078, 0.0063, 0.0061)
    tree.links.new(source.outputs["Fac"], tint.inputs["Scale"])
    tree.links.new(tint.outputs["Vector"], shader.inputs["Base Color"])
    sheen = tree.nodes.new("ShaderNodeMath")  # none in the depth of the nostrils
    sheen.operation = "MULTIPLY"
    sheen.inputs[1].default_value = 0.36
    tree.links.new(source.outputs["Fac"], sheen.inputs[0])
    tree.links.new(sheen.outputs["Value"], shader.inputs["Specular IOR Level"])
    return mat

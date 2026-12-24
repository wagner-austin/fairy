"""The linen sofa along the left wall with its printed fleece throw and two pillows."""

from __future__ import annotations

import math
from dataclasses import replace

import bpy
import numpy as np
from cat_cloth import CLOTHS, cloth_mesh
from cat_coat import dyed_material, hair_material, strands
from cat_fibres import Pile, nearest, scatter, tufts
from cat_fields import Field, waves
from cat_materials import Mat, Triple, painting, pbr
from cat_print import fleece_print
from cat_shapes import TAU, block, sheet, tube

NAP = Pile(1_500_000, 0.0058, 0.0042, 0.0009, 1.1, 0.60, 0.55, 0.000095, 0.10)
FUZZ = Pile(420_000, 0.0021, 0.0040, 0.0006, 1.4, 0.10, 0.75, 0.000018)


def _upholstered(
    name: str, loc: Triple, size: Triple, mat: Mat, round_: float, puff: float
) -> bpy.types.Object:
    """A padded box: rounded edges, a crown on each face and slack in the cloth."""
    half = np.array(size) / 2

    def shape(u: Field, v: Field) -> Field:
        a, b = u * TAU, (v - 0.5) * math.pi
        k = 0.24
        ca, sa, cb, sb = np.cos(a), np.sin(a), np.cos(b), np.sin(b)
        d = np.stack(
            [
                cb**k * np.sign(ca) * np.abs(ca) ** k,
                cb**k * np.sign(sa) * np.abs(sa) ** k,
                np.sign(sb) * np.abs(sb) ** k,
            ],
            axis=1,
        )
        d = np.clip(d, -1, 1)
        inner = half - round_
        core = d * inner
        out = d / np.maximum(np.linalg.norm(d**5, axis=1, keepdims=True) ** 0.2, 1e-6)
        way = np.sign(out) * np.abs(out) ** 3
        way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-6)
        p = core + way * round_
        q = p / half
        crown = np.stack(
            [(1 - q[:, (i + 1) % 3] ** 2) * (1 - q[:, (i + 2) % 3] ** 2) for i in range(3)], axis=1
        )
        p = p + np.sign(d) * np.abs(way) * np.clip(crown, 0, 1) * puff
        slack = (
            waves(p + np.array(loc), 81, 0.21) * 0.0024
            + waves(p + np.array(loc), 82, 0.07) * 0.0009
        )
        return p + way * slack[:, None] + np.array(loc)

    return sheet(name, shape, 260, 160, mat, around=True)


def carcass(mat: Mat) -> list[bpy.types.Object]:
    """Back, two seat cushions, far arm and base: what the throw lies on."""
    parts = [
        _upholstered("Sofa back", (-1.45, -0.62, 0.52), (0.24, 2.36, 0.72), mat, 0.075, 0.012),
        _upholstered("Sofa arm", (-1.12, 0.665, 0.335), (0.86, 0.20, 0.55), mat, 0.055, 0.008),
        _upholstered("Sofa base", (-1.10, -0.62, 0.20), (0.80, 2.40, 0.17), mat, 0.025, 0.002),
    ]
    for y in (0.115, -0.785):
        parts.append(
            _upholstered("Seat cushion", (-1.045, y, 0.385), (0.72, 0.885, 0.19), mat, 0.060, 0.022)
        )
    return parts


def _piping(mat: Mat, over: Field) -> None:
    """Corded seams round both seat cushions, left out where the cloth ``over`` them lies."""
    for y in (0.115, -0.785):
        a = np.linspace(0, TAU, 200)
        c, s = np.cos(a), np.sin(a)
        x = -1.045 + 0.340 * np.sign(c) * np.abs(c) ** 0.18
        w = y + 0.424 * np.sign(s) * np.abs(s) ** 0.18
        for z in (0.452, 0.316):
            seam = np.stack([x, w, 0 * a + z], axis=1)
            bare = nearest(over, seam, 0.014) < 0
            if bare.all():
                tube("Piping", seam, 0.0032, mat, loop=True)
                continue
            for run in np.split(np.arange(len(a)), np.flatnonzero(np.diff(bare)) + 1):
                if bare[run[0]] and len(run) > 1:
                    tube("Piping", seam[run], 0.0032, mat)


def pillow(name: str, loc: Triple, size: float, turn: Triple, mat: Mat) -> bpy.types.Object:
    """A plump square pillow with pulled corners, wrinkles and a corded edge."""

    def face(sign: float) -> bpy.types.Object:
        def shape(u: Field, v: Field) -> Field:
            a, b = 2 * u - 1, 2 * v - 1
            pinch = 1 - 0.075 * (1 - np.abs(a) ** 2) * np.abs(b) ** 4
            pinch2 = 1 - 0.075 * (1 - np.abs(b) ** 2) * np.abs(a) ** 4
            high = ((1 - a**2) * (1 - b**2)) ** 0.42
            p = np.stack(
                [a * pinch2 * size / 2, b * pinch * size / 2, sign * high * size * 0.19], axis=1
            )
            corner = np.abs(a * b)
            ray = np.sin(np.arctan2(np.abs(b) - 1.1, np.abs(a) - 1.1) * 26) * corner * high
            p[:, 2] += sign * (ray * 0.0045 + waves(p, 91, 0.10) * 0.0035 * high)
            return p

        return sheet(name, shape, 120, 120, mat, (size, size))

    top, under = face(1), face(-1)
    t = np.linspace(-1, 1, 60)[:-1]
    one = np.ones(59)
    edge = np.concatenate(
        [np.stack(e, axis=1) for e in ((t, -one), (one, t), (-t, one), (-one, -t))]
    )
    pulled = edge * (
        1 - 0.075 * (1 - np.abs(edge) ** 2).max(axis=1, keepdims=True) * (np.abs(edge) > 0.999)
    )
    rim = np.column_stack([pulled * size / 2, np.zeros(len(pulled))])
    cord = tube(f"{name} cord", rim, 0.0034, mat, loop=True)
    for part in (top, under, cord):
        part.location, part.rotation_euler = loc, turn
    bpy.context.view_layer.update()
    return top


def _throw(seed: int) -> Field:
    """The printed fleece with its nap; returns the points where the cloth lies."""
    long, wide = CLOTHS["throw"][2:]
    ink = fleece_print(2048, round(2048 * wide / long), (long, wide), seed + 3)
    picture = bpy.data.images.new("Throw print", ink.shape[1], ink.shape[0], float_buffer=True)
    # Rows run along the cloth's v axis of the image; its u axis crosses the throw.
    picture.pixels.foreach_set(np.dstack([ink, np.ones(ink.shape[:2])]).astype(np.float32).ravel())
    picture.pack()
    mat = painting("Printed fleece", picture, 0.92)
    tree = mat.node_tree
    axes, swap = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeSeparateXYZ")
    join = tree.nodes.new("ShaderNodeCombineXYZ")
    tree.links.new(axes.outputs["UV"], swap.inputs[0])
    for source, target, span in (("X", "Y", long), ("Y", "X", wide)):
        fit = tree.nodes.new("ShaderNodeMath")
        fit.operation = "DIVIDE"
        fit.inputs[1].default_value = span
        tree.links.new(swap.outputs[source], fit.inputs[0])
        tree.links.new(fit.outputs[0], join.inputs[target])
    texture = next(node for node in tree.nodes if node.type == "TEX_IMAGE")
    tree.links.new(join.outputs[0], texture.inputs[0])
    throw = cloth_mesh("throw", mat, settled=True)
    lies = np.array([v.co[:] for v in throw.data.vertices])
    body = throw.modifiers.new("Loft", "SOLIDIFY")
    body.thickness, body.offset = 0.0040, 0
    smooth = throw.modifiers.new("Smooth", "SUBSURF")
    smooth.levels = smooth.render_levels = 1
    roots = scatter(throw, NAP.count, seed + 61)
    row = np.clip((roots.uv[:, 0] / long * ink.shape[0]).astype(int), 0, ink.shape[0] - 1)
    col = np.clip((roots.uv[:, 1] / wide * ink.shape[1]).astype(int), 0, ink.shape[1] - 1)
    dye = ink[row, col] * np.random.default_rng(seed + 62).uniform(0.58, 1.26, len(row))[:, None]
    nap = tufts(roots, NAP, seed + 63, steps=6)
    radius = np.tile(NAP.radius * np.linspace(1, 0.45, 6), (len(nap), 1))
    strands("Throw nap", nap, radius, dyed_material("Dyed nap"), ink=np.clip(dye, 0, 0.95))
    return lies


def sofa(seed: int) -> None:
    """Place the sofa, its throw, pillows and linen fuzz."""
    linen = pbr("Oat linen", "rough_linen", 0.34, (0.56, 0.46, 0.33), 0.9, dyed=True)
    parts = carcass(linen)
    leg = pbr("Sofa leg", "wood_table", 0.4, (0.45, 0.30, 0.22), 0.4)
    for y in (0.66, -1.6):
        for x in (-0.78, -1.45):
            block("Sofa leg", (x, y, 0.06), (0.045, 0.045, 0.12), leg, 0.006)
    fuzz = hair_material("Linen fuzz", (0.62, 0.50, 0.36))
    for part, share in ((parts[1], 0.5), (parts[0], 0.2), (parts[3], 0.3)):
        pile = replace(FUZZ, count=round(FUZZ.count * share))
        hair = tufts(scatter(part, pile.count, seed + 65), pile, seed + 66, steps=5)
        strands("Sofa fuzz", hair, np.full(hair.shape[:2], pile.radius), fuzz)
    rust = pbr("Clay pillow", "rough_linen", 0.24, (0.52, 0.20, 0.105), 0.9, uv=True, dyed=True)
    cream = pbr("Cream pillow", "rough_linen", 0.24, (0.74, 0.60, 0.40), 0.9, uv=True, dyed=True)
    back = pillow("Clay pillow", (-1.15, 0.41, 0.655), 0.42, (1.18, 0.10, 0.42), rust)
    front = pillow("Cream pillow", (-1.05, 0.20, 0.605), 0.36, (1.02, -0.12, 0.62), cream)
    for part, color in ((back, (0.55, 0.25, 0.15)), (front, (0.72, 0.60, 0.43))):
        pile = replace(FUZZ, count=160_000)
        hair = tufts(scatter(part, pile.count, seed + 67), pile, seed + 68, steps=5)
        strands(
            "Pillow fuzz", hair, np.full(hair.shape[:2], pile.radius), hair_material("Fuzz", color)
        )
    _piping(linen, _throw(seed))

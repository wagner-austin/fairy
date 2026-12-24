"""The window wall: plaster shell, sashes, slatted blinds, curtains, perch and pictures."""

from __future__ import annotations

import math
from dataclasses import replace

import bpy
import numpy as np
from cat_chair import FLEECE, IVORY
from cat_cloth import RAIL, cloth_mesh
from cat_coat import dyed_material, strands
from cat_fibres import scatter, shades, tufts
from cat_fields import Field
from cat_materials import Mat, Triple, image, painting, pbr, solid, thin_cloth
from cat_shapes import TAU, block, link, sheet, tube

WALL = 1.50
SIDE = -1.62
SILL, HEAD = 0.86, 2.12
WINDOWS = ((-0.47, 0.30), (0.50, 1.27))
SLAT = 0.034


def shell() -> None:
    """Walls with two openings, ceiling, skirting and an oak floor."""
    paint = pbr("Cream plaster", "painted_plaster_wall", 1.6, (0.80, 0.69, 0.52), 0.35, dyed=True)
    white = solid("Trim paint", (0.74, 0.70, 0.62), 0.38)
    oak = pbr("Oak floor", "wooden_floor_02", 1.5, (0.85, 0.90, 0.90), 0.5)
    edges = [SIDE - 0.1, WINDOWS[0][0], WINDOWS[0][1], WINDOWS[1][0], WINDOWS[1][1], 2.7]
    for left, right in ((0, 1), (2, 3), (4, 5)):
        a, b = edges[left], edges[right]
        block("Wall", ((a + b) / 2, WALL + 0.07, 1.25), (b - a, 0.14, 2.5), paint, 0.002)
    for a, b in WINDOWS:
        block("Wall below", ((a + b) / 2, WALL + 0.07, SILL / 2), (b - a, 0.14, SILL), paint, 0.002)
        block(
            "Wall above",
            ((a + b) / 2, WALL + 0.07, (HEAD + 2.5) / 2),
            (b - a, 0.14, 2.5 - HEAD),
            paint,
            0.002,
        )
    block("Side wall", (SIDE - 0.05, -1.0, 1.25), (0.1, 5.2, 2.5), paint, 0.002)
    block("Far side wall", (2.75, -1.0, 1.25), (0.1, 5.2, 2.5), paint, 0.002)
    block("Ceiling", (0.5, -1.0, 2.55), (4.8, 5.4, 0.1), white, 0.002)
    block("Floor", (0.5, -1.0, -0.02), (4.8, 5.4, 0.04), oak, 0.001)
    for z, h, d in ((0.055, 0.11, 0.016), (0.118, 0.016, 0.010)):
        block("Skirting", (0.5, WALL - d / 2, z), (4.4, d, h), white, 0.004)
        block("Skirting", (SIDE + d / 2, -1.0, z), (d, 5.0, h), white, 0.004)


def _sash(left: float, right: float, white: Mat) -> None:
    mid, wide = (left + right) / 2, right - left
    for x in (left - 0.028, right + 0.028):
        block(
            "Casing",
            (x, WALL - 0.010, (SILL + HEAD) / 2),
            (0.066, 0.022, HEAD - SILL),
            white,
            0.005,
        )
    block(
        "Head casing", (mid, WALL - 0.012, HEAD + 0.03), (wide + 0.15, 0.026, 0.075), white, 0.005
    )
    block("Sill", (mid, WALL - 0.025, SILL - 0.014), (wide + 0.17, 0.10, 0.028), white, 0.009)
    block("Apron", (mid, WALL - 0.007, SILL - 0.062), (wide + 0.12, 0.016, 0.07), white, 0.004)
    deep = WALL + 0.10
    for x in (left + 0.02, right - 0.02):
        block("Stile", (x, deep, (SILL + HEAD) / 2), (0.04, 0.035, HEAD - SILL), white, 0.005)
    for z in (SILL + 0.025, 1.47, HEAD - 0.025):
        block("Rail", (mid, deep, z), (wide, 0.035, 0.045), white, 0.005)


def _blind(left: float, right: float, seed: int, white: Mat) -> None:
    """Cambered slats that let the sun through their gaps, on ladder cords."""
    count = int((HEAD - SILL - 0.05) / SLAT)
    rng = np.random.default_rng(seed)
    across = np.linspace(-0.018, 0.018, 7)
    camber = 0.0022 * (1 - (across / 0.018) ** 2)
    ends = np.array([left + 0.008, (left + right) / 2, right - 0.008])
    points, faces = [], []
    for k in range(count):
        tilt = math.radians(28) + rng.normal(0, 0.022)
        y = across * math.cos(tilt) - camber * math.sin(tilt)
        z = across * math.sin(tilt) + camber * math.cos(tilt)
        base = len(points)
        sag = np.array([0, -0.0007, 0]) + rng.normal(0, 0.00035, 3)
        for j, x in enumerate(ends):
            points += [
                (x, WALL + 0.045 + a, SILL + 0.022 + k * SLAT + b + sag[j])
                for a, b in zip(y, z, strict=True)
            ]
        for j in range(2):
            for i in range(6):
                a = base + j * 7 + i
                faces.append((a, a + 1, a + 8, a + 7))
    mesh = bpy.data.meshes.new("Blind")
    mesh.from_pydata(points, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    slats = link("Blind", mesh, white)
    slats.modifiers.new("Gauge", "SOLIDIFY").thickness = 0.0006
    cord = solid("Blind cord", (0.66, 0.63, 0.56), 0.8)
    for x in (left + 0.12, right - 0.12):
        for y in (WALL + 0.0275, WALL + 0.0625):
            tube("Ladder cord", [(x, y, SILL + 0.012), (x, y, HEAD)], 0.0007, cord)
    middle = (left + right) / 2
    block(
        "Bottom rail",
        (middle, WALL + 0.045, SILL + 0.010),
        (right - left - 0.016, 0.026, 0.014),
        white,
        0.004,
    )
    block(
        "Head rail",
        (middle, WALL + 0.045, HEAD - 0.018),
        (right - left - 0.006, 0.034, 0.036),
        white,
        0.003,
    )


def windows(seed: int) -> None:
    """Both windows with blinds, and the curtains on their rail."""
    white = solid("Window paint", (0.78, 0.75, 0.69), 0.32)
    slat = solid("Slat enamel", (0.80, 0.78, 0.73), 0.36)
    for k, (left, right) in enumerate(WINDOWS):
        _sash(left, right, white)
        _blind(left, right, seed + k, slat)
    sheer = thin_cloth("Sheer voile", (0.90, 0.88, 0.83), 0.52, 0.34)
    lined = thin_cloth("Cream curtain", (0.82, 0.72, 0.55), 0.30, 0.0)
    pale = thin_cloth("Pale curtain", (0.86, 0.82, 0.74), 0.40, 0.05)
    cloths = {"drape": lined, "wing": pale, **{f"sheer{k}": sheer for k in range(1, 5)}}
    for name, mat in cloths.items():
        obj = cloth_mesh(name, mat, settled=True)
        smooth = obj.modifiers.new("Smooth", "SUBSURF")
        smooth.levels = smooth.render_levels = 1
    iron = solid("Curtain rail", (0.10, 0.075, 0.055), 0.35, 0.8)
    tube("Curtain rail", [(-1.10, 1.375, RAIL + 0.012), (1.90, 1.375, RAIL + 0.012)], 0.009, iron)


def perch(seed: int) -> None:
    """The window hammock with its fleece bolster on two bent-wood brackets."""
    wood = pbr("Perch wood", "wood_table", 0.45, (0.95, 0.66, 0.42), 0.5)
    canvas = pbr("Slate canvas", "rough_linen", 0.22, (0.10, 0.11, 0.15), 0.8, dyed=True)
    x, y, z, a, b = -0.16, 1.225, 0.785, 0.335, 0.150
    turn = np.linspace(0, TAU, 161)

    def oval(k: float) -> tuple[Field, Field]:
        c, s = np.cos(turn), np.sin(turn)
        return x + a * k * np.sign(c) * np.abs(c) ** 0.6, y + b * k * np.sign(s) * np.abs(s) ** 0.6

    ox, oy = oval(1.0)
    tube("Perch hoop", np.stack([ox, oy, 0 * ox + z], axis=1), 0.010, wood, loop=True)

    def sling(u: Field, v: Field) -> Field:
        c, s = np.cos(u * TAU), np.sin(u * TAU)
        r = np.maximum(v, 1e-3)
        px = x + a * r * np.sign(c) * np.abs(c) ** 0.6
        py = y + b * r * np.sign(s) * np.abs(s) ** 0.6
        return np.stack([px, py, z - 0.055 * (1 - r**2.4)], axis=1)

    sheet("Perch sling", sling, 160, 40, canvas, around=True)

    def bolster(u: Field, v: Field) -> Field:
        c, s = np.cos(u * TAU), np.sin(u * TAU)
        t = v * TAU
        r = 0.041 * (1 + 0.10 * np.sin(u * TAU * 7) + 0.06 * np.sin(u * TAU * 13 + 1))
        reach = 0.96 + r * np.cos(t) / 0.20
        px = x + a * reach * np.sign(c) * np.abs(c) ** 0.6
        py = y + b * reach * np.sign(s) * np.abs(s) ** 0.6
        return np.stack([px, py, z + 0.030 + r * np.sin(t)], axis=1)

    ring = sheet(
        "Perch bolster",
        bolster,
        300,
        48,
        solid("Bolster cloth", (0.66, 0.6, 0.5), 0.95),
        around=True,
    )
    pile = replace(FLEECE, count=380_000)
    roots = scatter(ring, pile.count, seed + 77)
    hair = tufts(roots, pile, seed + 78)
    radius = np.full(hair.shape[:2], pile.radius)
    dye = shades(roots, IVORY, seed + 79)
    strands("Perch fleece", hair, radius, dyed_material("Perch fleece"), ink=dye)
    for px in (x - a + 0.03, x + a - 0.03):
        block("Perch arm", (px, 1.345, z - 0.022), (0.026, 0.30, 0.030), wood, 0.006)
        block("Perch upright", (px, WALL - 0.012, z - 0.13), (0.030, 0.022, 0.25), wood, 0.005)
        t = np.linspace(0, 1, 24)
        bend = np.stack([0 * t + px, 1.475 - 0.19 * t, z - 0.235 + 0.20 * t**1.7], axis=1)
        tube("Perch strut", bend, 0.0115, wood)


def picture(
    artwork: str,
    loc: Triple,
    size: tuple[float, float],
    side: bool,
    box: tuple[float, float, float, float],
) -> None:
    """A framed print: mitred walnut, bevelled mat board and the picture inside."""
    wood = pbr("Walnut frame", "wood_table", 0.5, (0.42, 0.25, 0.17), 0.5)
    board = solid("Mat board", (0.80, 0.76, 0.68), 0.9)
    art = painting(f"Print {artwork}", image(f"{artwork}.jpg"), 0.5)
    w, h = size
    bar = 0.026

    def put(
        name: str,
        across: float,
        up: float,
        out: float,
        wide: float,
        tall: float,
        deep: float,
        mat: Mat,
    ) -> None:
        if side:
            block(
                name, (loc[0] + out, loc[1] + across, loc[2] + up), (deep, wide, tall), mat, 0.004
            )
        else:
            block(
                name, (loc[0] + across, loc[1] - out, loc[2] + up), (wide, deep, tall), mat, 0.004
            )

    for s in (-1, 1):
        put("Frame", s * (w - bar) / 2, 0, 0.015, bar, h, 0.030, wood)
        put("Frame", 0, s * (h - bar) / 2, 0.015, w - 2 * bar, bar, 0.030, wood)
    put("Mat board", 0, 0, 0.008, w - 2 * bar, h - 2 * bar, 0.006, board)
    aw, ah = (w - 2 * bar) * 0.80, (h - 2 * bar) * 0.80

    def canvas(u: Field, v: Field) -> Field:
        across, up = (u - 0.5) * aw, (v - 0.5) * ah
        if side:
            return np.stack([0 * u + loc[0] + 0.0125, loc[1] + across, loc[2] + up], axis=1)
        return np.stack([loc[0] + across, 0 * u + loc[1] - 0.0125, loc[2] + up], axis=1)

    face = sheet("Print", canvas, 1, 1, art)
    uv = np.array([(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])])
    face.data.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).ravel())

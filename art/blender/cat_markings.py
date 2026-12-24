"""Seal point markings, hair lengths and bare skin, all authored on the standing cat."""

from __future__ import annotations

import numpy as np
from cat_anatomy import HEAD, PAW, TAIL, Skin
from cat_fields import Field, ramp, waves
from cat_head import HEAD_SCALE, ear_inside, ear_share, eye_gap, lip_line

CM = 0.01


def _bump(p: Field, center: tuple[float, float, float], size: tuple[float, float, float]) -> Field:
    q = (np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], axis=1) / CM - center) / size
    return np.exp(-(q**2).sum(axis=1))


def _union(*masks: Field) -> Field:
    rest = np.ones(len(masks[0]))
    for mask in masks:
        rest *= 1 - np.clip(mask, 0, 1)
    return 1 - rest


def ear_mask(p: Field) -> Field:
    """The black of an ear, which runs on behind and below its outer edge."""
    wide = np.abs(p[:, 0]) / CM
    ragged = 0.08 * waves(p, 35, 0.8 * CM) + 0.05 * waves(p, 36, 0.3 * CM)
    gap = np.hypot((p[:, 1] / CM - 0.3) / 2.40, (p[:, 2] / CM - 5.9) / 3.10) + ragged
    behind = ramp(gap, 1.25, 0.62) * ramp(wide, 2.0, 3.2) * ramp(p[:, 1] / CM, -1.70, -1.00)
    return np.maximum(ear_share(p), behind)


def _face(p: Field) -> Field:
    wide = np.abs(p[:, 0]) / CM
    front = ramp(p[:, 1], -0.5 * CM, -2.4 * CM)
    ragged = 0.24 * waves(p, 31, 0.9 * CM) + 0.14 * waves(p, 32, 0.35 * CM)
    high = p[:, 2] / CM
    muzzle = 2.4 * _bump(p, (0.4, -5.8, 2.3), (2.3, 2.6, 1.9))
    # Hair by hair the blaze frays into fine lines that run up over the forehead.
    drift = 0.16 * waves(p, 33, 2.6 * CM)
    lines = np.cos(2 * np.pi * (wide + drift) / 0.42) + 0.7 * np.cos(
        2 * np.pi * (wide - drift) / 0.27
    )
    reach = 1.55 - 0.26 * np.maximum(high - 4.6, 0) + 0.26 * lines * ramp(high, 4.2, 5.6)
    blaze = 1.8 * np.exp(-((wide / np.maximum(reach, 0.30)) ** 2)) * front
    blaze *= 1 - ramp(high + 0.42 * lines + 0.9 * ragged, 5.4, 9.2)
    forehead = 0.60 * ramp(lines, -0.9, 1.1) * front * ramp(high, 4.4, 5.2)
    forehead *= ramp(high + ragged, 9.2, 6.4) * ramp(wide, 2.9, 1.0)
    socket = 2.2 * _bump(p, (1.70, -3.9, 3.5), (1.55, 2.2, 0.90))
    under = 1.9 * _bump(p, (2.2, -3.6, 2.8), (1.55, 2.4, 1.00))
    outer = 1.3 * _bump(p, (3.3, -2.2, 3.2), (1.15, 1.7, 0.80))
    mask = _union(
        muzzle, blaze, socket, forehead, under * (1 + 0.7 * ragged), outer * (1 + 1.2 * ragged)
    )
    base = 0.50 + 0.10 * ragged
    base += 0.33 * _bump(p, (2.9, -2.1, 2.2), (2.7, 3.0, 2.4))  # brown runs out over the cheeks
    base += 0.30 * np.exp(-((wide / 2.3) ** 2)) * front * ramp(high + ragged, 8.0, 5.2)
    base -= 0.12 * _bump(p, (1.9, -3.0, 5.3), (1.1, 1.8, 0.65))
    base -= 0.20 * _bump(p, (2.9, -2.3, 5.6), (1.0, 1.6, 0.80))
    base -= 0.26 * ramp(high, 6.4, 7.6) + 0.10 * ramp(p[:, 1], 0.0, 2.4 * CM)
    shade = base + (0.99 - base) * np.clip(mask, 0, 1)
    shade -= 0.20 * _bump(p, (0, -4.4, 0.2), (2.6, 2.6, 0.9))
    shade = np.maximum(shade, 0.97 * ramp(eye_gap(p) + 0.05 * ragged, 0.42, 0.10))
    return np.maximum(shade, 0.98 * ear_mask(p))


def _trunk(p: Field) -> Field:
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    warp = 0.55 * waves(p, 11, 0.09) + 0.30 * waves(p, 12, 0.035)
    fleck = 0.5 * waves(p, 13, 0.030) + 0.4 * waves(p, 14, 0.016)
    shade = 0.42 + 0.23 * ramp(y, -0.13, 0.05) + 0.11 * ramp(z, 0.215, 0.170)
    shade += 0.09 + 0.13 * ramp(z, 0.235, 0.315) * ramp(y + 0.012 * warp, -0.140, -0.080)  # saddle
    shade += 0.05 * ramp(x, 0.024, 0.0) * ramp(z, 0.25, 0.31) * ramp(y, -0.14, -0.05)
    withers = ramp(z, 0.265, 0.315) * ramp(y, -0.205, -0.110) * ramp(y, 0.030, -0.080)
    shade += 0.15 * withers * (0.75 + 0.6 * fleck)
    shade -= 0.02 * ramp(y, 0.085, 0.135) * ramp(x, 0.012, 0.030)
    lean = y + 0.30 * (z - 0.27) + 0.010 * warp
    shade -= 0.30 * np.exp(-(((lean + 0.074) / 0.032) ** 2) - ((z - 0.268) / 0.032) ** 2)
    shade += 0.05 * np.exp(-(((lean - 0.068) / 0.044) ** 2) - ((z - 0.255) / 0.040) ** 2)
    # Ghost tabby: broken bars that never quite close.
    bars = 0.5 * np.sin(2 * np.pi * lean / 0.046 + 1.8 * warp)
    flank = ramp(z, 0.165, 0.205) * ramp(-y, 0.12, 0.05)
    shade += 0.07 * bars * flank * np.clip(0.9 + 0.5 * fleck, 0, 1.6)
    front = ramp(-y, 0.10, 0.17)
    shade += 0.15 * front * ramp(x, 0.022, 0.060) * ramp(z, 0.30, 0.24)
    shade -= 0.19 * front * ramp(x, 0.030, 0.004) * ramp(z, 0.17, 0.21)
    shade -= 0.22 * ramp(z, 0.285, 0.370)  # nape and throat run pale up to the crown
    collar = ramp(np.sin(2 * np.pi * (z + 0.30 * x) / 0.030 + 1.3 * warp), 0.0, 0.9)
    collar *= 1 - 0.65 * ramp(y, -0.205, -0.170)  # faint once it has come round the neck
    shade += 0.110 * collar * front * np.clip(0.9 + 0.3 * fleck, 0, 1.5)
    shade += 0.025 * warp + 0.045 * fleck * (1 - 0.6 * front)
    # The black behind each ear runs on over the side of the neck.
    gap = np.hypot((y + 0.166) / 0.025, (z - 0.384) / 0.035) + 0.04 * warp + 0.04 * fleck
    patch = ramp(gap, 1.35, 0.55) * ramp(x, 0.018, 0.034)
    return shade + (np.maximum(shade, 0.97) - shade) * patch


def _legs(p: Field) -> Field:
    warp = 0.6 * waves(p, 21, 0.05) + 0.4 * waves(p, 22, 0.018)
    late = 0.030 * ramp(p[:, 1], -0.09, 0.0)  # the thigh keeps its colour down to the hock
    drop = ramp(p[:, 2] + late + 0.012 * warp, 0.215, 0.070)
    bars = ramp(np.sin(2 * np.pi * p[:, 2] / 0.030 + 1.6 * warp), 0.0, 0.8)
    return 0.69 + 0.30 * drop + 0.09 * bars * (1 - drop) + 0.03 * warp


def darkness(rest: Field, part: Field) -> Field:
    """Zero is the palest throat and one is the seal of nose, ears, paws and tail."""
    x, y, z = np.abs(rest[:, 0]), rest[:, 1], rest[:, 2]
    body, legs = _trunk(rest), _legs(rest)
    limb = np.maximum(ramp(-y, 0.085, 0.120), ramp(y, -0.030, 0.020)) * ramp(x, 0.008, 0.026)
    limb = np.where(part == PAW, 1.0, limb) * ramp(z, 0.245, 0.165)
    shade = np.where(part == HEAD, _face(rest), body + (legs - body) * limb)
    along = np.linalg.norm(rest - np.array([0, 0.150, 0.288]), axis=1)
    tail = body + (0.99 - body) * ramp(along, 0.015, 0.080)
    return np.clip(np.where(part == TAIL, tail, shade), 0, 1)


def bare(rest: Field, part: Field) -> Field:
    """One on nose leather and the lid margin."""
    p = rest / CM
    reach = 0.22 + 0.48 * ramp(p[:, 2], 1.45, 1.95)  # leather narrows down to the lip
    nose = ramp(np.abs(p[:, 0]) - reach, 0.06, -0.02) * ramp(p[:, 1], -5.70, -5.95)
    nose *= ramp(p[:, 2], 1.40, 1.55) * ramp(p[:, 2] + 0.25 * np.abs(p[:, 0]), 2.74, 2.44)
    lids = ramp(eye_gap(rest), 0.050, 0.022)
    return np.where(part == HEAD, np.maximum(np.maximum(nose, lids), 0.7 * lip_line(rest)), 0.0)


def inner_ear(skin: Skin, normals: Field) -> Field:
    """One in the cup of either ear, found by the way the surface faces."""
    turn = np.array(skin.head)[:3, :3]
    local = normals @ (turn / np.linalg.norm(turn[:, 0]))
    outward = np.sign(skin.rest[:, 0]) * local[:, 0]
    facing = ramp(-0.80 * local[:, 1] + 0.60 * outward, 0.05, 0.45)
    inside = ear_share(skin.rest) * ear_inside(skin.rest)
    return np.where(skin.part == HEAD, facing * inside, 0.0)


def lengths(rest: Field, part: Field) -> Field:
    """Guard hair length in metres."""
    z = rest[:, 2]
    trunk = 0.0112 + 0.003 * ramp(z, 0.21, 0.17)
    leg = 0.0032 + 0.0080 * ramp(z, 0.05, 0.20)
    p = rest / CM / HEAD_SCALE * 1.12
    back = ramp(p[:, 1], -5.6, 1.5)
    face = 0.0026 + 0.0065 * back
    nose = np.linalg.norm((p - (0, -6.6, 2.1)) / (1.3, 1.0, 1.0), axis=1)
    face *= 0.40 + 0.60 * ramp(nose, 0.7, 1.7)
    face += 0.0030 * _bump(rest, (3.4, -0.4, 2.0), (1.2, 1.9, 2.2))
    face += 0.0050 * _bump(rest, (2.9, -2.2, 6.0), (1.1, 1.3, 0.9))  # tufts before the ear
    face += (0.0022 - face) * ear_mask(rest)
    face *= 0.55 + 0.45 * ramp(eye_gap(rest), 0.05, 0.5)
    along = np.linalg.norm(rest - np.array([0, 0.150, 0.288]), axis=1)
    tail = 0.0125 - 0.0015 * ramp(along, 0.02, 0.12)
    result = np.where(part == HEAD, face, trunk)
    result = np.where(part == PAW, np.minimum(leg, trunk), result)
    return np.where(part == TAIL, tail, result)

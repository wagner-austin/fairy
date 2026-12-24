"""Seal point markings, hair lengths and bare skin, all authored on the standing cat."""

from __future__ import annotations

import numpy as np
from cat_anatomy import HEAD, PAW, TAIL, Skin, toe_groove
from cat_fields import Field, ramp, waves
from cat_head import (
    HEAD_SCALE,
    above_ear_line,
    ear_axis,
    ear_inside,
    ear_place,
    ear_share,
    eye_gap,
    lip_line,
    tear_duct,
)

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
    behind = ramp(gap, 1.45, 0.50) * ramp(wide, 2.0, 3.2) * ramp(p[:, 1] / CM, -1.70, -1.00)
    return np.maximum(ear_share(p), behind)


def _face(p: Field) -> Field:
    wide = np.abs(p[:, 0]) / CM
    front = ramp(p[:, 1], -0.5 * CM, -2.4 * CM)
    ragged = 0.24 * waves(p, 31, 0.9 * CM) + 0.14 * waves(p, 32, 0.35 * CM)
    high = p[:, 2] / CM
    muzzle = 2.4 * _bump(p, (0.4, -5.8, 2.3), (2.3, 2.6, 1.9))
    # Hair by hair the blaze frays into uneven lines that run up over the forehead.
    along = p * np.array([1.0, 0.07, 0.07])
    lines = 0.7 * waves(along, 33, 0.24 * CM) + 0.8 * waves(along, 37, 0.12 * CM)
    reach = 1.45 - 0.52 * np.clip(high - 4.0, 0, 1.8) + 0.24 * lines * ramp(high, 4.0, 5.2)
    blaze = np.exp(-((wide / np.maximum(reach, 0.30)) ** 2)) * front
    blaze *= (1.8 - 1.0 * ramp(high, 4.4, 5.6)) * (1 + 0.45 * lines * ramp(high, 4.6, 5.6))
    blaze *= 1 - ramp(high + 0.60 * lines + 0.9 * ragged, 5.4, 8.4)
    # There it opens into a fan of dark strands with the brown of the brows between them.
    forehead = (0.64 + 0.26 * np.clip(lines, -1.3, 0.9)) * front * ramp(high, 4.2, 5.0)
    forehead *= ramp(high - 0.22 * lines, 8.5, 6.7) * ramp(wide - 0.25 * lines, 3.0, 0.7)
    # From the inner foot of each ear a black spur runs onto the crown.
    spur = 1.2 * _bump(p, (1.75, -3.2, 6.9), (0.62, 1.5, 0.55)) * (1 + 0.4 * lines)
    socket = 2.2 * _bump(p, (1.75, -3.9, 3.7), (1.60, 2.2, 1.05)) * (1 + 0.6 * ragged)
    under = 1.9 * _bump(p, (2.2, -3.6, 2.8), (1.55, 2.4, 1.00))
    outer = 1.3 * _bump(p, (3.3, -2.2, 3.2), (1.15, 1.7, 0.80))
    mask = _union(
        muzzle,
        blaze,
        socket,
        forehead,
        spur,
        under * (1 + 0.7 * ragged),
        outer * (1 + 1.2 * ragged),
    )
    base = 0.58 + 0.10 * ragged
    base += 0.33 * _bump(p, (2.9, -2.1, 2.2), (2.7, 3.0, 2.4))  # brown runs out over the cheeks
    base += 0.30 * np.exp(-((wide / 2.3) ** 2)) * front * ramp(high + ragged, 8.0, 5.2)
    base -= 0.12 * _bump(p, (1.9, -3.0, 5.3), (1.1, 1.8, 0.65))
    base -= 0.30 * _bump(p, (2.9, -2.2, 5.6), (1.0, 1.7, 0.85))
    base -= 0.20 * ramp(high, 6.4, 7.4) + 0.20 * ramp(p[:, 1], 0.2 * CM, 2.4 * CM)
    shade = base + (0.99 - base) * np.clip(mask, 0, 1)
    # Towards the jaw the mask pales into the throat before the head ends.
    jaw = ramp(high - 0.50 * wide + 0.35 * ragged, 1.45, -0.20) * ramp(wide, 0.8, 2.2)
    shade += (0.78 - shade) * 0.75 * jaw
    chin = ramp(high + 0.3 * ragged, 1.30, 0.70) * ramp(wide, 2.4, 1.0)
    shade += (0.90 - shade) * 0.90 * chin
    # Brown skin tones show through the thin hair below each eye.
    below = _bump(p, (1.65, -4.4, 3.42), (0.95, 2.2, 0.24))
    shade -= 0.15 * below * (1 + 0.8 * ragged)
    shade = np.maximum(shade, 0.97 * ramp(eye_gap(p) + 0.05 * ragged, 0.30, 0.08))
    shade -= 0.26 * tear_duct(p, 0.0040)
    across, _ = ear_place(p)
    ear = 0.98 - 0.07 * ear_share(p) * ramp(1 - np.abs(across), 0.05, 0.45)  # brown shines through
    return np.maximum(shade, ear * ear_mask(p))


def _trunk(p: Field) -> Field:
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    warp = 0.55 * waves(p, 11, 0.09) + 0.30 * waves(p, 12, 0.035)
    fleck = 0.5 * waves(p, 13, 0.030) + 0.4 * waves(p, 14, 0.016)
    shade = 0.41 + 0.17 * ramp(y, -0.14, 0.05) + 0.11 * ramp(z, 0.215, 0.170)
    # The shoulder is brown too, so the back does not begin with an edge behind it.
    shoulder = ramp(y, -0.190, -0.150) * ramp(y, 0.030, -0.030) * ramp(z, 0.160, 0.205)
    shade += 0.10 * shoulder * ramp(x, 0.018, 0.042)
    shade += 0.09 + 0.12 * ramp(z, 0.235, 0.315) * ramp(y + 0.012 * warp, -0.115, -0.010)  # saddle
    shade += 0.03 * ramp(x, 0.024, 0.0) * ramp(z, 0.25, 0.31) * ramp(y, -0.05, 0.04)
    withers = ramp(z, 0.265, 0.315) * ramp(y, -0.120, -0.045) * ramp(y, 0.040, -0.040)
    shade -= 0.23 * withers * (1 + 0.3 * fleck)  # brown leads into the dark of the back
    shade -= 0.11 * ramp(y, 0.095, 0.145) * ramp(z, 0.275, 0.225)  # the back of the thighs
    # Brown over the croup, with the dark of the tail running up along the spine.
    shade -= 0.17 * ramp(y, -0.04, 0.05) * ramp(y, 0.190, 0.120) * ramp(z, 0.262, 0.292)
    lean = y + 0.30 * (z - 0.27) + 0.010 * warp
    reach = np.where(lean < -0.074, 0.026, 0.052)  # the pale patch fades slowly into the back
    shade -= 0.16 * np.exp(-(((lean + 0.074) / reach) ** 2) - ((z - 0.258) / 0.034) ** 2)
    shade += 0.15 * np.exp(-(((lean - 0.100) / 0.046) ** 2) - ((z - 0.250) / 0.040) ** 2)
    # Ghost tabby: broken bars that never quite close.
    bars = 0.5 * np.sin(2 * np.pi * lean / 0.040 + 1.4 * warp)
    flank = ramp(z, 0.165, 0.205) * ramp(-y, 0.180, 0.130) * ramp(x, 0.010, 0.034)
    shade += 0.13 * bars * flank * np.clip(0.9 + 0.5 * fleck, 0, 1.6)
    front = ramp(-y, 0.10, 0.17)
    shade += 0.10 * front * ramp(x, 0.022, 0.060) * ramp(z, 0.30, 0.24)
    shade -= 0.05 * front * ramp(x, 0.030, 0.004) * ramp(z, 0.17, 0.21)
    # Sides of the neck run pale up to the crown; the nape between them keeps its brown.
    aside = 0.25 * ramp(z, 0.285, 0.370) * ramp(y, -0.212, -0.182)  # but not under the jaw
    shade -= aside * (ramp(x, 0.004, 0.036) - 0.22 * ramp(y, -0.20, -0.16))
    collar = ramp(np.sin(2 * np.pi * (z + 0.30 * x) / 0.030 + 1.3 * warp), 0.0, 0.9)
    collar *= 1 - 0.65 * ramp(y, -0.205, -0.170)  # faint once it has come round the neck
    shade += 0.080 * collar * front * np.clip(0.9 + 0.3 * fleck, 0, 1.5)
    shade += 0.020 * warp + 0.022 * fleck * (1 - 0.6 * front)
    # The brown of the jaw runs down over the throat, so no edge parts the face from the neck.
    throat = ramp(z, 0.258, 0.322) * ramp(y, -0.165, -0.200) * ramp(x, 0.060, 0.028)
    shade += 0.17 * throat * (1 + 0.25 * fleck)
    # The black behind each ear runs on over the side of the neck.
    gap = np.hypot((y + 0.176) / 0.018, (z - 0.380) / 0.038) + 0.14 * warp + 0.14 * fleck
    patch = ramp(gap, 1.85, 0.30) * ramp(x, 0.018, 0.034)
    return shade + (np.maximum(shade, 0.97) - shade) * patch


def _legs(p: Field) -> Field:
    warp = 0.6 * waves(p, 21, 0.05) + 0.4 * waves(p, 22, 0.018)
    late = 0.030 * ramp(p[:, 1], -0.09, 0.0)  # the thigh keeps its colour down to the hock
    drop = ramp(p[:, 2] + late + 0.012 * warp, 0.205, 0.040)
    bars = ramp(np.sin(2 * np.pi * p[:, 2] / 0.026 + 1.6 * warp), 0.0, 0.8)
    top = 0.69 + 0.09 * ramp(p[:, 1], -0.05, 0.05)
    return top + (0.925 - top) * drop + 0.11 * (bars - 0.3) * (1 - drop) + 0.03 * warp


def darkness(rest: Field, part: Field) -> Field:
    """Zero is the palest throat and one is the seal of nose, ears, paws and tail."""
    x, y, z = np.abs(rest[:, 0]), rest[:, 1], rest[:, 2]
    body, legs = _trunk(rest), _legs(rest)
    limb = np.maximum(ramp(-y, 0.085, 0.120), ramp(y, -0.030, 0.020))
    limb *= np.where(y > -0.03, ramp(x, 0.002, 0.012), ramp(x, 0.008, 0.026))
    limb *= ramp(z, 0.245, 0.165)
    limb = np.where(part == PAW, np.maximum(limb, ramp(z, 0.215, 0.140)), limb)
    shade = np.where(part == HEAD, _face(rest), body + (legs - body) * limb)
    along = np.linalg.norm(rest - np.array([0, 0.150, 0.276]), axis=1) * ramp(y, 0.135, 0.160)
    along += 0.016 * waves(rest, 15, 0.022) + 0.010 * waves(rest, 16, 0.010)
    tail = body + (0.99 - body) * ramp(along, 0.012, 0.064)
    shade += (1 - shade) * toe_groove(rest, part)
    return np.clip(np.where(part == TAIL, tail, shade), 0, 1)


def bare(rest: Field, part: Field) -> Field:
    """One on nose leather and the lid margin."""
    p = rest / CM
    reach = 0.16 + 0.56 * ramp(p[:, 2], 1.45, 1.85)  # leather narrows down to the lip
    nose = ramp(np.abs(p[:, 0]) - reach, 0.06, -0.02) * ramp(p[:, 1], -5.70, -5.95)
    nose *= ramp(p[:, 2], 1.40, 1.55) * ramp(p[:, 2] + 0.25 * np.abs(p[:, 0]), 2.74, 2.44)
    lids = 0.55 * ramp(eye_gap(rest), 0.040, 0.018)  # moist, but no mirror like the nose
    cleft = 0.8 * lip_line(rest, 0.7) * ramp(np.abs(p[:, 0]), 1.05, 0.50)
    return np.where(part == HEAD, np.maximum.reduce([nose, lids, cleft]), 0.0)


def inner_ear(skin: Skin, normals: Field) -> Field:
    """One in the cup of either ear, found by the way the surface faces."""
    turn = np.array(skin.head)[:3, :3]
    local = normals @ (turn / np.linalg.norm(turn[:, 0]))
    local[:, 0] *= np.sign(skin.rest[:, 0])
    facing = ramp((local * ear_axis(skin.rest)).sum(axis=1), -0.45, -0.05)
    inside = ear_share(skin.rest) * ear_inside(skin.rest)
    return np.where(skin.part == HEAD, facing * inside, 0.0)


def lengths(rest: Field, part: Field) -> Field:
    """Guard hair length in metres."""
    z = rest[:, 2]
    trunk = 0.0130 + 0.002 * ramp(z, 0.21, 0.17)
    trunk -= 0.0045 * ramp(-rest[:, 1], 0.09, 0.16)  # short and dense on neck and chest
    trunk -= 0.0015 * ramp(rest[:, 1], 0.05, 0.12)
    leg = 0.0023 + 0.0021 * ramp(z, 0.022, 0.040) + 0.0062 * ramp(z, 0.03, 0.16)
    leg *= 1 - 0.75 * toe_groove(rest, part)
    p = rest / CM / HEAD_SCALE * 1.12
    back = ramp(p[:, 1], -5.6, 1.5)
    face = 0.0034 + 0.0057 * back
    nose = np.linalg.norm((p - (0, -6.6, 2.1)) / (1.3, 1.0, 1.0), axis=1)
    face *= 0.40 + 0.60 * ramp(nose, 0.7, 1.7)
    face += 0.0085 * _bump(rest, (3.4, -0.2, 2.0), (1.8, 2.2, 2.8))  # cheeks lie over the neck
    # Tufts stand along the whole foot of the ear and hide the fold it grows from.
    foot = np.exp(-(((above_ear_line(rest) + 0.0020) / 0.0055) ** 2))
    foot *= ramp(np.abs(rest[:, 0]), 0.012, 0.020) * ramp(rest[:, 1], 0.002, -0.008)
    foot *= ramp(np.abs(rest[:, 0]), 0.044, 0.039)
    across, _ = ear_place(rest)
    ear = 0.0007 + 0.0030 * ramp(1 - np.abs(across), 0.02, 0.25) * ramp(z, 0.102, 0.094)
    face += (ear + 0.0008 * ramp(z, 0.1040, 0.1070) - face) * ear_mask(rest)
    face += 0.0090 * foot
    face *= 1 - 0.65 * lip_line(rest, 1.5)  # hair stops short of the lips
    face *= 0.55 + 0.45 * ramp(eye_gap(rest), 0.05, 0.5)
    along = np.linalg.norm(rest - np.array([0, 0.150, 0.295]), axis=1)
    tail = 0.0125 - 0.0015 * ramp(along, 0.02, 0.12)
    result = np.where(part == HEAD, face, trunk)
    result = np.where(part == PAW, np.minimum(leg, trunk), result)
    return np.where(part == TAIL, tail, result)

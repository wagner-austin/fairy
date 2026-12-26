"""Seal point markings, hair lengths and bare skin, all authored on the standing cat.

The drawing below carries the edges, bars and flecks. How dark each region is overall comes from
``CAT_TONES``, a private table of corrections measured on her sheets a centimetre or two apart.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
from cat_fields import Field, ramp, waves
from cat_head import (
    above_ear_line,
    ear_axis,
    ear_inside,
    ear_place,
    ear_share,
    eye_gap,
    lip_line,
    tear_duct,
)
from cat_sculpt import tail_lead, tail_path
from cat_skin import Skin

CM = 0.01
TONES = "07af6d60fb80ca9db221d085371cc0f179c31cc745c8ad0f6e13cde4d5fb12b5"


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
    muzzle = 2.0 * _bump(p, (0.3, -5.8, 2.5), (1.85, 2.6, 1.45))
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
    under = 1.6 * _bump(p, (2.1, -3.6, 2.9), (1.30, 2.4, 0.85))
    outer = 1.0 * _bump(p, (3.2, -2.2, 3.4), (1.05, 1.7, 0.65))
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
    base += 0.24 * _bump(p, (2.9, -2.1, 2.2), (2.7, 3.0, 2.4))  # brown runs out over the cheeks
    base += 0.30 * np.exp(-((wide / 2.3) ** 2)) * front * ramp(high + ragged, 8.0, 5.2)
    base -= 0.12 * _bump(p, (1.9, -3.0, 5.3), (1.1, 1.8, 0.65))
    base -= 0.30 * _bump(p, (2.9, -2.2, 5.6), (1.0, 1.7, 0.85))
    base -= 0.20 * ramp(high, 6.4, 7.4) + 0.20 * ramp(p[:, 1], 0.2 * CM, 2.4 * CM)
    shade = base + (0.99 - base) * np.clip(mask, 0, 1)
    # Towards the jaw the mask pales into the throat before the head ends.
    jaw = ramp(high - 0.50 * wide + 0.35 * ragged, 1.45, -0.20) * ramp(wide, 0.8, 2.2)
    shade += (0.74 - shade) * 0.80 * jaw
    # Lip and chin are warm tan under the black of the nose.
    chin = ramp(high + 0.3 * ragged, 1.30, 0.55) * ramp(wide, 2.4, 1.0)
    shade += (0.66 - shade) * 0.92 * chin
    # Brown skin tones show through the thin hair below each eye.
    below = _bump(p, (1.65, -4.4, 3.42), (1.15, 2.2, 0.30))
    shade -= 0.36 * below * (1 + 0.8 * ragged)
    shade = np.maximum(shade, 0.93 * ramp(eye_gap(p) + 0.03 * ragged, 0.10, 0.025))
    shade -= 0.26 * tear_duct(p, 0.0040)
    across, _ = ear_place(p)
    ear = 0.98 - 0.07 * ear_share(p) * ramp(1 - np.abs(across), 0.05, 0.45)  # brown shines through
    return np.maximum(shade, ear * ear_mask(p))


def flat_back(p: Field) -> Field:
    """One along the level top of the back, which from behind is seen along its hairs."""
    level = np.exp(-(((p[:, 1] + 0.050) / 0.065) ** 4)) * ramp(p[:, 2], 0.290, 0.315)
    return level * ramp(np.abs(p[:, 0]), 0.060, 0.030)


def _trunk(p: Field) -> Field:
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    warp = 0.55 * waves(p, 11, 0.09) + 0.30 * waves(p, 12, 0.035)
    fleck = 0.5 * waves(p, 13, 0.030) + 0.4 * waves(p, 14, 0.016)
    shade = 0.50 + 0.17 * ramp(y, -0.17, 0.05) + 0.10 * ramp(z, 0.240, 0.185)
    shade += 0.10 * ramp(z, 0.255, 0.325) * ramp(y + 0.012 * warp, -0.135, -0.020)  # saddle
    shade -= 0.14 * flat_back(p)
    # Ghost tabby: broken bars that never quite close.
    lean = y + 0.30 * (z - 0.27) + 0.010 * warp
    bars = 0.5 * np.sin(2 * np.pi * lean / 0.040 + 1.4 * warp)
    flank = ramp(z, 0.175, 0.215) * ramp(-y, 0.200, 0.150) * ramp(x, 0.010, 0.034)
    shade += 0.11 * bars * flank * np.clip(0.9 + 0.5 * fleck, 0, 1.6)
    front = ramp(-y, 0.12, 0.19)
    collar = ramp(np.sin(2 * np.pi * (z + 0.30 * x) / 0.030 + 1.3 * warp), 0.0, 0.9)
    shade += 0.080 * collar * front * np.clip(0.9 + 0.3 * fleck, 0, 1.5)
    return shade + 0.025 * warp + 0.026 * fleck * (1 - 0.5 * front)


def _limbs(p: Field) -> Field:
    warp = 0.6 * waves(p, 21, 0.05) + 0.4 * waves(p, 22, 0.018)
    late = 0.030 * ramp(p[:, 1], -0.09, 0.0)  # the thigh keeps its colour down to the hock
    drop = ramp(p[:, 2] + late + 0.012 * warp, 0.205, 0.040)
    bars = ramp(np.sin(2 * np.pi * p[:, 2] / 0.026 + 1.6 * warp), 0.0, 0.8)
    top = 0.69 + 0.09 * ramp(p[:, 1], -0.05, 0.05)
    return top + (0.925 - top) * drop + 0.11 * (bars - 0.3) * (1 - drop) + 0.03 * warp


def _measured(p: Field) -> Field:
    """The correction at each point: a smooth blend of the nearest table entries."""
    named = os.environ.get("CAT_TONES", "")
    path = Path(named)
    if not named or not path.is_file():
        raise RuntimeError(f"CAT_TONES names no file ({named!r}); the table {TONES} is private")
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != TONES:
        raise RuntimeError(f"{path} has sha256 {found}, not {TONES}")
    table = np.load(path)
    spots, values, reach = table["at"], table["change"], float(table["reach"])
    out = np.zeros(len(p))
    for part in np.array_split(np.arange(len(p)), max(1, len(p) // 4000)):
        far = ((p[part][:, None] - spots[None]) ** 2).sum(axis=2)
        w = np.exp(-far / (2 * reach**2)) + 1e-9
        out[part] = (w @ values) / w.sum(axis=1)
    return out


def darkness(skin: Skin) -> Field:
    """Zero is the palest throat and one is the seal of nose, ears, paws and tail."""
    p = skin.stand
    q = skin.skull
    inward = ramp(np.abs(p[:, 0]), 0.0, 0.02)
    limb = 0.85 * ramp(p[:, 2], 0.235, 0.130) * inward
    limb = np.maximum(skin.leg * ramp(p[:, 2], 0.245, 0.150), limb)
    trunk = _trunk(p)
    trunk += (_limbs(p) - trunk) * limb
    path, _ = tail_path(p)
    ragged = 0.016 * waves(p, 15, 0.022) + 0.010 * waves(p, 16, 0.010)
    along = np.linalg.norm(p - path[4], axis=1) * ramp(p[:, 1], 0.140, 0.165) + ragged
    trunk += (0.99 - trunk) * ramp(along, 0.004, 0.060) * skin.tail
    # The black of the tail spreads softly over the croup from which it grows.
    root = np.linalg.norm((p - path[6]) / (0.030, 0.040, 0.040), axis=1) + 8 * ragged
    trunk += (0.94 - trunk) * 0.92 * np.exp(-(np.maximum(root, 0) ** 2))
    shade = trunk + (_face(q) - trunk) * skin.head
    ear = skin.head * ear_mask(q)
    out = np.clip(shade + _measured(p) * (1 - ear) * (1 - 0.9 * skin.tail), 0, 1)
    if skin.lid_shift.any():
        # Blend descending upper-lid body smoothly into surrounding seal-mask tone (~0.86)
        # with organic grain, avoiding both pale brow drag and a flat 0.99 dark socket disc.
        lid_move = ramp(np.linalg.norm(skin.lid_shift, axis=1), 0.0005, 0.0040) * (skin.head > 0.5)
        lid_grain = 0.035 * waves(q, 31, 0.9 * CM) + 0.025 * waves(q, 32, 0.35 * CM)
        target_lid = np.clip(0.865 + lid_grain, 0.81, 0.91)
        lid_body = lid_move * ramp(eye_gap(q), 0.025, 0.085)
        out = np.clip(out + (target_lid - out) * (0.75 * lid_body), 0, 1)
    return out


def bare(skin: Skin) -> Field:
    """One on the lid margin and in the cleft of the lips."""
    q = skin.skull
    lids = 0.55 * ramp(eye_gap(q), 0.040, 0.018)
    cleft = 0.8 * lip_line(q, 0.7) * ramp(np.abs(q[:, 0]) / CM, 1.05, 0.50)
    return np.maximum(lids, cleft) * (skin.head > 0.5)


def inner_ear(skin: Skin, normals: Field) -> Field:
    """One in the cup of either ear, found by the way the surface faces."""
    turn = skin.frame[:3, :3]
    local = normals @ (turn / np.linalg.norm(turn[:, 0]))
    local[:, 0] *= np.sign(skin.skull[:, 0])
    facing = ramp((local * ear_axis(skin.skull)).sum(axis=1), -0.45, -0.05)
    return facing * ear_share(skin.skull) * ear_inside(skin.skull) * (skin.head > 0.5)


def _face_lengths(q: Field) -> Field:
    p = q / CM
    face = 0.0036 + 0.0062 * ramp(p[:, 1], -5.6, 1.5)
    nose = np.linalg.norm((p - (0, -6.6, 2.1)) / (1.3, 1.0, 1.0), axis=1)
    face *= 0.34 + 0.66 * ramp(nose, 0.7, 1.9)
    face += 0.0060 * _bump(q, (3.4, -0.2, 2.0), (1.8, 2.2, 2.8))  # cheeks lie over the neck
    # Tufts stand along the whole foot of the ear and hide the fold it grows from.
    foot = np.exp(-(((above_ear_line(q) + 0.0020) / 0.0055) ** 2))
    foot *= ramp(np.abs(q[:, 0]), 0.012, 0.020) * ramp(q[:, 1], 0.002, -0.008)
    foot *= ramp(np.abs(q[:, 0]), 0.044, 0.039)
    across, _ = ear_place(q)
    z = q[:, 2]
    ear = 0.0007 + 0.0030 * ramp(1 - np.abs(across), 0.02, 0.25) * ramp(z, 0.102, 0.094)
    face += (ear + 0.0008 * ramp(z, 0.1040, 0.1070) - face) * ear_mask(q)
    face += 0.0090 * foot
    face *= 1 - 0.65 * lip_line(q, 1.5)  # hair stops short of the lips
    return face * (0.60 + 0.40 * ramp(eye_gap(q), 0.04, 0.35))


def lengths(skin: Skin) -> Field:
    """Guard hair length in metres."""
    y, z = skin.stand[:, 1], skin.stand[:, 2]
    trunk = 0.0145 + 0.002 * ramp(z, 0.23, 0.19)
    trunk -= 0.0035 * ramp(-y, 0.11, 0.18) + 0.0015 * ramp(y, 0.06, 0.13)
    leg = 0.0023 + 0.0030 * ramp(z, 0.020, 0.040) + 0.0070 * ramp(z, 0.03, 0.15)
    trunk += (np.minimum(leg, trunk) - trunk) * skin.leg
    # Long hairs that start before the tip of the tail meet beyond it in a point.
    down, _ = tail_lead(skin.stand)
    trunk += (0.0135 + 0.0085 * ramp(down, 0.70, 0.90) - trunk) * skin.tail
    trunk += (0.0060 - trunk) * skin.tail * ramp(down, 0.965, 0.995)
    return trunk + (_face_lengths(skin.skull) - trunk) * skin.head

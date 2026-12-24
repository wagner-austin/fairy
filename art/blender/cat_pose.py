"""The curled pose: trunk, neck, limbs and tail bent along their own middle lines.

Every part is a chain. Its middle line in the standing cat is cut into stations, and each station
has a turn: which way she heads there, how far it is raised, and how far it leans to her left.
The turns blend from station to station and the line is laid out again along them, so the skin
bends without a cut at any joint. Metres, x to her left, y back, z up; the pose rests on ``z = 0``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from cat_fields import Field, Triple, ramp, unit
from cat_sculpt import HEAD_AT, HEAD_GROW, mean, settled, tail_lead, tail_line

Carried = tuple[Field, Field]  # points and directions


@dataclass(frozen=True)
class Chain:
    """Stations along a middle line, where it runs in the standing cat, and its turns there."""

    at: tuple[float, ...]
    rest: tuple[Triple, ...]
    turns: tuple[Triple, ...]  # heading (0 faces the viewer, 90 the right), raise, lean; degrees


SPINE = Chain(  # by the way forward from the middle of the trunk
    (-0.16, -0.06, 0.04, 0.13),
    ((0, 0.16, 0.245), (0, 0.06, 0.250), (0, -0.04, 0.250), (0, -0.13, 0.255)),
    ((142, 18, 20), (117, 7, 17), (77, -9, 8), (36, 8, 0)),
)
RUMP = (-0.142, 0.000, 0.080)  # where the first station of the trunk comes to lie
NECK = Chain(  # by the share of the way from the shoulders to the skull
    (0.0, 0.35, 0.70, 1.0),
    ((0, -0.150, 0.270), (0, -0.185, 0.285), (0, -0.215, 0.300), (0, -0.2415, 0.3119)),
    ((36, 0, 0), (22, -14, 0), (4, -12, 0), (-12, -2, 0)),
)


@dataclass(frozen=True)
class Limb:
    """Hip or shoulder to toes by height in the standing cat: middle line of a right limb, raise."""

    at: tuple[float, ...]
    rest: tuple[Triple, ...]

    def lie(self, heading: tuple[float, ...], lift: tuple[float, ...], lean: float) -> Chain:
        """The limb folded: raised from the hanging leg, minus back, 90 level and forward."""
        leans = (lean, 0.4 * lean, *(0.0 for _ in self.at[2:]))
        return Chain(self.at, self.rest, tuple(zip(heading, lift, leans, strict=True)))


_HIND = Limb(  # hip, thigh, knee, knee, heel, heel, toes, toes
    (-0.235, -0.195, -0.160, -0.140, -0.102, -0.084, -0.030, -0.012),
    (
        (-0.036, 0.100, 0.235),
        (-0.040, 0.095, 0.195),
        (-0.041, 0.097, 0.160),
        (-0.040, 0.107, 0.140),
        (-0.039, 0.130, 0.102),
        (-0.041, 0.138, 0.084),
        (-0.046, 0.129, 0.030),
        (-0.050, 0.117, 0.012),
    ),
)
_FORE = Limb(  # shoulder, upper arm, elbow, elbow, wrist, wrist, toes, toes
    (-0.235, -0.205, -0.172, -0.150, -0.060, -0.034, -0.024, -0.012),
    (
        (-0.030, -0.135, 0.235),
        (-0.031, -0.133, 0.205),
        (-0.034, -0.134, 0.172),
        (-0.034, -0.138, 0.150),
        (-0.032, -0.159, 0.060),
        (-0.030, -0.166, 0.034),
        (-0.030, -0.170, 0.024),
        (-0.032, -0.178, 0.012),
    ),
)
_ARM = (0, -40, -50, 72, 82, 56, 24, 4)
_NEAR_ARM = (0, -18, -28, 78, 87, 60, 26, 6)  # its elbow stays under her and out of sight
LIMBS = {
    "hind right": _HIND.lie(
        (112, 102, 98, 98, 98, 96, 94, 92), (35, 70, 74, -48, -48, 84, 88, 14), 12
    ),
    "hind left": _HIND.lie(
        (118, 122, 122, 120, 116, 112, 110, 110), (50, 88, 92, -62, -62, 92, 92, 20), 10
    ),
    "fore right": _FORE.lie((36, 36, 37, 38, 34, 22, 12, 8), _NEAR_ARM, 0),
    "fore left": _FORE.lie((38, 38, 35, 31, 24, 15, 8, 4), _ARM, 0),
}
# Which way the tail runs from the croup to its tip: round the haunch and along the front.
TAIL = (
    (-0.22, -0.10, -0.97),
    (-0.08, -0.18, -0.98),
    (0.12, -0.66, -0.76),
    (0.50, -0.72, -0.52),
    (0.86, -0.50, -0.08),
    (0.98, -0.10, 0.00),
    (0.98, 0.12, 0.00),
    (0.95, 0.30, 0.00),
)
_FINE = 96


def _turned(turns: Field) -> Field:
    """Rotations from headings, raises and leans in degrees."""
    a, b, c = np.radians(turns).T
    nought, one = np.zeros(len(a)), np.ones(len(a))
    head = [np.cos(a), -np.sin(a), nought, np.sin(a), np.cos(a), nought, nought, nought, one]
    lean = [np.cos(c), nought, np.sin(c), nought, one, nought, -np.sin(c), nought, np.cos(c)]
    lift = [one, nought, nought, nought, np.cos(b), np.sin(b), nought, -np.sin(b), np.cos(b)]
    return np.asarray(
        np.stack(head, 1).reshape(-1, 3, 3)
        @ np.stack(lean, 1).reshape(-1, 3, 3)
        @ np.stack(lift, 1).reshape(-1, 3, 3)
    )


class _Line:
    """A middle line laid out anew: at each place where it was, where it is and how it is turned."""

    def __init__(self, at: Field, rest: Field, turn: Field, start: Field) -> None:
        self.at, self.rest, self.turn = at, rest, turn
        way = np.einsum("nij,nj->ni", 0.5 * (turn[1:] + turn[:-1]), np.diff(rest, axis=0))
        self.now = start + np.concatenate([np.zeros((1, 3)), np.cumsum(way, axis=0)])

    def carry(self, s: Field, p: Field, d: Field) -> Carried:
        """Points and directions that belong to the places ``s``."""
        i = np.clip(np.searchsorted(self.at, s) - 1, 0, len(self.at) - 2)
        t = np.clip((s - self.at[i]) / (self.at[i + 1] - self.at[i]), 0, 1)[:, None]
        rest = self.rest[i] * (1 - t) + self.rest[i + 1] * t
        now = self.now[i] * (1 - t) + self.now[i + 1] * t
        turn = self.turn[i] * (1 - t[..., None]) + self.turn[i + 1] * t[..., None]
        return now + np.einsum("nij,nj->ni", turn, p - rest), np.einsum("nij,nj->ni", turn, d)


def _line(chain: Chain, start: Field, side: float = 1.0) -> _Line:
    """Cut a chain fine and lay it out from where its first station comes to lie."""
    at = np.linspace(chain.at[0], chain.at[-1], _FINE)
    rest = np.array(chain.rest, dtype=float) * (side, 1, 1)
    turns = np.array(chain.turns, dtype=float)

    def fine(rows: Field) -> Field:
        out = np.stack([np.interp(at, chain.at, column) for column in rows.T], axis=1)
        for _ in range(10):  # joints are round, not folded
            out[1:-1] = 0.25 * out[:-2] + 0.5 * out[1:-1] + 0.25 * out[2:]
        return out

    return _Line(at, fine(rest), _turned(fine(turns)), start)


def _tail(p: Field, root: Field, start: Field) -> _Line:
    """The tail's own line, each piece turned the shortest way from the one before."""
    rest = tail_line(p)
    at = np.linspace(0, 1, len(rest))
    way = unit(np.gradient(rest, axis=0))
    stations = np.linspace(0, 1, len(TAIL))
    aims = unit(np.stack([np.interp(at, stations, c) for c in np.array(TAIL).T], axis=1))
    turn, turns = root, []
    for a, b in zip(way, aims, strict=True):
        a = turn @ a
        axis, cos = np.cross(a, b), float(a @ b)
        k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
        turn = (np.eye(3) + k + k @ k / (1 + cos)) @ turn
        turns.append(turn)
    return _Line(at, rest, np.array(turns), start)


def _limb_share(p: Field, tail: Field) -> dict[str, Field]:
    """How far each point follows a limb and not the trunk."""
    x, y, z = p.T
    free = ramp(z, 0.156, 0.140)
    hind = ramp(z, 0.245, 0.165) * ramp(y, 0.015, 0.070) * ramp(np.abs(x), 0.004, 0.026)
    fore = ramp(z, 0.220, 0.152) * ramp(y, -0.060, -0.100) * ramp(np.abs(x), 0.004, 0.022)
    hind = np.maximum(hind, free * (y > -0.02)) * (1 - tail)
    fore = np.maximum(fore, free * (y <= -0.02))
    shares = {}
    for name, share in (("hind", hind), ("fore", fore)):
        shares[f"{name} right"] = share * (x < 0)
        shares[f"{name} left"] = share * (x >= 0)
    return shares


def _rested(p: Field) -> Field:
    """Nothing sinks into the seat: what would lie below it spreads out on top of it."""
    soft = 0.006
    p = p.copy()
    p[:, 2] = soft * np.logaddexp(0.0, p[:, 2] / soft)
    return p


def _folds(rest: Field, p: Field, e: Field, head: Field, tail: Field) -> Field:
    """How far a joint has folded or pulled the skin, nought to one, off the head and the paws."""
    was, now = (np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) for v in (rest, p))
    pull = np.abs(np.log(np.maximum(now, 1e-5) / np.maximum(was, 1e-5)))
    near = np.maximum(np.bincount(e.ravel(), minlength=len(p)), 1)
    strain = (np.bincount(e[:, 0], pull, len(p)) + np.bincount(e[:, 1], pull, len(p))) / near
    for _ in range(12):
        strain = mean(e, strain[:, None])[:, 0]
    fold = ramp(strain, 0.10, 0.35)
    # Neck and tail root bend along their whole length, which no single edge gives away.
    neck = ramp(rest[:, 1], -0.105, -0.140) * ramp(rest[:, 2], 0.170, 0.215)
    root = tail * ramp(tail_lead(rest)[0], 0.40, 0.20)
    fold = np.maximum(fold, np.maximum(0.9 * neck, 0.6 * root))
    return fold * (1 - ramp(head, 0.0, 0.3)) * ramp(rest[:, 2], 0.030, 0.045)


def curled(
    p: Field, d: Field, tail: Field, head: Field, e: Field
) -> tuple[Field, Field, Field, Field]:
    """Lay the standing points down; returns points, directions, the head's frame and the folds."""
    spine = _line(SPINE, np.array(RUMP))
    out, way = spine.carry(-p[:, 1], p, d)

    def at_trunk(spot: Triple) -> Field:
        return spine.carry(np.array([-spot[1]]), np.array([spot]), np.zeros((1, 3)))[0][0]

    for name, share in _limb_share(p, tail).items():
        side = 1.0 if name.endswith("right") else -1.0
        chain = LIMBS[name]
        first = chain.rest[0]
        limb = _line(chain, at_trunk((side * first[0], first[1], first[2])), side)
        there, thither = limb.carry(-p[:, 2], p, d)
        out += (there - out) * share[:, None]
        way += (thither - way) * share[:, None]
    root = _tail(p, spine.turn[0], at_trunk(tuple(tail_line(p)[0])))
    there, thither = root.carry(tail_lead(p)[0], p, d)
    out += (there - out) * tail[:, None]
    way += (thither - way) * tail[:, None]
    neck = _line(NECK, at_trunk(NECK.rest[0]))
    up = p[:, 2] - 0.90 * p[:, 1]
    s = np.clip((up - 0.415) / (0.530 - 0.415), 0, 1)
    there, thither = neck.carry(s, p, d)
    share = (ramp(p[:, 1], -0.095, -0.160) * ramp(up, 0.345, 0.440))[:, None]
    out += (there - out) * share
    way += (thither - way) * share
    corners = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
    whole, _ = neck.carry(np.ones(4), corners * HEAD_GROW + HEAD_AT, corners)
    frame = np.eye(4)
    frame[:3, 3] = whole[0]
    frame[:3, :3] = (whole[1:] - whole[0]).T
    # Where a fold has pushed hairs of two directions together, they comb each other smooth.
    body = ((1 - ramp(head, 0.0, 0.3)) * (1 - tail) * ramp(p[:, 2], 0.045, 0.090))[:, None]
    for _ in range(90):
        way = unit(way + 0.8 * body * (mean(e, way) - way))
    out = _rested(out)
    fold = _folds(p, out, e, head, tail)
    return _rested(settled(out, e, fold, 160)), unit(way), frame, fold

"""The cat's single pose owner: standing head turns and curled lying chains as one value.

Every pose is an immutable ``Pose`` value. A pose is either standing (``lying is None``) or
lying down (``lying is not None``); there is no continuous interpolation path between standing
and lying poses yet. Metres, x to her left, y back, z up; lying poses rest on ``z = 0``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

import numpy as np
from cat_fields import Field, IntField, Triple, ramp, unit
from cat_sculpt import HEAD_AT, HEAD_GROW, mean, settled, tail_lead, tail_line

Carried = tuple[Field, Field]  # points and directions
_STAND_NECK: Final[Field] = np.array([0.0, -0.205, 0.315], dtype=np.float64)


def _require_finite_scalar(value: float, name: str) -> None:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")


def _require_finite_triple(triple: Triple, name: str) -> None:
    if len(triple) != 3 or not all(math.isfinite(v) for v in triple):
        raise ValueError(f"{name} must be 3 finite numbers, got {triple!r}")


@dataclass(frozen=True)
class Chain:
    """Stations along a middle line, where it runs in the standing cat, and its turns there."""

    at: tuple[float, ...]
    rest: tuple[Triple, ...]
    turns: tuple[Triple, ...]  # heading (0 faces the viewer, 90 the right), raise, lean; degrees

    def __post_init__(self) -> None:
        if len(self.at) < 2 or len(self.rest) != len(self.at) or len(self.turns) != len(self.at):
            raise ValueError("chain must have at least 2 stations of matching lengths")
        for idx, s in enumerate(self.at):
            _require_finite_scalar(s, f"at[{idx}]")
            _require_finite_triple(self.rest[idx], f"rest[{idx}]")
            _require_finite_triple(self.turns[idx], f"turns[{idx}]")
        if any(b <= a for a, b in zip(self.at, self.at[1:], strict=False)):
            raise ValueError("chain station parameters must be strictly increasing")


SPINE = Chain(  # by the way forward from the middle of the trunk
    (-0.16, -0.06, 0.04, 0.13),
    ((0.0, 0.16, 0.245), (0.0, 0.06, 0.250), (0.0, -0.04, 0.250), (0.0, -0.13, 0.255)),
    ((142.0, 18.0, 20.0), (117.0, 7.0, 17.0), (77.0, -9.0, 8.0), (36.0, 8.0, 0.0)),
)
RUMP: Triple = (-0.142, 0.000, 0.080)  # where the first station of the trunk comes to lie
NECK = Chain(  # by the share of the way from the shoulders to the skull
    (0.0, 0.35, 0.70, 1.0),
    ((0.0, -0.150, 0.270), (0.0, -0.185, 0.285), (0.0, -0.215, 0.300), (0.0, -0.2415, 0.3119)),
    ((36.0, 0.0, 0.0), (22.0, -14.0, 0.0), (4.0, -12.0, 0.0), (-12.0, -2.0, 0.0)),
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
_ARM = (0.0, -40.0, -50.0, 72.0, 82.0, 56.0, 24.0, 4.0)
_NEAR_ARM = (0.0, -18.0, -28.0, 78.0, 87.0, 60.0, 26.0, 6.0)  # elbow stays under her out of sight
LIMBS: dict[str, Chain] = {
    "hind right": _HIND.lie(
        (112.0, 102.0, 98.0, 98.0, 98.0, 96.0, 94.0, 92.0),
        (35.0, 70.0, 74.0, -48.0, -48.0, 84.0, 88.0, 14.0),
        12.0,
    ),
    "hind left": _HIND.lie(
        (118.0, 122.0, 122.0, 120.0, 116.0, 112.0, 110.0, 110.0),
        (50.0, 88.0, 92.0, -62.0, -62.0, 92.0, 92.0, 20.0),
        10.0,
    ),
    "fore right": _FORE.lie((36.0, 36.0, 37.0, 38.0, 34.0, 22.0, 12.0, 8.0), _NEAR_ARM, 0.0),
    "fore left": _FORE.lie((38.0, 38.0, 35.0, 31.0, 24.0, 15.0, 8.0, 4.0), _ARM, 0.0),
}
# Which way the tail runs from the croup to its tip: round the haunch and along the front.
TAIL: tuple[Triple, ...] = (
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


@dataclass(frozen=True)
class Limbs:
    """The four folded limb chains of a lying pose."""

    hind_right: Chain
    hind_left: Chain
    fore_right: Chain
    fore_left: Chain

    def by_name(self, name: str) -> Chain:
        """Look up one limb chain by canonical side name."""
        mapping: dict[str, Chain] = {
            "hind right": self.hind_right,
            "hind left": self.hind_left,
            "fore right": self.fore_right,
            "fore left": self.fore_left,
        }
        if name not in mapping:
            raise ValueError(f"unknown limb {name!r}; expected one of {sorted(mapping)}")
        return mapping[name]


@dataclass(frozen=True)
class Lying:
    """All chains and resting origin defining a lying pose."""

    spine: Chain
    rump: Triple
    neck: Chain
    limbs: Limbs
    tail: tuple[Triple, ...]
    neck_stretch: float = 1.0

    def __post_init__(self) -> None:
        _require_finite_triple(self.rump, "rump")
        _require_finite_scalar(self.neck_stretch, "neck_stretch")
        if self.neck_stretch <= 0.0:
            raise ValueError(f"neck_stretch must be positive, got {self.neck_stretch!r}")
        if len(self.tail) < 2:
            raise ValueError(f"tail must have at least 2 aim directions, got {len(self.tail)}")
        for idx, aim in enumerate(self.tail):
            _require_finite_triple(aim, f"tail[{idx}]")
            if aim[0] * aim[0] + aim[1] * aim[1] + aim[2] * aim[2] <= 1e-12:
                raise ValueError(f"tail[{idx}] must be non-zero")


@dataclass(frozen=True)
class Pose:
    """One value describing how the cat is posed.

    A pose is either standing (``lying is None``) or lying down (``lying is not None``);
    there is no continuous interpolation path between standing and lying poses yet.
    """

    yaw: float = 0.0  # standing head turn, degrees to her left
    nod: float = 0.0  # standing head nod, degrees chin up
    rise: float = 0.0  # standing head rise, metres
    drowsy: float = 0.0  # radians on the ball by which the upper lids have sunk
    close: float = 0.0  # share [0, 1] of the remaining eye opening closed beyond drowsy
    breath: float = 0.0  # metres of ribcage expansion on a lying pose (zero on head/paws/tail/pad)
    lying: Lying | None = None

    def __post_init__(self) -> None:
        _require_finite_scalar(self.yaw, "yaw")
        _require_finite_scalar(self.nod, "nod")
        _require_finite_scalar(self.rise, "rise")
        _require_finite_scalar(self.drowsy, "drowsy")
        _require_finite_scalar(self.close, "close")
        _require_finite_scalar(self.breath, "breath")
        if self.close < 0.0 or self.close > 1.0:
            raise ValueError(f"close must lie in [0, 1], got {self.close!r}")
        if self.breath != 0.0 and self.lying is None:
            raise ValueError("breath is defined only on a lying pose")


LYING: Final[Lying] = Lying(
    spine=SPINE,
    rump=RUMP,
    neck=NECK,
    limbs=Limbs(
        hind_right=LIMBS["hind right"],
        hind_left=LIMBS["hind left"],
        fore_right=LIMBS["fore right"],
        fore_left=LIMBS["fore left"],
    ),
    tail=TAIL,
)

POSES: Final[MappingProxyType[str, Pose]] = MappingProxyType(
    {
        "facing": Pose(rise=-0.006),
        "square": Pose(rise=-0.002),
        "leftward": Pose(yaw=48.0, rise=-0.007),
        "rightward": Pose(yaw=-48.0, rise=-0.007),
        "curled": Pose(drowsy=0.16, lying=LYING),
    }
)

ROOT_POSE: Final[str] = "curled"


def pose_by_name(name: str) -> Pose:
    """Look up a named pose from ``POSES``, refusing any unknown name with the full list."""
    if name not in POSES:
        valid = ", ".join(POSES)
        raise ValueError(f"unknown pose {name!r}; expected one of: {valid}")
    return POSES[name]


def _turned(turns: Field) -> Field:
    """Rotations from headings, raises and leans in degrees."""
    rad = np.radians(turns)
    a, b, c = rad[:, 0], rad[:, 1], rad[:, 2]
    nought = np.zeros(len(a), dtype=np.float64)
    one = np.ones(len(a), dtype=np.float64)
    head = [np.cos(a), -np.sin(a), nought, np.sin(a), np.cos(a), nought, nought, nought, one]
    lean = [np.cos(c), nought, np.sin(c), nought, one, nought, -np.sin(c), nought, np.cos(c)]
    lift = [one, nought, nought, nought, np.cos(b), np.sin(b), nought, -np.sin(b), np.cos(b)]
    return np.asarray(
        np.stack(head, 1).reshape(-1, 3, 3)
        @ np.stack(lean, 1).reshape(-1, 3, 3)
        @ np.stack(lift, 1).reshape(-1, 3, 3),
        dtype=np.float64,
    )


class _Line:
    """A middle line laid out anew: at each place where it was, where it is and how it is turned."""

    def __init__(
        self, at: Field, rest: Field, turn: Field, start: Field, stretch: float = 1.0
    ) -> None:
        self.at: Field = at
        self.rest: Field = rest
        self.turn: Field = turn
        way = np.asarray(
            np.einsum("nij,nj->ni", 0.5 * (turn[1:] + turn[:-1]), np.diff(rest, axis=0)),
            dtype=np.float64,
        )
        if stretch != 1.0:
            way = way * stretch
        self.now: Field = np.asarray(
            start + np.concatenate([np.zeros((1, 3), dtype=np.float64), np.cumsum(way, axis=0)]),
            dtype=np.float64,
        )

    def carry(self, s: Field, p: Field, d: Field) -> Carried:
        """Points and directions that belong to the places ``s``."""
        i = np.clip(np.searchsorted(self.at, s) - 1, 0, len(self.at) - 2)
        t = np.clip((s - self.at[i]) / (self.at[i + 1] - self.at[i]), 0.0, 1.0)[:, None]
        rest = self.rest[i] * (1.0 - t) + self.rest[i + 1] * t
        now = self.now[i] * (1.0 - t) + self.now[i + 1] * t
        turn = self.turn[i] * (1.0 - t[..., None]) + self.turn[i + 1] * t[..., None]
        carried_p = np.asarray(now + np.einsum("nij,nj->ni", turn, p - rest), dtype=np.float64)
        carried_d = np.asarray(np.einsum("nij,nj->ni", turn, d), dtype=np.float64)
        return carried_p, carried_d


def _line(chain: Chain, start: Field, side: float = 1.0, stretch: float = 1.0) -> _Line:
    """Cut a chain fine and lay it out from where its first station comes to lie."""
    if len(chain.at) < 2 or len(chain.rest) != len(chain.at) or len(chain.turns) != len(chain.at):
        raise ValueError("chain must have at least 2 stations of matching lengths")
    if any(b <= a for a, b in zip(chain.at, chain.at[1:], strict=False)):
        raise ValueError("chain station parameters must be strictly increasing")
    at = np.linspace(chain.at[0], chain.at[-1], _FINE)
    side_scale = np.array([side, 1.0, 1.0], dtype=np.float64)
    rest = np.array(chain.rest, dtype=np.float64) * side_scale
    turns = np.array(chain.turns, dtype=np.float64)

    def fine(rows: Field) -> Field:
        out = np.stack([np.interp(at, chain.at, rows[:, col]) for col in range(3)], axis=1)
        for _ in range(10):  # joints are round, not folded
            out[1:-1] = 0.25 * out[:-2] + 0.5 * out[1:-1] + 0.25 * out[2:]
        return np.asarray(out, dtype=np.float64)

    return _Line(at, fine(rest), _turned(fine(turns)), start, stretch=stretch)


def _tail(p: Field, root: Field, start: Field, tail_aims: tuple[Triple, ...] = TAIL) -> _Line:
    """The tail's own line, each piece turned the shortest way from the one before."""
    rest = tail_line(p)
    at = np.linspace(0.0, 1.0, len(rest))
    way = unit(np.asarray(np.gradient(rest, axis=0), dtype=np.float64))
    stations = np.linspace(0.0, 1.0, len(tail_aims))
    tail_arr = np.array(tail_aims, dtype=np.float64)
    aims = unit(np.stack([np.interp(at, stations, tail_arr[:, col]) for col in range(3)], axis=1))
    turn = root
    turns: list[Field] = []
    eye3 = np.eye(3, dtype=np.float64)
    for idx in range(len(way)):
        a = turn @ way[idx]
        b = aims[idx]
        axis = np.cross(a, b)
        cos = float(a @ b)
        k = np.array(
            [
                [0.0, -float(axis[2]), float(axis[1])],
                [float(axis[2]), 0.0, -float(axis[0])],
                [-float(axis[1]), float(axis[0]), 0.0],
            ],
            dtype=np.float64,
        )
        turn = np.asarray((eye3 + k + k @ k / (1.0 + cos)) @ turn, dtype=np.float64)
        turns.append(turn)
    return _Line(at, rest, np.asarray(turns, dtype=np.float64), start)


def _limb_share(p: Field, tail: Field) -> dict[str, Field]:
    """How far each point follows a limb and not the trunk."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    free = ramp(z, 0.156, 0.140)
    hind = ramp(z, 0.245, 0.165) * ramp(y, 0.015, 0.070) * ramp(np.abs(x), 0.004, 0.026)
    fore = ramp(z, 0.220, 0.152) * ramp(y, -0.060, -0.100) * ramp(np.abs(x), 0.004, 0.022)
    hind = np.maximum(hind, free * (y > -0.02)) * (1.0 - tail)
    fore = np.maximum(fore, free * (y <= -0.02))
    shares: dict[str, Field] = {}
    for name, share in (("hind", hind), ("fore", fore)):
        shares[f"{name} right"] = np.asarray(share * (x < 0.0), dtype=np.float64)
        shares[f"{name} left"] = np.asarray(share * (x >= 0.0), dtype=np.float64)
    return shares


def _rested(p: Field) -> Field:
    """Nothing sinks into the seat: what would lie below it spreads out on top of it."""
    soft = 0.006
    out = p.copy()
    out[:, 2] = soft * np.logaddexp(0.0, out[:, 2] / soft)
    return out


def _folds(rest: Field, p: Field, e: IntField, head: Field, tail: Field) -> Field:
    """How far a joint has folded or pulled the skin, nought to one, off the head and the paws."""
    edges = np.asarray(e, dtype=np.intp)
    was = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
    now = np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1)
    pull = np.abs(np.log(np.maximum(now, 1e-5) / np.maximum(was, 1e-5)))
    near = np.maximum(np.bincount(edges.ravel(), minlength=len(p)), 1)
    strain = (
        np.bincount(edges[:, 0], weights=pull, minlength=len(p))
        + np.bincount(edges[:, 1], weights=pull, minlength=len(p))
    ) / near
    for _ in range(12):
        strain = mean(edges, strain[:, None])[:, 0]
    fold = ramp(strain, 0.10, 0.35)
    # Neck and tail root bend along their whole length, which no single edge gives away.
    neck = ramp(rest[:, 1], -0.105, -0.140) * ramp(rest[:, 2], 0.170, 0.215)
    root = tail * ramp(tail_lead(rest)[0], 0.40, 0.20)
    fold = np.maximum(fold, np.maximum(0.9 * neck, 0.6 * root))
    return np.asarray(
        fold * (1.0 - ramp(head, 0.0, 0.3)) * ramp(rest[:, 2], 0.030, 0.045), dtype=np.float64
    )


def _standing(pose: Pose, p: Field, d: Field) -> tuple[Field, Field, Field, Field]:
    """Turn and lift the head on the neck; returns points, directions, head frame and zero folds."""
    s = p[:, 2] - 0.90 * p[:, 1]
    share = ramp(s, 0.440, 0.555) * ramp(p[:, 1], -0.120, -0.185)
    yaw, nod = math.radians(pose.yaw), math.radians(pose.nod)

    def turned(v: Field, amount: Field) -> Field:
        a, b = yaw * amount, -nod * amount
        x, y, z = v.T
        y_rot = y * np.cos(b) - z * np.sin(b)
        z_rot = y * np.sin(b) + z * np.cos(b)
        return np.asarray(
            np.stack(
                [x * np.cos(a) - y_rot * np.sin(a), x * np.sin(a) + y_rot * np.cos(a), z_rot],
                axis=1,
            ),
            dtype=np.float64,
        )

    lift = np.array([0.0, 0.0, pose.rise], dtype=np.float64)
    out = np.asarray(
        turned(p - _STAND_NECK, share) + _STAND_NECK + lift * share[:, None],
        dtype=np.float64,
    )
    corners = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64
    )
    whole = turned(corners * HEAD_GROW + HEAD_AT - _STAND_NECK, np.ones(4, dtype=np.float64))
    whole = whole + _STAND_NECK + lift
    frame = np.eye(4, dtype=np.float64)
    frame[:3, 3] = whole[0]
    frame[:3, :3] = (whole[1:] - whole[0]).T
    return out, turned(d, share), frame, np.zeros(len(p), dtype=np.float64)


def _apply_breath(
    posed: Field,
    stand: Field,
    spine: _Line,
    tail: Field,
    head: Field,
    breath: float,
) -> Field:
    """Expand upper ribcage outward by ``breath`` metres; exact zero on head, paws, tail and pad."""
    limb_any = np.zeros(len(stand), dtype=np.float64)
    for share in _limb_share(stand, tail).values():
        limb_any = np.maximum(limb_any, share)
    ribs = (
        (head == 0.0)
        * (tail == 0.0)
        * (limb_any == 0.0)
        * ramp(stand[:, 1], -0.095, -0.040)
        * ramp(stand[:, 1], 0.100, 0.040)
        * ramp(stand[:, 2], 0.180, 0.230)
        * ramp(posed[:, 2], 0.060, 0.110)
    )
    s = -stand[:, 1]
    idx = np.clip(np.searchsorted(spine.at, s) - 1, 0, len(spine.at) - 2)
    t = np.clip((s - spine.at[idx]) / (spine.at[idx + 1] - spine.at[idx]), 0.0, 1.0)[:, None]
    spine_now = spine.now[idx] * (1.0 - t) + spine.now[idx + 1] * t
    radial = posed - spine_now
    radial[:, 2] = np.maximum(radial[:, 2], 0.0)
    return np.asarray(posed + unit(radial) * (breath * ribs)[:, None], dtype=np.float64)


def _lying(
    lying: Lying,
    p: Field,
    d: Field,
    tail: Field,
    head: Field,
    e: IntField,
    breath: float = 0.0,
) -> tuple[Field, Field, Field, Field]:
    """Lay the standing points down; returns points, directions, the head's frame and the folds."""
    spine = _line(lying.spine, np.array(lying.rump, dtype=np.float64))
    out, way = spine.carry(-p[:, 1], p, d)

    def at_trunk(spot: Triple) -> Field:
        carried_spot, _ = spine.carry(
            np.array([-spot[1]], dtype=np.float64),
            np.array([spot], dtype=np.float64),
            np.zeros((1, 3), dtype=np.float64),
        )
        return np.asarray(carried_spot[0], dtype=np.float64)

    for name, share in _limb_share(p, tail).items():
        side = 1.0 if name.endswith("right") else -1.0
        chain = lying.limbs.by_name(name)
        first = chain.rest[0]
        limb = _line(chain, at_trunk((side * first[0], first[1], first[2])), side)
        there, thither = limb.carry(-p[:, 2], p, d)
        out += (there - out) * share[:, None]
        way += (thither - way) * share[:, None]
    tail_start = tail_line(p)[0]
    root = _tail(
        p,
        spine.turn[0],
        at_trunk((float(tail_start[0]), float(tail_start[1]), float(tail_start[2]))),
        lying.tail,
    )
    there, thither = root.carry(tail_lead(p)[0], p, d)
    out += (there - out) * tail[:, None]
    way += (thither - way) * tail[:, None]
    neck = _line(lying.neck, at_trunk(lying.neck.rest[0]), stretch=lying.neck_stretch)
    up = p[:, 2] - 0.90 * p[:, 1]
    s = np.clip((up - 0.415) / (0.530 - 0.415), 0.0, 1.0)
    there, thither = neck.carry(s, p, d)
    share = (ramp(p[:, 1], -0.095, -0.160) * ramp(up, 0.345, 0.440))[:, None]
    out += (there - out) * share
    way += (thither - way) * share
    corners = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64
    )
    whole, _ = neck.carry(np.ones(4, dtype=np.float64), corners * HEAD_GROW + HEAD_AT, corners)
    frame = np.eye(4, dtype=np.float64)
    frame[:3, 3] = whole[0]
    frame[:3, :3] = (whole[1:] - whole[0]).T
    # Where a fold has pushed hairs of two directions together, they comb each other smooth.
    body = ((1.0 - ramp(head, 0.0, 0.3)) * (1.0 - tail) * ramp(p[:, 2], 0.045, 0.090))[:, None]
    for _ in range(90):
        way = unit(way + 0.8 * body * (mean(e, way) - way))
    out = _rested(out)
    fold = _folds(p, out, e, head, tail)
    posed = _rested(settled(out, e, fold, 160))
    if breath != 0.0:
        posed = _apply_breath(posed, p, spine, tail, head, breath)
    return posed, unit(way), frame, fold


def apply(
    pose: Pose, p: Field, d: Field, tail: Field, head: Field, e: IntField
) -> tuple[Field, Field, Field, Field]:
    """Apply ``pose`` to standing skin points, returning points, directions, frame and folds."""
    if pose.lying is not None:
        return _lying(pose.lying, p, d, tail, head, e, breath=pose.breath)
    return _standing(pose, p, d)

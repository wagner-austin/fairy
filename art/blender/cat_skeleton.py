"""Emma's bones in the standing sculpt and the poses they take."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from cat_fields import Triple, curve, triple
from mathutils import Matrix, Vector

NAPE = (0.0, -0.187, 0.361)  # where the skull sits on the neck


@dataclass(frozen=True)
class Bone:
    """One segment: its ends in the sculpt, its parent and its direction in either pose."""

    name: str
    parent: str
    start: Triple
    end: Triple
    curled: Triple
    standing: Triple
    stretch: float = 1.0


@dataclass(frozen=True)
class Pose:
    """Where the rump goes, which way she faces and how the skull sits on the neck."""

    curled: bool
    root: Triple
    turn: float  # degrees about the vertical; at zero she faces -y
    skull: Triple  # degrees about z, y and x in the picture's own axes
    step: int = 0  # which legs stand a step behind: 1 left, -1 right, 0 neither
    reach: Triple = (0.0, 0.0, 0.0)  # how far the neck carries the skull beyond the last joint
    swing: float = 1.0  # how far the end of the hanging tail turns to her left


_RUMP = (0.0, 0.172, 0.285)
POSES = {
    "curled": Pose(True, (-0.150, 0.020, 0.082), 90, (4, -3, 4)),
    "square": Pose(False, _RUMP, 0, (0, 0, 3), 0, (0, 0, 0.010), 2.4),
    "facing": Pose(False, _RUMP, 0, (0, 0, 3), 0, (0, 0, 0.0125), 4.2),  # tail out past the hip
    "leftward": Pose(False, _RUMP, 0, (49, 0, -1), 1, (0, -0.024, 0.003)),
    "rightward": Pose(False, _RUMP, 0, (-49, 0, -1), -1, (0, -0.024, 0.003)),
}
_FLAT = ("foreR2", "foreR3", "foreL2", "foreL3", "hindR3", "hindL3")  # aimed by the sole
_FRONT_UP = ("foreR1", "foreL1", "hindR1", "hindL1", "hindR2", "hindL2")


def _toward(a: Triple, b: Triple) -> Triple:
    return b[0] - a[0], b[1] - a[1], b[2] - a[2]


def _spine() -> list[Bone]:
    joints: list[Triple] = [
        (0, 0.150, 0.285),
        (0, 0.070, 0.290),
        (0, -0.010, 0.295),
        (0, -0.090, 0.290),
        (0, -0.170, 0.285),
        NAPE,
    ]
    curled: list[Triple] = [
        (0.72, 0.52, 0.36),
        (0.90, 0.40, 0.12),
        (0.95, -0.22, 0.03),
        (0.66, -0.74, 0.08),
        (0.14, -0.26, 0.95),  # the neck rises from the chest as it does when she stands
    ]
    return [
        Bone(
            f"spine{i}",
            f"spine{i - 1}" if i else "",
            joints[i],
            joints[i + 1],
            curled[i],
            _toward(joints[i], joints[i + 1]),
            1.07 if i < 4 else 1.0,
        )
        for i in range(5)
    ]


def _tail(swing: float) -> list[Bone]:
    joints: list[Triple] = [
        (0, 0.114, 0.262),  # inside the croup, so that the bend begins before the tail does
        (0, 0.150, 0.276),
        (0, 0.190, 0.288),
        (0, 0.235, 0.313),
        (0, 0.268, 0.360),
        (0, 0.280, 0.408),
        (0, 0.262, 0.451),
        (0, 0.212, 0.470),
    ]
    curled: list[Triple] = [
        (-0.20, 0.72, -0.66),
        (-0.62, -0.60, -0.50),
        (-0.20, -0.95, -0.24),
        (0.42, -0.90, -0.06),
        (0.86, -0.50, 0.0),
        (0.99, -0.12, 0.02),
        (0.99, 0.10, 0.03),
    ]
    hanging: list[Triple] = [
        (0, 0.93, -0.37),
        (0, 0.62, -0.78),
        (0, 0.42, -0.91),
        (0, 0.27, -0.96),
        (0.12, 0.48, -0.86),
        (0.52, 0.74, -0.42),
        (0.88, 0.48, 0.02),
    ]
    fine = 18
    path = curve(np.array(joints), np.linspace(0, 7, fine + 1))
    aims = curve(np.array(curled), np.linspace(0, 6, fine))
    drop = curve(np.array(hanging) * (swing, 1, swing**0.8), np.linspace(0, 6, fine))
    return [
        Bone(
            f"tail{i}",
            f"tail{i - 1}" if i else "root",
            triple(path[i]),
            triple(path[i + 1]),
            triple(aims[i]),
            triple(drop[i]),
            0.78,
        )
        for i in range(fine)
    ]


def _limbs(step: int) -> list[Bone]:
    hind = ((0.045, 0.095, 0.245), (0.052, 0.055, 0.145), (0.05, 0.105, 0.085))
    hind += ((0.05, 0.035, 0.018), (0.05, 0.003, 0.010))
    fore = ((0.05, -0.155, 0.200), (0.05, -0.128, 0.140), (0.052, -0.146, 0.045))
    fore += ((0.052, -0.170, 0.016), (0.052, -0.184, 0.012))
    poses: dict[str, tuple[Triple, Triple, Triple, Triple]] = {
        "hindR": ((0.84, -0.48, -0.06), (-0.70, -0.52, -0.42), (0.93, -0.36, -0.03), (1, -0.2, 0)),
        "hindL": ((0.93, 0.02, -0.30), (-0.93, -0.10, -0.30), (0.96, -0.20, 0.0), (1, -0.2, 0)),
        "foreR": ((-0.55, 0.30, -0.45), (0.55, -0.83, 0.02), (0.72, -0.69, 0.0), (0.85, -0.52, 0)),
        "foreL": ((-0.30, 0.55, -0.45), (0.30, -0.95, 0.02), (0.02, -1.00, 0.0), (-0.25, -0.97, 0)),
    }
    # Standing, a leg reaches ahead, trails a step behind, or stands between the two.
    sole, wrist = (0.28, -0.95, -0.24), ((0, -0.024, -0.029), (0, -1, -0.3))
    ahead = {
        "hind": ((0.006, -0.060, -0.09), (0.003, 0.106, -0.065), (0, -0.054, -0.075), sole),
        "fore": ((-0.006, 0.022, -0.06), (-0.008, -0.022, -0.095), *wrist),
    }
    behind = {
        "hind": ((0.006, 0.002, -0.10), (0.003, 0.114, -0.050), (0, -0.040, -0.082), sole),
        "fore": ((-0.006, 0.042, -0.055), (-0.008, -0.004, -0.10), *wrist),
    }
    bones = []
    for name, dirs in poses.items():
        side = 1.0 if name.endswith("L") else -1.0
        back = 0.5 + 0.5 * step * side
        pairs = zip(ahead[name[:4]], behind[name[:4]], strict=True)
        steps = [triple(np.array(a) * (1 - back) + np.array(b) * back) for a, b in pairs]
        path = [(side * x, y, z) for x, y, z in (hind if name.startswith("hind") else fore)]
        parent = "spine0" if name.startswith("hind") else "spine3"
        for i in range(4):
            above = f"{name}{i - 1}" if i else parent
            aims = dirs[i], (side * steps[i][0], *steps[i][1:])
            short = 0.72 if i == 3 and name.startswith("hind") else 1.0  # the sculpt's long foot
            bones.append(Bone(f"{name}{i}", above, path[i], path[i + 1], *aims, short))
    return bones


def skeleton(pose: Pose) -> list[Bone]:
    """Every bone, parents before children."""
    return _spine() + _tail(pose.swing) + _limbs(pose.step)


def _sole_down(standing: Vector, curled: Vector, foot: Vector) -> Matrix:
    """Turn a lower limb so that its joints hinge level and the ``foot`` lies on its sole."""
    axes = []
    for way, across in ((standing, Vector((1, 0, 0))), (curled, Vector((0, 0, 1)).cross(foot))):
        d = way.normalized()
        side = (across - d * across.dot(d)).normalized()
        axes.append(Matrix((side, d, d.cross(side))).transposed())
    return axes[1] @ axes[0].transposed()


def _planted(shank: Bone, bones: list[Bone], knee: float) -> float:
    """How long the shank grows for the standing foot to reach the floor at its own height."""

    def fall(bone: Bone) -> float:
        length = (Vector(bone.end) - Vector(bone.start)).length * bone.stretch
        return float(Vector(bone.standing).normalized().z) * length

    lower = [b for b in bones if b.name[:5] == shank.name[:5] and b.name[5] in "23"]
    return (lower[-1].end[2] - knee - sum(fall(b) for b in lower)) / fall(shank)


def transforms(bones: list[Bone], pose: Pose) -> dict[str, Matrix]:
    """Aim every bone at its posed direction, carrying the parent's roll down the chain."""
    turn = Matrix.Rotation(math.radians(pose.turn), 3, "Z")
    rotations: dict[str, Matrix] = {"": turn, "root": turn}
    done: dict[str, Matrix] = {}
    for bone in bones:
        start, end = Vector(bone.start), Vector(bone.end)
        parent = rotations[bone.parent]
        way = Vector(bone.curled if pose.curled else bone.standing)
        rotation = (parent @ (end - start)).rotation_difference(way).to_matrix() @ parent
        if pose.curled and bone.name in _FLAT:
            rotation = _sole_down(Vector((0, -1, 0)), way, way)
        elif pose.curled and bone.name in _FRONT_UP:
            foot = next(Vector(b.curled) for b in bones if b.name == f"{bone.name[:5]}2")
            rotation = _sole_down(end - start, way, foot)
        rotations[bone.name] = rotation
        if bone.parent in ("", "root"):  # the tail keeps its place against the first vertebra
            head = Vector(pose.root) + turn @ (start - Vector(bones[0].start))
        else:
            head = done[bone.parent] @ start
        along = (end - start).normalized()
        stretch = bone.stretch
        if not pose.curled and bone.name[:4] in ("hind", "fore") and bone.name.endswith("1"):
            stretch = _planted(bone, bones, head.z)
        grow = Matrix.Identity(3)
        for i in range(3):
            for j in range(3):
                grow[i][j] += (stretch - 1) * along[i] * along[j]
        linear = rotation @ grow
        done[bone.name] = Matrix.Translation(head) @ linear.to_4x4() @ Matrix.Translation(-start)
    return done

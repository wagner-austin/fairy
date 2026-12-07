"""Stop-motion bear poses, clip definitions, and foot-planted walk advance math."""

from __future__ import annotations

import math
from collections.abc import Callable

import bpy
from bear_mesh import H
from mathutils import Quaternion, Vector

SCENE_ASPECT = 1.25  # scene frames are wider than tall
WALK_SWING = 20.0  # degrees each leg swings either side of straight down
HIP = 0.33  # hip height in H


def aim(rig: bpy.types.Object, bone: str, direction: tuple[float, float, float]) -> None:
    """Point a bone along a world direction."""
    pb = rig.pose.bones[bone]
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()
    m = (rig.matrix_world @ pb.matrix).to_3x3().normalized()
    delta = (m @ Vector((0, 1, 0))).rotation_difference(Vector(direction).normalized())
    pb.rotation_quaternion = (m.transposed() @ delta.to_matrix() @ m).to_quaternion()


def turn(rig: bpy.types.Object, bone: str, degrees: tuple[float, float, float]) -> None:
    """Apply an XYZ Euler rotation in degrees to one pose bone."""
    pb = rig.pose.bones[bone]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = [math.radians(a) for a in degrees]


def _ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3.0 - 2.0 * x)


def reset_pose(rig: bpy.types.Object) -> None:
    """Reset every pose bone transform to rest."""
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def wave_pose(rig: bpy.types.Object, t: float) -> None:
    """One whole wave, t in 0..1: lift, one wave side to side, and back down."""
    lifted = _ease((t - 0.06) / 0.26) * (1.0 - _ease((t - 0.68) / 0.26))
    swing = math.sin(2 * math.pi * (t - 0.32) / 0.36) if 0.32 <= t <= 0.68 else 0.0
    angle = math.radians(-67.3 + 105.0 * lifted + 11.0 * swing * lifted)
    forward = 0.069 + 0.23 * lifted
    aim(rig, "arm_R", (-math.cos(angle), -forward, math.sin(angle)))
    turn(rig, "head", (0.0, 5.0 * lifted, 0.0))
    turn(rig, "chest", (0.0, 2.0 * lifted, 0.0))


def idle_pose(rig: bpy.types.Object, t: float) -> None:
    """One slow breath: the chest fills slightly and the head lifts with it."""
    b = 0.5 - 0.5 * math.cos(2 * math.pi * t)
    rig.pose.bones["chest"].scale = (1.0 + 0.014 * b, 1.0 + 0.004 * b, 1.0 + 0.014 * b)
    turn(rig, "head", (1.2 * b, 0.0, 0.0))


def look_pose(rig: bpy.types.Object, t: float) -> None:
    """Turn head to one side, hold, and look back."""
    k = _ease(t / 0.3) * (1.0 - _ease((t - 0.7) / 0.3))
    turn(rig, "head", (0.0, 24.0 * k, 0.0))
    turn(rig, "chest", (0.0, 4.0 * k, 0.0))


def walk_pose(rig: bpy.types.Object, t: float) -> None:
    """Stiff-legged teddy walk: legs swing from hip, arms counter-swing, hips dip as legs part."""
    s = math.sin(2 * math.pi * t)
    turn(rig, "leg_L", (-WALK_SWING * s, 0.0, 0.0))
    turn(rig, "leg_R", (WALK_SWING * s, 0.0, 0.0))
    turn(rig, "arm_L", (14.0 * s, 0.0, 0.0))
    turn(rig, "arm_R", (-14.0 * s, 0.0, 0.0))
    turn(rig, "pelvis", (0.0, 3.0 * s, 0.0))
    turn(rig, "head", (0.0, -2.0 * s, 0.0))
    rig.pose.bones["pelvis"].location = (
        0.0,
        -HIP * H * (1.0 - math.cos(math.radians(WALK_SWING * s))),
        0.0,
    )


def walk_advance(frames: int) -> list[float]:
    """Per-frame horizontal advance (in bear heights) that keeps the planted foot still."""
    foot = [
        HIP * math.sin(math.radians(WALK_SWING * math.sin(2 * math.pi * i / frames)))
        for i in range(frames + 1)
    ]
    return [round(abs(foot[i + 1] - foot[i]), 5) for i in range(frames)]


SCENE_CLIPS: dict[str, tuple[int, float, Callable[[bpy.types.Object, float], None] | None]] = {
    "idle": (16, 0.0, idle_pose),
    "look": (16, 0.0, look_pose),
    "wave": (24, 0.0, wave_pose),
    "turnR": (2, -30.0, None),
    "turnL": (2, 30.0, None),
    "walkR": (12, -90.0, walk_pose),
    "walkL": (12, 90.0, walk_pose),
}


def apply_pose(rig: bpy.types.Object, pose: str, phase: float = 0.25) -> None:
    """Pose the rig for single-view or turntable renders."""
    s = math.sin(2 * math.pi * phase)
    if pose == "wave":
        wave_pose(rig, 0.51 if phase == 0.25 else phase)
    elif pose == "step":
        turn(rig, "leg_L", (-22.0 * s, 0.0, 0.0))
        turn(rig, "leg_R", (18.0 * s, 0.0, 0.0))
        turn(rig, "arm_L", (20.0 * s, 0.0, 0.0))
        turn(rig, "arm_R", (-20.0 * s, 0.0, 0.0))
        turn(rig, "head", (0.0, 0.0, 6.0 * s))
        turn(rig, "pelvis", (0.0, 2.5 * s, 0.0))
    bpy.context.view_layer.update()

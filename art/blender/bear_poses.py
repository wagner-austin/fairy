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
SIT_DROP = 0.235  # pelvis drop in H units so the seated bear rests on z=0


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


def _lerp3(
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    weight: float,
) -> tuple[float, float, float]:
    return (
        start[0] + (end[0] - start[0]) * weight,
        start[1] + (end[1] - start[1]) * weight,
        start[2] + (end[2] - start[2]) * weight,
    )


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
    """Lively standing idle: visible breath, gentle weight shift, soft arm sway, and ear perk."""
    b = 0.5 - 0.5 * math.cos(2 * math.pi * t)
    s = math.sin(2 * math.pi * t)
    turn(rig, "pelvis", (1.2 * b, 2.0 * s, 2.6 * s))
    rig.pose.bones["chest"].scale = (1.0 + 0.026 * b, 1.0 + 0.010 * b, 1.0 + 0.026 * b)
    turn(rig, "chest", (1.8 * b, 1.5 * s, 2.8 * s))
    turn(rig, "head", (3.2 * b, -2.5 * s, -4.5 * s))
    turn(rig, "arm_L", (5.5 * s, 0.0, 3.0 * b))
    turn(rig, "arm_R", (-5.5 * s, 0.0, -3.0 * b))
    turn(rig, "ear_L", (0.0, 0.0, 4.5 * b))
    turn(rig, "ear_R", (0.0, 0.0, -4.5 * b))


def look_pose(rig: bpy.types.Object, t: float) -> None:
    """Curious two-way look with playful head tilt, ear perk, and soft shoulder follow."""
    w1 = _ease(t / 0.16) * (1.0 - _ease((t - 0.34) / 0.16))
    w2 = _ease((t - 0.50) / 0.16) * (1.0 - _ease((t - 0.84) / 0.16))
    yaw = 26.0 * w1 - 24.0 * w2
    tilt = 9.0 * w1 - 8.0 * w2
    perk = w1 + w2
    turn(rig, "chest", (1.5 * perk, 0.25 * yaw, 0.18 * tilt))
    turn(rig, "head", (2.5 * perk, yaw, tilt))
    turn(rig, "arm_L", (5.0 * w1 - 3.0 * w2, 0.0, 3.5 * perk))
    turn(rig, "arm_R", (-3.0 * w1 + 5.0 * w2, 0.0, -3.5 * perk))
    turn(rig, "ear_L", (0.0, 0.0, 6.0 * perk))
    turn(rig, "ear_R", (0.0, 0.0, -6.0 * perk))


def _apply_sit(
    rig: bpy.types.Object,
    weight: float,
    sway: float = 0.0,
    breath: float = 0.0,
) -> None:
    """Interpolate from standing (0) to plush V-sit on the ground (1) with optional idle sway."""
    k = _ease(weight)
    rig.pose.bones["pelvis"].location = (0.0, (-SIT_DROP * k + 0.004 * breath) * H, 0.0)
    turn(rig, "pelvis", (-6.0 * k + 1.0 * breath, 2.0 * sway, 2.5 * sway))
    rig.pose.bones["chest"].scale = (
        1.0 + 0.024 * breath,
        1.0 + 0.008 * breath,
        1.0 + 0.024 * breath,
    )
    turn(rig, "chest", (3.0 * k + 2.0 * breath, 2.0 * sway, 2.5 * sway))
    turn(rig, "head", (4.0 * k + 3.0 * breath, 7.0 * sway, -6.0 * sway))
    turn(rig, "ear_L", (0.0, 0.0, 5.0 * breath))
    turn(rig, "ear_R", (0.0, 0.0, -5.0 * breath))
    leg_l = _lerp3((0.0, 0.0, -1.0), (0.44, -0.89, 0.08 + 0.04 * sway), k)
    leg_r = _lerp3((0.0, 0.0, -1.0), (-0.44, -0.89, 0.08 - 0.04 * sway), k)
    aim(rig, "leg_L", leg_l)
    aim(rig, "leg_R", leg_r)
    turn(rig, "foot_L", (6.0 * sway * k, 0.0, 0.0))
    turn(rig, "foot_R", (-6.0 * sway * k, 0.0, 0.0))
    arm_l = _lerp3((0.385, -0.069, -0.920), (0.48, -0.48 - 0.04 * breath, -0.74), k)
    arm_r = _lerp3((-0.385, -0.069, -0.920), (-0.48, -0.48 - 0.04 * breath, -0.74), k)
    aim(rig, "arm_L", arm_l)
    aim(rig, "arm_R", arm_r)


def sit_down_pose(rig: bpy.types.Object, t: float) -> None:
    """Sit down onto the clearing floor (t in 0..1), ending in the exact sitIdle rest pose."""
    _apply_sit(rig, t)


def sit_idle_pose(rig: bpy.types.Object, t: float) -> None:
    """Seated idle loop on the ground: gentle sway, breathing, head tilt, and toe/ear wiggle."""
    breath = 0.5 - 0.5 * math.cos(2 * math.pi * t)
    sway = math.sin(2 * math.pi * t)
    _apply_sit(rig, 1.0, sway=sway, breath=breath)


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
    "look": (20, 0.0, look_pose),
    "wave": (24, 0.0, wave_pose),
    "turnR": (1, -45.0, None),
    "turnL": (1, 45.0, None),
    "walkR": (12, -90.0, walk_pose),
    "walkL": (12, 90.0, walk_pose),
    "sitDown": (8, 0.0, sit_down_pose),
    "sitIdle": (16, 0.0, sit_idle_pose),
}


def apply_pose(rig: bpy.types.Object, pose: str, phase: float = 0.25) -> None:
    """Pose the rig for single-view or turntable renders."""
    s = math.sin(2 * math.pi * phase)
    if pose == "wave":
        wave_pose(rig, 0.51 if phase == 0.25 else phase)
    elif pose == "sit":
        sit_down_pose(rig, 1.0 if phase == 0.25 else phase)
    elif pose == "step":
        turn(rig, "leg_L", (-22.0 * s, 0.0, 0.0))
        turn(rig, "leg_R", (18.0 * s, 0.0, 0.0))
        turn(rig, "arm_L", (20.0 * s, 0.0, 0.0))
        turn(rig, "arm_R", (-20.0 * s, 0.0, 0.0))
        turn(rig, "head", (0.0, 0.0, 6.0 * s))
        turn(rig, "pelvis", (0.0, 2.5 * s, 0.0))
    bpy.context.view_layer.update()

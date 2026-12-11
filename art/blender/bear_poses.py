"""Stop-motion bear poses, clip definitions, and foot-planted walk advance math."""

from __future__ import annotations

import math
from collections.abc import Callable

import bpy
from bear_mesh import H
from mathutils import Quaternion, Vector

SCENE_ASPECT = 1.25  # scene frames are wider than tall
WALK_SWING = 12.0  # degrees each leg swings either side of straight down
HIP = 0.33  # hip height in H
SIT_DROP = 0.235  # pelvis drop in H units so the seated bear rests on z=0

REST_ARM_L = (0.385, -0.069, -0.920)
REST_ARM_R = (-0.385, -0.069, -0.920)
CARRY_ARM_R = (-0.370, -0.520, -0.770)
GRAB_REACH_R = (-0.330, -0.720, -0.610)
SIT_ARM_L = (0.48, -0.48, -0.74)
SIT_ARM_R = (-0.48, -0.48, -0.74)
SIT_LEG_L = (0.44, -0.89, 0.08)
SIT_LEG_R = (-0.44, -0.89, 0.08)
GRAB_CONTACT_FRAME = 5
RELEASE_FRAME = 2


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


def _clamp01(x: float) -> float:
    return min(max(x, 0.0), 1.0)


def _ease(x: float) -> float:
    x = _clamp01(x)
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


def _rotate_z(vec: tuple[float, float, float], deg: float) -> tuple[float, float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return (vec[0] * c - vec[1] * s, vec[0] * s + vec[1] * c, vec[2])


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
    """Calm standing idle: gentle torso-only breathing; head and arms stay still and unscaled."""
    for child in ("head", "arm_L", "arm_R"):
        rig.data.bones[child].inherit_scale = "NONE"
    b = 0.5 - 0.5 * math.cos(2 * math.pi * t)
    s = 1.0 + 0.015 * b
    rig.pose.bones["chest"].scale = (s, 1.0, s)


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


def _apply_seated_rest(rig: bpy.types.Object) -> None:
    """Place the bear completely still in his neutral plush V-sit on the ground."""
    rig.pose.bones["pelvis"].location = (0.0, -SIT_DROP * H, 0.0)
    turn(rig, "pelvis", (-6.0, 0.0, 0.0))
    turn(rig, "chest", (3.0, 0.0, 0.0))
    turn(rig, "head", (4.0, 0.0, 0.0))
    aim(rig, "leg_L", SIT_LEG_L)
    aim(rig, "leg_R", SIT_LEG_R)
    aim(rig, "arm_L", SIT_ARM_L)
    aim(rig, "arm_R", SIT_ARM_R)


def sit_down_pose(rig: bpy.types.Object, t: float) -> None:
    """Plop backward onto his butt with feet sliding out forward and a soft plush settle."""
    drop = _ease((t - 0.10) / 0.60)
    bounce = math.sin(math.pi * max(0.0, min(1.0, (t - 0.68) / 0.32)))
    fall = _ease((t - 0.14) / 0.44) * (1.0 - _ease((t - 0.66) / 0.34))
    leg_k = _ease((t - 0.16) / 0.56)
    slide = math.sin(math.pi * max(0.0, min(1.0, (t - 0.56) / 0.44)))

    y_drop = (-SIT_DROP * drop + 0.012 * bounce) * H
    z_back = -0.022 * fall * H
    rig.pose.bones["pelvis"].location = (0.0, y_drop, z_back)
    turn(rig, "pelvis", (-6.0 * drop - 11.0 * fall, 0.0, 0.0))
    turn(rig, "chest", (3.0 * drop - 5.0 * fall + 2.0 * bounce, 0.0, 0.0))
    turn(rig, "head", (4.0 * drop + 6.0 * fall, 0.0, 0.0))
    turn(rig, "ear_L", (0.0, 0.0, 7.0 * fall + 4.0 * bounce))
    turn(rig, "ear_R", (0.0, 0.0, -7.0 * fall - 4.0 * bounce))

    leg_target_l = (
        SIT_LEG_L[0] + 0.06 * slide,
        SIT_LEG_L[1] - 0.05 * slide,
        SIT_LEG_L[2] + 0.07 * fall,
    )
    leg_target_r = (
        SIT_LEG_R[0] - 0.06 * slide,
        SIT_LEG_R[1] - 0.05 * slide,
        SIT_LEG_R[2] + 0.07 * fall,
    )
    aim(rig, "leg_L", _lerp3((0.0, 0.0, -1.0), leg_target_l, leg_k))
    aim(rig, "leg_R", _lerp3((0.0, 0.0, -1.0), leg_target_r, leg_k))

    arm_base_l = _lerp3(REST_ARM_L, SIT_ARM_L, drop)
    arm_base_r = _lerp3(REST_ARM_R, SIT_ARM_R, drop)
    aim(rig, "arm_L", _lerp3(arm_base_l, (0.68, -0.34, -0.46), 0.65 * fall))
    aim(rig, "arm_R", _lerp3(arm_base_r, (-0.68, -0.34, -0.46), 0.65 * fall))


def stand_up_pose(rig: bpy.types.Object, t: float) -> None:
    """Lean forward with arms out for balance, rise with feet clearing floor, then straighten."""
    rise = _ease((t - 0.26) / 0.48)
    seated = 1.0 - rise
    lean = _ease(t / 0.28) * (1.0 - _ease((t - 0.62) / 0.38))
    arm_fwd = _ease(t / 0.26) * (1.0 - _ease((t - 0.66) / 0.34))
    leg_seated = 1.0 - _ease((t - 0.30) / 0.46)

    rig.pose.bones["pelvis"].location = (0.0, -SIT_DROP * seated * H, 0.022 * lean * H)
    turn(rig, "pelvis", (-6.0 * seated + 15.0 * lean, 0.0, 0.0))
    turn(rig, "chest", (3.0 * seated + 14.0 * lean, 0.0, 0.0))
    turn(rig, "head", (4.0 * seated - 13.0 * lean, 0.0, 0.0))
    turn(rig, "ear_L", (0.0, 0.0, 3.0 * lean))
    turn(rig, "ear_R", (0.0, 0.0, -3.0 * lean))

    aim(rig, "leg_L", _lerp3((0.0, 0.0, -1.0), SIT_LEG_L, leg_seated))
    aim(rig, "leg_R", _lerp3((0.0, 0.0, -1.0), SIT_LEG_R, leg_seated))

    arm_base_l = _lerp3(REST_ARM_L, SIT_ARM_L, seated)
    arm_base_r = _lerp3(REST_ARM_R, SIT_ARM_R, seated)
    aim(rig, "arm_L", _lerp3(arm_base_l, (0.38, -0.88, -0.34), arm_fwd))
    aim(rig, "arm_R", _lerp3(arm_base_r, (-0.38, -0.88, -0.34), arm_fwd))


def _evaluated_min_z(obj: bpy.types.Object) -> float:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()
    min_z = min((eval_obj.matrix_world @ v.co).z for v in eval_mesh.vertices)
    eval_obj.to_mesh_clear()
    return min_z


def clamp_above_floor(obj: bpy.types.Object, rig: bpy.types.Object) -> None:
    """Lift pelvis along world +Z if any posed mesh vertex dips below the floor plane z=0."""
    min_z = _evaluated_min_z(obj)
    if min_z < 0.0:
        pelvis = rig.pose.bones["pelvis"]
        pelvis.location = (pelvis.location.x, pelvis.location.y - min_z, pelvis.location.z)
        bpy.context.view_layer.update()


def plant_on_floor(obj: bpy.types.Object, rig: bpy.types.Object) -> None:
    """Shift pelvis along world Z so the lowest posed mesh vertex rests exactly on z=0."""
    min_z = _evaluated_min_z(obj)
    if abs(min_z) > 1e-5:
        pelvis = rig.pose.bones["pelvis"]
        pelvis.location = (pelvis.location.x, pelvis.location.y - min_z, pelvis.location.z)
        bpy.context.view_layer.update()


def _bump(t: float, center: float, half_width: float) -> float:
    d = abs(t - center) / half_width
    return 0.5 + 0.5 * math.cos(math.pi * d) if d < 1.0 else 0.0


def sit_idle_pose(rig: bpy.types.Object, t: float) -> None:
    """Calm seated rest: still body on the ground with gentle torso-only breathing."""
    _apply_seated_rest(rig)
    for child in ("head", "arm_L", "arm_R"):
        rig.data.bones[child].inherit_scale = "NONE"
    b = 0.5 - 0.5 * math.cos(2 * math.pi * t)
    s = 1.0 + 0.014 * b
    rig.pose.bones["chest"].scale = (s, 1.0, s)


def _sit_look_pose(rig: bpy.types.Object, t: float, sign: float) -> None:
    """Inquisitive seated head turn and tilt to one side only; feet and arms stay still."""
    _apply_seated_rest(rig)
    w = _ease(t / 0.22) * (1.0 - _ease((t - 0.72) / 0.28))
    turn(rig, "head", (4.0 + 2.5 * w, 20.0 * sign * w, 9.0 * sign * w))
    turn(rig, "ear_L", (0.0, 0.0, 5.0 * w))
    turn(rig, "ear_R", (0.0, 0.0, -5.0 * w))


def sit_look_left_pose(rig: bpy.types.Object, t: float) -> None:
    """Seated curious glance to screen left (bear's right) with head tilt."""
    _sit_look_pose(rig, t, -1.0)


def sit_look_right_pose(rig: bpy.types.Object, t: float) -> None:
    """Seated curious glance to screen right (bear's left) with head tilt."""
    _sit_look_pose(rig, t, 1.0)


def sit_feet_pose(rig: bpy.types.Object, t: float) -> None:
    """Seated lazy alternating foot wiggle only; head, body, and arms stay still."""
    _apply_seated_rest(rig)
    w_l = math.sin(2 * math.pi * (t - 0.08) / 0.40) if 0.08 <= t <= 0.48 else 0.0
    w_r = math.sin(2 * math.pi * (t - 0.44) / 0.40) if 0.44 <= t <= 0.84 else 0.0
    turn(rig, "foot_L", (13.0 * w_l, 0.0, 6.0 * w_l))
    turn(rig, "foot_R", (13.0 * w_r, 0.0, -6.0 * w_r))


def sit_pat_pose(rig: bpy.types.Object, t: float) -> None:
    """Bored-kid seated knee patting: right paw to right knee, left paw to left knee."""
    _apply_seated_rest(rig)
    engage = _ease(t / 0.12) * (1.0 - _ease((t - 0.86) / 0.14))
    tap_r = max(_bump(t, 0.22, 0.11), _bump(t, 0.58, 0.11))
    tap_l = max(_bump(t, 0.40, 0.11), _bump(t, 0.76, 0.11))
    pat_r = _lerp3((-0.14, -0.92, -0.36), (-0.10, -0.58, -0.81), tap_r)
    pat_l = _lerp3((0.14, -0.92, -0.36), (0.10, -0.58, -0.81), tap_l)
    aim(rig, "arm_R", _lerp3(SIT_ARM_R, pat_r, engage))
    aim(rig, "arm_L", _lerp3(SIT_ARM_L, pat_l, engage))
    sway = tap_l - tap_r
    turn(rig, "head", (4.0 + 2.0 * engage, 4.0 * sway, 3.5 * sway))


def sit_wave_pose(rig: bpy.types.Object, t: float) -> None:
    """Friendly right-paw wave while staying seated on the ground."""
    _apply_seated_rest(rig)
    lifted = _ease((t - 0.05) / 0.25) * (1.0 - _ease((t - 0.70) / 0.25))
    swing = math.sin(2 * math.pi * (t - 0.30) / 0.40) if 0.30 <= t <= 0.70 else 0.0
    angle = math.radians(34.0 + 12.0 * swing)
    wave_dir = (-math.cos(angle), -0.34, math.sin(angle))
    aim(rig, "arm_R", _lerp3(SIT_ARM_R, wave_dir, lifted))
    turn(rig, "head", (4.0, 5.0 * lifted, -4.0 * lifted))
    turn(rig, "ear_L", (0.0, 0.0, 3.5 * lifted))
    turn(rig, "ear_R", (0.0, 0.0, -3.5 * lifted))


def walk_pose(rig: bpy.types.Object, t: float) -> None:
    """Forward stiff-leg teddy walk: subtle forward-and-stance lean frees each swinging leg."""
    s = math.sin(2 * math.pi * t)
    c = math.cos(2 * math.pi * t)
    turn(rig, "pelvis", (2.2 + 1.0 * abs(c), -3.5 * s, 3.2 * c))
    turn(rig, "chest", (-0.6, 2.2 * s, -2.0 * c))
    turn(rig, "head", (-0.8, 1.2 * s, -0.8 * c))
    turn(rig, "leg_L", (-WALK_SWING * s, 0.0, 0.0))
    turn(rig, "leg_R", (WALK_SWING * s, 0.0, 0.0))
    rig.pose.bones["leg_L"].location = (0.0, -0.015 * H * max(0.0, c), 0.0)
    rig.pose.bones["leg_R"].location = (0.0, -0.015 * H * max(0.0, -c), 0.0)
    turn(rig, "arm_L", (8.5 * s, 0.0, 2.0))
    turn(rig, "arm_R", (-8.5 * s, 0.0, -2.0))
    rig.pose.bones["pelvis"].location = (
        -0.011 * H * c,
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


TURN_SWING = 10.0  # tight cornering stride (deg) during 2-step curved walking turns


def _turn_foot_headings(
    t: float, start_yaw: float, end_yaw: float, mirror: bool
) -> tuple[float, float]:
    """World headings (left, right) keeping the planted foot fixed while the swing foot steers."""
    dyaw = end_yaw - start_yaw
    mid_yaw = start_yaw + 0.5 * dyaw
    if t < 0.25:
        first_w, second_w = start_yaw, start_yaw + 0.5 * dyaw * _ease(t / 0.25)
    elif t < 0.75:
        first_w, second_w = start_yaw + dyaw * _ease((t - 0.25) / 0.50), mid_yaw
    else:
        first_w, second_w = end_yaw, mid_yaw + 0.5 * dyaw * _ease((t - 0.75) / 0.25)
    return (first_w, second_w) if mirror else (second_w, first_w)


def _walking_turn_pose(
    rig: bpy.types.Object, t: float, start_yaw: float, end_yaw: float, mirror: bool
) -> None:
    """One-cycle (2-step) foot-pinned curved walking turn from ``start_yaw`` to ``end_yaw``."""
    phase = t + 0.5 if mirror else t
    s = math.sin(2.0 * math.pi * phase)
    c = math.cos(2.0 * math.pi * phase)
    dyaw = end_yaw - start_yaw
    yaw = start_yaw + dyaw * t
    front_ramp = _ease(t / 0.12) if abs(start_yaw) < 1.0 else (1.0 - _ease((t - 0.88) / 0.12))

    pitch = (2.2 + 1.0 * abs(c)) * front_ramp
    roll = 3.0 * c * front_ramp
    pelvis_yaw = yaw - 3.0 * s
    pelvis = rig.pose.bones["pelvis"]
    pelvis.rotation_mode = "XZY"
    pelvis.rotation_euler = (math.radians(pitch), math.radians(pelvis_yaw), math.radians(roll))

    sgn = 1.0 if dyaw > 0.0 else -1.0
    lead = math.sin(math.pi * t) * sgn
    turn(rig, "chest", (-0.6 * front_ramp, 2.0 * s + 5.0 * lead, -1.8 * c * front_ramp))
    turn(rig, "head", (-0.8 * front_ramp, 1.2 * s + 8.0 * lead, -0.8 * c * front_ramp))

    foot_l_world, foot_r_world = _turn_foot_headings(t, start_yaw, end_yaw, mirror)
    turn(rig, "leg_L", (-TURN_SWING * s, -(foot_l_world - pelvis_yaw), 0.0))
    turn(rig, "leg_R", (TURN_SWING * s, -(foot_r_world - pelvis_yaw), 0.0))
    rig.pose.bones["leg_L"].location = (0.0, -0.016 * H * max(0.0, c) * front_ramp, 0.0)
    rig.pose.bones["leg_R"].location = (0.0, -0.016 * H * max(0.0, -c) * front_ramp, 0.0)

    turn(rig, "arm_L", (8.5 * s, 0.0, 2.0))
    turn(rig, "arm_R", (-8.5 * s, 0.0, -2.0))

    lat = -0.010 * H * c * front_ramp
    rad = math.radians(yaw)
    pelvis.location = (
        lat * math.cos(rad),
        -HIP * H * (1.0 - math.cos(math.radians(TURN_SWING * s))),
        -lat * math.sin(rad) + 0.025 * H * math.sin(math.pi * t),
    )


def turn_right_pose(rig: bpy.types.Object, t: float) -> None:
    """Two-step curved walking turn from front (0 deg) into walking right (+90 deg)."""
    _walking_turn_pose(rig, t, 0.0, 90.0, mirror=False)


def turn_left_pose(rig: bpy.types.Object, t: float) -> None:
    """Two-step curved walking turn from front (0 deg) into walking left (-90 deg)."""
    _walking_turn_pose(rig, t, 0.0, -90.0, mirror=True)


def stop_right_pose(rig: bpy.types.Object, t: float) -> None:
    """Two-step curved walking turn from walking right (+90 deg) back to front (0 deg)."""
    _walking_turn_pose(rig, t, 90.0, 0.0, mirror=False)


def stop_left_pose(rig: bpy.types.Object, t: float) -> None:
    """Two-step curved walking turn from walking left (-90 deg) back to front (0 deg)."""
    _walking_turn_pose(rig, t, -90.0, 0.0, mirror=True)


def grab_pose(rig: bpy.types.Object, t: float) -> None:
    """Pause with feet planted, reach right arm out to take the string, then settle into carry."""
    reach = _ease(t / 0.72)
    settle = _ease((t - 0.72) / 0.28)
    arm_dir = _lerp3(_lerp3(REST_ARM_R, GRAB_REACH_R, reach), CARRY_ARM_R, settle)
    aim(rig, "arm_R", arm_dir)
    lean = math.sin(math.pi * _clamp01(t))
    turn(rig, "chest", (3.5 * lean, -4.0 * lean, 0.0))
    turn(rig, "head", (-5.0 * lean, -3.0 * lean, 2.0 * lean))
    turn(rig, "ear_L", (0.0, 0.0, 3.0 * lean))
    turn(rig, "ear_R", (0.0, 0.0, -3.0 * lean))


def carry_walk_pose(rig: bpy.types.Object, t: float) -> None:
    """Foot-planted walk identical to walk_pose with natural low-arm carry bob and stride swing."""
    walk_pose(rig, t)
    s = math.sin(2.0 * math.pi * t)
    step_bob = 0.11 * (s * s)
    stride_y = -0.085 * s
    aim(rig, "arm_R", (CARRY_ARM_R[0], CARRY_ARM_R[1] + stride_y, CARRY_ARM_R[2] + step_bob))


def _carry_turn_pose(
    rig: bpy.types.Object, t: float, start_yaw: float, end_yaw: float, mirror: bool
) -> None:
    _walking_turn_pose(rig, t, start_yaw, end_yaw, mirror=mirror)
    phase = t + 0.5 if mirror else t
    s = math.sin(2.0 * math.pi * phase)
    front_ramp = _ease(t / 0.12) if abs(start_yaw) < 1.0 else (1.0 - _ease((t - 0.88) / 0.12))
    pelvis_yaw = start_yaw + (end_yaw - start_yaw) * t - 3.0 * s
    step_bob = 0.10 * (s * s) * front_ramp
    stride_y = -0.075 * s * front_ramp
    local_arm = (CARRY_ARM_R[0], CARRY_ARM_R[1] + stride_y, CARRY_ARM_R[2] + step_bob)
    aim(rig, "arm_R", _rotate_z(local_arm, pelvis_yaw))


def carry_turn_right_pose(rig: bpy.types.Object, t: float) -> None:
    """Curved walking turn 0 -> +90 deg while steadily holding the balloon string."""
    _carry_turn_pose(rig, t, 0.0, 90.0, mirror=False)


def carry_turn_left_pose(rig: bpy.types.Object, t: float) -> None:
    """Curved walking turn 0 -> -90 deg while steadily holding the balloon string."""
    _carry_turn_pose(rig, t, 0.0, -90.0, mirror=True)


def carry_stop_right_pose(rig: bpy.types.Object, t: float) -> None:
    """Curved stop turn +90 -> 0 deg while steadily holding the balloon string."""
    _carry_turn_pose(rig, t, 90.0, 0.0, mirror=False)


def carry_stop_left_pose(rig: bpy.types.Object, t: float) -> None:
    """Curved stop turn -90 -> 0 deg while steadily holding the balloon string."""
    _carry_turn_pose(rig, t, -90.0, 0.0, mirror=True)


def carry_idle_pose(rig: bpy.types.Object, t: float) -> None:
    """Calm standing breathing while holding the balloon string at a relaxed low angle."""
    idle_pose(rig, t)
    b = 0.5 - 0.5 * math.cos(2.0 * math.pi * t)
    aim(rig, "arm_R", (CARRY_ARM_R[0], CARRY_ARM_R[1], CARRY_ARM_R[2] + 0.040 * b))


def carry_release_pose(rig: bpy.types.Object, t: float) -> None:
    """Smooth standing release: slight upward let-go then arm lowers back to rest."""
    let_go = _bump(t, 0.28, 0.28)
    lower = _ease((t - 0.25) / 0.75)
    lifted = (CARRY_ARM_R[0], CARRY_ARM_R[1], CARRY_ARM_R[2] + 0.08 * let_go)
    aim(rig, "arm_R", _lerp3(lifted, REST_ARM_R, lower))
    turn(rig, "head", (-4.0 * let_go, 0.0, 2.0 * let_go))


CARRY_CLIP_NAMES: tuple[str, ...] = (
    "grabR",
    "grabL",
    "carryWalkR",
    "carryWalkL",
    "carryTurnR",
    "carryTurnL",
    "carryStopR",
    "carryStopL",
    "carryIdle",
    "carryRelease",
)


SCENE_CLIPS: dict[str, tuple[int, float, Callable[[bpy.types.Object, float], None] | None]] = {
    "idle": (16, 0.0, idle_pose),
    "look": (20, 0.0, look_pose),
    "wave": (24, 0.0, wave_pose),
    "turnR": (12, 0.0, turn_right_pose),
    "turnL": (12, 0.0, turn_left_pose),
    "stopR": (12, 0.0, stop_right_pose),
    "stopL": (12, 0.0, stop_left_pose),
    "walkR": (12, -90.0, walk_pose),
    "walkL": (12, 90.0, walk_pose),
    "sitDown": (10, 0.0, sit_down_pose),
    "standUp": (12, 0.0, stand_up_pose),
    "sitIdle": (12, 0.0, sit_idle_pose),
    "sitLookL": (16, 0.0, sit_look_left_pose),
    "sitLookR": (16, 0.0, sit_look_right_pose),
    "sitFeet": (16, 0.0, sit_feet_pose),
    "sitPat": (20, 0.0, sit_pat_pose),
    "sitWave": (20, 0.0, sit_wave_pose),
    "grabR": (8, -90.0, grab_pose),
    "grabL": (8, 90.0, grab_pose),
    "carryWalkR": (12, -90.0, carry_walk_pose),
    "carryWalkL": (12, 90.0, carry_walk_pose),
    "carryTurnR": (12, 0.0, carry_turn_right_pose),
    "carryTurnL": (12, 0.0, carry_turn_left_pose),
    "carryStopR": (12, 0.0, carry_stop_right_pose),
    "carryStopL": (12, 0.0, carry_stop_left_pose),
    "carryIdle": (12, 0.0, carry_idle_pose),
    "carryRelease": (8, 0.0, carry_release_pose),
}


def apply_pose(rig: bpy.types.Object, pose: str, phase: float = 0.25) -> None:
    """Pose the rig for single-view or turntable renders."""
    s = math.sin(2 * math.pi * phase)
    if pose == "wave":
        wave_pose(rig, 0.51 if phase == 0.25 else phase)
    elif pose == "sit":
        sit_down_pose(rig, 1.0 if phase == 0.25 else phase)
    elif pose == "standup":
        stand_up_pose(rig, 0.42 if phase == 0.25 else phase)
    elif pose == "step":
        turn(rig, "leg_L", (-22.0 * s, 0.0, 0.0))
        turn(rig, "leg_R", (18.0 * s, 0.0, 0.0))
        turn(rig, "arm_L", (20.0 * s, 0.0, 0.0))
        turn(rig, "arm_R", (-20.0 * s, 0.0, 0.0))
        turn(rig, "head", (0.0, 0.0, 6.0 * s))
        turn(rig, "pelvis", (0.0, 2.5 * s, 0.0))
    bpy.context.view_layer.update()

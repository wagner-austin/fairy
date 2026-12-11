"""Force-driven rigid foil banner approximation using Bullet 3.2.7.

Inflated envelopes keep their shapes. Gravity, gas buoyancy, quadratic drag,
angular drag, two hanging points and compound-shape collisions govern motion.
Film thickness, gas, scale and drag coefficients are explicit assumptions;
this does not claim a calibrated deformable foil or crumpling simulation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import bmesh
import bpy
import numpy as np
import pybullet as bullet
from balloon_reference import collision_rectangles
from numpy.typing import NDArray

AIR_DENSITY = 1.204
HELIUM_DENSITY = 0.166
GRAVITY = 9.80665
COLLISION_SUBSTEPS = 2


def configure_solver() -> None:
    """Resolve contacts twice per force update to bound discrete penetration."""
    bullet.setTimeStep(1 / 240)
    bullet.setPhysicsEngineParameter(
        numSolverIterations=100,
        deterministicOverlappingPairs=1,
        numSubSteps=COLLISION_SUBSTEPS,
    )


@dataclass(frozen=True)
class Envelope:
    area: float
    volume: float
    film_mass: float
    gas_density: float = AIR_DENSITY

    def __post_init__(self) -> None:
        for value in (self.area, self.volume, self.film_mass, self.gas_density):
            if not math.isfinite(value) or value <= 0:
                raise ValueError(
                    "Envelope dimensions, mass and density must be positive and finite"
                )

    @property
    def mass(self) -> float:
        return self.film_mass + self.gas_density * self.volume

    @property
    def buoyancy(self) -> float:
        return AIR_DENSITY * self.volume * GRAVITY


def drag(relative_velocity: tuple[float, float, float], area: float) -> tuple[float, float, float]:
    speed = math.sqrt(sum(v * v for v in relative_velocity))
    factor = 0.5 * AIR_DENSITY * 1.05 * area * speed
    return tuple(factor * v for v in relative_velocity)


def measure(obj: bpy.types.Object, mask: NDArray[np.bool_], scale: float) -> Envelope:
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    volume = abs(mesh.calc_volume(signed=True))
    mesh.free()
    area = int(np.count_nonzero(mask)) * scale * scale
    # Two 20 micrometre PET panels, density 1390 kg/m^3. These are modeling
    # assumptions, not measurements of the product in the photograph.
    return Envelope(area, volume, 2 * area * 20e-6 * 1390)


def collision_shape(mask: NDArray[np.bool_], obj: bpy.types.Object, scale: float) -> int:
    """Compound row strips retain counters and concavities absent from a hull."""
    h, w = mask.shape
    centers: list[tuple[float, float, float]] = []
    half_extents: list[tuple[float, float, float]] = []
    # Coarse collision proxy, with a conservative half-row overlap at ends.
    # It is separate from the full-resolution photographed render surface.
    depth = max(abs(vertex.co.y) for vertex in obj.data.vertices)
    for rectangle in collision_rectangles(mask):
        x = rectangle.x + rectangle.width / 2
        y = rectangle.y + rectangle.height / 2
        centers.append(((x - w / 2) * scale, 0.0, (h / 2 - y) * scale))
        half_extents.append(
            (rectangle.width * scale / 2, depth * 0.8, rectangle.height * scale / 2)
        )
    return bullet.createCollisionShapeArray(
        shapeTypes=[bullet.GEOM_BOX] * len(centers),
        halfExtents=half_extents,
        collisionFramePositions=centers,
    )


@dataclass(frozen=True)
class Body:
    identifier: int
    envelope: Envelope
    object: bpy.types.Object
    anchors: tuple[tuple[float, float, float], ...]


def add_body(obj: bpy.types.Object, mask: NDArray[np.bool_], scale: float) -> Body:
    envelope = measure(obj, mask, scale)
    shape = collision_shape(mask, obj, scale)
    position = tuple(float(v) for v in obj.location)
    identifier = bullet.createMultiBody(
        baseMass=envelope.mass, baseCollisionShapeIndex=shape, basePosition=position
    )
    bullet.changeDynamics(
        identifier,
        -1,
        lateralFriction=0.35,
        restitution=0.05,
        linearDamping=0,
        angularDamping=0,
        collisionMargin=0.0005,
    )
    vertices = obj.data.vertices
    left = min(v.co.x for v in vertices)
    right = max(v.co.x for v in vertices)
    anchors: list[tuple[float, float, float]] = []
    for fraction in (0.25, 0.75):
        x = left + fraction * (right - left)
        top = max(v.co.z for v in vertices if abs(v.co.x - x) < scale * 3)
        pivot = (x, 0.0, top + 0.03)
        anchor = tuple(position[axis] + pivot[axis] for axis in range(3))
        constraint = bullet.createConstraint(
            identifier, -1, -1, -1, bullet.JOINT_POINT2POINT, (0, 0, 0), pivot, anchor
        )
        bullet.changeConstraint(constraint, maxForce=10, erp=0.8)
        anchors.append(pivot)
    return Body(identifier, envelope, obj, tuple(anchors))


def wind_at(time: float) -> tuple[float, float, float]:
    ramp = min(1.0, time / 1.5)
    # A gentle gust directed away from the backing wall.
    return (ramp * 0.12 * math.sin(time * 1.3), -ramp * (0.32 + 0.16 * math.sin(time * 1.7)), 0.0)


def apply_air(body: Body, wind: tuple[float, float, float]) -> None:
    velocity, angular = bullet.getBaseVelocity(body.identifier)
    position, _ = bullet.getBasePositionAndOrientation(body.identifier)
    force = drag(tuple(wind[axis] - velocity[axis] for axis in range(3)), body.envelope.area)
    net = (force[0], force[1], force[2] + body.envelope.buoyancy)
    bullet.applyExternalForce(body.identifier, -1, net, position, bullet.WORLD_FRAME)
    radius = math.sqrt(body.envelope.area / math.pi)
    damping = 0.5 * AIR_DENSITY * body.envelope.area * radius**3
    torque = tuple(-damping * v * abs(v) for v in angular)
    bullet.applyExternalTorque(body.identifier, -1, torque, bullet.WORLD_FRAME)


def validate_simulation(scale: float, frames: int, fps: int) -> None:
    if frames < 2 or fps <= 0 or 240 % fps or scale <= 0 or not math.isfinite(scale):
        raise ValueError("Require >=2 frames, positive scale, and fps dividing 240")


def bake(
    objects: list[bpy.types.Object],
    masks: list[NDArray[np.bool_]],
    scale: float,
    frames: int = 96,
    fps: int = 12,
) -> dict[str, float | int | str]:
    validate_simulation(scale, frames, fps)
    client = bullet.connect(bullet.DIRECT)
    if client < 0:
        raise RuntimeError("Bullet DIRECT connection failed")
    step = 1 / 240
    configure_solver()
    bullet.setGravity(0, 0, -GRAVITY)
    bodies = [add_body(obj, mask, scale) for obj, mask in zip(objects, masks, strict=True)]
    max_penetration = 0.0
    maximum_speed = 0.0
    initial = [tuple(obj.location) for obj in objects]
    maximum_travel = 0.0
    try:
        for frame in range(frames):
            for substep in range(240 // fps):
                time = frame / fps + substep * step
                for body in bodies:
                    apply_air(body, wind_at(time))
                bullet.stepSimulation()
                for contact in bullet.getContactPoints():
                    max_penetration = max(max_penetration, -float(contact[8]))
            for index, body in enumerate(bodies):
                position, rotation = bullet.getBasePositionAndOrientation(body.identifier)
                velocity, _ = bullet.getBaseVelocity(body.identifier)
                maximum_speed = max(maximum_speed, math.sqrt(sum(v * v for v in velocity)))
                maximum_travel = max(maximum_travel, math.dist(position, initial[index]))
                if not all(math.isfinite(v) for v in (*position, *rotation)):
                    raise ValueError(f"Non-finite simulation pose: {body.object.name}")
                obj = body.object
                obj.location = position
                obj.rotation_mode = "QUATERNION"
                obj.rotation_quaternion = (rotation[3], *rotation[:3])
                obj.keyframe_insert(data_path="location", frame=frame + 1)
                obj.keyframe_insert(data_path="rotation_quaternion", frame=frame + 1)
        if max_penetration > 0.002:
            raise ValueError(f"Collision penetration exceeds 2 mm: {max_penetration}")
        if maximum_speed > 2 or maximum_travel > 0.30:
            raise ValueError("Unstable banner motion")
    finally:
        bullet.disconnect(client)
    bpy.context.scene.render.fps = fps
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = frames
    bpy.context.scene.frame_set(1)
    return {
        "solver": "Bullet 3.2.7 DIRECT",
        "frames": frames,
        "fps": fps,
        "step_seconds": step,
        "collision_substeps": COLLISION_SUBSTEPS,
        "maximum_penetration_m": max_penetration,
        "maximum_speed_m_s": maximum_speed,
        "maximum_travel_m": maximum_travel,
        "gas": "air",
        "model": "rigid inflated foil; inferred mass and drag",
    }

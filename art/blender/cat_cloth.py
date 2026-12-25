"""Settle the throw and the curtains with Blender's cloth solver and keep the result.

Run once after changing a cloth or what it lies on; the room reads the settled points:
``blender -b --factory-startup --python art/blender/cat_cloth.py -- --out settled.npz``
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

import bpy
import numpy as np

Field = np.ndarray
SETTLED = Path(__file__).resolve().parents[2] / "assets" / "room-sources" / "settled.npz"
TAU = 2 * np.pi


def ease(x: Field, low: float, high: float) -> Field:
    """Smooth step between two bounds."""
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


# name: (cells along, cells across, metres along, metres across)
CLOTHS = {
    "throw": (190, 150, 1.62, 1.42),
    "drape": (90, 150, 2.12, 0.95),
    "sheer1": (90, 130, 2.12, 0.95),
    "sheer2": (90, 130, 2.12, 0.95),
    "sheer3": (90, 130, 2.12, 0.95),
    "sheer4": (90, 130, 2.12, 0.95),
    "wing": (90, 150, 2.12, 0.95),
}
# name: (left and right end of the rail, gathered center below, gathered half width, pleats)
HUNG = {
    "drape": (-1.02, -0.56, -0.78, 0.19, 7),
    "sheer1": (-0.60, -0.10, -0.53, 0.085, 7),
    "sheer2": (0.02, 0.40, 0.375, 0.075, 6),
    "sheer3": (0.40, 0.78, 0.445, 0.075, 6),
    "sheer4": (0.98, 1.40, 1.345, 0.085, 7),
    "wing": (1.36, 1.80, 1.58, 0.19, 7),
}
RAIL = 2.16


def hung(name: str) -> Callable[[Field, Field], Field]:
    """A pleated curtain on its rail, swept aside where the reference sweeps it."""
    left, right, center, half, pleats = HUNG[name]
    rng = np.random.default_rng(sum(name.encode()))
    beat = rng.uniform(0, TAU, 3)

    def shape(u: Field, v: Field) -> Field:
        swept = ease(u, 0.0, 0.62)
        middle = (left + right) / 2 + (center - (left + right) / 2) * swept
        wide = (right - left) / 2 + (half - (right - left) / 2) * swept
        flare = 1 + 0.30 * ease(u, 0.62, 1.0)
        phase = TAU * pleats * (v + 0.018 * np.sin(TAU * 2 * v + beat[0]))
        deep = 0.020 + 0.022 * swept
        x = middle + (2 * v - 1) * wide * flare + 0.006 * np.sin(2 * phase + beat[1])
        y = 1.375 + deep * np.sin(phase + 0.5 * u * np.sin(3 * v * TAU + beat[2]))
        return np.stack([x, y, RAIL - u * 2.12], axis=1)

    return shape


def thrown(u: Field, v: Field) -> Field:
    """The throw just above the sofa: over the back, down the seat and off the front."""
    path = np.array(
        [
            (-1.66, 0.60),
            (-1.62, 0.92),
            (-1.50, 0.95),
            (-1.32, 0.90),
            (-1.17, 0.60),
            (-1.08, 0.535),
            (-0.80, 0.53),
            (-0.66, 0.50),
            (-0.62, 0.34),
            (-0.58, 0.02),
        ]
    )
    reach = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    at = u * reach[-1]
    x, z = np.interp(at, reach, path[:, 0]), np.interp(at, reach, path[:, 1])
    fan = 0.80 + 0.26 * u
    y = -0.30 + (v - 0.5) * 1.02 * fan - 0.16 * u + 0.05 * np.sin(4 * u + 1)
    fold = np.sin(TAU * (5.2 * v + 0.35 * np.sin(5 * u)) + 1.2 * np.sin(3.1 * u))
    fold += 0.5 * np.sin(TAU * 9.1 * v + 4 * u)
    lift = 0.030 + 0.026 * fold
    return np.stack(
        [x + lift * ease(u, 0.62, 0.85), y, z + lift * (1 - ease(u, 0.70, 0.9))], axis=1
    )


def cloth_mesh(name: str, mat: bpy.types.Material | None, settled: bool) -> bpy.types.Object:
    """The named cloth, either as laid out or as the solver left it."""
    from cat_shapes import sheet

    n, m, long, wide = CLOTHS[name]
    laid = thrown if name == "throw" else hung(name)
    obj = sheet(name.capitalize(), laid, n, m, mat, (long, wide))
    if settled:
        from cat_sources import verify_room_source

        verify_room_source(SETTLED)
        with np.load(SETTLED) as kept:
            points = kept[name]
        if len(points) != len(obj.data.vertices):
            raise RuntimeError(f"{name}: settle the cloth again, its mesh changed")
        obj.data.vertices.foreach_set("co", points.astype(np.float32).ravel())
        obj.data.update()
    return obj


def _settle(obj: bpy.types.Object, pinned: Field, frames: int, mass: float, stiff: float) -> Field:
    """Run the solver; pinned cloth hangs in open pleats and needs no contact with itself."""
    if len(pinned):
        obj.vertex_groups.new(name="pin").add(pinned.tolist(), 1.0, "REPLACE")
    mod = obj.modifiers.new("Cloth", "CLOTH")
    cloth, touch = mod.settings, mod.collision_settings
    cloth.quality, cloth.mass, cloth.air_damping = 6, mass, 2.0
    cloth.tension_stiffness = cloth.compression_stiffness = 18
    cloth.shear_stiffness, cloth.bending_stiffness = 6, stiff
    cloth.tension_damping = cloth.compression_damping = 12
    if len(pinned):
        cloth.vertex_group_mass = "pin"
    touch.distance_min, touch.collision_quality, touch.friction = 0.006, 3, 18
    touch.use_self_collision = not len(pinned)
    touch.use_collision = not len(pinned)
    touch.self_distance_min = 0.004
    mod.point_cache.frame_end = frames
    scene = bpy.context.scene
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
    held = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = held.to_mesh()
    points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", points)
    held.to_mesh_clear()
    obj.modifiers.clear()
    return points.reshape(-1, 3)


def main() -> None:
    """Settle the cloths named on the command line and merge them into the kept file."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from cat_shapes import block, freeze
    from cat_sofa import carcass

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cloths", default=",".join(CLOTHS))
    parser.add_argument("--frames", type=int, default=45)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Collider")
    solids = [freeze(part) for part in carcass(mat)]
    solids.append(freeze(block("Ground", (0, 0, -0.05), (6, 6, 0.1), mat)))
    for part in solids:
        part.modifiers.new("Touch", "COLLISION")
        part.collision.thickness_outer = 0.006
        part.collision.cloth_friction = 25
    kept = {}
    for name in args.cloths.split(","):
        obj = cloth_mesh(name, None, settled=False)
        n, m = CLOTHS[name][:2]
        # A curtain hangs from its rail and is held where it is swept aside.
        held = np.arange(m + 1)
        top = np.arange(0) if name == "throw" else np.append(held, held + round(n * 0.62) * (m + 1))
        heavy = {"throw": (0.30, 0.6), "drape": (0.25, 0.9), "wing": (0.18, 0.5)}
        kept[name] = _settle(obj, top, args.frames, *heavy.get(name, (0.10, 0.15)))
        print("SETTLED", name, len(kept[name]), kept[name].min(axis=0), kept[name].max(axis=0))
        bpy.data.objects.remove(obj)
    np.savez_compressed(args.out, **kept)


if __name__ == "__main__":
    main()

"""Virtual Canon 5D Mark IV / Cycles bear studio CLI entrypoint for Blender 5.1.

Run:
    blender -b --factory-startup --python art/blender/bear_studio.py -- \
        --studio scene --sprites --res 640 --samples 192 --out OUT_DIR
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

H = 0.46  # standing height in metres (matches bear_mesh.H)
SCENE_ASPECT = 1.25
EDGE_SIDE, EDGE_BOTTOM = 0.07, 0.022
VIEW_ANGLE = {"front": 0.0, "side": -90.0, "back": 180.0, "three": 28.0}


def _ensure_studio_path() -> None:
    studio_dir = str(Path(__file__).resolve().parent)
    if studio_dir not in sys.path:
        sys.path.insert(0, studio_dir)


def parse_args() -> argparse.Namespace:
    """Parse arguments passed after ``--`` from Blender's CLI."""
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--views", default="front,side,back")
    parser.add_argument(
        "--pose", default="rest", choices=("rest", "wave", "step", "sit", "standup")
    )
    parser.add_argument("--studio", default="white", choices=("white", "black", "scene"))
    parser.add_argument("--device", default="optix", choices=("optix", "cuda", "cpu"))
    parser.add_argument("--sprites", action="store_true", help="render scene clips and manifest")
    parser.add_argument("--clips", default="", help="comma-separated subset of sprite clips")
    parser.add_argument("--strands", type=int, default=2800000)
    parser.add_argument("--res", type=int, default=1024)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--boil", type=int, default=0)
    parser.add_argument("--tag", default="")
    parser.add_argument("--save-blend", default="")
    parser.add_argument("--transparent", action="store_true")
    parser.add_argument("--clip", default="", choices=("", "turn", "wave", "step"))
    parser.add_argument("--frames", type=int, default=12)
    return parser.parse_args(argv)


def ground_in_frame() -> float:
    """Vertical fraction (0 top, 1 bottom) where the ground under the bear's center sits."""
    dist, cam_z, target_z = 1.24, 0.60 * H, 0.505 * H
    n = math.hypot(dist, target_z - cam_z)
    fwd = (dist / n, (target_z - cam_z) / n)
    depth = dist * fwd[0] - cam_z * fwd[1]
    rise = -dist * fwd[1] - cam_z * fwd[0]
    return 0.5 - rise / depth * 85.0 / 36.0


def fade_edges(path: Path) -> None:
    """Fade a scene frame's alpha to zero at left, right, and bottom edges so shadows never clip."""
    im = bpy.data.images.load(str(path))
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)

    def ramp(n: int, share: float) -> np.ndarray:
        t = np.clip(np.arange(n) / (share * n), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    side = ramp(w, EDGE_SIDE)
    px[:, :, 3] *= (side * side[::-1])[None, :] * ramp(h, EDGE_BOTTOM)[:, None]
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw, im.file_format = str(path), "PNG"
    im.save()
    bpy.data.images.remove(im)


def _configure_cycles(sc: bpy.types.Scene, kind: str, res: int, samples: int, device: str) -> None:
    sc.render.engine = "CYCLES"
    if device in ("optix", "cuda"):
        backend = device.upper()
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = backend
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = dev.type == backend
        if not any(d.use for d in prefs.devices):
            raise RuntimeError(f"no {backend} device")
        sc.cycles.device = "GPU"
    else:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.006
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 12
    sc.cycles.diffuse_bounces = 6
    sc.cycles.glossy_bounces = 6
    sc.cycles.transmission_bounces = 12
    sc.cycles_curves.shape = "RIBBONS"
    sc.cycles_curves.subdivisions = 2
    sc.render.resolution_x = round(res * SCENE_ASPECT) if kind == "scene" else res
    sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"


def _configure_world_and_floor(sc: bpy.types.Scene, kind: str) -> None:
    from bear_mesh import make_principled

    world = bpy.data.worlds.new("Studio")
    world.use_nodes = True
    sc.world = world
    bg = world.node_tree.nodes["Background"]
    if kind == "scene":
        bg.inputs["Color"].default_value = (1.0, 0.86, 0.62, 1.0)
        bg.inputs["Strength"].default_value = 0.42
    elif kind == "white":
        bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    else:
        bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        bg.inputs["Strength"].default_value = 0.0

    bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "Floor"
    floor.data.materials.append(make_principled("Sweep", (0.9, 0.9, 0.9), 0.9))
    floor.hide_render = kind == "black"
    if kind == "scene":
        floor.is_shadow_catcher = True
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = "RGBA"


def _add_area_light(
    parent: bpy.types.Object,
    name: str,
    loc: tuple[float, float, float],
    energy: float,
    size: float,
    color: tuple[float, float, float] = (1.0, 1.0, 1.0),
    tall: float = 0.0,
) -> None:
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape, ld.size, ld.energy, ld.color = "DISK", size, energy, color
    if tall:
        ld.shape, ld.size_y = "RECTANGLE", tall
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = loc
    target = Vector((0.0, 0.0, 0.5 * H))
    lo.rotation_euler = (target - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    lo.parent = parent


def _add_lights(kind: str) -> None:
    lights = bpy.data.objects.new("LightRig", None)
    bpy.context.collection.objects.link(lights)
    if kind == "white":
        _add_area_light(lights, "Key", (-0.75, -1.25, 0.95), 50.0, 1.1, (1.0, 0.97, 0.93))
        _add_area_light(lights, "Fill", (0.95, -1.05, 0.55), 18.0, 1.2)
        _add_area_light(lights, "Rim", (0.55, 1.10, 0.90), 20.0, 0.8, (0.95, 0.97, 1.0))
    elif kind == "scene":
        _add_area_light(lights, "Sun", (-0.80, -0.20, 1.90), 100.0, 0.45, (1.0, 0.84, 0.58))
        _add_area_light(lights, "Sky", (0.25, -1.30, 0.85), 26.0, 1.7, (1.0, 0.93, 0.80))
        _add_area_light(lights, "Shade", (1.15, -0.25, 0.45), 9.0, 1.2, (0.72, 0.83, 1.0))
    else:
        _add_area_light(lights, "Key", (-0.85, -1.15, 1.00), 64.0, 1.4, (1.0, 0.96, 0.91))
        _add_area_light(lights, "Fill", (1.05, -0.95, 0.45), 11.0, 1.6)
        _add_area_light(lights, "StripL", (-0.95, 0.85, 0.70), 34.0, 0.30, (0.94, 0.97, 1.0), 1.3)
        _add_area_light(lights, "StripR", (0.95, 0.85, 0.70), 34.0, 0.30, (0.94, 0.97, 1.0), 1.3)
        _add_area_light(lights, "Hair", (0.0, 0.35, 1.45), 22.0, 0.7, (1.0, 0.98, 0.95))


def setup_studio(kind: str, res: int, samples: int, device: str) -> bpy.types.Object:
    """Configure Cycles, lighting preset, shadow catcher, and 36mm 85mm camera."""
    sc = bpy.context.scene
    _configure_cycles(sc, kind, res, samples, device)
    _configure_world_and_floor(sc, kind)
    _add_lights(kind)
    cam = bpy.data.cameras.new("Cam")
    cam.sensor_width, cam.lens = 36.0, 85.0
    cam.sensor_fit, cam.sensor_height = "VERTICAL", 36.0
    cam.dof.use_dof, cam.dof.aperture_fstop = True, 8.0
    co = bpy.data.objects.new("Cam", cam)
    bpy.context.collection.objects.link(co)
    sc.camera = co
    return co


def aim_camera(cam: bpy.types.Object, view: str) -> None:
    """Position the full-frame 85mm camera and turntable light rig for ``view``."""
    a = math.radians(VIEW_ANGLE[view] if view in VIEW_ANGLE else float(view))
    dist = 1.24
    loc = Vector((math.sin(a) * dist, -math.cos(a) * dist, 0.60 * H))
    target = Vector((0.0, 0.0, 0.505 * H))
    cam.location = loc
    cam.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.focus_distance = dist - 0.10 * H
    bpy.data.objects["LightRig"].rotation_euler = (0.0, 0.0, a)


def _pose_sprite_frame(
    obj: bpy.types.Object,
    rig: bpy.types.Object,
    pose: Callable[[bpy.types.Object, float], None] | None,
    index: int,
    frames: int,
) -> None:
    from bear_poses import (
        carry_release_pose,
        carry_stop_left_pose,
        carry_stop_right_pose,
        carry_turn_left_pose,
        carry_turn_right_pose,
        clamp_above_floor,
        grab_pose,
        plant_on_floor,
        reset_pose,
        sit_down_pose,
        sit_feet_pose,
        sit_look_left_pose,
        sit_look_right_pose,
        sit_pat_pose,
        sit_wave_pose,
        stand_up_pose,
        stop_left_pose,
        stop_right_pose,
        turn_left_pose,
        turn_right_pose,
        wave_pose,
    )

    midpoint_poses = (
        wave_pose,
        sit_look_left_pose,
        sit_look_right_pose,
        sit_feet_pose,
        sit_pat_pose,
        sit_wave_pose,
    )
    turn_poses = (
        turn_right_pose,
        turn_left_pose,
        stop_right_pose,
        stop_left_pose,
        carry_turn_right_pose,
        carry_turn_left_pose,
        carry_stop_right_pose,
        carry_stop_left_pose,
    )
    endpoint_poses = (grab_pose, carry_release_pose)
    reset_pose(rig)
    if pose is None:
        bpy.context.view_layer.update()
        return
    if pose in midpoint_poses:
        pose(rig, (index + 0.5) / frames)
    elif pose in endpoint_poses:
        pose(rig, index / max(1, frames - 1))
    elif pose in (sit_down_pose, stand_up_pose, *turn_poses):
        pose(rig, (index + 1) / frames)
    else:
        pose(rig, index / frames)
    if pose in turn_poses:
        plant_on_floor(obj, rig)
    elif pose is stand_up_pose:
        clamp_above_floor(obj, rig)
    else:
        bpy.context.view_layer.update()


def _project_paw(rig: bpy.types.Object, cam: bpy.types.Object) -> list[float]:
    """Project the right-paw grip center into normalized top-down frame coordinates [u, v]."""
    arm = rig.pose.bones["arm_R"]
    paw_world = rig.matrix_world @ arm.head.lerp(arm.tail, 0.88)
    co = world_to_camera_view(bpy.context.scene, cam, paw_world)
    return [round(float(co.x), 5), round(float(1.0 - co.y), 5)]


def _measure_paw_anchors(
    obj: bpy.types.Object,
    rig: bpy.types.Object,
    cam: bpy.types.Object,
) -> dict[str, list[list[float]]]:
    """Measure normalized per-frame projected right-paw anchors for every grab/carry clip."""
    from bear_poses import CARRY_CLIP_NAMES, SCENE_CLIPS

    anchors: dict[str, list[list[float]]] = {}
    for name in CARRY_CLIP_NAMES:
        frames, angle, pose = SCENE_CLIPS[name]
        points: list[list[float]] = []
        for i in range(frames):
            _pose_sprite_frame(obj, rig, pose, i, frames)
            aim_camera(cam, str(angle))
            bpy.context.view_layer.update()
            points.append(_project_paw(rig, cam))
        anchors[name] = points
    return anchors


def _measure_turn_advance(
    obj: bpy.types.Object,
    rig: bpy.types.Object,
    pose: Callable[[bpy.types.Object, float], None],
    frames: int,
) -> list[float]:
    """Measure per-frame horizontal advance (in bear heights) that pins the planted foot."""
    from bear_poses import plant_on_floor, reset_pose

    feet: list[tuple[float, float]] = []
    for i in range(frames + 1):
        reset_pose(rig)
        pose(rig, i / frames)
        plant_on_floor(obj, rig)
        left_x = float((rig.matrix_world @ rig.pose.bones["foot_L"].head).x)
        right_x = float((rig.matrix_world @ rig.pose.bones["foot_R"].head).x)
        feet.append((left_x, right_x))
    quarter = frames // 4
    advances: list[float] = []
    for i in range(1, frames + 1):
        foot_idx = 1 if (i <= quarter or i > 3 * quarter) else 0
        dx = feet[i][foot_idx] - feet[i - 1][foot_idx]
        advances.append(max(0.0, round(-dx / H, 5)))
    return advances


def render_sprites(
    obj: bpy.types.Object,
    rig: bpy.types.Object,
    cam: bpy.types.Object,
    out: Path,
    only_clips: set[str] | None = None,
) -> None:
    """Render stop-motion sprite frames at 12 fps and write ``sprites.json``."""
    from bear_poses import (
        GRAB_CONTACT_FRAME,
        RELEASE_FRAME,
        SCENE_CLIPS,
        stop_right_pose,
        turn_right_pose,
        walk_advance,
    )

    clips: dict[str, int] = {name: spec[0] for name, spec in SCENE_CLIPS.items()}
    manifest: dict[str, object] = {
        "fps": 12,
        "frame_heights_per_bear": 1.24 * 36.0 / 85.0 / H,
        "frame_aspect": SCENE_ASPECT,
        "ground_in_frame": ground_in_frame(),
        "walk_advance": walk_advance(12),
        "turn_advance": _measure_turn_advance(obj, rig, turn_right_pose, clips["turnR"]),
        "stop_advance": _measure_turn_advance(obj, rig, stop_right_pose, clips["stopR"]),
        "clips": clips,
        "paw_anchors": _measure_paw_anchors(obj, rig, cam),
        "grip_events": {
            "grab_contact_frame": GRAB_CONTACT_FRAME,
            "release_frame": RELEASE_FRAME,
        },
    }
    for name, (frames, angle, pose) in SCENE_CLIPS.items():
        if only_clips is not None and name not in only_clips:
            continue
        for i in range(frames):
            _pose_sprite_frame(obj, rig, pose, i, frames)
            aim_camera(cam, str(angle * (i + 1) if pose is None else angle))
            path = out / f"spr_{name}_{i:02d}.png"
            bpy.context.scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            fade_edges(path)
            print(f"RENDERED {path}", flush=True)
    (out / "sprites.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")


def _render_clip(
    rig: bpy.types.Object,
    cam: bpy.types.Object,
    out: Path,
    clip: str,
    frames: int,
    tag: str,
) -> None:
    from bear_poses import apply_pose

    for i in range(frames):
        if clip == "turn":
            aim_camera(cam, str(360.0 * i / frames))
        else:
            apply_pose(rig, clip, i / frames if clip == "step" else (i + 0.5) / frames)
            aim_camera(cam, "three")
        path = out / f"{tag}{clip}_{i:02d}.png"
        bpy.context.scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {path}", flush=True)


def _render_views(
    cam: bpy.types.Object,
    out: Path,
    views: str,
    pose: str,
    studio: str,
    tag: str,
) -> None:
    for view in [v for v in views.split(",") if v]:
        aim_camera(cam, view)
        path = out / f"{tag}{pose}_{view}.png"
        bpy.context.scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        if studio == "scene":
            fade_edges(path)
        print(f"RENDERED {path}", flush=True)


def main() -> None:
    """Build the rigged bear, groom 2.8M strands, and render stills, clips, or sprites."""
    _ensure_studio_path()
    from bear_groom import Groom, build_fur, fur_material
    from bear_mesh import (
        EYE_X,
        EYE_Z,
        NOSE_Z,
        add_face,
        build_mesh,
        build_rig,
        make_principled,
        raycast_front,
        vertex_fields,
    )
    from bear_poses import apply_pose

    args = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obj, piece = build_mesh()
    bvh = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    eyes = [raycast_front(bvh, s * EYE_X, EYE_Z) for s in (-1.0, 1.0)]
    nose = raycast_front(bvh, 0.0, NOSE_Z)
    fields = vertex_fields(obj, eyes, nose)

    obj.data.materials.append(make_principled("Backing", (0.24, 0.095, 0.036), 0.9, sheen=0.2))
    obj.data.materials.append(make_principled("SolePad", (0.72, 0.52, 0.30), 0.9, sheen=0.3))
    sole = fields["sole"]
    for poly in obj.data.polygons:
        poly.material_index = 1 if all(sole[v] for v in poly.vertices) else 0

    groom = Groom(obj, fields, args.strands)
    fur = build_fur(obj, groom, fur_material())
    face = add_face(eyes, nose)
    rig = build_rig(obj, face, piece)
    print(
        f"BEAR verts={len(obj.data.vertices)} area={groom.surface_area:.4f} "
        f"guides={len(groom.guide)} strands={groom.n}",
        flush=True,
    )

    cam = setup_studio(args.studio, args.res, args.samples, args.device)
    apply_pose(rig, args.pose)
    if args.transparent:
        bpy.context.scene.render.film_transparent = True
        bpy.context.scene.render.image_settings.color_mode = "RGBA"
        bpy.data.objects["Floor"].hide_render = True
    if args.boil:
        fur.data.attributes["position"].data.foreach_set("vector", groom.comb(args.boil).ravel())
        fur.data.update_tag()
    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.sprites:
        only = {c for c in args.clips.split(",") if c} or None
        render_sprites(obj, rig, cam, out, only_clips=only)
    elif args.clip:
        _render_clip(rig, cam, out, args.clip, args.frames, args.tag)
    else:
        _render_views(cam, out, args.views, args.pose, args.studio, args.tag)


if __name__ == "__main__":
    main()

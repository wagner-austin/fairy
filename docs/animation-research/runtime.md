# Offline authoring and runtime playback

**Dated research:** measurements below were made on November 27, not during the
December 3 cleanup. Rig-skinning results describe the former mesh proposal and do not
prove the chosen stop-motion character's performance. The current target is a stop-motion
fairy in layered 2D scenery (`docs/PLAN.md`); measure the finished assembled playback on
moonstone before claiming it meets the device budget.

Authoring runs on the fleet (Gemini, matting, rigging, propagation, any video model); playback runs
on moonstone and does nothing generative. "Avoid runtime generative inference unless justified":
nothing in this report justifies it, and the target has no accelerator beyond a 500 MHz VideoCore VI
(tech-wiki `bcm2711-pi4-gpu-and-hardware-video-decode`).

## The target, measured

moonstone answered on 2026-11-27 at 19:31:41Z: Raspberry Pi 4 Model B Rev 1.5, aarch64, 4 cores,
7,129 MB of memory with 6,634 MB available, load average 0.11. It had no browser, kiosk, ffmpeg or
node installed, so the scene itself could not be rendered there today; the two measurements below
use tools fetched with `nix-shell` for the run only, between 19:31:41Z and 19:34:15Z by moonstone's
clock.

**Background film decode.** The storybook's `environment.webm` (sha256 `e686d727...`, VP9 1080 x 1350,
24 fps, 288 frames) decoded in software with ffmpeg-headless 8.1.2:

| Command | Frames per second | CPU time for the 12 s film |
| --- | --- | --- |
| `ffmpeg -benchmark -threads 4 -i environment.webm -f null -` | 163 | user 4.49 s, wall 1.77 s, max RSS 55 MB |
| `ffmpeg -benchmark -threads 1 -i environment.webm -f null -` | 81 | user 3.53 s, wall 3.54 s, max RSS 43 MB |

So decode alone needs about 0.3 of one core in real time. The BCM2711 lists only H.265 and H.264
for hardware decode, so VP9 stays on the CPU. That cost is small; what is not measured is the
browser's colour conversion, canvas upload and compositing of 1080 x 1350 frames, which needs the
kiosk browser.

**Mesh skinning.** Linear blend skinning with 4 bone influences per vertex and 40 bones, written
into a `Float32Array` as a PixiJS `MeshSimple` rig would (node 22.23.4, V8, arm64; script kept with
this report's experiments):

| Vertices | Milliseconds per frame |
| --- | --- |
| 500 | 0.056 |
| 2,000 | 0.167 |
| 5,000 | 0.390 |
| 20,000 | 1.519 |

At 24 fps the frame budget is 41.7 ms, so a 5,000-vertex character costs under 1% of one frame on
one core. Buffer upload to the GPU, which `MeshSimple.autoUpdate` does every frame, is not in this
figure.

**Still unmeasured, and the first thing route A's experiment must measure:** frame pacing of the
built storybook in the kiosk browser at 1600 x 720 on the real screen, with and without a live mesh
character, and whether that browser exposes WebGL 2.0 on the VideoCore VI.

## What runs where

| Concern | Offline (fleet) | Runtime (moonstone) |
| --- | --- | --- |
| Character paintings, layers, mattes | Gemini, BiRefNet, inpainting | Loaded as textures |
| Rig: meshes, bones, weights | Authored in Godot or Blender, exported to contract JSON | Skinned on the CPU per frame |
| Body motion | CMU mocap retargeted to 2D bones, baked to keyed curves | Curves sampled and blended |
| Hair, skirt, wing secondary motion | Spring parameters authored | Simulated from body motion |
| Blink, breath, gaze, expressions | Patches and curves authored | Independent channels with their own clocks |
| Rain, fog, drips, grass | Reels renderer, baked to the film | Film played; contact shadows and occluders composited live |
| Propagated or generated clips (routes B and C) | Generated, reviewed, approved | Played as layer clips |

## Independent channels on the existing state machine

Two machines exist, and only one drives the storybook. The live scene's is
`app/src/storybook/sequence.ts`: a `Moment` enum (away, watch, doze, wake, turn, face, blink,
glance, hello, return), a weighted `choose()` that excludes the previous pick, and tap preemption
through a `pending` flag, emitting a frame and a `headTransition` to the compositor.
`app/src/character/behavior.ts`, with rest, look, turn, walk, takeoff, fly, land and reaction states
(`docs/PLAN.md` L 104-110), belongs to the Three.js trial (`trial.html`): it imports three's
`Vector3`, and `performance.ts` drives an `AnimationMixer`. A rig played in the storybook therefore
takes its body intent from `Sequence`, or from a replacement for it, not from `behavior.ts`. (This
correction came from the fairy cognition research session, which owns what she decides to do; this
report owns how she is drawn.) The body keeps one such machine, and channels run beside it, each
with its own clock, so none restarts another:

- **Breath**: a continuous sine on torso and shoulder bones, never paused.
- **Blink**: Poisson-timed with a refractory gap, eyelid patches per view.
- **Gaze**: eye offsets toward a target the attention module sets (`app/src/character/attention.ts`),
  with small saccades.
- **Expression**: masked face patches with eased in and out, interruptible by touch.
- **Secondary motion**: springs on hair, skirt and wings, driven by body bone velocities.

Idle choice already follows Zamanda's pattern in `Sequence`: weighted picks that exclude the last
choice (`zamanda/src/main.ts` L 87-102), and touch as an interrupt that must not restart the
channels.
Rabbit's arbiter (`Dashboards/rabbit/README.md` L 44-51) is the model for deciding between touch,
autonomy and schedule as sources of the body's next intent.

## Scene interaction without touching canonical sprites

Occluders (the mushroom cap edge, grass in front) are separate layers above the character with
their own masks; contact shadows are drawn from the seat or ankle landmarks; rain shelter uses the
Reels cap mask (`reels/mushroom-fairy/README.md` L 35); lighting is a per-layer multiply from the
scene's light direction. None of these edits the character's textures, so the approved paintings
stay byte for byte as recorded.

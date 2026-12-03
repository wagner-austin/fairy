# Fairy animation research (board task fa076f1f)

## Current decision, 2026-12-03

The fairy character is stop-motion, with layered 2D background, midground and foreground.
The character is not a 2D mesh puppet. Route A (`51e841c5`) was cancelled on November 27;
route B (`25893817`) was cancelled as superseded on December 3. Route C (`b80db936`) is
unfinished. Its landed artwork and the later off-main experiments are distinguished in
`route-c.md`; an approved key pose is not an accepted finished animation.

`docs/PLAN.md` and `docs/ART_BIBLE.md` own the current direction. The comparisons below
record the November 27 research, not instructions to revive abandoned routes or finish
the old 3D study. No physical-puppet process or new authoring tool is selected here.

## Original research and retained evidence

Research for an interactive watercolor storybook fairy that keeps the exact look of the mushroom
and rain scene, moves with ballet-derived grace instead of the earlier soldier-like walk, and has
blink, breath, gaze, expression, hair and wing motion that each run on their own clock. This
directory is the report. The primary sources are captured and pinned in the tech-wiki hub
`character-animation-pipelines` (tech-wiki `800ce81`, 27 pages). Nothing here changes the
production scene or either historical scene.

| File | What it answers |
| --- | --- |
| `inventory.md` | What exists: assets, runtimes, generation scripts, registries and prior failures, with paths |
| `routes.md` | Each candidate tool's licence, format, hardware and automation, and routes A, B and C against the brief |
| `asset-contract.md` | Historical rig contract, with its current applicability stated before the original proposal |
| `runtime.md` | Offline authoring versus playback on moonstone, with this task's Pi measurements |
| `reproducibility.md` | The registry that exists, and the animation manifest that extends it |
| `experiments.md` | Historical route comparison protocol; useful measurements remain, cancelled routes are not required work |
| `bench/lbs-bench.mjs` | The skinning benchmark run on moonstone |
| `route-c.md` | Route C's prototype, under the operator's ruling of 2026-11-27 |

**Superseded in part, 2026-11-27.** The operator ruled that he likes the storybook look and wants
no limbs moved manually (ruling `2116f4f4` on board task `b80db936`). Route A is cancelled, and
route C now takes its key poses from generated paintings, not from a rig. The recommendation below
is kept as it was written; `route-c.md` records what replaced it.

## Historical recommendation, superseded

**Lead with route C built on route A: an internal layered mesh rig, played by the PixiJS the app
already ships, with painted key poses where a rig cannot reach.** Keep route B (pose-driven video)
as an offline experiment only. The reasons, each from the evidence in this directory:

1. *Identity.* A rig deforms the approved paintings themselves, so the watercolor texture is the
   painted texture and the last frame of a head turn can be the approved face byte for byte. Route B
   regenerates every frame, and the Wan papers name no control that pins a final frame to a given
   face (tech-wiki `wan-animate-skeleton-face-adapters-and-segments`). The 2D study's measured 55/255
   jump at the last turn frame is exactly that failure (`docs/2D_STUDY.md` L 183-200).
2. *Independent channels.* Blink, breath, gaze, hair and wings are separate bones, meshes and
   patches in a rig, each driven by its own clock (`runtime.md`). A generated clip bakes them together.
3. *Licences.* PixiJS is MIT and already in the app; CMU motion may be redistributed
   (`cmu-mocap-data-may-be-redistributed`). Spine puts an editor licence in the playback path
   (`spine-runtimes-need-an-editor-licence`); Live2D's editor runs only on Windows and macOS and its
   core is proprietary (`live2d-cubism-editor-ships-for-windows-and-macos`,
   `live2d-cubism-web-sdk-licence-split`). An internal rig is simpler than either.
4. *The Pi has headroom for it.* On moonstone the background film decodes at 163 fps on four
   threads and 5,000-vertex skinning takes 0.39 ms of a 41.7 ms frame (`runtime.md`).
5. *Authoring is automatable.* Godot (`--headless`) and Blender (`-b --python`) both script; Blender
   already drove the Rabbit lion walk, which is this repository family's working hybrid precedent
   (`inventory.md`).

Route C adds what a rig cannot do alone: where a silhouette changes (a long skirt in a turn, a hand
crossing the face), painted key poses at the extremes, propagated with EbSynth-style guided patch
synthesis, which its authors demonstrate on watercolor
(`stylizing-video-by-example-keyframe-propagation`), and composited deterministically.

## Blockers recorded for the original comparison

These are dated research observations. Route A/B authoring and equipment are not
current blockers for the chosen stop-motion direction, and deployment facts require
a new measurement before being described as current.

| Blocker | What clears it |
| --- | --- |
| No browser or kiosk on moonstone, so frame pacing of the real scene and WebGL 2.0 on the VideoCore VI are unmeasured | Route A's first measurement (`runtime.md`, still unmeasured) |
| The current character art has no layered master: `fairy.png`, `expressions.png`, `turns-v2.png` are flat cells, with no model id recorded | A whole-character master per view, then extraction and inpainting (`asset-contract.md` section 1) |
| Route B's models do not fit demure: Wan2.2-Animate-14B states no VRAM figure, Wan-Animate-2's card reports 2 to 8 A800s | Rented multi-GPU time, which the operator has not approved; until then route B is limited to what block swap and FP8 make possible on 24 GB, at medium confidence |
| EbSynth's PatchMatch carries a US patent notice (`ebsynth-guided-patch-synthesis-cli`) | A licence reading before route C ships anything propagated |
| fairy art's `make check` was red at `10d8d03` on three asset records that the pipeline did not read (fleet job ec227a5c) | Fixed by board task 96ffbaba: an imported record kind that `make check` verifies |
| No fetch command for release-stored large files yet | The first route experiment that produces one (`reproducibility.md`) |

## Tradeoffs of the historical rig proposal

- **Rig stretch against painted fidelity.** A mesh bent too far smears brushwork. Where that line
  falls for this painting is an experiment result, not something documentation can answer.
- **Cloth and long hair.** A same-motion outfit swap works for fitted clothes; a long skirt or cape
  needs its own mesh and spring chain (`asset-contract.md` section 8).
- **Authoring tool.** Godot and Blender with COA Tools 2 both export what the contract needs only
  through an exporter we write; neither is chosen until route A's prototype exports a real rig.
- **Grace is judged by eye.** Joint angles from a ballet dancer do not guarantee a graceful 2D figure;
  human review is a required metric, reported separately from pose accuracy (`experiments.md`).

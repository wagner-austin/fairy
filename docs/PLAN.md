# Plan

The operator's brief of 2026-11-21 (pasted into the first session) is the source of this plan:
its priorities are kept in its order, and every reuse below names the file it comes from.
What was investigated on 2026-11-21 is recorded here so it is not lost with a conversation.

## What it is

A persistent, autonomous fairy inspired by Pixel Chix, a Christmas gift: her own routines,
moods, memories and home, reacting to touch and voice, sleeping at night, alive when nobody
touches her, and working without the cloud except for conversation.

- **Device**: moonstone, a Raspberry Pi 4 Model B 8 GB running NixOS (aarch64), behind a
  Waveshare 10.4HP-CAPQLED touchscreen, 1600 x 720 (20:9), in a wooden enclosure.
- **App**: TypeScript and PixiJS, laid out at exactly 1600 x 720 and scaled as one picture
  to whatever screen shows it.
- **Look**: rich painterly depth like Lantern Dock, with a cozy fairy setting (operator
  direction, 2026-11-23). Warm lamplight, deep plum shadows, tactile painted materials and
  a luminous twilight garden; a painted cutout character (`docs/ART_BIBLE.md`).

## Priorities, in the brief's order

1. Character behavior architecture
2. HFSM and planner
3. PixiJS rendering prototype
4. Watercolor asset pipeline
5. Persistent world state
6. Touch and voice interaction
7. Cloud AI integration
8. Raspberry Pi deployment

### Current implementation, 2026-11-23

- **Rendering prototype (3): implemented.** `app/` is a TypeScript/PixiJS canvas with
  uniform stage fitting, wing flutter, hover, blinking, and a tap-triggered wave. The original
  geometric puppet was a placeholder and did not meet the intended visual standard.
- **Visual refresh: implemented and browser-verified.** Board task `faf7facb` replaces the
  shapes with a painted character atlas and repaints the room using the actual Lantern Dock
  image as a reference. The character has a petal dress, embroidered bodice, chestnut hair,
  a botanical crown and separately animated painted wings, head and arm.
  The first atlas assembly flickered while blinking because it faded two entire heads.
  The correction keeps one opaque head and changes only cropped eye patches, reduces and
  recenters the head, and moves the arm pivot beneath its shoulder. A rendered-pixel test
  checks the crown throughout the blink, alongside real wing-joint and tap tests.
  The room painting stays still while separate warm lamp/floor glows change and window
  fireflies drift. Its bed and tea setting are not interactive objects yet.
- **Art pipeline (4): partial.** `art/` builds reproducible background plates. Its Python
  Gemini client duplicates coloring-book's TypeScript client; consolidation remains work,
  not a completed migration. Existing `home_c` art is Gemini-generated. The new character
  and furnished-room images use Codex's built-in image generation tool, with prompts,
  untouched masters and derivation records alongside the assets. Do not attribute those
  new images to Gemini or claim a model identifier the tool did not return.
- **Touch (part of 6): partial.** Room taps send her smoothly toward the selected point;
  retargeting starts at her current position. Destinations keep the whole character inside
  the stage. A tap on her plays a wave without also moving her, and repeated taps during
  that reaction do not restart it. Furniture collision, depth occlusion and voice remain
  unimplemented; she currently flies in front of the painted furniture.
- **Deployment (8): prototype served.** Moonstone serves the app over Tailscale; kiosk startup,
  physical touchscreen operation, long-running stability and on-device frame pacing still
  need their own verification. Node enrollment alone does not complete deployment.
- **Behavior architecture/HFSM/planner (1–2), persistent state (5), voice and cloud AI (6–7):
  not implemented.** Looped animation is not autonomous behavior, memory or conversation.

### Visual acceptance

Inspect the **built app**, not only the source images, at 1600 x 720 and the phone's
824 x 384 landscape viewport. Save screenshots of idle, blink and the wave's maximum reach.
Check clean transparency, aligned neck and shoulder joints, consistent paper texture and
lighting, clear character silhouette, furniture scale, and no clipping at either viewport.
Check intermediate blink frames, not just open/closed endpoints: hair and crown must stay
identical when only the eyelids change. Check the actual wing rotations across a beat and
after a touch; testing pose numbers alone missed a deleted renderer assignment at audit.
Retain the existing real-browser touch and layout tests and add a regression that rejects
geometric character placeholders. Check that every referenced asset ships in the build.
Software coverage does not decide whether the illustration is attractive; direct visual
inspection is a separate requirement. Measure motion on the Pi before claiming hardware
performance. The physical screen and the owner's taste remain distinct checks.

## How the operator sees it while it is built

The app is built as a static page and served from moonstone itself with `tailscale serve`
(HTTPS on the tailnet; approved by the operator 2026-11-23). The S23 opens the same address
over Tailscale on any network, mobile data included, turns landscape and goes full screen.
The S23 Ultra's landscape viewport is about 824 x 384 CSS px (19.3:9), so the 20:9 stage is
scaled to fit and shows thin bars above and below; the touchscreen shows it edge to edge.

## Architecture

Behavior runs headless and deterministic, so a whole simulated day runs in a test:

`world clock + needs` -> `goal scoring` -> `planner (capability-checked)` -> `nested state
machine (resumes where it left off)` -> `reflex arbiter` -> `animation clip machine` ->
`PixiJS renderer`

Saved memory, the cloud AI client and input and output (touch, microphone, audio) sit beside
it as separate injected modules. The language model may only propose capability names; nothing
runs until the plan checks out against the current facts.

**The current fairy is a cut-out paper puppet**, not 3D and not frame-by-frame: separate painted pieces
(head, hair, body, arms, two pairs of wings) pinned at joints and moved by code (flutter, hover,
blink, tilt, wave, reach). It is the hand-cut collage style itself, AI paints each piece once,
and the Pi 4's GPU carries it.

### Proposed character pipeline: 3D fairy with a painted layered room

The operator raised 3D on 2026-11-23 to support outfits and new animations, and supplied
the phone reference `1_K78ikzusTfw3H6tiALjE-Q.jpg`: a layered town with strong depth,
lighting and foreground separation. Use those visual qualities as the target; do not
assume a reference image establishes how its original renderer works.

Recommended next design, not an implemented migration:

- Author one stylized fairy in Blender with a canonical armature, named bones, fixed rest
  pose and scale. Keep body, hair, wings and garments separate. Fit and weight each garment
  to that same skeleton; outfit swapping is asset compatibility work, not an automatic
  benefit of using 3D. The current single painted dress/body cannot supply that wardrobe.
- Export named clips (idle, fly, wave, sit, reach) plus facial blink/expression morphs to
  glTF. New clips must target the same rig. Validate deformation, seams, body visibility
  and clipping on every outfit across the clips, including transitions.
- Preserve the painterly look with authored/baked textures and controlled lighting. Check
  the exported GLB itself; the existing tech-wiki investigation
  `gltf-export-animations-actions-and-apply-modifiers.md` records that Blender procedural
  effects do not automatically reproduce in the web renderer.
- Use one scene renderer, likely Three.js, with a controlled orthographic camera, painted
  planes at explicit depths and simple floor/furniture geometry for occlusion and contact.
  Keep input, navigation and behavior independent of that renderer. Avoid maintaining
  separate Pixi and Three worlds with competing cameras and event coordinates.
- Before committing to the migration, benchmark the actual rig, two garments and several
  blended clips in the layered room on moonstone at 1600 x 720. Record frame pacing and
  memory after sustained running, then review the appearance on the physical panel.

Primary implementation references: [Three.js SkinnedMesh](https://threejs.org/docs/pages/SkinnedMesh.html)
requires a skeleton and per-vertex skin indices/weights;
[AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html) plays clips on scene objects.
These support the proposed mechanism, not a claim that the production assets exist.

## What to reuse (investigated 2026-11-21)

### osrs-lab, the brain (`brain/src/main/java/org/osrslab/brain/`, Java: port the patterns)

- `exec/Contracts.java`: a capability is a typed record of what it requires, adds and removes;
  a plan is a list of capabilities aimed at a goal, tied to a catalog version and an
  observation revision. This is how the model is kept from bypassing validated actions.
- `exec/Coordinator.java`: simulates the whole plan against current facts before anything is
  sent, refusing unknown steps, unmet prerequisites, steps that change nothing, stale plans and
  plans that miss the goal; then issues one action at a time and waits for its effect.
  `RESEARCH.md` records 22 invalid model plans caught this way.
- `activity/SequencePlanner.java`: `select`, `interrupt` (a touch), `halt`, `recover` /
  `answer`, `unsent` / `reset`.
- `exec/SkillSequence.java`: a settling wait, a deferred run, no endless retry of one target.
- **Design around**: it is one bounded run that stops on failure (the fairy runs forever and
  falls back to a safe idle); its "HFSM" has no nested states and no memory of an interrupted
  activity (the fairy needs both); facts are booleans (needs need a scoring layer);
  `progression/Planner.java` is RuneScape-specific; `PLAN.md` line 17: the model-driven planner
  was never built there.

### Rabbit (`~/PROJECTS/Dashboards/rabbit`, TypeScript)

- `src/input/arbiter.ts`, `intent.ts`, `reducer.ts`: keyboard, touch and the autopilot each
  produce an intent and the arbiter alone decides; a real user always beats the autopilot. The
  shape for reflexes overriding her autonomous behavior.
- `src/input/Autopilot.ts`: `stepAutopilot` is pure with injected random draws, so it tests
  deterministically.
- `src/entities/Bunny.ts`: animation states with transition clips as states of their own and
  inputs queued during a transition; its own layer below the behavior HFSM.
- `src/audio/AudioPlayer.ts`, `TrackSelector.ts`: Web Audio crossfades and selection by time
  and place. A kiosk browser started with autoplay allowed needs no user-gesture workaround.

### coloring-book (`~/PROJECTS/MCPs/coloring-book`, TypeScript, strict)

- `src/gemini/gemini-client.ts` (images) and `gemini-text-client.ts` (text).
- Character consistency: `generate-gemini/character.ts` renders one base portrait as the
  identity anchor and derives variants from it; `generate-gemini/references.ts` does the same
  for scenes; `wiki/pages/kontext-vs-gemini-nano-banana-benchmark.md` finds
  `gemini-3-pro-image` the most consistent.
- Styles: `specs/styles/whimsical-pastel-watercolor.json`, `soft-watercolor.json`.
- Depth and parallax: `src/comfy/workflows/depth-anything.ts`, `src/reader/renderer.ts` (WebGL
  parallax shader), `parallax.ts`, `levels.ts`, `motes.ts`.
- It depends on `mcp-shared`, so the fairy lifts what it uses into `mcp-shared` (or depends on
  it) rather than copying it. The client returns an image, not a finished rig. Pieces need
  authored joints and assembly review; the current character atlas has native alpha rather
  than a green key.

### reels (`~/PROJECTS/reels`, Python and numpy, offline: port the techniques to shaders)

- `common/imaging.py`: `key_green` (cut a Gemini figure off flat green: the puppet pieces),
  `make_tileable`, `grain` on one layer only.
- `common/figure.py`: breathing, sway about the feet, a hem that ripples more toward its edge.
- `lantern-dock/comp4.py`: water as two offset drifting crossfaded copies (`frame()`,
  `FLOW_T`), fireflies held to land by a mask (`fireflies`, `_land_mask`), `stars`.
- The same `frame()` blends the giant's eye change through `FACE_M`, preserving the
  surrounding painting, and separately animates the lantern's core/halo. Fairy now applies
  that local-change principle to its eyes and independent lighting. The repo preserves
  v18's source; v15 is retained as a video on demure, so do not attribute the introduction
  of the technique to v15 without version-specific evidence.
- `copying-dusk/loop.py`: everything a function of loop phase, the model for day and night.
- The operator's taste from reel feedback: slow, faint, calm; no boil or whole-frame warping, no
  code-drawn water over paintings, nothing fast or loud.

### Zamanda (`wagner-austin/zamanda`, `src/main.ts`, read 2026-11-23)

Its reading idle alternates with weighted variations, avoiding the previous variation.
A tap plays the bothered sequence once, ignores restarts during the interruption, and
returns to idle; the bridge background animates independently. Fairy now follows the
non-restarting reaction and separate ambient-motion patterns. Its autonomous routines and
weighted idle variations remain future behavior work, not something a repeated wave supplies.

### Reference fidelity and the visual correction (2026-11-23)

Naming a source repository is not visual reuse. The original `home_b/prompt.txt` asked for
“low contrast” and an “EMPTY” room, while `home_c/prompt.txt` preserved its colors and
brushwork. The art bible then treated that pale output's measured palette as mandatory.
Those choices did not reproduce Lantern Dock's depth; the initial geometric character
also remained a placeholder. Tests of motion did not establish illustration quality.

For the correction, inspect `reels/lantern-dock/assets/painted_b.png` itself and its prompt,
plus `copying-dusk/assets/ground.png` and its prompt. Lantern Dock uses substantial painted
brushwork and deep plum shadows; Copying Dusk uses torn printed-paper texture and layered
edges. Coloring-book's `soft-watercolor.json` also allows deep indigo and glowing gold;
its separate `whimsical-pastel-watercolor.json` is an airy style, not the only available one.

The delivered room uses Lantern Dock's actual image as a generation reference, with its
hash recorded in `assets/plates/home_twilight/asset.json`. Preserve this reference lineage,
judge the assembled scene at both target sizes, and iterate on any visible defects before
calling a visual release complete. Future behavior must use the same painted character
identity; do not revert to procedural shapes for new poses.

### AI and voice

- No Anthropic API key exists in Corvis; demure's `.env` holds `GEMINI_API_KEY`.
  `participant-mcp` runs a subscription Claude Code process per turn, too slow for speech.
- `MCPs/voice-call`: speech to text, text to speech and a conversation loop (Python); the
  design is reusable. The `offline-ai` wiki covers on-device speech for offline mode.
- The device never holds a key: it calls a small Corvis endpoint through `mcp-proxy`, sends her
  memory summary and allowed capabilities, and gets back proposals the planner checks.

## Device concerns

- The Pi 4's GPU at 1600 x 720: pre-baked layers over per-pixel effects; measure frame rate on
  the board early.
- 1600 x 720 needs a custom HDMI mode.
- Privacy: a microphone in her home, and Tailscale on her network.

## Open decisions

1. Her name and personality. The owner reviewed the botanical design on the phone and
   reported blink, head and shoulder defects; those reports drive the current correction.
2. Her standing height on the stage (300 px proposed).
3. Whether the foreground drifts.
4. The conversation model: a new Anthropic key, the Gemini key, or another.
5. The proposed 3D rig and layered room, subject to an exported-asset and Pi performance trial.

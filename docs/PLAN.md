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
  Open and closed painted faces preserve her proportions during a blink. The twilight
  room is a static plate; its bed and tea setting are not interactive objects yet.
- **Art pipeline (4): partial.** `art/` builds reproducible background plates. Its Python
  Gemini client duplicates coloring-book's TypeScript client; consolidation remains work,
  not a completed migration. Existing `home_c` art is Gemini-generated. The new character
  and furnished-room images use Codex's built-in image generation tool, with prompts,
  untouched masters and derivation records alongside the assets. Do not attribute those
  new images to Gemini or claim a model identifier the tool did not return.
- **Touch (part of 6): partial.** Tapping the fairy triggers a wave. Voice is unimplemented.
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

**The fairy is a cut-out paper puppet**, not 3D and not frame-by-frame: separate painted pieces
(head, hair, body, arms, two pairs of wings) pinned at joints and moved by code (flutter, hover,
blink, tilt, wave, reach). It is the hand-cut collage style itself, AI paints each piece once,
and the Pi 4's GPU carries it.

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
- `copying-dusk/loop.py`: everything a function of loop phase, the model for day and night.
- The operator's taste from reel feedback: slow, faint, calm; no boil or whole-frame warping, no
  code-drawn water over paintings, nothing fast or loud.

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

1. Her name and personality. The painted botanical design is the current visual direction;
   the owner has not yet reviewed it in the assembled app.
2. Her standing height on the stage (300 px proposed).
3. Whether the foreground drifts.
4. The conversation model: a new Anthropic key, the Gemini key, or another.

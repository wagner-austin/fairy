# fairy

A personal AI fairy companion, inspired by Pixel Chix, that lives on a Raspberry Pi 4
(moonstone, a Corvis fleet node) behind a Waveshare 10.4HP-CAPQLED touchscreen: 1600x720
pixels, 20:9, landscape, a QLED (backlit LCD) panel with capacitive touch over USB.

## What it is made of

- **Art**: a richly painted woodland home with warm lamplight, deep plum shadows and a
  painted cutout fairy. The room directly references Lantern Dock’s actual artwork;
  Copying Dusk informs the planned separate collage layers. Every image is
  painted larger than its display size and only ever reduced. The original room uses Gemini;
  the painted character and furnished room use Codex's built-in image tool. Prompts and
  generator provenance are kept with the assets.
- **App**: TypeScript and PixiJS, full screen on the Pi, served from the Pi itself.
- **Mind**: Goals, Planner, a hierarchical state machine (HFSM), Reflexes and Execution.
  A cloud language model may only propose actions from the fairy's typed action list; the
  state machine validates every one before it runs, and everything but conversation
  works offline.

## Status

The PixiJS renderer, responsive stage, wing flutter, hover, eye-only blink, tap-to-fly and
touch wave are implemented, with changing lamplight and drifting window fireflies.
A painted character and furnished twilight room replace the geometric
prototype; visual verification is tracked in board task `faf7facb`. Autonomous behavior,
memory, voice and conversation remain planned. See `docs/PLAN.md` for the current scope
and `docs/ART_BIBLE.md` for art direction. The main page remains a 2D puppet.

A separate [character study](https://moonstone.tailc6ff2a.ts.net/trial.html) uses a real
65-bone 3D rig with painted textures. Tap the floor to walk, tap her for a reaction,
and use the outfit button to switch between two fitted garments while animations
continue. The room has a changing lamp glow, drifting motes and swaying foreground
foliage. This tests the character pipeline; the source model's face, proportions
and clothes are not Rose's final design. Facial animation, a petal dress, occasional
flight, furniture navigation and sustained Pi performance remain work. Asset sources,
licenses and derivations are in `assets/character/rose3d/README.md`.

Work is tracked in board room `fairy`.

# Inventory: what exists before any new animation work

**Historical snapshot.** This is the November 27 inventory, not a live deployment read.
The December 3 direction is a stop-motion character with layered 2D scenery; see
`docs/PLAN.md` and `route-c.md` for the current scope and unfinished animation boundary.

Read on 2026-11-27 for board task fa076f1f from fairy `10d8d03`, reels `814be39b`, Dashboards
(rabbit) and zamanda `9ecbae18`. Every path is relative to the repository named. Nothing listed
here was changed by this research.

## Fairy: the current mushroom storybook scene

The production scene is `app/static/storybook.html`, built from `app/src/storybook/` (seven modules,
388 lines: `entry.ts`, `environment.ts`, `features.ts`, `figure.ts`, `scene.ts`, `sequence.ts`,
`turns.ts`) and the files in `app/static/storybook/`.

| File | What it is | Provenance (`app/static/storybook/provenance.json`) |
| --- | --- | --- |
| `environment.webm` | Pre-rendered scenery: forest, mushroom, rain, drips, grass, no fairy. VP9, 1080 x 1350, 24 fps, 288 frames (12 s), 6,127,878 bytes | reels@814be39b `mushroom-fairy/fairy.py` and `common/rain.py` with `weather.json`, VP9 CRF 18, sha256 `e686d727...` |
| `fairy.png` | 12-cell character atlas | "built-in imagegen", reference `mushroom-fairy-v6.mp4` at 4 s; no model id |
| `expressions.png` / `.webp` | Six-expression sheet, the seated master drawing | "built-in imagegen edit" from `fairy.png` cell 6, prompt `expressions-prompt.txt` |
| `turns-v2.png` / `.webp` | Four-by-three head-turn atlas, head layers only | "built-in imagegen edit" from the expression master, prompt `turns-v2-prompt.txt` |
| `background.png`, `mushroom.png`, `rock.png`, `grasses.png` | Reels forest layers | copied from `reels/mushroom-fairy/assets/` and `out/`, each hashed |
| `poster.webp` | First frame shown before media is ready | FFmpeg from `Scene.draw(0)` |
| `weather.json` | Rain and splash parameters of the calmer weather | hashed in the environment entry |

How it plays: a canvas compositor draws the decoded film, then the seated figure (one unchanged
body painting), then registered head layers from `turns-v2` blended over the last three head
intervals, then eyelid patches in held expression states (`docs/2D_STUDY.md` L 183-200).

## Fairy: the original 3D experiment and the home study

- `assets/character/rose3d/`: a Three.js rigged study on Quaternius's CC0 Universal Base
  Characters, Modular Outfits and Universal Animation Library, 65-bone skeleton, archive
  hashes and licences preserved (`assets/character/rose3d/README.md` L 1-30). Served as the
  character study at `trial.html`.
- `app/src/character/`: the Three.js trial's state machine and rig code (`behavior.ts` 149 lines
  with rest, look, turn, walk, takeoff, fly, land and reaction states; `movement.ts`, `gait.ts`,
  `attention.ts`, `rig.ts`, `performance.ts` driving an `AnimationMixer`, `expression.ts`), 591
  lines in all, each importing `three`. The storybook does not use it: its own machine is
  `app/src/storybook/sequence.ts`.
- `assets/plates/*` and `assets/character/rose/`: Gemini-painted plates and the 2D atlas, each
  with an `asset.json` record (see Reproducibility).

## Prior failures, as the fairy's own documents record them

| Failure | Where recorded |
| --- | --- |
| First rig study walked "too soldier-like" | `docs/PLAN.md` L 104-106 |
| Turn-to-idle size jump between two generated sheets (17/16 px) | `docs/2D_STUDY.md` L 44-50 |
| Outer-bound registration missed feet and knees shifting inside the silhouette | `docs/2D_STUDY.md` L 74-78, PLAN progress row bccdd3ba |
| Changing mouth overlay; long facing stare; little variety | `docs/2D_STUDY.md` L 146-150 |
| Final turn frame changed face and hair: a measured 55/255 channel jump at 720 ms | `docs/2D_STUDY.md` L 183-200 |
| "This is illustrated sprite playback, not a rigged 2D model": no outfit system, no continuous turn, small hair and fold differences between turn frames | `docs/2D_STUDY.md` L 332-344 |
| Assets recorded only as "built-in imagegen", with no model id, seed or prompt for `fairy.png` | `app/static/storybook/provenance.json` |
| No physical-Pi frame-rate measurement of any scene | `docs/PLAN.md` progress row be356dad and L 100-103 |

## Reels: the mushroom-fairy short (the visual baseline)

`reels/mushroom-fairy/README.md` describes v1 to v7. Each layer is its own Gemini painting
listed in `prompts/assets.json`, remade through `./reel gen` with a record of what it was made
from (README L 14, L 23-24, L 70, L 79). v7 drops the parallax and only zooms about her seat
(L 40-41). The near rain has a shelter mask that follows the slant down from the cap so she
stays dry (L 35). `assets/<name>.json` records carry the Gemini model (`gemini-3-pro-image`) and
md5s of inputs and outputs. Rendered films are kept as GitHub release files and under demure's
`~/reel-render/releases`, not in git. No git LFS is used anywhere in these repositories.

## Rabbit: manually generated frame sequences

`Dashboards/rabbit/originals/lion/README.md` is the closest precedent for the hybrid route.
The walk was rebuilt from eight joint-driven poses: four textured limb meshes animated in
Blender with planted contacts produced `walk_pose_guide.png`, which supplied exact foot
positions for a seam-cleanup image edit (`walk_sheet.png`, `walk_prompt.txt`), with frames
registered by the upper body so legs do not shift the torso (L 7). Transitions reuse exact
endpoint frames (L 11, L 17). `Dashboards/rabbit/README.md` L 44-51 lays out an input
arbiter as the sole writer of a movement intent, a reducer into the bunny state machine and
a pure autopilot.

## Zamanda: behaviour and state machine inspiration

`zamanda/src/main.ts` (356 lines at `9ecbae18`) picks idle animations by frequency weight
(65, 20, 10, 5) and filters out the last pick so nothing repeats twice in a row (L 3-11,
L 87-102). Touch-triggered animations are flagged `isInterrupt` and play at a faster frame
delay (L 11, L 24-25, L 147). `remove_bg.py` cuts frames out of their backgrounds.

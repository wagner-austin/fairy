# Plan

## Current direction, confirmed 2026-12-06

The character is a **Blender Cycles stop-motion stuffed bear** (an almond-brown standing
teddy bear modeled, rigged, groomed with 2.8 million plush fur strands, and rendered
through a scripted 36 mm / 85 mm studio in `art/blender/`). The environment uses
**2.5D layered scenery** (`app/src/bear/`, served at `bear.html`): a painted 20:9 woodland
clearing plate with separately addressable background, midground and foreground cut-outs
(`mushroom`, `rock`, `grasses`), compositing the bear at depth with shadow-catcher contact
inside each frame, staged progressive loading (`6eca1bae`), and client load/error beacons
to moonstone (`29532821`).

The earlier AI 2D fairy character line (`b80db936`, route C) is retired and superseded by
`0d45777d`, alongside previously cancelled route A (`51e841c5`, November 27) and route B
(`25893817`, December 3). Do not restart those alternative fairy prototypes merely because
their historical comparison remains below.

The modular Blender studio (`art/blender/bear_{mesh,groom,poses,studio}.py`) and strict
manifest/provenance check (`python -m fairy_art verify-bear`, wired into `art/Makefile`)
own reproducible bear sprite verification against `app/static/bear/sprites.json` and
`app/static/bear/provenance.json`. The cognition architecture (`cognition-research/architecture.md`)
remains the planned mind beneath the bear performance adapter; outfits, sitting, sleeping,
persistent world state and sustained Pi frame pacing remain future work.

There is one development repository and checkout, on `main`, with no feature branches
or linked worktrees. `REPOSITORY.md` records its location and the cleanup evidence.

The remaining dated sections retain the 2026-11-21 brief and subsequent investigations
as history. Their earlier rigging and fairy-character proposals do not override the current
direction above.

## Progress

| Task | Landed | Next |
| --- | --- | --- |
| 83a3ed68 | Replaced in-place marching turns with a real 2-step foot-pinned curved walking turn using the walking system itself (254 total sprites across 17 clips: `turnR`/`turnL` 12 frames `0°→±90°` curving straight into `walkR`/`walkL`, plus `stopR`/`stopL` 12 frames `±90°→0°` curving forward back to face the viewer with zero moonwalking). Planted foot heading is counter-rotated in the hip so it stays locked within `<1°` on the floor, `sprites.json` carries rig-measured `turn_advance` and `stop_advance` so `Director` shifts `x` with zero foot slide, and all four turn clips play at the exact `1.4×` walk cadence (`~0.71 s` per 90° turn). | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| c4884cd3 | Calmed and enlarged the 4-step alternating `turnR`/`turnL` clips to 16 frames (4 frames per step, 238 total sprites across 15 clips) played at `0.8×` cadence (`9.6 fps`, `~0.42 s` per step, `~1.67 s` per 90° turn): cut side-to-side totter ~4× (`pelvis roll` `±1.2°`, `pelvis.x` `±0.004 H`, `chest roll` `±0.5°`) and enlarged inner/outer step open/lift (`±20°` yaw, `±8°` abduct, `1.7 cm` lift, `rx = 0` zero forward kick). | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| ad9e1206 | Upgraded `turnR`/`turnL` to 12 frames (1.0 s) carrying 4 crisp alternating steps per 90° turn (230 total sprites across 15 clips): inner leg takes a visible small step opening toward the turn (`0°→22°`), outer leg steps toward it (`22°→48°`), inner leg takes a second small step (`48°→70°`), and outer leg steps to square up at `90°` (zero forward leg pitch `rx = 0`, floor-planted on all 24 turn frames). | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| a841e5a3 | Simplified `turnR`/`turnL` (8 frames each) from three small hops down to one single smooth outer-leg pivot step with zero forward pitch (`rx = 0`): the inner pivot leg stays completely planted on the floor while the outer leg lifts straight up once (`~1.2 cm`) and sweeps smoothly around to 90°. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| bba5885b | Switched `turnR`/`turnL` (8 frames each) to a rocking outer-circumference pivot turn with zero forward leg pitch (`rx = 0`): the bear rocks gently side-to-side as his outer leg lifts straight up (`~1.1 cm`) and takes two clean steps along the outer circumference while his inner pivot leg stays mostly planted with a tiny adjustment in place, eliminating the slipping-forward look. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| efbf4710 | Replaced the single looped seated idle with six independent, non-looped seated-life behaviors (222 total sprites across 15 clips): calm still torso-only breathing `sitIdle` (12 frames at `0.25×` = `3 fps`), separate `sitLookL` (16), `sitLookR` (16), `sitFeet` (16), bored-kid alternating knee-patting `sitPat` (20), and `sitWave` (20), scheduled randomly without back-to-back repeats in `Director` (plus seated wave on single-tap). Also refined `turnR`/`turnL` to 8 grounded forward-leaning frames (0.67 s) with feet staying under his body instead of kicking out backward. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| a4d6675c | Replaced the 1-frame camera-spin turns with 6-frame two-step foot-stepping `turnR`/`turnL` animations (lean back slightly, lift and swing leading leg to plant at diagonal, then lean forward and swing trailing leg around to 90°, floor-clamped; 142 total sprites across 10 clips); fixed `idle` breathing to expand torso only (`inherit_scale="NONE"` on head/arms, zero head pulsing) played slowly at `0.25×` (`3 fps`, ~5.3 s/breath); and tuned walking to `1.4×` cadence (`16.8 fps`) with a `12.0°` stride and subtle forward/stance-leg weight-shift lean (`~123 px/s`). | Next: independent, non-looped seated idle behaviors (calm still `sitIdle`, separate `sitLookL`/`sitLookR`, `sitFeet`, bored-kid `sitPat` knee patting, and `sitWave`); future work: finer face-fur grooming, outfits, sleeping, cognition wiring (`88c71d62`), and Pi 4 pacing checks. |
| a5afb136 | Sped up bear walking cadence to 2x manifest fps (24 fps, ~139 px/s) via `frameStepMs` in `app/src/bear/entry.ts` (covered in `app/tests/bear-entry.test.ts`), restoring brisk ground travel across the clearing with the short 9.5-degree plush steps and zero foot slide while keeping idle, look, wave, turn, and sit clips at 12 fps. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| bb908d4a | Further dialed down bear walking swing per S23 review (2026-12-07): reduced `WALK_SWING` from `13.5` to `9.5` degrees in `art/blender/bear_poses.py` and trimmed `walk_pose` pelvis yaw/roll, chest counter-twist, head turn, arm swing (`7.0°`), lateral shift, and swing-foot lift down ~30% more for short plush steps; re-rendered the 24 `walkR`/`walkL` frames in Blender 5.0.1 Cycles OptiX and updated `app/static/bear/sprites.json`, `provenance.json`, and `app/tests/bear-manifest.test.ts`. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| 96e606e2 | Tightened bear walking stride and movements per S23 review (2026-12-07): reduced `WALK_SWING` from `20.0` to `13.5` degrees in `art/blender/bear_poses.py` and scaled `walk_pose` hip yaw/roll, chest counter-twist, head turn, arm swing, lateral shift, and swing-foot lift proportionally; re-rendered the 24 `walkR`/`walkL` frames in Blender 5.0.1 Cycles OptiX and updated `app/static/bear/sprites.json`, `provenance.json`, and `app/tests/bear-manifest.test.ts` to match the compact stride. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| 629c11fa | Fixed three animation defects reported on S23 review (2026-12-07): removed pelvis/arm waddle from standing `idle` so he stands normally with soft chest breathing and tiny ear twitch; flipped backwards `pelvis` yaw/roll signs in `walkR`/`walkL` and added +2.2 cm swing-foot lift so the forward-stepping foot lifts above the planted pushing foot (true forward gait); and synced hip rise ahead of leg untuck plus an evaluated-mesh `clamp_above_floor` check in `standUp` so `min_z >= 0` across all 12 frames with zero floor penetration. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| 178d8435 | Refined bear animation weight and physics per S23 review (2026-12-07): added hip yaw/roll weight-shift waddle and chest counter-twist to `walkR`/`walkL` for his stiff legs; replaced seated body sway in `sitIdle` (24 frames) with a still, planted body plus occasional inquisitive head tilts and alternating foot wiggles; updated `sitDown` (10 frames) to plop backward onto his butt with feet sliding out and a soft plush rebound; and added a separate `standUp` clip (12 frames) where he leans forward with arms reaching forward as counterbalance, rises while leaning forward, and straightens up (132 total sprites across 10 clips). | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| 147d8ebb | Upgraded the bear's movement and idle life per operator feedback (2026-12-06): tightened turns to one crisp 45-degree frame (`turnR`/`turnL`) and removed the extra front-idle pause on turn-backs and left-right reversals (83 ms per 90-degree turn, 167 ms per 180-degree reversal); replaced subtle breathing with lively standing idle (visible breathing sway, weight shift, soft arm sway, ear perk) and a 20-frame two-way curious head-tilt `look` every 5–9 s; and added ground sitting (`sitDown` 8 frames, `sitIdle` 16 frames) rendered in Blender 5.0.1 Cycles OptiX at 2.8M strands / 192 samples (110 frames total). Wired autonomous sitting after 16 s idle plus on-command sitting via a `Sit`/`Stand` pill button and double-tap on the bear (`app/src/bear/director.ts`, `entry.ts`, `bear.html`), standing back up cleanly before waving or walking. | Future work: finer face-fur grooming, outfits, sleeping, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| 0d45777d | Landed the modular Blender 5.1 Cycles bear studio in `art/blender/` (`bear_mesh.py`, `bear_groom.py`, `bear_poses.py`, `bear_studio.py`), splitting the 0.46 m standing plush mesh and shoulder-isolated rig, 2.8M-strand numpy fur groom and shader, 12 fps stop-motion poses and foot-planted walk math, and full-frame 85 mm Cycles/OptiX+CPU studio CLI into clean modules. Added strict manifest, provenance and studio verification (`art/src/fairy_art/bear_manifest.py`, `python -m fairy_art verify-bear`) wired into `art/Makefile` `check`, verifying the 84 shipped `app/static/bear/spr_*.webp` frames, `sprites.json` and `provenance.json` hashes. Updated this plan to the confirmed 2026-12-06 stuffed-bear direction beside the 2.5D layered clearing delivered in `a1c438f4`, `6eca1bae` and `29532821`. | Future work: finer face-fur grooming, outfits, sitting and sleeping clips, cognition adapter wiring (`88c71d62`), and sustained Pi 4 frame-pacing measurements on moonstone. |
| 29532821 | Completed both halves of bear page telemetry. The `fairy/app` half (`app/src/bear/report.ts`, `app/src/bear/page.ts`) sends JSON beacons (`opened`, `poster`, `awake`, `whole`, `left`, `failed`) via `sendBeacon` to `/api/client-log`. The `moonstone` sink landed in MCPs `fleet-mcp/nixos` (`15c399d2`, fleet check `52cf1424` passing 44 NixOS checks including the `fairy-host` VM test), declaring nginx on `127.0.0.1:8081` logging one line per POST to `/var/log/fairy/client.log` (mode `0644`, group `corvis`) and `tailscale serve --set-path /api/client-log` beside `/`. Switched `moonstone` to `15c399d2` and verified all four load beacons (`opened`, `poster`, `awake`, `whole`) from the operator's S23 over Tailscale. | A page whose script never loads still reports nothing; server-side request logs remain optional follow-up if needed. |
| 6eca1bae | The bear page shows him from its first paint and wakes in stages, after the operator's first open on mobile data showed the plate alone. Its poster is now the page's own first picture with him standing in it (2400 x 1080, a quarter of a megabyte, printed by `make poster` and held to `Scene.draw(0)` by a test). He wakes on the scenery and his sixteen breathing pictures, 3.7 MB with the page and poster against 16 MB before, and his wave, each way's turn and walk, and his look follow in that order. A tap for an action still on its way is kept and played when it arrives, with a line saying how many of his 88 pictures are here; a bar shows the same until all are. A picture that cannot be loaded is named on the page in text 16 pixels or larger. The cut-outs ship as WebP copies of the storybook's paintings, a tenth of their bytes. | The page still reports nothing to anyone but the person looking at it: a beacon for load times and errors, and somewhere on moonstone to keep them, is task `29532821`. |
| a1c438f4 | Added the bear's clearing at `bear.html` (`app/src/bear/`), the first page built to the 2026-12-06 direction. A stuffed bear rendered in Blender plays as stop-motion pictures, twelve a second, over a painted 20:9 plate, with the storybook's mushroom and rock behind him and its grasses in front, laid out at the 1600 x 720 stage and drawn with up to twice the pixels on a denser screen. A tap on him plays one wave; a tap anywhere else walks him there in half cycles that end legs together, moved by the distance the studio measured for each picture; left alone he breathes and looks round. His 84 pictures (800 x 640, his shadow fading out inside each) and the plate carry their sources and hashes in `app/static/bear/provenance.json`, which a test checks against the shipped files. | Operator review on the S23 and on the touchscreen. Frame pacing on the Pi is unmeasured. The studio script that renders him is not in this repository yet (task `0d45777d`). The outfit, sitting, sleeping and the planned mind are not started, and his face fur is still coarser than the reference photos. |
| 88c71d62 | Wrote `cognition-research/architecture.md` from the inventory and the three predecessor deep reads. It recommends a life-mode HFSM (asleep, drowsy, awake) with separate entry and exit gates, over utility arbitration with ordered tiers, a commitment margin and closed reason codes, over authored methods refined forward against what she believes, with completion decided from world evidence and one append-only event log owning her history. GOAP, behavior trees and a blackboard are rejected with reasons, and she needs no separate whole-plan validator, so she consumes no JavaScript build of the Java core `corvis-os.md` § 5.3 proposes. It specifies her state stores as TypeScript sketches with update rules and bounds, a type-enforced rule that her own decisions and performances never count as preference evidence (worked on rain at the window), her world (clock, daylight, simulated or synced weather, places, shelter, objects with capabilities and completion evidence, two-process sleep pressure, save, reload, catch-up while closed, deterministic replay), and the performance interface with the storybook as its first adapter, agreed with the animation session. | Evaluation `b0440db3` tunes and tests the page's starting constants with seeded replay; learned affect `221708d4` measures against this baseline; the asset contract owes the view sign convention; `corvis-os.md` (MCPs task `9ab5aa38`) re-maps its fairy column from this page. |
| b80db936 | Route C's approved generated yawn peak and experiment manifest are in `main`. The November 28 thread reports later ToonCrafter takes and rejected motion, but no accepted final gesture is established or landed. See `animation-research/route-c.md` for the distinction between artifacts and reported experiments. | Complete and review the stop-motion character performance with layered 2D scenery under the December 3 direction. An approved still and a passing manifest check do not establish finished motion. |
| 14577c5a | Traced board task `4c2b83db`'s real lifecycle at MCPs `7906c126` into `cognition-research/predecessor-board.md`, with the code line behind each trail row: filing, claim and lease, posts and events, waits, done landing in audit, review, computed verdict, reopen and release. It reads supervision, the manager, lead, worker start, handoff, digests and compaction, and records that every room and the supervision and lead families were off on 2026-11-27, with only the audit program and the session verbs running. It derives a single-process analogue: objectives with completion criteria, attempts with deadlines, a performer that never declares its own completion, a typed event log, and attempt counting that stops a fourth identical retry. | The architecture `88c71d62` reads the three predecessor pages together. |
| 583f4619 | Read all nine OSRS brain packages (80 source files) and all 18 design documents at osrs-lab `8755109c` into `cognition-research/predecessor-osrs.md`. Several documents are now historical. The sequence replans after a timeout, a lost outcome, a closed route, a changed prerequisite or a refused input, not only after a timeout. Revisions come from the adapter, not game ticks, and deadlines are durations. The coordinator's multi-step plan validation runs one step per plan in production. The progression planner is shipped but has no caller. Reusable contracts: typed absence, epoch and revision identity, a skill's available, outcome and lost rules, a single-use claim, unrenewed deadlines, and ending a run when an answer fails the same way on the same target. | The board lifecycle deep read (`14577c5a`); architecture `88c71d62` waits on it, the inventory and the two predecessor reads. |
| 39e57c0a | Read all 52 Tankpit decision modules, the tick loop, executor and completions at API `ddc13599` into `cognition-research/predecessor-tankpit.md`. Its top level is not utility arbitration: two durable modes chosen by ordered predicates with separate enter and exit gates, ranking only inside a rung, and a behavior score that is a logged constant. It also records the consent-from-evidence and once-per-id greeting rules, social memory that survives a respawn, and the measured dwell-bias loop the forage frontier replaced. | The OSRS brain (`583f4619`) and board lifecycle (`14577c5a`) deep reads; architecture `88c71d62` waits on all three and the inventory. |
| 4c2b83db | Opened goal `bdc36996` for what she decides to do, under the operator's 2026-11-27 FAIRY brief, and wrote `cognition-research/inventory.md` (filed first as `1c27371d`). It covers fairy's three separate behavior machines with file and line, moonstone's measured inputs (no microphone, camera or sensor; touch unverified; no kiosk running), and the Tankpit, OSRS brain and board coordination primitives, marking which shipped and which transfer as TypeScript contracts. The goal's tasks were refiled so each criterion carries the board's decided-by-file marker. | Evaluation spec `b0440db3`, literature hub `e9a10e94` and perception feasibility `a47622ac` are open. Architecture `88c71d62` waits on the inventory, and learned affect `221708d4` waits on architecture and evaluation. See § Cognition research. |
| fa076f1f | Recorded the November 27 animation comparison and primary-source research, Pi decode/skinning measurements and animation provenance validation. Its original C-on-A mesh recommendation is historical: route A was cancelled November 27 and route B December 3. | Carry the useful identity, contact, seam, provenance and playback checks into unfinished route C. Do not rerun the cancelled alternatives. See `animation-research/README.md`. |
| 944502d5 | Smoothed the final head handoff and reused the actual Reels v7 environment renderer. Following feedback that impacts looked like explosions, reduced spray, crown height and mist; rain now falls about 40% slower with roughly one-third wider drops. Rim drips and runoff retain their original timing. Updated the immediate scene poster. | Review the calmer weather on S23. Parameters are recorded in `app/static/storybook/weather.json`; the environment remains a fixed-composition film with an interactive fairy. Head artwork still varies between drawings, and sustained Pi frame pacing remains unmeasured. See `2D_STUDY.md`. |
| e14ce613 | Removed the changing mouth overlay and shortened viewer attention: an 800 ms greeting now turns away instead of chaining a long facing hold. Added a rainward head look and sleepy pause, with taps continuing from the current head or eyelid phase. | Verify the revised behavior on S23. These remain seated head/eye performances; full-body activities require authored artwork or a rig. See `2D_STUDY.md`. |
| be356dad | Published and deployed ground movement phases, eased starts/stops and double-tap running in `87abdb4`; 78 tests, full coverage, 18 mutation checks and built phone/Pi-size review pass. Plan and project wiki updated; latest study opened and confirmed on S23. | Exact foot-contact locking, authored first/last-step clips and the woodland character/wardrobe remain unfinished; physical Pi frame pacing and artistic acceptance still need review. |
| 0a437e36 | Added a separate painted turn/idle/touch example at `storybook.html` with Reels forest layers. After the operator accepted the turn but rejected the facing/idle head, replaced its endpoint with a three-quarter master and registered eye/mouth expressions. | Review the revised facing pose on the phone; the example is sprite playback, not a rigged 2D model or an outfit system. Turning drawings still vary. See `2D_STUDY.md` for provenance and limits. |
| bccdd3ba | The first outer-bound correction missed shifting feet and knees inside the silhouette. The follow-up holds the exact seated body through every pose, uses new head-turn artwork matched to the idle master, and joins the head layers through a hair/neck overlap. | Review the final tap-turn on the phone. Body-pixel checks cover all poses, three scales and breathing phases; built-page checks compare tap and idle at the same ambient time. Generated head texture still varies; see `2D_STUDY.md`. |
| 251f9a67 | Reduced side glances to tiny shifts of the resting eye artwork, removed unchanged feature redraws, and suppressed the browser's full-scene tap tint while preserving keyboard focus. | Review the calmer eyes and touch feedback on S23; blink and greeting timing remain intact. See `2D_STUDY.md` for scope and limits. |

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
  a luminous twilight garden. After reviewing the 3D study, the operator requested a
  painted animation comparison with turn frames and idle loops like Zamanda. The
  selected direction is now a stop-motion character in layered 2D scenery. The separate
  `storybook.html` study is an existing prototype; `docs/2D_STUDY.md` records its limits.

## Priorities, in the brief's order

1. Character behavior architecture
2. HFSM and planner
3. PixiJS rendering prototype
4. Watercolor asset pipeline
5. Persistent world state
6. Touch and voice interaction
7. Cloud AI integration
8. Raspberry Pi deployment

### Historical implementation and reviews, November 23–24

This section records the earlier puppet and rigged study. Its remaining rig-specific
work is not an obligation to complete those approaches before the stop-motion character.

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
- **Operator review after delivery: animation quality not accepted.** Straight translation
  of the cutout reads as cheap floating; rotating one arm does not provide an expressive
  touch response. The operator also cannot perceive the room movement or lighting changes.
  Pixel differences and passing interaction tests establish that effects run, not that they
  are perceptible or convincing. These remain open visual defects. The chosen locomotion
  is **mostly walking, with occasional flights**; do not improve the default glide and
  present it as satisfying that choice.
- **Rigged character study: implemented for review (`bd973496`).** The separate
  [character study](https://moonstone.tailc6ff2a.ts.net/trial.html) uses Three.js with
  real 65-bone humanoid skins, two fitted outfits sharing
  the live skeleton, source animation clips, stride-calibrated walking, turns and
  whole-body reactions. Quaternius's free Standard assets supply the trial geometry and
  animations; their embedded CC0 licenses and exact source archives are recorded in
  `assets/character/rose3d/README.md`. This is an adapted source character, not the final
  Rose likeness or an automatically generated production model. No Mixamo assets have
  been imported. A painted fabric treatment, torso-attached painted wings, foreground
  foliage, moving motes and a local lamp overlay exercise the intended rendering path.
  The main phone URL still serves the earlier Pixi prototype until a replacement is
  visually accepted. Facial morphs, petal garments, bespoke flight clips, furniture occlusion
  and a sustained Pi performance benchmark remain work.
  The initial study passed 50 tests with 100% statements, branches, functions and lines;
  14 scoped mutation checks detect broken rendering, retargeting, garment binding,
  walking, reactions, touch, light, wings, foliage and listener cleanup. The rest-pose
  regression first reproduced a roughly 14.6-degree head error before correction.
  These establish technical behavior, not final visual acceptance.
  Built-artifact review saved fourteen study views and eight existing-app views at
  1600×720 and 824×384, with no page errors. Inspected idle, intermediate walking,
  arrival, reaction and alternate outfit views: the corrected head stays aligned and
  clothing follows the body, but the angular source face and adventurer silhouette
  still need redesign. No physical-phone or Pi frame-rate claim follows from these
  worker-browser captures.
- **Idle and locomotion states: implemented in the study (`da053635`).** The operator
  found the first rig study too soldier-like and requested faster turns and occasional
  idle flight. `character/behavior.ts` now owns explicit rest, look, turn, walk, takeoff,
  fly, land and reaction states, with deterministic timing and interrupted destinations.
  Her idle routine alternates looking, resting, short walks and occasional curved flights.
  A floor tap takes priority over autonomy and reserves 25 seconds from autonomous choices.
  A tap during flight lands her first; a body tap queues one greeting after landing.
  Repeated taps during descent update the destination without restarting the landing.
  Turns accelerate briefly to 9 radians/second; stepping pivots replace the motionless
  rotation, and walking arm swing is softened. Head/torso animation adds small asymmetry.
  Takeoff and landing adapt the source jump clips; flight uses an edited tucked-leg pose,
  a shallow curved path and banking. Wingbeats strengthen during lift, and the floor
  shadow broadens and fades with height. These are authored runtime adaptations of the
  licensed source clips, not newly exported Blender flight animations.
  This controller is a renderer-independent locomotion/idle layer below the eventual
  needs planner. It does not yet supply a nested needs/routine HFSM, saved memory or
  furniture-aware navigation. The source face, boots and trouser silhouette still need
  a bespoke fairy art pass; motion changes do not complete Rose's character design.
  The updated app passes 59 tests at 100% statements, branches, functions and lines,
  plus TypeScript and ESLint. Tests cover a reproducible simulated hour, touch during
  takeoff/flight/landing, queued reactions, airborne garment attachment, wing strength,
  height-dependent shadows, softened arm swing and bounded browser-resume catch-up.
  Built-browser review captures 26 study views and eight existing-app views at panel
  and phone sizes. The initial source jump's spread arms and downward gaze failed
  visual review and were relaxed before delivery; the resulting flight has lowered
  shoulders, a lifted head and tucked legs. No new character mesh was authored.
  Eight scoped mutation checks reject missing flight, skipped/restarted landing,
  repeated reactions, slow turns, stiff arms, weak aerial wings and a grounded shadow.
- **Attention and gait follow-up (`d47ca159`).** The next phone review still found
  her gaze downward, her behavior lifeless and her walk military. Softening the arms
  had not addressed the source stride or the camera's roughly 21-degree downward angle.
  The real-asset reproduction measured a head/view direction dot product of 0.800
  (about 37 degrees apart) and walking travel of 175 scene units/second.
  `character/attention.ts` calibrates face-forward from the actual head inverse bind,
  shares the gaze correction between neck and head, and follows the orthographic
  camera's viewing direction. Rest/look use small smooth glances; a greeting focuses
  on the viewer, while walking and flight keep attention ahead. Tracking is bounded
  relative to the body. After arrival, the head leads before a stepping body turn
  returns her toward the screen; this does not delay touch-directed turns.
  `character/gait.ts` uses two-bone leg IK to narrow walking stance to 84% and shorten
  forward foot travel to 68%; root travel uses the same stride factor, approximately
  119 scene units/second. Foot height, orientation and limb lengths are preserved.
  Upper/lower arm motion is relaxed further, retaining articulated movement.
  Five added real-asset tests cover camera changes, bounded gaze, moving attention,
  neck participation, glances, viewer return and 32 stride samples under changed
  scale, position and heading. Twelve scoped faults are detected by assertions.
  The worker's full `make check` passes 64 tests at 100% statements, branches,
  functions and lines, with TypeScript and ESLint clean.
  Built-artifact review saves 30 study views and eight existing-app views at both
  display sizes. The fixed facial expression, angular source mesh, boot/trouser
  silhouette and recognizable source gait remain artistic limitations: this is
  a movement correction, not final acceptance of a whimsical fairy performance.
- **Deployment (8): prototype served.** Moonstone serves the app over Tailscale; kiosk startup,
  physical touchscreen operation, long-running stability and on-device frame pacing still
  need their own verification. Node enrollment alone does not complete deployment.
- **Behavior architecture (1–2): partial.** The study has autonomous idle/locomotion
  states. The needs planner and nested routine HFSM, persistent state (5), voice and
  cloud AI (6–7) remain unimplemented.

### November 24 review: woodland aesthetic and knee stability (`5cd46c2e`)

The operator rejected the previous visual result again: her chin still appeared low,
the leg twitched while walking, and the walk remained unsatisfying. He clarified that
**whimsical is an aesthetic, not an action or size**, and supplied six images in his S23
Downloads. All six were inspected through authorized Termux SSH. Their filenames, hashes
and observed visual qualities are recorded in `ART_BIBLE.md` § Woodland direction.

The references establish an illustrated woodland fairy: flowing botanical garments,
loose curved hair, a soft expressive painted face, delicate translucent wings, mossy
forest depth and warm focal light. A stock adventurer mesh with a crown and wings misses
that silhouette and material language. Gesture changes and technical test passes do not
close this art requirement. The next art deliverable is the original character and fitted
garments in the real renderer, reviewed as still images and then in motion at phone size.
This remains unfinished; the imported model has not become an accepted final design.

The operator also suggested trying a run. Raw `Jog_Fwd_Loop` and `Sprint_Loop` pose samples
were compared with `Walk_Loop` on the real rig. Their athletic forward lean and pumping
arms do not provide the desired light woodland performance. An authored buoyant run is
a candidate; replacing or speeding up the walk is not a substitute for correcting its
leg discontinuity, and no new running mode is claimed by this review.

The knee regression samples the real shortened walk at 120 Hz across four headings.
Before correction the knee moved 0.1385 model metres in one sample, failing the 0.03 m
continuity bound. Projecting the source knee against the shortened foot target could
reverse its bend direction near extension. The solver now measures the anatomical bend
against the source pose's original hip-to-foot axis, then projects that direction onto
the corrected leg plane. It retains the same foot targets, foot orientation and segment
lengths, and stays continuous as the correction fades out with the walking clip.
At zero walking weight it leaves the clip pose untouched. The mixer establishes its
initial resting pose before accepting input, avoiding a first-step jump from the bind pose.
Resting attention adds an eight-degree chin lift above camera aim, checked independently
from the previous camera-alignment test. These are movement/posture corrections, not
completion of the woodland character aesthetic.

Verification: the worker's full check passes 68 tests with 100% statements, branches,
functions and lines, plus TypeScript and ESLint. Four new real-asset cases cover full-cycle
knee continuity across four headings, startup/reversed taps/settling with an outfit swap,
an unchanged zero-weight pose and the requested chin elevation. Ten scoped mutation faults
are caught by assertions. The published 64 tests remain unchanged.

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

## Cognition research (2026-11-27, goal `bdc36996`)

The operator's FAIRY brief of 2026-11-27 asks for a persistent, nonverbal companion with her own
ongoing life, activities, personality, relationships, moods and choices, even when nobody
interacts. It rules out canned gestures, context-driven obsession and randomness posing as
personality. It asks for research and an approved plan before any implementation, training,
purchase or deployment. Two lines of work answer it:

- **How she is drawn and animated** was researched in `fa076f1f` (`animation-research/`).
  Route C `b80db936` is the unfinished selected line; routes A `51e841c5` and B `25893817`
  are cancelled. See `animation-research/route-c.md` and the current direction above.
- **What she decides to do** is goal `bdc36996`, in documentation tasks:

| Task | Deliverable | Waits on |
| --- | --- | --- |
| `4c2b83db` | `cognition-research/inventory.md`: existing machines, moonstone inputs, predecessor primitives | nothing |
| `b0440db3` | `cognition-research/evaluation.md`: seeded replay, scenarios, metrics and thresholds, written before any design | nothing |
| `e9a10e94` | tech-wiki `believable-agents` hub: Oz, FAtiMA, Generative Agents, OCC, motivation and habituation, and the brief's two references checked | nothing |
| `a47622ac` | `cognition-research/perception.md`: sensing candidates, consent and data boundary, the interpreter packet and provider comparison | nothing |
| `39e57c0a` | `cognition-research/predecessor-tankpit.md`: every Tankpit decision module, its arbitration, humans and greeting, threat and exploration, history, tests | nothing |
| `583f4619` | `cognition-research/predecessor-osrs.md`: every OSRS brain package and design document, observation, progression, recovery, deadlines, tracing | nothing |
| `14577c5a` | `cognition-research/predecessor-board.md`: one board task's real lifecycle, supervision, lead, worker and handoff, and the single-process analogue | nothing |
| `88c71d62` | `cognition-research/architecture.md`: the architecture choice, typed memory and world schema, and the intent-to-performance interface | `4c2b83db`, `39e57c0a`, `583f4619`, `14577c5a` |
| `221708d4` | `cognition-research/learned-affect.md`: a learned model's data, loss, footprint and go or no-go against the baseline | `88c71d62`, `b0440db3` |

The first filings (`1c27371d`, `cd6e4582`, `46bdf5cc`, `6401fa73`, `8375dc02`, `6e6eefb4`) were
cancelled and refiled as these because their criteria lacked the marker that lets a document's
text decide them.

Facts from the inventory that constrain the plan:

- The live storybook's behavior is `app/src/storybook/sequence.ts`, not `character/behavior.ts`,
  which drives only the trial. A decision layer replaces `Sequence`'s `next()` and `choose()`
  and leaves `drawFigure` alone.
- The storybook can perform one seated body, 12 head and eye poses and a baked rain film. Most
  of what the brief imagines (an umbrella, walking, a shrug) waits on `fa076f1f`'s route, so
  `88c71d62` specifies the performance side as an interface. The animation session's asset
  contract originally proposed view ids, expression patches, a gaze target, body motion,
  and independent channels. Its mesh and spring implementation assumptions are historical.
  The stop-motion performance adapter still has to demonstrate the requested actions;
  cognition must not claim that an unavailable performance exists.
- moonstone has no microphone, camera or sensor (measured 2026-11-27). Voice and sensing start
  with a purchase only the operator can approve.
- Tankpit, the OSRS brain and the board are Python, Java and TypeScript in three repositories.
  What carries over are contracts and their tests, not shared code.

## Architecture

`cognition-research/architecture.md` (board task `88c71d62`) tests this pipeline against HFSM,
utility arbitration, GOAP, HTN, behavior trees and a blackboard with an event log, keeps it as the
skeleton, and specifies each stage there (its § 4.3 maps stage by stage); that page owns the
specification, and the paragraphs below are the 2026-11-21 proposal it started from.

Behavior runs headless and deterministic, so a whole simulated day runs in a test:

`world clock + needs` -> `goal scoring` -> `planner (capability-checked)` -> `nested state
machine (resumes where it left off)` -> `reflex arbiter` -> `animation clip machine` ->
`scene renderer`

The separate Three.js study currently implements the locomotion/idle state machine and
clip machine portions. `Behavior` owns activity transitions and navigation intent;
`Performance` maps those states to the one mixer shared by the body and garments.
Room decoration consumes lift intensity for wings rather than choosing its own flight
state. The original Pixi home remains a separate migration artifact until visual review.

**Animation-handler maturity (November 24, task `be356dad`).** `Movement` now sits beneath
behavior intent and exposes still, turn, start, travel and stop phases with independent
walking/running paces. It ramps ground speed at 650 scene units/s² and starts braking from
the stopping-distance equation at 300 scene units/s². That speed drives both navigation
and clip playback. Normal floor taps walk; two taps within 320 ms and 32 CSS pixels request
a light run. Arrival returns the pace to walking for the next autonomous activity. Landing
and greeting preserve a queued destination and pace.

The run uses the actual `Jog_Fwd_Loop`, relaxed toward the resting upper-body pose, with
45% forward foot reach and 80% source cadence. Its root-motion export travels 5.0 metres in
0.933333 seconds, separately calibrated from the walk's 1.30 metres in 1.333333 seconds and
scaled to this character's legs. Pace transitions preserve normalized cycle time rather
than restarting a stride. Paused actions retain their leg correction while fading out;
dropping that correction when playback speed reached zero reproduced a knee jump.

These are implemented speed envelopes and cycle-preserving blends, not independently
authored first/last-step clips or contact-marker-driven foot locking. Exact planted-foot
locking, bespoke start/stop/turn performances and furniture-aware routes remain work.
The run is an adapted reusable clip, not artistic acceptance of the woodland fairy.
No claim of a finished animation handler follows from the present state's existence.

Movement verification: 78 tests pass on the worker with 100% statements, branches,
functions and lines, plus TypeScript and ESLint. Ten added tests cover acceleration and
braking, generated headings/frame rates, real run playback and distance per cycle, pace
changes, knee continuity, outfit swaps, flight interruptions and double-tap boundaries.
All 68 earlier tests remain unchanged. Eighteen scoped faults fail assertions. Built
review captures 60 study views plus eight existing-home views at 1600×720 and 824×384,
including a running outfit swap, with no page errors. These checks do not establish
physical Pi frame pacing or the owner's artistic acceptance.

Saved memory, the cloud AI client and input and output (touch, microphone, audio) sit beside
it as separate injected modules. The language model may only propose capability names; nothing
runs until the plan checks out against the current facts.

**The original home prototype is a cutout paper puppet**: a body with a
resting arm, two head images, two wing pieces and a separate waving arm. These pieces
support the existing flutter, hover, blink, tilt and arm lift. They do not supply a walking
skeleton, articulated legs, separate interchangeable garments, or the proposed reach/sit
performances. This is the implementation being replaced, not the target character pipeline.

### Historical 3D study proposal, superseded as the character target

The following is the November 23 proposal that produced the retained rigged study.
Its implementation and acceptance lists describe that experiment only. The December 3
stop-motion choice replaces its production mandate; no new rig, garment or Three.js
migration is required merely to finish this historical proposal.

The operator raised 3D on 2026-11-23 to support outfits and new animations, and supplied
the phone reference `1_K78ikzusTfw3H6tiALjE-Q.jpg`: a layered town with strong depth,
lighting and foreground separation. Use those visual qualities as the target; do not
assume a reference image establishes how its original renderer works.

The operator subsequently selected walking as her normal movement and asked about a 3D
model that looks 2D/hand-drawn, rigged for animations from Mixamo or other libraries.
That established the direction at the time. A reusable-asset character study exercises the rig,
outfits, animation and renderer; the bespoke model and production migration are not complete.

Requirements of that historical experiment:

- Author one stylized fairy in Blender with a canonical armature, named bones, fixed rest
  pose and scale. Keep body, hair, wings and garments separate. Fit and weight each garment
  to that same skeleton; outfit swapping is asset compatibility work, not an automatic
  benefit of using 3D. The current single painted dress/body cannot supply that wardrobe.
- Export named clips (idle, walk, turn, takeoff, fly, land, react, sit, reach) plus facial blink/expression morphs to
  glTF. New clips must target the same rig. Validate deformation, seams, body visibility
  and clipping on every outfit across the clips, including transitions.
- Preserve the painterly look with authored/baked textures and controlled lighting. Check
  the exported GLB itself; the existing tech-wiki investigation
  `gltf-export-animations-actions-and-apply-modifiers.md` records that Blender procedural
  effects do not automatically reproduce in the web renderer.
- Use a fixed orthographic or restrained-perspective camera, painted color textures and
  soft, limited shading to keep the illustrated appearance as she turns. A toon material
  is one rendering ingredient, not an automatic painterly treatment. Avoid shiny plastic
  surfaces, indiscriminate heavy outlines, or unstable screen-space noise. Implement and
  judge the final materials in the web renderer; a Blender-only shader is not the deliverable.
- Use Mixamo or another licensed animation library for suitable humanoid base motions.
  Adobe documents that extra appendages, including wings, and bulky hair/clothing can
  interfere with automatic rigging. Prepare a clean humanoid rigging mesh, then attach
  separately rigged wings and fitted garments in Blender. Keep the canonical bone mapping,
  asset source, license and import settings with every imported clip. Facial expressions,
  wing motion and fairy-specific performances need separate authoring.
  The current trial uses Quaternius's Universal Animation Library instead. Matching bone
  names alone is insufficient: preserve target limb lengths and account for different
  rest rotations when retargeting, and reject incompatible garment inverse-bind matrices.
- Use one scene renderer, likely Three.js, with a controlled orthographic camera, painted
  planes at explicit depths and simple floor/furniture geometry for occlusion and contact.
  Keep input, navigation and behavior independent of that renderer. Avoid maintaining
  separate Pixi and Three worlds with competing cameras and event coordinates.
- Before committing to the migration, benchmark the actual rig, two garments and several
  blended clips in the layered room on moonstone at 1600 x 720. Record frame pacing and
  memory after sustained running, then review the appearance on the physical panel.

#### Performance and environment acceptance

- **Walking:** look toward the destination, turn, start stepping, travel at a speed matched
  to the walk cycle, stop and settle. Feet must visibly meet the floor without skating.
  Resolve taps onto walkable floor and route around furniture instead of sliding through it.
- **Occasional flight:** use an authored takeoff, wingbeats, turning/banking and landing
  sequence. Aerial movement must be visibly different from walking and remain exceptional.
- **Touch reaction:** respond with coordinated gaze, face, torso and limb animation, such as
  looking up with surprise and then acknowledging the touch. Provide several performances,
  avoid immediate repetition, and blend back into the interrupted activity. Reuse Zamanda's
  behavior-selection ideas; a single-arm rotation does not meet this requirement.
- **Room:** separate relevant painted layers so garden foliage can sway, individual motes
  can travel and lamp light can visibly warm nearby surfaces. Keep fixed architecture still.
  Judge movement and localized lighting changes over a short recording at phone size,
  with the fairy stationary. An observer should see the room animate without being told
  which tiny pixels to watch. Do not substitute whole-image pulsing for local illumination.
- **First asset review:** show the actual exported character turning, walking, reacting,
  blinking and wearing each of two outfits in the target renderer. Review transitions,
  silhouettes and seams. A concept image, procedural mannequin, static screenshot or
  coverage report cannot pass this character-performance review.

Primary implementation references: [Three.js SkinnedMesh](https://threejs.org/docs/pages/SkinnedMesh.html)
requires a skeleton and per-vertex skin indices/weights;
[AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html) plays clips on scene objects.
These support the proposed mechanism, not a claim that the production assets exist.
Additional primary references: [Mixamo rigging requirements](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html),
[custom character and skeleton mapping](https://helpx.adobe.com/creative-cloud/help/mixamo-rigging-animation.html),
and [Three.js toon materials](https://threejs.org/docs/pages/MeshToonMaterial.html).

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
4. The conversation model: a new Anthropic key, the Gemini key, or another. The 2026-11-27
   brief names DeepSeek or an interchangeable provider as an optional interpreter, not a
   personality owner; board task `a47622ac` compares them.
5. The finished stop-motion authoring and playback method, and its performance in the
   layered 2D scene. Neither the earlier rigged study nor an approved still proves it.
6. Whether to add a microphone (and which) to moonstone. Every voice and sound stream waits on
   it; the research may only evaluate candidates on paper until the operator decides.

## Tracking this continuation

- `faf7facb`: painted cutout refresh, software audit passed; later operator feedback
  rejects its locomotion/reaction quality and imperceptible ambience.
- `bd973496`: historical rigged character and motion study, including exported-asset checks,
  browser inspection, source provenance and documentation. A trial passing technical
  checks does not mark the complete companion or final visual design finished.
- `bdc36996`: the cognition goal, with tasks `4c2b83db`, `b0440db3`, `e9a10e94`, `a47622ac`,
  `88c71d62` and `221708d4` (§ Cognition research). Documentation only until the operator
  approves the resulting plan.
- Project wiki: MCPs `wiki/pages/project-fairy.md`, addressable as `project-fairy` in the
  `mcps-codebase` wiki. This is the existing project register; no separate Fairy wiki is
  registered. Keep its live-versus-trial status consistent with this plan.

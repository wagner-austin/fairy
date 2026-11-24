# Painted turn and idle study

Board task: 0a437e36. Open `storybook.html` on the existing Fairy host.

This is a playable visual comparison for the requested painted 2D direction. The fairy
looks into the forest, turns through seven illustrated poses toward the viewer, holds eye
contact, plays a weighted blink, eye glance or smile, and turns back. Tapping the picture or Say
hello queues attention through an unfinished turn, plays the greeting once, and returns
to facing idle. Taps during the greeting do not restart it. Rain, warm light and the
foreground move independently. Hidden-tab gaps are capped so returning does not skip
the entire greeting.

## What is reused

`wagner-austin/zamanda/src/main.ts`, GitHub blob
`9a1c4cac403d94e775a39777e73d562c12da98dd`, read directly on November 24:
weighted idle choices excluding the previous choice, timed frame sequences, a faster
one-shot touch interruption and independent background animation. Its existing player
is tied to its DOM, filenames and audio. This study expresses those behaviors as a typed
sequence with elapsed-time stepping and a separate canvas compositor; it does not copy
the birthday page's audio or character assets.

The forest, mushroom, rock and grass paintings come from local `reels/mushroom-fairy`,
whose checked-out main was `814be39be51f00272a0be106370485ac1dc41fbc`. The forest is
the v7 glade. The other three are that checkout's prepared RGBA cutouts from `out/`.
Their original image-generation records live in Reels `mushroom-fairy/assets/*.json`.
The composition follows the existing mushroom shelter and ledge arrangement.

The new fairy atlas was generated using the built-in imagegen tool from the frame at
4 seconds of Austin's `mushroom-fairy-v6.mp4`, downloaded from his supplied tailnet URL.
It contains twelve painted poses in four columns and three rows, 1448 by 1086 pixels,
with real alpha transparency. The exact prompt is in
`app/static/storybook/prompt.txt`; `provenance.json` records the asset hashes.

The first phone review accepted the turn but rejected the facing head and idle gestures.
The original face turned squarely toward the camera above shoulders still facing away;
whole-sprite idle replacements also shifted the hair, neck and body. The follow-up uses
`expressions.png`, a 1536 by 1024 six-expression sheet made with built-in imagegen edit
mode from the enlarged facing cell. Its exact prompt is `expressions-prompt.txt`.
The first six turning drawings remain intact; the endpoint is now a relaxed three-quarter
pose. All facing expressions share that one master drawing. Only registered elliptical
eye/mouth regions are composited from the expression sheet. Generated registration
differences therefore cannot move the skull, neck, hair, shoulders or clothing during idle.

## What this demonstrates, and what it does not

This is illustrated sprite playback, not a rigged 2D model. The Storybook/coloring-book
generator was inspected for reference and outfit support but was not used to generate
this atlas. The built-in imagegen tool supplied the experimental artwork instead.
There is no trained character model, automatic skeletal posing, interchangeable outfit
system or continuous arbitrary-angle turn here. A future rig would need layered art,
view changes and authored deformation controls.

The turning frames still have small differences in hair, silhouette and dress folds. They
demonstrate the proposed animation language; they do not establish final production
consistency. The modest image count intentionally resembles Zamanda's illustrated
motion rather than continuous 3D motion. The existing home and 3D study remain available.

## Verification

The follow-up worker check passes 87 tests at 100% statements, branches, functions
and lines, with TypeScript and ESLint clean.

The original worker suite passed 84 tests at full coverage. Its ambient assertion was
incomplete: freezing only the forest while preserving fairy breathing still passed.
The follow-up adds a dedicated browser test comparing regions outside the entire fairy
rectangle. The auditor's exact frozen-ambient/live-breath counterexample now fails it.
New expression tests require zero changed pixels outside the eyes/mouth at a held time,
and actual changes inside them. They first failed on the old whole-sprite blink with
99,643 out-of-region changed pixels. Repeated pixel reads explicitly select a CPU canvas
in the test to avoid Chromium changing raster backend and color rounding mid-comparison.
Dimension tests reject both wrong widths and wrong heights before landmark rendering.
Six scoped faults are caught: frozen ambient with live breathing, whole-figure expression
replacement, frozen expressions, displaced eyes, and either ignored sheet dimension.

Real browser cases load the actual atlas and forest cutouts, draw distinct facing poses,
measure independent ambient changes, drive canvas/button events and verify disposal.
Sequence cases cover bridge order, held eye contact, queued taps during both turn
directions, non-restarting greetings, weighted choices without immediate repetition,
different frame rates and invalid inputs. A browser test exposed a first-frame clock
mismatch between `performance.now()` and requestAnimationFrame's batch timestamp;
the player now initializes its clock from the first callback itself.

The built-page review captures phone portrait (412 by 850) and Pi-size (1600 by 720)
views, including the turn, eye contact, idle and actual touchscreen-button events.
These checks do not establish artistic acceptance or sustained physical Pi performance.

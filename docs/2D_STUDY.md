# Painted turn and idle study

Board task: 0a437e36. Open `storybook.html` on the existing Fairy host.

This is a playable visual comparison for the requested painted 2D direction. The fairy
looks into the forest, turns through seven illustrated poses toward the viewer, holds eye
contact, plays a weighted blink, tilt or nod, and turns back. Tapping the picture or Say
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

## What this demonstrates, and what it does not

This is illustrated sprite playback, not a rigged 2D model. The Storybook/coloring-book
generator was inspected for reference and outfit support but was not used to generate
this atlas. The built-in imagegen tool supplied the experimental artwork instead.
There is no trained character model, automatic skeletal posing, interchangeable outfit
system or continuous arbitrary-angle turn here. A future rig would need layered art,
view changes and authored deformation controls.

Generated frames have small differences in hair, silhouette and dress folds. They
demonstrate the proposed animation language; they do not establish final production
consistency. The modest image count intentionally resembles Zamanda's illustrated
motion rather than continuous 3D motion. The existing home and 3D study remain available.

## Verification

The worker suite passes 84 tests at 100% statements, branches, functions and lines;
the existing 78 tests are unchanged. Eleven deliberate faults are caught, including
skipped/reversed bridges, lost queued attention, restarting greetings, repeated or
misweighted idle choices, invalid time, frozen character/background, disconnected taps
and the initial clock mismatch.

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

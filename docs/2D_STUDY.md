# Painted turn and idle study

**Historical prototype.** The current direction, confirmed 2026-12-03, is a stop-motion
fairy character with layered 2D background, midground and foreground (`PLAN.md`).
This page preserves the painted 2D study's implementation, feedback and provenance;
its existence does not establish a finished stop-motion character pipeline.

Board task: 0a437e36. Open `storybook.html` on the existing Fairy host.

This is a playable visual comparison for the requested painted 2D direction. The fairy
looks into the forest, watches the rain, briefly acknowledges the viewer or rests her eyes.
Tapping the picture or Say hello queues attention through an unfinished turn, plays a
short greeting once, and turns away. Taps during the greeting do not restart it. Rain, warm light and the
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
The first six turning drawings initially remained intact; the endpoint became a relaxed three-quarter
pose. All facing expressions share that one master drawing. Only registered elliptical
eye/mouth regions were composited from the expression sheet in that pass. Generated registration
differences therefore cannot move the skull, neck, hair, shoulders or clothing during idle.

## Turn-to-idle size registration

Board task `bccdd3ba` follows the operator's report that the character changes size.
Equal image-cell dimensions did not mean equal character dimensions: at held time zero,
turn frame 5 occupied 339 by 367 scene pixels, while facing frame 6 occupied 363 by 384.
The transition enlarged her width by 7.1% and height by 4.6%, and moved the left/top edges
by 17/16 pixels. This was a renderer registration error between the two generated sheets.

The first registration pass used the six turn cells' measured alpha-128 artwork bounds, expressed as cell
fractions, to align their visible width, height and seat with the held master. The master
occupies source bounds (29, 9, 465, 492) in its 512-pixel cell. The entire original cell
is transformed, preserving its soft outer pixels rather than trimming them at that bound.
Horizontal and vertical registration compensate the slight differences in generated
proportions as well as transparent padding. At scene scale one and time zero, all seven
turn/facing poses measure 363–364 pixels wide and 384–385 tall, with seat edges at 970–971.
These are rasterized bounds; hair and dress details still vary between turning drawings.

Real-asset tests sample all twelve poses at three scales and three breathing phases,
requiring each extent to remain within two output pixels of the master for raster-edge
rounding. The original rendering fails this test. A second case renders all seven forward
poses and their reverse order, requiring distinct drawings and an exact retraced return.
Unregistered turn indices are explicitly rejected. The earlier facial, ambient, timing
and touch regressions remain unchanged.

The worker app check passes all 90 tests with 100% statement, branch, function and line
coverage. Six targeted mutations are rejected: cell-width scaling, cell-height scaling,
lost horizontal anchor, lost seat anchor, a frozen turn and a missing registration guard.

## Held body through the turn and greeting

The next phone review exposed the limit of outer-bound registration: the feet and
knees still shifted within that rectangle at the final turn frame. Equal silhouette
extents did not establish consistent anatomy. The new real-asset body regression
failed on the previous implementation, including frame zero at half display scale.
The built-page comparison also failed on the old bundle at tap step two.

`turns-v2.png` is a replacement four-by-three atlas made with built-in imagegen edit
mode from the first resting drawing in `expressions.png`. Its prompt and SHA256 are
recorded beside the asset. The renderer takes only its upper head region. Every pose
uses the existing resting drawing for the seated body, including hands, knees, skirt
and feet. The old `fairy.png` remains a provenance reference, not a runtime input.

The upper 200 source pixels are prepared once per pair of source images. A smooth
overlap from source rows 140 through 199 joins the hair and neck to the held drawing;
premultiplied additive blending preserves the source opacity through that join. The
new endpoint's measured eye centers were (270,101)/(309,94) after silhouette fitting,
versus the master's (272,94)/(310,88). A 0.925 vertical head scale anchored at the
crown and a 1.5-pixel horizontal adjustment align those landmarks. The final two
head layers progressively approach the exact idle drawing. No body dissolve or
whole-character replacement occurs at the turn-to-greeting boundary.

Both idle and turn render the held body through the same clipped draw operation,
avoiding scale-dependent raster differences between two otherwise equivalent image
draws. The prepared head canvas selects CPU rasterization from the start so repeated
draws do not change color rounding when Chromium migrates its raster backend.

The regression compares all body pixels below scene y=740 across twelve poses,
three display scales and three breathing phases, plus the actual tap sequence.
Additional checks require decreasing final-head differences, an exact final overlap
row, preserved source opacity, cache separation by both images, and rejection of a
real canvas already bound to WebGL. The delivery check compares untouched and tapped
pages at identical clock times through ten actual animation frames, at phone and Pi
viewport sizes. These checks establish body continuity and the tested compositing
properties; generated head texture still varies, and this is not a skeletal rig or
an outfit system. Visual acceptance remains the operator's phone review.

The final worker check passes all 96 tests at 100% statement, branch, function and
line coverage, with TypeScript and ESLint clean. Eight scoped faults fail assertions:
a shifted body, absent head settling, a frozen turn, the old turn asset, source-over
opacity loss, missing overlap, omitted caching and an absent canvas-context guard.
The operator approved correcting the new draft test's mistaken opacity floor of
254: the source paintings themselves have alpha 253 at that pixel, which the test
now reads from the master artwork. Existing published tests remain unchanged.

## Calmer eyes and touch feedback

Board task `251f9a67` follows the phone review that the eyes do too much and the
whole image flashes blue on tap. The large side glances previously replaced both
eyes with separately generated drawings, changing eyelid and iris shapes. They now
reuse the resting eyes with a quarter-source-pixel horizontal offset, about 0.20
scene pixels, blended at half strength to soften the resampled edge. Blink frames
still close and reopen the eyelids at full strength. Unchanged features
are no longer redrawn, avoiding extra resampling of the held mouth and eyes.
That pass left the turn order, idle probabilities and greeting timing unchanged.

The canvas and greeting button suppress the browser's native tap tint and selection.
The greeting button retains a two-pixel cream keyboard focus outline. This removes
the browser overlay; it does not change scene lighting or cancel the tap response.
The restrained eye motion is an artistic adjustment for review, not a claim of a
finished facial rig or final visual acceptance.

Real-image checks constrain glance contrast to less than one fifth of the closed
blink contrast at three display scales, require distinct glance directions, and
require untouched eyes or mouth to remain pixel-identical. Browser checks load the
actual page styles and require transparent tap feedback, disabled selection and a
visible focus outline. Eight targeted faults are rejected by these assertions.
The contrast limit is an authored visual restraint, not a perceptual quality score.
The full worker check passes all 93 tests at 100% statements, branches, functions
and lines, with TypeScript and ESLint clean. All 90 earlier tests remain unchanged.

## Brief attention and quiet idle activities

Board task `e14ce613` follows the next phone review: the mouth briefly changes shape,
she stares too long, and the loop has little variety. The old greeting borrowed a mouth
from a different generated drawing for 240 ms, then followed its 2180 ms greeting with
a 2600 ms facing hold and another expression. The mouth overlay is now removed entirely;
every facing pose retains the master mouth and surrounding skin.

A tap now receives an 800 ms acknowledgment with one blink, then the 840 ms reverse
turn. Autonomous eye contact lasts 650 ms before a short expression and return.
The idle chooser also selects a rainward partial head turn or a sleepy pause, with
no immediate repetition of the previous activity. Rain-watching traverses frames
0, 1, 2, 1, 0 and pauses at the intermediate view. A sleepy pause closes the eyes for
1800 ms. Tapping while watching continues the turn from its current head frame;
tapping while resting opens from the current eyelid phase before greeting. Repeated
taps during those bridges and the greeting do not restart them.

The longer closed-eye pose exposed hard skin edges around the old elliptical eyelid
overlays. Prepared eyelid patches now feather their outer 35% radius while preserving
the painted center, with a cache keyed by source image and feature. The mouth is not
part of this compositing path. Close-up inspection covers watching, facing, closed
and half-open eyes alongside the whole seated figure.

This phone-review requirement supersedes the earlier exact long-hold and smile-mouth
test expectations. Their bridge-order, interruption, no-repeat and frame-rate checks
are retained with the revised authored timing. New tests first fail on the old mouth,
prolonged greeting and absent idle activities. The fixed seated body is still shared
through every state. These are additional head/eye performances, not whole-body
activities: reaching for objects, changing posture and moving around still need
authored art or a rig. Artistic acceptance remains separate from software checks.

The worker passes all 102 tests at 100% statements, branches, functions and lines,
with clean TypeScript and ESLint. Twenty-one scoped mutation runs reject mouth
replacement, prolonged or restarted attention, frozen watching, open-eyed sleep,
lost interruption phases, repeated activity choices, invalid randomness, broken
reverse turns and missing eyelid paint, feathering, caching or context validation.
The previously surviving open-eyed-sleep fault is now caught by a direct check of
the closed-eye hold and reopening sequence.

## Final head handoff and mushroom rain

Board task `944502d5` follows the S23 report that the final turn frame changes
the face and hair, and that rain is missing and should interact with the mushroom
as it did in Reels. The earlier head registration reduced differences between
drawings but still switched the remaining one-third residual to the idle head
instantaneously. The real-scene reproduction measured a 55/255 channel jump at
the 720 ms boundary. Size and body-continuity tests did not cover this defect.

The last three head intervals now interpolate with elapsed time in both directions.
The sequence owns the progress; the renderer blends only registered head layers,
using premultiplied additive contributions. Moving and held heads use the same
raster path, including the exact master endpoint. Eyelid patches start only in
held expression states, and the body still uses its single unchanged painting.
This makes the handoff continuous; it does not make separately generated head
drawings into a consistent skeletal model. The faint intermediate texture change
is still an artwork limitation, and artistic acceptance remains the phone review.

The old seventy-drop effect drew only in the lower-left opening. The new browser
weather follows `reels/mushroom-fairy/fairy.py` and `common/rain.py`: two depths
of rain, first surface contact along slanted paths, short-lived crown/spray at
the same impacts, gathering rim drops, gravity-driven falls and two thin broken
streams off the low left rim. This is a TypeScript/canvas implementation of that
design, not an import of its offline NumPy renderer or audio.

Collision geometry is read from the real mushroom alpha and transformed with the
same placement and sway as its painting. The upper 37% isolates the cap from the
stem and collar. The rock alpha supplies drip landing heights. Rain in front
stops at the cap; background rain and runoff are drawn behind the fairy. Rain
uses cool gray against the warm glade so it remains visible at phone size.

Regression checks cover the precise head boundary, real alpha geometry, changed
placement/scale/rotation, splash-to-drop identity, sheltered foreground pixels,
visible sky streaks, runoff motion and the exported page. These are visual and
geometric software checks, not a fluid simulation or a measured Pi performance
budget. Existing body, expression and touch regressions remain in place.

The worker check passes all 111 tests at full statement, branch, function and
line coverage, with clean TypeScript and ESLint. Thirty-one scoped faults fail
assertions. A missing-master-head fault initially survived the earlier mouth-only
comparison; the added direct source-portrait comparison now detects it. The
old exported page also fails the new visible-sky-rain check. Worker verification
uses the actual assets and browser rather than mocked canvas operations.

## Original Reels weather and earlier first paint

The operator rejected the preceding Canvas weather's appearance and asked to
reuse the other session's rain. That implementation and its geometry-specific
tests have been replaced. The head handoff correction remains. The new
`environment.webm` comes from the actual Reels `mushroom-fairy/fairy.py` at
`814be39be51f00272a0be106370485ac1dc41fbc`, importing its unchanged
`common/rain.py`. It includes the original far/near rain, cap impacts, Gaussian
spray and mist, gathered rim drops, continuous-to-droplet streams, lighting and
grass. It is a 1080×1350, 24 fps, twelve-second silent loop. The film has no baked
fairy and no camera zoom; the existing live fairy draws over her sheltered seat.
Changing the scenery or its collision geometry requires a new environment
export. This is direct rendered reuse, not a new browser fluid simulation.

On demure, import the existing `mushroom-fairy/fairy.py` with its source and
prepared assets available. Set `fairy.FAIRY.sprite.fill(0)`,
`fairy.CAMERA.zoom = 0.0` and `fairy.OUT` to a separate export directory; run
`fairy.frame(i)` for `range(fairy.N)`. Encode `c%04d.png` with FFmpeg at 24 fps,
`libvpx-vp9 -crf 18 -b:v 0 -row-mt 1 -threads 6 -g 144 -pix_fmt yuv420p`,
with `-vf scale=out_color_matrix=bt709 -color_range tv -color_primaries bt709
-color_trc bt709 -colorspace bt709`. The original export left its colour matrix
unspecified; `ffprobe` now reports `color_space=bt709` and `color_range=tv`.
Source and artifact SHA-256s are in `app/static/storybook/provenance.json`.
Independent lossless Reels frames zero and 48 are retained in `app/tests/fixtures`
for comparison with the actual decoded and composited film's sky, cap and runoff.

The old startup waited for six PNGs, approximately 10 MB. S23 Termux measurements
on November 24 Pacific found first response bytes in 0.23–0.28 seconds and all
six concurrent image downloads completed in 4.215 seconds, before browser
decoding. The Pi-to-phone Tailscale connection was direct at 61 ms and the Pi's
load average was 0.05. This sample points to transfer plus startup gating;
it does not prove every reported delay had that cause or measure Chrome's
complete time to interactivity.

HTML now displays an 85,038-byte scene poster while media loads. Only the two
character sheets are requested as still artwork; their lossless WebP versions
total 2,749,392 bytes. All alpha values and all nontransparent source RGBA pixels
are preserved. Browser decoding is normalized through an unpremultiplied bitmap
and one canvas raster before scaled head drawing: using a WebP image or the
bitmap directly changes browser alpha rounding and broke the existing head
settling regression. The original full-size PNGs remain as provenance masters,
not startup requests. Playback begins at the first decoded video frame, without
waiting for the entire 6,127,878-byte loop to transfer. The native media clock
advances the environment; the fairy's state clock still controls her reactions.

Delivery verification deliberately holds the real media request: the poster
must already be visible, and interaction becomes ready after media resumes.
Real playback must advance. Existing head, body and touch assertions remain;
tests that compare animation frames explicitly seek the actual video decoder,
because a paused JavaScript test clock does not pause native media playback.
The lifecycle test uses an active document for real video playback. These
checks and the source-frame comparison do not establish artistic acceptance or
sustained physical Pi decoding performance.

The worker `make check` passes 110 tests with 100% statements, branches,
functions and lines, and clean TypeScript/ESLint. Sixteen scoped faults fail
assertions. The new original-film test first failed on the preceding Canvas
implementation, and the delayed-media poster check failed on its exported page.
The loader registers a video-frame callback before loading and captures each
presented frame through a `VideoFrame` snapshot into a canvas, then closes it.
It waits for both loaded data and the first captured frame. Fairy redraws reuse
that frame instead of repeatedly copying the video surface. Disposal cancels
both clocks and removes
the media element. A full-suite run had observed an empty initial rain frame;
exported-page reruns also caught an unchanged sky after a completed seek. The
seek helpers now check the captured frame timestamp, not just `currentTime` or
`seeked`, retaining all existing pixel and motion assertions. The fixed source
is 24 fps with millisecond WebM timestamps.

## Calmer mushroom impacts (2026-11-25)

The operator described the cap splashes as explosions and requested slower rain
with slightly larger drops. The unchanged Reels renderer now uses the checked-in
`app/static/storybook/weather.json` profile. Far/near speeds are 650/1050 rather
than 1050/1750 pixels per second, and widths are 1.9/3.2 rather than 1.4/2.4 pixels.
Counts fall from 350/100 to 280/80, with shorter streaks so the heavier drops do
not become long bright rods. This changes rain parameters, not video playback
speed: grass, lighting, rim drips and runoff retain their original timing.

Near impacts use two spray particles instead of five, crown height 22 instead
of 70, initial rise 35–75 instead of 140–320, and mist strength 2 instead of 25.
Far impacts are reduced similarly. Shorter lifetimes, smaller particles and
lower opacity retain contact at the cap without the broad burst cloud.

To reproduce, load that JSON before exporting the pinned Reels frames. Replace
`fairy.FAR_RAIN` and `fairy.NEAR_RAIN` with `fairy.Rain(fairy.W, fairy.H,
fairy.LOOP, **profile[name])`, and `fairy.SPLASHES` / `fairy.FAR_SPLASHES` with
`fairy.Splashes(fairy.W, fairy.H, **profile[name])`. Then use the existing export
and BT.709 encoding recipe above. No copy or fork of the rain implementation is
introduced. The two lossless source-frame fixtures and poster are regenerated
from this same profile; provenance records the profile and film hashes.

The shelter regression holds the fairy's pose and animation clock fixed while
seeking the real film from zero to two seconds. It requires nearby weather to
move and bounds changes inside her painting by the source alpha transmission
plus one rounding level. The artwork's interior alpha is 253, so an exact
zero-change requirement would incorrectly reject background transmission.
The auditor's foreground-film counterexample (alpha 0.3 after the fairy draw)
fails with 36,058 channels exceeding that bound; restored layering passes.
The source-frame comparison also rejects the previous, excessive-splash film.
The final sequential worker `make check` passes 111 tests at full statement,
branch, function and line coverage, with clean TypeScript and ESLint. Exported
phone and Pi-size checks pass loading, weather, head handoff, held-body and touch
cases; their screenshots were inspected separately from the assertions.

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

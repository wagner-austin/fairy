# Historical route comparison protocol

**Current scope, 2026-12-03:** stop-motion character, layered 2D scenery. Route A (`51e841c5`)
and route B (`25893817`) are cancelled; route C (`b80db936`) remains unfinished. The original
three-route comparison below is retained as research history, not a requirement to run
all three. Its rig-specific outfit and motion-data tests do not choose the new pipeline.

Identity, loop seams, texture flicker, contact, occlusion, actual-device playback and human
review remain relevant to the selected stop-motion work. Record outputs, including failed
ones, with an animation manifest (`reproducibility.md`). The historical visual baseline
is `app/static/storybook.html` over `environment.webm`.

## Original four-test comparison

| Test | Passes when |
| --- | --- |
| Seated idle: breath and blink | A 12 s loop with no seam, blink and breath on independent clocks, watercolor texture unchanged |
| Head turn to the approved frontal face | The final frame's head region is byte-identical to the approved `front` head painting |
| Graceful walk | A ballet-derived walk (CMU subject 5, `cmu-mocap-subject-5-ballet-vocabulary`) with planted feet |
| Outfit swap | The same motion with one second outfit, no new motion data |

Each test is run at a subtle and a large amplitude (a small glance and a full turn; a slow and a
full stride), because subtle motion hides seams that large motion shows and the reverse for
stretching.

## Measurements

| Metric | How it is measured | Threshold to report |
| --- | --- | --- |
| Loop seam | Mean absolute RGB difference between the last and first frame, against the median of consecutive pairs | Seam no larger than the median pair |
| Endpoint face identity | Pixels changed inside the head mask between the final turn frame and the approved face | 0 for routes A and C; reported for B |
| Face and hair drift | Mean CIE delta E inside the face and hair masks against the approved view, per frame | Plotted over time; the 2D study's 55/255 jump (`docs/2D_STUDY.md` L 183-200) is the known failure |
| Foot sliding | Ankle landmark displacement while that foot is in contact, pixels per frame | Reported per contact |
| Texture flicker | Temporal mean absolute difference inside regions that should be still (the torso during a head turn) | Reported per frame |
| Clipping and layer seams | Pixels where alpha drops below the layers' union, or a limb crosses a layer it should be behind | Count per frame |
| Render performance | Frame pacing on moonstone in the kiosk browser at 1600 x 720 | 24 fps sustained, 95th percentile frame time |
| Human review | Side-by-side with the baseline, routes unlabeled, judged for grace, identity and liveliness | Written verdict per route |

Pose accuracy (landmarks against the CMU source) and aesthetic quality (human review) are reported
separately: neither stands in for the other.

## Outputs per test

Side-by-side video against the baseline, a contact sheet of every eighth frame, the metric table
above as JSON beside the manifest, and the manifest itself. Videos larger than the repository
should hold are release assets (`reproducibility.md`, Storage).

## Hardware each route needs, and where it runs

| Route | Authoring hardware | Where on the fleet |
| --- | --- | --- |
| A | CPU; Godot or Blender headless; Gemini for layers | any node |
| B | Wan2.2-Animate-14B: no official VRAM figure for Animate, 80 GB stated for other 14B models (`wan22-animate-modes-commands-and-licence`); Wan-Animate-2: 2 to 8 A800s (`wan-animate-2-weights-need-multi-gpu`) | not on demure's single 24 GB RTX 3090 Ti without block swap and FP8 (`comfyui-wanvideowrapper-block-swap-and-fp8`, medium confidence); rented multi-GPU otherwise |
| C | One GPU for matting and propagation; EbSynth runs on a GTX 1070 class card (`stylizing-video-by-example-keyframe-propagation`) | demure, after checking the GPU is free |

## What this task already measured

The moonstone figures in `runtime.md` (VP9 decode 163 fps on 4 threads, 5,000-vertex skinning in
0.39 ms) are this plan's first two performance measurements. The benchmark script is
`docs/animation-research/bench/lbs-bench.mjs`.

# Plan

## Current direction

The companion is a **Blender Cycles stop-motion stuffed bear** in a **2.5D layered woodland
clearing**, running as a zero-framework TypeScript Canvas 2D app on `moonstone` (Raspberry Pi 4
Model B 8 GB, NixOS aarch64, Waveshare 10.4HP-CAPQLED 1600×720 20:9 touchscreen), served at
`https://moonstone.tailc6ff2a.ts.net/` (`index.html` and `/bear.html`).

- **Studio & sprites (`art/blender/`, `app/static/bear/`)**: Scripted 0.46 m plush bear rigged
  and groomed with 2.8 million fur strands, rendered in Blender 5.0.1 Cycles OptiX (36 mm / 85 mm
  lens, 192 samples, shadow-catcher floor, WebP q90) into **362 sprites across 27 clips**:
  254 original frames in the 17 base clips
  (`idle`, `look`, `wave`, `turnR`, `turnL`, `stopR`, `stopL`, `walkR`, `walkL`, `sitDown`,
  `standUp`, `sitIdle`, `sitLookL`, `sitLookR`, `sitFeet`, `sitPat`, `sitWave`), plus
  108 frames for grabbing, carrying and releasing the balloon, verified
  byte-for-byte by `python -m fairy_art verify-bear` and `app/tests/bear-provenance.test.ts`.
- **Runtime & behavior (`app/src/bear/`)**: `Director` drives stop-motion playback with
  rig-measured `walk_advance`, `turn_advance`, and `stop_advance` tables so planted feet stay
  locked on the clearing floor with zero slide; `entry.ts` runs walking and 2-step curved turns
  at `1.4×` (`16.8 fps`), calm torso-only breathing idles at `0.25×` (`3 fps`), and gestures at
  `12 fps`. `page.ts` + `report.ts` send load and error beacons to moonstone's declarative
  `/api/client-log` sink.
- **Planned cognition (`docs/cognition-research/architecture.md`)**: Life-mode HFSM (asleep,
  drowsy, awake) over tiered utility arbitration, authored methods with world-evidence completion,
  and an append-only event log — planned to sit beneath the bear `Director` adapter.
- **Retired prototypes removed (`54e961e3`)**: The earlier Nov–Dec 3 PixiJS 2D puppet, Three.js
  3D trial, and 2D fairy storybook prototypes (and their ~106 MB of assets and unused dependencies)
  were removed cleanly from `main`; their full history remains in git history, and the four source
  paintings cited by `app/static/bear/provenance.json` live under `assets/bear-sources/`.

## Future work

### Delivered bear foil realism and string drag

Goal Room `fairy-bear-site`, goal `f3e11dee`, retains this plan as its `planPath`.
Task `a2f9c488` rebuilt the foil inflation, seams, wrinkles and outdoor
reflections after independent acceptance of a 16-sample preview. Task
`b48674f7` added mouse/touch string dragging, bear attachment and fixed anchors.
Both shipped together at fairy `f3daf009`, asset version `b12696c2f281`.
All 362 existing bear sprites, including the 254 original frames, remain
byte-identical. See [diagnosis and previews](FOIL-DIAGNOSIS.md),
[render and package checks](FOIL-VERIFICATION.md), and
[live delivery receipt](FOIL-LIVE.md). Current task status lives on the board.

Operator live review via liaison DM 19026 approved the heart unchanged.
Task `667d4544` delivered the approved middle letter finish after reviewed
previews (DM 19043); `6a4cd00c` delivered body or string dragging with a
naturally hanging loose string below an anchored balloon. These shipped at
fairy `87c3447`, asset version `7c432c888a93`. Heart and all bear sprite bytes
stay frozen. The new anchor semantics replace the original fixed-tail
behavior. Task `f26e92ad` corrected transient snow contamination in the poke
verifier with positive and negative acceptance-boundary tests. See
[letter polish](LETTER-POLISH.md) and the
[current live receipt](LETTER-LIVE.md). Current task status lives on the board.

### Phase 2: shared companions and living scenes

The operator authorized Emma at `emma.austinwagner.org` on `5ed61b53`.
Goal `fairy-companions` (`045c1272`) owns this queue. Bear goal `f3e11dee`
retains its original edge, load and poke criteria. Hannah remains paused.
The operator approved the standing cat and the still picture of her curled in
the furnished room on `c1f49f0f` (commit `ab273e1d8900143d40cc939513d3baad64d52172`,
approved `7680x4320` PNG SHA-256 `18da9127e04e1235fa326daca005738daa2480377f1c84d4c7a7644b12d50dee`,
Blender 5.0.1 Cycles OptiX, 192 samples, seed 7, denoiser off). They replace
the sketch (`bc64bea9`) and the first room (`76081821`). Her sculpt and coat
tones are private inputs with pinned hashes; [ART-PLAYBOOK.md](ART-PLAYBOOK.md)
has the commands. [PARKER-MOTION.md](PARKER-MOTION.md) plans her clips, the
floor lamp, the page and its hosting; the operator sees low-sample moving
frames before any long render.
Keep the joint tasks below scoped to Emma until Hannah is authorized.

The Bear page defaults to woodland, birthday off, an empty asset version,
the theme’s plate folder and no reporter. Keep explicit hosted overrides.
Emma selects her own room and asset root, with balloons and audio off.
Never substitute the Bear pack on error. Accept a local preview only after
browser boot and missing-pack tests. Public release needs approved art, the
device measurements below and a served check with a rollback target.

#### Primary-source inventory

Reviewed fairy `fc67ef2`: `app/src/bear/{page,entry,scene,director,manifest}.ts`,
the winter and image-load owners, bear/balloon studios, and
[FOIL-DIAGNOSIS.md](FOIL-DIAGNOSIS.md), [LETTER-POLISH.md](LETTER-POLISH.md),
[LETTER-LIVE.md](LETTER-LIVE.md). The latter is the latest delivered foil,
body-drag, load and poke receipt; earlier follow-up wording above is history.
Reviewed reels `README.md`, `common/{layers,imaging,rain,figure,sound}.py`,
`dock-tv/tv.py`, MCPs `wiki/pages/plan-corvis-tv.md`, and board tasks
`83e33ef5`, `10bbaf6f`, `b65f001d`. Wiki search confirmed the same owner contract.
Reels is an offline numpy/Pillow renderer, not evidence of browser speed.
[Canvas optimization](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API/Tutorial/Optimizing_canvas)
and [WebGL practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)
support caching repeated draws, bounded buffers and avoiding synchronous readback.

#### Canonical owner and real entrypoint

Fairy owns companion/scene policy, manifests, art and verifiers. corvis-tv
consumes pinned byte-for-byte lifts through its existing `lift-lock.json` and
`lift-check`, deleting local copies. Never reverse-lift or add kiosk physics.
Reels supplies techniques, not a runtime dependency. Scene-specific code stays
in fairy; genuinely cross-product primitives later belong in a named leaf
library, never maketools.

Proposed `app/src/companions/` contains the strict descriptor registry and
engine factory; `app/src/living/` contains scene data and compositor. These
are planned module boundaries, not existing APIs. Page/kiosk adapters inject
clock, seeded randomness, asset decoder, renderer and optional audio port.
Only the outer entrypoint owns rAF, visibility and input. One update/draw loop
uses bounded fixed steps for weather while authored clip cadence remains
independent of display refresh. Preserve rig-measured foot advance.

Descriptors declare asset root/version, stage geometry, clip/cadence mapping,
behavior adapter, depth layers, colliders and optional interactions. Strict
readonly Zod schemas parse once and reject unknown fields, absent clips and
bad contours. One registry selects companions; no parallel species dispatch.
Hannah's oak/dapple profile, Emma's room/window/lamp and Bear's clearing/winter
are scene data. Bear-only balloon actions remain optional capabilities.

First route existing bear `page.ts -> entry.ts` through this factory, preserving
Director behavior. Test a synthetic second descriptor through that same live
entrypoint. Then add one rain/solid and one lit moving layer before building
Hannah/Emma preview pages. No test-only engine or speculative full renderer.

| Existing task | Sole responsibility | Phase 2 connection |
| --- | --- | --- |
| `83e33ef5` | fairy/art contours + fairy/app snow settle: 48 alpha>=128 samples/frame, six pooled flakes, 1.5–2.9 s residence, <=0.15 s motion melt | Reuse its contour convention and settle implementation for all companions. |
| `10bbaf6f` | corvis-tv lifts winter plates/snow/settle and deletes copies | Extend the same lock after fairy publishes; retain deploy GO and rollback checks. |
| `b65f001d` | DOM-free cadence, geometry and priority loader lifted from fairy | Registry slice `820cac99` runs independently in `fairy/app` without waiting on `b65f001d`'s paused `corvis-tv` lift. |

Before moving an owner, trace and test bear hosted/local aliases, theme selection,
standalone balloons where shared loading changes, and the kiosk. Preserve bear
1600x720/ground 672/height 320 and TV 1920x1080/ground 1006/height 440 profiles,
TV birthday=false, base/carry clips, progressive awake/whole states, retry errors,
asset tokens, poke and mouse/touch body/string drag. Delete replaced modules and
imports at cutover; a duplicate-owner guard must reject reintroduced cadence,
loader order or weather policy. Refresh the kiosk lift at the same owner revision.

#### Reels-to-browser mapping

| Technique/source | Canvas 2D first slice | Optional WebGL / boundary evidence |
| --- | --- | --- |
| `layers.py` depth; `rain.py` solid stops, splashes, drips | Stable ordering: plate, rear weather, mid solids, companion/settle, foreground foliage/weather. Offline occupancy masks plus sprite top contours; swept segment intersection in solid-local coordinates and matching depth bands. Fixed particle pools. | Instanced quads consume identical CPU simulation. Test slanted fast drops, first intersection and overhangs: top contours alone cannot model every solid. No per-frame getImageData. |
| `dock-tv/tv.py` surface light and directional rim | Prebaked receiver masks and alpha-edge rim masks; cached low-resolution light stamps animated at 10–15 Hz. Emma lamp/window, Hannah dapple and Bear warm glow share one schema. | Batched shader uses the same state; golden scenes detect light leakage. This is composited lighting, not full 3D relighting of baked sprites. |
| `layers.py` Camera/paper grain; `imaging.py` film grain | Overscan by twice maximum displacement, layer-local fixed paper texture, slowly refreshed seeded film tiles. Draw/input/collision share transforms. No geometric boil or per-frame full-screen noise. | UV offsets and bounded noise textures; test alpha fringes, edges and texture seams. |
| `figure.py` rooted sway/breath; `layers.py` Cutout pivots | Foliage rotates about authored roots with staggered phases. Companion anatomy stays in authored Cycles clips; do not apply offline figure ripple to plush bodies. | Optional foliage mesh deformation only. Reduced motion freezes decoration while retaining interaction feedback. |
| `sound.py`, `dock-tv/tv.py` ambience | Optional licensed small loop, muted initially, explicit user gesture, volume, hidden-page suspension and teardown. Never gates awake. | Renderer-independent audio port; test autoplay denial and repeated scene entry. |

Canvas is the default. Add WebGL only after a repeatable target-device Canvas
bottleneck, using the same scene state and render-list contract. Capability
selection and context-loss recovery go through one renderer interface, with
Canvas/static-poster recovery; never a separate fallback simulation.

#### Proposed budgets and evidence gates

These are **targets, not measurements**. A 60 Hz frame is 16.67 ms; >=55 fps
median corresponds to <=18.18 ms. Initial allocation: simulation/input <=2 ms,
draw submission <=6 ms, raster/compositor <=6 ms, leaving ~2.7 ms slack.
CPU timestamps alone cannot establish raster cost. Also report p95 <=25 ms and
<1% intervals >50 ms after loading; tail targets supplement the median gate.

Start at 1600x720 backing on Pi touch, 1920x1080 on TV and capped DPR on S23.
Initial incremental effect-cache ceiling: 16 MiB decoded RGBA; optional effect
transfer <=1 MiB beyond the wake pack. These are not total-app memory limits.
Measure total memory against bear baseline, load decoration after awake, cache
masks on clip change, cap pools and release frames on companion changes.
If over budget, reduce particles, light-buffer resolution and grain refresh,
then decorative parallax/sway. Preserve input timing and collision safety.
Pause hidden tabs and discard accumulated elapsed time on resume.

Committed harness: moonstone 120 s idle + 60 s dock scroll; S23 Chrome 120 s
idle + 60 s touch interaction, all effects enabled. Report median/p95/outliers,
backing dimensions, cache bytes, thermal/browser state, SHA and deployed digest.
Test resume, resize, reduced motion and context loss. Preserve five-run bear
load limits: returning <=4.5 s, cold/reload <=5 s, 20 Mbps/40 ms <=21 s;
poke press <=40 ms/release <=120 ms with approved dent geometry. Poster/awake
must not regress from recorded baselines. New pages inherit these targets but
remain unmeasured. Missed targets produce bounded tuning tasks, not silent
acceptance reductions.

#### Implementation dependencies

The shared slices link to the three existing corvis-tv tasks. Emma modeling
can proceed independently of their runtime work. Code slices require normal package checks and positive/
negative entrypoint tests; owner/verifier changes get independent review.

| Task | Deliverable / scope / estimate | Waits on |
| --- | --- | --- |
| `5ed61b53` | Dedicated goal and consumer contract (done) | Emma kickoff |
| `bc64bea9` | Initial Emma sketch (replaced by `c1f49f0f`) | Emma kickoff |
| `820cac99` | Bear registry entrypoint; fairy/app; 35–45 min (does not wait on `b65f001d` of paused `corvis-tv`) | `5ed61b53` |
| `73e3dead` | One depth-aware rain/solid; fairy/app + art; 35–45 min | `820cac99`, `83e33ef5` |
| `8c415fb6` | Bear-page Canvas glow, parallax, sway, and grain; fairy/app; 35–45 min (Emma's room floor lamp is in `0c33894a` / `b2417c01`) | `820cac99` |
| `ed7f35f4` | Neutral Hannah squirrel studio preview (paused; cat half delivered by `c1f49f0f`); fairy/art; 30–45 min | `5ed61b53` |
| `ccc15738` | General scene-pack verifier/loader (depth, pivots, masks, contour; Emma's frame pack is in `53ed615f`); fairy/art + app; 30–45 min | `820cac99` |
| `d1e15a63` | Hannah/Emma local preview entrypoints (Hannah paused; Emma's real page with Parker and the lamp is in `b2417c01`); fairy/app; 35–45 min | `ccc15738` |
| `1cfc9575` | Pinned lift and device measurements; fairy/app + corvis-tv; 30–45 min | `73e3dead`, `8c415fb6`, `d1e15a63`, `10bbaf6f`, `b65f001d` |
| `37baa399` | Optional opt-in audio (off for Emma); fairy/app; 20–30 min | `820cac99` |

Emma's active motion, floor lamp, frame-pack, page, and release queue
(`f48e2eb8`, `a4ee94e8`, `43237fd1`, `0c33894a`, `53ed615f`, `b2417c01`,
`84a35958`, `5e01cf54`) lives in [PARKER-MOTION.md](PARKER-MOTION.md)
(authored by `193648e7`, after `bfbeb7d7` and `43879481` landed the cat build
record, fixed follicle identity, and unified `Pose` value). Private references
at `/home/corvis/ref-photos/{hannah,emma}` remain outside the agent pipeline:
never access, describe, copy, upload, commit or post photo contents. Use
procedural previews and operator-provided non-sensitive art direction only.

### Bear site: load speed, winter theme and quick poke

Planned by MCPs board task `fa05a45c` (2026-12-19) on the operator's "yes go"
to the liaison's bear-site proposal (liaison `gemini-mcps-1218-ac79`, DM 17839),
and his "yes to 1." (DM 17849) adding snow that settles on the bear and melts.
Fairy-only tasks live in Goal Room `fairy-bear-site`. The shared winter art
(winter clearing, snow, settle-and-melt) is designed in MCPs
`wiki/pages/plan-corvis-tv.md` (*Winter scene shared with the bear site*) and
filed in room `corvis-tv`. Status lives on the board (`task_goal_plan`).

#### Measured 2026-12-19 (read-only, from ziggurat)

Serving path: bear.austinwagner.org, then cloudflared (MCPs `cloudflared/config.yml`),
then the `bear-files` nginx on demure (MCPs `bear-files/nginx.conf`) over
`app/dist-hosted`. `make build-hosted` runs `app/src/hosted/stamp.ts` to stamp
`bear.html`, `index.html`, and `balloons.html` with 12-hex SHA-256 asset and
bundle tokens (`?v=...`) and emit the three active sentinel files under
`dist-hosted/versions/` (`assets-<ver>`, `bear-js-<ver>`, `balloons-js-<ver>`).
`bear-files` nginx validates every non-empty `?v=` against `/srv/bear/versions/`
and returns HTTP 404 (`private, no-cache` / `Cloudflare-CDN-Cache-Control: no-store`)
for stale or unknown versions while serving active versioned assets with browser
`public, max-age=31536000, immutable` and edge-only
`Cloudflare-CDN-Cache-Control: max-age=3600, stale-while-revalidate=86400, stale-if-error=86400`
so active assets stay cached for an hour and revalidate asynchronously without
blocking visitors while retired versions still expire to 404 without a hand
purge (`bear-files` logs non-2xx/3xx requests to stdout for diagnosis). Both
`picture()` and `loadBalloons()` share the zero-dependency bounded retry loader
in `app/src/image-load.ts` (`[150, 400, 900]` ms backoff, 4 total attempts on
the exact same URL) after the 2026-12-19 11:19Z `FAIRY_BEAR_ART` report (origin
logs on `demure` showed zero nginx errors, zero `cloudflared` errors, and had
`access_log off`; the synchronized 300 s revalidation burst was an inference,
not a measured origin cause). (At the 02:10Z baseline
below, the live page carried `?v=0d967e4757b2` and `bear.js?v=4520c52939d7`.)

Headers, `curl -sI <url>` twice each at 02:10:03Z and 02:12:25Z:

| URL | cache-control | cf-cache-status |
|---|---|---|
| `/` | private, no-cache, no-transform | DYNAMIC |
| `/bear.js?v=4520c52939d7` | private, no-cache, no-transform | BYPASS, both times |
| `/bear/sprites.json`, `/balloons/sprites.json` (fetched unversioned) | private, no-cache, no-transform | DYNAMIC |
| `/bear/poster.webp?v=…`, `/bear/spr_idle_00.webp?v=…`, `/bear/clearing.webp?v=…` | public, max-age=31536000, immutable, no-transform | HIT, age 2535 |
| the same pictures without `?v=` | private, no-cache, no-transform | BYPASS |

The page asks for every picture versioned, and those already hit the edge.
"BYPASS on /bear/*" is true only of unversioned URLs. What misses is the bundle,
which nginx's `bear.js` location serves private whatever its `?v=`, and the two
manifests. Cloudflare's *Default cache behavior* page (read 02:15Z) says that
`private` and `no-cache` are never stored and that caching goes by extension:
JS, WEBP and PNG are cached by default, and "The Cloudflare CDN does not cache
HTML or JSON by default", which would need a Cache Rule. No repository owns one
(`git grep` over MCPs, 02:16Z). Origin Cache Control is always on for Free, Pro
and Business plans, and `immutable` only affects browsers.

Load measured with Playwright Chromium (headless, 1600x720) from CDP Network
events. The scripts (`load.mjs`, `warm2.mjs`, `decode.mjs`) were kept in the
planner's scratchpad; the loader task commits their successor as the receipt.

| Run | Instant | Requests | Bytes over the wire | Awake | Whole |
|---|---|---|---|---|---|
| cold, unthrottled | 02:12:56Z | 391 | 46,928,222 | 1.32 s | 8.70 s |
| same-tab reload | 02:13:07Z | 391 (105 network) | 6,327 | 0.61 s | 28.77 s |
| cold, 20 Mbps and 40 ms RTT | 02:17:12Z | 391 | 46,927,676 | 3.21 s | 23.91 s |
| same-tab reload, 20 Mbps | 02:17:37Z | 391 (45 network) | 6,195 | 31.01 s | 37.00 s |
| cold, fresh profile | 02:19:20Z | 390 | 46,927,485 | 1.33 s | 9.63 s |
| returning visitor (browser relaunched on that profile) | 02:19:59Z | 391 (8 network) | 6,146 | 0.99 s | 8.54 s |
| returning visitor again | 02:20:12Z | 390 (7 network) | 5,069 | 1.22 s | 8.37 s |

Cold bytes: 362 bear sprites (800x640 RGBA WebP, about 132 KB each) 42,965,019;
16 balloon PNGs 2,499,817; plate and cut-outs 1,073,985; poster 240,426;
`bear.js` 135,181; four `/api/client-log` beacons, each answered 404.

The waterfall, cold and unthrottled, in ms from navigation:

1. HTML 0-373.
2. Poster 381-448 and `bear.js` 385-482, in parallel.
3. Manifests 507-602: `entry.ts` awaits the poster, then `scene.ts` fetches `sprites.json`.
4. Scenery and `idle` 629-865; awake at 1,321.
5. The seven `LATER` groups, strictly one after another: wave 1104-1231, right walk
   2692-2839, left walk 3288-3545, grab and carry 3975-4881, sit 5928-6177, seated
   fidgets 6595-7146, look 8268-8410.

A group's requests start only after every picture of the group before it is
fetched and decoded: `picture()` awaits `image.decode()` and `later()` awaits
each group's `Promise.all`. The 0.4-1.5 s gaps between groups are decoding with
the network idle. A returning visitor fetches about 6 KB and still waits 8.4 s,
so the whole load is bound by decoding behind the group barriers, not by the
network. Both same-tab reloads also stalled for 24-31 s inside one barrier with
every byte cached; the loader task re-measures that case.

Decode experiment (`decode.mjs`, all 362 sprites prefetched to blobs, 6 cores,
02:21:36Z and 02:21:47Z):

- batches of 24, each awaited in turn: 4,236 and 4,170 ms;
- every `HTMLImageElement.decode()` at once: 1,661 and 1,873 ms;
- every `createImageBitmap` at once: 1,610 and 1,334 ms;
- `drawImage` of an ImageBitmap and of the HTMLImageElement differed in 0 of
  16,384,000 bytes over 8 sampled frames.

Decoded, the 362 frames hold 362 x 800 x 640 x 4 bytes, 741 MB.

#### Design 1: edge-cache what is versioned and remove the waterfall, with no pixel changes

- **No repackaging.** Sprite sheets would need re-encoding: lossy WebP loses a
  generation, and lossless sheets are several times larger. The request count is
  not the cost either: a group of 12 to 36 edge HITs over HTTP/2 completed in
  100-900 ms. Every sprite stays byte-identical, so the existing SHA-256
  provenance check proves the art unchanged. The loader task also compares
  canvas pixels at fixed shots, before and after.
- **Edge, in `bear-files` (MCPs).** Serve `bear.js?v=` and `balloons.js?v=` through
  the same versioned map as the sprites: public, max-age=31536000, immutable on
  200, 206 and 304, and private no-cache when unversioned or on errors. JS is
  cached by extension by default, so this alone makes the bundle a HIT. HTML stays
  private no-cache so a deploy lands at once.
- **Manifests ride the bundle.** `bear.js` imports `static/bear/sprites.json` and
  `assets/balloons/sprites.json` at build time (esbuild's JSON loader). The
  manifests then travel inside the content-versioned immutable bundle: two round
  trips go, and no Cache Rule is needed for JSON, which Cloudflare does not cache by
  default. The JSON files stay the single source the art verifier checks, and
  corvis-tv keeps lifting `sprites.json` unchanged.
- **One priority pipeline in `scene.ts`.** `later()`'s group barrier is replaced by
  one queue over every picture still to load. It holds the wake set, then the
  `LATER` order, now used as priority rather than as barriers. Every request is
  issued at the start with `fetchPriority` (`high` for the wake set, `low` for the
  rest). Each picture decodes as soon as its bytes arrive, and a clip joins
  `frames` the moment its last picture decodes. The type stays HTMLImageElement,
  whose decoded memory the browser may discard. ImageBitmap would pin 741 MB for
  a 15-25% decoding gain.
- **No poster gate.** `startBear` no longer waits for the poster before asking for
  anything. The poster keeps `fetchpriority="high"` and the wake set follows at
  its own priority; acceptance shows the poster still paints no later than today.
- **No dead beacons.** The hosted origin serves no API (ruling on `b805be71`), so
  the hosted page's four beacons per visit answer 404. The hosted build is made
  without a report sink; moonstone keeps its own. This is a separate task.

Targets, each the median of 5 runs per condition of the committed live-load harness
`app/tests/delivery/load-live.ts` against the live site. The harness is the successor
of the planner's scripts, takes the URL as an argument and never runs in `make check`,
because it reads the network:

| Run | Today | Target |
|---|---|---|
| returning visitor, whole | 8.4 s | at most 4.5 s |
| cold, fresh profile, whole | 9.6 s | at most 5.0 s |
| same-tab reload, whole | 28.8 s | at most 5.0 s |
| cold at 20 Mbps, whole (bandwidth floor 18.8 s) | 23.9 s | at most 21 s |
| awake, at each profile | 1.33 s, or 3.21 s at 20 Mbps | no later than today |
| poster painted, at 20 Mbps | ended at 580 ms | no later than today |

#### Design 2: a winter theme with the balloons

The winter clearing, the snow field and the flakes that settle on the bear and
melt get one source, fairy, which corvis-tv lifts through its `lift-lock.json` as
it lifts the bear today. The MCPs plan holds that design. On the bear site, one
theme registry (`woodland`, `winter`) names each theme's plate, cut-outs and
weather. The hosted build opens `winter` with the balloons on, and moonstone's
fairy build stays `woodland`. Winter draws, in order:

1. the winter plate and the back snow;
2. the balloon letters, and the heart when he faces left;
3. the bear with any settled flakes;
4. the heart when he faces front or right, and the front snow.

It draws no summer cut-outs; a snow-dusted set can be added as a later task.

#### Design 3: a quicker, subtler poke (`app/src/bear/plush.ts`)

| Constant at `463a877` | Today | Planned |
|---|---|---|
| `PRESS_SECONDS` | 0.06 | 0.03 |
| `RELEASE_SECONDS` | 0.22 | 0.095 |
| dent radius: falloff `72 * 72`, patch and clip square `144`, 8x8 mesh of `18` px cells | 72 | 36: patch 72, 8x8 mesh of 9 px cells |
| inward pull `dx / length * 15`, `dy / length * 10 + 4` | 15, 10 + 4 | 7.5, 5 + 2 |
| local compression `dx * 0.12` | 0.12 of the offset | unchanged: it scales with the halved radius |
| shadow `rgba(68, 38, 18, pressure * 0.11)`, gradient from `(centre.y - 7, r 4)` to `r 44` | 0.11; 7, 4, 44 | 0.055; 3.5, 2, 22 |
| `scene.ts` plush layer canvas | written as `144 x 144` | derived from the patch size `plush.ts` exports |

The radius becomes one exported constant, and the patch, mesh cell, clip square
and the scene's layer size all derive from it. Today `144` is written in both files.

The bar, measured live by the same harness as the median of 5 pokes: full press
within 40 ms of pointerdown, rest within 120 ms of pointerup, and radius,
displacement and shadow each at most 50% of today's, posted beside today's values.

#### Tasks

Filed unclaimed on 2026-12-19. Goal Room `fairy-bear-site` is goal `f3e11dee`,
with criteria `bear-site-edge-cached`, `bear-site-loads-fast` and `bear-poke-quick`.
Live status is on the board (`task_goal_plan`). Every task ends in a live receipt on
bear.austinwagner.org. Frame rate is measured on the operator's S23 in Chrome over
adb CDP, as a median of at least 55 fps over 60 s idle and over 60 s of pokes and walks.

| Task | Room | Scope | Waits on |
|---|---|---|---|
| F1 `d7e2fea7` Versioned bundles cache at the edge | `fairy-bear-site` | MCPs (`bear-files/nginx.conf`) | none |
| F2 `e94b7bab` Quick, subtle poke | `fairy-bear-site` | fairy `app` | none |
| F3 `3992a403` One priority pipeline, manifests in the bundle, no poster gate | `fairy-bear-site` | fairy `app` | F2 (same files) |
| F4 `c95dab46` Hosted build sends no beacons to an origin without a sink | `fairy-bear-site` | fairy `app` | F3 (same files) |
| W1 `e67fdbf8` Fairy-owned winter clearing and snow, on the bear site with balloons | `corvis-tv` | fairy `app`, `art` | F3 |
| W2 `83e33ef5` Snow settles on the bear and melts | `corvis-tv` | fairy `app`, `art` | W1 |
| W3 `10bbaf6f` corvis-tv lifts the winter scene from fairy and deletes its copies | `corvis-tv` | corvis-tv | W2, `60a6518f` |
| W4 `b65f001d` corvis-tv lifts fairy's cadence, bear box and loader | `corvis-tv` | corvis-tv, fairy `app` | W3, F3 |

### Active birthday balloon work

Goal Room `fairy-companion` also carries the operator's 2026-12-11 request for
exact gold foil HAPPY BIRTHDAY letter models and balloon physics at the bear's
visual quality. The source and implementation contract are in [BALLOONS.md](BALLOONS.md).

- `fab0f120`: thirteen individual reference-traced models, foil seams/materials,
  Cycles comparison renders, and silhouette/topology verification. Exact
  physical scale and hidden geometry remain unmeasured; no 1:1 certification.
- `d4b45c91`: gravity, gas buoyancy, drag, suspension and contact behavior,
  deterministic physics tests and a motion proof. Current implementation is a
  rigid inflated-envelope approximation with idealized attachment points;
  flexible strings and local foil deformation remain unimplemented.
- `86ca47db`: the operator clarified visual matching with adjustable size,
  starting around 60% of the bear's height. Set nominal median letter height
  from `bear_mesh.H`, preserve relative photo proportions, and rebuild models
  and physics. Acceptance: measured default 0.60 and alternate 0.80 ratios,
  geometry/contact/silhouette checks, refreshed motion and both fleet checks.
- `52fefc24`: after reviewing on S23, the operator requested a much smaller
  perimeter seam, fuller inflation and brighter golden-yellow/jonquil foil.
  Acceptance: remove the broad flat weld band, keep the sealed join below
  1 mm at the default size, compare new front and angled renders with the
  source, regenerate full-resolution motion and verify geometry/physics and
  both fleet checks before publishing and refreshing the private phone preview.
  Further S23 review asks for a barely visible reflected rim, fine gathered
  creases and shallow surface irregularity; numerical weld thickness alone
  does not establish visual acceptance.
  The later color correction requires darker gold with both dark and white
  reflection bands. Final rendering moves to Demure's RTX 3090 Ti via OptiX.
- `fb8b3b1f`: the operator liked the revised finish but requested less surface
  deformation and wrinkling. Reduce geometric relief to 65% of the reviewed
  draft while retaining its inflated crown, material and lighting. Regenerate
  native models, sprites and previews on the RTX 3090 Ti, preserve the touch
  manifest, verify geometry/contact and fleet checks, then refresh S23.
- `9974be38`: smooth the raster-derived outer contours and counters, especially
  the P outlines, independently of foil creases. Round each closed boundary and
  extend its planar displacement into the panel without changing inflation.
  Verify evaluated contour turns, unfolded faces and correspondence with the
  original trace; regenerate all assets and deliver before/after evidence.
- `ba713a98`: deliver touch interaction in a private S23 scene. Taps and swipes
  push individual letters, a finger between neighbours separates them, contact
  transfers motion, and damped motion returns them to their original layout.
  Reuse the bear app infrastructure where suitable; verify contact, return and
  real browser pointer handling before delivery. Coordinate final art consumption
  with `52fefc24`; preserve the inflated foil appearance without rubber stretching.
- `9d1bbcff`: add an original plum-purple heart using the approved foil shader,
  inflation and subtle creases, with verified native geometry and a transparent
  sprite appended to the unchanged thirteen-letter layout.
- `b805be71`: place the interactive gold letters and plum heart into the existing
  bear clearing at bear.austinwagner.org, publicly without sign-in per the later
  operator ruling. Serve only compiled runtime assets; keep the Fairy repository
  private and Moonstone unchanged. A standalone balloon page is only a diagnostic preview.
- `7bfa586e` completed: remove the introductory text, rotation hint and Sit button.
  Standing taps choose a greeting, head look, walk or sit; seated taps choose a
  head look, toe movement, stand or stand then walk. Current actions finish
  smoothly, and a subtle bear squish accompanies touch while foil stays rigid.
- `ec9ebb30`: replace whole-bear compression with a local plush dent at the
  touched point; enlarge the gold letters into two straight, left-aligned rows
  farther left. The latest ruling removes the second-row indent. Place the
  three-times-larger plum heart at their right, spanning both rows. Add gentle
  balloon drift and sparse wind-blown leaves, then verify and publish.
- `cd060f25`: add a little geometric crinkle to the plum heart using the existing
  foil pipeline; preserve all gold letter art. One session owns app and art.
- `1d968bd8`: correct the local poke so the plush visibly depresses inward;
  give foil sprites slight rigid rotation with wind and touch, keeping contacts
  aligned with the rotated silhouettes and preserving the accepted layout.
- `43c7f059`: use elapsed time for behavior decisions independently of slow
  breathing playback; add quiet head turns, greetings and occasional short walks
  between seated rests, while preserving responsive posture-aware touches.
- Evidence: `assets/balloons/`, the archived source in `assets/balloon-sources/`,
  Blender integration verification, and green `fairy/art` + `fairy/app` fleet
  checks at the published revision. A visual review against the reference is
  required in addition to numerical silhouette correspondence.
- The hosted birthday build combines the accepted sprites with the existing bear
  clearing. Moonstone keeps its separate deployment; public hosting verification
  is tracked by `b805be71`.

### Active graduation and interactive clearing wave

Following operator ruling `adada82b` (2026-12-11), Goal Room `fairy-companion`
carries a sequential four-task wave delivered by one dedicated implementer in
`fairy` (`wagner-austin/fairy` remains PRIVATE, Moonstone deployment remains
unchanged, and only compiled runtime assets are published to
`bear.austinwagner.org`):

1. **`e1887a65` — Replace birthday banner with HAPPY GRADUATION** (depends on
   `1d968bd8`):
   - *Acceptance*: Public bear scene reads `HAPPY` on row 1 and `GRADUATION` on
     row 2, left-aligned with matched gold foil letters and a slightly smaller
     (~10% smaller), slightly higher (~15 stage px) plum heart; new `G`/`U`/`O`/`N`
     shapes, reused letters (`H`/`A`/`P`/`Y`/`R`/`D`/`T`/`I`), 15 unique letter
     instances plus heart with declared roles/rows (removing hardcoded 5+8 and
     `14_HEART` assumptions), smooth contours, mask colliders, and phone-aspect
     layout pass visual and native verification alongside exact-tip `fairy/art`
     and `fairy/app` fleet checks. Reference/provenance remain private.
2. **`b67ae6de` — Render a short bear grab and balloon-carry poses** (depends on
   `e1887a65`, preserves `1d968bd8`):
   - *Acceptance*: Existing plush bear (`art/blender/bear_poses.py` rig and
     studio; no new bear model) pauses, reaches with one arm to grab the string,
     and carries it while walking with existing foot-planted motion and
     consistent fur/Cycles render quality. Authored grab/carry transitions and
     normalized per-frame projected paw/grip anchors stay aligned across both
     walking directions, turns, stops, and smooth release (with explicit safe
     posture handling avoiding seated clipping); native `verify-bear`, strict
     manifest/provenance, progressive clip loading, and `fairy/art` +
     `fairy/app` checks pass.
3. **`cca4a7ea` — Carry the heart and scatter then restore foil letters**
   (depends on `e1887a65` and `b67ae6de`, extends `1d968bd8`):
   - *Acceptance*: Curved swaying dangling heart string with modest slow
     left-to-right heart drift; walking bear crossing reachable string/grip
     space pauses, grabs on authored contact, and carries the heart (`free ->
     acquiring -> carried -> returning -> free`). Carried-heart collisions
     untether and scatter letters persistently (`home -> scattered`, damped and
     bounded inside stage with no invisible home spring or auto-restore timer).
     Poking the carried heart releases it to float home (with cooldown/rearm);
     tapping an individual scattered letter smoothly restores that letter
     (`returning -> home`), after which ordinary finger-push spring-back
     physics resume. Verified deterministically and in real browser runs at
     1200×540 and 824×384 with measured cold-load delta.
4. **`e7b00271` — Refresh the clearing with layered natural scenery** (depends
   on `e1887a65`, `b67ae6de`, and `cca4a7ea`):
   - *Acceptance*: Cohesive furniture-free layered natural woodland/glade scene
     informed by `/home/corvis/PROJECTS/reels` (read-only reference: painted
     plate plus separate distant/middle/near cutout elements with gentle
     independent sway and unobtrusive motes; no furniture, window/TV motifs, or
     UI text/buttons), keeping open walking ground, clear string/feet, and
     readable graduation balloons. Visually reviewed at phone aspect ratios with
     clean alpha edges and measured cold-load cost; final wave verification
     confirms exact-tip `fairy/art` + `fairy/app` checks, compiled-only public
     deployment at `bear.austinwagner.org`, PRIVATE source repo, and unchanged
     Moonstone deployment.

### Companion roadmap

1. **Finer face-fur grooming**: Refine muzzle and eye-area fur density/length against reference plush photos.
2. **Outfits & sleeping**: Add removable outfits and a night/sleeping clip set.
3. **Cognition adapter**: Wire `docs/cognition-research/architecture.md` (needs, routines, memory,
   persistent world state, offstage catch-up) onto the bear performance adapter.
4. **Hardware & Pi verification**: Measure sustained Raspberry Pi 4 frame pacing on the physical
   1600×720 touchscreen and bring up kiosk startup.
5. **Voice & cloud conversation**: Add optional speech/cloud conversation once microphone hardware
   is selected for moonstone.

## Progress

| Task | Landed |
| --- | --- |
| b8f78f2e | Added a top-right fullscreen chip button (`#fs-toggle`) to `app/static/{bear,index}.html` matching centipede's chip style, SVG icon, and native fullscreen toggle (`app/src/bear/fullscreen.ts`, wired in `page.ts`, verified by real Chromium `tests/browser/fullscreen.test.ts`). |
| 01640626 | Flipped `heartInFront` in `app/src/bear/scene.ts` to `this.director.facing !== Facing.Left` so the heart balloon and braided cotton twine sit in front of the bear when facing the camera or walking right (his near right arm) and behind the bear on top of the letters layer when walking left (his far right arm). |
| e6755ce1 | Shortened the braided cotton twine (`STRING_REST_LENGTH = 236 px`), removed the split paw overlay and dangling lower tail so the string terminates cleanly inside the bear's hand with zero protruding string, calmed string/heart air damping (`DAMP_PERP = 0.984`, `DAMP_PAR = 0.988`, smoothstep `0.22 s` grab-contact ease + critically-damped acquiring guide with zero grab jump), and layered letters behind the bear while drawing the unified heart + twine + neck bow on top of the letters layer: beneath the bear when facing right and on the front-most layer above the bear when facing front or walking left (`app/src/balloons/{string,rope-render,physics,scene}.ts`, `app/src/bear/scene.ts`). |
| 622bc500 | Split rope rendering into `app/src/balloons/rope-render.ts` and upgraded it to proportional `~4.4 px` dual-strand braided natural cotton twine (intertwined sinusoidal oatmeal/cream cotton plies, twisted ply-tuck shadows, fuzzy sunlit lint fibers, knotted/frayed tassel end, and warm fur-tuck paw clasp) plus a clearly visible crimped metallic foil heart-balloon neck and tied cotton twine collar + bow knot legible at 390 px phone portrait and desktop scales. |
| 4f9b47e3 | Made bear tap squish quicker and snappier (`PRESS_SECONDS = 0.06`, `RELEASE_SECONDS = 0.22` vs `0.12`/`0.45`) and lightened the tap dimple shadow (`rgba(68, 38, 18, 0.11)` at `44 px` radius vs dark `rgba(35, 18, 9, 0.28)` at `52 px`) in `app/src/bear/plush.ts`, updating `plush-layout.test.ts` and `bear-art.test.ts`. |
| 7d26e3dc | Fixed the 120 Hz Verlet overdamping bug in `app/src/balloons/string.ts` (`DAMP_PERP 0.86 → 0.9945`, `DAMP_PAR 0.96 → 0.9985`, quadratic fast-whip drag, `GRAVITY = 880`) so the rope preserves real underdamped pendulum oscillations and traveling whip waves, upgraded `nearestNode` to segment-distance hit-testing (`28 px`), added hover/swipe `brush` velocity impulses (`clearing.ts`, `physics.ts`, `string.ts`), and coupled free-rope top-segment pull into heart sway. |
| 988df50f | Moved the heart balloon and its physical rope unconditionally to the top foreground z-layer in `app/src/bear/scene.ts` (above the bear sprite and foreground fern cutouts across free, grab, walk left/right, idle, and release states) while keeping gold `HAPPY GRADUATION` letters behind the bear. |
| 9fd6145b | Made the balloon string a tangible, touch-interactive 3D physical rope object (`app/src/balloons/string.ts`, `physics.ts`, `app/src/bear/entry.ts`): enabled direct pointer/touch grab-and-drag on the free rope (pulling the heart balloon via shared XPBD tether tension) and interior plucking while carried, added acquiring paw guidance during `grabR`/`grabL`, removed artificial lateral curl during carry, added a 3-segment live Verlet dangling tail below the bear's paw grip, and upgraded rendering to a shadowed 3D cylindrical 2-ply twisted cotton rope with cinched neck knot, warm fur-tuck paw clasp, and knotted/frayed tail tip. |
| 2f3075c8 | Upgraded balloon string physics and rendering (`app/src/balloons/physics.ts`, `string.ts`, `scene.ts`, `clearing.ts`, `app/src/bear/scene.ts`): derived visible heart-neck attachment from `heart.letter.colliders` bottom (eliminating the 11 stage px transparent-padding gap), calibrated `STRING_REST_LENGTH = 262 px` so the heart clears the bear's head while walking with the lowered carry arm and the free cord meets his lowered paw, replaced the carried offset spring with XPBD unilateral inextensible tether projection + quadratic/linear aerodynamic drag + inverted-pendulum buoyancy torque and anisotropic-drag unilateral Verlet links, rendered fine sunlit/shaded 2-ply twisted natural cotton cord with micro-fibers and a tiny tied neck knot, and layered the carried cord/heart in front of the bear on front and right facings. |
| 7ba3bd66 | Lowered the bear's balloon-carrying right arm (`CARRY_ARM_R` `-10° → -50°`, `GRAB_REACH_R` `-1° → -38°`), added natural double-frequency walking step bob (`0.11 * sin²(2πt)`), subtle stride swing (`-0.085 * sin(2πt)`), ramped turn/stop motion, and gentle breathing lift in `art/blender/bear_poses.py`, shifted projected grip anchors outward toward the paw tip (`0.88 → 0.98` in `bear_studio.py`), and re-rendered all 108 carry WebP frames at 192-sample OptiX quality while preserving all 254 base frames byte-for-byte with updated `sprites.json` and `provenance.json`. |
| 43529d51 | Fixed bear balloon auto-grab reliability, startup load priority, and hosted asset cache versioning with zero sprite quality loss: started `/balloons` loading in parallel with bear waking under an immediate typed outcome wrapper (`app/src/bear/page.ts`), moved grab/carry clips ahead of sitting/fidgets/look in `LATER` (`app/src/bear/scene.ts`), widened horizontal string reach to 76 px (`app/src/balloons/string.ts`), enabled grab acquisition across turn/walk/stop clips while preserving exact remaining stop travel (`app/src/bear/director.ts`, `entry.ts`), and stamped a content SHA-256 `?v=` token in `build-hosted` (`app/Makefile`, `scene.ts`, `balloons/scene.ts`) while keeping all 362 bear WebPs and 16 balloon PNGs byte-for-byte unchanged. |
| e7b00271 | Refreshed the bear clearing with cohesive, furniture-free layered natural woodland glade scenery (`clearing.webp` 3200×1440 sunlit misty glade + separately keyed RGBA midground `thicket.webp`/`mossrock.webp` and foreground `ferns.webp` with independent slow sway, golden pollen motes, and woodland leaves), regenerated first-paint `poster.webp`, updated prompts/SHA-256 provenance, and reduced waking static art to 3.43 MB (3.93 MB total with `bear.js`), preserving open walking ground, crisp `HAPPY GRADUATION` balloon legibility, and all pickup/carry/scatter/restore interactions. |
| cca4a7ea | Added a 10-segment Verlet soft heart string (`app/src/balloons/string.ts`), modest slow lateral heart drift, bear pickup/attach-on-contact/carry/release (`app/src/bear/director.ts`, `layout.ts`, `entry.ts`), persistent carried-heart letter scattering (`home -> scattered`, damped and bounded without auto-restore timer), heart-tap release with 4 s recapture cooldown, and individual scattered-letter tap-to-restore (`returning -> home`) verified by deterministic and real Chromium tests. |
| b67ae6de | Added 10 coherent balloon grab/carry clips (`grabR`, `grabL`, `carryWalkR`, `carryWalkL`, `carryTurnR`, `carryTurnL`, `carryStopR`, `carryStopL`, `carryIdle`, `carryRelease`; 108 new 2.8M-strand 192-sample OptiX WebP frames, preserving all 254 base frames byte-for-byte for 362 total frames) with rig-projected per-frame `paw_anchors` and `grip_events` metadata, strict Python/TS manifest verification, and lazy tail loading keeping waking bytes unchanged (<4 MB). |
| e1887a65 | Replaced `HAPPY BIRTHDAY` with 15 unique gold foil letter instances (`HAPPY` on row 0, `GRADUATION` on row 1, authoring `G`/`U`/`O`/`N` in the approved Cycles OptiX studio and preserving `H`/`A`/`P`/`Y`/`R`/`D`/`T`/`I` + plum heart) plus declared `role`/`row` manifest layout placing the heart ~10% smaller (`1.24×`) and 15 stage px higher (`y=33`). |
| 54e961e3 | Full clean sweep of legacy fairy prototypes, docs, and old board tasks: removed retired PixiJS puppet, Three.js 3D trial, and 2D storybook code/assets/deps (`pixi.js`, `three`, `pillow`, ~106 MB), moved the 4 bear provenance origin PNGs to `assets/bear-sources/`, promoted `bear.html` to `index.html` (keeping `bear.html` alias), trimmed `art/` to the bear verifier, updated `README.md`, `docs/PLAN.md`, and `docs/REPOSITORY.md` (retaining `docs/cognition-research/`), and cancelled all 6 obsolete Nov/Dec board tasks (`e5a11fa8`, `147bdb9e`, `b0440db3`, `e9a10e94`, `a47622ac`, `221708d4`). |
| 83a3ed68 | Replaced in-place marching turns with a real 2-step foot-pinned curved walking turn (`turnR`/`turnL` 12 frames `0°→±90°` + `stopR`/`stopL` 12 frames `±90°→0°`, 254 sprites across 17 clips) with counter-rotated planted hip headings, rig-measured `turn_advance`/`stop_advance` tables, and `1.4×` walk cadence playback (`~0.71 s` per 90° turn). |
| c4884cd3 | Calmed torso roll and enlarged 16-frame 4-step turns with `0.8×` cadence (superseded by `83a3ed68` curved walking turns). |
| ad9e1206 | Implemented 12-frame 4-step alternating `turnR`/`turnL` with zero forward pitch (superseded by `83a3ed68`). |
| a841e5a3 | Simplified turns to a single outer-leg pivot step (superseded by `83a3ed68`). |
| bba5885b | Switched turns to zero-forward-pitch outer-circumference pivots (superseded by `83a3ed68`). |
| efbf4710 | Replaced single looped seated idle with six independent seated behaviors (`sitIdle` calm still torso-only breathing at `0.25×`, `sitLookL`, `sitLookR`, `sitFeet`, bored-kid alternating knee-patting `sitPat`, and `sitWave`) scheduled randomly without back-to-back repeats plus seated wave on single-tap. |
| a4d6675c | Fixed standing `idle` breathing to torso-only (`inherit_scale="NONE"` on head/arms) at `0.25×` (`3 fps`) and tuned walking to `1.4×` cadence (`16.8 fps`) with a `12.0°` stride and subtle weight-shift lean. |
| a5afb136 | Added per-clip cadence multiplier `frameStepMs` in `app/src/bear/entry.ts`. |
| bb908d4a | Tightened `WALK_SWING` to `9.5°` (later tuned to `12.0°` with weight shift in `a4d6675c`). |
| 96e606e2 | Reduced `WALK_SWING` from `20.0°` to `13.5°` for compact plush steps. |
| 629c11fa | Removed idle waddle, fixed inverted walk hip yaw/roll signs, and added `clamp_above_floor` to `standUp`. |
| 178d8435 | Added hip-shifted walk, plop-back `sitDown`, and counterbalance `standUp` clip. |
| 147d8ebb | Added ground sitting (`sitDown`/`sitIdle`), two-way curious `look`, and `Sit`/`Stand` button + double-tap. |
| 0d45777d | Landed the modular Blender Cycles bear studio (`art/blender/bear_{mesh,groom,poses,studio}.py`) and `fairy_art verify-bear`. |
| 29532821 | Landed bear page telemetry beacons (`report.ts`, `page.ts`) and moonstone's declarative NixOS `/api/client-log` sink. |
| 6eca1bae | Added first-paint `poster.webp` and staged progressive loading waking under 4 MB. |
| a1c438f4 | Built the initial bear-in-the-clearing page (`app/src/bear/`) with 2.5D layered woodland scenery. |
| 88c71d62 | Wrote `docs/cognition-research/architecture.md` from predecessor deep reads (`39e57c0a`, `583f4619`, `14577c5a`) and inventory (`4c2b83db`). |

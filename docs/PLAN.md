# Plan

## Current direction

The companion is a **Blender Cycles stop-motion stuffed bear** in a **2.5D layered woodland
clearing**, running as a zero-framework TypeScript Canvas 2D app on `moonstone` (Raspberry Pi 4
Model B 8 GB, NixOS aarch64, Waveshare 10.4HP-CAPQLED 1600×720 20:9 touchscreen), served at
`https://moonstone.tailc6ff2a.ts.net/` (`index.html` and `/bear.html`).

- **Studio & sprites (`art/blender/`, `app/static/bear/`)**: Scripted 0.46 m plush bear rigged
  and groomed with 2.8 million fur strands, rendered in Blender 5.0.1 Cycles OptiX (36 mm / 85 mm
  lens, 192 samples, shadow-catcher floor, WebP q90) into **254 sprites across 17 clips**
  (`idle`, `look`, `wave`, `turnR`, `turnL`, `stopR`, `stopL`, `walkR`, `walkL`, `sitDown`,
  `standUp`, `sitIdle`, `sitLookL`, `sitLookR`, `sitFeet`, `sitPat`, `sitWave`), verified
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

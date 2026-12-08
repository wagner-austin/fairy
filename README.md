# fairy

A personal AI companion inspired by Pixel Chix that lives on a Raspberry Pi 4
(`moonstone`, a Corvis fleet node) behind a Waveshare 10.4HP-CAPQLED touchscreen
(1600×720, 20:9, landscape, capacitive touch over USB).

Live on the tailnet at `https://moonstone.tailc6ff2a.ts.net/` (and `/bear.html`).

## What ships today

- **Character & studio (`art/blender/`)**: A 0.46 m almond-brown plush stuffed bear modeled,
  rigged, groomed with 2.8 million fur strands, and rendered in Blender 5.0.1 Cycles (OptiX,
  36 mm / 85 mm camera, 192 samples, shadow-catcher floor) across **254 RGBA WebP sprites**
  in **17 stop-motion clips**:
  - Standing: `idle` (16, slow torso-only breathing at `0.25×` = `3 fps`), `look` (20), `wave` (24).
  - Locomotion (all at `1.4×` = `16.8 fps` with rig-measured zero-slide ground travel):
    2-step foot-pinned curved walking turns `turnR`/`turnL` (12 each, `0° → ±90°`),
    `walkR`/`walkL` (12 each), and forward curved stop turns `stopR`/`stopL` (12 each, `±90° → 0°`).
  - Seated life: `sitDown` (10), `standUp` (12), `sitIdle` (12, calm torso-only breathing at `0.25×`),
    and five independent randomized seated fidgets (`sitLookL` 16, `sitLookR` 16, `sitFeet` 16,
    bored-kid alternating knee-patting `sitPat` 20, `sitWave` 20).
- **App (`app/src/bear/`)**: Zero-framework TypeScript and HTML5 Canvas 2D laid out at 1600×720
  and scaled to fit the display, compositing the bear inside a 2.5D layered painted woodland
  clearing (`clearing`, background `mushroom` and `rock`, foreground `grasses`) with drifting dust
  motes and swaying scenery.
  - **Interactions**: Tap the bear to wave (standing or seated); tap the ground to curve into a
    walk and curve back to face you under the tap; double-tap the bear or press the `Sit`/`Stand`
    button to sit on the clearing floor; left alone he breathes slowly, looks around, sits down
    after 16 s, and varies seated fidgets without back-to-back repeats.
  - **Progressive loading & telemetry**: Displays a first-paint poster (`poster.webp`), wakes in
    under 4 MB once scenery + `idle` arrive, streams remaining clips in priority order while
    holding early taps, and reports load/error beacons via `sendBeacon` to moonstone's
    `/api/client-log` sink (`/var/log/fairy/client.log`).
- **Verification (`art/` and `app/`)**:
  - `art/`: `python -m fairy_art verify-bear --studio blender ../app/static/bear` verifies all
    four Blender studio modules, `sprites.json`, `provenance.json`, and all 254 sprite SHA-256
    digests at 100% test/branch coverage and 0 surviving mutants.
  - `app/`: Strict TypeScript, ESLint, Vitest node + headless Chromium browser suites at 100%
    statements/branches/functions/lines (including ground-band, provenance, and staged-load checks),
    plus `tests/delivery/bear.ts` verifying the built `dist/` bundle.
- **Planned mind (`docs/cognition-research/`)**: `docs/cognition-research/architecture.md` holds
  the researched life-mode HFSM + utility arbitration + append-only event log architecture
  planned beneath the bear performance adapter.

## Repository layout

- `app/` — Zero-framework TypeScript Canvas 2D companion app, tests, and shipped `static/bear/` assets.
- `art/` — Blender Cycles bear studio (`art/blender/`) and `fairy_art` manifest/provenance verifier.
- `assets/bear-sources/` — Archived source paintings referenced by `app/static/bear/provenance.json`.
- `docs/` — [Plan](docs/PLAN.md), [repository state](docs/REPOSITORY.md), and [cognition research](docs/cognition-research/architecture.md).

Work is tracked in board room `fairy` (canonical checkout `/home/corvis/PROJECTS/fairy` on `main`).

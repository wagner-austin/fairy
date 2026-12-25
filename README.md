# fairy

A personal AI companion inspired by Pixel Chix that lives on a Raspberry Pi 4
(`moonstone`, a Corvis fleet node) behind a Waveshare 10.4HP-CAPQLED touchscreen
(1600×720, 20:9, landscape, capacitive touch over USB).

Live on the tailnet at `https://moonstone.tailc6ff2a.ts.net/` (and `/bear.html`).

## What ships today

- **Bear studio (`art/blender/bear_*.py`, `balloon_*.py`)**: A 0.46 m almond-brown plush stuffed
  bear modeled, rigged, groomed with 2.8 million fur strands, and rendered in Blender 5.0.1 Cycles
  (OptiX, 36 mm / 85 mm camera, 192 samples, shadow-catcher floor) across **362 RGBA WebP sprites**
  in **27 stop-motion clips** (254 base frames across 17 clips plus 108 grab/carry frames across
  10 clips), alongside the interactive Cycles foil balloons and woodland/winter clearing plates.
- **Emma / Parker cat & living room studio (`art/blender/cat_*.py`)**: A seal-point cat (Parker)
  groomed with 2.6 million strands on fixed follicles (`cat_roots.py`), posed by immutable `Pose`
  values (`cat_pose.py`), and staged in a furnished living room (`cat_room.py`) with pinned public
  room sources (`assets/room-sources/sources.sha256`), a build-only verification baseline
  (`assets/cat-sources/build-record.json`), and resumable clip rendering (`cat_clips.py`). Two
  derived private inputs (`sculpt.npz`, `tones.npz`) stay off git with pinned SHA-256 hashes; see
  [docs/ART-PLAYBOOK.md](docs/ART-PLAYBOOK.md) and [docs/PARKER-MOTION.md](docs/PARKER-MOTION.md).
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
  - `art/`: `make -C art check` runs guards, ruff, mypy, pytest at 100% statement/branch coverage,
    mutation checks, and `verify-bear`, `verify-winter`, `verify-balloons`, and `verify-cat`
    (checking cat studio modules, `assets/room-sources/sources.sha256`, and
    `assets/cat-sources/build-record.json`).
  - `app/`: Strict TypeScript, ESLint, Vitest node + headless Chromium browser suites at 100%
    statements/branches/functions/lines (including ground-band, provenance, and staged-load checks),
    plus `tests/delivery/bear.ts` verifying the built `dist/` bundle.
- **Planned mind (`docs/cognition-research/`)**: `docs/cognition-research/architecture.md` holds
  the researched life-mode HFSM + utility arbitration + append-only event log architecture
  planned beneath the bear performance adapter.

## Repository layout

- `app/` — Zero-framework TypeScript Canvas 2D companion app, tests, and shipped `static/{bear,winter}/` assets.
- `art/` — Blender 5.0.1 Cycles studios (`art/blender/` for Bear, balloons, and Emma's cat/living room) and the `fairy_art` manifest, provenance, and source verifier.
- `assets/bear-sources/` — Archived source paintings referenced by `app/static/bear/provenance.json`.
- `assets/balloons/` and `assets/balloon-sources/` — Foil balloon sprites, manifests, and offline HDRI/reference metadata.
- `assets/cat-sources/` — Documentation and committed build-only verification record (`build-record.json`) for Parker; private derived inputs stay off git.
- `assets/room-sources/` — Pinned public textures, plant meshes, prints, solved cloth, and `sources.sha256` for Emma's living room.
- `docs/` — [Plan](docs/PLAN.md), [art playbook](docs/ART-PLAYBOOK.md), [Parker motion plan](docs/PARKER-MOTION.md), [repository state](docs/REPOSITORY.md), and [cognition research](docs/cognition-research/architecture.md).

Work is tracked in board room `fairy` (canonical checkout `/home/corvis/PROJECTS/fairy` on `main`).

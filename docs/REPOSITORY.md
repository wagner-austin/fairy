# One Fairy repository

The canonical development checkout is `/home/corvis/PROJECTS/fairy` on `ziggurat`.
Its remote is `https://github.com/wagner-austin/fairy.git` and its only branch is `main`.
Any detached worktree used during an active change is removed once its commits are pushed to `main`.

## Layout

- `app/` — Zero-framework TypeScript Canvas 2D companion app, tests, and `static/{bear,winter}/` assets (deployed to `moonstone:fairy-app/` and hosted bear origin).
- `art/` — Blender 5.0.1 Cycles studios (`art/blender/` for Bear, balloons, and Emma's cat and living room) and the `fairy_art` verifier (`verify-bear`, `verify-winter`, `verify-balloons`, `verify-cat`).
- `assets/bear-sources/` — Archived source paintings referenced by `app/static/bear/provenance.json`.
- `assets/balloons/` and `assets/balloon-sources/` — Foil balloon sprites, manifests, and offline environment metadata.
- `assets/cat-sources/` — Private-input specification (`README.md`) and committed build-only verification baseline (`build-record.json`) for Parker.
- `assets/room-sources/` — Pinned public living-room textures, models, prints, solved cloth, and `sources.sha256`.
- `docs/` — Current plan (`PLAN.md`), art playbook (`ART-PLAYBOOK.md`), Parker motion plan (`PARKER-MOTION.md`), repository record (`REPOSITORY.md`), and retained cognition architecture research (`cognition-research/`).

## Verify clean state

```text
git for-each-ref --format='%(refname:short) %(objectname)' refs/heads
git ls-remote --heads origin
git worktree list --porcelain
git status --porcelain=v1 --untracked-files=all
git rev-list --left-right --count main...origin/main
```

A clean repository has one local branch (`main`), one origin branch (`main`), one checkout
(`/home/corvis/PROJECTS/fairy`), empty status, and `0 0` divergence.

# One Fairy repository

The canonical development checkout is `/home/corvis/PROJECTS/fairy` on `ziggurat`.
Its remote is `https://github.com/wagner-austin/fairy.git` and its only branch is `main`.
Any detached worktree used during an active change is removed once its commits are pushed to `main`.

## Layout

- `app/` — Zero-framework TypeScript Canvas 2D bear companion app, tests, and `static/bear/` assets (deployed to `moonstone:fairy-app/`).
- `art/` — Blender Cycles bear studio (`art/blender/`) and `fairy_art` manifest/provenance verification package.
- `assets/bear-sources/` — Archived source paintings referenced by `app/static/bear/provenance.json`.
- `docs/` — Current plan (`PLAN.md`), repository record (`REPOSITORY.md`), and retained cognition architecture research (`cognition-research/`).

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

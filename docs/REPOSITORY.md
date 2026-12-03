# One Fairy repository

The canonical development checkout is `/home/corvis/PROJECTS/fairy` on ziggurat.
Its remote is `https://github.com/wagner-austin/fairy.git` and its only branch is `main`.
The operator requested this consolidation on 2026-12-03, explicitly including both
branches and worktrees. Use this checkout directly; do not create alternate Fairy
development checkouts, feature branches or linked worktrees.

This is a repository cleanup, not a claim that every animation experiment is finished.
`PLAN.md` and `ART_BIBLE.md` specify the stop-motion character and layered 2D scenery.
Historical source, assets, manifests and research are retained on `main`.

## Ref cleanup evidence, 2026-12-03

Before documentation edits, the clean checkout and origin/main both pointed to
`c69da018b992e5647b7c33ad817e4189beaac611`. The earlier branch read found the refs below.
Every listed tip was an ancestor of that main commit; each comparison had zero commits
unique to the branch. Removing these refs therefore did not discard their committed work.

| Ref absent after cleanup | Tip retained in main history |
| --- | --- |
| local codex-fairy-art-1123 | 10d8d036dbaccee97fbdff289b15eb954b0329dc |
| local opus-anim-research-1127 | 540e5bb008a27ada49694d1a36b266bb69e1ec12 |
| local opus-cognition-1127 | df97ed78bc424968f080d4e6058b39a199fbe0d8 |
| local opus-handoff-88c71d62-0053-1128 | f4b7301968beed0f53d837cf63299822c07f05cf |
| local opus-handoff-9ab5aa38 | 0cd3e8f7df405d8f711857ad4938a39ec851d6b2 |
| local opus-handoff-9ab5aa38-r2 | de803a0852ce0e948b3e8780462a404cedf18616 |
| local opus-routec-1127 | 68daf8eb0e3cbefb8b0c5ec00f328789d580a229 |
| origin codex-fairy-art-1123 | 9019642f5687295f7967a4f8ce13fa59dd3d5563 |

The fresh cleanup read found these refs already absent. It fetched and pruned origin,
then independently confirmed the following state before the documentation commits:

```text
$ git for-each-ref --format='%(refname:short) %(objectname)' refs/heads
main c69da018b992e5647b7c33ad817e4189beaac611
$ git ls-remote --heads origin
c69da018b992e5647b7c33ad817e4189beaac611 refs/heads/main
$ git worktree list --porcelain
worktree /home/corvis/PROJECTS/fairy
HEAD c69da018b992e5647b7c33ad817e4189beaac611
branch refs/heads/main
$ git status --porcelain=v1 --untracked-files=all
(empty)
```

There were no linked worktrees to remove. The PROJECTS directory scan found no other
Fairy development clone. The MCPs checkout used to publish the separate backlog report
belongs to MCPs, not Fairy. Served application files and disposable fleet build copies
are not alternate development branches and are not deleted by this cleanup.

## Verify after publishing

Run the three ref/worktree reads above, plus `git status --porcelain=v1 --untracked-files=all`
and `git rev-list --left-right --count main...origin/main`. A clean result has exactly one
local branch, one origin branch, one checkout, no status entries and `0 0` divergence.
The cleanup task `8dfc4644` records the actual publishing revision and final reads;
the historical SHA in this document is deliberately the pre-edit baseline.

# Letter-only foil polish

Task `667d4544` follows the operator's live review of the first foil release.
The heart was approved and frozen. The letters needed calmer folds, less rim
glare and clearer silhouettes against the snowy background.

Two single-frame, 16-sample M previews were reviewed through the liaison:
[smooth candidate](foil-preview/letter-polish-smooth.png) and
[approved middle candidate](foil-preview/letter-polish-mid.png). The smooth
candidate used relief 0.10 and roughness 0.30/0.38. The operator asked for an
option in between, then approved the middle settings in DM 19043. Preview GO
was recorded in post `7c5198dc` at 2026-12-21T03:10:14Z before the full run.

| Parameter | First release | Approved polish |
| --- | --- | --- |
| Surface relief | 0.65 | 0.28 |
| Body roughness | 0.18 | 0.23 |
| Weld roughness | 0.22 | 0.29 |
| Silver RGB | 0.78, 0.785, 0.795 | 0.62, 0.63, 0.65 |

The same inflation, silhouette, crop, camera, lighting and environment remain.
The source research and reflection diagnosis remain in
[FOIL-DIAGNOSIS.md](FOIL-DIAGNOSIS.md).

## Production path and preservation

`balloon_banner.py --letters-only` validates the retained heart before changing
the scene. It requires its existing mesh, GLB and alpha-valid PNG, builds and
renders the canonical letters, copies repeated letter bytes, and reuses the
approved heart mesh in diagnostic scene assembly. It neither renders the
individual heart sprite nor writes its PNG or GLB. Preview and letter-only
modes are mutually exclusive.

`sprite_definition` is the single crop/collider owner shared by rendering and
retention. Existing full-build and birthday callers retain surface relief
0.65 by default. Only banner letters explicitly request 0.28. Resetting the
orthographic sprite camera allows the preserved 1800-pixel diagnostic scene
to use the established 1200-pixel crop coordinates.

The full 128-sample run produced the 14 letter sprites. Its log reported
`RETAINED WITHOUT RENDER: 15_HEART`. Banner and heart verifiers both passed,
including topology, shader, contour, alpha and contact checks. Heart PNG and
GLB match the committed approved hashes; all 362 bear hashes match. The
manifest, layout and collider bytes did not change.

The art package passed `make -C art check-fleet` at fairy
`b06b44dc7702c787e1b02485f01084ac55e1752b`: fleet job
`59d3f150-a725-406f-8c15-731e3017652a` on diphtheria reported 101 tests,
zero failures and 100% coverage in eight seconds, ending
2026-12-21T03:13:22Z. The local waiting shell exited 143; the authoritative
dispatch result was passed. Independent source GO is liaison DM 19050 for
fairy `739df87..b06b44d`, stable patch ID
`6816fc8a658536cf58ff412ad3687c81e6b7a14b`.

Reproducible commands, from repository root with Blender 5.0.1 and the pinned
physics packages on `FOIL_PHYSICS_LIBS`:

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
cp -a assets/balloons /tmp/letter-polish
blender -b assets/balloons/merry-christmas.blend -t 8 --python-exit-code 1 --python art/blender/balloon_banner.py -- --out /tmp/letter-polish --letters-only --samples 128
blender -b /tmp/letter-polish/merry-christmas.blend -t 8 --python-exit-code 1 --python art/blender/balloon_banner_verify.py -- --out /tmp/letter-polish
blender -b /tmp/letter-polish/merry-christmas.blend -t 8 --python-exit-code 1 --python art/blender/balloon_heart_verify.py -- --out /tmp/letter-polish --physics-libs "$FOIL_PHYSICS_LIBS"
sha256sum -c docs/foil-preview/heart-approved.sha256
sha256sum -c docs/foil-preview/bear-before.sha256
git diff 739df87 -- app/static/bear assets/balloons/sprites/15_HEART.png assets/balloons/banner/15_HEART.glb assets/balloons/sprites.json
```

Negative entrypoint checks, each required to exit nonzero before output is
created, passed for a missing retained mesh, a missing retained GLB and
mutually exclusive flags:

```bash
blender -b assets/balloons/happy-birthday.blend --python-exit-code 1 --python art/blender/balloon_banner.py -- --out /tmp/invalid-letter-only --letters-only
blender -b assets/balloons/merry-christmas.blend --python-exit-code 1 --python art/blender/balloon_banner.py -- --out /tmp/invalid-letter-only --letters-only
blender -b --python-exit-code 1 --python art/blender/balloon_banner.py -- --out /tmp/invalid-letter-only --letters-only --preview 01_M
```

They reported `LETTER_ONLY_HEART_MISSING`, `LETTER_ONLY_GLB_MISSING`, and
`letters-only and preview are separate modes`. Full birthday and heart sprite
rerenders were intentionally outside this task; compatibility claims for
those defaults are limited to unchanged arguments and shared boundary checks.

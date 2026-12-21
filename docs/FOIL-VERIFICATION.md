# Foil verification

Task `a2f9c488`; Blender 5.0.1 on demure, RTX 3090 Ti, Cycles OptiX.
The selected 16-sample previews preceded the full 128-sample render. The
operator's final small darkening adjustment is exposure -0.45 instead of
-0.30. The final heat seal is flat on both panels, including shared corners.

Run from the repository root, with Blender on PATH and `FOIL_PHYSICS_LIBS`
pointing to the installed pinned `art/blender/requirements-balloon.txt` package:

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
blender -b assets/balloons/merry-christmas.blend -t 8 --python-exit-code 1 --python art/blender/balloon_banner_verify.py -- --out assets/balloons
blender -b assets/balloons/merry-christmas.blend -t 8 --python-exit-code 1 --python art/blender/balloon_heart_verify.py -- --out assets/balloons --physics-libs "$FOIL_PHYSICS_LIBS"
sha256sum -c docs/foil-preview/bear-before.sha256
cmp docs/foil-preview/bear-before.sha256 docs/foil-preview/bear-after.sha256
git diff 4e27c0d -- app/static/bear assets/balloons/sprites.json
```

Observed: BANNER VERIFY PASSED and HEART VERIFY PASSED; all 362 bear files
match; hash-list comparison and bear/balloon-manifest diffs are empty.
The alpha silhouettes, dimensions, collider proxies and layout are preserved.
The generated verification JSON records the actual geometry and pixel values.

Negative appearance checks use the retained before images. Both commands must
exit nonzero with the named assertion, not an import or syntax error:

```bash
blender -b --python-exit-code 1 --python-expr 'import sys; from pathlib import Path; sys.path.insert(0,"art/blender"); from balloon_banner_verify import load_rgba, _verify_letter_gleam; _verify_letter_gleam("01_M",load_rgba(Path("docs/foil-preview/letter-before.png")))'
blender -b --python-exit-code 1 --python-expr 'import sys; from pathlib import Path; sys.path.insert(0,"art/blender"); from balloon_banner_verify import load_rgba; from balloon_heart_verify import verify_foil_finish; verify_foil_finish(load_rgba(Path("docs/foil-preview/heart-before.png")))'
```

Observed: old M rejected for broad white chrome reflection; old heart rejected
for a flat crown. The letter's global contrast was already higher than the new
outdoor render, so increasing a contrast floor would not reject its plastic
appearance. The new gate instead bounds broad highlight clipping, while the
heart requires measurable central reflection variation. These pixel checks
supplement the independent visual judgment; they do not prove photorealism.

Broken topology invariants are tested only in memory, without saving the blend:

```bash
blender -b assets/balloons/merry-christmas.blend --python-exit-code 1 --python-expr 'import sys,bpy; from pathlib import Path; sys.path.insert(0,"art/blender"); from balloon_banner import BANNER_SLOTS,slot_shape; from balloon_contour_verify import verify_contours; obj=bpy.data.objects["01_M"]; face=next(f for f in obj.data.polygons if min(obj.data.vertices[i].co.y for i in f.vertices)<0<max(obj.data.vertices[i].co.y for i in f.vertices)); face.material_index=0; verify_contours(Path("/tmp"),tuple(slot_shape(s)[0] for s in BANNER_SLOTS if s.role=="letter"))'
blender -b assets/balloons/merry-christmas.blend --python-exit-code 1 --python-expr 'import sys,bpy; from pathlib import Path; sys.path.insert(0,"art/blender"); from balloon_banner import BANNER_SLOTS,slot_shape; from balloon_contour_verify import verify_contours; bpy.data.objects["01_M"].data.vertices[0].co.y=0; verify_contours(Path("/tmp"),tuple(slot_shape(s)[0] for s in BANNER_SLOTS if s.role=="letter"))'
blender -b --python-exit-code 1 --python art/blender/balloon_banner.py -- --out /tmp/foil-invalid --preview INVALID
```

Observed: `Unwelded side wall`, `Panel vertex lies on the weld midplane`, and
argparse invalid-choice refusal respectively. The original scene stays intact.

Fleet checks passed using `make -C art check-fleet TASK=a2f9c488` and
`make -C app check-fleet TASK=a2f9c488`:

- Art job `f3a0aea4-61ef-462d-971d-a0fc46759cfd`, fairy
  `faab2894f657b6356a65c70a3841dfaa931011a8`, diphtheria: 101 tests,
  100% coverage, 9 seconds.
- App job `4aa0a441-fcec-41ff-a04c-0083bb6827fb`, fairy
  `baf12d777cf242f6057f79a04ef9011ded8acfab`, demure: 146 tests,
  100% statements and branches, 172 seconds. The subsequent art commit
  only consolidated the weld verifier; app source and assets stayed identical.

The consolidated weld check also passed against the retained birthday scene.
It accepts its side-only seal and the new banner's seal faces, while rejecting
a 2 mm thick seal. The original birthday scene was not re-rendered.

The final art range `4e27c0d..faab289` (repo fairy), stable patch ID
`82be56be1f513d0216e5bd82741c3fa92cbfb367`, received independent SOURCE GO
from the liaison in board DM 19004. Live publication measurements follow in
the delivery receipt.

# Gold foil birthday letters

These models target **visual correspondence with adjustable bear-relative size**.
The operator clarified that a letter should start around 60% of the bear's height;
matching the photographed product's real physical size is not required. The
operator's reference is the 1200 × 1200 gold HAPPY BIRTHDAY photograph retrieved
read-only from S23 Downloads on 2026-12-11 UTC. The original AVIF and a full-size
PNG decode are archived in `assets/balloon-sources/`; `source.json` records the
original path, digest, and lighting asset attribution.

The deliverable is thirteen separate letter envelopes in
`assets/balloons/happy-birthday.blend`, individual `01_H.glb` through `13_Y.glb`
files, front and three-quarter Cycles renders, and a six-second motion preview.
The native Blender file includes the lighting and baked motion; GLB files carry
the individual geometry and metallic material. Procedural micro-bump and the
studio environment belong to the Blender scene, not to the GLB material.

## Reference fidelity

Each occurrence is traced independently: the two Hs, As, Ps and Ys retain their
photographed differences. No font is used. The silhouette, counters, small outer
tabs and two-row positions come from the reference. Each envelope has separate
front and back panels joined at a thin welded edge. The broad flat perimeter
flange and contrasting front-face weld band were removed after operator review.
The seal now occupies only the side faces joining the two panels, below 1 mm
at the default size. Outline smoothing leaves depth unchanged so it does not
spread the join into a thick rim. The wider band visible in the earlier preview
was partly reflection from the curved panel edge, rather than physical seal
width. Fine gathered folds now interrupt that uniform reflection, fading toward
the taut panel centre. Shallow surface unevenness adds small variations to the
highlights without visible dents or elastic stretching.

After the operator liked the revised finish but found the wrinkles slightly
too strong, geometric surface relief was reduced to 65% of that reviewed draft.
One `SURFACE_RELIEF` multiplier scales gathered folds, broad unevenness and
photo-guided crease relief together; the inflation crown and material stay fixed.

The later contour correction treats raster staircase artifacts separately from
foil creases. Each closed outer boundary and counter receives 10 iterations of
one-dimensional smoothing, with up to six additional passes for tighter local
corners. Displacement is extended harmonically into nearby
panel vertices. Only planar coordinates change; inflation and crease depths are
preserved. The former all-vertex Smooth modifier is removed because it pulled
rounded boundaries toward the interior pixel grid again. The original source
trace and contact rectangles remain unchanged for independent correspondence
checks and a stable touch-scene manifest.

Inflation is inferred with a Poisson membrane profile. The crown multiplier is
2.10 rather than the original 1.50, giving a fuller envelope without changing
the photo-traced frontal shapes. Direct reads of the exported GLB vertex buffers
measure median depth increasing from 0.06144 to 0.08842 scene metres, while median
height remains 0.27600 metres. Fine crease relief is guided by high-frequency
reference shading; it is an artistic inference, not measured surface depth.

The revised finish targets warm golden-yellow/jonquil reflective foil, with a
low-roughness metallic surface, a subtle clear film coat, warm amber reflection
cards and a narrow frontal softbox. Khronos PBR Neutral tone mapping preserves
the saturated yellow while rolling off bright highlights. A neutral-gray sweep
keeps the contact shadows visible. This is a visual approximation to the photo,
not a measured material or recovered lighting setup.

The latest lighting reduces uniform ambient fill and widens dark reflection
cards, preserving dark bands alongside crisp white highlights. This follows
the operator's correction that the preceding bright-yellow draft lacked contrast.
Gentler softboxes retain the highlight ribbons. A warm
camera-hidden reflection card replaces the pale backdrop in glossy rays, keeping
the curved perimeter amber rather than creating a uniform pale halo. This is
explicit studio art direction; no dark outline is painted into the letter.

The [Mylar shading research](https://github.com/wagner-austin/wiki/blob/d269e10f345f65b3b2cb71f1c97c3ef12f9c347b/tech/pages/blender-50-foil-reflection-contrast.md)
archives Blender 5.0 documentation for the Principled shader, material surface
response and world lighting. The practical inference is that dark reflected
surroundings must accompany bright sources; changing yellow pigment or roughness
alone cannot recreate the photographed contrast. Reddit search leads could not
be read through the available access route and are not treated as evidence.

`balloon_sprites.py` renders each letter independently with a transparent
background at twice the 1200-square photo-stage density. `sprites.json` records
the padded top-left position, logical dimensions and local contact rectangles;
`sprites/` holds the RGBA PNGs. The native Bullet model and manifest share one
eight-pixel row-strip proxy writer. Each delivered PNG is checked for its exact
pixel dimensions, transparent outer padding and alpha/source-trace IoU above
0.985. `sprites-verification.json` records all thirteen measured values. This
supplies the bear-style Canvas presentation without flattening the whole banner
into one untouchable picture.

The source-trace versus rendered-silhouette intersection over union measured
**0.989696** in the rounded-contour 0.60-ratio verification pass. The test threshold is
0.985. This measures preservation of the automated trace through meshing and
rendering, **not agreement with an independently hand-annotated silhouette**.
It also says nothing about matching every crease, material property or reflection.
The original photo's lighting and hidden surfaces are not recoverable exactly.

The evaluated contour check measures all 21 closed boundaries, including holes.
Its maximum consecutive-segment turn falls from 88.117 degrees in the preceding
assets to 43.142 degrees; the largest turns are the small photographed attachment
features. The two P outer boundaries measure 22.333 and 21.821 degrees, and their
holes measure 20.123 and 19.985 degrees. `contour-report.json` records every loop;
`contour-comparison.png` shows the same enlarged P crop before (left) and after
(right). Every exported sprite still exceeds the original 0.985 alpha-overlap
threshold, and the contact manifest is unchanged.

The default nominal letter height is **0.60 × `bear_mesh.H` = 0.276 scene metres**.
The nominal height is the median of the thirteen smoothed local vertical extents,
before animated rotation. One uniform scale preserves all photographed aspect
ratios, individual size differences and relative positions. The bear height comes
directly from the existing bear mesh module; it is not a second height constant.

Set `--letter-height-ratio 0.80`, for example, for a nominal height of 80% of the
bear. The ratio must be positive and finite. Rebuilding recomputes geometry,
collision proxies, panel mass, gas volume and motion at that size; it also scales
studio distances, light sizes and powers to preserve the photographic lighting.
The derived metres-per-pixel and measured nominal height are saved in
`geometry-report.json`, and the ratio is stored on the scene and each letter.

This is a scene-size choice, not a measurement of the photographed product.
`scale_calibrated=false` and `depth_measured=false` retain that distinction.
Hidden geometry remains inferred. Visual acceptance against the bear's quality
remains a review criterion, not something an IoU proves.

## Motion model

`balloon_physics.py` uses Bullet 3.2.7 in DIRECT mode at 240 Hz, baking 72 frames
at 12 fps, with two internal collision substeps per force update. Production
and the deliberate contact test share the same solver setup. Each envelope
keeps a rigid inflated shape, appropriate for a gentle
banner-sway approximation without elastic letter stretching. It does **not**
simulate local squeezing, panel flex, plastic crease formation, gas leakage or
foil crumpling.

Mass comes from the mesh's enclosed volume, gas density, and the two panels'
projected area. Assumed film properties are 20 µm thickness and 1390 kg/m³
density. Air density is 1.204 kg/m³; gas defaults to air, rather than assigning
helium lift to a photographed suspended banner. Each body gets gravity,
Archimedean buoyancy, quadratic aerodynamic drag and angular drag. Two suspension
constraints preserve the banner attachment orientation while allowing out-of-plane
sway. These are idealized hanging points with a 3 cm rigid offset, not flexible
string simulation. The hanging string itself is not modeled.

Compound row-strip collision proxies preserve letter counters and concavities.
They sample the silhouette in 8-pixel rows, so contacts approximate the detailed
surface. The production breeze run had no contact; a separate opposing H/P
collision test deliberately makes contact and checks <2 mm penetration and no
tunneling. Repeating that test must reproduce all sampled positions exactly on
the same runtime. It is not a claim of cross-platform bitwise determinism.

`physics-report.json` records the measured motion bounds at the selected size.
These are model outputs, not measurements of real balloons.

## Rebuild and verify

Use Blender 5.0.1 with its bundled numpy. Install the pinned Linux CPython 3.11
Bullet wheel into an isolated directory using
`art/blender/requirements-balloon.txt` and `pip --require-hashes --target`.
Pass that directory explicitly; do not change Blender's system installation.
The latest renders use Demure's RTX 3090 Ti with Cycles OptiX, as requested by
the operator. The studio logs the selected GPU name and fails if the requested
GPU backend has no available device.

```bash
blender -b -t 4 --python art/blender/balloon_studio.py -- \
  --out assets/balloons --device OPTIX --res 1200 --samples 128 \
  --letter-height-ratio 0.60 \
  --physics-libs /absolute/path/to/physics-libs --frames 72 \
  --export-letters --render-motion

blender -b assets/balloons/happy-birthday.blend -t 4 \
  --python art/blender/balloon_verify.py -- \
  --physics-libs /absolute/path/to/physics-libs \
  --reference assets/balloon-sources/happy-birthday.png --out assets/balloons \
  --expected-height-ratio 0.60

ffmpeg -framerate 12 -i assets/balloons/motion/frame_%04d.png \
  -c:v libx264 -crf 18 -pix_fmt yuv420p assets/balloons/motion.mp4

blender -b assets/balloons/happy-birthday.blend -t 4 \
  --python art/blender/balloon_sprites.py -- \
  --reference assets/balloon-sources/happy-birthday.png --out assets/balloons
```

`balloon_verify.py` checks the actual smoothed median height against the expected
bear ratio (within 1 µm), rejects invalid size ratios, and checks all thirteen
Euler characteristics, submillimetre side-only welds, actual rendered studio
shader colors, the explicit calibration flags, drag sign and quadratic scaling,
evaluated contour turns below 45 degrees between consecutive boundary segments
(below 25 degrees on both P outlines and counters),
closed counter loops and the absence of folded panel faces,
actual Bullet integration of air and helium buoyancy, deliberate letter contact,
deterministic repetition, and rendered silhouette correspondence. The regular `fairy/art` and `fairy/app`
fleet checks remain required; the Blender/Bullet smoke is a separate explicit
command because those optional studio runtimes are not installed on CPU CI nodes.
Motion now uses the requested render resolution and sample count, just like the
stills; the shipped preview is 1200 × 1200 at 128 samples, rather than the previous
600 × 600, 32-sample video.

The [Bullet quickstart](https://github.com/bulletphysics/bullet3/blob/master/docs/pybullet_quickstart_guide/PyBulletQuickstartGuide.md.html)
documents the force, constraint and collision APIs. Reflections use Greg Zaal's
CC0 [Studio Small 03](https://polyhaven.com/a/studio_small_03) environment.

## Ice-blue heart addition

`14_HEART` (placed as `15_HEART` in the Christmas banner manifest) is an original
ice-blue foil heart, rendered in the cool-neutral letter studio. It shares the
foil shader, 0.075 body roughness, metallic factor 1, clear film coat, micro-bump,
inflation profile, thin edge weld and six softened perimeter creases. Its body
color is linear RGBA `(0.62, 0.90, 1.0, 1.0)` (pale frosty ice blue), lit by a
camera-hidden front diffusion scrim so the broad heart crown reads luminous pale
ice blue instead of reflecting the dark rear studio wall. Its silhouette is
designed rather
than photo-traced; the broad centre remains taut, without inventing photo-derived
crease depths.

The original thirteen meshes, sprites and manifest entries remain unchanged.
The appended heart entry uses `sprites/14_HEART.png`, padded logical bounds
`(484, 94, 232, 222)` and a 464 × 444 transparent PNG. It sits above the gold
letters in the 1200-square art layout. All fourteen padded assets span
`(92, 94)` to `(1116, 835)`; the app positions this group within the existing bear
clearing. The heart is about 0.29495 scene metres tall and 0.09158 metres deep
at the default letter scale.

`birthday-with-heart.blend`, `14_HEART.glb`, `heart-front.png` and
`heart-three-quarter.png` supply the native model and studio previews. The
original six-second letter movie remains a thirteen-letter motion proof; the
heart is static in the native studio and receives interactive movement from
the app's existing rigid-body touch model. Native Bullet heart/P contact is
separately checked for contact, <2 mm penetration, no tunneling and exact repeat
on the same runtime.

`heart-verification.json` records sealed-manifold topology, material parameters,
dimensions and alpha correspondence (0.999840 against the designed mask).
`heart-contour-report.json` records its single smooth closed outline, with a
maximum consecutive-segment turn of 26.948 degrees and no folded panel faces.
The shared exporter regression retained identical alpha for all original
letters; GPU RGB differences were at most one 8-bit level with mean absolute
error below 0.00002. The shipped gold PNGs are preserved byte-for-byte.

Build from the approved thirteen-letter native scene, then verify independently:

```bash
blender -b assets/balloons/happy-birthday.blend -t 8 \
  --python-exit-code 1 --python art/blender/balloon_heart.py -- \
  --out assets/balloons --manifest assets/balloons/sprites.json

blender -b assets/balloons/birthday-with-heart.blend -t 8 \
  --python-exit-code 1 --python art/blender/balloon_heart_verify.py -- \
  --out assets/balloons --baseline-manifest assets/balloons/sprites.json \
  --reference assets/balloon-sources/happy-birthday.png \
  --physics-libs /absolute/path/to/physics-libs
```

Rebuilding replaces the heart entry without duplicating it. The heart's final
render uses the RTX 3090 Ti with OptiX and 128 samples.

The `cd060f25` refinement adds six short tapered geometric creases near the
heart's shoulders, side seams and lower point. The crown remains inflated and
smooth; the silhouette, collider manifest and gold letter PNGs remain unchanged.
All three refreshed OptiX views completed in 28.34 seconds. Native verification
again passed sealed topology, unfolded faces, the 26.948-degree contour bound,
0.999840 alpha IoU and deterministic heart/letter contact below 2 mm penetration.
The clearing places this sprite at three times its previous displayed linear
size, beside two larger left-aligned rows; the art manifest retains its original
photo-space coordinates for the standalone diagnostic scene.

## Board ownership and remaining acceptance

Goal Room `fairy-companion`, existing plan `docs/PLAN.md`:

- `fab0f120`: models, reference correspondence and visual quality. The AGY
  manager reviewed the silhouette and finish and requested warmer amber
  reflections and smoother centers; those refinements are included. Operator
  sign-off on the goal-level visual match remains separate from passing tests.
- `d4b45c91`: physics and animation. The delivered model is the bounded rigid
  envelope approximation above, with tested force integration, suspension and
  contact. Flexible strings and deformable foil are outside that approximation.
- `86ca47db`: adjustable bear-relative size, refreshed models and motion, and
  real Blender verification at ratios 0.60 and 0.80. The published assets use 0.60.
- `52fefc24`: operator-reviewed edge, puff and color refinement: much smaller
  seal, fuller inflation, warm golden-yellow/jonquil reflections and a sharper
  motion preview. The AGY manager reviewed the draft against the archived photo;
  final operator visual acceptance remains open.
  The refined models pass the real Blender/Bullet smoke at both 0.60 and 0.80;
  `size-verification.txt` records the measured results.
- `ba713a98`: live touch interaction: finger pushes, separation between neighbours,
  letter contact and slow damped return to the original arrangement. The separate
  `balloons.html` app uses rigid rendered sprites and inertial two-dimensional
  contact; the movie remains a separate three-dimensional motion proof.
- `fb8b3b1f`: reduce surface deformation and wrinkles to 65% of the reviewed draft,
  retaining the approved puff, color and reflective lighting.
- `9974be38`: smooth the outer and inner letter contours, preserve the softened
  foil surface, verify closed loops and unfolded faces, and regenerate the
  models, transparent sprites and matched still/motion previews.
- `9d1bbcff`: add the matching plum heart and append its verified sprite/contact
  metadata while preserving all thirteen approved letters.
- `b805be71`: integrate the balloons and heart into the existing interactive
  bear scene and publish it at the authenticated bear site. A separate balloon
  page alone does not satisfy the operator's clarification.

The operator's latest clarification is visual matching with adjustable size,
starting around 60% of the bear's height. It supersedes the earlier request for
real product dimensions. Hidden construction remains unverified.

The native models remain studio assets; the bear Canvas scene consumes their
transparent rendered sprites. Website delivery is tracked separately from Pi
deployment.

## Silver Christmas banner (`ef95e9f8`)

Operator rulings `68cd95c6` and `fb10d8c2` replace the gold graduation banner and
plum heart with fourteen silver foil letter instances spelling `MERRY` (row 0) and
`CHRISTMAS` (row 1) plus the ice-blue foil heart (`15_HEART`). The graduation
phrase, slot table, scripts, and assets are removed cleanly with no second banner
path left.

- **Re-rendered photo-traced letters**: `03_R`/`04_R`/`08_R` (from `08_R`),
  `05_Y` (from `05_Y`), `07_H` (from `01_H`), `09_I` (from `07_I`),
  `11_T` (from `09_T`), `13_A` (from `02_A`), and `15_HEART` (from `14_HEART`
  with its six creases) are re-rendered in Blender 5.0.1 Cycles OptiX inside the
  cool-neutral studio with the silver foil letter shader `(0.90, 0.91, 0.94, 1.0)`
  and pale frosty ice-blue heart shader `(0.62, 0.90, 1.0, 1.0)` (paired with a
  camera-hidden front diffusion scrim on the heart pass so the broad dome reads
  pale icy blue with gleaming foil highlights).
- **Authored `M`, `E`, `C`, `S`**: `art/blender/balloon_banner.py` (with masks
  and creases in `art/blender/balloon_banner_masks.py`) builds `01_M`
  (and `12_M`), `02_E`, `06_C`, and `10_S` (and `14_S`) on Demure's RTX 3090 Ti
  (OptiX, 128 samples, 2× sprite density), reusing `balloon_mesh.build_letter`,
  `SURFACE_RELIEF = 0.65`, closed-loop contour smoothing, and sub-millimetre
  side-only welds. Native verification (`art/blender/balloon_banner_verify.py`)
  checks watertight manifold topology, exact silver/ice-blue Principled BSDF
  parameters, cool-neutral studio reflection cards, evaluated contour turns below
  45 degrees across all new letter and heart loops, alpha IoU > 0.985, single
  4-connected alpha components (no stray islands) across all 15 PNGs, pale
  ice-blue heart opaque RGB bounds, and non-overlapping manifest layout.
- **Declared manifest and clearing layout**: `assets/balloons/sprites.json` declares
  `role` (`"letter"` or `"heart"`) and `row` (`0`, `1`, or `null`) on all 15 entries
  on an 1800×1800 square diagnostic stage. `clearingLayout` places `MERRY` and
  `CHRISTMAS` left-aligned at `x = 72` (`height = 128`) and the ice-blue heart to
  their right at `scale = 1.24` and `y = 33`. `corvis-tv` keeps `birthday=false`
  and shows no balloons.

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

`balloon_sprites.py` renders each birthday letter independently with a
transparent background at twice the 1200-square photo-stage density into its own
dedicated output directory (`assets/balloons/birthday/`). Its `sprites.json`
records the padded top-left position, logical dimensions and local contact
rectangles; its `sprites/` holds the birthday RGBA PNGs. `balloon_sprites.py`
refuses (`FAIRY_BIRTHDAY_OVERWRITES_BANNER`) any `--out` directory holding
`merry-christmas.blend` or a banner `sprites.json` so it can never overwrite the
shipped Christmas banner manifest or sprites in `assets/balloons/`. The native
Bullet model and manifest share one eight-pixel row-strip proxy writer. Each
delivered PNG is checked for its exact pixel dimensions, transparent outer
padding and alpha/source-trace IoU above 0.985. `sprites-verification.json`
records all thirteen measured values. This supplies the bear-style Canvas
presentation without flattening the whole banner into one untouchable picture.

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
  --reference assets/balloon-sources/happy-birthday.png \
  --out assets/balloons/birthday
```

`balloon_sprites.py` writes only to its own birthday directory
(`assets/balloons/birthday/{sprites.json,sprites-verification.json,sprites/}`)
and fails closed with `FAIRY_BIRTHDAY_OVERWRITES_BANNER` if passed
`--out assets/balloons`. `python -m fairy_art verify-balloons --studio blender ../assets/balloons`
(run by `art/Makefile` `make check`) verifies the 15 shipped Christmas banner
slots and proves `balloon_sprites.py` refuses overwriting `assets/balloons`.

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

## Ice-blue foil heart

`15_HEART` is an original ice-blue foil heart, built and rendered by the
Christmas banner (`art/blender/balloon_banner.py`) through the same path as
every letter. `art/blender/balloon_heart.py` holds only its data: the designed
(never photo-traced) silhouette `heart_mask()` within `HEART_BOUNDS`, the body
colour linear RGBA `(0.34, 0.77, 1.0, 1.0)` (clean light metallic ice blue), and
the original six seam folds `HEART_CREASES` from `1b3c347`. It uses the foil
shader at 0.095 body roughness (0.125 weld), metallic factor 0.83, clear film coat,
micro-bump, inflation profile and thin edge weld. Its sprite is 464 × 444 px
with padded logical bounds `(484, 94, 232, 222)`; the heart is about 0.295 scene
metres tall at the default letter scale.

The heart is lit only by the four side and top softboxes of the studio rig, with
no diffusion scrim and no head-on Front softbox (`dfec9697`). Keeping only the
six tapered seam folds leaves the central dome smooth and taut so glossy
highlights wrap the curved flanks like the original `1b3c347` plum heart, while
the dark neutral perimeter card removes the flat pastel rim.

`balloon_heart_verify.py` checks the delivered heart in `merry-christmas.blend`:

- exact six seam folds (`len(HEART_CREASES) == 6`) and no `Front softbox`;
- sealed-manifold topology, the shader parameters (`0.095` / `0.125` roughness,
  `0.83` metallic, `ICE_BLUE`) and the side-only weld;
- the smooth contour (`heart-contour-report.json`, maximum turn 26.948°);
- alpha IoU 0.999840 against the designed mask, and the manifest entry above the
  letters with in-bounds colliders;
- deterministic native Bullet contact against `03_R` (<2 mm penetration, no
  tunnelling).

Its foil-finish gate reads the opaque pixels of `15_HEART.png` and requires:

- the ice-blue hue order B > G > R with B − R ≥ 75 (clean light ice blue, not
  washed-out pastel or dusty grey);
- a median Rec. 709 luminance in 145–205, p95 ≥ 220, and p5–p95 range ≥ 65;
- at most 12% of pixels above luminance 240;
- a smooth central dome ellipse (std ≤ 8 and p95 ≤ 210), refusing both a white
  centre blob and zebra creases across the dome.

The blown-out, zebra-creased heart shipped at `3c53798` fails this gate
(B − R = 39.9, median 211.7, 27.7% > 240, centre std 32.1 / p95 248.5), as does
the scrim-lit matte heart from `596547cf` (p5–p95 range 81).
`heart-verification.json` records the measured finish.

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

## Silver Christmas banner (`ef95e9f8`, `718ac52e`, `dfec9697`)

Operator rulings `68cd95c6` and `fb10d8c2` replace the gold graduation banner and
plum heart with fourteen silver foil letter instances spelling `MERRY` (row 0) and
`CHRISTMAS` (row 1) plus the ice-blue foil heart (`15_HEART`). The graduation
phrase, slot table, scripts, and assets are removed cleanly with no second banner
path left. Subsequent rulings on `ef95e9f8` ("ya uniform style") and `dfec9697`
("christmad has a lot of space beywene theletters and rhe letters look a little
thin anf rhe balloon looms terrible stoll ? the letters have too mufh sheen on
them") established tight-cropped chunky satin silver letters. Task `a2f9c488`
replaces the smooth plastic-looking heart and studio reflections with inflated,
crimped foil under snowy woodland lighting. See [the diagnosis](FOIL-DIAGNOSIS.md)
for before/after previews and the acceptance sequence.

- **One procedural build path**: `art/blender/balloon_banner.py` builds the ten
  distinct letters (`M E R Y C H I S T A`) and the heart through
  `slot_shape()` → `balloon_mesh.build_letter`. Repeated letters copy the first
  occurrence's mesh and sprite. Every letter is an SDF cushion from
  `art/blender/balloon_banner_masks.py`: chunky rounded capsule strokes
  (diameter ~30–33% of the 168–170 px mask height, tight R and A counters)
  blended by a 4–5 px smooth minimum, upright on one baseline, with four tapered
  perimeter creases each, then tight-cropped to exact mask bounds so sprites
  carry only one uniform small pad (`LETTER_PADDING = 4` logical px;
  `HEART_PADDING = 6` keeps `15_HEART`'s original `1b3c347` framing). No letter
  is traced from the photograph. The input scene supplies only the studio, and
  its own balloons are deleted before the build. GLBs go to
  `assets/balloons/banner/<slot>.glb`, apart from the birthday studio's
  same-named GLBs.
- **Satin silver & snowy reflections**: `_configure_cool_studio` packs the CC0
  Snowy Forest Path 01 HDRI, hides studio flags and the perimeter card from
  glossy rays, and uses one broad sky fill with environment strength `1.15`
  and exposure `-0.45`:
  - silver letters use `SILVER = (0.62, 0.63, 0.65, 1.0)` with satin Mylar
    roughness `0.23` (weld `0.29`), and surface relief `0.28` rather than the
    shared `0.65` default retained for the approved heart and birthday studio;
  - the heart uses fully metallic ice-blue film, roughness `0.13`, a narrow
    heat seal, deterministic irregular perimeter gathers and shallow creases.
    The longer membrane solve gives the broad crown a curved reflection.
- **Native verification** (`art/blender/balloon_banner_verify.py` on
  `merry-christmas.blend`) checks:
  - the declared sky-fill rig (refusing any `Front softbox`), and that no mesh
    is present beyond the studio cards and the 15 balloons;
  - watertight topology, the satin silver Principled BSDF (`0.23` / `0.29`
    roughness), thin side walls and shallow front/back heat seals;
  - tight-cropped masks touching all four edges, evaluated contour turns below
    45° on all 12 letter loops (maximum 29.600°);
  - alpha IoU > 0.985 for all 14 letter sprites, and one 4-connected alpha
    component on all 15 PNGs;
  - non-overlapping layout;
  - satin silver contrast and bounded highlights, and at most 2% of opaque
    pixels below luminance 40. Heart verification requires blue tint and
    reflected crown variation; the retired uniform-center gate preserved the
    rejected plastic appearance. Numeric bounds supplement visual review.
- **Rebuild and verify** (Demure RTX 3090 Ti, OptiX, 128 samples; about 24 s):

  ```bash
  blender -b assets/balloons/happy-birthday.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_banner.py -- \
    --out /tmp/foil-preview --preview 15_HEART --samples 16
  # Inspect and accept the preview before the full render below.
  blender -b assets/balloons/happy-birthday.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_banner.py -- \
    --out assets/balloons
  blender -b assets/balloons/merry-christmas.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_banner_verify.py -- \
    --out assets/balloons
  blender -b assets/balloons/merry-christmas.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_heart_verify.py -- \
    --out assets/balloons --physics-libs /absolute/path/to/physics-libs
  ```
- **Letter-only polish after heart approval**: retain the approved scene and
  output assets, render one letter preview, then use `--letters-only` after
  that preview is accepted. The mode requires the existing heart mesh, GLB
  and alpha-valid sprite; it neither exports nor renders nor writes the
  heart sprite. `--preview` and `--letters-only` cannot be combined. The
  default command above still rebuilds the full banner for future authorized
  heart changes. For the current approved heart, use:

  ```bash
  blender -b assets/balloons/happy-birthday.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_banner.py -- \
    --out /tmp/letter-preview --preview 01_M --samples 16
  # Inspect and accept the preview before rendering the letters.
  cp -a assets/balloons /tmp/letter-polish
  blender -b assets/balloons/merry-christmas.blend -t 8 \
    --python-exit-code 1 --python art/blender/balloon_banner.py -- \
    --out /tmp/letter-polish --letters-only --samples 128
  ```

  Verify the staged result with both banner and heart verifiers, compare all
  bear and retained-heart hashes, then promote the verified letter outputs.
- **Declared manifest and clearing layout**: `assets/balloons/sprites.json` declares
  `role` (`"letter"` or `"heart"`) and `row` (`0`, `1`, or `null`) on all 15 entries
  on an 1800×1800 square diagnostic stage (`row_gaps = 4`). `clearingLayout`
  places `MERRY` and `CHRISTMAS` left-aligned at `x = 72` (`height = 128`,
  `LETTER_GAP = 2`) and the ice-blue heart to their right at `scale = 1.24` and
  `y = 33`. `corvis-tv` keeps `birthday=false` and shows no balloons.

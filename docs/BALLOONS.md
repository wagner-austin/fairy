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
front and back panels joined at a narrow welded perimeter. Inflation is inferred
with a Poisson membrane profile. Fine crease relief is guided by high-frequency
reference shading; it is an artistic inference, not measured surface depth.

The source-trace versus rendered-silhouette intersection over union measured
**0.999448** in the final complete verification pass. The test threshold is
0.985. This measures preservation of the automated trace through meshing and
rendering, **not agreement with an independently hand-annotated silhouette**.
It also says nothing about matching every crease, material property or reflection.
The original photo's lighting and hidden surfaces are not recoverable exactly.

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
at 12 fps. Each envelope keeps a rigid inflated shape, appropriate for a gentle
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
```

`balloon_verify.py` checks the actual smoothed median height against the expected
bear ratio (within 1 µm), rejects invalid size ratios, and checks all thirteen
Euler characteristics, the explicit
calibration flags, drag sign and quadratic scaling, actual Bullet integration of
air and helium buoyancy, deliberate letter contact, deterministic repetition, and
rendered silhouette correspondence. The regular `fairy/art` and `fairy/app`
fleet checks remain required; the Blender/Bullet smoke is a separate explicit
command because those optional studio runtimes are not installed on CPU CI nodes.

The [Bullet quickstart](https://github.com/bulletphysics/bullet3/blob/master/docs/pybullet_quickstart_guide/PyBulletQuickstartGuide.md.html)
documents the force, constraint and collision APIs. Reflections use Greg Zaal's
CC0 [Studio Small 03](https://polyhaven.com/a/studio_small_03) environment.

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

The operator's latest clarification is visual matching with adjustable size,
starting around 60% of the bear's height. It supersedes the earlier request for
real product dimensions. Hidden construction remains unverified.

The models are standalone studio assets. They are not yet placed into the bear's
Canvas scene or deployed to the Pi.

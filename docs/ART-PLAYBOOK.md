# Companion art playbook

Planning task `ebaead61`, 2026-12-21; architecture and queue: [PLAN.md](PLAN.md).
This is the production procedure for the Hannah squirrel, Emma cat and Bear.
Use the existing fairy art owners; do not clone a studio or verifier per animal.

## Privacy boundary

`/home/corvis/ref-photos/{hannah,emma}` on ziggurat is strictly local and outside
the agent workflow. Never open, enumerate, describe, embed, hash, copy or upload
personal photo content. Never send it to AGY, Codex, image generation, a render
host, logs, board, wiki, Git, contact sheets or provenance. Do not symlink it
into a project or include its parent in a sync command. Use procedural stand-ins and non-sensitive
art direction supplied by the operator. If a design would require personal
photos, stop that design step and ask for non-sensitive direction; the rest of
the pipeline remains usable without them. Public runtime assets contain only
approved generated artwork, never reference-photo derivatives.

## Establish a reproducible studio

1. Read `art/blender/bear_studio.py`, its mesh/groom/pose modules,
   `balloon_studio.py`, `balloon_banner.py`, and the current verifiers before
   changing anything. Read [FOIL-DIAGNOSIS.md](FOIL-DIAGNOSIS.md),
   [LETTER-POLISH.md](LETTER-POLISH.md), [LETTER-LIVE.md](LETTER-LIVE.md).
   Capture the source SHA, `blender --version`, device/backend, command, seed,
   output path and UTC time. Pin **Blender 5.0.1 Cycles**; backend failure is an
   error, not permission for an unnoticed CPU render with different settings.
2. Work in a clean isolated tree; render previews into a new scratch directory.
   Preserve approved asset hashes before touching a shared mesh/material.
   Record units, camera, crop, resolution, alpha convention, world texture hash
   and license, lights, exposure/view transform and sample/denoise settings.
   Keep HDRIs and `.blend` sources out of browser payloads.
3. Calibrate in a neutral scene using matte gray, diffuse color and reflective
   test objects, then inspect the same asset over its intended clearing/room.
   Match horizon, light direction, softness and shadow density before adding
   microdetail. Compare equal camera/crop/exposure, changing one cause at a time.
   Keep shaded areas readable and highlights below broad featureless clipping.
4. Bake companion sprites, contact shadows, rig anchors and required contours
   with one coordinate convention. Runtime lighting uses separately baked masks;
   do not bake the same animated glow twice into sprites and effect buffers.
   Grain belongs to scene layers, not new random noise in every animal frame.

The existing profiles are distinct and must remain explicit:

| Profile | Source-backed baseline | Preserve / calibrate |
| --- | --- | --- |
| Plush bear | `bear_studio.py`: Cycles, AgX / Base Contrast, adaptive threshold 0.006, denoising off; documented production 192 samples, 36 mm sensor / 85 mm lens, 2.8M strands, WebP q90 | Preserve fur detail, foot contact, 640-height scene production framing and per-frame anchors. The script default is 64 samples; always pass production settings explicitly. |
| Generic balloon studio | `balloon_studio.py`: Khronos PBR Neutral, exposure -0.3, environment texture plus fill, area lights and reflection cards, orthographic crop | This is a reusable baseline, not the approved outdoor banner lighting. Keep defaults compatible for birthday callers. |
| Approved winter banner | `balloon_banner.py`: Snowy Forest Path 01 environment, world strength 1.15, broad 35 W 5x5 m sky fill; camera-hidden studio props excluded from glossy reflections | Preserve approved letter relief 0.28, roughness 0.23/0.29 and silver RGB 0.62/0.63/0.65. Heart is separately frozen; letter-only work must not regenerate it. |

For new squirrel/cat profiles, establish proportions, fur scale, silhouette,
ground plane and matching environment with non-personal stand-ins first. Do not
copy foil roughness or color management into plush shading by accident.

## HDRI and lighting diagnosis

Use an Environment Texture in the World node graph. A viewport/world display
color alone is not the illumination owner. Record HDRI source URL, license,
download hash, orientation, strength and packing in provenance. The existing
CC0 Snowy Forest Path 01 input is recorded in
`assets/balloon-sources/source.json`; it is an offline rendering input.
Calibrate warm interior windows for Emma and outdoor canopy for Hannah against
their scene plates, not by making every material brighter.

The foil failures provide a reusable diagnostic order: silhouette and inflation,
then reflection environment, then material, then seams/detail. A flat crown can
concentrate highlights on the shoulders; a huge uniform card can create a pale
halo; indoor strip reflections can disagree with outdoor scenery. Do not try
to fix those by adding arbitrary wrinkles or dark painted borders. The accepted
banner used outdoor reflections and restrained seam gathers; the later letter
polish reduced relief without changing the approved heart.

Primary-source catalog already captured by the diagnosis and tech wiki search:
[World lighting](https://docs.blender.org/manual/en/5.0/render/lights/world.html),
[Principled BSDF](https://docs.blender.org/manual/en/5.0/render/shader_nodes/shader/principled.html),
[surface reflection](https://docs.blender.org/manual/en/5.0/render/materials/components/surface.html),
and [Snowy Forest Path 01](https://polyhaven.com/a/snowy_forest_path_01).
Tech pages `blender-50-world-environment-lighting`,
`blender-50-foil-shader-layers`, `blender-50-foil-reflection-contrast` preserve
the research. Manual controls explain semantics; appearance choices still need
previews. Direct sampling/color-management manual fetches were unavailable in
this planning pass; no new numerical claim is based on those fetches.

## Low-sample gate before full rendering

Render one representative **16-sample** frame through the production geometry,
material and crop path. For a companion, include front/side silhouette and one
foot-contact/turn pose before approving a whole animation pack. Compare a
same-settings baseline on neutral and intended backgrounds at actual display
size. Reject silhouette errors, floating feet, alpha halos, unreadable fur,
wrong reflection direction, clipped highlights and excessive repetitive detail.

Existing balloon preview command (from repo root; output must be scratch):

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
blender --version
blender -b assets/balloons/merry-christmas.blend -t 8 --python-exit-code 1 --python art/blender/balloon_banner.py -- --out /tmp/fairy-art-preview --preview 01_M --samples 16
```

The preview path writes one frame, not a full sprite set/manifest/studio scene.
`--letters-only` and `--preview` are mutually exclusive. Bear supports explicit
`--samples`, `--views` and `--clips`. New companion previews must share the
production builders.

### Emma model review

The [seated sketch](emma-preview/front.png) at `e2e54d1` is historical.
Review the current standing profile, front and rear against the generated
turnaround, then inspect the reclining pose with the window and lamp on.
Check the muzzle, gaze, direction of hair growth, toe contact and tail crop.
These are static poses. A turn and a planted moving paw still need review.

From the repository root with Blender 5.0.1 on PATH, use new output directories.

```bash
date -u
blender --version
blender -b --factory-startup -t 5 --python-exit-code 1 --python art/blender/cat_preview.py -- --device cpu --out /tmp/emma-front --view front
blender -b --factory-startup -t 5 --python-exit-code 1 --python art/blender/cat_preview.py -- --device cpu --out /tmp/emma-side --view side
blender -b --factory-startup -t 5 --python-exit-code 1 --python art/blender/cat_preview.py -- --device cpu --out /tmp/emma-room --room --save
sha256sum docs/emma-preview/*.png assets/balloon-sources/studio_small_03_1k.hdr
```

Use `--view opposite` for the right-facing profile and `--view back` for
the rear. The neutral views use the white rig and an orthographic camera
at 1024×1024. The cat turns its head toward the viewer in the profiles.
The 1280×720 room uses an 80 mm f/5.6 camera, a 36 mm vertical sensor
and a black studio rig with separate lights for window and lamp.
Bear’s root sampler and surface attachment carry 1,450,000 hairs. A custom
comb bends them close to the body. The preview uses seed 7, 16 Cycles
samples and Open Image Denoise. Neutral studies use AgX Medium High Contrast,
a 10 W rim light and a camera-visible white sweep. The compositor blends
13% of the original with 87% of the guided denoise to retain strand detail.
The room uses AgX Medium High Contrast, exposure +0.18 and full denoising.
Afternoon sun through the slats complements the lamp and a cool window fill.
The padded chair carries another 320,000 curled fibres. The [room source
inventory](../assets/room-sources/README.md) lists the potted plants, archival
prints and PBR maps for the upholstery, joinery and floor. Run
`sha256sum -c assets/room-sources/sources.sha256` before rendering.
The Blender glTF importer loads the foliage with its original materials.
Keep all source maps and editable models out of the web bundle.
Studio Small 03 by
Greg Zaal (CC0) is packed after the hash check against
`assets/balloon-sources/source.json`. Its strength is 0.21 in the neutral
views and 0.14 in the room. Only `--save` writes the editable scene.

The commands above use procedural pigmentation. For a private color study,
append `--pigment LEFT RIGHT FRONT BACK` with four operator-supplied
2048×2048 **generated** views in that order. The sampler uses fixed
landmarks for this turnaround and assigns a scalar along the seal color
ramp to each vertex and hair root. The sampler discards the images before
saving. Keep the inputs, resulting blends and color studies outside Git
and public assets. Never point this option at personal photos.
The room has one camera angle. Combining `--room --view side` must fail
before creating the output directory.

### Approval and promotion

Record preview acceptance against exact source SHA, output hashes, command and
settings on the art task. Codex Astra QA checks geometry, material and consumer
compatibility; liaison/operator supplies aesthetic acceptance. **No full render
before the preview gate.** A failed preview returns to one controlled change
and another low-sample frame. Existing evidence: `66a82eaa` approved the foil
pair before its 128-sample run; `7c5198dc` approved the middle letter polish.

After acceptance, render to staging at the approved profile (bear 192 samples;
banner 128). Follow the exact commands in LETTER-POLISH for letter-only retain,
banner/heart verification and frozen bear/heart hashes. Quality sample counts
are profile settings, not a guarantee that another material is acceptable.
Only promote after machine checks and scene review pass; retain the previous
pack for rollback, verify the served version, and restore it on failed delivery.

## One verifier chain and consumer QA

Extend existing `fairy_art` manifest/provenance owners and the strict browser
decoder; never create per-species validation forks. Build-time contours/masks
are recomputed from output alpha, checked for bounds/length and carried through
the actual loader. Existing checks, from repository root:

```bash
make -C art check
make -C app check
```

`art check` runs guards/types/tests plus `verify-bear`, `verify-winter` and
`verify-balloons`. Full Blender banner/heart geometry and physics verifiers are
separate production-art gates documented in LETTER-POLISH, not replaced by
package coverage. Follow code-standards for a single fleet verdict and report
the job ID/revision when using fleet checks. No rerender is required for a
documentation-only update.

Future scene-pack task `ccc15738` must exercise missing clip, tampered hash,
invalid bounds, missing/extra contour samples and unknown metadata through
both writer/verifier and browser loader. A disconnected contour or ownership
check must fail a consumer test. Use synthetic fixtures, never personal photos.
Test new profiles separately from compatibility: bear original/carry packs,
birthday defaults, winter letter-only heart retention, shadow/crop/anchor
alignment and existing touch/poke/drag behavior. State untested combinations.

Finally inspect actual browser output on light/dark/scene backgrounds: edge
fringes, motion continuity, contact shadows, foot pinning, collision alignment,
glow clipping and grain placement. Re-run PLAN's load/frame gates on target
devices after runtime integration. A pretty contact sheet and 100% coverage do
not establish delivered animation quality or frame performance.

## AGY and Codex Astra division

AGY scaffolds parameterized scene/profile declarations, procedural base meshes,
rigs, preview commands and provenance through existing owners. Codex Astra
handles silhouette/material/model polish, reflection diagnosis, QA of shared
contracts and failure cases, and the final source/preview comparison. Keep
changes small enough to review one cause at a time. A shared verifier/owner
change gets independent review; nobody substitutes their own passing preview
for the operator’s or liaison’s recorded aesthetic acceptance.

Handoff packet: source revision, non-sensitive art direction, exact commands,
tool/device versions, HDRI license/hash, settings/seed, preview hashes and
acceptance post, verifier results, compatibility limits, runtime byte budget,
served revision and rollback location. Exclude personal reference material.

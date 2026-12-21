# Foil diagnosis, task a2f9c488

The previous live scene at fairy `4e27c0d` had smooth silver letters and a blue heart
whose nearly uniform center and continuous pale rim read as molded plastic.
The original 254 bear frames and the later 108 carry frames are outside this
change. Their complete before/after SHA-256 inventory is retained separately.

## Controlled previews

Blender 5.0.1, Cycles OptiX, demure RTX 3090 Ti, 16 samples, existing studio
camera and sprite crop. The new `balloon_banner.py --preview <slot> --samples 16`
path invokes the production mesh/material/crop functions but exits after one
frame without writing the full set, manifest or studio scene.

- [Before heart](foil-preview/heart-before.png)
- [Candidate heart](foil-preview/heart-after.png)
- [Candidate letter M](foil-preview/letter-after.png)

The selected previews were accepted by the lead and independently by liaison
`gemini-mcps-1219-5984` (board DM 18991). The acceptance was recorded on task
`a2f9c488`, post `66a82eaa`, before starting the 128-sample full render.

The before heart was rendered before geometry/material edits, using the same
preview entrypoint. The first candidate's distance-based dome produced ridges
and was rejected. The second had excessively dark reflections. Subsequent
single-frame trials adjusted fill, removed the uniform perimeter reflection
card and added localized seam gathers. The liaison identified the indoor
reflection shapes and dark tint, so the selected sixth trial uses an outdoor
snowy forest environment. Two brighter probes were rejected in favor of that
pair. No full render preceded the preview acceptance.

## Causes and corrections

| Area | Source diagnosis | Correction |
| --- | --- | --- |
| Inflation geometry | The fixed 700-step membrane solve leaves the large heart panel with a broad flat crown. Highlights collect around its shoulder. | Iterate toward a small residual before taking the inflated profile, with a reduced depth multiplier. The silhouette and collision mask remain unchanged. |
| Seams | Only the thin side wall receives weld material, leaving no readable heat seal on the face. | Keep a narrow uninflated join and assign its front/back faces the weld material. |
| Wrinkles | Low-amplitude periodic relief and six sparse folds leave smooth molded surfaces. | Deterministic, unevenly spaced seam gathers vary in width, length and direction; shallow central creases break the perfect mirror. |
| Shading | Heart metallic 0.83 mixes diffuse blue into the reflection. | Use a fully metallic base with a lighter ice-blue tint and controlled roughness. Silver remains metallic. These are appearance choices, not measured laminate properties. |
| HDRI and reflections | Studio Small 03 is already present, but its indoor reflections disagree with the clearing. A huge uniform perimeter card creates a continuous gray rim. | Pack the CC0 Snowy Forest Path 01 HDRI; hide perimeter and flag cards from glossy rays. Add a restrained cool environment fill. |
| Lighting | Side-only strip lights concentrate strong rectangular highlights on the shoulder and leave a weak center. | Replace them with one broad sky fill; let the environment supply canopy and snow reflections. Retain transparent output and camera framing. |

The primary-source pass used the existing captured Blender 5.0 manual pages
on [Principled shading](https://docs.blender.org/manual/en/5.0/render/shader_nodes/shader/principled.html),
[surface reflection](https://docs.blender.org/manual/en/5.0/render/materials/components/surface.html)
and [World lighting](https://docs.blender.org/manual/en/5.0/render/lights/world.html),
and the [Studio Small 03 source](https://polyhaven.com/a/studio_small_03).
The replacement [Snowy Forest Path 01](https://polyhaven.com/a/snowy_forest_path_01)
by Oliksiy Yakovlyev is CC0; its download URL and SHA-256 are recorded in
`assets/balloon-sources/source.json`. The HDRI is an offline render input,
never a browser download.
The corresponding local research lives in the tech wiki's
`blender-50-foil-shader-layers`, `blender-50-foil-reflection-contrast` and
`blender-50-world-environment-lighting` pages. The manuals establish control
semantics; the table's appearance diagnosis is based on source and previews.

## Compatibility and verification scope

The public banner builder retains its default full-render behavior at 128
samples. Preview selection is explicit and argparse rejects unknown slots or
out-of-range sample counts. Existing letter IDs, alpha masks, bounds, layouts
and colliders remain the consumer contract. Repeated letters still share the
same canonical shape and sprite bytes. The generic balloon mesh path also
serves the separate birthday studio, so its geometry compatibility must be
checked without publishing or overwriting birthday or bear sprites.

Visual acceptance and the full render are complete. See
[foil verification](FOIL-VERIFICATION.md) for the geometry, appearance,
compatibility, bear-byte preservation and fleet receipts.

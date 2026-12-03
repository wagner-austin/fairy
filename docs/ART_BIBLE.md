# Art bible

The rules every image in the fairy follows. A generated asset that breaks one is regenerated,
not patched. Decisions still open are marked **OPEN** and wait for the operator.

**Current direction, confirmed 2026-12-03.** The fairy character is stop-motion;
the environment is layered 2D scenery with background, midground and foreground.
The existing cutout and adapted Quaternius rig are retained studies, not the selected
character pipeline. The stop-motion method is still unfinished; this direction does
not specify physical puppets or choose an authoring tool. See `PLAN.md` and
`animation-research/route-c.md` for the implementation boundary. Judge the animated
character in the assembled scene at phone and panel size before accepting delivery.

## Woodland direction from the phone references, 2026-11-24

The operator clarified: **whimsical is a vibe and aesthetic, not an action or size**.
The references below were read from the S23's `/sdcard/Download` through Termux SSH.
They establish a storybook woodland direction, refining the earlier cozy painterly home.
The current angular adventurer in boots and trousers does not meet it. Shorter strides,
a head tilt, a smaller character, extra particles or a dance cannot constitute art acceptance.

| Downloaded reference | Observed qualities to carry into original artwork | SHA-256 |
| --- | --- | --- |
| `il_fullxfull.7693152101_kta3.jpg` | Painted storybook figure; long dark curling hair; moss-green flowing dress; fine translucent wings; muted blue-green forest and one warm magical light | `efb3f559712f85162b7ba2ed18beab5ee82e187886051d1c07a3ec8a1849ce6e` |
| `enchanted-forest-fairy-stockcake (1).jpg` | Deep mossy trees, shafts of warm light, delicate flowers, flowing pale fabric and luminous insect-like wings | `b7cdce52f8a732095f472a5e47669456118bd57a6f9095149da5c1efd9933e48` |
| `enchanted-forest-fairy-stockcake.jpg` | Botanical ornament, purple draped cloth, a calm enchanted clearing and warm focal glow | `4add913be5b2ab8c83e111ee2f0d177c6d5e1bb97c8fb246133e1a8cd46885ae` |
| `images (1) (14).jpeg` | Floral textiles, lace-like sheer sleeves, long loose hair and naturally fitted garments | `3f25ee806632ddec4e3a411b6f74ca50cf2a8663c722f0ac55ac75a604f9d1fb` |
| `images (1) (15).jpeg` | Quiet vintage woodland illustration, earthy paper texture, delicate wings and an intimate mushroom setting | `00a6c6c9f2fe32ed4f695b1fc76fb204fb643bdad0d69c0dfb2933eea4cf3797` |
| `magical-forests-uk-65c63afd52556.jpg` | Real moss-covered twisting branches, fern layers, dappled light and irregular organic forms | `ce7537871c21bb10d20fd04183ea8274ded2d1b13d16055319b93d3bf9be4886` |

These are visual references, not production assets or verified creator attributions.
Their filenames do not establish licenses; their image bytes are not shipped in the app.
The descriptions record direct inspection, not an inference about how they were rendered.

### Character and environment requirements

- Build an original fairy whose still silhouette already belongs in this world: flowing
  botanical fabric, loose curved hair shapes, delicate veined wings and a softly painted
  expressive face. Retain natural proportions; changing her size is not the aesthetic fix.
- The trial's armored/cuffed boot, trouser and stiff torso silhouette is not the fairy
  design. Stop-motion poses must preserve her flowing garment silhouette through motion;
  finishing or reweighting the trial's meshes is not a requirement of this direction.
- Use moss, fern and muted blue-green tones, with cream, dusty violet and restrained warm
  gold. Cloth, hair, skin and wings need distinct painted material treatment. Keep the
  lamplit home cozy while giving the garden richer botanical depth.
- Preserve broad, readable light and shadow shapes, visible brush texture and translucent
  wing edges. Avoid plastic highlights or a uniformly bright character pasted over a painting.
- Review the still character at phone size before interpreting any gesture as personality.
  Then review turning and motion in the assembled scene. A separate concept painting
  or an authoring-tool preview does not decide the art delivery.

### Movement belongs to the design

The operator suggested a run after rejecting the walking performance. A light, buoyant
run is a candidate: upright carriage, relaxed shoulders and hands, gentle body follow-through,
clear push-off and contact, with garment/hair response. It needs its own authored performance
and calibrated ground travel. Do not speed up the existing march or conceal a leg twitch
under faster playback. The current library's raw jog/sprint pose samples were inspected in
the real renderer; their forward lean, bent pumping arms and athletic stance do not yet
provide that character. Running is not delivered by this reference review.

The previous shared rig and fitted-outfit contract belongs to the historical 3D study.
The current character direction requires convincing stop-motion performances and consistent
artwork; it does not require completing that reusable 3D pipeline.

## 1. The frame

| | value | source |
|---|---|---|
| panel | Waveshare 10.4HP-CAPQLED, QLED (backlit LCD), capacitive touch over USB | Waveshare wiki, 10.4HP-CAPQLED |
| pixels | 1600 x 720, landscape, 60 Hz | Waveshare wiki |
| shape | 20:9 (2.222:1) | 1600 / 720 |
| physical size | 240.9 mm x 108.4 mm | 10.4 in diagonal at 20:9: width = 10.4 x 20 / sqrt(20^2 + 9^2) = 9.484 in |
| density | 168.7 pixels per inch, 0.151 mm per pixel | 1600 px / 9.484 in |

Consequences:

- **Everything is laid out on a 1600 x 720 canvas.** No letterboxing and no stretching.
- **There is no true black.** The backlight is always on, so a black area reads as dark grey.
  Use textured plum, indigo and umber shadows, and check that their detail remains readable
  on the actual panel. An arbitrary high luma floor is not a substitute for that check.
- **Touch targets are at least 60 x 60 px** (9 mm, a fingertip). Anything she or the
  player touches sits at least 24 px inside the edge.
- **There is no burn-in risk** (an LCD, not an OLED), so a mostly still scene may run all day.

## 2. Resolution: painted large, only ever reduced

- Deliver plates at exactly 1600 x 720. Request larger masters and only reduce; record the
  actual returned dimensions rather than assuming the generator honored the request.
- The original Gemini pipeline requests 21:9 at 4K and crops to 20:9 before reduction.
  The current image-tool master is 1870 x 841, cropped to 1868 x 841 and reduced with Lanczos.
- Layers that drift are painted wider than the frame so motion never reveals an edge.
- Keep each returned master byte for byte, with its hash and the exact derivation command.
  Derived images are PNG; do not recompress a JPEG master into another JPEG.
- Every assembled release is checked at 1:1 on a 1600 x 720 canvas, including moving poses.
  Source artwork may be reviewed earlier, but it is not proof the assembled character works.

## 3. Style

- **Direction approved 2026-11-23:** “Rich painterly depth like Lantern Dock, with a cozy
  fairy setting.” The actual reference is `reels/lantern-dock/assets/painted_b.png`:
  confident visible brushwork, deep plum shadows, luminous highlights and spatial depth.
  Its eerie subject is not the fairy's subject. The home is welcoming, warm and lived in.
- **Plates:** substantial painted forms and tactile wood, cloth and porcelain; warm amber
  lamplight against a cool twilight garden. Paint full bleed, with readable shadow detail.
  Avoid blank windows, thin outline-only objects and uniformly pale surfaces.
- **Character:** stop-motion, preserving botanical detail, coherent lighting and the
  approved storybook identity. The old cutout atlas is a prototype, not the target.
- **Scenery:** layered 2D paintings with background, midground and foreground separation.
  Copying Dusk's collage layers inform separated object edges. The original room furniture
  is still baked into its plate; that asset alone does not deliver the planned layers.
- **No displacement or "boil", ever,** on any layer (the operator rejected it in the reels,
  storm-roof v1). Motion is a layer moving whole, or a character's own animation.

## 4. Palette and tone

Use deep aubergine, dusty plum, moss green and warm umber for structure; honey, amber,
dusty rose and cream for light; blue-violet for the garden beyond the window. Preserve a
clear focal hierarchy: the fairy reads against the window and middle floor, with quieter
surrounding detail and darker outer roots. Review the character and plate together.

The former `home_c` palette (luma 143–248 at the 1st–99th percentiles) described one pale
output. It was incorrectly elevated into a constraint on all subsequent art. That range
and the former object minimum of 90 are retired: they flatten the richer direction the
operator selected. Do not impose a numerical contrast target in place of visual review.

## 5. Required scenery layers, far to near

Background, midground and foreground are the environment structure, not alternatives
to the stop-motion character. The following home layout assigns them concrete roles;
the finished scene must composite the character between the appropriate layers.

| depth | layer | what | drift |
|---|---|---|---|
| 0 | background sky | what the window shows: time of day and weather | its own slow change |
| 1 | background plate | the room, painterly | none |
| 2 | midground wall collage | shelves, pictures, things on the wall | none |
| 3 | midground floor collage | furniture standing on the floor | none |
| 4 | fairy | stop-motion character, placed with contact and occlusion | her own animation |
| 5 | foreground collage | leaves and near objects overlapping the scene | optional slight drift |

**Shadows:** future separate furniture must preserve the room’s painted light direction
and contact shadows. Its warm lamp is on the left and cool window light is behind the
fairy. Judge each layer in the assembled room; do not apply an identical drop shadow to
every object regardless of depth. The current room includes its shadows in the painting.

## 6. Scale

Everything is sized against the fairy. In the historical home prototype the painted
puppet is approximately 300 px tall
(42% of the frame height), with her feet hovering around y = 560. Authored piece pivots
and reductions live in `app/src/puppet/rig.ts`; inspect their assembly after changing either.

| thing | height, in fairy heights |
|---|---|
| her bed | 0.6 |
| a lamp | 1.1 |
| a potted flower | 0.7 |
| a teacup | 0.35 |

The floor line runs at y = 600 in the middle of the frame. Things further back stand higher and
are drawn smaller by the plate's own perspective.

## 7. Safe areas

- The middle 640 px (x 480 to 1120) is her stage: nothing stands there except her.
- Interactive objects live in the side thirds.
- The top 120 px is sky and wall: no controls.

## 8. How an asset is made (the pipeline)

Every asset has, in the repository: its prompt file, the generator (and model when reported), the aspect and size requested,
the input images it was sent, the master returned (its SHA-256 recorded), and the steps that
derived the PNG from it. The existing Gemini plate pipeline is code with tests. The new
`home_twilight` plate records its explicit FFmpeg crop/downsample command alongside its
untouched generated master; repeat that command to reproduce the delivered PNG.

`asset.json` holds one of two records, told apart by their exact field lists. A plate painted
by the Gemini pipeline holds `art/src/fairy_art/record.py`'s record. An asset made by a tool
the pipeline does not drive (Codex's built-in image tool, for `rose`, `home_furnished` and
`home_twilight`) holds `art/src/fairy_art/imported.py`'s: generator, model or `null`, day,
prompt, references here or in another repository, master and plate with their pixel sizes,
and the derivation. `make check` in `art/` verifies both kinds, refusing a changed byte or a
picture of another size (board task 96ffbaba).

## Historical painted puppet and furnished room, 2026-11-23

These records describe the preserved prototype and its regression checks, not a mandate
to build the stop-motion character from independently rotated body pieces.

`assets/character/rose/atlas.png` is a 1536 x 1024 RGBA sheet with six 512px cells:
body and resting arm, open face, closed face, left wings, right wings, waving arm.
It uses watercolor pigment, botanical embroidery, chestnut hair and a petal dress.
Each piece is reduced independently around a measured joint. The head painting remains
opaque through every blink; only cropped eye patches change. Never fade two complete heads,
which changes the silhouette's opacity and exposes mismatched hair between frames.
Preserve the original alpha;
the RGB hidden under transparent pixels is not the displayed background.

These additions were generated with Codex's built-in image tool, not the Gemini client.
Prompts and provenance accompany the assets. The exact underlying model was not returned.
`home_c` remains the original Gemini room; `home_furnished` is the intermediate pale
furnished edit. The delivered `home_twilight` repaint uses Lantern Dock’s actual painting
as its first reference and the furnished edit only for layout. Its reference hashes are
recorded in `asset.json`. The earlier versions remain as provenance, not acceptance targets.

The furnished room's furniture is painted into its background for this visual release.
It does not yet implement section 5's individually addressable furniture layers. Keep the
central floor clear, and extract or regenerate separate pieces before adding object interaction.
Separate soft lamp/floor glows and slowly drifting window fireflies now animate over the
painting without deforming it, following Lantern Dock's local light and particle techniques.
Check idle, maximum wave and blink in the real page: no floating neck, exposed shoulder gap,
opaque atlas rectangles, detached wings or face-size change. A detailed sheet alone is not
acceptance of the character assembled from it.

## Open decisions

1. Her name and personality; review of the corrected moving character on the phone and panel.
2. Future poses and furniture interactions; the present visual release does not supply them.
3. Whether the foreground drifts (section 5).

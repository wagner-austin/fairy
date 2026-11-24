# Art bible

The rules every image in the fairy follows. A generated asset that breaks one is regenerated,
not patched. Decisions still open are marked **OPEN** and wait for the operator.

**Character direction, 2026-11-23.** The existing cutout below is the current asset set,
not the final rigging strategy. The operator requested a hand-drawn-looking 3D fairy,
mostly walking with occasional flights, reusable animations and interchangeable outfits.
The separate character study uses adapted Quaternius meshes to prove that pipeline;
its face, hair, silhouette and clothing are not yet the approved Rose design. See
`PLAN.md` for performance acceptance and `assets/character/rose3d/README.md` for sources.
Judge the animated exported character at phone size before promoting it to the main home.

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
- **Character and objects:** painted cutout pieces, with botanical detail and coherent
  lighting. Copying Dusk's actual collage layers inform future separated object edges;
  the current room furniture is baked into the plate, not implemented as collage layers.
  A stylized 3D fairy with painted textures and a layered room is under consideration for
  reusable outfits and animation; see `PLAN.md`. The current atlas is not that rig.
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

## 5. Planned layers, far to near

| depth | layer | what | drift |
|---|---|---|---|
| 0 | sky | what the window shows: time of day and weather | its own slow change |
| 1 | plate | the room, painterly | none |
| 2 | wall collage | shelves, pictures, things on the wall | none |
| 3 | floor collage | furniture standing on the floor | none |
| 4 | fairy | her | her own animation |
| 5 | foreground collage | a leaf or two at the frame's edge | a slight drift (**OPEN**: whether at all) |

**Shadows:** future separate furniture must preserve the room’s painted light direction
and contact shadows. Its warm lamp is on the left and cool window light is behind the
fairy. Judge each layer in the assembled room; do not apply an identical drop shadow to
every object regardless of depth. The current room includes its shadows in the painting.

## 6. Scale

Everything is sized against the fairy. The painted puppet is approximately 300 px tall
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

## Painted character and furnished room, 2026-11-23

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

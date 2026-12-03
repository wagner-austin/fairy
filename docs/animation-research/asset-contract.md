# Historical layered character rig contract

**Superseded as a production contract, 2026-12-03.** The selected character is stop-motion;
2D layering is for background, midground and foreground scenery. The skeleton, cutout,
skin-weight, spring and same-rig outfit requirements below belong to the former route A
proposal, not to the current character. `docs/PLAN.md` owns the current direction.

Preserving approved identity, recording coordinates and occlusion, retaining source
masters and hashing outputs remain useful. A finished stop-motion asset contract still
has to be demonstrated by the selected authoring method; this document does not supply it.
The original proposal is retained below so its experiments and references remain readable.

## 1. One coherent master first

The character is generated whole before it is cut up: one approved painting per view in the
scene's own light, painted large and only ever reduced (`docs/ART_BIBLE.md` section 2). Layers are
then extracted from that painting in context, never painted as independent pieces, because the
2D study's failures were exactly independently generated drawings that did not register
(`inventory.md`, prior failures). Each extracted layer is matted from the master (BiRefNet or a
fine-tune such as ToonOut, tech-wiki `birefnet-matting-models-and-inference-cost`), and the regions
hidden behind it are inpainted with an overlap band so a layer can move without revealing a hole.
The unmatted master is kept beside every layer.

## 2. Canvas and coordinates

- One canvas per character: 2048 x 2048, origin top-left, y down, in the master's pixel space.
  All layers of all views share it, so a layer's pixels never need re-registering against another.
- The seat point (the pelvis contact on the mushroom) is the character origin for seated poses;
  the midpoint between the ankles is the origin for standing poses. Both are landmarks below.
- Scene placement is one transform from the character canvas into the scene's 1080 x 1350 frame,
  recorded once, so a character can be re-placed without touching its layers.

## 3. Approved views and the angle set

| View id | Yaw | Use |
| --- | --- | --- |
| `front` | 0 degrees | The approved frontal face, the endpoint every head turn must land on exactly |
| `three-quarter-left` / `-right` | +-35 degrees | Resting, conversation |
| `profile-left` / `-right` | +-90 degrees | Walking, looking at rain |
| `back` | 180 degrees | Walking away |

Each view has its own head painting and its own face set. A turn between two views is a
controlled transition with approved endpoints: the in-between frames may be generated or
propagated, but the first and last frames are the approved view paintings, byte for byte. The
2D study's 55/255 jump at 720 ms (`docs/2D_STUDY.md` L 183-200) is the regression test for this.

## 4. Layers and z-order, far to near

| z | Layer | Notes |
| --- | --- | --- |
| 10 | `wing-back-left`, `wing-back-right` | Translucent: alpha from matting, never a hard cut |
| 20 | `hair-back` | The rear hair mass, behind the head and shoulders |
| 30 | `leg-back`, `arm-back` | The limbs on the far side |
| 40 | `torso`, `skirt` | `skirt` has its own mesh for secondary motion |
| 50 | `head` | Face base; neck overlaps `torso` by an overlap band |
| 55 | `face-eyes`, `face-brows`, `face-mouth` | Masked patches registered to the head, per view |
| 60 | `hair-front` | Fringe and side locks, in front of the face |
| 70 | `leg-front`, `arm-front` | Near-side limbs |
| 80 | `wing-front-left`, `wing-front-right` | When a view shows them in front |

Z-order can change per view (a profile puts one wing in front); the order is part of each view's
record, not global. Occlusion masks are stored per layer as the region of the layer beneath that
it hides, so compositing and propagation both know what is revealed when it moves.

## 5. Pivots, landmarks, skin weights

- Landmarks (canvas pixels, per view): seat, ankles, knees, hips, shoulders, elbows, wrists,
  neck base, head pivot, eye centres, mouth centre, wing roots. They are the joint positions of
  the 2D skeleton and the anchors for retargeting motion (`cmu-mocap-subject-5-ballet-vocabulary`).
- Pivots: each layer rotates about a named landmark (`head` about head pivot, `wing-*` about the
  wing root), never about its bounding box, which is what moved feet in the 2D study.
- Skin weights: each deformable layer is a triangle mesh whose vertices carry up to four bone
  indices and weights summing to one, the layout measured on moonstone in `runtime.md`. Weights
  are authored (Godot or Blender, `routes.md`) and exported to the contract's JSON, so the
  runtime never depends on the authoring tool.

## 6. Hair, wings and secondary motion

Hair is two masses (`hair-back` behind the head, `hair-front` in front of the face) plus strand
meshes for side locks, each driven by a damped spring on its root bone so motion follows the head
and body with lag. Wings are rigid plates with a flutter channel and a translucency that must be
preserved through matting. Secondary motion is simulated at runtime from the body's motion, never
baked into the body's frames, so it stays independent of the clip playing.

## 7. Faces and expressions

Expressions are local masked edits of the approved face for each view: eyes, brows and mouth
patches registered to the head, with every pixel outside the mask required identical to the master
(the 2D study's existing test, `docs/2D_STUDY.md` L 355-356). Gemini edits by instruction rather than
by mask (tech-wiki `gemini-image-models-references-and-editing-limits`), so every edit is diffed
outside its region before approval.

## 8. Outfits

An outfit is a replacement set of `torso`, `skirt`, `arm-*` and `leg-*` textures painted over the
same meshes and weights, plus any extra meshes for silhouettes the base body does not have.
Same-motion swap works where the outfit follows the body (a fitted dress); it does not work
unchanged for a long skirt or cape, which needs its own mesh and secondary-motion chain. This limit
is stated, not hidden: those outfits cost new meshes, not new clips.

## 9. Texture and colour references

Each view records its palette swatches and a brush-texture reference crop from the master, so a
later edit or propagation can be checked for colour drift numerically (mean delta E inside the
layer) as well as by eye.

## 10. What the contract records, per asset

Every file above is an asset under `assets/` with a record that names it by SHA-256 (the existing
`asset.json`, `art/src/fairy_art/record.py`), and every animation made from them has an animation
manifest naming its source assets, motion licence, steps, settings and outputs
(`reproducibility.md`).

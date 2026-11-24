# Rigged character study

This is an **asset and animation trial**, not the finished Rose character design.
It uses Quaternius's real weighted meshes and motion library to verify shared
animation, clothing replacement and painted rendering. The face, proportions,
hair silhouette and garments have not been approved as Rose's final identity.

## Sources and licenses

Downloaded directly from the creator's free Standard editions on 2026-11-23:

| Archive | Creator page | SHA-256 of downloaded archive |
| --- | --- | --- |
| Universal Base Characters | https://quaternius.itch.io/universal-base-characters | `fdbf1804c90dfc1ea03e992bff7da2dfd1a79318e13270a660180f9308455f40` |
| Modular Character Outfits — Fantasy | https://quaternius.itch.io/modular-character-outfits-fantasy | `c3468b18871cc8c8f05ab14df7712baf22cb9f389cbd870babf130e595187f70` |
| Universal Animation Library | https://quaternius.itch.io/universal-animation-library | `cc73fc4e495b82958207316596317a3f40b9fa38065bde1027937452da537724` |

The licenses **inside these downloaded archives** specify CC0 1.0 Universal.
They are preserved verbatim in `base-license.txt`, `outfits-license.txt` and
`motion-license.txt`. Models and source animations are by Quaternius. No Mixamo
assets were downloaded or used in this trial.

## Export derivations

The creator's Godot/Unreal glTF exports were packaged into self-contained GLBs.
Bone names, rest transforms, vertex skin indices, skin weights and inverse bind
matrices are retained. The 65-bone skeleton is the common body contract.

- `head.glb`: `Superhero_Female_FullBody.gltf`, retaining eyes and eyebrows. The
  body primitive retains only triangles whose three vertices each have more than
  0.45 combined weight on `Head` and `neck_01`; 3,036 head/neck triangles remain.
  This removes the body hidden beneath the fitted garments, avoiding intersections.
- `hair.glb`: `Hair_Buns.gltf` from `Rigged to Head Bone`.
- `home.glb`: `Female_Peasant.gltf`, with all four weighted clothing/body parts.
- `garden.glb`: `Female_Ranger.gltf`, with the hood and shoulder armor removed so
  the hair and wings can remain visible. Skin on the supplied arms remains.
- All four packages retain original base-color maps. Normal, occlusion and packed
  metallic/roughness maps and extra vertex color/UV channels are omitted because
  the trial uses its own soft toon lighting. Texture bytes are not repainted in
  those GLBs. The source's missing `T_Eye_Normal_png.png` reference resolves to its
  actual `T_Eye_Normal.png`, but that normal map is not included in the final GLB.
- `motions.glb` is the unchanged `UAL1_Standard.glb` with 43 clips. It supplies
  motion only; its mannequin is never added to the displayed scene.

Retargeting preserves the target's local limb translations rather than replacing
them with the mannequin's lengths. Rotation tracks apply the target/source local
rest-quaternion offset; copying the source rotations directly tipped the head
and feet. Pelvis translation scales by rest-position length.
The corresponding source `UAL1_Standard_RM.glb` has `Walk_Loop` root
translation from `(0,0,0)` to `(0,0,1.2999999523162842)` over 1.333333333 seconds.
Travel speed uses that 1.30 m stride, scaled by the target/source left-leg lengths
and the displayed character scale. This is a calibration, not proof of perfect
foot contact on every retargeted frame; inspect the actual walk.

## Painted additions

`home-fabric.png` and `foliage.png` use Codex's built-in image-generation tool.
No exact model identifier was returned. Prompts are in `prompts.md`.
The fabric is a generated edit of the creator's `T_Peasant_BaseColor.png`, with
the UV layout requested unchanged; it replaces that map in the runtime only.
The foliage uses `assets/plates/home_twilight/plate.png` as its style reference.
Both are preserved as generated, including foliage alpha. Wings reuse the
painted pieces from `assets/character/rose/atlas.png` on torso-attached planes.
The crown is simple 3D decoration, not an authored final botanical accessory.

## Remaining character work

The trial has no facial blendshapes, facial expression clips, authored flight,
petal dress, cloth simulation or collision-aware furniture interaction. Its two
outfits prove a shared rig; they do not establish a finished fairy wardrobe.
The static room plate plus animated foreground foliage, motes and lamp overlay
is only the first environment layer, not a complete depth/occlusion model.

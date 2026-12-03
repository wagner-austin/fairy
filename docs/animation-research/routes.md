# Routes compared

**Historical comparison, November 27.** The current choice is a stop-motion fairy with
layered 2D scenery (`docs/PLAN.md`). Routes A and B are cancelled; the unfinished route C
work is recorded in `route-c.md`. Prices, capabilities and hardware observations below
are the captured research's claims, not fresh measurements or an authorization to run
the retired routes.

Every capability claim below is pinned in the tech-wiki hub `character-animation-pipelines`
(tech-wiki `800ce81`), one page per captured primary source; the page slug is given in
brackets. Claims marked *measured* were measured on moonstone for this report (see
`runtime.md`). Nothing here is a commitment to a library.

## The candidates

| Candidate | Licence and cost | Runtime format and player | Hardware | Headless automation | Fit for this fairy |
| --- | --- | --- | --- | --- | --- |
| Spine Professional | $379 per named person; Essential ($69) cannot save meshes, deformation or weights [spine-professional-licence-gates-meshes-and-weights] | JSON or binary skeleton plus atlas; runtimes ship only under an editor licence [spine-runtimes-need-an-editor-licence] | Editor needs OpenGL 2.0; Linux build exists | CLI exports data headless; images and video need a display [spine-cli-exports-headless-except-images-and-video] | Capable, but a vendor licence sits in the playback path |
| Live2D Cubism | FREE capped at one 2048 px texture, 100 ArtMeshes, 30 parameters; PRO needed for this rig [live2d-cubism-free-version-limits] | `.moc3`; Web Framework open, Cubism Core proprietary [live2d-cubism-web-sdk-licence-split] | Editor on Windows and macOS only [live2d-cubism-editor-ships-for-windows-and-macos] | None documented | Poor: manual desktop authoring, proprietary core |
| Inochi2D | BSD-2-Clause [inochi2d-open-puppet-standard-and-runtimes] | `inx`/`inp`; C FFI, WebAssembly, Godot binding | Aarch64 with NEON, 1 GB | Library only; editor in development | Useful as a reference model, risky as a dependency |
| Godot 2D skeletons | Godot's licence, no seat | Scene with Polygon2D, Bone2D, painted weights [godot-2d-skeletons-polygon2d-bone-weights]; web export is WebGL 2.0 WebAssembly [godot-web-export-needs-webgl2-compatibility] | Compatibility renderer | `--headless --export-release`, `--write-movie` [godot-headless-export-from-the-command-line] | Good authoring tool; a second engine at runtime is unnecessary |
| Blender + COA Tools 2 | GPL-3.0 add-on [coa-tools2-blender-cutout-rigging] | No runtime format named; needs our exporter | Blender 5.1 | `blender -b --python` (precedent: Rabbit lion walk) | Good authoring tool, matches existing Blender precedent |
| PixiJS `MeshSimple` (internal rig) | MIT, already in the app | Our own JSON of bones, weights, meshes | CPU skinning: 5,000 vertices 0.39 ms per frame on moonstone (*measured*) [pixi-meshsimple-cpu-vertex-updates] | Fully scriptable, deterministic | Best runtime fit: no new engine, no licence |
| Wan2.2-Animate-14B | Apache 2.0 [wan22-animate-modes-commands-and-licence] | Generates a video | No Animate VRAM figure; other 14B models say 80 GB | Scripted preprocess and generate, seed argument | Offline only; no control for wings, skirt or approved end face |
| Wan-Animate-2 | Apache 2.0, weights released 2026-08-07 [wan-animate-2-weights-need-multi-gpu] | Generates a video, no skeleton [wan-animate-2-end-to-end-driving-video] | Card reports 8x A800 (720P), 2x A800 (480P) | Scripted | Needs rented multi-GPU; claims cartoon targets |
| DWPose | Apache-2.0 code [dwpose-whole-body-pose-models] | Keypoints | ONNX, CPU or GPU | Scriptable | For driving footage only; not used by official Wan preprocessing [wan22-animate-preprocessing-uses-vitpose-and-yolo] |
| Gemini image editing | Hosted API; SynthID on every image [gemini-image-models-references-and-editing-limits] | Still images, no alpha | Hosted | Scriptable, already in `fairy_art` | Strong for key poses and layers; no seed, edits by instruction |
| EbSynth / keyframe propagation | Public-domain code, PatchMatch patent notice [ebsynth-guided-patch-synthesis-cli] | Frames | GPU or CPU; 9 s per megapixel frame on a GTX 1070 [stylizing-video-by-example-keyframe-propagation] | CLI, deterministic | Demonstrated on watercolor; one keyframe for in-plane motion |
| BiRefNet / SAM 2 | MIT / Apache 2.0 [birefnet-matting-models-and-inference-cost] [sam2-video-mask-propagation] | Alpha mattes / binary mask tracks | 3.5 GB FP16 / A100-class FPS figures | Scriptable | Required by every route that starts from generated pixels |

## The three routes against the brief

| Brief requirement | A: layered mesh rig | B: pose-driven video | C: hybrid |
| --- | --- | --- | --- |
| Exact visual identity of the scene | Same painted pixels, deformed; risk is stretching | Every frame regenerated; identity drift must be measured per frame | Painted keyframes propagated as patches; drift bounded by keyframes |
| Graceful ballet motion | From CMU subject 5 joint angles retargeted to 2D bones [cmu-mocap-subject-5-ballet-vocabulary] | From the CMU mpg video as driving footage | Rig drives guides; painted key poses at the ballet extremes |
| Independent blink, breath, gaze, hair, wings | Native: each is a channel on its own bones or meshes | Not separable: one baked clip | Per-layer propagation, composited live |
| Head turn ending on the approved frontal face | Approved face is the rig's rest drawing | No control signal for the end face [wan-animate-skeleton-face-adapters-and-segments] | Approved face is the last keyframe |
| Outfit swap with the same motion | Swap textures on the same mesh where silhouettes match; new mesh where they do not | Regenerate every clip | Re-propagate from new keyframes over the same guides |
| Interactive and interruptible | Yes | Only between clips | Yes, between clips and on live channels |
| Runtime generative inference | None | None at runtime, heavy offline | None at runtime |
| Licence exposure | None (MIT, CC0 motion) | Apache 2.0 weights | Patent notice on PatchMatch to check |
| Pi cost | CPU skinning, measured cheap | Video decode, measured cheap for one film | Pre-rendered layers plus live channels |

## What no route solves alone

Hidden regions: a turning head or a lifted arm reveals pixels no single painting holds, so every
route needs the asset contract's overlap and inpainting rule (`asset-contract.md`). Cloth and long
hair change silhouette with motion; a rig handles this only with extra meshes or authored
frames, and propagation flags it as its weakest case [stylizing-video-by-example-keyframe-propagation].
Pose accuracy and aesthetic quality are separate measurements: a skeleton that matches a dancer
can still look wooden, and a beautiful generated clip can still slide its feet.

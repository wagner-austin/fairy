# Route C: painted key poses, filled in, composited (board task b80db936)

## The operator's ruling, and what it changed

On 2026-11-27, after viewing the storybook scene at fairy `eab27f8` on his phone, the operator
said: "well i like the look rn a lot. and i dont want like us moving the limbs manually. i like
the watercolor seamless animstion" (ruling `2116f4f4`, recorded on this task).

- **Route A is cancelled** (board task `51e841c5`). It was a hand-authored mesh rig whose
  deformations are posed by hand, which is what he ruled out.
- **Route C keeps the storybook's own technique** (`inventory.md`, the storybook section): one
  unchanged seated body painting, generated painted layers blended over it, and a pre-rendered
  watercolor film behind. Route C gives that technique more moments. It does not replace it.
- **Every key pose is a generated painting** made from the approved art by image editing. None is
  posed in Blender or a rig. That drops the plan in `README.md`, written before the ruling, of
  taking route C's motion guides from route A's rig.

## The first gesture: a seated yawn

The approved storybook master, the top-left 512 by 512 cell of
`app/static/storybook/expressions.png`, is the rest key and is kept byte for byte. The yawn needs
one new key, its peak.

| Key | File | How it was made |
| --- | --- | --- |
| Rest | `app/static/storybook/expressions.png`, cell 0 | The approved master (`provenance.json`, `expressions`) |
| Peak | `animations/seated-yawn/keys/yawn-peak/master.jpg` (1024 by 1024, sha256 `7cfb0d34...`) | One `gemini-3-pro-image` edit of the master on white, through `make paint` on demure at 2026-11-27T22:45Z; prompt and input pinned in its `asset.json` |

The manifest is `animations/seated-yawn/animation.json`. `make check` in `art/` validates it,
together with the key's record, on every run.

**What the peak shows, judged by eye beside the master.** It is the same girl in the same
watercolor style. The dress, legs, feet, hair mass and back line sit almost where they do in the
master. Her eyes close, her mouth opens, the far hand covers it and her head tips back slightly.
The arm folded on her knees in the master now drapes over the knee with the hand hanging past it.
The operator viewed both on his phone and approved the pose ("looks good !", 2026-11-27).

## Next steps

1. **Register the peak to the master.** Fit the peak's scale and offset to the master on the
   regions that did not change (dress, legs, feet), then measure the residual there.
2. **Keep the master's pixels wherever the yawn does not change them.** Take only the head, the
   lifted hand and the draped arm from the peak, through a feathered mask, so the body stays the
   master's. This is the same rule the storybook's head turns follow (`docs/2D_STUDY.md`).
3. **Fill in the frames from rest to peak and back.** Two drawings with a large arm motion between
   them need an in-between method that understands motion. A crossfade or optical-flow morph
   ghosts the arm. The candidates are generative first-and-last-frame interpolation models and
   guided patch synthesis (EbSynth) over a generated motion guide. Each needs its licence, its
   memory on demure's shared 24 GB card and its output checked from primary sources before it is
   run. That reading is not done yet.
4. **Composite over `environment.webm`** and review side by side with the current scene, measured
   as `experiments.md` sets out: loop seam, end-frame identity against the master, flicker and
   layer seams.

## Unverified

- The registration error of the peak against the master has not been measured; "almost where they
  do" above is a visual judgment.
- No in-between method has been run, so whether any of them keeps the watercolor texture through
  the arm's motion is unknown.
- The peak was judged at phone size. It has not been composited over the scene.

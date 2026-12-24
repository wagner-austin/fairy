# The cat's private inputs

The cat is built from two files that are not in this repository. They were made
from private pictures, so they stay on the operator's machines, readable by the
owner only. The code finds them through the environment and refuses to build
when one is missing or its SHA-256 differs from the value pinned in the module.

| Variable | File | Pinned in | Holds |
| --- | --- | --- | --- |
| `CAT_SCULPT` | `sculpt.npz` | `art/blender/cat_sculpt.py` | vertices `v` in metres and triangles `f` of one closed skin |
| `CAT_TONES` | `tones.npz` | `art/blender/cat_markings.py` | places `at` on the standing cat, one correction to the darkness of the coat each in `change`, and the `reach` of a place in metres |

## How they were made

- `sculpt.npz`: a body and a mirrored head from
  [Hunyuan3D-2mv](https://huggingface.co/tencent/Hunyuan3D-2mv), fused into one
  skin. The model and its output fall under the
  [Tencent Hunyuan 3D 2.0 Community License](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE),
  which does not cover the European Union, the United Kingdom or South Korea.
- `tones.npz`: renders of four sides compared with the matching pictures at a
  few hundred places one to two centimetres apart, repeated until they agree.

`art/blender/cat_sculpt.py` trims the sculpt to its final proportions and takes
off its ears. Ears, lids, eyes, nose leather, whiskers, coat and markings are
the project's own work.

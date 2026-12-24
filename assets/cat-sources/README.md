# Emma's anatomy sources

Two sculpts published by their own authors under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) give Emma her
anatomy. Any picture or clip of her must carry the credit line below. These
files are inputs for Blender and stay out of the web runtime.

> Emma's anatomy is adapted from "Cat Practice Sculpt" by besdue and
> "Sphynx Cat" by glcalde, both CC BY 4.0.

| File | Source | Author |
| --- | --- | --- |
| `body.npz` | [Cat Practice Sculpt](https://sketchfab.com/3d-models/c87a3b2240714d9b92b29e33c8d45011) | besdue |
| `head.npz` | [Sphynx Cat](https://sketchfab.com/3d-models/bf5a8c7e6935457882f5e9a5dadd0ecf) | glcalde |

## What was changed

Each archive holds vertices `v` in metres and triangles `f`. The body was
scaled to an adult cat (0.335) and reduced to 90,000 faces. The head was scaled
by 0.0235, limited to 60,000 faces and stored with the centers and radii of its
two eyeballs in `eyes`. Textures, materials and stands were left out.

`art/blender/cat_anatomy.py` makes the larger changes when it builds Emma: it
trims the ears, fills the cheeks, slims the neck and paws, poses the body
curled, sets the head on the neck and joins everything into one skin. Coat,
markings, eyes and whiskers are the project's own work.

Verify the files from the repository root with
`sha256sum -c assets/cat-sources/sources.sha256`.

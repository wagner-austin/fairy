# Room sources

Inputs of Emma's living room. Only the Blender studio reads them. They stay out
of the web runtime. Everything else in the room is modelled by the `cat_*`
modules under `art/blender`.

## Models and materials

[Poly Haven](https://polyhaven.com/license) releases these assets under CC0.
The plants are the 2K glTF packages with their own textures. Each material is a
diffuse, a roughness and an OpenGL normal map as JPEG, which the room tints.

- [potted plant 02](https://polyhaven.com/a/potted_plant_02), 2K
- [anthurium botany 01](https://polyhaven.com/a/anthurium_botany_01), 2K
- [wood table](https://polyhaven.com/a/wood_table), 2K
- [wooden floor 02](https://polyhaven.com/a/wooden_floor_02), 2K
- [painted plaster wall](https://polyhaven.com/a/painted_plaster_wall), 1K
- [rough linen](https://polyhaven.com/a/rough_linen), 1K

## Prints

The collection API of the Art Institute of Chicago reports
`is_public_domain=true` for each work. The files are the museum's IIIF
reproductions, 843 pixels wide, named by object number.

- [16568](https://www.artic.edu/artworks/16568), Water Lilies, Claude Monet
- [28560](https://www.artic.edu/artworks/28560), The Bedroom, Vincent van Gogh
- [14586](https://www.artic.edu/artworks/14586), The Poet's Garden, Vincent van
  Gogh
- [51719](https://www.artic.edu/artworks/51719), Winter: Cat on a Cushion,
  Théophile-Alexandre Pierre Steinlen
- [109314](https://www.artic.edu/artworks/109314), Fishing in Spring, the Pont
  de Clichy, Vincent van Gogh

## Settled cloth

`settled.npz` holds the points of the throw and the curtains after Blender's
cloth solver has let them fall. Solve them again after changing a cloth or what
it lies on. From the repository root with Blender 5.0.1:

```bash
blender -b --factory-startup --python-exit-code 1 --python art/blender/cat_cloth.py -- --out assets/room-sources/settled.npz
```

Verify every file from the repository root with
`sha256sum -c assets/room-sources/sources.sha256`.

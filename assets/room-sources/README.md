# Window seat sources

These inputs are for the Blender room only. The render packs its texture maps.
They are excluded from the web runtime. The modeler's procedural geometry covers
the chair, window, lamp, woodwork, picture frames, sofa, throw, cushions, rug,
perch, scratching post, table, books and drinkware.

## Models and materials

[Poly Haven](https://polyhaven.com/license) releases these assets under CC0.
Models use the 1K glTF package and original dependencies. The texture sets use
1K JPEG diffuse, roughness and OpenGL normal maps. The room tints the diffuse
maps in Blender. Source keys match the [catalog](https://api.polyhaven.com/).

- [potted plant 01](https://polyhaven.com/a/potted_plant_01)
- [potted plant 02](https://polyhaven.com/a/potted_plant_02)
- [potted plant 04](https://polyhaven.com/a/potted_plant_04)
- [wood table](https://polyhaven.com/a/wood_table)
- [wooden floor 02](https://polyhaven.com/a/wooden_floor_02)
- [rough linen](https://polyhaven.com/a/rough_linen)
- [wool boucle](https://polyhaven.com/a/wool_boucle)
- [quatrefoil jacquard fabric](https://polyhaven.com/a/quatrefoil_jacquard_fabric)

## Prints

The Art Institute of Chicago collection API reports `is_public_domain=true`
for each of these works. Each JPEG is the museum's 843-pixel-wide IIIF
reproduction. Use the numeric object ID as the filename.

- [Water Lilies](https://www.artic.edu/artworks/16568) by Claude Monet
- [Fishing in Spring, the Pont de Clichy](https://www.artic.edu/artworks/109314) by Vincent van Gogh
- [The Bedroom](https://www.artic.edu/artworks/28560) by Vincent van Gogh
- [A Sunday on La Grande Jatte](https://www.artic.edu/artworks/27992) by Georges Seurat

Verify the files from the repository root with
`sha256sum -c assets/room-sources/sources.sha256`.

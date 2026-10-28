# Hill-surface atlas

`build_hills_atlas.py` builds `hills_atlas.blend` and bakes
`ios/WebGame/img/ground_hill_atlas.jpg`. The canvas game keeps the existing
meadow pattern as the albedo on every grass tile and overlays one atlas cell
only where the tile has relief. Level ground, including a raised plateau with
four equal corners, never samples the atlas. There is no per-tile canvas or
per-frame bake.

Run from the repository root:

```sh
/opt/homebrew/bin/blender -b -P art/source/ground/hills/build_hills_atlas.py
```

## Atlas

The sheet is 2034 x 2034 px, 18 rows x 18 columns of slots:

- slot: 113 x 113 px
- content cell: 101 x 101 px, with a 6 px gutter on every side
- 81 ordered corner-height keys: `h00 + 3*h10 + 9*h11 + 27*h01`
- 4 phases per key, in `phase = x % 2 + 2 * (y % 2)` order
- cell index = `phase * 81 + key`

The slot holding a cell is `row = floor(cell / 18)`,
`column = cell % 18`. Each sampled cell starts 6 px inside its slot. The
renderer constants are the same values: `HILL_ATLAS = {cell: 101, gutter: 6,
slot: 113, cols: 18, keys: 81}`. The renderer clips a roughly 1 px-padded
fractional diamond and samples the 101 px content with a 3% overscan; it never
samples the dark gutter.

The four phases retain the renderer's atlas layout. The cell pixels are a
neutral grayscale lighting mask: sRGB 50% is unchanged by soft-light, and the
game's existing `ground_grass_a/b` texture remains the complete base albedo.
Relief is encoded as a continuous luminance gradient from slope direction and
shared corner height, without baked grass texture or per-tile hue shifts.

Each scene patch is a 16 x 16 subdivided height field with its corner heights
from the key. Lighting is rendered top-down in one orthographic
pass with Standard colour management. Border vertices use a canonical normal
derived only from the two heights of the shared edge, so neighbouring keys
interpolate the same shade along that edge. That canonical normal is feathered
into the patch normal over the outer 0.30 of each tile, avoiding a hard
lighting band while keeping the shared edge exact. The absolute-height tint
fades to neutral at tile borders, while directional shading follows the
shared edge normal. This avoids a luminance step against unshaded level tiles
without interrupting continuous slope light. Interior vertices combine
directional response with absolute height, so the toe darkens and the crest
lifts without a per-tile tint. Mesh vertices sit exactly on the content
boundary. At a four-tile corner the bake
uses the flat normal, the only normal all four cells can agree on from their
own corner heights.

The game does not quantise its rendered silhouette: it still clips the exact
fractional four-corner diamond. The 81 keys choose the bake; the path preserves
the smooth surface geometry. The renderer overlays the neutral mask with
`soft-light` at 0.9 alpha on top of the unchanged meadow fill, so the shoulder
gains directional relief without changing the grass material. The atlas is
sampled only when at least one corner residual is non-zero, so the number of
atlas draws is the number of visible shoulder tiles, not the whole map.

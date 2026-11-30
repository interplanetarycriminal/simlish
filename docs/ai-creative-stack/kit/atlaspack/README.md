# atlaspack

Packs the textures of several materials into one shared layout, remaps the UVs, merges the primitives and writes a new GLB. Then `verify` compares the two files triangle by triangle, mip by mip and picture by picture, without looking at the packer's records.

**Stands in for:** [Material Combiner](../../docs/repositories/material-combiner.md). It packs base color, normal, occlusion-roughness-metallic and emissive together, keeps alpha modes apart, and proves the result. It works on glTF files, not inside Blender. What Material Combiner has and this does not: reading Blender shader node trees (Principled, MToon, XPS), choosing materials in a panel, and a wider set of size modes.

![The proof sheet: before, after and the difference times 16 in four views, with the atlases below](out/proof.png)

## What it does

- **One layout for all channels.** Each material gets a cell the size of its largest texture, trimmed to the texels its UVs use. The cell sits at the same place in every atlas. Occlusion, roughness and metallic share one image (R, G, B).
- **Alpha groups stay apart.** Materials are grouped by alpha mode, cutoff, sidedness, unlit and emissive strength. A group of one is left alone: there is nothing to combine.
- **Tiling UVs are your choice, and the report says which.** `--tiling refuse` (the default) leaves the material out and gives the reason. `--tiling bake` repeats the texture into the cell, up to `--max-repeats`. Islands that sit whole tiles away are shifted home for free. Repeat, mirror and clamp wraps are all followed.
- **Padding and dilation.** Cells are aligned to 2^mips texels (16 by default) with that much gutter. The texels that bilinear filtering can read are real. Everything beyond is filled from the nearest used texel.
- **Exact where it can be.** When texels line up, they are copied byte for byte. Otherwise color is filtered in linear light, and normals are filtered as stored and renormalized. Normal maps are never put through the sRGB curve. Factors, normal scale and occlusion strength are baked in.
- **Merging.** Primitives of one mesh that end on the same atlas become one. Skins, clips, sockets and nodes are untouched.
- **Left alone, with a reason:** other material extensions, textures on different UV sets or with different transforms, mixed wrap modes, variants, morphed UVs, undecodable images.

## Use

```sh
python atlaspack.py pack   hero.glb --out hero_atlas.glb --tiling bake --report pack.json
python atlaspack.py verify hero.glb hero_atlas.glb --sheet proof.png --report proof.json
```

Exit codes: 0 pass, 1 fail, 2 needs review (nothing to pack, or a check not run), 3 bad input. Needs [charbudget](../charbudget/README.md) beside it. [compare.html](compare.html) renders one GLB in three.js with a fixed camera; the test uses it.

`verify` pairs every triangle of the new file with the old one by node and position, then checks:

| Check | What it does |
| --- | --- |
| `triangles_kept`, `skin_and_clips_kept`, `alpha_groups` | Nothing lost, weights and clips equal, alpha mode, cutoff and sidedness equal per triangle |
| `sampling_*` | Base color, alpha, roughness, metallic, occlusion, emissive (8-bit steps) and normal (degrees) at random points, corners and edges of every triangle |
| `cells_disjoint`, `atlas_uvs_in_range` | No texel claimed by two source materials |
| `mip_bleed` | Each mip of the atlas against each material alone on the sheet, spread to fill it. It names the first level that bleeds |
| `texel_density` | Median density per source material, after over before |
| `images` | Six views and two distant ones from both files, rendered by the kit's rasterizer: mean difference, 99.9th percentile, SSIM |

## Test

```sh
python test.py
```

The test packs the lamplighter with tiling refused and baked, packs a stall of 19 boxes that are each a different packing problem, compares atlas bytes with the source images, plants 18 defects, and renders the files again in Three.js r187 (headless Chrome, software WebGL). Result on 2026-11-30: **pass, 47 of 47 checks in 453 s** on a busy machine.

| Lamplighter | Source | Tiling refused | Tiling baked |
| --- | --- | --- | --- |
| Materials | 7 | 4 | 3 |
| Primitives (Three.js draw calls on the test page) | 8 (8) | 5 (5) | 4 (4) |
| Images | 20 | 11 | 8 |
| Texture memory, RGBA8 with mips (estimate) | 7.98 MiB | 9.33 MiB | 32.9 MiB |
| Atlas | | 288 x 736, 70 percent used | 1056 x 1344, 84 percent used |
| Sampling, 99.9th percentile | | color 0.49 of an 8-bit step, normal 0.32 degrees | pass |
| Texel density, after over before | | 1.000 for every material | 1.000 |

- **Memory went up, both times.** The emissive atlas is the full sheet for two small glowing parts, and padding is not free. Baking the tunic's 4 x 4 repeats costs 4.1 times the source. The draw saving is real: 8 to 5. The stall shows the other side: 19 materials became 7, but its boxes are separate meshes, so 21 primitives became 20, and its small textures grew from 0.55 to 2.59 MiB.
- **Renders:** eight views, worst mean difference 0.016 of 255, worst 99.9th percentile 3, SSIM at least 0.9999. Three.js: worst mean 0.24, worst 99.9th percentile 16 (highlights on bronze), against 177 for a file with its normal map put through the sRGB curve.
- **Copies are exact:** mask and ember cells equal the source textures byte for byte. The baked tunic normals stay within 0.33 degrees of the linear source with its 0.8 scale.
- **Mip bleed is a cliff.** With 16 px of padding the worst error is 0.21 steps through mip 4 (0.05 at mip 5) and 164 at mip 6. With 2 px it is 118 at mip 3. One power of two of padding buys one clean level.
- **The stall:** 12 of 19 materials packed with tiling refused, 15 with it baked, every one for the reason the test expects. MASK 0.5, MASK 0.2 and BLEND never mix. A second UV set survives.
- **Defects caught:** padding 0 and 2, UVs wrapped into 0..1 without baking, half a texel off, flipped V, normals as sRGB, ORM channels swapped, a factor not baked, black gutters, a half-size atlas, the wrong cell, lost emissive, occlusion or normal map, MASK made opaque, lost triangles, changed weights, UVs outside the sheet.

## Limits

- **Fewer draws, often more memory.** Every channel gets the full sheet, even if two small materials use it. Read the numbers before you ship an atlas.
- **Padding protects a number of mips, not all of them.** glTF cannot cap the mip level. Limit it in the engine, or accept bleeding in the distance from the level the report names.
- **Sizes are multiples of 16, not powers of two**, unless you pass `--pot`.
- **The atlas UVs go into `TEXCOORD_0`.** Other UV sets travel along. If a material reads its textures from set 1, its old set 0 is replaced.
- **No rotation of cells**, so tangents stay valid. Occupancy suffers a little.
- **Merging stays inside one mesh.** Two skinned meshes with one skin remain two draws.
- **Rest-pose renders.** Both files are drawn in the rest pose.
- **MASK coverage in the distance** is not preserved across mips beyond what the source does.
- **Draw calls are estimates**, except the three.js counts in the test, which are that page's own counters.

# charbudget

A census of a game character against a target budget. It reads a GLB or glTF with its own parser and reports what was delivered, check by check, as PASS, FAIL, UNKNOWN or N/A. What a file cannot answer stays `null`.

**Stands in for:** no single reference. It does the delivery accounting that the V9 and V10 manuals ask for around [glTF-Blender-IO](../../docs/repositories/gltf-blender-io.md), [GameRig](../../docs/repositories/gamerig.md) and [UniRig](../../docs/repositories/unirig.md): before and after numbers, a skin check, clips, sockets and event markers. It does not export, rig, repair or profile anything. It is not the Khronos glTF validator either: it checks what a character needs, not every rule of the specification.

![The evidence sheet: the character lit, by texel density and by influences, its UV layouts with overlap in red, the facts, and every check](out/sheet.png)

## What it reports

| Area | Measured |
| --- | --- |
| File | Parse problems, missing or compressed data, size, hash, extensions |
| Geometry | Triangles and vertices, unique and as drawn, against an optional high-resolution source. Primitives, degenerate triangles, unused vertices, indices out of range, NaN positions, morph targets, buffer bytes |
| Dimensions | World bounds of the rest pose with skins applied |
| Draws | An **estimate** per pass (depth, shadow, opaque, mask, transparent) with its basis written beside it. `measured_draw_calls` is always `null` here |
| Materials | Slots in use, unused, identical duplicates, alpha modes, double-sided, extensions |
| Textures | Count, dimensions, roles, color-space conflicts, decode errors, and GPU memory with a full mip chain as RGBA8, BC1, BC3, BC4, BC5, BC7, ETC2, ASTC 4x4, 6x6 and 8x8, plus a per-role BC mix |
| UVs | Sets present and sets the textures need, range, overlap and mirrored overlap per material at 1024 px, texel density (median, 5th and 95th percentile, spread, per material) |
| Skin | Joints total and deforming, joints per primitive, influences per vertex, weight sums, unweighted vertices, bad joint indices, negative or repeated influences, inverse bind matrices against the rest pose, skeleton tree |
| Clips | Duration, keys, sampling, frame rate, interpolation, which channels move, clips that move nothing visible, loop closure, broken keys |
| Sockets, events | Named nodes with parent, place, turn and scale. Event times inside their clip, sockets that exist, effects that start and never stop, explicit time units |
| Root motion | Travel of the root joint and of the first deforming joint, evaluated from the clip, so motion baked onto the hips shows up |

Weights are read across every `JOINTS_n` set. A joint counts as deforming when some vertex gives it weight. Inverse bind matrices are tested by the displacement they cause at rest, at each joint and at three points around it, so a pure rotation error is caught too.

## Use

```sh
python charbudget.py check hero.glb --budget budget.json --events events.json --source hero_high.glb --out report.json --sheet sheet.png
python charbudget.py compare before.glb after.glb --budget budget.json [--allow joints,clips]
python charbudget.py census hero.glb --out census.json
```

[budget.example.json](budget.example.json) shows every budget key and [events.example.json](events.example.json) the event manifest. A limit you leave out is N/A, with the measured value still reported. `required_checks` narrows which checks decide the verdict. Exit codes: 0 pass, 1 fail, 2 a required check is unknown, 3 bad input.

Frame time, real draw calls and skinning cost need an engine. Put limits for them under `runtime` and they stay `null` and UNKNOWN until you pass `--measurements engine.json` with `device`, `tool` and `metrics`. A file without a device and tool is ignored. Supplied numbers are labeled as supplied.

`compare` prints every metric before and after, then checks that joints, clips and their lengths, named nodes and dimensions survived, that no check regressed, and that the result meets the budget.

## The parts

- `gltfio.py`: glTF 2.0 reader and writer, animation sampling, skinning. springbake and atlaspack use it too.
- `softras.py`: the software rasterizer behind the pictures here and the image proofs in atlaspack.
- `lamplighter.py`: the test character, an original hooded lamplighter built from lofts: 7,588 triangles, 63 joints (58 deforming, 35 in the cloak), 7 materials, 20 textures, 6 clips, 4 sockets. `--detail 3` gives the 72,180-triangle source.

## Test

```sh
python test.py
```

The test packs parser fixtures by hand, checks measurements against closed forms and a second reader, plants 47 defects in the lamplighter, rewrites the clean file in five equivalent ways, and damages its JSON 40 times. Result on 2026-11-30: **pass, 97 of 97 checks in 182 s** on a busy machine. Windows 11, Python 3.14, numpy 2.5.1, trimesh 4.12.2, Blender 5.2 LTS.

| Property | Measured | Expected |
| --- | --- | --- |
| Texel density of a 2 x 1 m plane with a 256 px texture | 181.0193 px/m | 256 / sqrt(2) = 181.0193 |
| UV overlap of two strips | 0.1437 of the covered area | 1/7 = 0.1429 |
| Two rasterizers (spans, edge functions) on a jittered mesh | 168,100 texels once, 0 twice, identical | |
| Triangles, vertices, bounds | 7,588, 4,417 | trimesh agrees; Blender agrees on 7,588 triangles, 63 bones, 7 materials and all six clip lengths |
| Source against delivered | 72,180 to 7,588 (9.51x) | generator counts |
| Texture memory | 7.979 MiB RGBA8, 1.995 BC7, 0.912 ASTC 6x6, with mips | summed again from Pillow's sizes |
| Root motion of `walk_rm`, `turn`, `lift_off` | 1.25 m, 140 degrees, 0.90 m up | the generator's numbers |
| Inverse bind matrix moved by 5 cm | 0.0500 m on `forearm_L` | 0.05 m |

- **Clean file:** 46 PASS, nothing else. Equivalent rewrites (8-bit weights, interleaved buffers, sparse positions, cubic-spline keys, external `.gltf` with separate images) also pass.
- **Defects:** all 47 planted ones plus a missing external image failed the check they target, and no check outside the listed side effects. They cover weights, joints, matrices, geometry, textures, UVs, clips, root motion, sockets and events.
- **Unknown is not a pass:** a Draco primitive, an event manifest without time units, and a frame-time limit without a measurement each end in NEEDS_REVIEW (exit 2).
- **The three tools in a row:** springbake then atlaspack on the lamplighter. `compare` finds nothing lost, but two limits newly broken: the 736 px atlas against a 512 px texture limit, and 9,347 keyframes against 5,000 (the bake adds 109 keys on 41 bones). It exits 1, which is the point.
- **Damaged files:** 20 exit 1, 9 exit 2, 11 exit 3, no traceback.

Found while building it: a UV overlap test that multiplies edge functions from each triangle's own first corner can count a shared edge twice, so the rasterizer orders every edge's endpoints first. A Draco file first came back FAIL, because bounds and densities were computed from the parts that could be read; partial geometry is now UNKNOWN. And an unreferenced-vertex count per primitive flagged a clean file whose primitives share one vertex buffer, so it now counts per buffer.

## What it does not prove

- **Performance.** Draw counts are estimates and texture memory comes from dimensions. Engines batch, stream, resize and transcode.
- **Deformation quality.** Weights can sum to one and still look wrong. Look at the poses.
- **That overlap is wrong.** Mirrored and stacked UVs are often meant. The budget says which materials may overlap or tile. Overlap is counted at texel centers of a 1024 px grid, so islands closer than about half a texel can be missed.
- **Texture quality.** It does not judge compression artifacts or normal map handedness.
- **Compressed geometry.** Draco and meshopt data are not decoded. Those checks are UNKNOWN.
- **Morph and material animation.** Weight channels are counted as motion. Other `KHR_animation_pointer` targets are not followed.
- **Skins whose rest pose is meant to differ from the bind pose** fail the matrix check unless `ibm.allow_rest_pose_differs` is set.

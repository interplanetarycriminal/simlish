# treeforge

Grows trees from a species, a season and a seed, and proves what it made. Same seed, same bytes. One GLB holds three levels of detail and an impostor card. The wind is a function of time, so a tree plays live and renders to film from one shader.

It stands in for **EZ-Tree** (dgreenheck/ez-tree): procedural trees for Three.js with tunable presets and GLB export. It is our own code, from the published space colonization method and the glTF and PNG specifications. No upstream source was read.

![Hawthorn in spring, oak in summer, birch and poplar in autumn, pine and hawthorn in winter](out/species.jpg)

## Usage

```sh
node treeforge.mjs tree --species birch --seed 6 --season autumn --out out/birch.glb --report out/birch.json
node treeforge.mjs forest --species oak --seed 4 --count 120 --area -20,-20,20,20 --spacing 2.6 --out out/forest.json --glb out/forest.glb
node treeforge.mjs list
```

Exit 0 written and inside its budget, 1 a budget failed, 2 a check is unknown, 3 bad input. `--budget file.json` replaces limits, `--overrides file.json` changes a preset (one level deep for `crown`, `leaf` and `bark`). `viewer.html` previews trees in a browser.

| Species | Seasons |
| --- | --- |
| hawthorn, oak, birch, poplar (space colonization), pine (whorls) | spring (blossom on hawthorn), summer, autumn, winter (bare, snow on faces that look up; the pine keeps its needles) |

In Three.js, skip the file and grow the tree on the page:

```js
import { makeTree } from './lib/tree.mjs';
import { buildLevel, windUniforms } from './lib/three-tree.mjs';
const tree = makeTree({ species: 'hawthorn', seed: 11, season: 'autumn' }), wind = windUniforms(THREE);
scene.add(buildLevel(THREE, tree, tree.levels[0], wind, { root: [x, z] }));   // or { instances: [...] } for a forest
wind.set({ dir: [1, 0], base: 0.1, gusts: [{ at: 2, rise: 0.6, hold: 1, fall: 2, gain: 0.6 }], speed: 9 }, t);   // once per frame
```

## How it works

| Part | Method |
| --- | --- |
| Skeleton | Attraction points fill rounded clumps inside a crown profile. Twigs grow toward them, with upward tropism, jitter, and a rising angle where limbs leave the trunk. Kinks are relaxed and long limbs sag |
| Radii | Pipe model: `r^n` of a limb is the sum over its children plus a little per metre of wood |
| Wood | One closed surface. A branch opens a hole of 4, 6 or 8 edges in its parent's wall and goes on from that loop, so there are no intersecting tubes and nothing can come loose |
| Leaves | Cards with drawn sprigs, rooted on the centerline of wood that exists at that level of detail. Normals point away from the foliage mass, shade drifts toward blue |
| Textures | Four sprigs in one atlas with bled alpha, tileable bark with a normal map, painted pixel by pixel |
| Levels | LOD0, LOD1, LOD2 and a crossed-card impostor with 8 baked views, linked with `MSFT_lod` and also as named scenes, because most loaders ignore that extension |
| Wind | `displace(p, _WIND, wind, t)` and the same in GLSL. `_WIND` is flex, limb phase, flutter and leaf phase. Gust fronts cross the ground at a speed. `loop` snaps every frequency to whole cycles. [Time contract](../../docs/contracts/time-contract.md) |
| Forests | Seeded scatter with spacing, exclusions, density and slope; `EXT_mesh_gpu_instancing` |

## What it does not do, compared with EZ-Tree

- Five presets and no live editing panel. EZ-Tree's point is tuning by eye in a UI.
- No photographed bark or leaf textures, no trellis or vine options.
- The impostor is two crossed cards. A renderer that wants the card nearest to its view angle has to use the atlas layout in the node's `extras`.
- Not compared in speed or looks: EZ-Tree was not run here.

## Test

```sh
node test.mjs
```

Result on 2026-11-30: **88 of 88 checks pass**, about 2.5 minutes on a busy PC (Node 24, Chrome 158 with software WebGL, trimesh 4.12). Needs jsDelivr for `three@0.187.0`. Everything is measured from the GLB bytes by the test's own reader, against closed forms, trimesh or Chrome.

| Check | Result over five species, two seeds each |
| --- | --- |
| Determinism | Two processes, same bytes. Another seed shares 0.7% of vertex positions |
| Wood | At all three levels: no boundary, non-manifold or flipped edge, one component, Euler characteristic 2, positive volume. trimesh agrees on the hawthorn: watertight, one body, same volume to 1e-6 m3 |
| Leaves | Every card's root is within 2 cm of bark or inside the wood, at every level |
| Growth | Pipe model holds to 1e-9, trunk tapers to its declared radius, median branching angle 46 to 55 degrees |
| Triangles | LOD0 13,838 to 25,830, LOD1 2,512 to 5,578, LOD2 458 to 1,960, impostor 4 |
| Canopy overdraw | 3.6 to 7.2 alpha-tested layers per covered pixel (limit 8), 11 to 23 counting discarded fragments. The counter gives exactly 5 for five stacked cards |
| Silhouette against LOD0 (IoU at 128 px) | LOD1 0.66 to 0.81, LOD2 0.60 to 0.75, impostor 0.91 to 0.97 in its baked views and 0.62 to 0.75 halfway between them |
| Wind | Shared vertices move together, the ground stays, a gust crosses 24 m in exactly distance over speed, a looped breeze closes to 1e-15 m, shader and JavaScript agree within 0.05 mm over 2,000 samples |
| In Chrome | Exported file loads with the same triangles and `_WIND` on every mesh; silhouettes match our rasterizer at 0.96 to 0.98 |
| Forest of 120 oaks | 2.61 m nearest (2.6 asked), 2 draw calls instanced against 240, same 199,200 triangles |

| Planted defect | Caught by |
| --- | --- |
| A missing triangle, a flipped triangle, a torn limb | Boundary edges, winding, closure |
| One card lifted 30 cm | That card alone is out of reach of the wood |
| A limb with its own wind phase at the joint | 419 mm tear |
| NaN vertex, too many triangles, too much overdraw, an impostor 60 cm off | Finite check, gates, silhouette |
| A missing measurement | UNKNOWN, never a pass |

Bugs the checks found while it was built: coarse levels anchored leaves on twigs they no longer had; the rasterizer counted pixels on shared edges twice, which put 5.08 layers into the closed-form five.

## Honest limits

- LOD1 and LOD2 are recognizably the same tree, not the same outline. Porous crowns lose overlap fast at 128 px. Use distance, not a silhouette threshold, to switch.
- Bytes are equal on one machine and Node version. `Math.sin` and zlib may differ elsewhere.
- Leaves are cards: close up they read as sprigs, not leaves, and a card seen edge on is a line.
- Self-intersection of the wood is not tested. Crowded forks can touch.
- Draw calls, triangles and layers are counted. No device frame rate was measured.
- Pipe-model trees, not botany: no buds, no light competition, no roots.

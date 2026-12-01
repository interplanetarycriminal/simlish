# EZ-Tree

Use for generating seeded procedural trees and bushes as Three.js meshes with levels of detail, tuning them in the browser app, and exporting a GLB or PNG.

> #159 · World building and environments · Source Q (world building, V16) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/dgreenheck/ez-tree)
- Verified 2026-11-30 against default branch `main` at [`dcf309bd86bd`](https://github.com/dgreenheck/ez-tree/commit/dcf309bd86bd521083d9c70f01f2de45fdc7c457).
- GitHub reports archive state **false** and a repository push at `2026-07-16T19:53:01Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/dgreenheck/ez-tree/blob/dcf309bd86bd521083d9c70f01f2de45fdc7c457/README.md)
- [CHANGELOG.md](https://github.com/dgreenheck/ez-tree/blob/dcf309bd86bd521083d9c70f01f2de45fdc7c457/CHANGELOG.md)
- [package.json](https://github.com/dgreenheck/ez-tree/blob/dcf309bd86bd521083d9c70f01f2de45fdc7c457/package.json)
- [rng.js](https://github.com/dgreenheck/ez-tree/blob/dcf309bd86bd521083d9c70f01f2de45fdc7c457/src/lib/rng.js)
- [LICENSE.md](https://github.com/dgreenheck/ez-tree/blob/dcf309bd86bd521083d9c70f01f2de45fdc7c457/src/app/public/textures/LICENSE.md)

## Runtime, hardware and setup

- **Type** JavaScript library and browser app (procedural trees for Three.js). Primary language JavaScript.
- **Platforms** Browser, Node (library).
- **Runtime** Three.js 0.167 or newer as a peer dependency (package.json). Published on npm as @dgreenheck/ez-tree, latest 1.1.0. The generateLODs and createGeometry functions are documented in the README and the 2.0.0 changelog entry at the pinned commit, while package.json still says 1.1.0 and 1.1.0 is the latest release.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** new Tree(); tree.options.seed, trunk, branch, leaves and bark settings; tree.loadPreset(name) (ash, aspen, oak, pine, bushes, trellis); tree.generate() or tree.generateLODs(levels); caller-supplied textures go in options.bark.maps and options.leaves.map.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | No hardware requirements are stated. The app shows live triangle and vertex counts. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm i @dgreenheck/ez-tree
# app from source:
npm install && npm run app
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | An options object or preset name, A numeric seed, Optional THREE.Texture instances for bark and leaves |
| Output | A Three.js group with branch and leaf meshes (and a THREE.LOD when generateLODs is used), From the app only: tree.glb, a ZIP of one GLB per LOD, and tree.png |
| Primary | Procedural geometry, 3D rendering |
| Supporting | Level design, Asset library |

Skip when you need low-poly stylized trees that match a flat-shaded kit: these are textured bark and alpha leaf cards with PBR materials. Consider the existing project toolchain. Complementary tools include [three-js](three-js.md), [react-three-fiber](react-three-fiber.md), [blosm](blosm.md).

Generation is split into a seeded skeleton pass and a meshing pass; the changelog says output for a seed is bit-identical to before the split. rng.js is a small multiply-with-carry generator seeded from options.seed and tree.js has no Math.random call, so the same seed and options give the same tree. GLB export lives in the demo app (src/app/ui.js, three's GLTFExporter), not in the library; if you generate LODs, exporting the tree includes every level.

- Skip when you need a forest in one draw call by default: each tree is its own mesh pair, and instancing or LOD handling is yours to build (createGeometry returns raw geometry for that).
- Skip when you expect LOD functions from npm: npm's latest release and the newest tag are 1.1.0 (checked 2026-11-30). The changelog dates a 2.0.0 entry with the LOD API 2026-07-16, but no 2.0.0 tag or package was published and package.json at the pinned commit still says 1.1.0. Pin the commit to use it.
- Skip when you need bundled textures from the pinned commit: it ships none, and a CDN serves its demo texture paths as Git LFS pointer text (npm 1.1.0 embeds five maps).

## Craft notes

- Seeds are deterministic: record seed, preset and every option change in the manifest and regenerate rather than storing meshes. Call generate() after every option change.
- generateLODs builds all levels from one skeleton so the silhouette stays the same: the defaults switch at 100 and 250 units with about 40 percent and 20 percent of the triangles. All levels share one bark and one leaf material, so wind animates every level.
- Leaf canopies are alpha cards, so canopy overdraw is the cost to test in a forest; the LOD levels enlarge and thin leaves (leafStride and leafScale) to hold coverage.
- Measured in fixtures/world-tools: store preset JSON, seed and build together. The same preset and seed give different trees in npm 1.1.0 and at the pinned commit (Oak Small 44.7 and 50.9 units tall).
- Measured: the leaf shader drops instanceMatrix, so instanced canopies stack on one spot. Adding "#ifdef USE_INSTANCING mvPosition = instanceMatrix * mvPosition; #endif" before the modelViewMatrix line in onBeforeCompile fixes it with 0 differing pixels.
- Measured: update(t) does nothing until the leaf shader has compiled. Render once, set the time, then keep the next frame, and repeat after every generate().
- Measured: indices are always 16-bit, so a tree with more than 65,535 leaf vertices is corrupted silently. One unit is not one meter: about 0.31 gives a 20 m oak.
- Measured: GLB export works with three's GLTFExporter on the tree group, before the first render. Wind is a shader, so no clip is exported.

## Examples

1. **Independent** Generate an Oak Medium with seed 12345, preview it with wind, and export tree.glb from the app.
2. **Combined** Proposed handoff: store preset, seed and options in a world manifest, generate trees at runtime with kit/treeforge or this library, and check the same seed gives the same triangle count and bounds twice.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. fixtures/world-tools: npm 1.1.0 (SHA-256 checked) and the pinned commit dcf309b (built by esm.sh) in headless Chrome 158. Seeds are byte-identical on repeat and in a fresh browser; all 16 presets match triangle counts derived from their parameters; the GLB round trip is exact; wind follows update(t). Instanced leaves collapse onto one spot without a one-line shader fix.

## Security, privacy and licensing

- A browser library with no install scripts of its own; the app build uses Vite and an optional Dockerfile. The demo app plays an ambience.mp3 and loads fonts from its own folder.
- No network calls were found in the library files read. The hosted app at eztree.dev is a third-party site.

**Software license** MIT (Copyright 2024 Daniel Greenheck). Bark textures in the demo app are CC0 from ambientCG, stored with Git LFS; leaf textures are under the project's own license (src/app/public/textures/LICENSE.md)..

**Commercial use** Code MIT. The demo app's bark textures are CC0 and its leaf textures follow the project license. The library itself bundles no textures since the 2.0.0 changelog entry, so your own textures carry your own terms. In the pinned tree the texture files are Git LFS pointers (about 131 bytes), so a plain clone without LFS has no images.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| seed | "Sets the initial value for random generation, ensuring consistent tree generation" (README.md) |
| determinism | "Output for a given seed is bit-identical to before" (CHANGELOG.md 2.0.0) |
| glb | exporter.parse(tree, resolve, reject, { binary: true }) downloads tree.glb (src/app/ui.js) |
| npm | npm view @dgreenheck/ez-tree: version 1.1.0, license MIT (checked 2026-11-30) |
| textures | "released under the Creative Commons CC0 1.0 Universal license" for bark (src/app/public/textures/LICENSE.md) |
| lfs | .gitattributes sends textures/**/*.jpg and *.png through git lfs |

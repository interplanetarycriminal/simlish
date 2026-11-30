# KayKit Furniture Bits

Use for furnishing stylized low-poly rooms from 53 ready-made models in glTF, FBX and OBJ that share one 1024 by 1024 gradient texture atlas.

> #154 · World building and environments · Source Q (world building, V16) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0)
- Verified 2026-11-30 against default branch `main` at [`96d5930a8dbd`](https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0/commit/96d5930a8dbdb363409bbc2d3341718b00e17c9c).
- GitHub reports archive state **false** and a repository push at `2023-09-16T10:37:06Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0/blob/96d5930a8dbdb363409bbc2d3341718b00e17c9c/README.md)
- [LICENSE.txt](https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0/blob/96d5930a8dbdb363409bbc2d3341718b00e17c9c/LICENSE.txt)
- [couch.gltf](https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0/blob/96d5930a8dbdb363409bbc2d3341718b00e17c9c/addons/kaykit_furniture_bits/Assets/gltf/couch.gltf)
- [Assets](https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0/tree/96d5930a8dbdb363409bbc2d3341718b00e17c9c/addons/kaykit_furniture_bits/Assets)

## Runtime, hardware and setup

- **Type** Asset pack (CC0 low-poly furniture).
- **Platforms** Unity, Godot, Unreal Engine, Roblox, Any glTF, FBX or OBJ importer.
- **Runtime** None. Files only. The glTF files reference external .bin and PNG files (furniturebits_texture.png), so keep each format folder intact.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** No settings. Pick one format folder per project.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
No installer. Clone or download the repository; the files sit under addons/kaykit_furniture_bits/Assets in folders gltf, fbx, fbx(unity), obj and texture.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Model files copied into a project |
| Output | 53 models per format: glTF (.gltf plus .bin), FBX (a general and a Unity folder), OBJ (plus .mtl), One shared 1024 by 1024 PNG atlas, Preview images contents.png and sample.png |
| Primary | Asset library |
| Supporting | Level design |

Skip when you need measured real-world furniture or realistic PBR: the pack is stylized low poly with one gradient atlas (metallic 0, roughness 0.5 in couch.gltf). Consider the existing project toolchain. Complementary tools include [three-js](three-js.md), [blender](blender.md), [godot](godot.md).

Pivots sit on the floor: couch.gltf spans x -1.5 to 1.5, y 0 to 1.22, z -0.75 to 0.85. The couch would be 3.0 m wide if one unit were a meter, so treat units as arbitrary and scale from one measured reference such as a door or a bed, then record that scale in the manifest.

- Skip when you need moving parts such as opening drawers: the glTF files checked hold one mesh node and no animation.
- Skip when you need doors, windows or walls: the 53 names are furniture, rugs, picture frames, plants, lamps, books and pillows.

## Craft notes

- All 53 models share one 1024 by 1024 gradient atlas, so a whole furnished room can use one material and one texture; the README says it can be downsampled to 128 by 128. Do not rewrite UVs when you rescale.
- The glTF files are split (separate .bin and PNG), not GLB. Copy the gltf folder as a unit, or repack to GLB before loading in a viewer that wants a single file.
- Names carry variants: _A and _B, _wood, _pillows, _decorated (couch and couch_pillows, shelf_B_large and shelf_B_large_decorated). Reference models by name in the manifest so a swap is one string.
- Measured in fixtures/world-tools: no single factor makes the pack human sized. Seats need about 0.9x, the table 0.74x, the bed 0.59 to 0.68x. Choose one look and keep it. The city pack is on a different scale: a chair needs about 0.21x to fit inside a city building.

## Examples

1. **Independent** Place a couch, rug, coffee table, floor lamp and two picture frames in a living room scene and render it in Three.js.
2. **Combined** Proposed handoff: list each prop in a world manifest with the model name, a measured scale and a collider box, load the gltf folder in the runtime and check pivots and floor contact.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. fixtures/world-tools: all 53 glTF files at 96d5930 load in three 0.187 on one atlas. The chair seat is 0.499 units high; tables, beds and lamps are oversized for meters.

## Security, privacy and licensing

- Static art files; the repository holds no scripts or installers. It does contain a Patreon.url Internet shortcut under addons/kaykit_furniture_bits, which you do not need to open.
- No network access or data collection in the files read.

**Software license** CC0 1.0 (LICENSE.txt reads "Creative Commons Zero, CC0"). GitHub shows NOASSERTION because LICENSE.txt is a notice, not the standard license text..

**Commercial use** CC0: free for personal, educational and commercial projects; credit to Kay Lousberg is requested, not required (LICENSE.txt). The repository holds the free 1.0 pack. The EXTRA and SOURCE versions sold on itch.io add content and are separate; their terms were not read.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "License: (Creative Commons Zero, CC0)" (LICENSE.txt) |
| count | "50+ Low poly optimized 3D models" (README.md); the tree lists 53 .gltf, 53 .obj and 106 .fbx (TREE.txt) |
| formats | "Included files are .OBJ, .FBX and .GLTF" (README.md) |
| atlas | "single gradient atlas texture (1024x1024)" (README.md) |
| extras | "By purchasing the extra version you get some additional content" (README.md) |

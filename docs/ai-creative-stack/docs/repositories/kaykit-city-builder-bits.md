# KayKit City Builder Bits

Use for assembling stylized city blocks from 41 low-poly models (8 buildings with and without a base tile, roads, cars, street furniture) in glTF, FBX and OBJ with one shared 1024 by 1024 atlas.

> #155 · World building and environments · Source Q (world building, V16) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0)
- Verified 2026-11-30 against default branch `main` at [`63976910ca04`](https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0/commit/63976910ca04d16f0fc531b9c614244be8128713).
- GitHub reports archive state **false** and a repository push at `2023-09-16T10:35:27Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0/blob/63976910ca04d16f0fc531b9c614244be8128713/README.md)
- [LICENSE.txt](https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0/blob/63976910ca04d16f0fc531b9c614244be8128713/LICENSE.txt)
- [road_straight.gltf](https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0/blob/63976910ca04d16f0fc531b9c614244be8128713/addons/kaykit_city_builder_bits/Assets/gltf/road_straight.gltf)
- [car_sedan.gltf](https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0/blob/63976910ca04d16f0fc531b9c614244be8128713/addons/kaykit_city_builder_bits/Assets/gltf/car_sedan.gltf)
- [Assets](https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0/tree/63976910ca04d16f0fc531b9c614244be8128713/addons/kaykit_city_builder_bits/Assets)

## Runtime, hardware and setup

- **Type** Asset pack (CC0 low-poly city kit).
- **Platforms** Unity, Godot, Unreal Engine, Roblox, Any glTF, FBX or OBJ importer.
- **Runtime** None. Files only. The glTF files reference external .bin and PNG files (citybits_texture.png), so keep each format folder intact.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** No settings. Pick one format folder per project.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
No installer. Clone or download the repository; files sit under addons/kaykit_city_builder_bits/Assets in folders gltf, fbx, fbx(unity), obj and texture.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Model files copied into a project |
| Output | 41 models in glTF (.gltf plus .bin) and FBX; 61 files in OBJ (41 plus 20 separate car wheel meshes), One shared 1024 by 1024 PNG atlas, Preview images contents.png and sample.png |
| Primary | Asset library, Level design |
| Supporting | Architecture |

Skip when you need real city data or a road network: the pack has six road pieces and no intersection logic, so a road graph and parcel rules are yours to write. Consider the existing project toolchain. Complementary tools include [three-js](three-js.md), [blender](blender.md), [godot](godot.md).

Tiles are 2 by 2 units: base.gltf and road_straight.gltf span x and z -1 to 1 and are 0.1 high, buildings have a 2 by 2 footprint, and the _withoutBase buildings start at y 0.1 so they need a base tile under them. Place on a 2-unit grid and record the unit-to-meter scale you choose.

- Skip when you need walkable interiors or sized-to-scale buildings: buildings are solid stylized blocks and a car is under one third of a road tile's width.
- Skip when you expect 32 models: the README says 32+, and the tree holds 41 per glTF and FBX folder.

## Craft notes

- The grid is 2 units: road tiles and base tiles are 2 by 2 and 0.1 high with the pivot at the center and floor, so adjacent tiles snap at multiples of 2 with no offset. Traffic lights and street lights have pivots at the pole base, off center.
- In glTF each car is a node with four wheel child nodes, and the OBJ folder repeats the wheels as 20 separate files. The glTF is the better source if you want to spin wheels, and the OBJ count of 61 is not 61 buildings and props.
- Building_X and building_X_withoutBase differ only by the base tile. Use _withoutBase when your parcel already has a ground or road tile, and offset by 0.1 so the building does not sink.
- Measured in fixtures/world-tools: a door is 0.499 units, so the city needs about 4.25x for meters. Car pivots sit 0.061 above the tires, and roads are 0.07 high.
- Measured: GLTFLoader makes one texture per file for the shared atlas. Assign one material for the whole pack. Buildings D to H are 0.007 to 0.02 over the 2 unit module at their cornices.

## Examples

1. **Independent** Lay out a 4 by 4 block grid with roads, eight buildings, a few cars and street lights, and render it in Three.js.
2. **Combined** Proposed handoff: generate the block layout from a road graph and parcel rules, write each placement into a world manifest by model name and grid cell, and instance repeated models in the runtime.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. fixtures/world-tools: all 41 glTF files at 6397691 load in three 0.187. The 2 by 2 module is exact to 2.4e-7, a 49-tile city has no seams, and instancing takes 47 draw calls against 161.

## Security, privacy and licensing

- Static art files; the repository holds no scripts or installers. It does contain a Patreon.url Internet shortcut under addons/kaykit_city_builder_bits, which you do not need to open.
- No network access or data collection in the files read.

**Software license** CC0 1.0 (LICENSE.txt reads "Creative Commons Zero, CC0"). GitHub shows NOASSERTION because LICENSE.txt is a notice, not the standard license text..

**Commercial use** CC0: free for personal, educational and commercial projects; credit to Kay Lousberg is requested, not required (LICENSE.txt). The repository holds the free 1.0 pack. The EXTRA and SOURCE versions sold on itch.io add content and are separate; their terms were not read.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "License: (Creative Commons Zero, CC0)" (LICENSE.txt) |
| count | "32+ Low poly optimized 3D models" (README.md); the tree lists 41 .gltf, 61 .obj and 82 .fbx (TREE.txt) |
| formats | "Included files are .OBJ, .FBX and .GLTF" (README.md) |
| tile_size | road_straight POSITION min [-1, 0, -1], max [1, 0.1, 1] (gltf/road_straight.gltf) |
| wheels | car_sedan node has children [0, 1, 2, 3], the four wheel nodes (gltf/car_sedan.gltf) |

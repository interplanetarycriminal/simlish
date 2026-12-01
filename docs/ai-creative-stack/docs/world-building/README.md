# World building and environments

How to make a small, finished world with the V16 references (source Q, category R): a furnished room, a toy city, a terrain diorama, a printable mountain, a captured place, or a film and web page that show them. The working paths are [workflow 40](../workflows/furnished-room.md), [41](../workflows/toy-city.md), [42](../workflows/terrain-diorama.md), [43](../workflows/printable-terrain.md), [44](../workflows/captured-environment.md) and [45](../workflows/miniature-film-showcase.md). Workflows 38 and 39 are reserved for the opt-in module of the other edition.

![Intent and a room-or-terrain choice lead to a plan or a heightfield, both written into one world manifest; props, trees and optional scans are filled in by id, assembled in one runtime and gated before the live scene or film](../diagrams/world-pipeline.svg)

[Editable diagram](../diagrams/world-pipeline.mmd)

## What is proven here

| Part | Status | Evidence |
| --- | --- | --- |
| EZ-Tree, model-viewer and both KayKit packs | **Run here, in a browser** | [fixtures/world-tools](../../fixtures/world-tools/README.md): what they do, what breaks quietly, and how big they really are. |
| Arcada, Pascal Editor, Blosm, BlenderGIS, TouchTerrain, Goxel, OpenSCAD, Meshroom, SuperSplat, Material Maker | **Documented only** | Read at pinned commits; none was installed or run. Each guide records what the code says, which sometimes differs from the manual ([corrections](../manual-corrections.md)). |
| The six-stage method and the manifest fields on this page | **Proposed** | The user's synthesis of a post that could not be fetched. Not an upstream format. |
| [kit/worldkit](../../kit/worldkit/README.md), [kit/terrainkit](../../kit/terrainkit/README.md), [kit/treeforge](../../kit/treeforge/README.md), [kit/filmgate](../../kit/filmgate/README.md) | **Tested here, by their own tests** | Original tools written for this catalogue. Read their READMEs for numbers and limits; this page does not repeat them. |
| [fixtures/miniature-world](../../fixtures/miniature-world/README.md) and [fixtures/world-tools](../../fixtures/world-tools/README.md) | **Tested here** | One furnished room on a hill with an eight second film; EZ-Tree, model-viewer and KayKit assets exercised in a browser. |

## Six jobs, one owner each

| Job | Question | Pick | Artifact it owns | Not its job |
| --- | --- | --- | --- | --- |
| Plan | How big, how many rooms, what must fit? | [Arcada](../repositories/arcada.md) or [Pascal Editor](../repositories/pascal-editor.md), or tape measure and a spec | A dimensioned plan | Final geometry. Arcada draws 2D only. |
| Raise | What are the walls, openings, levels? | [kit/worldkit](../../kit/worldkit/README.md) from the manifest; Pascal when people edit in a browser | Room entities with ids | Furniture style, terrain |
| Shape | What is the ground? | [kit/terrainkit](../../kit/terrainkit/README.md) from a DEM or a seeded function. [BlenderGIS](../repositories/blendergis.md), [Blosm](../repositories/blosm.md) and [TouchTerrain](../repositories/touchterrain.md) acquire or print. | A heightfield with a sidecar | Trees, buildings |
| Fill | What stands on it? | [KayKit furniture](../repositories/kaykit-furniture-bits.md) and [city](../repositories/kaykit-city-builder-bits.md), [EZ-Tree](../repositories/ez-tree.md) or kit/treeforge, [Material Maker](../repositories/material-maker.md), [Goxel](../repositories/goxel.md), [OpenSCAD](../repositories/openscad.md), [Blockbench](../repositories/blockbench.md) | Props by id with source, license, scale, pivot | Placement rules |
| Scan | What is real and must look real? | [Meshroom](../repositories/meshroom.md), [Gaussian Splatting](../repositories/gaussian-splatting.md) then [SuperSplat](../repositories/supersplat.md), [3D Model Anything](../repositories/3d-model-anything.md) for rooms | A capture with rights and a scale reference | Collision, semantics |
| Show | Where do people see it? | [Three.js](../repositories/three-js.md), [React Three Fiber](../repositories/react-three-fiber.md) or [Godot](../repositories/godot.md) live; [kit/framecap](../../kit/framecap/README.md) and kit/filmgate for film; [model-viewer](../repositories/model-viewer.md) for one GLB | Frames, a page, a build | Editing the world |

Pick one runtime per deliverable. The same asset ids and scene state feed the live view and the film, so a fix lands in both.

## A world is not one flattened model

Flatten early and every later question becomes a re-export: move a door, swap a chair, retarget a camera, print at another scale. Keep three layers apart.

- **Semantic entities.** Rooms, openings, props, paths and terrain tiles with stable ids, parents and units. This is the editable truth.
- **Versioned visual assets.** GLB props, bark and leaf textures, material maps, splats. Each has a source, a license and a hash.
- **Baked deliverables.** The merged GLB, the tile set, the STL, the MP4. Rebuilt from the first two, never edited by hand.

Different consumers want different shapes of the same fact: a game wants collision and LODs, a print wants a closed solid in millimeters, a film wants frame-indexed cameras. Only the entity layer can serve all of them. See [representations](representations.md) for what each representation can become.

## Room first or terrain first

![Pick the side that carries measurable rules; both write the same manifest; one small tile must pass its gates before scaling out](../diagrams/room-or-terrain-first.svg)

[Editable diagram](../diagrams/room-or-terrain-first.mmd)

Neither order is better in general. Decide from the brief, not from an invented cost.

- **Room first** when the interior has hard requirements: door widths, clearances, a walk or camera path inside, furniture that must fit. The ground is then a stage and can stay a simple slab or a small hill.
- **Terrain first** when extent, scale or placement carry the idea: where the settlement sits, what the slope does to roads, what the view looks across. Rooms come after sites are fixed.
- **Either way, build one small tile first**: one furnished room on a small hill, with a door, a few props, two trees, one path and a camera orbit. Run its gates, then scale out. That is what [fixtures/miniature-world](../../fixtures/miniature-world/README.md) exercises.
- **Real data is a choice, not a default.** Do not use real elevation or footprints for a fictional world unless the brief wants them; see [geodata and terrain](geodata-and-terrain.md) for the rights that follow.

## The semantic world manifest

A proposed contract, not an upstream format. The manual's synthetic fixture checks a simplified version (rectangular rooms, openings, asset pivots, tile edges); it does not read real meshes. kit/worldkit's README is the authority for its own file format and commands.

| Record | Named fields |
| --- | --- |
| World | `units` (meters), `axes` for the runtime, `root_transform`, `origin` (source CRS, datum, local origin) kept as metadata, `seed`, `target` runtime, `rights` summary |
| Room | `id`, `level`, `polygon` or bounds, `wall_thickness`, `height`, `openings` (`id`, wall, offset, width, height, sill), `connections` to other rooms |
| Prop | `id`, `asset` and `source`, `license`, `transform`, `pivot`, `bounds`, `representation`, `material_channels`, `collider`, `lod_policy` |
| Terrain tile | `id`, `crs`, `vertical_datum`, `extent`, `cell_size`, `nodata_policy`, `edge_samples` per side, `vertical_exaggeration`, `print_scale` |
| Path | `id`, polyline in world units, `width`, `surface`, connections |
| Scene | camera path by frame index, lighting, budgets, `validation` results with the exact command and version that produced each |

Rules that keep it honest: ids are stable and never reused; parents form a tree; every number has a unit in the field name or the world record; sources of truth (the manifest, the DEM, the SCAD file) are separate from baked outputs; unknown stays null and is never a pass.

## Where this meets the existing guides

Link, do not repeat.

- [Visual direction and spatial production](../visual-spatial/README.md) and [kit/roomkit](../../kit/roomkit/README.md) cover one measured room checked against photographs. Use them when the room already exists. This area adds worlds made of many rooms, ground and props, and a manifest that spans them.
- [Gaussian Splatting](../3d-pipeline/gaussian-splatting.md) and [workflow 13](../workflows/spatial-reconstruction.md) own capture rules, training and splat licensing. [Workflow 44](../workflows/captured-environment.md) only decides what a capture becomes inside a world and keeps its collider apart.
- [Verifiable Blender](../verifiable-blender/README.md) and [kit/meshgate](../../kit/meshgate/README.md) own geometry proof: closed shells, dimensions in a named frame, an export measured again. Every mesh in a world goes through them.
- [Game development](../game-development/README.md) and [tested gameplay feature](../workflows/tested-gameplay-feature.md) own engines and runtime proof. A scene that loads is not a gameplay pass.
- [Code-driven film](../workflows/code-driven-film.md), the [time contract](../contracts/time-contract.md) and [deterministic frames](../code-driven-cinema/deterministic-frames.md) own film timing. [Workflow 45](../workflows/miniature-film-showcase.md) adds the world's camera path and gates.

## Rules this area adds

- Meters inside the scene, axes written down, original coordinates in a sidecar and never as huge world-space floats.
- A scan is evidence, not a semantic building. A splat is not a collider. A voxel model is not smooth.
- Every prop and every dataset carries its license and its terms. Provider terms survive an add-on's own license.
- Numbers first, then pictures, then the runtime. Measure scene load and gameplay separately and never invent a result.
- No private scans, addresses, faces or keys in a public repository.

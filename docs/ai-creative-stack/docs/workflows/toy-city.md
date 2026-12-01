# Workflow 41: Toy city

Build a small stylized city from a grid and road graph: parcel rules choose where buildings and props go, KayKit City Builder pieces are placed by name and instanced, roads are proven continuous, and the city is walked and counted in the target runtime. The result is a data-driven scene, not a hand-placed one.

![A brief fixes size and scale; a two-unit grid and road graph, parcel rules and by-name placement lead to instancing; roads must connect before navigation and the draw-call and LOD check, and a failed road check goes back to the graph](../diagrams/toy-city.svg)

## Objectives

- One seed and one set of rules regenerate the same city: the same ids, cells and transforms.
- Every road cell connects to its neighbors: no dead stubs unless declared, and the drivable graph is one connected component (or the brief names the islands).
- Every building sits on a parcel, on a base tile or at the offset its model needs, with no overlap with roads or other buildings.
- Repeated models are instanced; draw calls, triangles and texture memory are measured on the target.
- A path exists between chosen start and end points, and a walker or car follows it without clipping.

## Prerequisites

- **A runtime.** [Three.js](../repositories/three-js.md) (`InstancedMesh`) or [Godot](../repositories/godot.md); pick one.
- **Assets.** [KayKit City Builder Bits](../repositories/kaykit-city-builder-bits.md): 41 CC0 models in glTF and FBX, tiles of 2 by 2 units, one 1024 by 1024 atlas, `base` tile 0.1 high, buildings with and without a base. Read LICENSE.txt; the EXTRA pack is separate.
- **Tools.** [kit/worldkit](../../kit/worldkit/README.md) for the manifest and walk, [kit/meshgate](../../kit/meshgate/README.md) for assets, [kit/runtimegate](../../kit/runtimegate/README.md) for runtime evidence.
- **Scale decision.** Choose how many meters one unit is, or keep the city in toy units and say so. Measured here, about 4.25 makes doors and cars human sized (a tile is then 8.5 m), and the furniture pack is on a different scale. Record it in the manifest.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Layout | A road graph and parcel rules in the manifest, seeded | Deterministic, diffable, editable. No tool in the pack places anything for you. |
| Pieces | City Builder Bits | `road_straight`, `road_corner`, `road_corner_curved`, `road_junction`, `road_tsplit`, `road_straight_crossing`, eight buildings, cars, street furniture. |
| Instancing | Runtime instancing per model | One atlas means one material, so draw calls follow the number of distinct models, not objects. |
| Navigation | kit/worldkit walk over the manifest's paths | Proves a route on the data, not on a render. |
| Runtime proof | kit/runtimegate or the engine's profiler | Records build identity and frame times. |

## Rejected alternatives

- **Hand-placing every tile in an editor.** Nothing regenerates; a change to the grid means redoing the city.
- **Procedural city generators with real OSM footprints** when the brief is a toy city. They bring [provider terms](../world-building/geodata-and-terrain.md#provider-terms) and scale problems. Use [Blosm](../repositories/blosm.md) or BlenderGIS only for a real place.
- **Merging all buildings into one mesh.** You lose picking, per-building changes and efficient culling.
- **Assuming pivots.** Road and base tiles are centered and on the floor; traffic lights and street lights pivot at the pole base, off center. Read each model's bounds.
- **Counting objects instead of draw calls.** Instancing changes the cost curve; measure it.

## Execution

1. **Brief.** City size in cells, scale, target device, budgets, seed.
2. **Grid and roads.** A 2-unit grid. Lay roads as a graph (nodes at junctions) and place road pieces by edge type: straight, corner, T-split, junction, crossing. Mark each tile's open sides.
3. **Parcels.** Cells not used by roads become parcels with a type and rules (frontage on a road, minimum gap, height band). Seed the random choices.
4. **Placement.** For each parcel choose a building by name (A to H, with or without base), set the offset (0.1 for `_withoutBase` models on a base), rotation to face its road, and add street furniture along edges.
5. **Manifest.** Write every placement with id, model name, grid cell, transform, scale and collider box. Record the unit-to-meter scale.
6. **Check the graph.** Open sides match across every shared edge; no overlap of footprints; every parcel touches a road; one connected component.
7. **Instance.** Group placements by model and build one instanced mesh per model; keep per-instance ids for picking.
8. **Navigate.** Walk a path between two parcels; test car-sized and walker-sized capsules against the colliders.
9. **Measure.** Draw calls, triangles, texture memory, frame time at the target resolution; add LODs only if a budget fails.
10. **Deliver.** Scene, manifest, seed and the checks.

## What is proven and what is proposed

- **Run here in a browser:** the pack's 41 glTF models ([fixtures/world-tools](../../fixtures/world-tools/README.md)). The 2 by 2 module is exact to 2.4e-7, 15 open road edges share one profile, a 49-tile city shows no seam, and instancing takes 47 draw calls against 161.
- **Measured traps:** a door is 0.499 units, so meters need about 4.25x. Car pivots sit 0.061 above the tires, and the road surface is 0.07 high. Buildings D to H overhang the module by 0.007 to 0.02 at their cornices. The loader makes one texture per file, so assign one shared material. A tile shifted by 0.001 shows as one pixel: check seams with numbers.
- **Documented, not run:** the FBX and OBJ folders (the OBJ one has 20 extra wheel files) and the CC0 notice.
- **Tested by the catalogue's own tools:** worldkit's walk and meshgate's checks run on their own fixtures; neither was pointed at this pack's full city.
- **Proposed:** the road graph and parcel rules, the open-side check, the instancing plan and every number in the gates below. Draw-call budgets come from the existing Interactive 3D gate.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Rules and seed | Layout | Road graph and parcel list in the manifest | Same seed gives the same list; hash recorded |
| Layout | Placement | Cells with open sides and types | Open sides agree across shared edges |
| Placement | Runtime | Model name, transform, scale, collider per id | Pivots and offsets from the bounds, not from guesses |
| Pack | Runtime | glTF folder with .bin and PNG intact | Atlas loaded once; color space of the base color is sRGB |
| Runtime | Delivery | Counts and timings from the target | Measured, with device and version |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry**, **Interactive 3D** (draw calls under 150 and p95 frame time under 20 ms on target hardware are its Reflex defaults), **Gameplay** if the city is playable, and **Delivery**. Proposed starting values for this workflow:

- **Floor.** Road continuity passes on every shared edge; no footprint overlap; one drivable component or declared islands; every placement has a model name, transform and license; the same seed rebuilds an identical manifest.
- **Reflex.** Draw calls bounded by the number of distinct models plus ground; collision tested with both capsule sizes; shadows and fog do not hide seams.
- **Finish.** Variation across parcels (all eight buildings, both base variants); street furniture spacing; a top-down and a street-level view reviewed by a person.

## Deliverables

The rules and seed, the road graph and parcel list, the manifest, the build script, the scene or GLB, the runtime counts, the navigation result, and a short report listing each gate as PASS, FAIL, UNKNOWN or N/A. Keep the pack's license beside the models.

[Editable diagram](../diagrams/toy-city.mmd)

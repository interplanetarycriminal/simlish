# Workflow 42: Terrain diorama

Make a terrain tile set for a diorama, game level or film, from licensed elevation data or a seeded function: one metric heightfield in a local frame, tiles that share their edges, seeded trees and paths on top, and numbers that prove heights, seams and rights before anyone looks at a render.

![A brief chooses a real place or an invented one; a licensed DEM or a seeded noise function becomes one metric heightfield, then tiles with shared edge samples, then trees, paths and materials; a gate on seams, heights and terms either delivers the tiles or returns to the heightfield](../diagrams/terrain-diorama.svg)

## Objectives

- One heightfield with a sidecar: source and terms, CRS, horizontal and vertical datum, local origin, extent, cell size, nodata policy, vertical exaggeration.
- Tiles whose shared edges agree within the manifest tolerance, at the same datum and cell size.
- Control points reproduce through the ENU and runtime-axis transform within one cell. The runtime axes are (x, y, z) = (east, up, -north).
- Trees and paths are seeded and reproducible: the same seed and options give the same geometry.
- Attribution is shown and every dataset has a rights line. Fictional worlds do not use real data unless the brief asks.

## Prerequisites

- **Data or a function.** A licensed DEM (and vectors), or a seeded noise function with named parameters. Read [geodata and terrain](../world-building/geodata-and-terrain.md) first.
- **Tools.** [kit/terrainkit](../../kit/terrainkit/README.md) (transforms, nodata, seams), [kit/treeforge](../../kit/treeforge/README.md) or [EZ-Tree](../repositories/ez-tree.md), [kit/meshgate](../../kit/meshgate/README.md). For an acquisition route in Blender: [BlenderGIS](../repositories/blendergis.md) or [Blosm](../repositories/blosm.md) (Blender 4.5 or newer).
- **A runtime.** [Three.js](../repositories/three-js.md) or [Godot](../repositories/godot.md); one per deliverable.
- **Keys.** An OpenTopography key for BlenderGIS's DEM service stays out of the repository and logs.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Fictional ground | A seeded elevation function in terrainkit | Deterministic, no rights, no CRS to get wrong. |
| Real DEM, in Blender | BlenderGIS (one scene CRS, DEM as displacement or raw mesh) or Blosm (about 30 m terrain, OSM buildings over it) | Pick one. Both are GPL add-ons; the data terms are separate. |
| Real DEM, outside Blender | A local GeoTIFF read by terrainkit | Keeps the CRS, nodata and datum under your control. |
| Tile seams, nodata, transforms | kit/terrainkit | One place computes and checks them. |
| Trees | EZ-Tree in the browser, or kit/treeforge for seeded trees with LODs | EZ-Tree has a deterministic seed and LODs but exports GLB only from its demo app. |
| Ground materials | [Material Maker](../repositories/material-maker.md), maps with color spaces recorded | Blender export is images only. |
| Mesh proof | kit/meshgate on the exported tiles | Dimensions in a named frame; closed shells where claimed. |

## Rejected alternatives

- **Google 3D Tiles through Blosm as a source of game terrain.** The Map Tiles policy as read bars storing and deriving geometry from tiles. Use a licensed DEM.
- **Latitude and longitude as the scene CRS.** BlenderGIS says not to; degrees are not meters.
- **Filling nodata silently.** The fill method is part of the data. Record it.
- **One giant mesh of the whole extent.** No LODs, no seam test, and float precision suffers far from the origin. Tile and rebase.
- **Hand-placed forests.** A seed and a density rule are reviewable; a thousand hand-placed trees are not.

## Execution

1. **Intent.** Real or invented, extent in meters, scale, target runtime, tile size, budgets, vertical exaggeration if any. Fictional worlds default to a function.
2. **Source.** Fetch or write the DEM. Record source, access date, license, attribution, CRS, datums and cell size. Count nodata.
3. **Heightfield.** Reproject to a local projected metric CRS. Choose the origin inside the extent. Decide the fill strategy and record it.
4. **Transform.** Map to the runtime axes (east, up, -north). Check at least three control points against the source.
5. **Tiles.** Cut tiles with shared edge samples. Test seam heights against the tolerance; build LODs after the seams pass, with edge samples preserved.
6. **Fill.** Generate trees from presets and a seed, with density rules by slope and height; add a path along the terrain (a polyline in world units); apply ground materials.
7. **Gate.** Run the checks in the table below; fix the heightfield or the manifest, never a single tile by hand.
8. **Build and measure.** Export the tiles; meshgate reads them back; compare bounds and heights to the heightfield.
9. **Look.** A neutral overview and the cinematic cameras; check horizon, slope readability and tree overdraw.
10. **Target.** Load in the runtime; record load time and frame time, and keep attribution on screen.

## What is proven and what is proposed

- **Documented, not run:** BlenderGIS's CRS handling and DEM modes, Blosm's origin and projection, EZ-Tree's LOD functions, provider terms as read on 2026-11-30.
- **Run here in a browser:** EZ-Tree ([fixtures/world-tools](../../fixtures/world-tools/README.md)). Seeds repeat exactly inside one build, but the same preset and seed differ between npm 1.1.0 and the pinned commit, so record the build. Instanced canopies collapse onto one spot unless the leaf shader is patched, a tree over 65,535 leaf vertices is corrupted silently, and about 0.31 scales an oak to 20 m.
- **Tested by the catalogue's own tools:** terrainkit's transforms, nodata handling and seam checks, and treeforge's seeded trees, each in their own tests.
- **Proposed:** the order of steps, the sidecar fields, the control-point rule and the tolerances. The manual's synthetic contract checks edge agreement on three-sample edges only.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Data source | terrainkit | DEM file plus terms | License, access date, datum known; nodata counted |
| terrainkit | Tiling | Heightfield and sidecar in meters | CRS, origin, cell size, runtime axes, exaggeration declared |
| Tiling | Runtime | Tile meshes with edge sample lists | Seam heights within tolerance; same datum |
| Tree generator | Manifest | Preset, seed, options, positions | Same seed gives the same bounds and triangle count |
| Runtime | Delivery | Load and frame records | Measured, with attribution visible |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry**, **Interactive 3D**, **Delivery**, and **Visual design** for the look. Proposed starting values:

- **Floor.** Sidecar complete; control points within one cell; every shared edge within tolerance (the manual's fixture uses 0.001 m); nodata count known and policy recorded; heights inside the source range; attribution and a rights line per dataset; no keys, private coordinates or addresses in a public repo.
- **Reflex.** Tiles tested at every LOD for cracks; tree overdraw tested on the target; exaggeration and scale written beside every image; terrain collider uses the same samples as the render tiles.
- **Finish.** Slope shading and fog read depth; paths follow terrain without floating; a second lighting setup reviewed.

## Deliverables

The intent, source records with terms, the sidecar, the heightfield, the tiles with LODs, the tree and path definitions with seeds, the manifest, the meshgate and terrainkit reports, camera renders, the runtime record, and a report listing every gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/terrain-diorama.mmd)

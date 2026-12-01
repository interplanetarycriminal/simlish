# Representations: what a world is made of

Six representations cover a miniature world. Each has its own source of truth, its own checks and its own limits. Route a thing to the right one before you pick a tool, and convert only along the arrows below.

![Plan graphs, heightfields, voxel or CAD sources and splats feed a polygon mesh for the runtime; a splat conversion is lossy and unverified; a collision proxy is simplified from the mesh and then checked in the target](../diagrams/world-representations.svg)

[Editable diagram](../diagrams/world-representations.mmd)

## The routing table

| Representation | Authority (the editable truth) | Becomes | Cannot become | Required checks | Tools |
| --- | --- | --- | --- | --- | --- |
| Semantic building | Plan graph or an approved scene schema: levels, walls, openings, rooms, items | Render meshes, collision, a floor plan, a manifest entry | A scan of a real place, or exact as-built geometry | Dimensions, wall thickness, opening attachment, connectivity | [Pascal Editor](../repositories/pascal-editor.md), [Arcada](../repositories/arcada.md) (2D only), [kit/worldkit](../../kit/worldkit/README.md), [kit/roomkit](../../kit/roomkit/README.md) |
| Terrain heightfield | A DEM or a seeded elevation function, plus a sidecar | Tiled meshes with LODs, a print solid, a collision heightfield | Overhangs, caves, buildings | CRS, units, nodata, vertical datum, tile seams, exaggeration | [kit/terrainkit](../../kit/terrainkit/README.md), [BlenderGIS](../repositories/blendergis.md), [Blosm](../repositories/blosm.md), [TouchTerrain](../repositories/touchterrain.md) |
| Polygon mesh | A versioned GLB or an editable modeling source | The runtime scene, colliders, a print file after repair | A semantic building (a merged mesh has no doors) | Topology, normals, scale, material bindings, bounds | [Blender](../repositories/blender.md), [Blockbench](../repositories/blockbench.md), the KayKit packs, [kit/meshgate](../../kit/meshgate/README.md) |
| Voxel model | Grid, palette, voxel size, origin | A meshed GLB or OBJ, an image | A smooth surface, a collision system | Grid spacing, pivot, occupied cells, triangle budget | [Goxel](../repositories/goxel.md) |
| CAD solid | Parametric source code with named dimensions | STL, 3MF, OBJ, a mesh for Blender | PBR materials, a scene hierarchy, a structural analysis | Dimensions, closed shells, print tolerances | [OpenSCAD](../repositories/openscad.md) |
| Gaussian splat | Capture-derived splat data and its rights record | A viewer scene, a cleaned and cropped splat | A semantic building, a collider, reliable faces | Rights, scale, artifacts, a compatible renderer | [Gaussian Splatting](../repositories/gaussian-splatting.md), [SuperSplat](../repositories/supersplat.md), [Meshroom](../repositories/meshroom.md) (plugin) |

Authority means the file a person edits. Everything else is rebuilt from it. When two representations claim the same fact, name one as the authority in the manifest and mark the other derived.

## What each one looks like in the references

Read from pinned files. The KayKit packs, EZ-Tree and model-viewer were also run in [fixtures/world-tools](../../fixtures/world-tools/README.md); the rest was not.

- **Pascal Editor** stores a flat dictionary of nodes with type-prefixed ids, `parentId` and `children`, in meters: Site, Building, Level, then Wall, Slab, Ceiling, Roof, Zone, Scan and Guide. Doors and windows are items on walls. The headless MCP server cannot export GLB (`export_glb` returns `not_implemented`); derived geometry exists only in a running browser, whose export manager lists GLB, USDZ, STL, OBJ, IFC and print STL and 3MF.
- **Arcada** saves JSON in Pixi pixels at 100 px per meter, with furniture sizes in meters and doors as attached sprites. It has no 3D export and no heights.
- **KayKit packs** ship separate `.gltf`, `.bin` and PNG files with one 1024 by 1024 atlas; props have a floor pivot, city tiles are 2 by 2 units.
- **Heightfield sources**: BlenderGIS imports a DEM as displacement of a mesh or as per-pixel geometry; Blosm imports terrain at about 30 m; TouchTerrain makes STL or OBJ tiles in millimeters. See [geodata and terrain](geodata-and-terrain.md).
- **Goxel** exports glTF and GLB (palette texture, optional simplify), OBJ, PLY, MagicaVoxel, Qubicle, PNG and text. Its README list is stale and omits glTF.
- **OpenSCAD** writes STL, OFF, OBJ, 3MF (with colors and a unit), DXF, SVG and PDF; the Manifold backend is the default at the pinned commit.
- **SuperSplat** imports PLY, SPLAT, KSPLAT, SPZ, SOG, LCC bundles and animated GSAF; exports PLY, SPLAT, SOG, SPZ and a standalone viewer. It needs WebGPU.

## Conversions

| From | To | Status | Note |
| --- | --- | --- | --- |
| Plan graph | Mesh | Documented in Pascal's editor; proposed for the manifest route | Walls, slabs and cutouts are derived. Check openings after the build. |
| Heightfield | Tiled mesh | Proposed in terrainkit; documented in the add-ons | Share edge samples; record cell size and datum. |
| Voxels | Mesh | Documented (Goxel glTF export) | Record voxel pitch and origin. Mesh is blocky by design. |
| CAD solid | Mesh | Documented (OpenSCAD STL, 3MF) | STL has no unit. State it. |
| Photos | Mesh | Documented (Meshroom, AliceVision) | Absolute scale needs a known reference. |
| Photos | Splat | Documented ([Gaussian Splatting](../3d-pipeline/gaussian-splatting.md)) | Visual only. |
| Splat | Mesh | Unverified and lossy | Do not plan on it. Never hand a splat PLY to a mesh parser: it holds splat attributes, not faces. |
| Mesh | Splat | Tested in the catalogue ([kit/splatview](../../kit/splatview/README.md)) for synthetic scenes | A rendering aid, not a capture. |
| Any | Semantic building | Not automatic | A scan is not a building. Rebuild from measurements, as [roomkit](../../kit/roomkit/README.md) does. |

## Collision proxies

A visual asset is not a physics shape. Give every collidable thing a proxy and record it in the manifest.

- **Rooms and buildings**: wall slabs and floor planes from the plan graph, not the render mesh. Openings must remain open.
- **Terrain**: a heightfield collider from the same samples as the render tiles, or a decimated mesh, at the same seams.
- **Props**: boxes, capsules or a few convex hulls. Pivots on the floor make floor contact a one-number check.
- **Splats and scans**: build a separate simplified mesh from the measured geometry. Keep it out of the visual layer and note its tolerance against the scan.
- **Voxels**: merge occupied cells into boxes or use the meshed GLB, decimated. The voxel file is not a collider.

Check a proxy by walking it, not by looking at it: kit/worldkit walks a room, and an engine run proves the rest. See [runtime proof](../game-development/README.md).

## Choosing between near neighbors

| If you are tempted to | Ask first | Usually pick |
| --- | --- | --- |
| Model a prop in voxels because it is quick | Will it need smooth silhouettes, UV detail or rigging? | Voxels only for deliberately blocky art; otherwise [Blockbench](../repositories/blockbench.md) or Blender |
| Write a prop in SCAD | Is it a precise, dimensioned part that may be printed? | SCAD for parts with named dimensions; Blender for anything artistic |
| Capture a room as a splat | Must a person edit, collide with or re-light it? | A measured room model for editing; a splat only for looks |
| Import a real city | Is the world fictional, and are the terms usable? | A seeded plan and the [city kit](../repositories/kaykit-city-builder-bits.md); real data only when the brief needs it |
| Keep the plan in a browser editor | Does a script need to build it headless? | A plain manifest, with Pascal as an editing front end |

When two answers are close, choose the representation that keeps the editable truth smaller and more explicit, and write the reason in the manifest.

## Never

- Flatten the plan graph into one mesh before the last edit.
- Treat degrees as meters, or STL as a source file.
- Use a splat as collision, or a voxel file as a smooth model.
- Mix two unit systems in one scene without a recorded scale. KayKit couches are 3 units wide; real ones are about 2 m.

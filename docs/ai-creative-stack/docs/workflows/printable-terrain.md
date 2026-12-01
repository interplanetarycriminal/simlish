# Workflow 43: Printable terrain

Make a printable mountain or valley from a DEM: declare extent, print scale and vertical exaggeration first, turn a local DEM into tiled solid models, optionally add a base or label in code, measure the files, and let a slicer, not a render, decide whether they are closed. The output is a print set with a sidecar, not a game terrain.

![A bounded extent and print scale are fixed; a local GeoTIFF with its CRS and nodata noted leads to declared zscale, units and bed size, then TouchTerrain tiles, an optional OpenSCAD base, numeric checks, and a slicer check that either delivers the print set or returns to the declaration](../diagrams/printable-terrain.svg)

## Objectives

- Extent, print scale (for example 1:50,000), `zscale` and tile size are written before any file is made.
- A closed solid per tile in the slicer, with no non-manifold edges, a base thick enough to print, and tiles that fit the bed.
- Printed dimensions agree with the declared scale within the printer's tolerance. The vertical exaggeration is stated on the part or its label.
- STL carries no unit or CRS, so a sidecar with the config, log, CRS and units ships with every file.
- Dataset terms are recorded. Earth Engine is used only where its terms allow.

## Prerequisites

- **A DEM.** A local GeoTIFF (any GDAL-readable raster) is the default route; it needs no Earth Engine account. See [geodata and terrain](../world-building/geodata-and-terrain.md).
- **Tools.** [TouchTerrain](../repositories/touchterrain.md) (Python 3.8+, GDAL 3.2.1 to 3.9.3, GPL-3.0; run in a container or notebook if GDAL is hard to build), optionally [OpenSCAD](../repositories/openscad.md) for a base or label, [kit/terrainkit](../../kit/terrainkit/README.md) for printable-solid checks and [kit/meshgate](../../kit/meshgate/README.md) for shells. A slicer you trust.
- **The printer.** Nozzle diameter, bed size, minimum feature size and filament thickness.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| DEM to solid tiles | TouchTerrain, local DEM mode (`importedDEM`) | Documented: STL (binary preferred) or OBJ per tile in a zip with a log; undefined cells are left out. |
| Online DEM | TouchTerrain with Earth Engine only if terms allow | Google's terms as read limit free use to non-commercial or government research. |
| Base, label, text, joints | OpenSCAD, Manifold backend | Parametric code with named dimensions; export 3MF for colors or a unit, STL with the unit stated. |
| Numbers | terrainkit and meshgate | Dimensions, shells and volume from the file, independent of the generator. |
| Closed or not | The slicer | A render hides holes; the slicer's repair report does not. |

## Rejected alternatives

- **Game-terrain tools for printing.** The Blender add-ons import terrain for rendering; TouchTerrain is the one here built to make printable solids (base, tiles, print scale).
- **Trusting "it looks solid".** TouchTerrain makes no watertight claim; `clean_diags` exists to avoid cases with non-manifold edges. Check in a slicer.
- **Skipping the declaration.** Without zscale and scale on record, nobody can tell a 2x exaggerated peak from a tall one.
- **Printing at a resolution below the nozzle.** `printres` below the nozzle width only adds file size.
- **Structural claims.** A valid print solid is not an engineering analysis.

## Execution

1. **Extent and scale.** Bound the area. Compute print width: at 1:50,000 a 4 km area is 80 mm wide, and a 1,000 m relief is 20 mm; with `zscale` 2 it is 40 mm. Check the bed.
2. **DEM.** Obtain a local GeoTIFF under terms you have read; record source, CRS, datums, cell size and nodata count.
3. **Declare.** Write `tilewidth` or `tilewidth_scale`, `ntilesx`, `ntilesy`, `zscale`, `basethick` (at least twice the filament thickness), `printres` near the nozzle width, `fileformat` STLb, and `smooth_borders` false if tiles print side by side.
4. **Generate.** Run TouchTerrain in standalone mode with the config; keep the zip and the log. For joined tiles use `tile_centered` false in a viewer and true when printing each alone.
5. **Base and label.** If needed, model them in OpenSCAD with named dimensions; export with a stated unit.
6. **Measure.** Read each file back: bounds in millimeters against the declaration, shell count, closed solid, volume, minimum wall. Compare tile edges for fit.
7. **Slice.** Load each tile in the slicer; read the repair report; check overhangs and the first layers. Do not fix by blanket repair; trace a defect to the DEM or a parameter.
8. **Test print** one tile at reduced size if the budget allows; measure the part.
9. **Package.** Print set with sidecar: config, log, DEM terms, CRS and units, slicer settings.

## What is proven and what is proposed

- **Documented, not run:** TouchTerrain's parameters, outputs and local-DEM mode; OpenSCAD's Manifold default and its export formats; Earth Engine's terms as read.
- **Tested by the catalogue's own tools:** meshgate's closed-solid checks on their fixtures. No terrain was sliced or printed here.
- **Proposed:** the declaration step, the tolerances and the test-print rule. Watertightness is a slicer result, not a promise from any tool named here.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| DEM source | TouchTerrain | GeoTIFF with CRS | Terms read; nodata counted; cell size known |
| Declaration | TouchTerrain | JSON or dict of parameters | Scale, zscale, tile width, base and bed agree |
| TouchTerrain | Checks | Zip of STL or OBJ tiles plus log and GeoTIFF | Units are millimeters; log kept |
| OpenSCAD | Checks | STL or 3MF | Unit stated; Manifold backend recorded |
| Checks | Slicer | Files and a numeric report | Bounds, shells, volume; UNKNOWN is not a pass |
| Slicer | Delivery | Slicer project or G-code settings | Closed solids; no unexplained repairs |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry** (closed-solid profile, named stage and frame) and **Delivery**. A part that carries load needs process-specific tolerances and professional review; see [what this does not prove](../verifiable-blender/README.md#what-this-does-not-prove). Proposed starting values:

- **Floor.** Extent, scale, zscale and units declared; every tile closed in the slicer; bounds within 0.2 mm or the printer's tolerance of the declaration; base at least twice the filament thickness; tiles fit the bed; sidecar and terms present.
- **Reflex.** Tile joins checked against each other; no features under the minimum printable size; vertical exaggeration shown on the model or label; a test print of one tile.
- **Finish.** Color or label in 3MF; sealed edges; documentation of finishing steps.

## Deliverables

The declaration, DEM terms and sidecar, TouchTerrain config, zip and log, the OpenSCAD source and its exports, the numeric report, slicer repair notes, photographs of a test print if made, and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/printable-terrain.mmd)

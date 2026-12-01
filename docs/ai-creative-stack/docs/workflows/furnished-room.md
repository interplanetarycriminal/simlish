# Workflow 40: Furnished room

Turn a dimensioned plan into a furnished, walkable room: a room manifest with openings, props placed by name from a CC0 pack, a GLB built from the manifest and measured back, and a walk through the doorways in the target runtime. Use it for a game room, a diorama interior or a film set.

![A brief and a plan become a room manifest through a reviewed adapter; props and collision proxies are placed by name; the GLB built from the manifest is measured against the plan, patched by numbers on failure, then walked and looked at](../diagrams/furnished-room.svg)

## Objectives

- One room manifest is the source of truth: units in meters, wall thickness, ceiling height, openings with offset, width, height and sill, props with ids.
- The built GLB, measured back in a named frame, agrees with the manifest within the tolerance the brief sets (start at 5 mm on lengths).
- Every opening is clear and attached to its wall; a walking capsule passes each door and reaches each declared camera position.
- Every prop is on the floor or on a named host, inside the room, with a recorded scale, pivot and license.
- Scene load and a walk are reported separately, with the numbers measured, never assumed.

## Prerequisites

- **A plan with dimensions.** Tape measurements, an Arcada or Pascal file, or a drawing. Mark each dimension measured or inferred.
- **A runtime.** [Three.js](../repositories/three-js.md) in a browser for most work; pick one per deliverable.
- **Props.** [KayKit Furniture Bits](../repositories/kaykit-furniture-bits.md) (53 CC0 models, one 1024 by 1024 atlas). Read the pack's LICENSE.txt; the paid extras are separate.
- **Tools.** [kit/worldkit](../../kit/worldkit/README.md) (manifest to GLB, measured back, walked) and [kit/meshgate](../../kit/meshgate/README.md). Both run on CPU.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Plan | A tape measure and a spec; [Pascal Editor](../repositories/pascal-editor.md) when people edit levels in a browser; [Arcada](../repositories/arcada.md) for a quick 2D plan | Pick one, not both. Pascal stores a flat node graph in meters and runs an MCP server, but cannot export GLB headless. Arcada saves JSON in pixels and needs a backend. |
| Manifest, build, measure, walk | kit/worldkit | One tool builds the GLB from the manifest, reads it back and walks it. |
| Room from an existing real space | [kit/roomkit](../../kit/roomkit/README.md) or [3D Model Anything](../repositories/3d-model-anything.md) | Matched-camera checks against photographs. See [visual direction](../visual-spatial/README.md). |
| Props | KayKit Furniture Bits | Low poly, floor pivot, one atlas, glTF with external .bin and PNG. |
| Geometry proof | kit/meshgate | Closed shells, dimensions in a named frame, export round trip. |
| Live view | Three.js | Same ids feed the later [film](miniature-film-showcase.md). |

## Rejected alternatives

- **One merged GLB from the first sketch.** The next change to a door becomes a re-export and a re-measure by hand.
- **Image-to-3D furniture** ([TRELLIS.2](../repositories/trellis-2.md) and similar) for items that must match a measured size. A generator invents sides and cannot hold a tolerance.
- **Reading an Arcada file as meters.** Its coordinates are Pixi pixels at 100 px per meter and it holds no heights. A reviewed adapter supplies every vertical value.
- **Trusting one unit equals one meter in a prop pack.** KayKit's couch is 3.0 units wide. Scale from one measured reference.
- **Judging clearance from a render.** A render hides a 0.7 m door and a chair clipped into a wall.

## Execution

1. **Brief.** Room use, camera positions, target runtime, budgets (see the Interactive 3D gate) and what must fit through which door.
2. **Plan.** Draw or measure. Record measured versus inferred. Keep the source file (Arcada or Pascal export, scan, drawing) unchanged.
3. **Adapter.** Write a small reviewed script that reads the plan and writes the manifest: divide Arcada pixels by 100, flip y as needed, add wall thickness, ceiling height and opening heights from your measurements. Do not let an agent invent a missing dimension: it asks, or marks it unknown.
4. **Manifest.** Rooms, openings, level, connections. Validate it with kit/worldkit before building; fix the manifest, never the mesh.
5. **Props.** Choose models by name, set a scale from one measured reference (a door leaf, a mattress), and place each with a transform, a host (floor or a named surface) and a collider box. Keep UVs untouched.
6. **Build and measure.** worldkit builds the GLB and measures it back. Run meshgate on the GLB for shells and dimensions. Compare to the manifest.
7. **Patch numbers only.** On a failure, change the smallest value in the manifest that explains it and rebuild. Stop after the retry limit in the brief.
8. **Walk.** Walk a capsule through every doorway and to every camera position; render neutral inspection views and the cinematic cameras.
9. **Look.** A person checks proportion, palette, floating props and overlaps, and that nothing is hidden by a camera.
10. **Target.** Load the GLB and manifest in the runtime. Record versions, load time and frame time on the target device.

## What is proven and what is proposed

- **Documented, not run:** Pascal's flat node graph and its missing headless GLB export; Arcada's pixel JSON and backend.
- **Run here in a browser:** the KayKit pack ([fixtures/world-tools](../../fixtures/world-tools/README.md)). All 53 models load on one atlas. The chair seat is 0.499 units high, but no single factor makes the pack human sized: seats want about 0.9x, the table 0.74x, the bed 0.59 to 0.68x. Pick one factor per room, write it in the manifest, and re-measure the walkways after scaling.
- **Tested by the catalogue's own tools:** kit/worldkit and kit/meshgate each run their own tests; their READMEs hold the numbers. [fixtures/miniature-world](../../fixtures/miniature-world/README.md) walks one furnished room.
- **Proposed:** the adapter step, the manifest fields and the starting numbers in the gates below. No upstream tool is documented to exchange files with another here.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Plan author | Adapter | Plan file or drawing, with measured and inferred marks | Units and axes named; no invented numbers |
| Adapter | worldkit | Room manifest in meters | Ids unique; openings inside walls; every vertical value from a person |
| Props | Manifest | Model name, scale, pivot, license, collider | One scale source; license recorded; atlas kept |
| worldkit | meshgate, runtime | GLB, meters, +Y up, with a measured report | Bounds match the manifest in a named frame; SHA-256 recorded |
| Walker | Reviewer | Path result and camera renders | Capsule reaches every target; no camera inside a prop |
| Runtime | Delivery | Load log and frame-time record | Scene load and walk reported separately |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry** (named stage and frame; UNKNOWN is never a pass), **Interactive 3D** (loads on target hardware, controls work, asset scale and materials match the source) and **Delivery**. The numbers below are proposed starting defaults for this workflow; set your own in the brief.

- **Floor.** Built bounds within the manifest tolerance; every opening at least 0.8 m clear width and 2.0 m clear height unless the brief says otherwise; no prop below the floor or through a wall; every prop has source, license and scale; the walk reaches every door and camera.
- **Reflex.** Walkway at least 0.6 m between props; one visible focal point; palette from the atlas reads as one set; scene under the draw-call and size budgets of the Interactive 3D gate.
- **Finish.** Lighting tuned for the target; props varied by variant names; a contact sheet of six views kept with the report.

## Deliverables

The plan source, the adapter script, the room manifest, the prop list with licenses and scales, the GLB with its SHA-256, the meshgate and worldkit reports, walk results, the camera renders and the reviewer's decision, the runtime load record, and a short report that lists every gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/furnished-room.mmd)

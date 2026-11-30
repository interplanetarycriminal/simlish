# Workflow 21: Measured Blender part

Build a procedural part from a parameter spec on a pinned Blender, measure it before anyone looks at it, review six views, then export a GLB and check the file with a second tool and in the target. The worked example is an original 20 mm cube with beveled edges and a 6 mm through-hole: small enough to check by hand, and enough to exercise units, a bevel, a Boolean and a closed-solid profile.

![Parameter spec and runtime probe feed a data-API build script run headless; the evaluated census must pass before a contact sheet is rendered and judged; the GLB is re-measured and imported in the target. Failures patch named constants and rerun](../diagrams/measured-blender-part.svg)

## Objectives

- One runtime record: Blender executable, full version, build hash, embedded Python and enabled extensions, matching the version the spec pins.
- Every dimension comes from a named constant, converted from millimeters to meters once. Evaluated bounds match the spec within the stated tolerance, in a named frame.
- The closed-solid gates pass on the evaluated mesh and again on the exported GLB: edges, winding, degeneracy, connectivity, self-intersection, wall thickness and volume. Any gate not run is reported UNKNOWN, which makes the overall result NEEDS REVIEW.
- A person accepts proportion and placement from a six-view contact sheet, rendered only after the numbers pass.
- The GLB loads in the target at the right size and orientation. Evidence and hashes are kept with the file.

## Prerequisites

- **Blender**, the build the project pins. Do not upgrade for this job. The catalogue's fixtures used Blender 5.2.2 LTS.
- **Python 3.10 or later** with [trimesh](../repositories/trimesh.md) (MIT) in a project-local environment, and [kit/meshgate](../../kit/meshgate/README.md). Both are CPU only.
- **A reviewed script.** Read every generated line before it runs. Run in a project copy with no secrets: the script has Blender's full rights.
- **A target.** Three.js, Babylon.js, Godot or whichever runtime will load the part, with a loader check like the [Blender GLB fixture's](../../fixtures/blender-glb/README.md).
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Authoring | Blender, headless with a reviewed script | Deterministic, scriptable, and the runtime can be recorded. Through `bpy.data` and `bmesh`, not context-dependent operators. |
| Runtime record | `kit/meshgate/meshgate.py probe --expect-version ...` | Records the real executable and version, and fails on a mismatch. |
| Evaluated census and export round trip | `kit/meshgate/meshgate.py blender-check` | Measures the evaluated geometry in Blender, exports a GLB and measures the export again. |
| Independent file check | `kit/meshgate/meshgate.py check`, or [trimesh](../repositories/trimesh.md) directly | A second tool reads the file the target will read. kit/meshgate is tested in `kit/run-tests.py`; trimesh's smoke test is recorded in its guide. |
| Existing Floor checks | [scripts/blender/validate_asset.py](../../scripts/blender/validate_asset.py) | Already tested in this catalogue on the Blender GLB fixture. Reads the base mesh after import. |
| Visual review | `kit/meshgate/meshgate.py contact-sheet` and a person | Six fixed views on CPU, for proportion and placement only. |
| Agent access (optional) | [Blender MCP](../repositories/blender-mcp.md) 1.6.5 or later, in a disposable environment | Only when interactive work helps. One write authority: the bridge or the script, not both. |

## Rejected alternatives

- **Image-to-3D for a dimensional primitive.** A generator invents surfaces and cannot hold a 20 mm tolerance. Model it from numbers.
- **`bpy.ops` for modelling.** Operators depend on the active object, mode and editor; headless, they fail or act on the wrong thing.
- **Judging the part from a render.** Non-manifold edges, thin walls and self-intersections do not show in a picture.
- **Hard-coded enums from memory.** Engine names, exporter options and operator arguments change between releases. Probe the running build.
- **Blanket cleanup.** "Merge by distance" or "fill holes" across the whole mesh hides the defect the gates should report. Fix the cause in the script.
- **The Float or Manifold Boolean solver on touching operands without measuring.** Exact is the robust choice for ambiguous overlaps, and the result is measured whatever the solver.

## Execution

1. **Spec.** Write the parameters with units, the tolerance and the profile in kit/meshgate's spec format. The example's [spec.json](../examples/measured-blender-part/spec.json) pins Blender 5.2.2, the closed profile, world bounds of 20 × 20 × 20 mm within 0.01 mm, one shell and a 6 mm minimum wall.
2. **Runtime.** Run `python kit/meshgate/meshgate.py probe --expect-version 5.2.2 --out runtime.json` against the pinned build and keep its record. Stop if it does not match.
3. **Script.** Convert millimeters to meters once, into named constants, then build through the data API. The example's [build.py](../examples/measured-blender-part/build.py) makes the cube with `bmesh.ops.create_cube`, adds a Bevel modifier (1.5 mm, 3 segments) and an Exact Boolean against a hidden 6 mm cylinder, and touches no operator.

4. **Build headless.** `blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python build.py -- --spec spec.json --out dist/`. A traceback must fail the run. Exit 0 alone is not a pass; check that the outputs exist.
5. **Measure.** Run `python kit/meshgate/meshgate.py blender-check build.py --spec spec.json --out report.json` on the result. Read every gate: bounds 20 × 20 × 20 mm in world space within tolerance, zero boundary edges after welding, outward winding, one shell, no self-intersection, wall thickness at least the spec's minimum, positive volume below the full cube's 8,000 mm³. Each gate states its stage (evaluated), frame (world) and frame number.
6. **Patch numbers only.** On a failure, change the smallest named constant that explains it (bevel too large for the size, hole too wide for the wall) and rerun steps 4 and 5. If the structure has to change, change the spec first and record why. Stop after the retry limit and report.
7. **Look.** With the numbers passing, render the six-view contact sheet with `python kit/meshgate/meshgate.py contact-sheet export.glb --out sheet.png`. A person checks proportion, bevel read and hole placement. A rejection goes back to step 6.
8. **Export and check independently.** Export the GLB (meters, +Y up), then `python kit/meshgate/meshgate.py check part.glb --spec spec.json --out report.json`. Optionally run `validate_asset.py` on the GLB too. Bounds must agree with step 5 within tolerance, with the axes swapped as glTF requires.
9. **Target.** Import the GLB in the target runtime and confirm size, orientation and material. Record the version of the runtime and its loader.

## What the example measured

Run on 2026-11-29 with Blender 5.2.2 LTS (build d13f752e3b9c) and kit/meshgate 1.0.0. Steps 2 to 7 ran; the target import (step 9) did not.

| Gate | Evaluated mesh | Exported GLB |
| --- | --- | --- |
| Runtime | PASS: 5.2.2 as pinned | |
| Dimensions | PASS: 20.000 × 20.000 × 20.000 mm (world) | PASS, bounds residual 0 |
| Edges after welding | PASS: 0 boundary, 0 over-connected | PASS. The raw export has 672 vertices and 672 boundary edges because glTF splits vertices at hard normals; welding gives back 192 and 0 |
| Winding, degeneracy, one shell | PASS | PASS |
| Self-intersection | PASS: 0 crossings in 3,934 candidate pairs | PASS |
| Wall thickness | PASS: minimum 6.11 mm, 1st percentile 7.01 mm | PASS, same |
| Solid | PASS: watertight, genus 1 (the hole), 7,306.8 mm³ | PASS, volume equal |
| Round trip | PASS: 384 triangles each side, volume and area equal | |

The minimum wall is 6.11 mm, not the nominal 7 mm between the hole and a face: rays leaving the bore near the top and bottom exit through the bevel, where the lip is thinner. That is the measurement doing its job. A 6.5 mm minimum would have failed this part, and only a change to the bevel or the hole would fix it.

![Six orthographic views and a three-quarter view of the beveled 20 mm cube with its 6 mm hole, rendered by Cycles on CPU](../examples/measured-blender-part/contact-sheet.png)

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Spec author | Script | Spec JSON: parameters with units, tolerance, profile, pinned Blender | Every dimension named; one unit conversion |
| Probe | Build | Runtime record: executable, version, build hash, Python, extensions | Matches the pinned version |
| Build script | Blender | Reviewed `.py` plus the spec | Data API only for modelling; exits nonzero on any exception |
| Blender | Census | Evaluated mesh at a named frame | Report names stage, frame and units |
| Census | Reviewer | Contact sheet PNG, six views | Rendered only after numeric gates pass |
| Blender | Independent check, target | GLB, meters, +Y up | Re-measured bounds match the evaluated ones; SHA-256 recorded |
| Target | Delivery | Import log or screenshot | Size, orientation and material as specified |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry** for the census (named stage and frame, closed-solid profile, UNKNOWN never counts as a pass), **Interactive 3D** if the part ships in a browser scene, and **Delivery** (the exact command, runtime record and file hash for each artifact). All required gates PASS and target import are Floor. Visual acceptance from the contact sheet is a separate sign-off. A part that will be printed or carry load also needs process-specific tolerances and professional review; see [what this does not prove](../verifiable-blender/README.md#what-this-does-not-prove).

## Deliverables

Spec JSON; runtime record; reviewed build script; the `.blend` source; meshgate reports for the evaluated mesh and the exported GLB; the contact sheet and the reviewer's decision; the GLB with its SHA-256; the target import record; and a short execution report listing every gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/measured-blender-part.mmd)

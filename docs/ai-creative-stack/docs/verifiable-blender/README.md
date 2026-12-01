# Verifiable Blender engineering

How to make Blender output you can prove: a script that ran on the Blender you think it ran on, geometry measured before anyone judges a render, and an exported file checked by something other than the tool that made it. The working paths are [workflow 21, measured Blender part](../workflows/measured-blender-part.md), and [workflow 22, generated mesh hardening](../workflows/generated-mesh-hardening.md).

![A spec and a pinned runtime feed a reviewed script run in isolated headless Blender. Runtime and numeric gates come first, then a contact sheet for visual acceptance, then an export checked independently and in the target. Every failure goes to the smallest patch and reruns](../diagrams/verification-loop.svg)

[Editable diagram](../diagrams/verification-loop.mmd)

## Where this comes from

The recovered @0xCodio article (source H in [SOURCES.md](../../SOURCES.md)) makes two claims. A model's Blender Python fails because the API changed after the model was trained, and the defects that matter (non-manifold edges, thin walls, self-intersections) do not show in a render. Its method: pin the Blender version in the prompt and the command, make tracebacks fail the run, write through `bpy.data` and `bmesh` rather than `bpy.ops`, model in meters with named dimension constants, assert a measured census, use a six-view render only for proportion and placement, then patch numbers only.

The gate table, the asset profiles, the status rules and [kit/meshgate](../../kit/meshgate/README.md) below are this catalogue's own. The article's benchmark (30 tasks, four Blender builds, ten models; scripts that ran fell from 91% on 3.6 to 70% on 5.0) and its cost figures are author-reported and were not reproduced here. Do not plan from them.

## Lock the real runtime

The Blender that runs the script is the authority, not the version a model remembers or a tutorial assumed.

- **Record it.** Executable path, full version string, build hash and date, the embedded Python version, enabled add-ons and extensions with their versions, render engine and device, and exporter settings. `bpy.app.version_string`, `bpy.app.build_hash`, `bpy.app.binary_path` and `sys.version` hold most of it. `python kit/meshgate/meshgate.py probe --expect-version ...` records the real runtime and fails when it is not the one expected.
- **Probe, do not remember.** Read enums and signatures from the running build instead of hard-coding them, and check that the probe itself is complete. Some enums are filled at runtime: on Blender 5.2.2 the static `bl_rna` item list for the render engine names only `BLENDER_EEVEE`, while the build accepts `BLENDER_EEVEE`, `BLENDER_WORKBENCH` and `CYCLES`. kit/meshgate's `probe` reads both the static items and the list Blender gives when it refuses an unknown value, and records which method found what.

- **Do not migrate without cause.** A working project stays on its pinned build until a needed fix or feature justifies the move, and the move is tested on a copy.
- **Do not assume equivalence.** The `bpy` wheel on PyPI, the system Python and Blender's bundled Python are different runtimes. An add-on that loads on one release may not load on the next.

### The headless command

A template, not a command run here. Check the flags against the manual for the installed release.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python build.py -- --spec spec.json --out dist/
```

| Flag | What it does | What it does not do |
| --- | --- | --- |
| `--background` | Runs without the user interface | Make GPU rendering available. Headless GPU access depends on the build and the machine; test it, or render on CPU |
| `--factory-startup` | Skips the user's startup file, preferences and add-ons, so the result does not depend on one person's setup | Disable add-ons the script enables itself |
| `--disable-autoexec` | Stops Python embedded in a `.blend` (drivers, registered text blocks) from running when the file opens | Sandbox anything. The script passed to `--python` still runs with your full rights |
| `--python-exit-code 1` | Makes an uncaught exception in the script exit with code 1. Without it Blender exits 0 after a traceback | Catch a script that runs cleanly and writes the wrong geometry |
| `--` | Ends Blender's arguments; everything after it goes to the script in `sys.argv` | |

Arguments are read in order: put `--python-exit-code` before `--python`, and remember that opening a `.blend` later on the line can replace settings. Exit code 0 is necessary, never sufficient. Check that the evidence files exist and say PASS.

## Write through data, not operators

`bpy.ops` operators act on the current context: the active object, the selection, the mode and the editor area. Headless, that context is often missing or not what the script assumed, so an operator fails or edits the wrong object. Build and change geometry through `bpy.data` (meshes, objects, collections, materials) and `bmesh`, which take explicit arguments and return explicit results.

Operators are still the right call where no data API exists, such as export and rendering. Check `poll()` or set up the context explicitly first, and verify the result rather than trusting the call returned.

## Name the geometry stage

The same object has several geometries, and they can differ.

| Stage | What it is | How to read it |
| --- | --- | --- |
| Base | The editable mesh, before modifiers | `obj.data` |
| Evaluated | After modifiers, constraints and deformation, at one frame | `obj.evaluated_get(depsgraph).to_mesh()`, then `to_mesh_clear()` in a `finally` block. Viewport and render settings can evaluate differently |
| Exported | What the exporter wrote | The file itself, read by another tool |
| Imported | What the consumer built from the file | The target engine or viewer |

Reading the evaluated mesh does not apply the modifiers to the source. Every report names its stage, its coordinate frame (world, local, or a part's oriented frame), its units and, for anything animated, the frame number. A dimension without a stage and a frame is not evidence. [scripts/blender/validate_asset.py](../../scripts/blender/validate_asset.py) reads base mesh data after import, so on a `.blend` with live modifiers it checks the base, as [asset validation](../3d-pipeline/asset-validation.md#reported-but-not-gated) says. kit/meshgate's `blender-check` measures the evaluated geometry, exports a GLB and measures the export again.

## Units and frames

Model with one Blender unit as one meter. Take dimensions in millimeters if the brief does, and convert them once, at one boundary in the script, into named constants. The display unit and grid never change the geometry. If a project already has another convention, keep it, write it down and test the conversion.

| Format or tool | Units | Up axis | Note |
| --- | --- | --- | --- |
| Blender | Scene units (keep `scale_length` at 1.0) | +Z | Front faces −Y |
| glTF 2.0 / GLB | Meters, by specification | +Y | Blender's exporter converts on the way out |
| STL, OBJ | None declared | Exporter setting | Record the export scale; compare measured bounds on import |
| FBX | Exporter setting | Exporter setting | See [export contracts](../3d-pipeline/export-contracts.md#units) |

Measure transformed vertices, not a screenshot or a local bounding box. World-axis bounds are not a part's dimensions once it is rotated: measure in the part's own frame when the spec gives one. Keep each part's dimensions apart from the assembly's overall bounds, and report the residual with the tolerance it was checked against.

## The gates

Each gate reports **PASS**, **FAIL**, **UNKNOWN** or **N/A**, with the method, the threshold and the measured value. Missing evidence is UNKNOWN, never PASS. Overall:

- **PASS** only when every required gate passes.
- **FAIL** when any required gate fails. Delivery stops.
- **NEEDS REVIEW** when nothing required failed but a required gate is UNKNOWN.

Visual acceptance is a separate gate, decided by a person looking at real renders. It never turns a numeric FAIL into a pass, and numbers never stand in for it.

| # | Gate | Question | Measured by |
| --- | --- | --- | --- |
| 1 | Runtime | Is this the pinned Blender, and did the script exit cleanly? | kit/meshgate `probe`; Blender's exit code with `--python-exit-code 1` |
| 2 | Numeric hygiene | Finite coordinates, valid indices, a non-empty mesh? | kit/meshgate; `validate_asset.py` (`has_geometry`) |
| 3 | Dimensions | Do evaluated bounds in the named frame match the spec, per part and per assembly? | kit/meshgate (world or oriented frames); trimesh bounds and oriented box; `validate_asset.py` reports `bbox_m` in world space |
| 4 | Edge incidence | Boundary edges and edges with three or more faces, after welding? | kit/meshgate; `validate_asset.py` (`no_non_manifold_edges`, `watertight`); trimesh `is_watertight` |
| 5 | Winding and orientation | Consistent winding, and outward for solids? | kit/meshgate; `validate_asset.py` (`consistent_normals`); trimesh `is_winding_consistent` |
| 6 | Degeneracy | Tiny faces against a threshold scaled to the asset, duplicate faces, loose vertices? | kit/meshgate; `validate_asset.py` uses a fixed 1e-12 area threshold |
| 7 | Connectivity | As many shells as the spec expects? | kit/meshgate; trimesh connected components |
| 8 | Self-intersection | Do any faces cross that should not? | kit/meshgate (exact test). Blender's BVH overlap query gives candidate pairs, including neighbors and touching faces: a lead, not a verdict |
| 9 | Thickness and clearance | Wall thickness, and gaps between parts, with intended contacts declared? | kit/meshgate (sampled); 3D-Print Toolbox for print work (documented, not run here); professional review for anything manufactured |
| 10 | Volume and solid | Closed, consistently and outwardly wound, positive volume? | kit/meshgate; trimesh `is_volume` |
| 11 | Delivery | Does the export round-trip with scale, axes, hierarchy and skin weights, and does the target import and play it? | kit/meshgate `blender-check`; `validate_asset.py`; the target engine (the [Blender → GLB → Three.js fixture](../../fixtures/blender-glb/README.md) is the model) |
| | Visual acceptance | Proportion and placement from six views | kit/meshgate `contact-sheet` renders; a person decides |

`is_volume` is the stronger trimesh check than `is_watertight`, but neither rules out self-intersections, thin walls or a part that cannot be made. An empty candidate list from a broad-phase test is not a PASS for gate 8.

## Asset profiles

Declare a profile per part before measuring. A check that fits one profile is wrong for another.

| Profile | Examples | Required | Different or N/A |
| --- | --- | --- | --- |
| Closed solid | Printed parts, props with volume, collision hulls | All eleven; zero boundary edges after welding; outward winding; positive volume; thickness and clearance where the spec sets them | Print settings come from a validated process profile for that printer, material and orientation, not from defaults |
| Open surface | Cloaks, hair cards, leaves, cloth, single-sided signs | Hygiene, dimensions, degeneracy, consistent winding, intersections at test poses, back-face and culling behavior in the target shader | Boundary edges are expected. Never close them or demand volume |
| Character | A rigged, skinned body | The profile of each part (body closed, cloak open), plus UVs, bind pose, normalized weights, influence limits, test poses and playback in the target | Triangle checks alone say nothing about deformation: see [rigging and skinning](../3d-pipeline/rigging-and-skinning.md#inspection-list) |
| Non-mesh | Gaussian splats, point clouds | Their own checks: coverage, held-out views, target-viewer performance | The mesh census does not apply. See [Gaussian Splatting](../3d-pipeline/gaussian-splatting.md#validation-list) |

## Booleans

Choose the solver for the inputs, and measure the result whatever you choose.

- **Exact** is the robust choice when the inputs overlap ambiguously: coplanar faces, shared edges, touching volumes.
- **Float** and **Manifold** are faster and have documented limits; Manifold expects closed, manifold inputs. Read the Boolean page of the manual for the pinned release.
- No solver guarantees valid output. Run gates 4 to 10 on the evaluated result, and keep the operands as a separate version.

## Measure before appearance

1. Run the reviewed script headless. If gate 1 or any numeric gate fails, stop and read the report.
2. Only when the numbers pass, render the contact sheet: front, back, left, right, top and a three-quarter view, with the same cameras, framing and neutral lighting each run. `python kit/meshgate/meshgate.py contact-sheet ...` renders it on CPU. Use cheap preview settings first.
3. A person judges proportion and placement from the sheet. The sheet proves neither dimensions nor topology.
4. Patch the smallest thing. For a parametric part, change only the named constants and rerun every gate those constants touch. If the structure has to change, change the spec first and say why.
5. Export and check the file independently: `python kit/meshgate/meshgate.py check part.glb --spec spec.json --out report.json`, or trimesh directly. Then import it in the target engine.

Cap the retries. Over several packages or agents, run the loop under the [strategy layer](../strategy/README.md), whose monitor stops repeated identical failures. Keep the runtime record, spec, script, reports, sheet and file hashes together.

## Bridges, scripts and security

- **Any bridge runs code with its process's rights.** A Blender MCP add-on, a skill or a headless script can read, write, delete and send whatever the Blender process can. `--disable-autoexec` does not change that.
- **Blender MCP (community).** Advisory GHSA-4h8q-hh2j-755w (medium, published 2026-07-24) is a path traversal in `download_polyhaven_asset`, fixed in blender-mcp 1.6.5: use 1.6.5 or later and check for newer advisories. The source H article reports that the add-on listens on plain TCP at localhost:9876 without authentication; that was not checked here. Keep it off shared machines.
- **Blender Lab MCP Server (official).** As the source H article describes it: for Blender 5.1 and later, with a warning that it runs generated code without guards and a recommendation to use a virtual machine. It is a Blender-hosted project, tracked outside the GitHub registry and not tested here.
- **3D-Print Toolbox.** An extension, no longer bundled with Blender; GPL-3.0-or-later. Also Blender-hosted and outside the registry, and not run here. Review the version before installing, and measure again after any repair it makes.
- **One write authority.** One bridge or one script owns the scene at a time. Do not drive the same file from two MCP clients, or from an MCP client and a script.
- **Disposable environment.** A copy of the project, no secrets, only approved assets, no public listener, and a backup. See [SECURITY.md](../../SECURITY.md).

## What this does not prove

- **Manufacturability.** Gates 8 to 10 catch common defects. A part that will be printed, machined or carry load needs tolerances for the actual process and material, and review by someone qualified to sign it off. This catalogue certifies nothing.
- **Quality.** Passing numbers say the geometry is what the spec asked for. Whether the asset is good to look at, reads well in motion or fits the brief is a human judgment against real renders.
- **Anything not measured.** A gate that did not run is UNKNOWN, and an overall result with a required UNKNOWN is NEEDS REVIEW.

Related: [asset validation](../3d-pipeline/asset-validation.md), [export contracts](../3d-pipeline/export-contracts.md), [rigging and skinning](../3d-pipeline/rigging-and-skinning.md), [Gaussian Splatting](../3d-pipeline/gaussian-splatting.md), the [trimesh guide](../repositories/trimesh.md) and the [Blender MCP guide](../repositories/blender-mcp.md).

## Worlds use the same gates

Rooms and terrain go through meshgate like any other part: [workflow 40](../workflows/furnished-room.md) for a room built from a manifest, [workflow 43](../workflows/printable-terrain.md) for a printable solid, where the slicer has the last word.

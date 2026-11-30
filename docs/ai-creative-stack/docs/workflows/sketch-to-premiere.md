# Workflow 20: Sketch to premiere

Take an explainer from a sketch to a premiere-quality film: plan the shots, build named geometry from real measurements, fix the style as a `DESIGN.md` contract, tune bounded parameters and freeze them, render, check the camera views against the evidence, then assemble one film. The worked example is an original mechanical console in a small measured room, shown in an exploded view.

![Board, evidence and design contract feed semantic geometry and tunable parameters; one renderer makes camera views that must fit the evidence before one director assembles the film](../diagrams/sketch-to-premiere.svg)

## Objectives

- Seven artifacts, each versioned on its own with one owner: board, evidence, semantic geometry, design contract, parameter preset, renders and the final timeline.
- Every dimension is marked measured or inferred, and matched camera views agree with the evidence within the tolerance set in the brief.
- The style comes from one approved `DESIGN.md` revision, linted with no errors, and reaches CSS, Three.js and Blender through one export, not by hand.
- Final renders read a frozen, hashed parameter preset. Rendering the same frame twice from it gives identical images.
- One director and one compositor make the film. Type is readable, the audio is licensed, and frames were looked at, not assumed.

## Prerequisites

- **Rights.** Permission for every room or object captured, consent for people in photos, licenses for fonts, music and footage. Scans and private photos stay out of public repositories.
- **Licenses of the new references.** tldraw needs a license key in production. vork is source-available under its preview license, free during the research preview including for commercial work. 3D Model Anything's code is MIT, but its demo data is not reusable. cinetic, Tweakpane and Anatomy are MIT, DESIGN.md is Apache-2.0.
- **Hardware.** A LiDAR iPhone or iPad only if you capture with 3D Model Anything. vork needs Vulkan or Metal on a recent GPU. Everything else here runs on a normal machine; kit/roomkit and kit/tunepanel test in headless Chrome with software WebGL.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Board | [tldraw](../repositories/tldraw.md), or a JSON shot manifest when no canvas app is needed | Documented: an infinite-canvas SDK with an editor API. A manifest with stable shot IDs is enough for most films. |
| Evidence and room | [3D Model Anything](../repositories/3d-model-anything.md) with a capture, or [kit/roomkit](../../kit/roomkit/README.md) from a tape measure or plans | 3D Model Anything is documented, not run here. kit/roomkit is tested: it builds the room, measures it back from the geometry and scores matched camera views. |
| Design contract | [DESIGN.md](../repositories/design-md.md) with [kit/designmd](../../kit/designmd/README.md) | kit/designmd lints, diffs and exports to CSS, Tailwind, DTCG, Three.js materials and lights, Blender and GSAP easing. |
| Parameters | [kit/tunepanel](../../kit/tunepanel/README.md), or [Tweakpane](../repositories/tweakpane.md) for tuning alone | kit/tunepanel freezes a hashed preset and validates it; the production page reads the preset with no pane. |
| Mechanism figure | [Anatomy](../repositories/anatomy.md) | Documented: interactive isometric figures whose readouts come from the same model that moves the parts. |
| Renderer | [Three.js](../repositories/three-js.md); Blender for offline frames; [vork](../repositories/vork.md) only on verified hardware | Three.js is tested in this catalogue. vork is documented, not run. |
| Film | [cinetic](../repositories/cinetic.md) or one other director; [HyperFrames](../repositories/hyperframes.md) or [Remotion](../repositories/remotion.md) to compose; [kit/framecap](../../kit/framecap/README.md) to render | One director, one timeline. framecap renders seekable pages frame-exact. |
| Review | [Impeccable](../repositories/impeccable.md) or [Hallmark](../repositories/hallmark.md), [kit/designlint](../../kit/designlint/README.md), real frames | Design review plus technical checks. |

## Rejected alternatives

- **A generated image as the geometry.** Fine as a mood reference; it cannot carry real dimensions, and it quietly changes how the mechanism works.
- **Two parameter owners.** A pane and an animation library writing the same value is the silent last-writer-wins failure this catalogue has already measured with GSAP and Motion.
- **Tuning during the final render.** Live values are not reproducible. Freeze, hash, then render.
- **Several film directors on one film.** cinetic, Huashu Motion, Video Shotcraft and OneTake each want to own timing.
- **A splat for an editable room.** Gaussian Splatting reproduces how the views looked; it does not give you walls you can move.
- **vork on unverified hardware or for shipped work without reading its license.**

## Execution

1. **Board.** Write the brief and acceptance criteria. Sketch the shots on a tldraw board or in a shot list with stable IDs: establishing shot of the room, the console assembled, the exploded view, two close-ups of mechanisms, the reveal. List the console's named parts and the order they come apart.
2. **Evidence.** Measure the room (floor outline, ceiling height, doors, windows, furniture) and take reference photos from fixed positions, recording each position and lens. With a LiDAR device, capture with 3D Model Anything instead. Mark every dimension measured or inferred.
3. **Geometry.** Write the room as a kit/roomkit spec and build it: `node kit/roomkit/roomkit.mjs build room.json --out out/`. Check the measurement report against the spec. Model the console as named parts with real sizes and joints; keep decorative strokes (Rough.js) separate from the parts.
4. **Matched views.** Render the named cameras and compare them with the reference photos: `node kit/roomkit/roomkit.mjs compare ...`. Read the heatmap, fix the geometry where it disagrees, repeat until every view is within tolerance.
5. **Design contract.** Write `DESIGN.md` (or start from kit/tokenextract's draft of your own page), run `node kit/designmd/designmd.mjs lint DESIGN.md` until it shows no errors, add `materials` and `lighting` groups for the 3D look, and export: `export css`, `export three`, `export blender`, `export gsap`. Approve the revision and record its hash. Later changes go through `diff`.
6. **Parameters.** Write a parameter spec with bounds (light intensity, part spacing in the exploded view, camera distance, motion amplitude), mount kit/tunepanel on the scene, tune by eye on representative frames, then `freeze`. Validate the preset and store it with the scene ID and the approved `DESIGN.md` hash.
7. **Explainer figure (optional).** Ask Anatomy for an interactive figure of one mechanism, giving it the real numbers. Check the mechanism against your geometry and a real source before it goes in the film.
8. **Render.** Render the shots from the frozen preset. Render one frame twice and compare the images byte for byte. Record render evidence per shot: source revision, renderer and version, preset hash, frame range, size, color space and render time.
9. **Film.** Hand the shot list, rendered assets and licensed audio to one director (cinetic, or HyperFrames or Remotion for the composition) and render with kit/framecap. Review frames at the sizes they will be watched, check type, timing and audio, and encode the master with FFmpeg.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Board | Geometry, film | Shot manifest with stable shot IDs and the parts list | Every shot has an intent and an owner. |
| Evidence | Geometry | Capture manifest: units, axes, measured and inferred dimensions, photo positions | Rights recorded; private sources stay local. |
| Geometry | Renderer | GLB plus the roomkit spec and measurement report | Measured values match the spec within 1 mm. |
| Renderer | Matched-view check | PNG per named camera | Scores and heatmaps recorded; disagreements fixed or accepted in writing. |
| Design contract | Parameters, renderer, film | Approved `DESIGN.md` revision plus its exports | No lint errors; diff reviewed for every change. |
| Parameters | Renderer | Frozen preset (`kit.tunepanel/1`) with spec hash and SHA-256 | Validates; same frame twice gives identical images. |
| Renderer | Film | Rendered frames or clips with render evidence | Preset hash and source revision recorded per shot. |
| Film | Delivery | Master file plus the editable project | ffprobe checks; one final timeline. |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry** for the room and console models, **Interactive 3D** if the scene ships in a browser, **Expressive motion** for the exploded-view animation (one owner per property and clock), **Time contract** when one scene plays live and renders to film, **Motion and video** for the film (ffprobe checks, readable type, audio levels, reviewed frames), **Learning** when the film explains how the mechanism works, and **Delivery** (rights for every capture, font and track; a reproducible command for each artifact). Matched views inside tolerance, a lint-clean `DESIGN.md` and a validated frozen preset are Floor. When parts must fit together (a measured assembly), build each part as in [workflow 21](measured-blender-part.md) and run [kit/meshgate](../../kit/meshgate/README.md) on the assembly with the intended contacts declared, so clearance and interference are measured, not judged from a render; kit/roomkit still owns the room.

## Deliverables

Shot manifest and board snapshot; capture manifest with measured and inferred dimensions; room spec, GLB, measurement report, matched-view scores and heatmaps; console parts list and model; approved `DESIGN.md`, its hash and exports; parameter spec and frozen preset; render evidence per shot; the editable film project and the encoded master.

[Editable diagram](../diagrams/sketch-to-premiere.mmd)

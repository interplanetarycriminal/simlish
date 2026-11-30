# Visual direction and spatial production

How the V11 references (source G) fit together: sketch a plan, gather evidence, fix a style, tune parameters, render, and assemble one film. The working path is [workflow 20, sketch to premiere](../workflows/sketch-to-premiere.md).

![Board, evidence and design contract feed semantic geometry and tunable parameters; one renderer makes camera views that must fit the evidence before one director assembles the film](../diagrams/sketch-to-premiere.svg)

[Editable diagram](../diagrams/sketch-to-premiere.mmd)

## Keep the layers apart

Each layer is a separate, versioned artifact with one owner. A change in one should reach the others on purpose, not force a rebuild.

| Layer | What it is | What it is not |
| --- | --- | --- |
| Board | A cheap place to decide shots and parts | The geometry, or the edit timeline |
| Evidence | Measurements, photos and scans of a real place or object | A finished scene |
| Semantic geometry | Named, editable parts in real units | A generated illustration that quietly changes the physics |
| Design contract | `DESIGN.md`: token values plus the reasons for them | A renderer |
| Parameters | Bounded values tuned live, then frozen | A second animation timeline |
| Renderer | Whatever executes the selected shots | The authority on anything upstream of it |
| Final timeline | The one place shots are assembled | A place to fix geometry or style |

## Who owns what

| Responsibility | Pick one | Boundary |
| --- | --- | --- |
| Visual planning | [tldraw](../repositories/tldraw.md), or a JSON shot manifest | Export stable shot IDs; the board never becomes the timeline. A production deployment of tldraw needs its license key. |
| Room reconstruction | [3D Model Anything](../repositories/3d-model-anything.md) with a LiDAR capture, or [kit/roomkit](../../kit/roomkit/README.md) from measurements | Editable interiors. Choose [Gaussian Splatting](../repositories/gaussian-splatting.md) instead when what matters is how the captured views look, not editable geometry. |
| Mechanism explainers | [Anatomy](../repositories/anatomy.md), optionally with [Rough.js](../repositories/rough-js.md) strokes | Illustrative geometry is not proof of physics. Check the mechanism against a real source or a simulation. |
| Visual authority | [DESIGN.md](../repositories/design-md.md), checked and exported with [kit/designmd](../../kit/designmd/README.md) | Awesome DESIGN.md is a reference list and Designlang an extraction tool; neither is the contract. |
| Parameter tuning | [Tweakpane](../repositories/tweakpane.md) or [kit/tunepanel](../../kit/tunepanel/README.md) | It owns only the approved parameters. Nothing else (GSAP, Motion, Theatre.js, a scene editor) writes them at the same time. |
| Shot renderer | [Three.js](../repositories/three-js.md), Blender (headless, or through [Blender MCP](../repositories/blender-mcp.md)) or [vork](../repositories/vork.md) | Choose by the shot, the hardware, the format and the license. No shared scene or shader format is assumed between them. vork is a research preview under its own license. |
| Film method | [cinetic](../repositories/cinetic.md), [Lemo Opuscar](../repositories/lemo-opuscar.md), [Huashu Motion](../repositories/huashu-motion.md) or [Video Shotcraft](../repositories/video-shotcraft.md) | One director, one timing contract. |
| Final assembly | [Remotion](../repositories/remotion.md) or [HyperFrames](../repositories/hyperframes.md), rendered with [kit/framecap](../../kit/framecap/README.md) | Import validated, rendered assets only. |
| Review | [Impeccable](../repositories/impeccable.md), [Hallmark](../repositories/hallmark.md), [kit/designlint](../../kit/designlint/README.md) and looking at real frames | Geometry, color and playback need technical checks, not design skills alone. |

## Artifact contracts

These are this catalogue's proposals, not upstream formats. Use stable IDs and versioned JSON, and link to the existing [asset manifest](../../templates/asset-manifest.json) and [shot list](../../templates/shot-list.md) rather than copying their fields.

- **Board manifest.** Board version, shot ID, shape ID, intent, reference asset IDs, sequence, owner and approval. Keep real tldraw snapshots alongside it, with their schema version.
- **Capture manifest.** Capture ID, rights, a private source path, device, units, up axis, camera intrinsics and poses where known, measured and inferred dimensions kept apart, comparison frames, tolerances and status. Home scans, private photos and floor plans stay out of public repositories.
- **Style contract.** The approved `DESIGN.md` revision and hash, the token mapping for each renderer (CSS, Three.js, Blender), font rights, and approved exceptions. Lint and diff before approval. kit/designmd's `materials` and `lighting` groups are our own extension, kept separate from the upstream schema.
- **Parameter preset.** Scene ID, spec hash, values with units and bounds, seed, owner, approval and a SHA-256 over the canonical body. kit/tunepanel writes and validates this format. Freeze it before the final render.
- **Render evidence.** Shot ID, source revision, renderer and version, asset hashes, frame range, frame rate, size, color space, alpha, preset hash, observed render time and review findings. Leave a value null when it was not measured.

## Rules that the V11 references add

- A sketch is a decision surface; a scan is evidence; a style is a contract; a renderer executes. Keep them in separate files.
- Mark every dimension as measured or inferred, keep the capture's units and axes, and compare matched camera views against the evidence before calling a room done.
- Freeze parameters before final renders, then render the same frame twice and confirm the images are identical.
- Use Anatomy for explaining mechanisms, and never let a figure redefine how the real thing behaves.
- Choose one film director and one compositor. Do not run cinetic, Huashu Motion and Video Shotcraft on the same film.

## Beyond one measured room

This page covers a room that already exists, checked against photographs. A world with several rooms, ground, props and paths has its own manifest and checks: see [world building](../world-building/README.md) and workflows [40](../workflows/furnished-room.md) to [45](../workflows/miniature-film-showcase.md).

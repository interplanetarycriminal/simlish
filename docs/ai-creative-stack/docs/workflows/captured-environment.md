# Workflow 44: Captured environment

Bring an authorized capture of a real place into a world: decide whether it becomes a mesh, a splat or a measured room model, process it with the matching tool, keep a separate collider, and record scale, coverage and rights in the world manifest. Capture rules and training live in [workflow 13](spatial-reconstruction.md); this workflow is about what the capture becomes inside a world.

![Rights and consent come first, then overlapping photos; a choice between mesh, splat and measured room routes to Meshroom with Blender cleanup, to a trained splat cleaned in SuperSplat, or to a measured room model; all three get a separate collision proxy, then scale, coverage and viewer checks](../diagrams/captured-environment.svg)

## Objectives

- A rights record exists before any photo is processed: location permission, consent for people, a plan for faces, plates, screens and documents.
- The output type is chosen for its job: mesh to walk and collide, splat to look, measured room to edit.
- Absolute scale is checked against a known measurement in the scene, not assumed.
- Coverage is reviewed from viewpoints that were not capture positions; artifacts and holes are listed.
- A collision proxy exists as a separate simplified mesh. The splat or scan is never the collider.
- The result opens in the chosen viewer on the target device. A manifest entry records source, rights, scale, tolerance and the proxy.

## Prerequisites

- **Authorization.** Written permission and consent. Private interiors, faces and addresses never go into a public repository.
- **Photos.** Static subject, locked exposure, strong overlap; see the capture rules in [Gaussian Splatting](../3d-pipeline/gaussian-splatting.md).
- **Hardware.** [Meshroom](../repositories/meshroom.md)'s default photogrammetry comes from AliceVision and, per its own install notes, needs CUDA 11 or newer for depth maps. Splat training needs a CUDA GPU (see [hardware](../../HARDWARE.md)). SuperSplat needs a WebGPU browser.
- **Tools.** Meshroom, [Gaussian Splatting](../repositories/gaussian-splatting.md), [SuperSplat](../repositories/supersplat.md), [Blender](../repositories/blender.md), [kit/meshgate](../../kit/meshgate/README.md), and [kit/roomkit](../../kit/roomkit/README.md) for a measured room.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Walkable, collidable surface | Meshroom (AliceVision), then Blender cleanup and decimation | A mesh with topology and UVs. Textureless, reflective and moving subjects fail. |
| How it looks, from many views | Gaussian Splatting, then SuperSplat to crop and tidy | Visual only. SuperSplat imports PLY, SPLAT, KSPLAT, SPZ, SOG and exports PLY, SPLAT, SOG, SPZ or a standalone viewer. |
| Editable interior | roomkit from measurements, or [3D Model Anything](../repositories/3d-model-anything.md) with a LiDAR capture | A semantic room you can change, checked by matched cameras. |
| Overlap of Meshroom and trainers | Choose one splat trainer | Meshroom has a splat plugin (MrGSplat), a separate repository not read here; Gaussian Splatting is the reference trainer. |
| Collider | A simplified mesh built from measured geometry | Physics needs surfaces; a splat has none. |

## Rejected alternatives

- **Treating a scan as a building.** There are no doors, walls or levels in a mesh or a splat.
- **A splat PLY into a mesh parser.** It holds Gaussian attributes, not faces. Conversion to a mesh is lossy and unverified here.
- **Photogrammetry for a moving or glossy scene.** Matching fails; use a splat only if it is static, or model the room.
- **Single-image 3D generators** ([TRELLIS.2](../repositories/trellis-2.md), SAM 3D) when photographs of the place exist. They invent the unseen sides.
- **Publishing the scene to a third-party viewer service** without checking what it uploads and who can see it.

## Execution

1. **Rights.** Write the record. Decide faces, plates and screens: blur, remove or avoid. Stop if consent is missing.
2. **Capture.** Photograph with overlap in orbits at several heights; include a known-length reference (a measured tape or a door frame) in at least some frames. Keep the camera data if available.
3. **Choose the output.** Mesh to walk, splat to look, room to edit. A world can hold more than one for different jobs, each with its own manifest entry.
4. **Reconstruct.** Meshroom for the mesh path; the trainer for the splat path. Record settings and versions.
5. **Clean.** Blender for mesh cleanup, scale fix from the reference and decimation, with meshgate checks after. SuperSplat for cropping floaters (select the outside of a box or sphere, preview the count, delete).
6. **Scale.** Measure the known reference in the result and apply one scale factor. Record it and the residual.
7. **Proxy.** Build a separate collider from the cleaned mesh or from measurements; record its tolerance against the scan.
8. **Review.** Look from viewpoints that were not capture positions; list holes, floaters and ghosts; verify on the target device in the chosen viewer.
9. **Manifest.** Add the entry: id, representation, source, rights, scale, bounds, proxy, viewer.
10. **Privacy pass.** Search the result and the cache for faces, plates, addresses and screens before sharing.

## What is proven and what is proposed

- **Documented, not run:** Meshroom's node framework and its AliceVision dependency, SuperSplat's import and export lists and WebGPU requirement, the splat licensing notes in workflow 13.
- **Tested by the catalogue's own tools:** roomkit's matched-camera loop and splatview's renderer on synthetic data. No real capture was processed.
- **Proposed:** the three-way choice, the scale-reference rule, the separate proxy and the manifest entry.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Rights record | Everyone | Text with permissions and consents | Exists before processing; names exclusions |
| Capture | Reconstruction | Photos plus any camera data | Overlap and sharpness reviewed; reference visible |
| Meshroom | Blender | Mesh and texture files; graph file | Settings kept; scale unknown until step 6 |
| Trainer | SuperSplat | Splat PLY | A splat, not a mesh; iterations recorded |
| SuperSplat | Runtime viewer | SOG, SPZ, PLY or standalone viewer | Opens in the target renderer; size fits budget |
| Cleanup | Manifest | Scale factor, bounds, proxy mesh | Residual against the reference stated |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry** for any mesh, **Interactive 3D** for the viewer on target hardware, and **Delivery**. See [workflow 13](spatial-reconstruction.md) for training metrics. Proposed starting values:

- **Floor.** Rights record present; scale checked against a known length with the residual written; proxy exists and is separate; the output opens in the target viewer; no faces, plates or addresses in anything shared.
- **Reflex.** Held-out views reviewed; floaters and holes listed and either fixed or declared; file size and frame time measured on the device.
- **Finish.** Color grade matched to the rest of the world; the splat's view-dependent shine checked at the camera positions used in the film.

## Deliverables

The rights record, capture notes, reconstruction settings and versions, the cleaned mesh or splat, the proxy mesh, scale record, review notes with views, viewer and device record, the manifest entry, and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/captured-environment.mmd)

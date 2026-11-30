# Workflow 22: Generated mesh hardening

Take a generated mesh to a profile-checked, rigged, runtime-tested asset without blanket hole filling or decimation. The input can come from [TRELLIS.2](../repositories/trellis-2.md), another image-to-3D model from [image to 3D](../3d-pipeline/image-to-3d.md), or [kit/inflate3d](../../kit/inflate3d/README.md). The worked example is an original game character with a closed body and an open cloak, delivered as a GLB to a browser or Godot runtime.

![A generated mesh is kept as delivered and measured raw; each part is routed by profile (closed solid, open surface or non-mesh); targeted repairs, optional retopology, UVs and a rig follow; the export is checked independently and played in the target, and failures return to repair](../diagrams/generated-mesh-hardening.svg)

## Objectives

- The generator's output is kept byte for byte. Every repair writes a new version that names the one it consumes.
- Each part has a declared profile: the body is a closed solid, the cloak and hair cards are open surfaces, and any splat or point cloud leaves the mesh path.
- Every defect is named before it is fixed, and fixed where it is. No global hole fill, merge or decimation on the whole asset.
- The rigged export passes the profile's gates on the exported file, and the character deforms and plays correctly in the target runtime.
- Every gate is reported PASS, FAIL, UNKNOWN or N/A with its stage and frame. A required UNKNOWN means NEEDS REVIEW, not done.

## Prerequisites

- **Rights** to the input image and to the generator's weights for this use. TRELLIS.2's default pipeline pulls third-party models with their own terms; see [SECURITY.md](../../SECURITY.md).
- **Hardware.** A generator needs its own GPU and environment (TRELLIS.2 documents at least 24 GB). Everything after generation runs on CPU: Blender, [trimesh](../repositories/trimesh.md) and [kit/meshgate](../../kit/meshgate/README.md). kit/inflate3d needs no GPU.
- **A pinned Blender** and a reviewed script or one MCP bridge in a disposable environment. Record the runtime with `kit/meshgate/meshgate.py probe`.
- **A target runtime** with a loader check, such as the [Blender GLB fixture's](../../fixtures/blender-glb/README.md) for Three.js.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Generation | One of TRELLIS.2, Stable Fast 3D, SAM 3D Objects, or kit/inflate3d | One generator per asset. TRELLIS.2 output can be non-manifold or open, so it is measured before anything else. kit/inflate3d is tested in `kit/run-tests.py`. |
| Raw and exported measurement | [kit/meshgate](../../kit/meshgate/README.md) `check`, with [trimesh](../repositories/trimesh.md) underneath | Reads the file without repairing it. kit/meshgate is tested in `kit/run-tests.py`. |
| Evaluated measurement in Blender | `kit/meshgate/meshgate.py blender-check`; [scripts/blender/validate_asset.py](../../scripts/blender/validate_asset.py) for UVs, color spaces and rig weights | validate_asset.py is tested on the catalogue's Blender fixture. |
| Repair | Blender, through `bpy.data` and `bmesh` on named regions | Fixes you can read in a diff, applied to the parts that need them. |
| Retopology | Blender for deforming areas; [MeshAnything V2](../repositories/meshanything-v2.md) only for small static props | See [retopology](../3d-pipeline/retopology.md). Only where the generated topology cannot deform. |
| Rig | [UniRig](../repositories/unirig.md) to predict, Blender to correct; or [kit/autorig](../../kit/autorig/README.md) for simple chains | See [rigging and skinning](../3d-pipeline/rigging-and-skinning.md). |
| Visual review | `kit/meshgate/meshgate.py contact-sheet`, test-pose renders, a person | Proportion, silhouette and deformation are judged on real renders. |

## Rejected alternatives

- **Fill every hole.** It closes the cloak, the eye sockets and the hair cards that were meant to be open, and invents geometry where the generator was unsure.
- **Decimate a rigged mesh.** Collapsing edges breaks weight painting, shape keys and edge loops at the joints. Reduce before rigging, on a new version, or retopologize.
- **Trust the generator's preview.** A turntable hides non-manifold edges, flipped faces and self-intersections.
- **One profile for the whole character.** Demanding volume from a cloak or allowing boundaries on the body both pass the wrong thing.
- **Force a splat through the mesh census.** A Gaussian PLY is not a mesh; it has its own [validation list](../3d-pipeline/gaussian-splatting.md#validation-list).
- **Two writers on one scene.** An MCP bridge and a script editing the same `.blend` at once.

## Execution

1. **Keep the original.** Store the generator's file as `<asset>_original_v001.glb` with its SHA-256, the generator, its version and its settings. Never edit it.
2. **Measure raw.** `python kit/meshgate/meshgate.py check <asset>_original_v001.glb --spec spec.json --out raw-report.json`. Record what the generator really made: real-world size (some generators normalize to a unit box), up axis, shells, boundary edges, over-connected edges, flipped regions, self-intersections.
3. **Route by profile.** Split the mesh into parts and declare a profile for each in the spec: closed solid (body, boots), open surface (cloak, hair cards), non-mesh (anything delivered as splats or points goes to the [Gaussian Splatting](../3d-pipeline/gaussian-splatting.md) checks and leaves this workflow).
4. **Scale and orient.** Set the real height from the brief, in meters, and the facing direction, as one recorded transform. Apply it. Write `<asset>_refined_v002`.
5. **Repair what the report names.** For each defect, fix that region: weld a seam that should be closed, delete an interior shell, flip a reversed patch, separate an intersecting fold. Re-run the census after each batch. Leave open what the profile says is open.
6. **Retopologize only where needed.** Joints and the face need loops that deform; static parts can keep the generated topology if it passes. Transfer UVs and material attributes to the new topology, or rebake them, as [retopology](../3d-pipeline/retopology.md) describes.
7. **Rig and pose.** Predict or build the skeleton, correct it in Blender, normalize weights, limit to four influences for glTF, and render test poses at each joint's limit. Check the cloak at the test poses: no crossing into the body, correct back faces.
8. **Look.** Render the contact sheet and the test-pose sheet. A person accepts silhouette, proportion and deformation, or sends it back to step 5 or 7.
9. **Export and re-measure.** Export the rigged GLB, run `blender-check` and `check` on it, and `validate_asset.py` for UVs, color spaces and rig weights. Each report names its stage (exported), frame (world) and frame number.
10. **Run it in the target.** Load the GLB, play every clip, seek to a pose and back, and confirm size, up axis, skin and clip names. Failures go back to step 5, 6 or 7 as the report points.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Generator | Raw measurement | Original GLB, OBJ or PLY, unchanged | SHA-256, generator version and settings recorded |
| Raw measurement | Repair | Raw report plus the spec with a profile per part | Every defect named with its location |
| Repair | Retopology, UVs | Refined `.blend` and GLB, new version | Consumes the original by name; census rerun |
| Retopology and UVs | Rig | `.blend` with UVs and materials | UVs present; color spaces correct |
| Rig | Export | Rigged `.blend`, test-pose renders | Normalized weights, at most four influences, poses accepted |
| Export | Target | GLB, meters, +Y up | Profile gates pass on the exported file; clip names and durations listed |
| Target | Delivery | Import and playback record | Size, axes, skin and clips as specified |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry** per part with the declared profile (named stage and frame; UNKNOWN never counts as a pass), **UVs and materials**, **Rigging** with test poses, **Physics and animation** if clips are baked, **Interactive 3D** or **Gameplay** in the target, and **Delivery** (rights for the input image and weights, the original kept, a command for each artifact). The [verifiable Blender guide](../verifiable-blender/README.md#asset-profiles) lists which gates apply to which profile.

## Deliverables

The original file and its hash; raw, evaluated and exported meshgate reports; the spec with per-part profiles; each versioned stage (`refined`, `retopologised`, `uv-ready`, `rigged`) with what it consumes; `validate_asset.py` reports; contact sheet and test-pose renders with the reviewer's decision; the delivered GLB and its hash; the target playback record.

[Editable diagram](../diagrams/generated-mesh-hardening.mmd)

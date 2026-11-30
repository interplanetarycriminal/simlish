# Workflow 25: Game-ready character

Take a generated or hand-made character draft to an engine-ready asset: a budget first, a game mesh with ornament, layered materials baked to delivery maps, a rig and clips, a cloak with one driver per chain, then an export that is measured as a file and run on the target device. The worked case is an original cloaked warrior, not the protected art of the post that inspired it. The method is from source K (V9); the numbers are yours. Nothing here was run, so every step is a proposal checked by gates, not a tested recipe.

![A budget and a kept draft lead to a frozen game mesh. Maps and the rig branch from it, and the cloak follows the rig. Both join at export. A census must be within budget before the engine run, and a failure patches the mesh. The engine run ends in an evidence bundle](../diagrams/game-ready-character.svg)

## Objectives

- A written budget before any geometry reduction: engine and version, target device, triangles, vertices, material sections, texture size, bones, per-mesh bone limit, influences per vertex, LODs and required clips.
- Each artifact has one owner and a version: source, game mesh, material source, delivery maps, authoring rig, game rig and clips, evidence.
- Every cloak chain has one driver, baked or engine-side, and passes the test poses.
- The exported file, not the `.blend`, is counted against the budget. The engine run records draw calls and frame time on the target device.
- Before and after figures use identical camera, light, pose and device. A figure not measured is null.

## Prerequisites

- **Blender**, the build the project pins. The catalogue's fixtures used 5.2.2 LTS. Do not upgrade for this job.
- **A character you may use**, with a rights record for the draft, the generator and any reference.
- **Kit tools**: [kit/charbudget](../../kit/charbudget/README.md), [kit/meshgate](../../kit/meshgate/README.md), [kit/runtimegate](../../kit/runtimegate/README.md), and as needed [kit/atlaspack](../../kit/atlaspack/README.md), [kit/springbake](../../kit/springbake/README.md) and [kit/retarget](../../kit/retarget/README.md).
- **A target** engine and a real device. Godot, Three.js or Unreal, whichever the project uses.
- **No add-on is required.** Read the [compatibility matrix](../blender-technical-artistry/addon-compatibility.md) before enabling any, and use the [security notes](../../SECURITY.md).
- Related: [workflow 11](3d-asset-factory.md) for generation, [12](animation-ready-character.md) for rig tests, [21](measured-blender-part.md) and [22](generated-mesh-hardening.md) for measured and hardened geometry.

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Draft | [TripoSG](../repositories/triposg.md), [Hunyuan3D 2.1](../repositories/hunyuan3d-2-1.md) or [TRELLIS.2](../repositories/trellis-2.md) through workflow 11, or manual | A draft is reference geometry. Keep it unchanged |
| Game topology | Blender retopology | [MeshAnything V2](../repositories/meshanything-v2.md) caps at 1,600 faces, so it cannot make a detailed character |
| Ornament | Geometry Nodes, [Tissue](../repositories/tissue.md) or [Sverchok](../repositories/sverchok.md); pick one | Freeze it, then bake or drop the detail |
| Hard parts | Workflow 21 and the [Assembly Skill](../repositories/blender-mcp-assembly-skill.md) method | Measured parts with a written connection map |
| UVs | Native, or [UVgami](../repositories/uvgami.md) | See [UV, materials and atlas](../blender-technical-artistry/uv-materials-atlas.md) |
| Layers and bakes | [Ucupaint](../repositories/ucupaint.md) or native nodes, then a Blender bake | Layers are source; bakes are delivery |
| Atlas | A test, then [Material Combiner](../repositories/material-combiner.md) or kit/atlaspack | Not by default |
| Rig | [UniRig](../repositories/unirig.md) first pass or a native armature | Correct it in Blender either way |
| Correctives | [ActionPoser](../repositories/actionposer.md), optional | Bake before export |
| Cloak | One authority per chain, see [cloaks](../blender-technical-artistry/cloaks-and-secondary-motion.md) | Baked clips repeat; engine systems react |
| Export | GLB or FBX by target; [PSK/PSA](../repositories/psk-psa.md) only if the pipeline reads them | The engine imports the file |
| Agent access | One of [Blender MCP](../repositories/blender-mcp.md) or the [Bridge](../repositories/blender-mcp-bridge.md) | One writer per scene |

## Rejected alternatives

- **Reducing triangles before the budget exists.** You cannot tell when to stop.
- **An atlas by default.** It can break transparent or tiling materials and may not change draw calls.
- **A cloth cache as an interactive cloak.** A baked clip repeats; it never reacts.
- **Constraints left in the export.** glTF has none, so the engine sees nothing.
- **Blender's counts as draw calls.** Shadow, depth and transparency passes change the real figure.
- **Every add-on installed.** Each is optional and several are unmaintained or untested on current Blender.
- **The skill's `finalize()` on a rigged mesh.** It applies transforms and resets origins.

## Execution

1. **Budget and runtime.** Write the target block in the manifest. Record the Blender build with `meshgate probe` and the add-on versions you will enable.
2. **Keep the draft.** Store the generator output unchanged with its SHA-256, the generator and the rights note. Run workflow 22 if it is a generated mesh. Record source triangles and vertices.
3. **Game mesh.** Retopologize with loops at shoulders, elbows, hips, knees and neck, and anchor loops where the cloak attaches. Add ornament, then freeze it. Build hard parts through workflow 21. Count evaluated triangles now, against the budget, not at the end.
4. **UVs.** Unwrap on frozen topology. Check seams, stretch, padding and texel density. A topology change from here sends you back to this step.
5. **Layers and bakes.** Author layers, bake the high-res reference onto the game mesh, and write each channel with its correct color space. Record resolution per map.
6. **Atlas decision.** Test it as the [material delivery diagram](../diagrams/material-delivery.mmd) shows. Keep the cloak's transparency separate unless a test shows the merge holds.
7. **Rig.** Make the skeleton, correct bind pose and hierarchy, separate deform from control bones, normalize weights to at most four influences. Run the workflow 12 test poses.
8. **Clips.** Make idle, turn, walk, run and stop. Hand-key, retarget BVH with kit/retarget, and clean curves with the native Graph Editor.
9. **Cloak.** Name each chain, choose its authority, bake the offline ones to deform bones and run the cloak test poses. Keep the authoring rig in a separate `.blend`.
10. **Export.** Choose the format by target. Record the exporter, its settings, axes and units. Re-import and compare bones and clip names.
11. **Census.** Run `charbudget` on the exported GLB and `meshgate check` on the same file. Compare with the budget. On a miss, patch the smallest cause (a section merge, a bone cut, a map size) and rerun from the step it affects.
12. **Engine run.** Import in the target, then record material sections, draw calls, texture memory and frame time on the device, with deformation screenshots from the test poses. kit/runtimegate binds the results to hashed evidence.
13. **Before and after.** Report the draft and the final asset under the same camera, light, pose and device: triangles, vertices, material slots, draw calls, texture memory, bones, influences, frame time, visual error and clipping.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Brief | Every step | Manifest target block | Engine version, device and every budget number present |
| Draft | Game mesh | Original GLB or OBJ, hashed | Byte-identical; rights recorded |
| Game mesh | UVs, rig | `.blend`, topology frozen | Evaluated triangles within budget; scale applied |
| UVs | Layers | `.blend` with UV sets | No stretch, padding set, texel density consistent |
| Layers | Atlas, export | Baked images | Color spaces; resolution; opacity kept apart |
| Rig | Clips, cloak | `.blend` authoring rig | One root; at most 4 influences; deform and control split |
| Cloak | Export | Baked deform-bone keys, or an engine config | One driver per chain; frame range and rate recorded |
| Export | Census | GLB, FBX or PSK and PSA | Re-import matches; clip names survive |
| Census | Engine | Reports with hashes | Within budget; no required UNKNOWN |
| Engine | Delivery | Profile and screenshots | Measured on the target device |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry**, **UVs and materials**, **Rigging**, **Physics and animation** and **Delivery**. A required gate that was not run is UNKNOWN, which makes the result NEEDS REVIEW. Floor: every artifact opens, the budget numbers are met on the exported file, weights are normalized, constraints are baked, and the engine run loads and animates. Reflex: test poses and cloak tests show no clipping or jitter above the thresholds written in the brief. Finish: LODs and a second-light check.

## Deliverables

The manifest with the target block and each artifact's version; the hashed draft; the `.blend` sources; the delivery maps; the baked clips and the cloak chain list; the exported file with its SHA-256; census and meshgate reports; the engine profile and test-pose screenshots; the before and after table; and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/game-ready-character.mmd)

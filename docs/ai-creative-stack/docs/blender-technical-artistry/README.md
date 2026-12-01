# Blender technical artistry

How to turn a generated character into an engine asset you can defend, and then show it properly. A generated mesh is a draft. The asset is what survives a budget, a rig, a cloak, an export and a run on the target device. This area adds thirteen Blender references (88 to 100, source K, V9) and two workflows: [workflow 25, game-ready character](../workflows/game-ready-character.md) and [workflow 26, character showcase](../workflows/character-showcase.md).

![A brief and budget lead to a source, then geometry. Surface and rig branch from frozen geometry and join in one versioned asset, which feeds a game export and a showcase. Both are proven by different checks. A bridge and skill write to geometry as one writer](../diagrams/technical-artistry.svg)

[Editable diagram](../diagrams/technical-artistry.mmd)

## Where this comes from

Source K is a user-supplied transcript of a Blender technical-artistry post (V9) that lists 13 projects. The post URL and author were not supplied. Every upstream was read at a pinned commit. **None was installed or run here**; the only Blender in this catalogue is 5.2.2 LTS, used by the existing fixtures. Everything below about the add-ons is "documented", and every handoff between them is "proposed". Read the [compatibility matrix](addon-compatibility.md) before installing anything, because the declared Blender ranges differ a lot.

## Native first

The new add-ons are optional. Each row names what Blender already does (general practice) and when the add-on earns its place.

| Job | Native Blender | Add-on here | Pick the add-on when |
| --- | --- | --- | --- |
| Agent access | Reviewed headless script ([workflow 21](../workflows/measured-blender-part.md)) | [Blender MCP Bridge](../repositories/blender-mcp-bridge.md), [Assembly Skill](../repositories/blender-mcp-assembly-skill.md) | Interactive modeling helps, and you accept one writer and a loopback bind |
| UVs | Seams, Unwrap, Smart UV Project | [UVgami](../repositories/uvgami.md) | Dense or many-part meshes, and the engine terms suit the work |
| Layered materials | Shader nodes, then a bake | [Ucupaint](../repositories/ucupaint.md) | You need editable layers and masks per channel |
| Atlas | One bake, or manual packing | [Material Combiner](../repositories/material-combiner.md) | Many small compatible materials, and you test every channel after |
| Ornament | Geometry Nodes | [Sverchok](../repositories/sverchok.md), [Tissue](../repositories/tissue.md) | A list-based node graph, or tessellation over a base surface |
| Secondary motion | Constraints, cloth, rigid body, then bake | [Spring Bones](../repositories/springbones.md) | A throwaway experiment, tested on your build |
| Pose correctives | Drivers and shape keys | [ActionPoser](../repositories/actionposer.md) | Corrective poses authored as actions |
| Curve cleanup | Graph Editor | [AnimAide](../repositories/animaide.md) | Local-space edits, on a Blender it was checked against |
| Lighting | Area lights and HDRI | [LeoMoon LightStudio](../repositories/lightstudio.md) | Reusable light profiles for showcase renders |
| Camera shake | Noise on f-curves | [Camera Shakify](../repositories/camera-shakify.md) | Captured handheld motion on a hero shot only |
| Unreal files | glTF or FBX | [PSK/PSA](../repositories/psk-psa.md) | The target pipeline reads PSK and PSA |

## Who owns what

Every row below has one writer. Two writers on one thing is the failure this guide exists to prevent.

| Thing | One owner | Why it matters |
| --- | --- | --- |
| The Blender scene during a session | One bridge or one script | [Blender MCP](../repositories/blender-mcp.md) and the seehiong bridge are alternatives. Neither shares a scene with the other |
| Topology | Whoever froze it | UVs, weights and baked maps all depend on it. A change means redoing them or transferring them with a check |
| Each bone's motion | Clip, constraint, spring or engine system, never two | Two drivers on one bone cause the jitter and tearing found late |
| Each cloak chain | One authority, see [cloaks](cloaks-and-secondary-motion.md) | Baked clips repeat; engine systems react |
| Material channels at delivery | The bake | Layers and node graphs do not reach engines |
| The export contract | One manifest with a version | The engine imports the file, not the .blend |

## The artifacts and their named fields

Extend [templates/asset-manifest.json](../../templates/asset-manifest.json) with these keys for a character. All are **proposed**; use null for anything not measured, and mark each figure documented, observed or untested. Never invent a performance number.

| Artifact | Format | Named fields |
| --- | --- | --- |
| High-res source | `.blend`, GLB or OBJ, kept unchanged | `source_triangles`, `source_vertices`, `generator`, `sha256`, `source_rights` |
| Game mesh | `.blend`, GLB | `evaluated_triangles`, `evaluated_vertices`, `lod_budgets`, `uv_sets`, `bounds_m`, `scale_applied` |
| Material source | `.blend` with layers | `layers`, `bake_resolution`, `channel_map`, `color_spaces` |
| Delivery maps | PNG, KTX or similar | `atlas_channel_mappings`, `material_slots`, `texture_memory_mb`, `texel_density` |
| Authoring rig | `.blend` | `control_bones`, `deform_bones`, `cape_chain_ids`, `simulation_mode` |
| Game rig and clips | GLB, FBX, or PSK and PSA | `bone_count`, `max_influences`, `bake_frame_range`, `bake_rate`, `clip_names`, `importer` |
| Presentation scene | `.blend` | `light_profile`, `cameras`, `exposure`, `frame_range` |
| Evidence | reports, screenshots | `target_engine_version`, `target_device`, `draw_calls_measured`, `frame_time_ms`, `addon_versions`, `evidence_links` |

Record the coordinate and scale conventions once, as the [export contracts](../3d-pipeline/export-contracts.md) page asks. A GLB is meters and +Y up; Blender is +Z up.

## Procedural ornament

Sverchok and Tissue both make surface pattern detail, so they are alternatives for one object: pick one, or use native Geometry Nodes. Tissue is the direct choice for tessellating a component over a base surface (armor scales, trim). Sverchok suits list-based parametric work. Both leave live geometry, so the rule is the same: measure the triangle cost against the character budget, freeze the geometry, then bake high-frequency detail into maps or drop it. Tissue's cost is roughly base faces times component triangles, which makes it easy to blow a budget by accident. Neither belongs on a mesh that is already skinned.

## Measured assembly

For hard-surface parts and props, use the measured path in [workflow 21](../workflows/measured-blender-part.md) and [workflow 22](../workflows/generated-mesh-hardening.md). The Assembly Skill adds a method that fits: a written connection map, size=2 cubes, bmesh beams and overlap checks. Its `finalize()` is for static props only. On a rigged asset it applies transforms, resets origins and shades smooth, which changes the bind pose.

## The Hollow Warden case, checked

The post reports reducing a generated asset from 395,358 triangles to a mesh described as "80k", with 129 bones of which 78 serve the cloak. These are the author's figures and were not reproduced.

| Claim | Arithmetic | Result |
| --- | --- | --- |
| 395,358 to 80,000 triangles | 1 - 80,000 / 395,358 | 79.8% fewer, a 4.94 times reduction |
| "80k" means 75,000 to 85,000 | same formula at each end | 78.5% to 81.0% fewer |
| 78 of 129 bones serve the cloak | 78 / 129 | 60.5%, leaving 51 for everything else |

The arithmetic holds. What is missing matters more: the exact final count, hardware, engine, draw calls, frame time, texture size and deformation quality. So it shows a priority, a budget set first and most bones spent on the cloak, and not a target. A 129-bone rig can exceed platform or per-section limits, so [kit/charbudget](../../kit/charbudget/README.md) counts bones, influences and sections against your own target.

## What is proven here

Nothing in this area was run. The existing [verifiable Blender](../verifiable-blender/README.md) tools were tested on Blender 5.2.2 and are the gates the workflows reuse. Kit tools named below are built to support these workflows: [kit/charbudget](../../kit/charbudget/README.md), [kit/retarget](../../kit/retarget/README.md), [kit/springbake](../../kit/springbake/README.md), [kit/atlaspack](../../kit/atlaspack/README.md), [kit/loopgate](../../kit/loopgate/README.md), [kit/runtimegate](../../kit/runtimegate/README.md) and [fixtures/character-studio](../../fixtures/character-studio/README.md). Read their pages for what each one measured.

## Pages in this area

- [UV, materials and atlas](uv-materials-atlas.md): UV engine choice, layer to bake to atlas, channel contract.
- [Cloaks and secondary motion](cloaks-and-secondary-motion.md): one authority per chain, baking, test poses.
- [Add-on compatibility](addon-compatibility.md): declared Blender range, license, install route and native alternative for each add-on.

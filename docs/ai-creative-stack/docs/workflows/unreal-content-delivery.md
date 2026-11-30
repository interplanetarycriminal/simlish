# Workflow 37: Unreal content delivery

Bring made things into Unreal and prove they survived: a character with its clips, sockets and events, and a world tile grown from rules. Content is measured before import, reopened after it, and played before anyone calls it delivered.

![Spatial rules become one tile, with node schemas queried first. Source assets pass budget, mesh and rig checks, then one importer. Reopened content must match, a test map plays the clips and walks the tile, and a package keeps the graph, seed, assets and evidence](../diagrams/unreal-content-delivery.svg)

## Objectives

- Character: the skeleton, scale, skin weights, clips, sockets and event times in Unreal match the source, read back from a reopened project.
- World: one representative tile generated from recorded rules and a seed, with counts, bounds and exclusions measured, and the same result on a second run.
- A test map where the character walks the tile and each clip plays, inside a measured frame budget on the target machine.
- A package that contains the assets, the graph, the seed, the import settings and the evidence.

## Prerequisites

- **Unreal chosen for a reason** in the brief, at a pinned version. [Unreal notes](../runtime-verification/unreal.md) list what each version exposes. This workflow does not need the MCP plugin.
- **Rights** for every mesh, texture, clip and sound, kept apart from the engine's license and from sample content. Template content stays in your project and out of public repositories.
- **Source assets** that already passed their own checks: [workflow 21](measured-blender-part.md) or [workflow 22](generated-mesh-hardening.md) for geometry, [rigging and skinning](../3d-pipeline/rigging-and-skinning.md) for the rig.
- **A contract.** The [runtime contract](../../templates/runtime-contract.schema.json) for what the game must do with the content, and a one-page spatial rule sheet for the world.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Character budget before import | [kit/charbudget](../../kit/charbudget/README.md) | Triangles, sections, textures, bones, influences, clips, sockets, events against a target |
| Mesh census | [kit/meshgate](../../kit/meshgate/README.md) | Same gates as everywhere else, before the engine sees it |
| Motion onto the rig | [kit/retarget](../../kit/retarget/README.md) | Foot contact and joint checks before import |
| Secondary motion that ships as a clip | [kit/springbake](../../kit/springbake/README.md) | Deterministic. Nothing to port |
| A worked character | [fixtures/character-studio](../../fixtures/character-studio/README.md) | Five roles, three actions, sockets, a playable scene |
| Authoring and export | [Blender](../repositories/blender.md) with [glTF-Blender-IO](../repositories/gltf-blender-io.md), or FBX | One export command, recorded |
| Skeletal import | FBX through the documented importer at 5.7 | Interchange FBX is labeled experimental at 5.7, and its runtime node does not take skeletal meshes or animation. Static props may use glTF |
| Repeated placement | PCG, through `PCGToolset` in 5.8, the editor at 5.7 | Only when rules repeat. One prop is placed by hand |
| Batch import and read-back | Editor Python | Editor only. Never a runtime dependency |
| Runtime effects | Niagara authored in Unreal | Effects do not port. [Effekseer](../repositories/effekseer.md) graphs are not Niagara graphs; its README lists an Unreal runtime, which is a second effect system |

## Rejected alternatives

- **Trusting the import thumbnail.** It shows the bind pose of the right mesh at the wrong scale with the right name.
- **Changing importers to fix one asset.** Two importers, two axis conventions, one skeleton.
- **A whole world before one tile.** A wrong exclusion rule is cheap at 400 points and expensive at 400,000.
- **A graph screenshot as proof.** It shows links, not output.
- **Simulating cloth, tails and cables at run time by default.** Bake, then measure whether the live version is worth it.
- **Moving a project to a newer engine for a toolset.** Version changes are their own work, tested on a copy.
- **One mesh, one material, one draw call each** for a thousand instances. Use instancing, and count.

## Execution

**Character**

1. **Budget.** Write the target: triangles, sections, textures, bones, the influence limit the project sets, clip list, sockets, event list, and the frame budget on the target machine. Run `kit/charbudget` on the GLB and fix in the source.
2. **Pivot and units.** The skeletal pivot is the root bone. Static props sit at the origin. Model in meters, record the exporter's scale, and set it in one place.
3. **Names that carry meaning.** Collision proxies `UCX_`, `UBX_`, `UCP_` or `USP_` plus the exact render mesh name and a number. Static sockets `SOCKET_` plus the mesh name. One animation per file and one skeleton for the character, with later clips imported onto that skeleton.
4. **Export.** One command, recorded: tool versions, axes, units, triangulation on, tangents written. Keep FBX and GLB apart and hash both.
5. **Import.** One importer, its settings saved as a file or a script, run on a copy. Read the log. Warnings count.
6. **Read back, reopened.** In a new process list the skeleton (bone names, parents, rest pose), sections and materials, influence counts, clip names with length and frame count, sockets with transforms, collision shapes. Compare with the source list.
7. **Events.** Footsteps and hit frames are authored or scripted in Unreal unless the project has an importer that carries them. Compare their times with the source event list, in seconds.

**World tile**

8. **Rule sheet.** What repeats, spacing, slope and height limits, exclusion zones, density per area, seed, expected count range and what must never overlap.
9. **Query, then build.** Read the installed PCG skill and an example graph. Query the schema of each node before adding it. Build the smallest graph that places one kind of thing on one tile.
10. **Measure.** Count, bounds, spacing, exclusion violations, attributes and their types. Rerun with the same seed: equal. Change the seed: different, and still legal.
11. **Save, close, reopen, regenerate.** Same numbers. If generation happens at run time, record when, how long, and on which machine.

**Together**

12. **Test map.** The character walks the tile, every clip plays at least twice, sockets hold a prop, collision stops the capsule, nothing floats or sinks, shadows read. Cases at 60 and 20 frames per second, through [workflow 36](tested-gameplay-feature.md).
13. **Budget, measured.** Frame time, draw calls and memory on the target machine with the target count. A number from a development machine is not the target's number.
14. **Repair and stop.** Fix in the source and re-import, never on the imported copy. Stop at the retry cap.
15. **Package.** Run the packaged build. Keep the graph, seed, settings, source files, hashes and evidence together.

A cinematic render of the same content is optional and follows the [cinematic pipeline](../cinematic-pipeline/README.md).

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Artist | Budget check | GLB, meters, named bones, clips, sockets | Within target; influences and sections counted |
| Exporter | Importer | FBX or GLB plus settings file | Axes, units, triangulation, hashes |
| Importer | Read-back | Reopened project | Bones, clips, sockets, collision equal the source list |
| Designer | World builder | Rule sheet with seed and limits | Testable numbers, named exclusions |
| World builder | Read-back | Graph, parameters, seed, point report | Same seed, same result; exclusions hold |
| Content | Gameplay | Test map and contract | Cases pass at two rates |
| Delivery | Release | Package plus manifest of hashes | Runs, and matches the approved revision |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry** (measured source, declared profiles), **Rigging** (single root, weights, clip names survive), **UVs and materials**, **Gameplay** for the test map, **Game content** for collisions and asset manifest, and **Delivery**. Clips, skeleton, sockets and collision read back equal from a reopened project, and a generated tile equal on a second run from the same seed, are Floor. Frame budget measured on the target is Reflex. Shadow and light polish is Finish. A check that was not run is UNKNOWN.

## Deliverables

Budget report; export and import settings; source and imported read-back lists with differences; event timing table; rule sheet; graph, parameters, seed and point report; test map; runtime results at two rates; measured frame budget and machine; packaged build; rights list; known differences between source and engine; and the checks that did not run.

[Editable diagram](../diagrams/unreal-content-delivery.mmd)

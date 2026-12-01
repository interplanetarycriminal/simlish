# Workflow 28: Five-role character studio

Produce one original fictional armored character through five handoffs: model, rig, animate, effects, integrate. It performs three actions (lift-off, hover, land) with four named sockets that carry thruster effects, plays in a browser or engine scene, and appears in a short film rendered from the same source. These are roles, not necessarily five agents. A single worker runs them in sequence with the same files and gates. The thrusters are fictional effects, not propulsion engineering.

![A brief becomes mesh, rig, clips and effects, one writer each; the integrator exports a GLB and manifests, runs every gate, and returns each defect to the role that owns it](../diagrams/character-studio.svg)

## Objectives

- Every role writes only its own paths, and every package has an edit scope and a verifiable acceptance check.
- The delivery GLB loads in the target runtime with all three clips, the declared skin and four socket nodes that follow their bones.
- Every event in the manifest fires within one frame of its stated time, from a seekable clock, and loops close without a seam.
- The runtime meets a performance budget set from the target device, not from an arbitrary triangle count.
- The film uses the same source character, rendered with Blender cameras. Evidence and hashes travel with every artifact.

## Prerequisites

- **Blender**, the build the project pins (5.2.2 in this catalogue's fixtures), and its bundled glTF exporter. Python 3.10 or later with [trimesh](../repositories/trimesh.md) for independent checks.
- **A target runtime and device.** Three.js (or Godot), with a loader check like [the Blender GLB fixture's](../../fixtures/blender-glb/README.md).
- **An approved bible** (concept, proportions, armor parts, palette), a target device and the budgets derived from it.
- **Rights.** An original character. Licenses recorded for any generator. Consent for any captured performer; see [motion sources](../character-studio/motion-sources.md).
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Scope and order | [kit/workledger](../../kit/workledger/README.md) with `character-work-packages.json` | Edit scopes enforced, waves scheduled, plan against action recorded. Tested on a synthetic project |
| Base geometry | Manual Blender, or one of [TRELLIS](../repositories/trellis.md), [TripoSR](../repositories/triposr.md), [Hunyuan3D-2](../repositories/hunyuan3d-2.md) | Chosen in [image to 3D](../3d-pipeline/image-to-3d.md). A draft mesh only; none gives deformation topology |
| Budget census | [kit/charbudget](../../kit/charbudget/README.md), [kit/meshgate](../../kit/meshgate/README.md) | Triangles, bones, influences, clips, sockets against the brief |
| Rig | Rigid armor on bones; [GameRig](../repositories/gamerig.md) for an engine skeleton, [BlenRig](../repositories/blenrig.md) for a film biped | One rig system per armature |
| Motion | Hand-authored actions; capture only as ground reference | [Motion sources](../character-studio/motion-sources.md) |
| Retarget and cloth | [kit/retarget](../../kit/retarget/README.md), [kit/springbake](../../kit/springbake/README.md) | Foot-contact and joint checks; deterministic spring chains baked to a clip |
| Materials and UVs | Blender's own tools first; selectively [Material Combiner](../repositories/material-combiner.md), [UVgami](../repositories/uvgami.md), [Ucupaint](../repositories/ucupaint.md), [kit/atlaspack](../../kit/atlaspack/README.md) | Fewer materials and one atlas help the draw-call budget; check color spaces after any merge |
| Effects | Native runtime particles and emissive materials; [Effekseer](../repositories/effekseer.md) if an editor and a target runtime exist | Effects are not in the GLB |
| Export | Blender's bundled [glTF exporter](../repositories/gltf-blender-io.md) | Pinned arguments, deformation bones only |
| Gates | [kit/loopgate](../../kit/loopgate/README.md), [kit/runtimegate](../../kit/runtimegate/README.md) | Loop seam, flicker, build and runtime evidence tied to hashes |

## Rejected alternatives

- **Rigging by generator.** A predicted rig, such as [UniRig](../repositories/unirig.md)'s, is a draft that needs test poses, not a delivery.
- **Capture for flight.** A person cannot perform thrust-borne motion; hand-animate it.
- **Effects inside the GLB.** Blender's exporter writes no effects. Ship them and the manifest beside it.
- **Two rig systems on one armature.** GameRig and BlenRig generate different structures; pick one.
- **Two writers in one `.blend`.** Serialize modeler, rigger and animator.
- **A second exporter copy.** Use the bundled one and record its version.
- **Effects that move the character.** Gameplay owns movement; effects reflect state.

## Execution

1. **Brief and packages (Director).** Write the bible and budgets: triangles, texture size, bones, influences (4), clips (3), sockets (4), particles. Write `character-work-packages.json` and run `kit/workledger check`. Fix any scope overlap it reports.
2. **Model.** Build at real scale in meters, or take one generator's draft as a reference and rebuild. Parent rigid armor parts; list attachment points. Save `body_v001.blend`. Run the census and `meshgate`.
3. **Rig.** One system. Place four socket empties parented to named bones. Weight soft parts, limit to 4 influences, normalize. Run the test poses from [animation-ready character](animation-ready-character.md). Write `bone-map.json`.
4. **Animate.** Author `lift_off`, `hover` (a loop) and `land` as actions. Write `events.json`: event times in seconds, frame rate as a rational, root-motion authority per action. Bake constraints. Check the hover seam with `kit/loopgate`.
5. **Effects look.** Starts after step 3, beside step 4. Author effects against the socket names. Record the implementation and budget for each.
6. **Effects bind.** Write `vfx-event-manifest.json` from `events.json` and validate it: every action, socket and effect resolves, every time lies inside its clip.
7. **Export.** The integrator exports from a copy with pinned arguments (see [export and effects](../character-studio/export-and-effects.md)). Keep the argument dictionary, the exporter version and the SHA-256.
8. **Check the file.** Read the GLB with a second tool: one root, at most 4 influences, clip names, socket nodes, bounds in meters.
9. **Import.** Load it in the runtime. Play every clip. Compare each socket's world position with its bone. Fire the events from a seekable clock and compare the times to the manifest.
10. **State machine.** Grounded, lift-off, hover, land, grounded. Test the real transitions, including an interrupt: landing requested mid lift-off.
11. **Film.** Render a low-resolution test from a copy of the same `.blend` with Blender cameras, then the full shots. The offline effect pass follows the manifest times. To compare a code-only teaser with an offline shot, give both the same brief and record actual render time, revision count, compute and asset costs and reviewer notes. Estimates do not count.
12. **Gate and return.** Run every gate. Send each defect to its owner (table in the [role guide](../character-studio/README.md)). Stop at the retry limit and report. Tag versions only when no dependency is unresolved.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Director | All roles | Bible, budgets, `character-work-packages.json` | Every package has scope and a check |
| Modeler | Rigger | `.blend` v001, attachment list | Meters, scale applied, census inside budget |
| Rigger | Animator, VFX | `.blend`, `bone-map.json`, socket list | One root, 4 influences, test poses, socket transforms |
| Animator | VFX, Integrator | Actions, `events.json` | Names, ranges, seconds, root-motion authority |
| VFX artist | Integrator | Effect assets, `vfx-event-manifest.json` | Every id resolves; budget met |
| Integrator | Runtime | Delivery GLB, export record | Hash, exporter version, arguments |
| Integrator | Film | Copy of the `.blend`, frames | Same source revision as the GLB |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Geometry**, **UVs and materials**, **Rigging**, **Physics and animation**, **Interactive 3D**, **Time contract**, **Motion and video** for the film, **Strategy** and **Delivery**. Floor: all three clips play from the delivery GLB; four sockets exist and follow their bones; every manifest event fires within one frame of its time; no unresolved dependency; build and import evidence tied to hashes. Reflex: clip names survive export and re-import; no constraint or driver left unbaked; effects stay inside the particle budget; the loop has no seam; p95 frame time within the device budget. Finish: secondary motion on cloth or antennae; effect readability reviewed at full size. Waivers are the Director's, on the record.

## Deliverables

Bible and budgets; `character-work-packages.json` and its ledger; source `.blend` per role version; delivery GLB with export record and hash; `vfx-event-manifest.json` and effect assets; the runtime build and its import evidence; film frames or master with ffprobe results; any measured comparison of approaches; license notes for every generator and for capture data.

[Editable diagram](../diagrams/character-studio.mmd)

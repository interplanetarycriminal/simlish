# Five-role character studio

A character that plays in a game and also appears in a film is five jobs: model, rig, animate, add effects, integrate. These are roles, not five agents. One person or one agent can hold all five in turn, and sequential execution is the right choice when delegation is unavailable or adds overhead. What matters is that each role has one owner, a write scope, an input it can check and a gate it must pass. The director owns creative intent. The integrator owns the acceptance tests. No two workers write the same Blender scene at once.

![The modeler, rigger and animator write the Blender scene one at a time; the VFX artist and the integrator write their own paths and hand off through named files](../diagrams/five-role-studio.svg)

[Editable diagram](../diagrams/five-role-studio.mmd) · The method is [workflow 28](../workflows/character-studio.md). Depth: [export and effects](export-and-effects.md), [motion sources](motion-sources.md).

## What is proven and what is proposed

| Claim | Status | Where |
| --- | --- | --- |
| A Blender 5.2.2 GLB with a skin and a clip loads in Three.js, seeks repeatably and keeps its clip name | Tested | [fixtures/blender-glb](../../fixtures/blender-glb/README.md) |
| A work-package runner stops a package that writes outside its scope and serializes packages with overlapping scopes | Tested on a synthetic project | [kit/workledger](../../kit/workledger/README.md) |
| The package file below validates against the contract schema and workledger schedules it | Checked 2026-11-30 on a four-role example, not on a character | `registry/contracts/work-packages.schema.json` |
| Tool facts for TRELLIS, TripoSR, Hunyuan3D-2, GameRig, BlenRig, FreeMoCap, Rokoko Studio Live, Effekseer, Taichi and glTF-Blender-IO | Documented in pinned READMEs and source; none was run | The [repository guides](../repositories/trellis.md) |
| Roles, write scopes, handoffs and both manifests | Proposed | This page |
| The studio fixture | Being built in parallel | [fixtures/character-studio](../../fixtures/character-studio/README.md). Nothing here states a result from it. |

## The five roles

| Role | Writes only | Needs | Hands off | Acceptance gate |
| --- | --- | --- | --- | --- |
| Modeler | `character/model/**` | Approved bible, concept, budget | Versioned mesh and materials, dimensions in meters, attachment-point list | Silhouette against the concept, topology where it deforms, UVs, scale, armor clearance, [kit/charbudget](../../kit/charbudget/README.md) census |
| Rigger | `character/rig/**` | Final geometry, attachment list | Authoring rig, export skeleton, bone map, bind pose, socket empties parented to bones | Test poses, normalized weights, at most 4 influences, one root, no broken transforms |
| Animator | `character/anim/**` | Validated rig, movement brief | Baked actions (lift-off, hover, land), event markers, root-motion authority | Contact timing, pose arcs, loop seam, transitions, no major clipping |
| VFX artist | `character/vfx/**` | Socket names, event times | Effect assets or render passes, the event manifest, intensity curves | Attaches at the named socket, continuity across the loop, particle budget, readable against the scene |
| Integrator | `character/runtime/**`, `film/**` | Validated assets, actions, effect manifest | GLB, effect bundle, playable build, film frames, reports | Real import, every clip plays, events fire on time, device budget met, build reproduces |

"Readable" for effects is our reading of the manual's "safe readability": the glow must not hide the silhouette, and it must not flash at full-screen rates. The Director signs the bible and every gate waiver; nobody else edits `brief/**`.

## One writer per field

The same fact written by two roles is how mismatches start. Split by time, not by tool.

| Field | Writer | Readers |
| --- | --- | --- |
| Bible, budget, approvals | Director | all |
| Mesh, materials, attachment points | Modeler | Rigger |
| Skeleton, bone map, bind pose, socket names and local transforms | Rigger | Animator, VFX, Integrator |
| Action names, frame ranges, event times, root-motion authority per action | Animator | VFX, Integrator |
| Effect ids, lifecycle, intensity curves, particle budget | VFX artist | Integrator |
| State machine, build, QA evidence | Integrator | Director |

Event times belong to the animator because they depend on the approved animation. What happens at each time belongs to the VFX artist. If an effect fires early, the fix is a time (animator); if it looks wrong when it fires, the fix is the effect.

## Pick tools per role

| Role | Default | Pick something else when | Do not |
| --- | --- | --- | --- |
| Modeler | Manual Blender, parts at real scale | A concept image exists and a draft mesh saves hours: one generator, chosen in [image to 3D](../3d-pipeline/image-to-3d.md) (TRELLIS, TripoSR or Hunyuan3D-2 here; TRELLIS.2 and others already listed) | Chain two generators, or treat a generated mesh as deformation topology |
| Rigger | Rigid armor parented to bones, soft parts skinned | An engine target with a clean deform hierarchy: [GameRig](../repositories/gamerig.md). An expressive biped film character on Blender 5.0+: [BlenRig](../repositories/blenrig.md). A predicted draft: [UniRig](../repositories/unirig.md) | Stack two rig systems on one armature |
| Animator | Hand-authored actions | Ground motion that needs a reference: [motion sources](motion-sources.md) | Expect capture to produce flight |
| VFX artist | Native runtime particles and emissive materials | A designer needs an editor and a runtime exists for the target: [Effekseer](../repositories/effekseer.md). Custom simulation with no native equivalent: [Taichi](../repositories/taichi.md) behind a cache | Assume the GLB carries the effect |
| Integrator | Blender's bundled glTF exporter, then Three.js or Godot | A React app: React Three Fiber as an optional layer | Install a second exporter copy; ship two runtimes |

## Work packages: `character-work-packages.json`

The manual asks for role, dependencies, input revisions, output paths, write scope, budget, acceptance criteria and evidence. The catalogue already has that contract, so extend it instead of forking it.

| Manual field | Field in `work-packages.schema.json` | Notes |
| --- | --- | --- |
| role | `owner` | One of `modeler`, `rigger`, `animator`, `vfx`, `integrator`. An extra `role` key is allowed. |
| dependencies | `depends_on` | Package ids. |
| input revisions | `input_refs` | Proposed string form `path@sha256:<hash>`. |
| output paths | `output_paths` | |
| write scope | `edit_scope` | At least one glob. workledger stops a package that changes a file outside it. |
| budget | `budget` (`seconds`, `tool_calls`, `cost`), `retry_limit` | Time and tool calls, not asset size. |
| asset budget | extra key `character_budget` | `triangles`, `texture_px`, `bones`, `influences`, `clips`, `sockets`. Not in the schema; extra keys are allowed. |
| acceptance criteria | `acceptance_checks` | At least one, each verifiable. |
| evidence | `evidence_refs`, `status` | Status is one of the schema's seven values. |

Top level: `schema_version`, `character_id`, `packages`. One package:

```json
{"id": "rig-v1", "parent_id": null, "role": "rigger", "owner": "rigger",
 "goal": "Export skeleton, weights and four socket empties",
 "input_refs": ["character/model/body_v001.blend@sha256:..."],
 "output_paths": ["character/rig/rig_v001.blend", "character/rig/bone-map.json"],
 "depends_on": ["model-v1"], "edit_scope": ["character/rig/**"],
 "character_budget": {"bones": 60, "influences": 4, "sockets": 4},
 "acceptance_checks": ["single root", "weights normalized"],
 "budget": {"seconds": 3600, "tool_calls": 40, "cost": null},
 "retry_limit": 2, "status": "planned", "evidence_refs": []}
```

Checked on 2026-11-30: a six-package version (model, rig, animate, effects look, effects bind, integrate) validated against the schema and `kit/workledger check` reported no problems and these waves: model; rig; animate with effects look; effects bind; integrate. Effects look runs beside the animation because their scopes do not overlap. That is the only parallelism the studio needs.

## Where a defect goes

| Seen at | Owner | Because |
| --- | --- | --- |
| Armor passes through the body in a pose | Rigger if weights or parenting, Modeler if clearance | Check the bind pose first |
| A socket drifts from its bone | Rigger | Sockets are rig facts |
| An effect fires early or late | Animator | Event times are theirs |
| An effect looks wrong when it fires | VFX artist | |
| Clip name or duration differs after import | Integrator | Export settings, then the animator if the clip changed |
| Frame rate or budget miss on the device | Integrator, then whoever owns the largest cost | Measure first |

## Rights and consent

The character is original and fictional. Record a license for every generator used (Hunyuan3D-2's excludes the EU, UK and South Korea; FreeMoCap is AGPL-3.0). Captured performer data is biometric: consent first, raw takes outside any public repository. See [SECURITY.md](../../SECURITY.md).

# Cloaks and secondary motion

A cloak is the part of a character that most often breaks a game-ready claim: it needs many bones, it collides with the body, and its motion can come from five places at once. The author-reported Hollow Warden used 78 of its 129 bones for the cloak, so the cloak decides the bone budget before anything else does. This page covers who drives each chain, how to bake it, and how to test it. For rigging basics see [rigging and skinning](../3d-pipeline/rigging-and-skinning.md) and [animation and physics](../3d-pipeline/animation-and-physics.md).

![A validated skeleton with cloak anchors asks what motion is needed. Fixed clips use an offline tool, then test poses, then a bake to deform bones. Live response uses an engine-side system. Both are exported and round-tripped, then checked for clip, jitter and budget. A failure returns to the skeleton](../diagrams/cloak-ownership.svg)

[Editable diagram](../diagrams/cloak-ownership.mmd)

## One authority per chain

Name every cloak chain and give it exactly one driver. The two usual failures are a baked clip fighting an engine spring on the same bones, and a Blender constraint that is left in the file and silently ignored by the exporter.

| Need | Authority | What ships | Limit |
| --- | --- | --- | --- |
| Fixed clips (idle, walk, cutscene) | Offline: native constraints, a tested spring tool, or hand keys | Baked keys on deform bones | A baked clip repeats the same motion whatever the player does |
| Cloak that reacts to live input | The engine's own spring or cloth system, verified on your engine version | Bones plus engine configuration | Behaves differently from Blender, so judge it in the engine |
| Mesh deformation from Blender cloth | Native cloth, cached | A rendered clip, or a short vertex or morph cache | Cloth moves vertices, not bones, and glTF has no cloth |
| An experiment | [Spring Bones](../repositories/springbones.md) | Baked keyframes | Alpha code, see below |

Record the choice per chain in the manifest: `cape_chain_ids` and `simulation_mode` (baked, engine or none). If a chain is "engine", the Blender file still holds a baked reference for review, but the exported clips must not move those bones.

## Pick the offline tool

- [kit/springbake](../../kit/springbake/README.md) makes deterministic spring chains for cloaks, tails and hair and bakes them to a clip. Prefer it when you need the same result every run.
- Spring Bones works on child bones in Pose Mode and bakes with NLA Bake. Its README calls it an alpha proof of concept with no support. Its declared Blender is 2.80, and the last commit says "Updated to Blender 5x" without any documented test. Probe it in a throwaway scene on your build, read the single script first, and expect to replace it.
- Native constraints and hand keys are slower to set up and the most predictable to export.

## Bone budget

Count bones the way the target counts them. Deform bones are what the exporter ships; control and IK bones are not. In PSK and PSA export, bone collections can be excluded for exactly this reason. For glTF, check your exporter's option for deform-only export on your build.

| Count | Why |
| --- | --- |
| Deform bones, total | Skeleton cost in the engine |
| Bones per skinned mesh or section | Many platforms limit this separately from the total |
| Influences per vertex | glTF carries 4 per set; weights must be normalized |
| Cloak bones as a share of total | The Hollow Warden's 78 of 129 is 60.5%. It is an author-reported ratio, not a target |

[kit/charbudget](../../kit/charbudget/README.md) takes a GLB census against your target: triangles, sections, textures, bones, influences, clips, sockets and events. Run it on the exported file, not the `.blend`. A 129-bone rig may or may not fit your platform. Decide from the target's limits.

## Test poses for a cloak

Run these on the final export and on the baked clip, at the target frame rate.

| Motion | What breaks | Measure |
| --- | --- | --- |
| Idle | Drift, jitter at rest | Peak displacement from rest pose |
| Turn in place, 90 and 180 degrees | Whip past the legs, penetration | Maximum penetration depth, overshoot angle |
| Walk | Loop does not close, clipping on the stride | First-to-last frame pose difference |
| Run | Stretch, seam tearing at the cloak root | Seam gap against rest |
| Abrupt stop, three times | Overshoot and slow settle, run-to-run difference | Settle frames, difference between runs |
| Extreme pose (arms up, crouch) | Cloak through shoulders or back | Maximum penetration depth |

A baked or deterministic clip must give identical results on repeat. If two runs differ, something nondeterministic is still driving the chain. Put thresholds in the brief before testing; a threshold chosen after seeing the result is not a gate.

## Body correctives and cleanup

[ActionPoser](../repositories/actionposer.md) builds action-constraint rigs on an existing armature. Use it for correctives and finger curls, not for cloaks. Its constraints do not reach glTF, so bake the deform bones with Visual Keying and keep the authoring rig as a separate file. Execute rebuilds all poses, so keep a copy before pressing it.

Curve cleanup is native Graph Editor work first. [AnimAide](../repositories/animaide.md) is optional: its author says development stopped and that Blender's new animation system will most likely break it, and its code reads the older `Action.fcurves`. If your Blender is newer than 2.93 and you cannot test it, do the cleanup natively. For importing motion, [kit/retarget](../../kit/retarget/README.md) retargets BVH onto a rig with foot-contact and joint checks.

## Bake and export

1. Record the frame range, frame rate and the Blender build used for the bake.
2. Bake with Visual Keying onto deform bones only, then remove or mute the constraints and drivers that fed the bake.
3. Keep the authoring rig and its constraints in a separate `.blend`.
4. Export in the format the target reads: GLB for web or Godot, FBX or another documented importer for modern Unreal, [PSK and PSA](../repositories/psk-psa.md) only for pipelines that read them. PSK needs Blender 5.0 or later in its current version.
5. Round trip: re-import the file and compare bone transforms at sampled frames, then check clip names, units and axes. Constraints and drivers never survive a glTF export.
6. Run the engine. Exported assets must load and animate, not just exist on disk. [kit/runtimegate](../../kit/runtimegate/README.md) binds the build and runtime checks to hashed evidence.

## What is not established

Whether Spring Bones, AnimAide or ActionPoser run correctly on Blender 5.2.2 is unknown: none was installed. Which engine spring or cloth system suits a given engine version was not researched here. Treat both as open until tested on your build.

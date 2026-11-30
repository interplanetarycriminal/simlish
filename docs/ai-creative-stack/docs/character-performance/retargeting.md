# Retargeting body and face to a validated rig

Retargeting is where most generated and captured motion fails. Every source speaks its own skeleton, rest pose, axes, units and frame rate, and a mesh generator's output is not a rig. This page says what to record, what each source really emits, what to test and who owns the bone map. The steps are in [workflow 23](../workflows/character-performance.md); the layer rules are in the [area README](README.md).

![Source and target skeletons are described first, then a bone map, a bake, and contact and limit tests that gate the saved action](../diagrams/performance-retarget.svg)

[Editable diagram](../diagrams/performance-retarget.mmd)

## What a retarget record must carry

Write these into the [performance manifest](README.md#performance-manifest) before the bake, not after it fails.

| Item | Why it matters |
| --- | --- |
| Source and target skeleton, rest pose | A T-pose bone and an A-pose bone with the same name differ by tens of degrees at the shoulder. |
| Local axes and rotation order | A wrong order looks fine in one pose and flips in the next. |
| Units and up axis | BVH, SMPL and glTF disagree about scale and up. |
| Source and target frame rate | Resample with quaternion interpolation. Do not duplicate or drop frames. |
| Root transform and its authority | One owner decides whether the source or the target moves the root. |
| Bone map and per-bone correction | The one file that explains every joint. Save it with the action. |
| Constraints and contacts | Foot plants and hand holds must exist as data to be checked. |

Keep the source motion and the baked target action as separate files. Changing the map should never mean regenerating the take.

## What each source emits

| Source | Skeleton and rate | Known traps | Evidence |
| --- | --- | --- | --- |
| [MoMask](../repositories/momask.md) | 22 joints, 20 fps; joints `.npy` (frames, 22, 3) and BVH | The BVH comes from joint positions through an IK pass, so limb twist is inferred. Its foot IK "sometimes works well, but sometimes will fail." The authors report Rokoko retargeting gives large foot error and recommend the Keemap add-on with their mapping files, tested on Mixamo T-pose characters. | Documented, author-reported |
| [4D-Humans](../repositories/4d-humans.md) | SMPL body pose and shape per tracked person per frame, as pickled tracklets | Camera translation uses a fixed focal length scaled from image size, so root position and scale are estimated. No hands or face. No export to an animation format. | Documented |
| [SMPL-X](../repositories/smplx.md) | 54 joints with fingers, jaw and eyes; 10,475 vertices | A different model from SMPL. Convert with its transfer tools, not by index. Rotation is about the pelvis. Non-commercial license. | Documented |
| [FreeMoCap](../repositories/freemocap.md) | Keypoint trajectories from calibrated cameras | The documented Blender export builds a keypoint skeleton mesh, hand and face meshes and a center-of-mass track from `.npy` files, for MediaPipe output only. Joint rotations are yours to fit. | Documented |
| [Rokoko Studio Live](../repositories/rokoko-studio-live.md) | Live body, up to 5 actors, 52 face blendshapes | Needs the character in a T-pose and Rokoko Studio 2.4.8 or later. The plugin's license and the hardware or service terms are separate questions. | Documented |
| Hand animation | Your rig's own | The cheapest route for stylized, nonhuman or one-off motion | General practice |

Pick the conversion for the source before choosing a bake tool. Footage and keypoint sources need a step that turns positions or SMPL parameters into joint rotations on a named skeleton. None of the pinned READMEs documents that step, so write it, test it, and keep it in the pipeline's version control.

## Who owns the bone map

One owner per action: [kit/retarget](../../kit/retarget/README.md) (BVH to rig with foot-contact and joint checks), or a Blender add-on such as Keemap or Rokoko's retarget panel, never two at once. Whichever you use, export the map as a file and attach it to the performance manifest. Third-party add-ons were not run here.

## Root motion and contacts

- Choose `authority` once. Use the source root for locomotion that must match footage; use the target root when the shot is staged around a mark; use manual when the camera cares more than the physics.
- 4D-Humans root drift is expected. Calibrate against one known distance in the footage before trusting the path.
- Record contacts as frame ranges. Correct foot sliding with IK against the recorded contact windows, not by smoothing the whole curve, which softens the motion you wanted.
- A loop (walk, idle) must close: first and last pose and root velocity agree. [kit/loopgate](../../kit/loopgate/README.md) checks seams on frames or video; a looping action also needs the check on the baked clip.

## Tests before a take is saved

The numbers are starting defaults. Set your own in the brief and record changes, as in the [quality gates](../../QUALITY_GATES.md).

| Test | Pass when |
| --- | --- |
| Rest pose | The target posed to the source's rest pose matches within a few degrees on every mapped bone |
| Pose set | Arms overhead, forward 90 degrees, squat, turn of 180 degrees and a reach show no flip, collapse or penetration |
| Foot contact | Each planted foot moves under 1 cm across its contact window |
| Joint limits | No bone leaves the rig's declared range on any frame |
| Loop closure | First and last frame agree where the action must loop |
| Timing | Frame count equals duration times target fps, and the clip name survives re-import of GLB and FBX |
| Pose comparison | Footage-driven takes match the source at five held poses, judged on a side-by-side |

A fail goes back to the bone map or the IK, not to the take. Stop after the retry limit and report.

## Facial track

Audio2Face-3D is a collection of an SDK, plugins, a microservice and models, not one Blender add-on. Pick the component, check its license, then map its output (blend shape weights, joint transforms or mesh deformation) to your face rig.

| Contract field | Check |
| --- | --- |
| `facial_rig.kind` | Shape keys or facial joints exist before inference. UniRig builds a body rig only. |
| `facial_channel_map` | Every model output name maps to a named target channel, with gain and smoothing recorded |
| Audio | Approved recording, trimmed before inference, 1:1 with the clip's timeline |
| Review | Visemes land on the words, blinks and gaze are present, mouth amplitude does not exceed the rig's range |

Keep face, body and dialogue on coordinated tracks. Never fabricate hands or face data from a body-only model. Facial work for stylized or nonhuman characters needs a tailored map or hand animation.

## Proven and proposed

Proven here: Blender 5.2.2 headless builds, rigs and exports a skinned GLB and FBX, and the exporters change names and vertices in ways a contract must expect (the action `bend` became `toy_rig|toy_rig|bend` in FBX). See the [blender-glb fixture](../../fixtures/blender-glb/README.md). Proposed: every source-to-Blender conversion on this page.

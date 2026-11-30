# Motion sources for the animator

Pick one body motion source per action. Compare the options by what they output, because the output decides how much retargeting and cleanup follows. None of the tools here was run for this catalogue; every figure is from the pinned upstream files and is documented, not tested. Role context: [five-role studio](README.md).

Flight is the first constraint. Lift-off, hover and landing under thrust are not human movements, and a captured human does not become convincing flight by retargeting. For the studio's three actions the default is hand animation. Capture earns its place for ground details: a landing crouch, a stumble, weight shifting in a hover pose.

## What each source outputs

| Source | Input | What you get | Skeleton you get | Limits at the pinned commit |
| --- | --- | --- | --- | --- |
| Hand animation in Blender | Movement brief and a validated rig | Keyed actions on your own rig, nothing to retarget | Yours | Animator time. Bake constraints and drivers before export |
| [MoMask](../repositories/momask.md) | A text prompt, optionally a length in poses | Joint positions as NumPy `(frames, 22, 3)`, a BVH file, a stick-figure MP4; "naive foot IK" variants with an `_ik` suffix | 22-joint HumanML3D layout, positions plus BVH | 20 fps. The README says the foot IK "sometimes works well, but sometimes will fail". Needs retargeting to your rig. MIT code; SMPL, SMPL-X and the datasets carry their own licenses |
| [4D-Humans](../repositories/4d-humans.md) | A single video, frame folder or images | Per-person tracklets in a `.pkl` with 3D pose and shape, plus renderings and optional meshes | SMPL body model parameters (the SMPL neutral model needs a separate registration and download) | No BVH or FBX in the README. Reconstructs from footage, so it inherits one camera's depth ambiguity. MIT code, SMPL license separate |
| [FreeMoCap](../repositories/freemocap.md) | Two or more synchronized, calibrated cameras | 3D keypoint trajectories (`.npy`, `.csv`, `.parquet`), calibration, annotated video; a `.blend` with a keypoint skeleton mesh for MediaPipe only | None: points, not bones | 2.0.0-alpha.26. No export for RTMPose output. UI reconstruction settings do not reach post-hoc processing yet. AGPL-3.0, telemetry on by default |
| [Rokoko Studio Live](../repositories/rokoko-studio-live.md) | A live stream from Rokoko Studio (suit, gloves or face source) | Live pose on a mapped armature, a recorder that writes keyframes at the receiver FPS, and a retargeter between armatures | Your armature, through a bone map in T-pose | Needs Studio 2.4.8 or later and Rokoko capture hardware, which this repository does not provide. LGPL-3.0 add-on that turns off TLS verification in Blender's Python process |

Three kinds of source, then: generated (MoMask), reconstructed from footage (4D-Humans, and FreeMoCap from several cameras), and captured directly (Rokoko). Direct capture gives rotations on a skeleton. The others give positions or body-model parameters that you convert.

## From output to a baked action

Every route ends the same way: a clean action on the target rig at the project frame rate, baked, with its clip name fixed. The steps before that differ.

| Source | Steps to a baked action | Main risk |
| --- | --- | --- |
| Hand animation | Key, bake constraints and drivers, name the action | Time spent; unbaked constraints |
| MoMask | Import the BVH, map 22 joints to target bones, retarget, choose the raw or `_ik` file, fix feet, bake at 20 fps converted to the project rate | Foot sliding; HumanML3D proportions differ from the character's |
| 4D-Humans | Read the `.pkl`, choose the right person track, convert SMPL parameters to an animated skeleton with a tool the README does not supply, retarget, bake | The conversion tool is yours to find and license; SMPL terms |
| FreeMoCap | Process the recording, load the keypoint arrays, fit a skeleton to the points, retarget, bake | Fit quality; alpha software; MediaPipe-only export |
| Rokoko Studio Live | Map bones in T-pose, record to keyframes, retarget with both rigs in the same pose, bake | Pose mismatch; the receiver FPS differs from the project's |

## Pick by situation

| Situation | Pick | Why |
| --- | --- | --- |
| Fictional flight, hover, landing | Hand animation | Nothing here outputs thrust-borne motion |
| A reference for a ground detail, no performer | MoMask, then clean | Fast blocking from text; budget foot cleanup |
| A consenting performer on video already | 4D-Humans for one camera; FreeMoCap if you can record multi-camera | Reconstruction from footage; expect scale and depth work |
| A performer in front of calibrated cameras | FreeMoCap | Positions you retarget; the alpha status is the risk |
| Rokoko hardware and Studio on hand | Rokoko Studio Live | Direct rotations, recorded to keyframes |

Do not blend sources inside one action unless you do it after retargeting, on the target rig, and record which channels came from which source.

## Validate before you accept a take

Keep the raw take untouched and outside any public repository. Work on a copy. Then check:

| Check | What to look for |
| --- | --- |
| Rest pose | T-pose or A-pose matches the target. Rokoko's retarget requires both armatures in the same pose |
| Axes and handedness | Up and forward axes, left and right, and units match the rig (a position-based source has no rig of its own) |
| Joint correspondence | A written mapping from source joints to target bones. MoMask has 22 joints, SMPL has its own list, MediaPipe has points, Rokoko has its bone map |
| Foot contacts | No sliding while planted. The MoMask README reports large foot errors with Rokoko-style retargeting and better results with the Keemap rig-transfer add-on |
| Root motion and scale | One authority per action; the performer's height against the character's |
| Timestamps | Source frame rate against project frame rate: MoMask is 20 fps, Rokoko follows the receiver FPS, FreeMoCap follows the cameras |

[kit/retarget](../../kit/retarget/README.md) retargets BVH to a rig with foot-contact and joint checks. Use it or an equivalent on the copy, never on the raw take.

## Rig compatibility

[BlenRig](../repositories/blenrig.md) v5.0.0 added MOCAP compatibility properties on its limbs, which disable simultaneous IK and FK by default. [GameRig](../repositories/gamerig.md) generates a single-hierarchy deformation skeleton that suits a retarget target. FreeMoCap's keypoint mesh and MoMask's position arrays have no bones of their own, so either rig needs a retarget step.

## Cost, access and rights

| Source | Needs | License facts | Network behavior |
| --- | --- | --- | --- |
| MoMask | Python and PyTorch; a hosted WebUI demo is also linked | MIT code; SMPL, SMPL-X, PyTorch3D and datasets keep their own terms | Not audited here |
| 4D-Humans | A registered SMPL download and PHALP for tracking; inference hardware is not stated (training used 8 A100 GPUs for 7 days) | MIT code; SMPL license separate | Tracking can take a YouTube link as input |
| FreeMoCap | Cameras, a ChArUco board, Python 3.11 or later | AGPL-3.0, paid alternative offered | Pose models download at first use; telemetry on by default |
| Rokoko Studio Live | Rokoko Studio and capture hardware | LGPL-3.0 add-on; Studio and hardware are separate products | pip installs at enable, GitHub updater, Rokoko login and library calls |

## Consent and privacy

- Obtain written consent from every person on camera or in a suit, and say what the data is for.
- Skeleton data and video of a person are biometric. Keep raw takes, calibration and annotated video out of public repositories.
- FreeMoCap's telemetry defaults to on; Rokoko's add-on has a login flow and an updater. Review both before using them on a shared machine.
- A generated motion is not a person's, but its training data is: do not describe it as original performance.

## Not established here

Retarget quality for any pair, FreeMoCap accuracy on this studio's cameras, Rokoko's stream behavior on Blender 5.2, and whether any of these takes survives export. Each needs a measured take, with the foot-contact and joint checks above, before it is recorded as evidence.

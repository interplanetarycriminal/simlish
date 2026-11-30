# Workflow 23: Character performance

Turn a performance direction into a baked, tested action on a validated rig, from one of four sources: text, authorized footage, speech audio for the face, or a capture session. The worked scope is the smoke test the V8 manual asks for: one character, one body action, one spoken line, one shot.

![A performance brief fans out to a body take, a validated rig and a face track; the take and rig meet in a normalize and map step, a contact and limit test loops back until it passes, and the baked action joins the face track in shot assembly](../diagrams/character-performance.svg)

## Objectives

- One validated rig, recorded in the character manifest, with a rig report and a census against the budget.
- One body action per performance, from a single declared source, baked to a versioned action. The raw take and the bone map are kept beside it.
- Contact, pose, joint-limit, loop and timing tests pass, or each failure has a written reason accepted by the creative owner.
- An optional facial track maps every model output to a named channel on the face rig, with sync and amplitude reviewed against the line.
- Consent and rights for the performer, the voice and every model are recorded. No private footage, voice file or biometric data enters a public repository.

## Prerequisites

- **A validated character.** Finish [workflow 12](animation-ready-character.md) first, so topology, skeleton and weights already pass test poses. A mesh generator's output is not a rig.
- **Blender**, the build the project pins. The catalogue's fixtures used 5.2.2 LTS. Record it with `kit/meshgate probe`.
- **Python 3.10 or later** with [kit/retarget](../../kit/retarget/README.md) and [kit/charbudget](../../kit/charbudget/README.md). Both run on CPU. GPU use for generation is a separate decision.
- **Authorized inputs.** Consent recorded for each performer and voice. Footage or capture sessions you may process. Approved speech audio for the face.
- **License review** of every model you choose: [SMPL-X](../repositories/smplx.md) is non-commercial, [MMAudio](../repositories/mmaudio.md) and generator weights have their own terms, and [MoMask](../repositories/momask.md) states none. See the [area README](../character-performance/README.md#rights-and-consent-gates).
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Text-directed human motion | [MoMask](../repositories/momask.md) | Documented: 22 joints at 20 fps, joints `.npy` and BVH. Human only, no hands or face. |
| Motion from authorized footage | [4D-Humans](../repositories/4d-humans.md) | Documented: SMPL tracklets. Root position is estimated; calibrate. |
| Captured performance | [FreeMoCap](../repositories/freemocap.md) or [Rokoko Studio Live](../repositories/rokoko-studio-live.md) | Calibrated cameras, or a suit streaming into Blender. Check the backend and hardware terms. |
| Stylized, nonhuman or simple motion | Hand animation in Blender | Models trained on human motion do not generalize to creatures or flight. |
| Face from speech | An [Audio2Face-3D](../repositories/audio2face-3d.md) backend | Documented: mesh, joint or blend shape output. No Blender add-on is listed. |
| Retarget and bake | [kit/retarget](../../kit/retarget/README.md) or a Blender add-on | One owner of the bone map; foot-contact and joint checks. |
| Rig and weights | [UniRig](../repositories/unirig.md) then Blender, or manual | See workflow 12. |
| Census | [kit/charbudget](../../kit/charbudget/README.md) | Triangles, bones, influences and clips against the target budget. |
| Staging | [Blender](../repositories/blender.md), headless | Records the runtime; avoids the GUI for repeatable runs. |

## Rejected alternatives

- **Treating a body model as a performance.** [SMPL-X](../repositories/smplx.md) is a posable body, not acting, and SMPL and SMPL-X are not interchangeable.
- **A body-only source for hands and face.** Do not fabricate finger or expression data from MoMask or 4D-Humans.
- **Trusting footage root motion uncalibrated.** 4D-Humans uses an assumed focal length.
- **Mixing two sources inside one action.** Retarget each first, then blend explicitly and record it.
- **Smoothing to hide foot slide.** It softens the motion. Fix contacts with IK against recorded windows.
- **Generating every shot before one passes.** A failing bone map costs more once it is baked into thirty shots.
- **Capture hardware or a service assumed free.** A plugin license says nothing about Studio or camera costs.

## Execution

1. **Scope the smoke test.** One character, one action, one line, one shot. Write the performance manifest header: `performance_id`, `character_id`, `character_version`, `consent`.
2. **Confirm the rig.** Run the rig report and `kit/charbudget` on the target GLB; keep both. Stop if any Floor check fails.
3. **Pick one source per action.** Record `motion_source.kind`, tool, version, seed or prompt, and the sha256 of the raw file.
4. **Make the raw take.** Text: MoMask with a prompt and length. Footage: 4D-Humans on authorized video. Capture: a calibrated, synchronized session. Hand: keyframes on the rig. Keep the raw file untouched.
5. **Normalize the source.** Write units, up axis, rest pose, rotation order and `source_fps`. For footage or keypoints, add the step that fits joint rotations to a named skeleton, and keep it in version control.
6. **Write the bone map and choose root authority.** One file, attached to the manifest. Record `root_transform.authority` and the `contacts[]` windows.
7. **Retarget and bake in a copy.** Resample to `target_fps` with quaternion interpolation. Save the baked action as a new version; never overwrite the raw take.
8. **Test.** Run the [retarget tests](../character-performance/retargeting.md#tests-before-a-take-is-saved). On a fail, change the map or the IK and rerun steps 7 and 8. Stop at the retry limit and report.
9. **Facial track (optional).** Trim approved audio first. Run the chosen backend, map every output to a channel on the face rig in `facial_channel_map`, and review visemes, blinks, gaze and amplitude against the spoken line.
10. **Assemble one shot.** In Blender, combine rig, body action and face track with a camera. Write the [shot manifest](../character-performance/README.md#shot-manifest). Render a low-resolution preview.
11. **Review playback.** A person checks body, face and voice together at speed and frame by frame. Record the decision and the tool versions.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Reference and mesh | Rig | Character manifest, rig report | Version, bone count, rest pose, facial rig kind |
| Motion source | Normalize | Raw take file with sha256 | Rate, skeleton, units named; file untouched |
| Normalize | Retarget | Source skeleton record | Rest pose, axes, rotation order present |
| Bone map | Retarget | Mapping file attached to the performance manifest | One owner; every mapped joint listed |
| Retarget | Test | Baked draft action | Frame count equals duration times target fps |
| Test | Staging | Versioned action and test report | All tests PASS or accepted in writing |
| Audio and backend | Face rig | Channel map and track | Every output maps to a named channel |
| Staging | Edit | Shot manifest and preview frames | Rational fps, frame bounds, color settings |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md). **Rigging** is Floor for the rig: single root, normalized weights, at most 4 influences for glTF. **Physics and animation** is Floor for baked, versioned caches. A named test set at each joint's limits is Reflex. **Geometry** covers the character census. **Time contract** applies if the shot plays live and renders. **Delivery** requires hashes, tool versions and a rights ledger. UNKNOWN never counts as a pass. Visual acceptance of the acting is a separate sign-off.

## Deliverables

Performance manifest, character manifest, raw take with hash, normalized source record, bone map, baked action and test report, facial channel map and track when used, shot manifest, a low-resolution preview, the reviewer's decision and a short execution report listing every gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/character-performance.mmd)

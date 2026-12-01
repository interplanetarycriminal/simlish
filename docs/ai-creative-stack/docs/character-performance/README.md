# Character performance and animated filmmaking

How the V8 references (source J) fit together: prompt, characters, acting, render, film. The working paths are [workflow 23, character performance](../workflows/character-performance.md) and [workflow 24, animated short](../workflows/animated-short.md). This page is about judgment: which tool owns which artifact, which contracts keep stages apart, and what is proven here.

![Identity, body motion and face and voice stay separate until a retarget stage; staging, edit, sound and finishing each hand over one manifest-backed file](../diagrams/performance-pipeline.svg)

[Editable diagram](../diagrams/performance-pipeline.mmd)

Evidence on this page: tool behavior is **documented** from the pinned guides unless marked. This catalogue has run Blender 5.2.2 headless ([blender-glb fixture](../../fixtures/blender-glb/README.md), [kit/meshgate](../../kit/meshgate/README.md), [kit/autorig](../../kit/autorig/README.md)). It has not run FLUX, the mesh generators, MoMask, 4D-Humans, Audio2Face-3D, MMAudio or RIFE. Every arrow between those tools is **proposed**.

## Keep the layers apart

A storyboard is not a 3D model, a mesh is not a rig, generated body motion is not a facial performance, and a render is not a finished film. Each layer gets a versioned artifact, one owner and acceptance evidence, so a revision does not regenerate the whole film.

| Layer | Artifact | What it is not |
| --- | --- | --- |
| Identity | Approved references and the [character manifest](#character-manifest) | A mesh, or proof that independent prompts stayed on model |
| Body performance | Raw take plus a baked action, described by the [performance manifest](#performance-manifest) | A character animation file straight from a model |
| Face and voice | Approved audio and a facial channel track | Something a body-only model or a body rig provides |
| Staging | Blender scenes and the [shot manifest](#shot-manifest) | The edit |
| Edit and finish | The [edit manifest](#edit-manifest) and locked timeline | A place to fix geometry or retarget motion |

## Who owns what

| Responsibility | Pick one | Boundary |
| --- | --- | --- |
| References and storyboard | [FLUX](../repositories/flux.md) or an existing [ComfyUI](../repositories/comfyui.md) workflow | Pin the variant. Only schnell is Apache-2.0; every other open FLUX weight is non-commercial. Use Kontext editing from one approved image for continuity. |
| Base mesh | [TripoSG](../repositories/triposg.md) (shape only, 8 GB) or [Hunyuan3D 2.1](../repositories/hunyuan3d-2-1.md) (shape plus PBR paint, 10 to 29 GB), or [SAM 3D Objects](../repositories/sam-3d-objects.md), [Stable Fast 3D](../repositories/stable-fast-3d.md), [TRELLIS.2](../repositories/trellis-2.md) | A generated mesh is a sculpt reference. Hunyuan3D's paint stage remeshes and re-unwraps by default. |
| Topology, UVs, materials, scale | [Blender](../repositories/blender.md) | Do this before rigging; see [animation-ready character](../workflows/animation-ready-character.md). |
| Body rig | [UniRig](../repositories/unirig.md) or a manual rig, then Blender correction | UniRig does not make a facial rig. |
| Body motion | One source per action: see the next table | Do not blend sources unless you retarget each first and blend after. |
| Facial motion | An [Audio2Face-3D](../repositories/audio2face-3d.md) backend, or hand animation | The hub lists Maya, Unreal and an SDK, no Blender add-on. Needs a facial rig. |
| Retarget and bake | [kit/retarget](../../kit/retarget/README.md) or a Blender add-on | One owner of the bone map. See [retargeting](retargeting.md). |
| Staging and render | Blender, headless or through [Blender MCP](../repositories/blender-mcp.md) | One write authority at a time: the script or the bridge. |
| Edit | One editor; [Auto-Editor](../repositories/auto-editor.md) only for a first pass on recorded footage | Lock picture before sound and retime. |
| Sound and finish | [MMAudio](../repositories/mmaudio.md) or licensed audio; [Colour](../repositories/colour.md) to verify transforms | See [sound and finishing](sound-and-finishing.md). |
| Master | [FFmpeg](../repositories/ffmpeg.md) and ffprobe | The delivery boundary. |

## Choosing a body-motion source

Choose one source per action, or retarget each take and blend after. Keep every raw take. Captured human movement does not become convincing flight or creature motion by itself; author fantastic motion by hand.

| Source | Best for | Gives you | Does not give you |
| --- | --- | --- | --- |
| Hand animation in Blender | Stylized, nonhuman, simple shots | Exact control of poses and timing | Speed |
| [MoMask](../repositories/momask.md) | A text-directed human clip | 22 joints at 20 fps as joints `.npy` and BVH (IK-derived) | Hands, face, long takes, foot-clean contacts |
| [4D-Humans](../repositories/4d-humans.md) | Authorized footage of a person | SMPL pose and shape tracklets per frame | Fingers, face, metric root motion, a ready action |
| [FreeMoCap](../repositories/freemocap.md) | Calibrated multi-camera markerless capture | Keypoint trajectories; documented Blender export is MediaPipe only | A rigged armature with joint rotations |
| [Rokoko Studio Live](../repositories/rokoko-studio-live.md) | Streaming suit or glove data from Rokoko Studio | Live body, 52 face blendshapes, mapped retarget in Blender | Free hardware or services; it needs a T-pose character |

[SMPL-X](../repositories/smplx.md) is a body model with hands and face, not a source. It is optional between footage tracking and Blender, its license is non-commercial, and SMPL and SMPL-X are different models.

## The four manifests

Proposed contracts, not upstream formats. Use stable IDs and versioned JSON, reuse the [asset manifest](../../templates/asset-manifest.json) and [shot list](../../templates/shot-list.md) where fields overlap, and put hashes on every referenced file. Keep private footage, voice files and consent records out of public repositories: store redacted manifests and synthetic or authorized demo inputs.

### character-manifest

| Field | Holds |
| --- | --- |
| `character_id`, `version` | Stable identity ID; bump the version on any topology change |
| `approved_references[]` | Path, sha256, prompt, seed, model variant and its license note |
| `mesh_source` | Generator and version, input reference, seed |
| `topology` | Triangle count, UV set, deformation loops checked |
| `body_rig` | `skeleton_id`, root, bone count, rest pose, rig validation report |
| `facial_rig` | `kind` (shape_keys, joints or none), channel names, rig report |
| `material_maps[]` | Slot, file, color space |
| `rights` | Source images, generator licenses, distribution scope |

Gate: [kit/charbudget](../../kit/charbudget/README.md) census against the target budget, plus the test poses from [rigging and skinning](../3d-pipeline/rigging-and-skinning.md).

### performance-manifest

| Field | Holds |
| --- | --- |
| `performance_id`, `character_id`, `character_version` | What this clip is for |
| `motion_source` | `kind` (text, footage, capture, hand), tool and version, prompt or seed, raw file, sha256 |
| `consent` | Performer or voice, scope, reference to the private record |
| `clip_range` | Source start and end, `source_fps`, `target_fps`, frame count |
| `skeleton_map` | Source and target skeleton, bone map file, rotation order, units, up axis |
| `root_transform` | `authority` (source, target, manual), scale, offset, locked axes |
| `contacts[]` | Foot, start frame, end frame |
| `facial_channel_map` | Model and version, output names, target channels, gain, smoothing |
| `voice_reference` | File ID, sha256, language, rights |
| `tests[]` | Name, result, evidence; `baked_action` name, version, frame range |

### shot-manifest

| Field | Holds |
| --- | --- |
| `shot_id`, `scene` | Stable IDs that the edit refers to |
| `actors[]` | `character_id`, version, action name, `performance_id`, action version |
| `camera` | Lens, path or position, aspect |
| `frame_start`, `frame_end`, `rational_fps` | Frame bounds and one clock, for example 24000/1001 |
| `resolution`, `render_settings` | Size, engine, samples, seed |
| `color` | Working space, view transform, output space, alpha mode |
| `blender` | Version and build hash from the runtime probe |
| `outputs` | Path pattern, format (EXR or PNG), review status |

### edit-manifest

| Field | Holds |
| --- | --- |
| `edit_id`, `timeline_version`, `picture_lock_hash` | The locked timeline and its hash |
| `clips[]` | `shot_id`, source frame range, target frame range, speed map |
| `retime[]`, `upscale[]` | Shot, method (none, native, RIFE, Real-ESRGAN), factor, A/B decision, reviewer |
| `grade` | Transform chain, LUT, display target |
| `audio[]` | Stem (dialogue, music, effects, ambience), file, offset in samples, source (recorded, MMAudio, licensed), license |
| `captions[]` | File, offset in frames |
| `export` | Codec, container, rational fps, pixel format, color tags, loudness target |

## Rights and consent gates

License facts never choose the tool, but they decide where a film can go. Read each one for the exact variant.

- **SMPL-X** grants non-commercial research, education and artistic use only. **FLUX** dev-family weights are non-commercial; only schnell is Apache-2.0.
- **Hunyuan3D 2.1** and the FlashVDM code inside **TripoSG** are territory-limited (EU, UK and South Korea are excluded). Hunyuan3D's terms also cover Output.
- **MMAudio** checkpoints are CC BY-NC 4.0. **MoMask** states no weights license. **Audio2Face-3D** has a license per component and model.
- Use authorized performers and voices. Record consent before recording, processing or sharing performance data. Never impersonate a person or copy a reference film's actor.

## What is proven and what is proposed

| Claim | Status |
| --- | --- |
| Blender 5.2.2 builds, rigs, exports and validates a GLB headless; the export and re-import checks hold | Tested in this catalogue |
| Any V8 tool's output opens in Blender and keeps its scale, axes or names | Proposed; run the smoke test |
| Retarget checks catch foot slide and joint-limit faults | Built in [kit/retarget](../../kit/retarget/README.md); see its README for results |
| A complete character with three actions, sockets and a short film | [fixtures/character-studio](../../fixtures/character-studio/README.md) |

Run one smoke test before scaling: one character, one body action, one spoken line, one shot, then the edit and master.

## Related pages

- [Retargeting](retargeting.md) and [sound and finishing](sound-and-finishing.md)
- [Animation-ready character](../workflows/animation-ready-character.md), [cinematic promotional video](../workflows/cinematic-video.md) and the [time contract](../contracts/time-contract.md)
- [Quality gates](../../QUALITY_GATES.md)

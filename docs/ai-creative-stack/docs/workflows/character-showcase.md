# Workflow 26: Character showcase

Present a validated character twice, for two different readers. The inspection turntable is for the technical artist: neutral light, a steady camera, nothing that hides a defect. The hero shot is for the audience: stylized light and an optional shaken camera. They are separate artifacts with separate cameras and rigs, and only the first can prove anything. This is source K's presentation stage, written as a method. Nothing here was run; every step is proposed.

![An approved asset feeds a neutral inspection rig with a steady turntable and a stylized rig with a hero camera. Both go through a frame test, and a failed frame test adjusts and retests. Full frames are rendered, encoded with a loop check and packed as a showcase](../diagrams/character-showcase.svg)

## Objectives

- Every render reads one approved asset by version and hash. Blender build, add-on versions, render engine, samples, denoiser, seed, device, resolution and frame rate are recorded.
- A neutral inspection turntable with fixed camera distance and focal length, fixed exposure and view transform, constant speed, and a loop that closes without a duplicate frame.
- A stylized rig and an optional cinematic shot that never replace the inspection render.
- Frames are rendered and checked first, and video is encoded from frames that passed.
- Reference objects (a matte gray and a chrome sphere) show how diffuse and reflective surfaces read under both rigs.

## Prerequisites

- **An approved character** from [workflow 25](game-ready-character.md), with a manifest, version and SHA-256.
- **Blender**, the pinned build. Cycles for reflective checks; EEVEE for fast drafts. Record which one each deliverable used.
- **Optional add-ons**: [LeoMoon LightStudio](../repositories/lightstudio.md) (Blender 5.1 or later) and [Camera Shakify](../repositories/camera-shakify.md) (Blender 4.4 or later). Check the [compatibility matrix](../blender-technical-artistry/addon-compatibility.md).
- **Tools**: [FFmpeg](../repositories/ffmpeg.md) with ffprobe, and [kit/loopgate](../../kit/loopgate/README.md) for loop seam, seek determinism, alpha edge and flicker checks. [fixtures/character-studio](../../fixtures/character-studio/README.md) is a five-role sample character with a short film.
- For optional finishing: [RIFE](../repositories/rife.md) and [Real-ESRGAN](../repositories/real-esrgan.md). For procedural ornament or measured assembly of props in the scene, see [workflow 21](measured-blender-part.md) and [workflow 22](generated-mesh-hardening.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Neutral light | Native area lights or one fixed HDRI | The same rig for every asset makes reviews comparable |
| Stylized light | LightStudio, or native lights | Profiles save and switch. Basic lights work in EEVEE; advanced mesh lights are Cycles only |
| Inspection camera | Native camera, never shaken | Shake hides surface errors |
| Hero camera | A second camera, with Camera Shakify if wanted | Shakify's shakes need the add-on to play, so bake the camera if the file leaves your machine |
| Renderer | Blender, one engine per deliverable | The engine and sample count are part of the evidence |
| Loop and flicker checks | kit/loopgate | Checks frames, not your impression of the video |
| Encode | FFmpeg, verified with ffprobe | Declared codec, size, rate and frame count |
| Finishing | RIFE, Real-ESRGAN | Optional, after frames pass |

## Rejected alternatives

- **Judging the character from the hero render.** Stylized light and shake hide shading, seam and silhouette errors.
- **A live cloth or spring simulation inside the turntable.** The loop will not close and two renders will differ. Use a baked idle clip whose length equals or divides the turntable, or a still pose.
- **Rotating the lights with the camera.** It changes exposure across the loop. Rotate the character on a turntable empty and keep light and camera fixed.
- **A full render before a frame test.** You find the error after hours of rendering.
- **Upscaling or interpolating to hide noise or flicker.** Fix the render, then finish.
- **Shaking the inspection camera.** The shake is the thing you cannot afford in a check.

## Execution

1. **Pin the inputs.** Asset version and hash, Blender build, add-on versions, engine, samples, denoiser, seed, device, resolution, frame rate.
2. **Neutral rig.** Fixed lights or HDRI, fixed exposure, a fixed view transform, a plain background. Place the two reference spheres beside the character for the frame test.
3. **Frame the camera.** One focal length and distance that fits the full body with head room. Record the numbers, and reuse them across characters.
4. **Turntable.** Rotate the character on an empty through 360 degrees over N frames with constant speed, and stop at frame N minus one so the last frame is not a copy of the first. Make any animation loop length match.
5. **Frame test.** Render front, three-quarter, side, back and one cloak-focused frame at low samples. Judge silhouette, seams, normal orientation and how the spheres read. Failed? Change one thing and test again.
6. **Stylized rig.** Build or load a light profile. Use Basic lights for EEVEE and mesh lights only with Cycles. Keep the neutral rig untouched, because a changed neutral rig breaks comparison.
7. **Cinematic shot, optional.** Make a separate camera with its own dolly or orbit. Add Camera Shakify to it only, set influence and scale, and bake the camera if the file moves to another machine.
8. **Render frames.** Image sequence, fixed seed, same samples, no skipped frames. Record the device.
9. **Frame gates.** Run `loopgate` for seam, flicker and alpha edge. Re-render one frame and record the difference to the first render.
10. **Encode.** FFmpeg from the passed frames, then `ffprobe` to confirm codec, size, frame rate, frame count and duration. Use PNG or ProRes 4444 when alpha is required.
11. **Finish, optional.** Interpolate or upscale passed frames, then rerun the frame gates on the result.
12. **Pack.** Frames, video, the `.blend`, the light profile and the report.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Workflow 25 | Neutral rig | Approved asset: GLB or `.blend`, with hash | The hash matches the manifest |
| Neutral rig | Turntable | Rig `.blend` with fixed exposure | No animated exposure or light |
| Turntable | Frame test | Camera and rotation spec | Constant speed; last frame is not a copy of the first |
| Stylized rig | Hero camera | Profile and camera `.blend` | Neutral rig untouched |
| Frame test | Full render | Decision and notes | A person accepts readability |
| Full render | Gates | PNG or EXR sequence | Seed, samples and device recorded |
| Gates | Encode | `loopgate` report | Seam, flicker and alpha pass |
| Encode | Delivery | MP4 or ProRes with ffprobe record | Declared codec, size, rate and frame count match |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Motion and video** (ffprobe matches the contract, cuts and loops read clean), **Physics and animation** for the cloak or idle loop, and **Delivery** (each artifact opens, rights recorded for add-ons, light textures and music). Floor: the inspection turntable exists and uses a steady camera, the loop seam passes, the ffprobe record matches. Reflex: frame test accepted by a person before the full render. Finish: the hero shot reads well on a phone-sized preview. Aesthetic approval is a separate sign-off from the numeric gates.

## Deliverables

Inspection frames and video; hero frames and video if made; the `.blend` with both rigs; the saved light profile; the render settings record; the `loopgate` and ffprobe reports; hashes for every file; and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/character-showcase.mmd)

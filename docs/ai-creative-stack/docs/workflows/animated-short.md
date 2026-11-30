# Workflow 24: Animated short

Make a short animated film from a brief: storyboard and character bible, shots with baked performances, one locked picture, sound, finishing and a verified master. The method keeps identity, performance, render, edit and sound as separate artifacts, so a revision touches one of them.

![A brief and bible become a storyboard and animatic, character performance, and shot renders; a picture-lock decision returns to renders or fans out to sound and finishing, which merge in a verified master and an archive](../diagrams/animated-short.svg)

## Objectives

- An approved animatic with timed shots and recorded rights before any expensive inference.
- Consistent character identity across shots, reviewed against the approved references, not assumed from prompts.
- Every shot rendered from a named action version on one rational frame rate, with color and alpha settings recorded.
- Picture locked once, with exact frame ranges, caption offsets and a timeline hash. Sound and finishing follow the lock.
- A master that passes stream, frame-count, sync, color and playback checks, plus archived sources and a license ledger.

## Prerequisites

- **A brief and a bible.** Script, shot list, palette, lens and lighting, scale and continuity rules. Use the [creative brief](../../templates/creative-brief.md) and [shot list](../../templates/shot-list.md).
- **Characters and actions** from [workflow 12](animation-ready-character.md) and [workflow 23](character-performance.md), recorded in the [four manifests](../character-performance/README.md#the-four-manifests).
- **Blender**, pinned. **FFmpeg and ffprobe** on PATH. Python 3.10 or later for the kit tools.
- **Licensed or recorded sound** for commercial work. Voices and performers have consent on record.
- **A model license review.** FLUX dev-family weights and MMAudio checkpoints are non-commercial; Hunyuan3D 2.1 is territory-limited. See the [rights gates](../character-performance/README.md#rights-and-consent-gates).
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Reference sheets and storyboard | [FLUX](../repositories/flux.md) or an existing [ComfyUI](../repositories/comfyui.md) workflow | Documented: text-to-image and Kontext editing. Pin the variant. |
| Character assets and actions | Workflows 12 and 23 | Validated rig and baked, tested actions |
| Staging and render | [Blender](../repositories/blender.md), headless | Records runtime; EXR or PNG frames |
| Draft edit | One editor; [Auto-Editor](../repositories/auto-editor.md) only on recorded voice or footage | One editor per cut |
| Sound | Recorded or licensed audio; [MMAudio](../repositories/mmaudio.md) for candidate effects | Not for dialogue; non-commercial checkpoints |
| Optional retime or upscale | [RIFE](../repositories/rife.md), [Real-ESRGAN](../repositories/real-esrgan.md) | Shot-local, A/B tested |
| Color verification | [Colour](../repositories/colour.md) | Numerical check; the grade is made elsewhere |
| Master and probe | [FFmpeg](../repositories/ffmpeg.md) | Delivery boundary |
| Delegated work packages | [kit/workledger](../../kit/workledger/README.md) | Scope, dependencies and a ledger |

## Rejected alternatives

- **Independent prompts for character continuity.** Identity drifts. Use approved references and image-edit from one of them.
- **Rendering all shots before the animatic is approved.** Cheap boards catch what a render farm confirms.
- **Two editors on one timeline.** Pick one owner for each cut and keep the decisions in the edit manifest.
- **MMAudio for dialogue or for commercial work.** It makes speech-like noise and its checkpoints are CC BY-NC.
- **Interpolating across hard cuts, or invented frames as evidence.** Run per shot, native rate first.
- **Cutting after lip sync or lock.** It breaks sync, captions and timecode. Restart from the lock instead.
- **Grading by eye on a viewer that hides a double transform.** Verify the chain numerically.

## Execution

1. **Brief and bible.** Write identity, palette, lens, scale and continuity into the character manifest, with rights for every reference and model.
2. **Storyboard and animatic.** Make reference sheets and boards with FLUX or ComfyUI. Time them to the script, review identity continuity, and get approval. Set `rational_fps` now.
3. **Performances per shot.** Run workflow 23 for each action. Save versioned actions and tests; keep raw takes.
4. **Shot manifests.** For each shot write actors, action versions, camera, frame bounds, render and color settings.
5. **Preview.** Render low-resolution previews, assemble the animatic with them, and review composition and acting. Fix upstream, not in the edit.
6. **Full render.** Headless Blender to EXR for linear or HDR frames, or PNG for display-referred, with alpha recorded. Check the frame count of every shot.
7. **Draft edit and picture lock.** Review cuts. Lock: record frame ranges, caption offsets, timecode and the timeline hash.
8. **Sound.** Dialogue first, then effects and ambience, then music. Keep stems separate. Check sync, intelligibility and rights.
9. **Finishing.** Optional shot-local retime or upscale with an A/B decision. Remap audio and captions for any duration change. Apply one display transform and verify it with patches.
10. **Master.** Encode with FFmpeg to the `export` settings, keep a mezzanine master, then run the [delivery checks](../character-performance/sound-and-finishing.md#master-and-delivery).
11. **Playback QA and archive.** Play in the target player. Archive sources, stems, manifests, hashes and the license ledger.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Brief and bible | Storyboard | Character manifest, creative brief | Rights and identity fields complete |
| Storyboard | Performance | Approved shot list and animatic | Timed, approved, one frame clock |
| Workflow 23 | Staging | Baked action version and test report | Tests PASS; action name survives re-import |
| Staging | Render | Shot manifest, Blender file, runtime record | Rational fps, bounds, color, alpha |
| Render | Edit | Frame sequences per shot | Frame count equals the manifest |
| Edit | Sound, finish | Edit manifest with `picture_lock_hash` | Locked; ranges, captions, timecode |
| Sound | Master | Stems and a mix | Sync, loudness, licenses per file |
| Finish | Master | Graded frames, retime and upscale decisions | A/B recorded; durations remapped |
| Master | Delivery | Mezzanine and delivery file | Probe passes; playback verified |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md). **Motion and video** is Floor: declared streams, frame rate and duration from ffprobe. Cuts on beats or words and no pops are Reflex. **Time contract** applies to any code-driven scene in the film. **Delivery** is Floor: every artifact opens, and rights are recorded for fonts, images, audio, weights and code. Picture quality and acting are a separate sign-off. UNKNOWN never counts as a pass.

## Deliverables

Creative brief, character and shot manifests, approved animatic, per-shot renders and manifests, the edit manifest and locked timeline, stems and mix, finishing decisions, the mezzanine and delivery master, the ffprobe report, the license and consent ledger, and an execution report listing every gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/animated-short.mmd)

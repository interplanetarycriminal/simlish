# Workflow 45: Miniature film and web showcase

Show a built world three ways from one source: a live seekable scene, a short film rendered frame by frame from a camera path, and a web page that presents an isolated GLB with an AR option. The scene manifest and the camera path are versioned; film gates measure the real file before sound and edit; AR is tested on real devices.

![A versioned scene manifest and a frame-indexed camera path make a seekable runtime scene; frames are rendered by framecap and must pass the film gates before editing and sound produce the film; a separate branch publishes an isolated GLB in model-viewer for a web page tested in AR](../diagrams/miniature-film-showcase.svg)

## Objectives

- The scene is a pure function of a manifest, a seed and a frame index: seeking to frame N gives the same image as playing to it.
- The camera path is stored by frame index, not by wall-clock time, with the frame rate and frame count declared.
- The film passes measured gates on the rendered file: subject size, freeze detection, event and sound sync, loudness, contact sheets and shot coverage ([kit/filmgate](../../kit/filmgate/README.md)).
- The same asset ids and scene state drive the live view and the film.
- A web page shows an optimized GLB with a poster and alternative text; AR works on the devices tested, and no blanket compatibility is claimed.

## Prerequisites

- **A built world.** One of [workflows 40 to 44](../world-building/README.md), with a manifest that passed its own gates. [fixtures/miniature-world](../../fixtures/miniature-world/README.md) is a worked room on a hill with an eight second film.
- **A timing contract.** Read the [time contract](../contracts/time-contract.md) and [deterministic frames](../code-driven-cinema/deterministic-frames.md). No wall-clock reads or unseeded randomness inside the scene.
- **Tools.** [kit/framecap](../../kit/framecap/README.md), kit/filmgate, [kit/loopgate](../../kit/loopgate/README.md) if the film loops, [FFmpeg](../repositories/ffmpeg.md), and one compositor: [Remotion](../repositories/remotion.md) or [HyperFrames](../repositories/hyperframes.md). Remotion has company license thresholds.
- **Web delivery.** [model-viewer](../repositories/model-viewer.md) (peer dependency three ^0.183.0, so keep that page separate from pages on three r187), real Android and iOS devices, HTTPS hosting.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Live scene | [Three.js](../repositories/three-js.md) with a seekable clock | One runtime serves play, seek and film. |
| Frames | kit/framecap on the seekable page | Frame-exact video; ffprobe checks. |
| Film gates | kit/filmgate | Measures real files: subject size, freeze, sync, loudness, coverage, contact sheets. |
| Film method | [Code-driven film](code-driven-film.md) routing, one director | One timing contract and one compositor. |
| Edit and sound | One of Remotion or HyperFrames, then FFmpeg | Imports validated, rendered assets only. |
| Web page | model-viewer on one optimized GLB | Orbit, poster, annotations, AR launch. Not a game engine, not a splat viewer. |

## Rejected alternatives

- **Rendering the film from a different scene than the live one.** Fixes then land in one and not the other.
- **Wall-clock cameras or physics.** Use fixed steps and cache them; evaluate each frame by explicit index.
- **Judging motion from stills.** Stills cannot catch a frozen shot; the film gates read the video.
- **Promising AR everywhere.** Support depends on browser, OS and Google or Apple apps. Test devices and say which.
- **Putting a splat or a whole city in model-viewer.** It loads glTF only and is built for single models.

## Execution

1. **Freeze the scene.** Version the manifest and seed; tag the asset hashes. One writer per scene.
2. **Camera path.** Write cameras by frame index: position, target, lens, with the frame rate and count (for example 8 s at 30 fps is 240 frames). Keep a neutral inspection path and the cinematic path.
3. **Seek test.** Render frame N directly and after playing to N; they must match within the declared tolerance. Fix any clock leak first.
4. **Render.** framecap renders the frames and a draft MP4; ffprobe confirms codec, size, rate and frame count.
5. **Gate.** filmgate measures the file: is the subject big enough, is any stretch frozen, do events land on their sound cues, is loudness in range, does every planned shot appear. Read the contact sheets.
6. **Fix at the source.** Failures go back to the scene or camera path, never to the edit. Rerun from step 3.
7. **Edit and sound.** One compositor assembles the shots; sound is placed from the same event list as the picture; export the master and a poster.
8. **Web branch.** Export one optimized GLB (meters, +Y up), check it with meshgate, set a poster and alt text, and decide `ar-scale` fixed for a real-size miniature. Mind the default decoders load from Google-hosted URLs unless you set your own.
9. **Device test.** Open the page on a real Android phone and a real iPhone over HTTPS; try each AR mode in `ar-modes` order; record what worked on which device and OS.
10. **Deliver.** Film, poster, page, manifests and evidence, with rights for every asset and track.

## What is proven and what is proposed

- **Run here in a browser:** model-viewer 4.4.0 ([fixtures/world-tools](../../fixtures/world-tools/README.md)) with three of this catalogue's GLBs. Sizes, alt text, poster and keyboard work, and paused seeking is bit-identical.
- **Measured traps:** set `interaction-prompt="none"` for captures, because the prompt swings the camera even when paused; wait two animation frames after setting `currentTime`; set `camera-target` and `camera-orbit` for a clip that moves its root; and handle reduced motion in the page, because the component ignores it.
- **Documented, not run:** model-viewer's AR launch and default decoder hosts; Remotion and HyperFrames as compositors.
- **Tested by the catalogue's own tools:** framecap and loopgate on their fixtures; filmgate on real films, per its README; fixtures/miniature-world renders an eight second film from a room on a hill.
- **Proposed:** the shared manifest and camera-path contract and the device table. AR was not tried on any device here.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Manifest and seed | Runtime | Versioned JSON, asset hashes | Same inputs give the same frames |
| Camera path | Runtime and film | Frame-indexed JSON with fps and count | Frame count and rate declared once |
| framecap | filmgate | Frames and MP4 | ffprobe record matches the contract |
| filmgate | Scene owner | Gate report and contact sheets | Failures name the frame or shot |
| Compositor | Delivery | MP4 master and poster | Audio length within one frame; loudness checked |
| Export | model-viewer | Optimized GLB, poster, alt text | Size, scale and orientation; decoders hosted where you intend |
| Devices | Delivery | Table of device, OS, mode, result | Measured, not assumed |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Time contract**, **Motion and video**, **Code-driven film**, **Interactive 3D** and **Delivery**. Proposed starting values:

- **Floor.** Same frame twice and after a later frame agree; ffprobe matches the declared codec, size, fps and frame count; no frozen stretch longer than the brief allows; every planned shot present; rights ledger complete; page loads with poster and alt text.
- **Reflex.** Events within one frame of their sound cues; loudness in the platform's range; GLB under 10 MB (3 MB for mobile first); AR tried on at least one Android and one iOS device.
- **Finish.** Contact sheet reviewed at full size; reduced-motion path on the page; poster chosen from the film.

## Deliverables

The versioned manifest and seed, the camera path, seek-test results, the frame set and master with ffprobe record, the filmgate report and contact sheets, the compositor project, the poster, the GLB with SHA-256, the page source, the device test table, the rights ledger, and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/miniature-film-showcase.mmd)

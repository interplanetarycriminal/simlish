# Sound, picture lock and finishing

Everything after the shots are rendered. The rule is that picture locks first and every later step is checked against the same frame clock. This page covers the edit manifest, the first-pass editor, generated sound, optional retime and upscale, color, and the master. The steps are in [workflow 24](../workflows/animated-short.md); the layer rules are in the [area README](README.md).

![Picture lock feeds a cue list for dialogue, music and effects, an optional shot-local retime, one color finish and the master](../diagrams/sound-picture-finishing.svg)

[Editable diagram](../diagrams/sound-picture-finishing.mmd)

Evidence: [FFmpeg](../repositories/ffmpeg.md) delivery checks and the frame-clock rule are tested in this catalogue ([time contract](../contracts/time-contract.md), [framecap](../../kit/framecap/README.md), [silencecut](../../kit/silencecut/README.md)). The V8 tools on this page are documented only.

## Order of operations

1. Render shots on one frame clock (`rational_fps` in the [shot manifest](README.md#shot-manifest)).
2. Draft the edit. Review cuts. Lock picture: record exact frame ranges, caption offsets and timecode, and hash the timeline in `picture_lock_hash`.
3. Make sound against the lock: dialogue first, then effects and ambience, then music.
4. Optional retime or upscale, shot by shot, with an A/B decision on each. If a shot's duration changes, remap audio and captions before the final mix.
5. One color finish.
6. Master, probe, play back, archive.

Changing the picture after sound has started is a new lock. Restart steps 3 to 6 for the changed shots.

## First pass with Auto-Editor

[Auto-Editor](../repositories/auto-editor.md) cuts silence, motionlessness or black frames by rule and can export a timeline for Premiere Pro, DaVinci Resolve, Final Cut Pro, ShotCut, Kdenlive or CMX 3600 EDL.

- Use it on recorded voice takes and walkthrough footage, **before** facial inference and picture lock. Cutting after lip sync is generated breaks sync, captions and timecode.
- Run `--preview` first, keep `--margin` generous (default 0.2 s) and keep originals. Silence analysis is not narrative judgment: deliberate pauses and reaction shots are cuts you would not make.
- Do not point it at rendered animation. Its decisions come from loudness and pixel motion, not from story.
- One editor owns each cut. [kit/silencecut](../../kit/silencecut/README.md) is the tested loudness-only alternative; it writes an EDL and checks A/V sync on its own render.

## Generated and licensed sound

| Stem | Source | Rule |
| --- | --- | --- |
| Dialogue | Approved recordings, trimmed first | Never generate dialogue with [MMAudio](../repositories/mmaudio.md); it makes unintelligible speech-like sound. |
| Effects and ambience | MMAudio candidates, recorded Foley or licensed libraries | Generate per shot, not per film |
| Music | Licensed or original, with a cue sheet | MMAudio sometimes adds unrequested background music; remove it |

MMAudio facts that change how you use it:

- Clips are 8 seconds by default, and large deviations lower quality. Generate per shot or beat and join in the editor.
- CLIP reads frames at 8 fps and Synchformer at 25 fps; clips under 25 fps get duplicated frames. Synchformer resizes the shorter edge to 224 pixels and center-crops, so action outside the center is not seen for timing. Frame the key action in the center or place hits by hand.
- Higher-resolution input only slows decoding. Feed a small proxy.
- Code is MIT, but checkpoints are CC BY-NC 4.0 and the training data have their own licenses. For commercial work, use recorded or licensed audio. It was tested only on Ubuntu upstream.

Keep stems separate until the mix. Verify sync at the frame clock, intelligibility of dialogue and rights for every file in `audio[]`.

## Retime and upscale

Native target-rate rendering beats both, for synthetic scenes. Use these only when a shot wins an A/B test at delivery size.

- [RIFE](../repositories/rife.md) interpolates between adjacent frames of one shot. Never run it across a hard cut, and treat invented frames as invention, not capture. `--exp=N` multiplies frames by 2 to the N; `--fps` makes slow motion and the README says "the audio will be removed". Check ffprobe duration and rate, then remap audio and captions.
- Quality depends on motion: occlusion, thin objects, fast rotation and repeating patterns ghost or warp. Review at full speed and frame by frame against the original.
- The pinned repository pins numpy at 1.23.5 or lower and downloads weights by hand; newer models live in Practical-RIFE. Use an isolated environment.
- [Real-ESRGAN](../repositories/real-esrgan.md) upscales per frame, so inspect flicker, fine detail, hallucinated texture and identity. Keep it off text and faces that must stay accurate.
- Record the order (retime then upscale, or the reverse) per shot in `retime[]` and `upscale[]`.

## Color

[Colour](../repositories/colour.md) is a numerical library, not a grading tool, and it is Alpha. Use it to prove the math, and grade in Blender's compositor or another approved tool.

- Write the chain once: working space, transfer function, display transform, white point, exposure and output tags. Apply the display transform one time. A double transform is the common fault, and a viewer can hide it.
- Compute expected values for a few patches with Colour and compare them with decoded pixels from the render and from the master. This catches wrong tags and double transforms.
- General practice: EXR for linear or HDR intermediates, PNG for display-referred frames, and state alpha handling.
- Pin an exact Colour release. The pinned develop branch needs Python 3.13 or later; release v0.4.7 allows 3.11.

## Master and delivery

Use FFmpeg and ffprobe, and keep a mezzanine master plus the edit decisions.

| Check | Pass when |
| --- | --- |
| Streams | Declared video and audio streams are present, with the codec, size and rational frame rate in `export` |
| Frame count | Decoded frame count (`-count_frames`) equals the timeline's frames |
| Audio length | Within one frame of the picture |
| Color | Tags and pixel patches match the finish chain |
| Sync | A clap or an on-screen cue lines up at the head, middle and tail |
| Playback | Played in the target player; cuts clean, no pops, captions inside safe areas |

Archive source shots, stems, manifests, hashes and the license ledger beside the master. Build flags decide an FFmpeg build's license: enabling libx264 makes the build GPL.

## Proven and proposed

Proven here: the frame clock, frame-exact encode, ffprobe stream checks and a silence-cut EDL with a sync self-check. Proposed: MMAudio, RIFE and Colour inside this order, and every shot-local retime or upscale decision.

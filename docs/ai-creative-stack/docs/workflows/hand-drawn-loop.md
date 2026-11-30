# Workflow 29: Hand-drawn loop

Make one hand-drawn identity and a six-second seamless-looking loop from versioned source. The worked plan is the example in [the manifest](../../templates/illustration-motion-spec.json): an original character placeholder, seed 17, 180 frames at 30 fps, 1080 by 1080, with no duplicate terminal frame. It is a plan. Nothing here has been run.

![One approved hand and one frame table make a loop; the seam and seek samples gate the render](../diagrams/hand-drawn-loop.svg)

## Objectives

- One approved style, drawn from a program and a seed, so a new size or a sister image is a rerun and not a redraw.
- A frame table declared before rendering: indices 0 to N-1, rational fps, loop period and policy.
- A last-to-first step that matches the loop's ordinary steps, and frames that come out the same whether reached by playing or by seeking.
- Deliveries that match the target: opaque MP4, GIF, or an alpha format, plus a still and a reduced-motion fallback.
- A manifest whose validation fields say what was run, and nothing more.

## Prerequisites

- **Rights.** An original or authorized character and palette. Fonts, audio and any imported image are cleared separately. anidoodle ships no assets except three named exceptions; its sound pack is optional and has mixed licenses.
- **Runtime.** Node 20 or newer, a Playwright Chromium, and ffmpeg for anything that moves, per the [anidoodle guide](../repositories/anidoodle.md). Install in a project copy; the plugin runs Node scripts.
- **A brief.** Palette, seed, size, safe area, target players and whether alpha is needed. Optional board: [Excalidraw](../repositories/excalidraw.md).
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| One hand-drawn identity and its loop | [anidoodle](../repositories/anidoodle.md) | 32 styles, each a way of making a mark, all pure functions of a frame and a seed. Documented, not run here. |
| Sketch primitives only | [Rough.js](../repositories/rough-js.md) or [kit/sketchy](../../kit/sketchy/README.md) | Lighter when you need shapes, not a drawing program. Fix the seed before rendering frames. |
| A walking or running figure | [Line Art Animation](../repositories/line-art-animation.md) | Character-specific gait solver. One stroke system per figure. |
| Board | [Excalidraw](../repositories/excalidraw.md) or [tldraw](../repositories/tldraw.md) | Shot IDs and a rough pose sheet; never the timeline. |
| Seam, seek and file checks | anidoodle's `verify-export --loop` and [kit/loopgate](../../kit/loopgate/README.md) | Two independent readers of the same file. |
| Page capture, if the loop is a web page | [kit/framecap](../../kit/framecap/README.md) | Frame-exact video of a seekable page, with ffprobe checks. |
| Probing | ffmpeg and ffprobe | Count, rate, duration, pixel format. |

## Rejected alternatives

- **Regenerating the character per frame with an image model.** The identity drifts. The point of this workflow is one identity from one program.
- **Two stroke systems on one figure** (for example Rough.js and Line Art Animation). They fight over the same lines.
- **GIF as the master.** It is a delivery format with a small palette. Keep the source and the lossless frames.
- **Encoding a duplicate terminal frame by habit.** It holds one frame twice and reads as a stutter.
- **Treating a nonzero seam difference as the defect.** Compare it with the loop's own steps instead.
- **Running rembg on transparent or procedural output.** It can only lose edges. See [cutouts and alpha](../illustration-paper/cutouts-and-alpha.md).

## Execution

1. **Brief and style card.** Write the palette, seed, size, safe area, target players, alpha need and fallback. Record them in the manifest with status `planned_not_executed`.
2. **One sample still.** Pick one style, read its recipe header first, and draw one still. Render it twice and keep the printed `reproducible` line with the source. A person approves the hand here; this is the cheap place to be wrong.
3. **Program and seed.** Keep the character definition and the drawing program in version control. Put variation in a table of seeds or parameters at the top of the module.
4. **Frame table.** Declare `fps_numerator`, `fps_denominator`, `frames` and `loop`. For a six-second loop at 30 fps that is 180 frames, indices 0 to 179. Drive motion with whole-number periodic functions of t so frame 180 would equal frame 0, and do not encode it.
5. **Seam and seek samples.** Render frames 0, 1, 89, 90, 178 and 179 in shuffled order on a fresh page, then in order, and compare. Hashes first; PSNR above the bar written in the brief if they differ. Check the wrap step against the loop's own steps. Look at three frames across the wrap.
6. **Gate.** If the seam or the hand fails, fix the source (period, easing, seed), never the pixels, and rerun step 5. If the same failure repeats, stop and report.
7. **Render deliveries.** MP4 for the opaque master and for social; GIF for email or READMEs; WebM (VP9) or APNG when alpha is required, with the background left unpainted. Use `--poster-frame N` if a platform shows frame 0 as the thumbnail.
8. **Probe the files.** ffprobe for frame count, rate, duration and pixel format. Decode a frame of any alpha file and read its alpha. Run `verify-export --loop` on the loop. Play each file in the target over its real background.
9. **Fallback.** Export a still chosen for how it reads at rest, and wire a `prefers-reduced-motion` path for any web delivery.
10. **Update the manifest.** Set each validation field to `pass`, `fail` or `not_applicable` from what you ran. The schema refuses `validated` while any is `not_run`.

## Failure modes

| Symptom | Likely cause | Response |
| --- | --- | --- |
| A visible hitch once per loop | A motion term with a non-integer period, or a duplicated terminal frame | Make every term periodic over the frame table; drop the duplicate |
| Frame 90 differs between a seek and a play-through | State carried between frames, a clock read, or an unseeded random call | Move the state into a pure function of frame and seed |
| Halftone or fine hatching changes between machines | Sub-pixel registration shifts, which upstream measured at 17 dB while looking identical | Compare by PSNR with a stated bar, not by eye |
| First cold run fails every probe, later runs pass | Unexplained; anidoodle recorded one and could not reproduce it | Run the direct probes before accepting a green rerun, and write it down |
| Alpha file plays opaque | The format or player drops alpha, or the background was painted | Leave the background unpainted; confirm in the real player |

## Evidence status

Documented upstream, at the pinned commit: 32 styles; the pure-frame contract with a seeded random; `still.mjs` printing `reproducible` after two draws; PNG, MP4, GIF, WebM with alpha and APNG outputs; `verify-export --loop`; the `--poster-frame` option. Proposed here: the step order, the sample frame indices, the manifest fields and the kit/loopgate pairing. Not run: every command in this workflow.

## Handoff contracts

| Producer | Consumer | Artifact | What to check |
| --- | --- | --- | --- |
| Brief author | Drawing program | Style card and manifest | Palette hex values, seed, size, fps as a rational |
| Drawing program | Renderer | Source module with seed | Pure in frame and seed; no clock reads |
| Renderer | Seam check | Frames 0 to N-1 or the MP4 | Count equals `frames`; no terminal duplicate |
| Renderer | Delivery | MP4, GIF, WebM or APNG | Declared rate and size; alpha present only where promised |
| Delivery | Player | File plus fallback still | Plays on the target; reduced motion shows the still |
| Whole run | Reviewer | Manifest with validation fields | Every claimed pass has a command and an output |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md). **Expressive motion** Floor: each clock has one owner, seeking to a frame gives the image that playing to it gives, reduced motion is honored. **Motion and video** Floor: ffprobe reports the declared codec, size, rate, frame count and duration. **Delivery** Floor: every declared artifact opens and matches its format, and rights are recorded. Style continuity across frames and the unintended-jump check are Reflex: fix or write down why. Frame-by-frame review at full size is Finish.

## Deliverables

Source program and character definition; the style card; one still; the loop in each declared format; the fallback still; the seam and seek evidence with its thresholds; the filled manifest; and a short report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/hand-drawn-loop.mmd)

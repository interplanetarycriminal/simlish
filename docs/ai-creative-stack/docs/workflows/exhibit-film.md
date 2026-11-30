# Workflow 35: Exhibit to film

Turn a finished interactive lesson into a film by sampling the lesson itself, frame by frame. Same model, same drawing, same numbers. The film adds a timeline, a cursor and sound, and nothing that could disagree with the machine.

![An approved lesson gives a timeline of frames and event marks. The sampler seeks the lesson for each frame and must give the same frame in any order; sound is placed on event marks; frames and sound become one master, which passes jump, sync and stream checks before it ships](../diagrams/exhibit-film.svg)

## Objectives

- Frame `i` shows the lesson at `i / fps`, whatever was drawn before it.
- The cursor's presses are entries in the lesson's input log, not a copy of the animation.
- Sound sits on model events, and the master meets the brief's loudness.
- Any paused frame opens as the live lesson in the same state.
- Every frame that changes far more than its neighbors has been looked at, and explained or fixed.

## Prerequisites

- **A lesson that passed [workflow 34](model-first-exhibit.md)**, with its model hash, its states and their settled times.
- **A seek.** `setTime(t)` as in the [time contract](../contracts/time-contract.md), or a replaying seek that has been proven to be order independent. Anatomy figures run on a wall clock and need this added first.
- **A still picture plan.** Size, fps, length, what each beat shows, and what the first and last frames are. 60 fps when motion carries the meaning, 30 otherwise.
- **Rights** for any sound or type that the lesson did not already have.
- **Chrome and FFmpeg** on the PATH. Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Frames from a page | [kit/framecap](../../kit/framecap/README.md), or the render script in [fixtures/seekable-scene](../../fixtures/seekable-scene/README.md) | Tested. Seeks and screenshots each frame with no npm dependencies |
| A film with titles, several scenes or data | [HyperFrames](../repositories/hyperframes.md) or [Remotion](../repositories/remotion.md) | Documented as seekable. One of them, and it owns time. The [time contract](../contracts/time-contract.md#how-each-renderer-drives-the-contract) lists what is verified |
| Jump, seam, edge and flicker checks | [kit/loopgate](../../kit/loopgate/README.md) | On frames or on the encoded file |
| Sound from events | A scripted score or licensed tracks; [jsfxr](../repositories/jsfxr.md) for effects | Placed by time in the event list, mixed and measured with FFmpeg |
| Encode and inspect | [FFmpeg](../repositories/ffmpeg.md) | Last step. It says nothing about truth |
| Film taste | [cinetic](../repositories/cinetic.md), [Every Frame is Code](../repositories/every-frame-is-code.md) or another director, one at most | Pacing and framing only. Never a second timeline |

## Rejected alternatives

- **Screen recording.** Drops frames on slow moves, records the cursor's hesitation, and cannot be repeated.
- **Re-animating the lesson in a video tool.** Two machines, and the second one is wrong a week later.
- **A seek that only works forward.** It passes a straight render and fails the first time you need one frame again.
- **Speeding up the clip afterward.** The machine's own clock then shows the wrong time. Use a time map instead.
- **Judging smoothness by pixel differences alone.** It flags every cut and misses every wrong number.
- **Audio drawn from the picture.** Guessing events from pixels, when the model already lists them.

## Execution

1. **Freeze the lesson.** Record the model hash and page hash. If either changes later, the film is stale.
2. **Write the story.** Beats in order, each with a start, a length, its state and one line of caption. Put the prediction as a held frame, long enough to answer. First frame readable on its own, last frame the answer.
3. **Make the time map.** Film time in, story time out. State the factor wherever it is not 1, show the factor on screen, and keep the machine's clock in real time. A 27-second pour shown in 6.5 seconds is about 4 times real time.
4. **Make the input log.** The cursor travels, then presses. Each press is an entry at its story time and goes through the lesson's own handler. The log, not the cursor, changes state.
5. **Event list.** Ask the model for every event with a time: a tooth meets, a valve opens, a level reaches a line. Save as data. Sound and captions read it.
6. **Prove the seek.** Seek twenty times in random order, including times before and after a press, and compare with the same times in order. Pixel equality on one machine, state digest across machines. If a stepped model is slow, add checkpoints and repeat.
7. **Stills first.** Render one frame per beat and look at them at delivery size. Fix composition here, not in the edit.
8. **Render.** One viewport, one browser build, one scale factor, numbered frames. Record versions, fps, size, frame range and wall time.
9. **Jumps.** Compare neighboring frames inside each continuous move. List planned cuts first and leave them out. Open every frame that stands far above its neighbors: a part that vanishes, a label that swaps, a pose that skips. Fix, then rescan that move.
10. **Sound.** Place effects on the event list, music under them, and keep the machine's own sounds in front. Measure loudness and true peak. The article's figure was -14 LUFS; use the platform's.
11. **Encode.** Declared codec, pixel format, frame rate, frame count and duration. Read the result back with ffprobe.
12. **Compare with the lesson.** At each beat, open the live lesson at the beat's link and compare state with the film's frame. They must agree. This is the check that catches a film made from yesterday's lesson.
13. **Watch it.** Once at speed with sound, once without, once with a person who has not seen the lesson. Ask what they think it showed. Fix the story, not the model.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Lesson | Timeline | Page, model hash, states with settled times | A beat's time is a settled state |
| Timeline | Sampler | Time map, beats, input log, event list (JSON) | Monotonic time map; presses inside the story |
| Sampler | Renderer | `seek(t)` | Order independence, reset, log-aware |
| Renderer | Encoder | Numbered PNG frames and a render record | Count matches, size matches, no gaps |
| Event list | Sound | Times and kinds | Every effect has an event, and the reverse |
| Encoder | Delivery | Master and ffprobe report | Codec, fps, frames, duration, audio present |
| Film | Page | Chapter links | Each link opens the same state |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Time contract** (seekable, repeatable, pause to play, stream), **Motion and video**, **Learning** (one idea per beat, the prediction answerable), **Expressive motion** for one owner per property and per clock, and **Delivery**. Order independence, state agreement at each beat and the declared stream are Floor. A jump left in is Reflex: it needs a written reason. Music and type polish are Finish.

Also check: no text inside a move it is meant to explain; captions inside safe areas; a still from the middle that explains the film without sound; and, for a vertical cut, that the machine is not cropped to fit.

## Deliverables

Timeline JSON with time map, beats, input log and event list; frames or a reproducible command; master and ffprobe report; jump report with each flagged frame's reason; loudness figures; chapter links; hashes of the model and page that were filmed; rights list; and an execution report with each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/exhibit-film.mmd)

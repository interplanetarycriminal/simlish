# Workflow 31: Style study short

Study one motion-design style through a finished reference film, write its grammar down as a style card, then build an original short in that grammar on a fixed frame clock, with a draft gate before any scale-up. The reference is a teacher, not a template and not a second director. The worked plan uses the reference collection's line-boil film as the study subject and an original story as the brief. It is a plan; nothing here has been run.

![Study one style's grammar, write it down, then build an original story with a fixed clock and a draft gate](../diagrams/style-study-short.svg)

## Objectives

- One style chosen for the audience, not for novelty, and recorded as a style card with the rules to keep.
- An original story, original assets and a cue sheet. Nothing from the reference film's brand, copy or characters.
- One frame clock. Any frame is addressable by time, and the soundtrack is baked and hashed.
- A draft of 10 seconds or less judged against the card before more is built.
- A final file probed for size, rate, frame count, duration and audio, with rights recorded.

## Prerequisites

- **Rights.** Fonts are not bundled by the reference, so license the ones you use. The reference's samples, HDRI and photos are CC0 or public domain per its README; yours need their own records. Third-party brands in the reference are not yours to reuse.
- **Runtime.** For the reference's own route: Node 22.12 or later, Chrome, ffmpeg, Python 3.11 or later, and Blender only for the 3D film, per the [mg-styles-15 guide](../repositories/mg-styles-15.md). Repository size is about 570 MB; clone only what you need.
- **A film method.** The project's one timeline owner: [cinetic](../repositories/cinetic.md), [Lemo Opuscar](../repositories/lemo-opuscar.md), [motionmaxxing](../repositories/motionmaxxing.md) or its own renderer. Pick one; this workflow borrows grammar and does not add a director.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Study a style's grammar | [mg-styles-15](../repositories/mg-styles-15.md) | 15 films of 10 seconds each, each with a prompt and full source. Documented, not run here. |
| Render the original short | The project's chosen engine: [HyperFrames](../repositories/hyperframes.md), [Remotion](../repositories/remotion.md), [kit/framecap](../../kit/framecap/README.md) for a seekable page, or the reference's `harness/render.mjs` | One renderer. A page with a `renderAt(t)` function suits any of them. |
| Frame-exact check | [kit/framecap](../../kit/framecap/README.md) and [kit/loopgate](../../kit/loopgate/README.md) | Seek to a frame and compare with the in-order render. |
| Soundtrack | The reference's `audio.py` route, or a licensed track | Bake to a WAV and hash it. |
| Review | A person, plus a second AI with the reference's `rubric.md` if you want one | The reference's scores come from that AI and are author-reported. |
| Style card and contract | [DESIGN.md](../repositories/design-md.md) with [kit/designmd](../../kit/designmd/README.md), if the style must reach a UI | The card can stay a short document otherwise. |

## Rejected alternatives

- **Copying a reference film's brand, copy or characters.** Keep its Signature features and replace its Creative seed.
- **Combining two incompatible styles.** The reference calls Signature features the part that makes a style recognizable at a glance. Two sets fight.
- **Using the reference as a second timeline director.** Each reference film is timed by its own page and `cues.json`. Your film has its own.
- **Trusting the same prompt to reproduce the same film.** The README says it makes a different film every time, and one run usually misses the published finish.
- **Treating the jury scores as quality evidence.** The 7.57 to 8.21 out of 10 come from a second AI the author ran; they are author-reported.

## Execution

1. **Pick one style.** Choose by audience and message. The 15 are line boil, isometric 2.5D, flat vector, line art, 3D render, shape morph, sticker explainer, cyberpunk HUD, collage, aurora and glass, Bauhaus, synthwave and VHS, pixel art, liquid motion and variety captions in 9:16.
2. **Study the film.** Watch it with sound, then read its prompt in `prompts/`. The prompt has four sections: output spec, technical route, creative seed and signature features. Read the source of one scene, and note how the page draws a moment from a time value.
3. **Write the style card.** Capture the signature features, palette, shape and edge rules, motion rules (easing, timing, what never moves), type and sound rules. One page. Keep what makes the style recognizable; list what you will change.
4. **Original story and assets.** Write the story in three sentences, list the assets you will make, and record rights. Replace the Creative seed; do not edit Signature features.
5. **Frame clock and cue sheet.** One renderer, one frame table. Put every event in one cue sheet, as the reference does with `cues.json`, so picture, sound and captions share frame numbers.
6. **Draft render.** Render 10 seconds or less. Open frames, not only the video: text legible at delivery size, contrast, edges, motion rhythm.
7. **Gate.** Compare the draft with the card and the story, with a person and optionally a second reviewer. Fix one thing at a time and re-render the draft. If the same failure repeats three times, stop and report.
8. **Seek test.** Render five probe frames out of order and in order; compare hashes, or PSNR above the bar in the brief. Hash the baked soundtrack.
9. **Final render and probe.** Render at the delivery profile. ffprobe the size, rate, frame count, duration and audio streams. Review on the target device.
10. **Deliver.** Scene source, the prompt or spec, the cue sheet, the render, review notes and the style card.

## Failure modes

| Symptom | Likely cause | Response |
| --- | --- | --- |
| The film looks like the reference with new words | Assets and composition copied | Rebuild the scenes from your story; keep only the grammar |
| Lettering differs from the plan | Fonts missing, so the browser fell back to system fonts | License and install the fonts, then rerender |
| A frame differs after a seek | State kept between frames, or an animation not driven by `renderAt(t)` | Drive it from time; the reference's renderer also seeks CSS and WAAPI animations |
| Audio differs on a rerun | Numerical library changes; the reference saw 11 of 15 soundtracks differ | Bake the WAV once and hash it |
| Draft passes, final fails | Scope grew after the draft | Review one more draft at the new scope before final |

## Handoff contracts

| Producer | Consumer | Artifact | What to check |
| --- | --- | --- | --- |
| Reference study | Style card | One-page card | Signature features copied; Creative seed replaced |
| Story author | Scene source | Three-sentence story and asset list | Every asset original or authorized |
| Scene source | Renderer | A page or composition addressable by time | Seeking equals playing |
| Cue sheet | Renderer and audio | Frame-numbered events | One source for picture, sound and captions |
| Renderer | Reviewer | Draft MP4 and frames | Legible at delivery size |
| Whole run | Archive | Manifest and notes | Rights, fonts and hashes recorded |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md). **Expressive motion** Floor: one owner per clock and property, seeking equals playing. **Motion and video** Floor: ffprobe matches the declared codec, size, rate, count and duration, and audio is present where required; Reflex: cuts land on beats, captions stay in safe areas. **Delivery** Floor: rights for every font, image, audio file and code. Narrative clarity and legibility are Reflex, written down if waived. Timing matches the card; frame-by-frame review is Finish.

## Deliverables

Style card; story and asset list with rights; scene source; cue sheet; baked soundtrack and its hash; draft and final renders; probe output; review notes; and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/style-study-short.mmd)

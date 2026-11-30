# lessonkit

Interactive lessons where one model drives everything on screen, and a checker that makes the page prove it in headless Chrome.

A lesson is a folder. Its model is a pure function, `sample(inputs, seconds) -> state`. The player samples that state once per frame, and the figure, the readouts, the captions, the text description and the film are all made from it. The checker opens the page and reads those outputs back: text, SVG transforms, pixels, focus and accessible names. It compares them with the model, run separately in Node.

**Stands in for:** the V14 package's lesson contract, template and gears example, and the part of [Anatomy](../../docs/repositories/anatomy.md) that serves teaching: a drawn mechanism that works. It uses [framecap](../framecap/README.md) for film and follows the [time contract](../../docs/contracts/time-contract.md).

**What it does not do compared with them:**

- Anatomy draws isometric figures of invented machines with its own drawing kit, WebGL layers, React output and a 3D beta. lessonkit has no drawing kit. Each lesson brings a flat SVG view.
- Tweakpane edits arbitrary parameters. lessonkit has plain sliders and number fields for the declared inputs, and nothing else.
- Remotion and HyperFrames compose films with media and edits. lessonkit renders the lesson's own timeline, with no sound or narration.
- It is not a physics engine. Each lesson brings its own model.

## The two lessons

| Lesson | Question | Mechanism | Independent check |
| --- | --- | --- | --- |
| [gears](lessons/gears/lesson.json) | Why does the bigger wheel turn slower? | Two spur gears with involute teeth, cut as the envelope of a rolling rack cutter, including the root fillet | The closed-form involute, which the model does not use. Overlap and gap measured on the outlines over a full tooth cycle, in the model and again on the paths the page drew |
| [straightline](lessons/straightline/lesson.json) | Can hinged rods draw a perfectly straight line? | The Peaucellier-Lipkin linkage, placed by circle inversion | Newton's method on the six rod lengths, without the inversion formula, and the circle or line the pen must follow |

Both use one visual rule. Red ink is what you turn or change, blue ink is what follows, and violet, the two inks overprinted, is what both sides share. Everything else is black ink on a drawing sheet. The grid is drawn in the model's units, and the readouts sit in the sheet's title block. Films are in `out/films/`.

## A lesson folder

| File | Holds |
| --- | --- |
| `lesson.json` | Question, objective, model kind, assumptions, omissions, inputs with units, ranges and steps, expected cases worked by hand, properties, source notes, readouts, the drawn parts and what they must equal, the text description, stages, verification commands. The contract is [lesson.schema.json](lesson.schema.json), a superset of the package's schema |
| `model.mjs` | `sample(inputs, seconds)`, `version`, and optionally `rephase(from, seconds, to)`, the model time at which new inputs show the same pose, so a speed change does not jump. Refuses bad inputs with `RangeError` |
| `view.mjs` | `mount({ world, overlay, defs, s })` returning `render(state, ui)`. The player owns the world frame (model units, y up), grid, camera and every number. A figure label names its state path with `data-value`, and the player fills it |
| `checks.mjs` | The lesson's own independent checks of the model and of the drawn page. Without it the model is UNKNOWN |
| `index.html` | Loads the player |

A **stage** has a caption, optionally a shorter `film_caption` (and its prediction a `film_reveal`) for the film, which cannot be paused, a rate (model seconds per story second), layers to show, inputs to set, an optional camera move and an optional prediction. Its beat is a settled moment. Its transition runs in the 1.2 s before the beat, and the caption changes first. What the learner does is an event at a story time, so any moment can be replayed and a seek never depends on history. Until the question is answered or skipped, the answer is masked in the readouts, the words, the labels and the drawing, and the inputs are locked. Play, the slider, the stage list and Next stop there too. The right option is the one the model computes.

## Use

```sh
node lessonkit.mjs validate lessons/gears
node lessonkit.mjs check lessons/gears --report report.json     # about 40 s on an idle machine
node lessonkit.mjs check lessons/gears --only readouts,layout
node lessonkit.mjs film lessons/gears --out gears.mp4 --fps 30 --size 1280x720
node lessonkit.mjs stills lessons/gears --out stills
node lessonkit.mjs pack lessons/gears --out gears.html           # one file, opens from disk
node lessonkit.mjs serve lessons/gears --port 8123
node adapters/v14-gears.mjs <package>/examples/v14-gears
```

Exit codes: 0 pass, 1 fail, 2 needs review (a check is UNKNOWN), 3 bad input. `serve` runs until stopped. Node 22 or newer, Chrome, and for films `ffmpeg` and `ffprobe`. No npm packages and no network.

## What the checker proves

| Group | Check | How |
| --- | --- | --- |
| contract | Schema, ranges, state paths, one correct option per question, no clocks or chance in source, **no typed numbers in captions**, film words readable in their time (0.3 s a word plus 0.5 s, title, question and options included) | Read from the files, words counted as the model fills them |
| model | Expected cases, purity, finite everywhere, invalid inputs refused, declared properties (monotonic, equal, symmetric, conserved, limit, bounds), continuity at 30 fps, the lesson's independent method | Node, seeded |
| clock | Model time at each story time | Stepped integration of the declared rates against the player's closed form |
| readouts | Every readout, figure label and number in the description equals the model | 14 random seeks with random inputs plus 8 input corners, set on the page's own controls, parsed from the DOM, within displayed rounding |
| geometry | Angles, positions, lengths, areas and outlines | `getScreenCTM` relative to the world frame, whose own matrix must be uniform and upright. Marked parts are also isolated and found in pixels at 2x. Each input is swept and must change the picture and a readout |
| state | One store | Bends each state value inside the page's model in turn. Every readout, label, number in the description and drawn part that uses it must follow |
| seek | Order independence, live play against seeking, bad times refused, time contract | Full DOM comparison in shuffled order and on a fresh page, plus pixels |
| predict | The question comes before the answer | Masks in text, words, labels and drawing. Four ways past the gate tried. Right, wrong and Show me |
| inputs | Rejected or visibly clamped | Typed into the fields: too big, too small, not a number, empty, fraction |
| keyboard | Every stage with Tab, Enter and Space. Every control focusable, focus visible | Real key events. Focus compared as pixels |
| names | Names, a description that follows state, quiet live regions | Chrome's accessibility tree, and mutations counted during play |
| motion | Reduced motion | Counts the different pictures during play, with and without the preference |
| layout | 390 and 1280 px: overflow, overlap, clipping, size, targets, contrast | Text boxes at every stage and input corner. Contrast measured from pixels |
| film | Frames match live seeks, and the lesson opened by link is in the frame's state | Fresh page per probe frame, plus `digest()`, plus decoding the MP4 |

## Test

```sh
node test.mjs [--v14 <folder>]
```

Result on 2026-11-30 (Windows 11, Node 24.14, Chrome 158 headless with software WebGL, FFmpeg 7.1): **61 of 61 checks pass in 396 s** (run with `V14_GEARS` set, on a machine busy with other work). Without the folder the V14 checks are listed under `not_run`.

| Part | Result |
| --- | --- |
| gears | 57 of 57 checks pass, none unknown |
| straightline | 55 of 55 checks pass, none unknown |
| Involute | 5,018 flank points within 9e-14 mm of the closed form |
| Mesh, in the model | 5 tooth pairs at 32 phases of a tooth cycle: no overlap, widest gap 0.0032 mm (tolerance 0.004 mm, 0.2% of the module) |
| Mesh, as drawn | 21 poses read from the page: no overlap, widest gap 0.0019 mm |
| Linkage | 594 poses, closed form within 8e-14 mm of the numeric solve |
| Pixels | Marks found within 0.21 px (gears) and 0.36 px (straightline) of the model |
| State store | 26 and 21 state values bent one at a time, 38 and 45 followers checked |
| Planted defects | 8 in the model, 27 in the page and 1 in the film, all caught by the check written for them. A check that crashes does not count as a catch |
| Clean variants | Another palette and a much longer caption: not flagged |
| Films | gears: 1080 frames at 30 fps, 15 probe frames, 14 byte-identical to fresh live seeks and the rest within 3 antialiasing pixels, 15 of 15 digests equal. straightline: 14 probe frames at 2 fps within 1 pixel, 14 of 14 digests. The test also decodes the kept films and compares them with live seeks |

The overlap measure has its own control. A gear turned half a degree into its driver measures 0.328 mm of overlap where geometry gives 0.328, and 0.272 the other way, after the backlash is used up.

**Films redone later on 2026-11-30, and what was rerun.** kit/filmgate failed the gears film, so both kept films were rendered again by the page itself at 24 fps and 960x540 (gears 864 frames, straightline 1008), tagged BT.709, with short film captions, a 5% margin and larger, darker readout labels. A film frame is now painted whole, which removes the antialiasing differences between visits. `out/result.json` and the table above are the earlier full run and were **not** rerun.

| Rerun after the change | Result |
| --- | --- |
| `validate` on both lessons | gears 28 of 28, straightline 26 of 26, each with the new reading-time check |
| Planted in the film text: a long caption, a typed number, an unknown path | 3 of 3 caught by the check written for them |
| `film` on both lessons | 15 of 15 probe frames byte-identical to fresh live seeks and 15 of 15 digests, each. Encoded frames at CRF 20: 31.8 dB (gears) and 32.3 dB (straightline), limit 30. All 4 checks pass on both |
| Kept film against live seeks, frame count and tags | Both pass: 31.7 dB each, at least 11.2 and 8.8 dB better than 0.7 s later |
| Every twelfth frame of the kept files against the captured frames, in RGB | At least 30.3 dB (gears) and 31.7 dB (straightline). 4:2:0 color alone limits these pages to about 33 dB |
| `check lessons/straightline --only layout,predict,names` (its answer labels are shorter) | 34 of 34 pass (with the contract and model checks) |

Not rerun: everything else in `test.mjs`, including the planted page defects and the full browser checks of gears.

The kept films are those captured frames encoded once with framecap's color filter and x264 `veryslow`, `-tune animation`, CRF 26, which keeps `out/` at 4.7 MB. `out/stills/` holds phone and desktop views.

**The V14 package's own gears example**, run unmodified through `adapters/v14-gears.mjs`: 26 pass, 9 fail, 1 unknown, 2 not applicable. The package claimed model tests only, and those claims hold.

| Passes | Fails |
| --- | --- |
| Model against expected values, purity, invalid inputs, ratio properties | The figure's text description never changes |
| Every readout, and every transform and mark, pixels included | No `window.__scene`, so framecap cannot seek it (it has `window.seek`) |
| One state store: swap its model and the picture and readouts follow | The template declares `input_rpm`, but the page has no control for it |
| Seek order, live play against seeking, bad times refused | Reset returns the time but leaves the tooth counts |
| Names on controls, visible focus, contrast, no overflow at 390 px | No stages and no prediction step |
| | Reduced motion is ignored (157 pictures in 2.6 s of play) |
| | Figure labels are 8.8 px at 390 px, and they do not follow the wheels |

The nine failing checks are: text description from state, description changes with state, time contract, input coverage, restart, stages by keyboard, prediction, reduced motion and the 390 px layout. The unknown is the independent method.

## What looking and checking found

- **Captions went false during transitions.** Inputs first ramped in the second before a beat, under the old caption. At one film frame the page said 33 teeth push 22 "round twice" while the readout said 9 rpm. The time contract's rule that a beat is settled needs a partner: the caption changes when the transition starts. That bug also led to the rule against typed numbers.
- **A masked readout is not enough.** The one-second arrow would show the hidden speed, so the view hides it too, and the prediction check reads the drawing as well as the text.
- **Byte equality is too strict for SVG in Chrome** outside film mode. Two visits to one state, with identical DOM, differ by 1 to 7 antialiasing pixels, because Chrome repaints only what changed. Comparisons allow 25 pixels. A wall clock in the view changes thousands.
- **A hand-worked expected value was wrong.** 105.6257 instead of 105.6268. The check failed the model, and the arithmetic was at fault.
- **Two state values held one fact** (the rim arc length, and OP times OQ). Bending each value in turn showed that the picture used the other copy.
- **Marks must be isolated before their pixels are measured.** With labels and rods on top, the center of a correct joint looked 2 px off.
- **Hidden controls kept history.** Answer options stayed in the page after their stage, so a later visit to an earlier time had different DOM.
- **A live region that shows a live number never stops talking.** The caption was one, found by reading the code; the plant measures 3 announcements in 1.6 s of play. Stages are now announced once.
- **Labels failed at real sizes:** a hub number cut by the close-up's edge, and joint A over the area label. Both were found by the layout check.
- **Restart could be fooled.** Returning to time 0 looked clean even when the learner's changes were kept, because they apply later. The check now plays on.
- **Fixed waits failed under load**, when Chrome gave the page no frame for half a second. Waits now watch the clock.

## Limits

- The checker proves that the page agrees with its model, and that the model agrees with the independent method the lesson brings. It cannot tell whether the model is the right one for the question or whether anyone learns from it. No learner has used either lesson.
- A state value that is stored twice can be bent in one place and drawn from the other. Express drawn parts in the values the view uses, and tie duplicates together with a property.
- Words are not checked for truth. "Twice as fast" in a caption would pass; "2 times" would be refused as a typed number.
- Drawn outlines are read as absolute M, L, H, V and Z paths. Arcs are measured by length only.
- Overlap is checked between pieces of text, and contrast over whatever lies behind them. A label covering an important part of the drawing needs eyes.
- The gear mesh is exact to the drawn chords: 14 per flank, up to 0.0032 mm from the true curve. Contact points are closed form.
- One engine only (Chrome, software rendering). Firefox, Safari, touch and real screen readers were not tested. The type is designed for Bahnschrift and Sitka on Windows and falls back elsewhere, which changes line breaks.
- The focus check compares pixels around each control. The answer options show focus on their whole row.
- Films have no sound. Phone-shaped films were not tried.

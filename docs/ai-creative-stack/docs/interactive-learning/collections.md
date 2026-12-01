# Lesson collections, and films from the same model

Two ways a finished lesson grows: into a set of lessons that share a look and a method, and into a film that shows exactly what the lesson does. Both start only after one lesson has passed every gate in [interactive learning](README.md).

![A versioned model feeds an interactive lesson and a frame sampler. The lesson gets its own checks, the film gets seek, jump and stream checks, and one question joins them: is the state the same at every beat](../diagrams/learning-delivery.svg)

[Editable diagram](../diagrams/learning-delivery.mmd)

## One pilot first

The second lesson is where a method shows its faults. Before starting it, the pilot must have:

- every gate PASS or an honest UNKNOWN with a reason, and one learner's notes;
- a written list of what was hard to make, and what you would not do again;
- the shared parts pulled out by hand: the state runner, the readout, the control row, the caption strip, the print of assumptions;
- a decision on what the set has in common, and what each lesson must do its own way.

If the pilot was slow because the question was vague, ten lessons will be ten vague questions. Sharpen the question rule before scaling.

## What is shared, and what is not

| Shared, with one maintainer | Per lesson |
| --- | --- |
| Design tokens, type, colors, spacing, focus style | The question, claim and prediction |
| Control row, keyboard map, reset, reduced-motion rule | The model and its tests |
| Model interface: `sample(t, inputs, log)`, units, bounds | Inputs, outputs, expected cases |
| View interface: reads state, writes nothing back | Drawing and layout of the machine |
| Test harness, gate report format | Evidence folder with hashes |
| Page shell, navigation, thumbnails, sharing card | Sources, rights, learner notes |

Same furniture, different machine. If two lessons look interchangeable with the labels swapped, the machines are not doing the explaining.

## Building several at once

1. **One worker, one folder.** A worker edits only its lesson folder. Shared files have one owner, who merges proposed changes after the pilot's tests and the changed lesson's tests both pass.
2. **Give each worker a fact.** Every lesson proves one number that can be checked outside the machine: a ratio, a time, a distance. A worker without a number invents decoration.
3. **Same contract, same gates.** Each lesson ships its own [lesson contract](../../templates/interactive-lesson.schema.json). The maintainer rejects a lesson whose model tests arrived after its drawing.
4. **Review stills yourself.** A worker's "looks good" is not evidence. Read one still per state per lesson, at desktop and 390 px.
5. **Run under a monitor.** For long or delegated runs use the [strategy layer](../strategy/README.md): edit scopes, retry caps and a ledger.
6. **Stop early.** If two lessons in a row need the same fix, fix the shared layer before the third.

Without several workers, do the same in order. The isolation still helps: it keeps a late fix from reaching a finished lesson unnoticed.

## The gallery

| Piece | Rule |
| --- | --- |
| Thumbnail | A still from the running lesson at its best state, made by the same capture command. Never a generated picture of the idea |
| Card text | The question, and the number it proves. Not a category |
| Order | By what a learner needs first. Say it when a lesson assumes another |
| Lesson page | The machine stays put: arrow keys change lesson, Space or Enter presses the next step, external links open in a new tab |
| Offline | Each lesson works alone. The gallery adds navigation, nothing a lesson depends on |
| Accessibility | One keyboard map across the set, focus visible, names on controls, reduced motion everywhere |
| Publishing | Only with the owner's yes. Anatomy's community gallery is separate: its publish step sends the figure source, the prompt, the model name and, in Claude Code, the time and token counts read from the session log |

## A film from the same model

A film is the lesson sampled at frame times. It is not a screen recording and not a second animation. The full path is [workflow 35](../workflows/exhibit-film.md).

| Question | Answer |
| --- | --- |
| Who owns time? | The film timeline. Frame `i` shows `seek(i / fps)` |
| Closed form or replay? | Closed form is seekable at once. A model that integrates needs fixed steps and checkpoints, and a seek that replays from the nearest one. A replaying seek must give the same frame for the same time in any order |
| What about inputs? | The film's cursor presses are entries in the input log, at story times. They go through the same code as a person's press |
| Speed changes | A time map in the timeline: story time as a function of film time. The badge shows the factor, and the machine's clock still shows real time |
| Where does sound come from? | Event marks in the model's log (a tooth meeting a tooth, a valve opening), not from watching the picture |
| What proves it? | Seek order, repeat render, pause to play, stream checks, then a person watching it |

### Looking for jumps

Sample a continuous move every 0.1 s, count the pixels that change from one sample to the next, and look at any step far above its neighbors. The source article used about three times as the trigger. Its example: a lever that changed 900 to 1,400 pixels per step, and one step that changed 95,245, because the lever had turned into a black disc for a frame.

- It is a lead, not a verdict. List planned cuts and flashes first and leave them out.
- It finds sudden change. It does not find a slow drift, a wrong number or a bad idea.
- Measure inside one move with one camera. A pan makes everything change.
- [kit/loopgate](../../kit/loopgate/README.md) runs loop seam, seek, alpha edge and flicker checks on frames or video.

### What the article reported

One finished figure of 2,160 frames at 60 fps (36 seconds, 1500 × 1320, 4.5 MB), seeked frame by frame in headless Chrome and encoded with FFmpeg, with a generated score at -14 LUFS. These are the author's figures. The same method is **tested** here on a 600-frame film in [fixtures/seekable-scene](../../fixtures/seekable-scene/README.md), and for pages in [kit/framecap](../../kit/framecap/README.md).

## Delivery record

One JSON file per release of the set, next to the pages.

| Field | Meaning |
| --- | --- |
| `set_version`, `date` | This release |
| `shared_revision` | Commit or hash of the shared layer |
| `lessons[]` | Lesson ID, contract hash, model hash, page hash |
| `lessons[].gates` | Each gate's status, copied from its report |
| `lessons[].film` | Master hash, fps, frame count, model hash it was sampled from, or null |
| `lessons[].learner` | Who the tester was (role only), date, what they predicted, what they said, or null |
| `not_run[]` | Checks that did not run, with why |
| `published` | Where, by whose yes, or null |

Rules: the film's model hash equals the lesson's model hash, or the film is stale. A lesson with any required UNKNOWN is listed as a draft in the gallery. Personal details of testers never go in the record.

## What this does not prove

A set that looks consistent may still teach badly. Nothing here shows that a viewer learned more than from a diagram. If that matters to the project, test it with people, and report the comparison you made.

Back to [interactive learning](README.md).

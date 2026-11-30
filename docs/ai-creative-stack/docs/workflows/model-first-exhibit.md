# Workflow 34: Model-first exhibit

Build a machine the learner operates, where the numbers were tested before there was a picture and the picture is tested against the numbers. The worked example is two external gears: the learner changes the tooth counts and predicts the output speed. It is small enough to check by hand and still breaks most lessons that skip the model.

![A question and an evidence ledger become a lesson contract with its cases fixed first. The model must match those cases before the exhibit is drawn, the drawing must agree with the model before a learner sees it, and only then is the exhibit packaged](../diagrams/model-first-exhibit.svg)

## Objectives

- One claim in one sentence, and one number a learner can change that shows it.
- A pure model module with units, bounds, assumptions and omissions, passing at least three cases worked without it, one of them an input changed while running.
- Every view of every output (readout, needle, part, caption) reads the same sampled state, and a test proves it at every state.
- Manual first, automatic optional, reset always, every control by keyboard, reduced motion honored.
- One learner who fits the brief predicts, uses it and explains it back. What they said is recorded.

## Prerequisites

- **A question with a moving part and a number.** If it has no number, use [workflow 7](interactive-learning.md) or a diagram.
- **A source for each fact**, or a plain note that a relation is a simplification. No source, no claim.
- **A lesson contract** from the [template](../../templates/interactive-lesson.json), valid against its [schema](../../templates/interactive-lesson.schema.json).
- **Node 22 or later and Chrome** for the tests and the stills. Anatomy needs Node 20.10 for its kit; the `skills` CLI that installs it asks for 22.20 or later.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Lesson shell, model check, view check | [kit/lessonkit](../../kit/lessonkit/README.md) | Checked against one tested model, no dependencies. The default |
| A crafted machine drawing | [Anatomy](../repositories/anatomy.md) | Documented. Isometric parts, audited geometry, its own readout wiring. Give it your model and your numbers |
| A moving viewpoint or real depth | [Three.js](../repositories/three-js.md) on the [seekable scene](../../fixtures/seekable-scene/README.md) pattern | Tested. The scene reads the model; it does not become it |
| Complex solid parts | Blender, then [workflow 21](measured-blender-part.md) | Measured geometry, exported once |
| Causal sketch | [tldraw](../repositories/tldraw.md) or [Excalidraw](../repositories/excalidraw.md) | One of them, for planning only |
| Author-side tuning | [kit/tunepanel](../../kit/tunepanel/README.md) or [Tweakpane](../repositories/tweakpane.md) | Bound to the model's inputs, frozen before review |
| An exhibit inside a game world | The project's engine, through [workflow 36](tested-gameplay-feature.md) | The same expected cases become play cases |
| Design review | [Impeccable](../repositories/impeccable.md) or [Hallmark](../repositories/hallmark.md) | After the tests. Never a number |

## Rejected alternatives

- **Animate first, label later.** The labels end up describing the animation, and nobody can say which one is wrong.
- **A second model in the view.** A spring that eases the needle to a value the readout does not show is a second opinion about the truth.
- **`angle = speed × time` with a live slider.** Correct at rest, wrong the moment an input moves. Use an input log, reset on change, or lock the input.
- **The model as its own test.** Comparing output with recorded output proves the code did not change. It does not prove it was right.
- **A bigger, prettier machine.** Detail that does not belong to the mechanism hides the cause.
- **A physics engine for a ratio.** Integrators bring step error, a seed and a solver version to a question that needs one multiplication.

## Execution

1. **Question.** Write the question, the claim, the misconception and the number. Say what the learner will predict and which output answers it. If the claim needs an "and", split it.
2. **Evidence.** List each fact with its source and unit. List each simplification. For the gears: external, no slip, rigid; leaves out backlash, torque and tooth shape; drawn radius encodes tooth count and is not a dimension.
3. **Contract.** Fill the lesson contract. Work the expected cases on paper: 20 into 40 at 60 rpm gives -30 rpm; 17 into 53 at 53 rpm gives -17. Add the changed-while-running case and the refused inputs. Freeze it: commit it, or record its hash.
4. **Model.** Write `sample(t, inputs, log)`. Run the cases. Run them in shuffled order, twice. Check `-0` never reaches a readout. Nothing is drawn until this passes.
5. **States and controls.** Write the state list and the key for every control before layout. The learner presses; the machine answers; the reset is one key.
6. **Choose the representation.** Smallest thing that makes the cause visible. SVG unless the viewpoint must move. Cut a window where the cause is, so cause and number share one view.
7. **Draw it.** Build the exhibit from the sampled state. Show assumptions and omissions on the page. Show real time on the machine and the speed-up on a badge when the two differ.
8. **Agreement test.** At every state and at ten random times, read each view back (text, angle, transform) and compare with the model within the contract's tolerance.
9. **Use it.** Keyboard only. Reduced motion. 390 px wide. Autoplay and stop. Change an input mid-run and watch for a jump. Press reset from every state.
10. **Look at it.** Capture one still per state, desktop and phone. A person reads them for hidden parts, clipped text, and a number that could not be true.
11. **Learner.** One person, no help. Prediction, what they did, what they said after, where they stuck. Change the lesson, not the notes.
12. **Package.** Contract with evidence hashes, model and tests, page, stills, sources, rights, and the list of checks that did not run.

In an engine, steps 7 to 10 become play cases: the same expected numbers, read from the running game at two frame rates, with the repeat and reset rows of the [runtime contract](../../templates/runtime-contract.schema.json). Editor scripts may build the exhibit. They must not run it.

## What to check by hand for the gears

| Case | Expected | What it catches |
| --- | --- | --- |
| 20 into 40 at 60 rpm, 1 s | -30 rpm, -180° | Wrong sign, inverted ratio |
| 24 into 24 | -60 rpm, -360° after one turn | A special case at ratio 1 |
| 17 into 53 at 53 rpm | -17 rpm, -102° after 1 s | A formula that only works for round ratios |
| 0 rpm, 5 s | 0, shown as 0 | Negative zero in the readout |
| Driven teeth 40 to 41 at 10 s | -1800° unchanged at that instant | Recomputing the past: a jump of 43.9° |
| 9 teeth, 20.5 teeth, not a number | Refused, and the page says so | Silent clamping |

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Author | Model | Lesson contract, frozen | Cases derived without the model; every case names every input |
| Model | Views | `sample(t, inputs, log)`, versioned | Pure, bounded, same answer in any order |
| Views | Agreement test | Page with readable values | Every `shown_as` view is read back |
| Page | Reviewer | Stills per state, two widths | Labels clear, window shows the cause |
| Page | Learner | Link or local file | Keyboard, reduced motion, reset work |
| Lesson | [Workflow 35](exhibit-film.md) | Model hash, states with settled times | Passed all gates first |
| Lesson | [Collections](../interactive-learning/collections.md) | Contract, evidence, stills | Shared layer unchanged |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Learning** (caption true at every state, prediction answerable from what was shown), **Accessibility**, **Visual design**, **Interactive 3D** if it is a scene, **Time contract** when it will also be filmed, and **Delivery**. Independent cases, agreement at every state, invalid inputs refused and keyboard reach are Floor. A learner test is Finish for a sketch and Reflex for anything published. Anatomy's own audit and line checks apply to Anatomy figures in addition, not instead. See the [gate table](../interactive-learning/README.md#gates) for what to do when one fails.

## Deliverables

Lesson contract with evidence hashes; model module and its test log; the exhibit page; agreement report per state; stills at two widths; learner notes by role, not by name; sources and rights; and an execution report with each gate as PASS, FAIL, UNKNOWN or N/A and the checks that did not run.

[Editable diagram](../diagrams/model-first-exhibit.mmd)

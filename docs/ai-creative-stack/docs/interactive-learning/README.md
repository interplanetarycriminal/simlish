# Interactive learning: the mechanism is the explanation

How to build a lesson people operate, where every number, needle and caption comes from one tested model. [Workflow 7](../workflows/interactive-learning.md) owns the 3D scene and its film, and the [time contract](../contracts/time-contract.md) owns the clock. This area adds the layer under both: the model, its independent tests, and the proof that the picture obeys it. The working paths are [workflow 34, model-first exhibit](../workflows/model-first-exhibit.md), and [workflow 35, exhibit to film](../workflows/exhibit-film.md). Collections of lessons are in [collections.md](collections.md).

![An evidence ledger and a question feed a domain model and cases worked by hand. The model is sampled into one state that drives the picture, the numbers and the controls. All of them and the independent cases meet at one gate, which returns to the model on failure](../diagrams/model-first-learning.svg)

[Editable diagram](../diagrams/model-first-learning.mmd)

## Where this comes from

Source O in [SOURCES.md](../../SOURCES.md) is an article by a maker of browser-based machines, built with [Anatomy](../repositories/anatomy.md). Its method: choose a question with a moving part and a number, write one small pure model, cut a window where cause and effect show together, let the learner press the steps, check stills and frame differences, then film the same page by seeking it. The contracts, schema and gates below are this catalogue's own. The article's build times and view counts are its author's.

## Pick the right lesson

| The idea | Build | Why |
| --- | --- | --- |
| A mechanism with a number a learner can change | A model-first exhibit (this area) | Changing the number and watching the machine is the lesson |
| A shape to walk around or take apart | Workflow 7's scene | The learning is spatial, and the model is geometry |
| A process told in a fixed order | A film or a strip of stills | Controls would add nothing |
| A distribution, a trend, many data points | A chart | Anatomy's README says it is not a chart library |
| A law of physics with feedback you must integrate | An exhibit with a stepped model and checkpoints | Be honest about the solver, step and error |
| Nothing has a number, or you cannot say the claim in one sentence | Not yet | Keep asking. A vague claim makes a busy picture |

## Contracts

### Model

One module, no drawing code, no clock, no global state. It takes inputs and time and returns every quantity any view shows.

- **Units and bounds on everything.** Each input has a type, unit, minimum, maximum and default. Out of range means rejected, or clamped with a visible message. Never a quiet invented result.
- **Two kinds of truth kept apart.** Facts have a source. Simplifications are listed as assumptions and omissions, and the learner can read them.
- **Independent cases.** Expected values are worked by hand, taken from a published value, measured, or produced by a second implementation. Running the model and pasting its answer is not a test. Include a case with ugly numbers: 17 teeth into 53 catches a formula that only works for halves.
- **Inputs are events.** The source package's gear example computes `angle = speed × time` with the current tooth count. Change 40 teeth to 41 at ten seconds and the wheel jumps 43.9 degrees, because the whole past is recomputed with the new ratio. Pure is not enough. State is a function of time **and the log of input changes**, rule 5 of the time contract. The alternatives are to reset on change or lock the input while running. The contract makes you choose one.

### Renderer

- It reads the sampled state and draws it. It holds no physics, no second spring that decides where a needle points, and no rounding the readout does not share.
- Cosmetic easing is allowed on things that carry no number: a lamp fading, a hint sliding in.
- Every output lists its views (`shown_as`). A test reads each view back and compares it with the model: the needle's angle, the text in the readout, the part's transform.
- The visible scale is declared. If a wheel's drawn radius encodes tooth count, say so and do not let it pass for a dimension.

### Interaction

- Named states with allowed transitions. Manual first, automatic as an option, reset always available.
- A prediction before the reveal, answered by one named output.
- Simulation time and presentation time are different. If a 27-second event plays in six seconds, show both: the speed on a badge, the real time on the machine.
- Everything reachable by keyboard with a visible focus. Reduced motion shows settled states and the same numbers.
- `seek(t)` draws the same state whatever was drawn before. A seek that replays the tour from zero works, but it is a stepped clock: test that it gives the same frame twice and in any order.

## The lesson contract

[interactive-lesson.schema.json](../../templates/interactive-lesson.schema.json), with a filled gear example in [interactive-lesson.json](../../templates/interactive-lesson.json).

| Field | What goes in it |
| --- | --- |
| `question`, `claim`, `learning_objective` | One question, one sentence it proves, one thing the learner can do afterwards |
| `audience` | Learner, prior knowledge, device, misconception |
| `model` | Kind, clock, module and revision, equations with their source, what happens when an input changes |
| `inputs`, `outputs` | Name, unit, type, range; every view of every output |
| `assumptions`, `omissions` | What is simplified, what is left out |
| `interaction` | States and transitions, controls with pointer and keyboard, reduced motion |
| `prediction` | The prompt, the state it precedes, the output that answers it |
| `expected_cases`, `invalid_cases` | Inputs, time, optional input log, expected values, tolerance, and how each was derived without the model |
| `sources`, `rights` | Citation per claim, kind of source, rights to the art |
| `verification` | Model, determinism, interaction, visual, learner, film: PASS, FAIL, UNKNOWN or N/A, with hashed evidence for a PASS or a FAIL |

The schema rejects a pass without evidence, a lesson with no outputs, no reset control, no invalid case or fewer than three expected cases, and a model that is its own oracle. Check these in code: every case names every input, expected names are outputs, defaults lie in range, transitions and the prediction point at real states, equation sources exist, and an event-log lesson has a case that uses the log. [kit/lessonkit](../../kit/lessonkit/README.md) builds lessons that are checked against one tested model. It reads its own smaller lesson file; this contract is the plan and the record around it.

## Choose the tools

| Need | Pick | Boundary |
| --- | --- | --- |
| A crafted machine drawing | [Anatomy](../repositories/anatomy.md) | Its audit proves geometry (nothing passes through anything), not physics. Put your tested model in its build and make the readouts read it. It sizes work as Figure, Hero or Epic; start with a Figure |
| A modest, readable mechanism | Plain SVG and one module, as in [kit/lessonkit](../../kit/lessonkit/README.md) | Enough for most lessons, and the easiest to test |
| Real 3D, a moving viewpoint | [Three.js](../repositories/three-js.md), or [React Three Fiber](../repositories/react-three-fiber.md) in a React app | Same model. Build on the [seekable scene](../../fixtures/seekable-scene/README.md) |
| Complex parts | Blender, then GLB checked as in [workflow 21](../workflows/measured-blender-part.md) | Geometry only. The model stays in the lesson |
| Sketching the causal flow | [tldraw](../repositories/tldraw.md) or [Excalidraw](../repositories/excalidraw.md), one of them | A planning board. Never the model's state |
| Parameter controls | Native controls; [Tweakpane](../repositories/tweakpane.md) for authors | Binds to the model's inputs. Not a second store |
| A world people walk in | One game engine | The exhibit's rules become a [runtime contract](../runtime-verification/README.md), with the same expected cases |
| Film | [workflow 35](../workflows/exhibit-film.md) | One compositor, the same sampled state |
| Review | [Impeccable](../repositories/impeccable.md) or [Hallmark](../repositories/hallmark.md) after the tests pass | May change type, spacing and color. Never a number |

Anatomy's motion guide steps from `requestAnimationFrame` with a clamped `dt` and eases toward targets. That is a wall clock. Its figures are for pressing, and its slow-motion check does not slow `setTimeout`. A figure that must also be filmed needs a `seek` you add and test.

## Gates

| Gate | Evidence | When it fails |
| --- | --- | --- |
| Domain | Independent cases within tolerance, units, bounds, citations, invalid inputs refused | Fix the model before any drawing |
| Determinism | Repeat samples, random seek order, reset, the input-log case | Remove hidden state, or add checkpoints |
| Agreement | Each view read back and compared with the model at every state | Fix the view. Never the model to suit it |
| Interaction | Manual, automatic, pause, reset, keyboard only, reduced motion | Fix the transition or the control |
| Visual | Stills at every state, desktop and 390 px, labels clear of the subject, read by a person | Fix obstruction, hierarchy, clipping |
| Continuity | Frame differences inside continuous moves; expected cuts excluded | A lead to look at, not an automatic failure |
| Learner | One person who fits the brief: prediction, use, explanation afterwards | Change the lesson. Report what they said |
| Delivery | The page opened offline and on a phone, links, rights, hashes | Fix the export, record the limit |

A picture that matches is not correct, and a test that passes is not clear. Both kinds of evidence are required. Do not claim the lesson improved understanding unless someone measured it.

## What is proven here, and what is proposed

| Part | Status |
| --- | --- |
| The lesson schema and gear example validate, and 17 planted defects are rejected | Checked with jsonschema when these pages were written |
| One scene, live and filmed, with seek, repeat and pause-to-play checks | **Tested** in [fixtures/seekable-scene](../../fixtures/seekable-scene/README.md) |
| [kit/lessonkit](../../kit/lessonkit/README.md) | Built in this catalogue. Its page carries its results |
| Anatomy | **Documented**. Read at its pinned commit, not run |
| The contracts, gates and tool choices | **Proposed** |

Related: [teaching moves in workflow 7](../workflows/interactive-learning.md#teaching-moves), [runtime verification](../runtime-verification/README.md) for exhibits inside a game, and the **Learning** row of the [quality gates](../../QUALITY_GATES.md).

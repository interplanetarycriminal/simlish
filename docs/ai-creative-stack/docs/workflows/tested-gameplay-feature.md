# Workflow 36: Tested gameplay feature

Add one feature to a game and finish with proof that it plays. The acceptance cases and the deliberately wrong versions are written before the implementation, and every result is bound to the build it came from. The worked example is a door that stays open while someone stands on its plate. It works in any engine; Unreal specifics are marked. The catalogue's executed example, [fixtures/runtime-door](../../fixtures/runtime-door/README.md), is a different door with its own spec, built twice under one contract.

![A feature spec and recorded tools lead to cases and wrong variants, frozen before implementation. The editor and game targets must build, assets must survive reopening, the cases must pass at two frame rates and the wrong variants must fail by name before the package is smoke tested and the evidence is kept](../diagrams/tested-gameplay-feature.svg)

## Objectives

- The feature does what the player was promised, twice, after reset, with someone interrupting it, and at two frame rates.
- Three separate gates pass on one build: it compiles for editor and game, its assets survive reopening in a new process, and its cases pass in play.
- Every wrong variant fails at its own named check, so the tests are known to be able to fail.
- Rules live where this project can test them. Presentation reads them and computes nothing.
- The report names what did not run.

## Prerequisites

- **A running project** at a recorded revision, on a copy. Not a rewrite, and not a version upgrade for tooling's sake.
- **A runtime contract** from the [template](../../templates/unreal-runtime-contract.example.json), valid against its [schema](../../templates/runtime-contract.schema.json).
- **A way to run the game headless** and a way to read state back. If you can create a thing and not read it, ask for another tool or a bounded manual step. Never patch a binary asset blind.
- **The tool snapshot.** Version, plugins, toolsets, flags and test names, saved and hashed. See [tool discovery](../runtime-verification/README.md#discover-the-tools-then-edit).
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Where the rules live | [The routing table](../runtime-verification/README.md#choose-where-the-rule-lives) | Native code for interacting rules; the existing graph for local edits; presentation binds to either |
| Engine | The project's: [Unreal](../repositories/unreal-engine.md), [Godot](../repositories/godot.md), [Bevy](../repositories/bevy.md), [Phaser](../repositories/phaser.md), [Babylon.js](../repositories/babylonjs.md) | One per project. The cases do not change with it |
| Evidence binding | [kit/runtimegate](../../kit/runtimegate/README.md) | Build, asset and runtime results tied to hashed evidence |
| A comparison of two routes | The [fixtures/runtime-door](../../fixtures/runtime-door/README.md) pattern | One spec, two implementations, one contract |
| Test ideas | [CraftBench-UE](../repositories/craftbench-ue.md)'s task structure | Control pair, repeat, speed cap, two rates, variants. Documented, not run here |
| Unreal, in editor | Functional tests in a test map; `AutomationTestToolset` in 5.8 | [Version notes](../runtime-verification/unreal.md) |
| Iteration | Live Coding or hot reload | Never as build evidence |

## Rejected alternatives

- **"It compiles and the asset is there."** In the source study, 42.2% of the on-time Blueprint submissions that passed asset checks on the matched tasks under one tool set, and 50.0% under the other, still failed in play (author-reported).
- **Tests written after the code, by the code's author, in the same turn.** They describe what it does.
- **Asserting on the implementation's variables or class names.** A correct subclass fails and a broken one can set the flag. Measure the visible thing.
- **One frame rate.** Per-frame increments pass at 60 and break at 20.
- **Migrating a working graph to code because a benchmark favored code.** The benchmark compared new implementations of matched tasks, not rewrites of yours.
- **Screenshots or a language model as the verdict.** Good for a person's review, wrong as a gate.
- **Comparing C++ and Blueprint for its own sake.** Only if the project can keep both and the answer changes a decision.

## Execution

1. **Say what the player sees.** "While a body stands on the plate, its own door is open. Otherwise it is shut. It swings; it never jumps." List what is out of scope.
2. **State table.** shut, opening, open, closing, and the interrupted rows: leaving during opening, stepping on during closing, a second body. If a row feels unclear, the feature is unclear.
3. **Cases.** Use the fields of the contract. Measure the largest visible panel by its starting pose, at named game times, with tolerances.
   - positive: open within two seconds, stays open while occupied;
   - reset: shut within two seconds of the last body leaving;
   - repeat: the second cycle matches the first;
   - negative: one of two bodies leaves, and the door stays open;
   - control: the untouched identical pair never moves;
   - limit: the panel never exceeds a set speed, so it swings rather than snaps.
4. **Wrong variants.** The unchanged project, a timer door, a one-shot, one that shuts when any body leaves, one that moves every door, one that teleports. Name the check each must fail at. Freeze cases and variants together: commit, or hash, and record who wrote them.
5. **Record the machine.** Engine version and build, plugins, compiler, project revision, tool snapshot.
6. **Rules first.** Occupancy as a set of bodies, target angle from occupancy, angle stepped by a capped rate and time. Put it where it can be unit tested without a map. Run those tests.
7. **Presentation.** Panel transform, lamp, sound and widget read the rule's value and events. One writer for the angle.
8. **Build gate.** A clean tree, both targets. Keep the command, the log, the exit code and the hash of what was built. Unreal: the Editor **and** the Game target, editor closed, parallel actions capped.
9. **Asset gate.** Save, close, open in a new process. Read back placed actors, references, tags, collision, required values. Nothing dirty, nothing unresolved.
10. **Runtime gate.** Run the cases headless at 60, then at 20. Keep the per-check report with measured values. Compare the number of tests that ran with the number expected. Read the report file, not the exit code.
11. **Discriminate.** Swap in each wrong variant, rerun, and compare the failing check with the named one. A variant that passes means the case is weak: fix the case, and say so.
12. **Repair.** The smallest change that explains the failing measured value, then rerun from the build gate. Stop at the retry cap and report.
13. **Play it.** Two minutes with hands on it. Walk on and off, stand at the edge, two bodies, the other door. Write down what felt wrong even though it passed.
14. **Package.** Build and run the package. Smoke test the same cases, in the packaged build where the engine allows, by hand where it does not, and say which.

## The two routes, same cases

| | Native rules, graph presentation | Graph only |
| --- | --- | --- |
| Rules | Class with a pure step function and unit tests | Functions in the graph, tested in play |
| Use when | The project has a compiled module | The project is Blueprint-only and the tools can create, read and compile graphs |
| Record | Source diff, test log | Node types, pins and links before and after, compile result, stable asset references |
| Extra risk | Slow iteration; hot-patch drift | Unresolved member references, defaults left at zero, graph diff hard to read |
| Acceptance | The contract's cases | The **same** cases. Not an easier, asset-only set |

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Designer | Implementer | Contract with state table and cases | Frozen; interrupted states present |
| Implementer | Build gate | Clean revision | Clean checkout, command and hash recorded |
| Build gate | Asset and runtime gates | Build hash | Later evidence names the same hash |
| Test runner | kit/runtimegate | Per-check results with measured values, report file | Count, order independence, both rates |
| Variant runner | Reviewer | Variant, failing check, measured value | Fails by name, not by accident |
| Package | Release | Packaged build, log, smoke result | Same revision, same cases or a stated subset |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Gameplay** (a playable build from the documented command, fixed step separate from rendering), **Engineering**, **Game content** when levels and art are involved, and **Delivery**. Build, asset and runtime gates PASS on one build hash, and every wrong variant failing at its named check, are Floor. Two frame rates and an untouched control are Reflex: leave one out only with a reason. Feel, tuned by a person, is Finish. A required UNKNOWN is never a pass.

## Deliverables

Contract with evidence; source diff or graph summary; test map and tests; build logs for both targets; asset read-back; runtime reports at both rates; variant report; play notes; packaged build and smoke result; known defects; and the list of checks that did not run.

[Editable diagram](../diagrams/tested-gameplay-feature.mmd)

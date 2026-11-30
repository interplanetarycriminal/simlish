# Runtime verification

How to finish a game feature with proof that it plays, not only that it compiled and saved. It extends [measured geometry](../verifiable-blender/README.md) and the [time contract](../contracts/time-contract.md) into engines. The working paths are [workflow 36, tested gameplay feature](../workflows/tested-gameplay-feature.md), and [workflow 37, Unreal content delivery](../workflows/unreal-content-delivery.md).

![Spec, cases and tool discovery come before implementation. Build, asset and runtime gates each ask a different question of one hashed build, every failure goes through one bounded repair, and only a passing runtime gate reaches the package and the evidence](../diagrams/runtime-gates.svg)

[Editable diagram](../diagrams/runtime-gates.mmd)

## Where this comes from

Source P in [SOURCES.md](../../SOURCES.md): an article on agents in Unreal, and [CraftBench-UE](../repositories/craftbench-ue.md), the benchmark behind it. The finding that matters: on ten gameplay features built both ways, 42.2% of on-time Blueprint submissions that passed every asset check under one tool set, and 50.0% under another, still failed when the game ran. The figures are the authors' own and are read from the paper, not reproduced here. [benchmarks.md](benchmarks.md) lists what was confirmed and what the numbers do not mean.

The rule they support is engine independent. **An asset that exists, opens and looks right is not a feature.** In the same study, agents read their asset back in 149 to 165 of 175 Blueprint runs, and asked to start the game in 38 to 44.

## Choose where the rule lives

Pick the surface that this project, with the tools installed on this machine, can inspect, change, diff and test. Text is not automatically right and binary is not automatically wrong.

![A spec and the discovered tools lead to one question, what the rule needs. Native code, visual graphs and generated content are three answers, and all of them meet the same acceptance contract in play](../diagrams/representation-routing.svg)

[Editable diagram](../diagrams/representation-routing.mmd)

| The feature is mostly | Pick | Why | What proves it |
| --- | --- | --- | --- |
| Rules that interact: state, time, resources, reset | Native code (C++, GDScript, Rust, TypeScript), exposing properties and events | Diffable, and testable without a scene. In the study, code beat graphs by 30.0 and 42.9 points on exactly this kind of task | Unit tests on the rules plus play tests on the placed actor |
| A local change to an existing graph | The graph | In the study the five basic graph and repair tasks passed 34 of 35 runs under both tool sets. Rewriting it in code adds risk and gains nothing | Graph diff, compile, the same play cases |
| Presentation: lamps, sounds, widgets, curves | The graph or the engine's own asset, bound to the coded state | Designers will open and edit it | It shows the coded value. It computes nothing |
| Settings on many assets | Editor script, then the assets | Repeatable and reviewable | Read every asset back in a new process |
| Placement that repeats by rule | A procedural graph (PCG) or a seeded script | One seed and a few rules replace thousands of hand edits | Counts, bounds, exclusions and a rerun from the same seed |
| One prop in one place | By hand, in the editor | A rule for one thing is overhead | Asset check, play check |

Three rules on top of the table.

- **Project first.** An existing Blueprint project stays Blueprint if the agent has typed graph operations and can run the game. Do not move a project to C++, or to a newer engine, because of a benchmark.
- **One owner per value.** If code owns the door angle, no graph, timeline or sequence writes it too.
- **Editor automation is not gameplay.** Unreal's Editor Python does not run in Play In Editor, standalone or cooked builds. A feature that depends on it does not ship.

## The contract

One JSON file per feature, written before the implementation: [runtime-contract.schema.json](../../templates/runtime-contract.schema.json), with a door as the [example](../../templates/unreal-runtime-contract.example.json). The example is marked as a template and carries no results.

| Field | What goes in it |
| --- | --- |
| `feature` | What the player sees, in one plain sentence, and what is out of scope |
| `engine` | Full version read from the install, distribution, platform, target package, compiler, project revision, plugins with their experimental flag, and the tool schema snapshot |
| `representation` | Where rules and presentation live, the reason in this project, what is editor only and what ships |
| `timing` | At least two fixed rates (60 and 20), seed, time limit |
| `state_table` | Every state, event, next state and effect. Interrupted transitions are rows, not footnotes |
| `cases` | Named checks with a measured quantity, a game time, an operator, an expected value and a tolerance. At least one positive, negative, reset and repeat case |
| `wrong_variants` | Wrong versions that must fail, each at a named check. The unchanged project is always one |
| `expectations` | Who wrote them, the revision they were frozen at, and what the implementer can see |
| `gates` | Build, asset, runtime and package, each PASS, FAIL, UNKNOWN or N/A, every PASS with evidence |
| `rights`, `limits`, `known_defects`, `unrun_checks` | License review, data leaving the machine, retry and cost caps, and what was not checked |

The schema rejects a template that claims a pass, a pass without hashed evidence, a required gate waved through as N/A, a single frame rate and a missing reset case. It cannot express these, so check them in code: every `must_fail_at` names a real check, every `next` is a state, check IDs are unique, observed values lie inside tolerance, and every evidence file still has the hash it claims. [kit/runtimegate](../../kit/runtimegate/README.md) is the catalogue's gate for evidence binding. It reads its own executable contract; this file is the plan and the record that names it.

## Discover the tools, then edit

1. **Record the runtime.** Version, build ID, plugins and compiler, read from the install, not from memory.
2. **List what can be called.** Toolsets, schemas, command-line flags, test names. Save the list, hash it, and put the hash in the contract. A tool that is not in the snapshot does not exist for this job.
3. **Check both directions.** Know how to write and how to read back. A tool set that can create a graph and cannot describe it cannot be verified.
4. **Work on a copy.** One editor, one writer. Serialize dependent calls and wait for each result.
5. **Keep it local.** No tunnels, no public port, approvals on. Check what a tool sends to a model or an embedding service first.

Version notes for Unreal, with what each release exposes, are in [unreal.md](unreal.md).

## Three gates and a package

| Gate | Question | Evidence | Traps it must catch |
| --- | --- | --- | --- |
| **Build** | Does a clean tree compile for the editor and for the game? | Exact command, exit code, log, build hash | Editor-only code that breaks the game target. A hot-patched editor that hides a clean-build error |
| **Asset** | After closing and reopening in a new process, is everything there and connected? | Read-back of references, classes, transforms, links, collision, rig, required values | Dirty but unsaved packages, unresolved references, a default left at zero |
| **Runtime** | Does the placed thing do what the cases say, at two frame rates, twice, and after reset? | Per-check results with measured values and game times | Works once, works only at 60 Hz, works by teleporting, moves the neighbor too |
| **Package** | Does the shipped build do it? | Package log, a run of the packaged build, smoke-test result | Missing cooked content, development-only settings, editor script in the path |

The gates are separate because each can pass while the next fails. Measured geometry is input to the asset gate, not a replacement for the engine's own checks. Screenshots are for people. They never decide a gate.

### What makes a runtime case strong

These come from CraftBench-UE's own pressure-plate door task (documented, not run here) and transfer to any engine.

- **Sample state, do not trust events.** Measure the largest visible part of the door, not the variable named `bOpen`.
- **Find things by tag or placed name.** A test that looks for a class fails a correct subclass and passes a decoy.
- **Add a control.** A second, identical pair that nobody touches must not move. It catches level-wide effects.
- **Repeat.** The second activation must match the first.
- **Cap the speed.** A limit on degrees per second catches a snap that a final-angle check accepts.
- **Run at two rates.** The same test at 60 and 20 frames per second finds per-frame increments.
- **Prove the test can fail.** The reference passes, the unchanged project fails, and each wrong variant fails at its own named check. A failure for the wrong reason does not count.

## Completion rules

- A feature is done when every required gate is PASS on the same build hash. A missing check is UNKNOWN, and UNKNOWN is not a pass.
- Exit code 0 is necessary, never sufficient. Count the tests that ran and compare with the count you expected.
- Separate expected results from observed telemetry: different files, and the expectations are frozen first.
- A harness fault is not a feature failure. An editor that would not start, a build killed by memory or a test that never began is UNKNOWN with a reason.
- Rebuild, and the old evidence is stale. Rerun or mark UNKNOWN.
- Report the checks that did not run, with why. Never fill a gap with invented telemetry.
- Cap repairs in the contract. After the cap, report the failing check and the measured value, and stop.

## What is proven here, and what is proposed

| Part | Status |
| --- | --- |
| The contract schema and example validate, and 16 planted defects are rejected | Checked with jsonschema when these pages were written |
| [kit/runtimegate](../../kit/runtimegate/README.md), [fixtures/runtime-door](../../fixtures/runtime-door/README.md) | Built in this catalogue. Their own pages carry their results |
| Headless physics and input checks in other engines | **Tested** for Phaser, Matter.js and Rapier in [fixtures/game-dev](../../fixtures/game-dev/README.md) |
| CraftBench-UE's harness, tasks and figures | **Documented**. Read at the pinned commit and in the paper, not run |
| Representation routing, the gate table and the completion rules | **Proposed**. Catalogue guidance drawn from the above |

The source package's own gate demo checks a spec against observed values and rejects stale builds, but it accepts any text as an evidence reference, as its README says. Treat it as an illustration of the report shape. Use kit/runtimegate where evidence has to be bound to a build.

## What this does not prove

Passing cases show the tested behavior, on one machine, at the tested rates. They do not show that the feature is fun, readable or fair, that it survives a full game around it, or that it holds on another platform. Play it. Record who played, what they tried, and what broke.

Related: [game development](../game-development/README.md), [engines and physics](../game-development/engines-and-physics.md), the [Unreal Engine guide](../repositories/unreal-engine.md), [interactive learning](../interactive-learning/README.md) and the [quality gates](../../QUALITY_GATES.md).

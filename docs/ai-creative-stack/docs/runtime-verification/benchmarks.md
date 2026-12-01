# What CraftBench-UE measures, and what it does not

[CraftBench-UE](../repositories/craftbench-ue.md) grades a coding agent's submission to one bounded feature in a real Unreal 5.8 project. Nothing here was run in this catalogue. The repository was read at commit `419d14c384c8` and the paper ([arXiv 2609.23142](https://arxiv.org/abs/2609.23142), v1, 19 September 2026) in its abstract and HTML form on 2026-11-30.

Use it for two things: as the source of the numbers people quote, and as a pattern for writing tests that an agent cannot talk its way past. Read with [runtime verification](README.md).

## The numbers, checked

| Claim | Status | Where |
| --- | --- | --- |
| 70 tasks, seven models, two editor tool sets | Confirmed in the paper | 33 C++, 25 Blueprint, 12 editor scripting. The pinned tree has the same 33, 25 and 12, plus 47 tasks outside the study: 117 `task.md` files |
| Ten matched gameplay pairs | Confirmed in both | Ten names appear as both `-cpp` and `-bp`: burn area, double jump, glide, heal over time, health operations, poison, mud wade, screen tint, race clock, gate and door |
| 46 of 70 in C++, 25 of 70 in Blueprint, Unreal MCP | Confirmed in the paper. Author-reported | Tables 3, 8 and 9 |
| 30.0 and 42.9 points | Confirmed in the abstract and Table 9 | 65.7% against 35.7%; 71.4% against 28.6% (50 and 20 of 70) |
| 42.2% and 50.0% pass asset checks and fail in play | Confirmed in the abstract and Table 14 | 19 of 45, and 20 of 40, among on-time Blueprint submissions on the ten pairs |
| Asset read-back in 149 to 165 of 175 runs, game start in 38 to 44 | Confirmed, Table 4 | Counts of requests, including failed ones, under a prompt that asked for at most one play test |
| "Opus 5.5 writes Blueprints thirty points worse" (article title) | **Not supported** | No Opus model is in the study. The Claude model is Sonnet 5: 8 of 10 in C++ and 5 of 10 in Blueprint with Unreal MCP; 8 and 3 with the other. Thirty points is the seven-model total |
| Recomputing any of it from the repository | **Not possible** | "No run results of any kind ship in this repository". The paper's release section lists retained submissions and analysis code; the pinned commit has none |

## How a submission is graded

| Step | What happens | Why it is worth copying |
| --- | --- | --- |
| Mask | The agent sees the prompt, the scaffold and a writable area. Test bodies are stubs, references are outside the project | Expectations are independent of the work |
| Replay | Only permitted changes are applied to a fresh project built from git HEAD | An edit to a test on disk never reaches the grade |
| L1 build | UnrealBuildTool for the Editor **and** the Game target, both must exit 0 | Catches editor-only code before packaging |
| L2 play | `AFunctionalTest` in headless play at a fixed step, sampling at scheduled times, actors found by tag | Behavior, not existence |
| L2I asset | Read-only editor Python opens the saved asset and prints one JSON block of checks. No block means an error, not a pass or a fail | A missing verdict never certifies |
| Discriminate | The reference passes, the empty submission fails, every wrong variant fails at its own named assertion | The test is tested |

Verdicts split three ways, and the split is the useful part. PASS and FAIL are graded. `FAIL_NO_EDITS`, `NO_DELIVERABLE` and `SANDBOX-REJECT` are the agent's own doing and stay in the denominator. Harness faults (`HARNESS-ERROR`, `EDITOR-NOT-READY` and others) are excluded, so a broken machine is never booked as a failed feature. A language model may annotate a report. It cannot change a verdict.

## What it does not measure

- **Quality.** No visual appeal, no feel, no full-game integration. Creative tasks were excluded on purpose.
- **Repeat variance.** One attempt per task, model and tool set. A difference of a few runs may be noise.
- **Free testing.** The prompt allowed at most one play test. Agents that may test as often as they like are a different experiment.
- **Time.** The score has a 40-minute limit. After it, seven more Blueprint runs under one tool set and ten under the other went on to pass. The late C++ count is not given, so do not compute a gap without the limit.
- **The tool layer alone.** The two tool sets differ in file permissions too, and the second is made by the authors' own organization. Part of the C++ advantage exists without any editor tools: 45 of 70 from files and shell only.
- **Other engines, versions, systems and agents.** Unreal 5.8 on Windows through Claude Code only.
- **Cause.** The study does not say why graphs fail more often. Serialization, tool coverage and harder checking are explanations people offer, not results.

## What the numbers support in practice

1. For interacting rules (state, time, resource, reset), prefer testable native code when the project already has it. That is where the gap was measured.
2. For local graph edits and repairs, stay in the graph: 34 of 35 runs passed under both tool sets.
3. For asset settings, expect misses (72.9% and 80.0%) and read every value back.
4. Never accept an asset check as a feature check.
5. Make the agent play the game and read state back. Then still run the hidden cases: five runs under one tool set and ten under the other read state in play, passed the asset checks and failed the final test. Reading one value leaves the others untested.

## If you run it

| Need | Detail |
| --- | --- |
| Engine | Unreal 5.8 exactly. A 5.7 project cannot be graded |
| Machine | Windows is the validated platform. About 100 GB for the engine, 6 GB per graded run, 15 GB free or the preflight refuses |
| Cost | Grading references is token-free. Agent runs need a key and spend tokens |
| First command | `cb smoke`, then `cb batch-eval --references all`. If a known-good reference fails, your machine is wrong, not the reference |

Traps found while reading, all documented upstream unless marked.

- `CRAFTBENCH_L1_MAX_PARALLEL` is unset by default, and uncapped compiles have failed 15 of 15 correct references. Set it as a real environment variable.
- `.env` is read through a whitelist. A name outside it is ignored without a message.
- The default agent ceiling is 1,200 seconds. The paper scores at 40 minutes and stops at 60. A default run is not comparable with the paper (our reading).
- `cb tasks` is a browser that starts a paid run when you confirm a task.
- The web dashboard's launch route has no login. Keep it on loopback.
- `THIRD-PARTY.md` points to a scope note at the bottom of `LICENSE`. At this commit `LICENSE` is the plain MIT text (our reading). The boundary still stands: the MIT grant covers the harness, tasks and tests, and Epic's template code and content stay under the Unreal EULA.
- The catalog says no shipping task has been adversarially audited. A matrix proves the test rejects the wrong answers its author thought of.

## Writing your own small benchmark

Only compare two implementations when the answer changes a decision. If you do:

1. One contract, frozen first, for both. Same fixture, same cases, same two frame rates.
2. Grade both on a clean replay. Neither implementer sees the tests.
3. Include the wrong variants, and require each to fail by name in both.
4. Report counts and attempts, not percentages of ten. Record build time, retries and revisions.
5. Publish the failures. Keep the raw logs and their hashes.

[fixtures/runtime-door](../../fixtures/runtime-door/README.md) is the catalogue's version of this: one door spec, two independent implementations, one acceptance contract. Its page states what ran.

Other benchmarks the paper compares itself with, for context only and not reviewed here: GameDevBench (Godot scripts and scenes), GameEngineBench (C++ changes in open Unreal projects, with a language model in the grade), OpenGameEval (Roblox Studio) and GameXpert-Bench (browser games).

Back to [runtime verification](README.md).

# CraftBench-UE

Use for grading one agent submission to a bounded Unreal 5.8 gameplay feature with build, play and asset checks, or as the pattern for writing your own hidden acceptance tests.

> #151 · Game development · Source P (Unreal runtime article, V15) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/ramenvr/craftbench-ue)
- Verified 2026-11-30 against default branch `main` at [`419d14c384c8`](https://github.com/ramenvr/craftbench-ue/commit/419d14c384c80797f8103df70fd86888f1a16d35).
- GitHub reports archive state **false** and a repository push at `2026-09-22T02:23:26Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Research-derived from the V15 article (https://x.com/0xcodio/status/2114351428433011132), read as indexed excerpts; not confirmed as a link inside the article itself.

- [README.md](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/README.md)
- [THIRD-PARTY.md](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/THIRD-PARTY.md)
- [RUNNING.md](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/docs/RUNNING.md)
- [ANATOMY-OF-A-TASK.md](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/docs/ANATOMY-OF-A-TASK.md)
- [CATALOG.md](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/tasks/CATALOG.md)
- [l2_pie.py](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/tools/verify-single/layers/l2_pie.py)
- [l1_build.py](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/tools/verify-single/layers/l1_build.py)
- [SECURITY.md](https://github.com/ramenvr/craftbench-ue/blob/419d14c384c80797f8103df70fd86888f1a16d35/SECURITY.md)
- [2609.23142](https://arxiv.org/abs/2609.23142)
- [2609.23142](https://arxiv.org/html/2609.23142)

## Runtime, hardware and setup

- **Type** benchmark and evaluation harness. Primary language Python.
- **Platforms** Windows with UE 5.8 (validated), macOS (historical, before the 5.8 pin), Linux (unproven).
- **Runtime** Unreal Engine 5.8 only, Python 3.11 or later (3.12 recommended), git and tar on PATH, and an MSVC toolchain through UnrealBuildTool. The harness itself is Python standard library only. A one-time bootstrap script copies 881 Epic template files (about 260 MB) from your own engine install.
- **Execution** local.
- **Agent paths** Claude Code (claude-p, unreal-mcp and openrouter arms), Any OpenAI-compatible model through the bare arm. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Optional .env for keys, read through a whitelist (unknown names are silently ignored). Set CRAFTBENCH_L1_MAX_PARALLEL as a real environment variable before grading. CB_UE_ROOT, CB_ROOT and CB_PY are environment only.
- **Credentials and services** None to grade a submission or a reference solution. Agent runs need ANTHROPIC_API_KEY or OPENROUTER_API_KEY and spend tokens.

| Hardware | Documented value |
| --- | --- |
| GPU | none stated; grading runs with -nullrhi by default |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | About 100 GB engine, about 260 MB restored content, about 6 GB per graded run; the preflight fails under 15 GB free |
| CPU fallback | Grading is CPU work (compile plus headless play) |
| Training versus inference | Not documented |
| Notes | Windows commit charge binds, not RAM: the gate wants 10 GB free commit and a limit of installed RAM plus 25 GB. A 32 GB machine works with that and a build cap of 2; the docs measured 4 as the safe cap on a 66 GB machine, with 6 and 8 failing. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone -c core.longpaths=true https://github.com/ramenvr/craftbench-ue.git
# Windows: .\setup.cmd  (elsewhere ./setup.sh)
py -3.12 tools/scripts/bootstrap_substrate.py
cb smoke   # preflight, unit tests and one graded reference, no API key
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A task id, with its spec, hidden fixtures and writable area, A submission overlay: C++ source, .uasset files or editor-script results, Optional: an agent arm and model slug |
| Output | Verdict PASS or FAIL with the named failing assertion, result.json, per-layer logs and report.html, Discrimination results for a task's wrong variants |
| Primary | Runtime verification |
| Supporting | Specification |

Skip if your project is not on Unreal 5.8, or if you need a quality score: it grades bounded behavior, not looks, feel or full-game integration. Consider the existing project toolchain. Complementary tools include [unreal-engine](unreal-engine.md).

Grades Unreal 5.8 projects only. The pattern (clean replay, named assertions at scheduled times, actors found by tag, wrong variants that must fail) is engine independent and informs kit/runtimegate and fixtures/runtime-door.

- Not a project test framework: tasks, maps and fixtures are wired to its own two template projects.
- No run results ship, so the paper's completion rates cannot be recomputed from this repository.
- The Aura MCP arm is disclosed but refused at run time.

## Craft notes

- Its best idea is discrimination: a task ships only when the reference passes and each plausible wrong answer fails at a different named assertion. A failure for the wrong reason is not credited.
- The door task shows how to write acceptance: an untouched control pair must stay shut, the cycle must work twice, a speed cap catches snapping, and the same test runs at 60 and 20 frames per second.
- Harness faults look like agent failures. Uncapped parallel compiles have failed 15 of 15 correct references, and an editor left open with Live Coding blocks every UnrealBuildTool build.

## Examples

1. **Independent** Run cb batch-eval --references cpp to check that your machine grades known-good solutions as PASS before trusting any FAIL.
2. **Combined** Proposed handoff: copy the door task's structure (control pair, repeat, speed cap, two frame rates) into your own unreal-engine functional test and bind its report to the build with kit/runtimegate.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. No run is recorded.

## Security, privacy and licensing

- Grading compiles and runs submitted C++ with your user rights; the Windows Sandbox mode is marked experimental and needs Windows Pro.
- The optional web dashboard has an unauthenticated POST /api/launch that starts a real run and spends your API key; a non-loopback bind needs --allow-remote-launch.
- cb tasks looks like a browser but confirming a task starts a paid run.
- The fairness layer hides answers from discovery; SECURITY.md says it was never a permission boundary.
- Grading is local with no keys. Agent arms send the prompt and whatever the agent reads to the model provider.
- report.html loads Tailwind from a CDN when opened.

**Software license** MIT for the harness, tasks, references and tests. 87 Epic template source files in UE-projects/ThirdPerson stay under the Unreal Engine EULA..

**Commercial use** The MIT grant covers only CraftBench's own work, per THIRD-PARTY.md section 3. Template content restored by the bootstrap script is Epic's under the Unreal Engine EULA and may not be redistributed from your tree. THIRD-PARTY.md points to a scope note at the bottom of LICENSE, but LICENSE at this commit is the plain MIT text with no note.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | README.md: "No language model decides PASS or FAIL." |
| results | README.md: "No run results of any kind ship in this repository, for any arm." |
| tasks | tasks/CATALOG.md: 33 cpp, 25 bp, 12 python, 47 craftbench-public; the pinned tree holds 117 task.md files and ten -cpp/-bp name pairs. |
| audit | tasks/CATALOG.md: "No currently-shipping task has been adversarially audited." |
| exit_code | tools/verify-single/layers/l2_pie.py: "the UE editor process exits 0 even on test failure" |
| license | LICENSE: MIT, Copyright (c) 2026 ramenvr, no scope note. |
| paper | arXiv 2609.23142v1 (19 September 2026), abstract and HTML read 2026-11-30. |

# runtimegate

An acceptance gate for interactive work in any engine. It checks a contract against observed evidence in three separate gates (build, asset, runtime) and an optional packaged gate. Each check reports PASS, FAIL or UNKNOWN with a reason. It never launches an engine. It judges what an engine run left behind.

**Stands in for:** the V15 package's starter `examples/v15-runtime-gate`, whose README says it does not check that evidence exists or is authentic, and the reporting side of the V15 rules on runtime proof. It does **not** reproduce CraftBench-UE: there are no benchmark tasks, no agent harness and no scores. It is not an Unreal plugin. The [runtime-door fixture](../../fixtures/runtime-door/README.md) uses it on a three.js page and on Unreal Engine 5.7.3, in C++ and in Blueprint.

## What a bundle holds

| File | Written by | Holds |
| --- | --- | --- |
| `contract.json` | the author | Engines, units, scenarios with exact tick lengths and inputs, assertions with types, units and tolerances, log rules, limits |
| `expected.json` | an independent derivation | One expected value per assertion id, plus full expected series. Never in the same file as the observations |
| `lock.json` | `lock` | Hashes of both files and the time they were locked. It refuses to replace a lock without a reason |
| `build.json` | `stamp` | Hash of every source file and artifact, engine, toolchain, command, exit code. The build ID is a hash of all that |
| `challenge.json` | `challenge` | A random nonce per authorized run, bound to the lock and the build |
| `telemetry-run-N.json`, `asset-run-N.json` | the running implementation | Raw samples, events and measurements, with the nonce, the build ID, the engine version and the hashes of the files the process loaded |
| `evidence.json` | the harness | Every file above by relative path and SHA-256, exit codes, run times, claims and attempts |

## What it checks

- **Evidence is real.** Each reference is a non-empty file inside the bundle whose hash matches. One file cannot serve two roles.
- **The build is bound.** The ID is recomputed. Sources and artifacts are hashed again. A new, removed or edited source file fails. The process must have loaded the artifacts of this build.
- **The run is fresh.** Telemetry is newer than the build, the lock and the challenge, carries the right nonce, and lies inside the recorded run. Times need a time zone and cannot be in the future.
- **Expectations did not move.** Contract and expectations match the lock, the lock predates the challenge, the challenge names the lock. `--trust-lock` compares the lock with a hash kept elsewhere.
- **Numbers are numbers.** Strict JSON: no NaN, Infinity, overflow or duplicate keys. `true` is not 1, 1.0 is not a count, text is not a number. Units must match even when the value does.
- **Nothing is missing or extra.** Assertion ids, scenarios, channels, sample counts and runs are compared as sets. A run that was authorized and not reported fails.
- **Series are sound.** Samples sit on the contract's clock, time increases, events are in order and inside the recording. Channels may be plain or run-length.
- **Logs agree.** Required markers must be there and forbidden lines must not. Allowed noise needs a reason and a maximum count. UTF-16 logs are decoded first.
- **Repeats agree.** Every assertion is judged per run. A mixed result is reported as flaky, with its pass rate and spread, and fails.
- **The budget is recorded.** Attempts, reasons, retries and minutes against the contract's limits.

The gate measures from raw telemetry with its own probes: sample, final, max, min, peak rate, error against an expected series, difference between two channels, reported state against measured motion, event count, time, interval and order. It never reads a verdict from the implementation.

**Verdict and exit code:** 0 PASS, 1 FAIL, 2 NEEDS_REVIEW (a required check is UNKNOWN), 3 bad input. A gate that says it was not run is UNKNOWN. A gate that claims to have passed without its evidence is FAIL. A log marked as trimmed is UNKNOWN. `--release` makes the packaged gate required.

## Use

```sh
python runtimegate.py lock contract.json expected.json --out lock.json
python runtimegate.py stamp --root . --input "src/*" --artifacts-root . --artifact bin/game.exe --engine "Unreal Engine" --engine-version 5.7.3 --toolchain "..." --build-command "..." --exit-code 0 --out build.json
python runtimegate.py challenge --lock lock.json --build build.json --runs 3 --out challenge.json
python runtimegate.py check BUNDLE --contract contract.json --expected expected.json --lock lock.json --source . --artifacts . --out report.json
python runtimegate.py compare BUNDLE_A BUNDLE_B --contract contract.json --expected expected.json --lock lock.json --out compare.json
python runtimegate.py trim-log run.log --contract contract.json --profile NAME --out run.trimmed.log --scrub "C:/work=<work>"
```

`compare` judges two implementations against one locked contract. It refuses a pair that was judged on different expectations. It lists assertions that disagree and the largest difference between the two recorded traces. `trim-log` keeps every line the profile cares about, records what it cut, and marks the result, so a trimmed log can never be read as a complete one.

Python 3.10 or newer, standard library only. The test also needs numpy.

## Test

```sh
python test.py
python crosscheck.py --starter <the V15 package's examples/v15-runtime-gate>
```

Result on 2026-11-30, Windows 11, Python 3.14: **pass, 133 of 133 checks in 11 s.** The test builds synthetic bundles and plants 64 tricks in copies of them, one at a time. All 64 are rejected by the check named for them in advance, and five clean variants pass. Single defects fail only their own check. Probe values equal numpy on noisy series. The build ID equals a second implementation. The whole command-line sequence runs on the real clock, with all four exit codes.

**Crosscheck** on the same list, written before either gate was run on it:

| | Starter | runtimegate |
| --- | --- | --- |
| Its own tests | 8 of 8 pass | 133 of 133 |
| Tricks caught, of 64 | 22 | 64 |
| Of the 30 its input format can show | 22 | 30 |
| Clean bundles wrongly flagged, of 5 | 0 | 0 |
| Consistent forgeries caught, of 3 | 0 | 0 |

The starter handles types, NaN, tolerances, stale IDs and missing ids well. The eight it misses within its own format are a duplicate key, four evidence references that point at nothing useful, and three edits of the expectations after the run. The other 34 are outside its format, and its README says so. The list is ours, so the score says what each gate covers, not how good it is at tricks nobody here thought of.

## Limits

- **A consistent forgery passes.** Someone who writes the whole bundle, every hash and every time included, is not detected. `test.py` keeps three such cases as passing tests. The bundle has no signature. A lock hash kept outside the bundle (`--trust-lock`) catches rewritten expectations. Independent collection, on a machine the author does not control, is the only answer to fabricated telemetry.
- **The nonce proves order, not honesty.** It stops an old recording from being reused by accident.
- **Loaded files are what the process reports.** SHA-1 is accepted there because Unreal exposes it in core.
- **Probes see sampled data.** A spike between two ticks is invisible.
- **Visual quality is not judged.** Neither is performance, input feel or sound.
- **Trimmed logs and absent binaries stay UNKNOWN** on a later check, even when the recorded verdict was PASS.

# oraclegate

A conformance gate for any implementation that takes JSON in and gives JSON out: frame timing, color conversion, unit conversion, a file-format importer. It runs the implementation once per case against an independent oracle, locks the oracle so expected values cannot be edited quietly to make a run pass, and writes a JSON evidence report. It also lints the scope manifest and the evidence ledger that govern the work. Python 3.10 or later, standard library only.

**Stands in for:** the V12-plus software-analysis example (`optional/software-analysis/example/`), which is one unittest file bound to one Python function. It covers the "Clean-room-style specification and oracle loop" and "Machine-readable contracts" sections of `AI_CREATIVE_STACK_V12_PLUS.md`. oraclegate takes the same five frame-timing cases and five invalid inputs and works with an implementation in any language. It adds numeric tolerance, timeouts, an oracle lock with a relock history, and checks for the scope and evidence templates, which the upstream package only describes.

## The commands

| Command | What it checks |
| --- | --- |
| `run` | Each valid case: output matches `expected` (exact, or with numeric tolerance). Each invalid case: the implementation rejects it. Timeouts, empty or unparseable output fail with the reason. The oracle hash is compared with its lock. |
| `scope-check` | Every required scope field is present and non-empty. `allowed` and `disallowed` do not overlap. `retry_budget` is a positive integer. The target hash is recorded, unless the target is synthetic. No secret-looking strings. |
| `evidence-check` | Every record has the required fields, a unique id, a known type and the scope's target. No secret-looking strings. Records bound for a public release are redacted. Interpretations state their limitations. The scope itself passes `scope-check`. |

**Verdicts and exit codes:** 0 PASS, 1 FAIL, 2 NEEDS_REVIEW, 3 bad input or usage error. Missing evidence never becomes a pass.

- `run` is PASS only when every valid and every invalid case passes and the oracle matches its lock. It is NEEDS_REVIEW when the oracle changed since the lock, whatever the cases did. The case results are still reported and marked `provisional`. Exit 3 means a malformed cases file (bad JSON, missing fields, duplicate ids, zero valid cases, a bad `compare`), a malformed lock, `--relock` without `--reason`, or a program that cannot be started. A bad cases file never writes a lock.
- `scope-check` is FAIL on a missing or empty field, an overlap, a bad retry budget, a malformed hash or date, or a secret. It is NEEDS_REVIEW when `target.sha256` is null for a target not marked `"synthetic": true`.
- `evidence-check` is FAIL on a missing field, a duplicate id, an unknown type, a target that is not the scope's `target.id`, a secret, an empty ledger or a failing scope. It is NEEDS_REVIEW when a record has `redacted: false` while the scope's `publication` mentions public release, when an `interpretation` has empty `limitations`, or when the scope needs review.

## Use

From the catalogue root:

```sh
python kit/oraclegate/oraclegate.py run --cases kit/oraclegate/cases.example.json --cmd "python kit/oraclegate/example_impl.py"
python kit/oraclegate/oraclegate.py scope-check kit/oraclegate/scope.example.json
python kit/oraclegate/oraclegate.py evidence-check kit/oraclegate/evidence.example.json --scope kit/oraclegate/scope.example.json
```

All three exit 0. Options:

```sh
oraclegate.py run --cases CASES.json --cmd "COMMAND" [--json out.json] [--timeout 10] [--relock --reason "..."]
oraclegate.py scope-check SCOPE.json [--json out.json]
oraclegate.py evidence-check EVIDENCE.json --scope SCOPE.json [--json out.json]
```

With `--json`, the full report goes to that file and a one-line summary is printed. Without it, the full report is printed.

**The implementation contract.** `--cmd` is any command, split like a shell command line and run without a shell, from the current directory. A leading `python` or `python3` runs with the interpreter that runs oraclegate. For each case, oraclegate starts a fresh process, writes the case `input` as JSON on stdin and reads JSON from stdout. A non-zero exit, or a JSON object with an `"error"` key, is a rejection. The implementation never sees `expected`, the case id or the oracle. Each case has its own timeout (default 10 s). On a timeout the whole process tree is killed and the run moves on.

**The oracle lock.** The first run writes `<cases stem>.oracle.lock` next to the cases file. It holds the SHA-256 of the canonical JSON (sorted keys, no whitespace) of `oracle`, `compare`, `cases` and `invalid`, and the date. Later runs compare the hash. If it differs, the verdict is NEEDS_REVIEW ("oracle changed since lock"). After a real clarification of the spec, rerun with `--relock --reason "the evidence"`. The old hash, the new hash, the reason and the date go into the lock's `relock_history`. That is the upstream rule in a form a tool can enforce: when results differ, fix the implementation or clarify the spec with evidence, never change expected values simply to pass. Keep the lock under version control next to the cases file.

## File formats

**Cases** ([cases.example.json](cases.example.json)):

```json
{
  "oracle": {"source": "where the expected values come from", "establishes": "what they establish",
             "domain": "the inputs they cover", "unresolved": ["what they do not cover"]},
  "compare": "exact",
  "cases": [{"id": "frame60_ntsc", "input": {"frame": 60, "fps_num": 30000, "fps_den": 1001}, "expected": [1001, 500]}],
  "invalid": [{"id": "float_fps", "input": {"frame": 1, "fps_num": 29.97, "fps_den": 1}, "reason": "use 30000/1001"}]
}
```

- `compare` is `"exact"` (the default) or `{"abs_tol": n, "rel_tol": n}`, and a case can override it with its own `compare`. Exact is deep equality, with numbers compared by value and booleans never equal to numbers. Tolerance applies `math.isclose` to every number, recursively through lists and objects. Strings, booleans, null, list lengths and object keys must still match exactly. A mismatch is reported with its path, for example `$[0]`.
- `invalid` is optional. Invalid cases carry no `expected`. Ids must be unique across both lists.
- `oracle.domain` and `oracle.unresolved` are echoed in every report under `limits`, with the coverage note.

**Scope** ([scope.example.json](scope.example.json)): `question`, `target` (`{"id", "sha256" or null, "version"}`, optional `"synthetic": true`), `authorization` (`{"by", "reference", "date"}`, date as YYYY-MM-DD), `allowed`, `disallowed`, `environment` (a string or an object), `retry_budget`, `retention`, `publication`. Overlap between `allowed` and `disallowed` ignores case and repeated spaces.

**Evidence** ([evidence.example.json](evidence.example.json)): a list of records with `evidence_id`, `target`, `type` (`observed`, `interpretation`, `unresolved` or `specification`), `observation`, `source`, `limitations` (a string or a list of strings), `review_status` and `redacted` (true or false). Extra fields are allowed and are scanned for secrets too.

**Secret scan.** Every string and key in the scope and the evidence is checked for private key blocks, AWS access key ids, GitHub tokens (classic and fine-grained), Slack tokens, JWT-like strings, and assignments such as `api_key=`, `token:` or `password=` with a value of 12 or more characters. Placeholders such as `<redacted>` or `[REDACTED]` are ignored. A finding gives the pattern name, the location and the first four characters only, so the report does not leak the secret.

## Test

```sh
python test.py
```

The test builds seven small implementations and every cases, scope and evidence file it uses in `out/fixtures/`, runs every subcommand as a subprocess, and writes `out/result.json`. The fake secrets are built at runtime by concatenation, so the test source holds no secret-looking literal. Result on 2026-11-29: **pass, 54 of 54 checks in 32 s**. Windows 11, Python 3.14.

| Fixture | Verdict | Measured |
| --- | --- | --- |
| Correct frame timing, the five upstream cases and five upstream invalid inputs | PASS, exit 0 | 10 of 10; lock created next to the cases file; second run lock matches |
| Off-by-one (counts frames from 1) | FAIL, exit 1 | fails `frame30_30fps`, `frame1_24fps`, `frame30000_ntsc`, `frame60_ntsc`; mismatch at `$[0]`, got 29, expected 1 |
| Accepts invalid input (no type or sign checks) | FAIL, exit 1 | 5 of 5 valid pass; accepts `negative_frame`, `negative_den`, `bool_frame`, `float_fps` |
| Hangs (sleeps 60 s), `--timeout 1` | FAIL, exit 1 | 2 timeouts, process trees killed, run finished in 3.8 s |
| Prints text that is not JSON | FAIL | valid case "unparseable output", invalid case "no clear rejection" |
| Spy that logs its stdin | | the log holds only the input; the expected marker never reached it |
| sRGB to linear, `abs_tol` 1e-6 / exact / per-case tolerance | PASS / FAIL / PASS | exact fails `mid_grey` and `knee` (0.2140411 against 0.214041) |
| Wrong expected value (`[1001, 501]`), then corrected after lock, then relocked with a reason | FAIL / NEEDS_REVIEW exit 2 / PASS | one `relock_history` entry with old hash, new hash, reason and date; next run matches |
| `--relock` with no `--reason` | exit 3 | |
| Bad JSON, missing `expected`, duplicate ids, zero valid cases, missing `oracle.domain`, negative tolerance | exit 3 | no lock written |
| A program that does not exist | exit 3 | |
| Scope: synthetic example / allowed and disallowed overlap / null hash on a non-synthetic target / retry budget 0 / missing and empty fields | PASS / FAIL / NEEDS_REVIEW / FAIL / FAIL | |
| Evidence: example ledger / six planted secret shapes / wrong target / unredacted with a public scope / same redacted / interpretation without limitations / duplicate id, unknown type, missing field | PASS / FAIL / FAIL / NEEDS_REVIEW / PASS / NEEDS_REVIEW / FAIL | all six secret patterns found; no secret appears in the report |
| The three shipped examples, run from the catalogue root | PASS | the shipped `cases.example.oracle.lock` matches |

## What it is not

- **Not a proof of equivalence.** A passing suite is limited evidence. It shows the implementation agrees with the oracle on the listed cases inside the stated domain, nothing more. Every report says so and lists `oracle.unresolved`.
- **Not a clean-room certification.** It records what the implementer was shown (case inputs only) and keeps the oracle from drifting. Separation of people, provenance review and rights review stay with people. If meaningful isolation is not in place, call the work an independent implementation exercise.
- **Not a reverse-engineering tool.** It never inspects, decompiles, traces or patches third-party software. It runs only the command you give it, on inputs you wrote, and the scope you write decides what that command may be.
- **Not a sandbox.** The implementation runs with your user's permissions and environment. Run only code you own or are authorized to run.
- **Not an authority on the oracle.** The lock detects a change. It cannot tell whether the old or the new expected value is right, and it trusts the reason you record. A reviewer decides that.
- **Not a full secret scanner.** The patterns catch common credential shapes. A secret in another format, or encoded, can pass. Keep sensitive material out of the ledger to begin with.
- **The retry budget is recorded, not enforced.** `scope-check` checks that it is a positive integer. Counting attempts against it is the job of the work ledger (see `workledger`).

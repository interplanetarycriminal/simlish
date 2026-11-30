# Workflow 38: Spec and oracle conformance

Rebuild or check a small utility against an independent answer key, so "it works" means "it agrees with an oracle you did not write from the code". No analysis tool is involved. The worked example is a rational frame clock, the function that turns a frame index and a frame rate such as 30000/1001 into an exact timestamp, which every live-and-rendered scene under the [time contract](../contracts/time-contract.md) depends on. The same steps fit a color conversion, a unit conversion, or an importer for an asset format you own.

![Public sources first, one read-only tool only if needed, then an approved spec feeds an independent implementation and independent oracle fixtures separately; oraclegate compares them and failures return to the implementation within a retry budget](../diagrams/spec-oracle-loop.svg)

## Objectives

- The behavior is written down as a spec in your own words before any code: inputs, outputs, what is rejected and the comparison rule.
- Expected results come from an oracle that is independent of the implementation: a published standard, owner-approved fixtures, or a known correct implementation within scope.
- The implementation never reads the expected results.
- Every valid case matches and every invalid input is rejected, with the oracle locked by hash so expected values cannot drift to meet the code.
- The report states what the oracle covers and what it leaves unresolved. A passing suite is limited evidence, not proof of equivalence.

## Prerequisites

- Python 3.10 or later for [kit/oraclegate](../../kit/oraclegate/README.md) (standard library only). The implementation under test can be in any language that reads JSON on stdin and writes JSON on stdout.
- An oracle you have the right to use. For the frame clock: arithmetic on the rate as a fraction, with fixtures checked by hand (frame 30000 at 30000/1001 fps is exactly 1001 seconds).
- No analysis tools. If the only way to learn the behavior is to inspect software, that is [workflow 39](owned-build-diagnostics.md), and it is opt-in.

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Conformance gate | [kit/oraclegate](../../kit/oraclegate/README.md) `run` | Runs each case in its own process with a timeout, compares exactly or within a tolerance, checks invalid inputs are rejected, and locks the oracle by hash. Tested in `kit/run-tests.py` |
| Scope and evidence records | `oraclegate.py scope-check` and `evidence-check` | Only when the spec rests on observed behavior rather than a published standard |
| Decisions | [kit/decisionlog](../../kit/decisionlog/README.md) | Records why a spec line changed, with the evidence |
| Long or multi-agent work | The [strategy layer](../strategy/README.md) | Separate work packages for spec, fixtures and implementation |

## Rejected alternatives

- **Tests written from the code.** They confirm what the code does, not what it should do.
- **Floating-point frame times.** 1001/30000 has no exact binary representation; drift accumulates over a long timeline. Keep the rate and the result as fractions.
- **Editing expected values until the suite passes.** oraclegate reports NEEDS_REVIEW when the oracle changes without a recorded reason.
- **One person writing spec, fixtures and code in one sitting** and calling the result independent. Say what was actually separated.

## Execution

1. **Write the spec.** For the frame clock: given a non-negative integer frame and a positive integer rate `fps_num/fps_den`, return the reduced fraction `frame * fps_den / fps_num` seconds as `[numerator, denominator]`. Reject negative frames, zero or negative rate parts, booleans and non-integers.
2. **Write the oracle as a cases file**, separately from the code: provenance, what it establishes, its domain, what is unresolved, the comparison rule, valid cases and invalid inputs. Start from [kit/oraclegate/cases.example.json](../../kit/oraclegate/cases.example.json).
3. **Write the implementation from the spec only.** It reads one JSON input on stdin and prints one JSON result, or exits non-zero (or prints `{"error": ...}`) to reject.
4. **Run the gate.** `python kit/oraclegate/oraclegate.py run --cases cases.json --cmd "python clock.py" --json report.json`. The first run writes the lock file beside the cases.
5. **Fix by evidence.** A failing case is fixed in the implementation, or the spec is clarified with new evidence and the oracle is relocked with `--relock --reason "..."`, which keeps the history. Stop at the retry budget and report what remains.
6. **Use it.** Wire the passing function into the scene clock, and keep the cases file and lock with the project so the next change runs the same gate.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Spec author | Implementer, fixture author | Spec in Markdown | Inputs, outputs, rejections and comparison rule stated; no code |
| Fixture author | oraclegate | Cases JSON and its lock | Oracle provenance, domain and unresolved points recorded |
| Implementer | oraclegate | Command reading JSON on stdin | Never reads the cases file |
| oraclegate | Delivery | JSON report | Every case PASS; limits echoed; lock unchanged or relocked with a reason |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Delivery** (the spec, cases, lock and report travel with the code, and a command reproduces the result), plus the gate of whatever consumes the utility, such as **Interactive 3D** or **Video** for a frame clock driving a scene that plays live and renders to video.

## Deliverables

The spec; the cases file and its lock with any relock history; the implementation; the oraclegate JSON report; and a short statement of what the oracle does not cover.

[Editable diagram](../diagrams/spec-oracle-loop.mmd)

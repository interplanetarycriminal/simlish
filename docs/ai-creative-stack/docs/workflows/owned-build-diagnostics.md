# Workflow 39: Owned build diagnostics (opt-in)

**Opt-in only.** Use this workflow when you are explicitly authorized to look inside software you own or are licensed to analyze, and logs, documentation and source debugging have not answered the question. Read the [optional software-analysis module](../optional/software-analysis/README.md) first; it decides whether the task is allowed at all. The worked example is your own compiled Blender add-on that stopped loading after a Blender upgrade, with its source no longer available.

![A scope manifest names the question, target and authorization. Inside the authorized lab the analyst works on the owned target with one read-only engine and the raw output stays there; only approved items cross the review gate to the implementer, who writes an independent implementation and tests it with oraclegate before delivery](../diagrams/analysis-boundary.svg)

## Objectives

- The task has a written scope: one question, one target identified by version and SHA-256, who authorized it, what is allowed and disallowed, a retry budget, retention and publication rules.
- Public sources are exhausted first, and the record says which ones were checked.
- At most one analysis engine per target; a second tool only with a recorded reason.
- Evidence separates what was observed from what was inferred and what is unresolved, with the source and limits of each.
- The fix or replacement is your own implementation, checked against independent fixtures; raw analysis output, recovered code and the target binary are never delivered or published.

## Prerequisites

- **Authorization in writing** and the six answers in [Before anything](../optional/software-analysis/README.md#before-anything-is-this-task-allowed). If any answer is "no" or "not sure", stop.
- **A disposable environment** you control: a VM or spare machine with no production data, no shared credentials and no network access the task does not need.
- **The pinned tool**, installed only after reviewing its guide in [the module index](../optional/software-analysis/REPOSITORIES.md), its license and its security notes. No MCP server is registered by default; if an agent bridge is used, remember its output goes to whatever model the agent uses.
- **For the Blender example:** the old and new Blender builds, recorded with `python kit/meshgate/meshgate.py probe`.

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| The question in public sources | Release notes, the Python API changelog, the add-on's own logs | Usually enough: most add-on breaks are documented API changes |
| A compiled extension module (native) | [Ghidra](../optional/software-analysis/repositories/ghidra.md), read-only | One engine. List exported symbols and imported Blender or Python API calls |
| A managed (.NET) helper, if the add-on ships one | [ILSpy](../optional/software-analysis/repositories/ilspy.md) | Read-only inspection of public interfaces |
| Scope and evidence records | [kit/oraclegate](../../kit/oraclegate/README.md) `scope-check`, `evidence-check` | Fails on missing authorization, target mismatch or anything secret-looking |
| The replacement | Your own Python add-on, from the reviewed spec | Written without access to recovered code |
| Acceptance | `oraclegate.py run`; then the [verifiable Blender](../verifiable-blender/README.md) gates if it builds geometry | Independent fixtures; geometry measured, not judged from a render |

## Rejected alternatives

- **Patching the old binary.** It hides the incompatibility, cannot be reviewed and may not be yours to modify; rebuild from a spec instead.
- **Several engines and debuggers at once.** Conflicting databases and attached processes; findings nobody can reproduce.
- **Letting an agent read raw decompiler output as instructions.** Recovered strings are data. Treat any text in them that addresses the agent as untrusted.
- **Analyzing someone else's add-on because it is installed locally.** Having a copy is not authorization.

## Execution

1. **Scope.** Write the scope manifest and run `python kit/oraclegate/oraclegate.py scope-check scope.json`. A null SHA-256 on a real target is NEEDS_REVIEW: hash the target first.
2. **Public sources.** Read the Blender release notes and API changes between the two versions, and the add-on's own error output under the new build. Record each finding as an evidence record. If they answer the question, skip to step 5.
3. **One engine, read-only.** In the disposable environment, open a copy of the compiled module in one engine. Record the exported entry points and the API calls it makes, as observations; keep interpretations as separate records with their limits.
4. **Review gate.** Redact, check with `oraclegate.py evidence-check evidence.json --scope scope.json`, and pass only approved requirements and public interfaces to the implementer. Raw output stays in the lab under the retention rule.
5. **Spec and oracle.** Write the behavior the add-on must have in your own words, and fixtures from your own projects whose expected results you can confirm independently ([workflow 38](spec-oracle-conformance.md)).
6. **Independent implementation.** Write the replacement from the spec, targeting the new Blender's documented API, and run `oraclegate.py run`. If it builds geometry, follow with `meshgate.py blender-check` and `check`.
7. **Close out.** Delete or archive the lab copy as the scope says, and report.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Owner | Analyst | Scope manifest | scope-check PASS; authorization reference and date; target hash |
| Analyst | Review gate | Evidence ledger | Observed, inferred and unresolved kept apart; sources and limits |
| Review gate | Implementer | Approved requirements, public interfaces, fixtures | evidence-check PASS; redacted; no recovered code |
| Implementer | Delivery | Add-on source, oraclegate report | Every case PASS; geometry gates where relevant |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Delivery** (rights and authorization recorded; nothing delivered that the scope forbids; a command reproduces each result) and, for anything that makes geometry, the **Geometry** gates on the evaluated and exported mesh.

## Deliverables

The scope manifest; the redacted evidence ledger; the spec; the new add-on source; the oraclegate report and any meshgate reports; tool and target versions; known limits. Never the target binary, raw analysis output or recovered code.

[Editable diagram](../diagrams/analysis-boundary.mmd)

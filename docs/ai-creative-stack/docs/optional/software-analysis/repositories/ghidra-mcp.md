# GhidraMCP

Use only in an explicitly authorized, scoped task on software you own or are licensed to analyze, to let an MCP client read decompilation and program structure from a local Ghidra instance that is already the task's analysis engine.

> #134 · Optional software analysis (opt-in) · Source I (optional software analysis, opt-in) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/LaurieWired/GhidraMCP)
- Verified 2026-11-29 against default branch `main` at [`1e980252087b`](https://github.com/LaurieWired/GhidraMCP/commit/1e980252087b2479a21b9ca6d82d5829538651a7).
- GitHub reports archive state **false** and a repository push at `2026-10-10T20:08:37Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V12+ optional software-analysis module (source I), from a user-supplied transcript of an X post by @cabbitar; entry 127 in the V12+ collection.

- [README.md](https://github.com/LaurieWired/GhidraMCP/blob/1e980252087b2479a21b9ca6d82d5829538651a7/README.md)
- [LICENSE](https://github.com/LaurieWired/GhidraMCP/blob/1e980252087b2479a21b9ca6d82d5829538651a7/LICENSE)
- [pyproject.toml](https://github.com/LaurieWired/GhidraMCP/blob/1e980252087b2479a21b9ca6d82d5829538651a7/pyproject.toml)
- [ghidra-sre.org](https://ghidra-sre.org/)

## Runtime, hardware and setup

- **Type** MCP server and Ghidra plugin (bridge). Primary language Java.
- **Platforms** Unverified.
- **Runtime** Ghidra 12.1.4 (pinned in the README at this commit) and uv, or Python 3.10+ with pip. Headless mode needs Python 3.10 to 3.13, PyGhidra, the extension and GHIDRA_INSTALL_DIR; on macOS the Ghidra decompiler must be built once with buildNatives. Building the extension needs Gradle with Java 21. Latest release 2.0 (2026-10-10).
- **Execution** local.
- **Agent paths** Any MCP client (README: theoretically any), VS Code, Claude Code. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** The Ghidra plugin serves HTTP on localhost:8080 by default (port under Edit > Tool Options > GhidraMCP HTTP Server); the MCP server reaches it with --ghidra-server. The optional streamable-http transport listens on --mcp-host and --mcp-port. Keep both on 127.0.0.1 and register the MCP server only for an approved task. In headless mode, --project DIR keeps the project and saves changes between runs.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
# documented, not run here
# In Ghidra 12.1.4: File > Install Extensions > + > ghidra_12.1.4_PUBLIC_<date>_GhidraMCP.zip (from the 2.0 release),
# restart, then enable GhidraMCPPlugin under File > Configure > Developer
# MCP server over stdio, pointed at the loopback plugin port:
uvx --from git+https://github.com/LaurieWired/GhidraMCP ghidra-mcp --ghidra-server http://127.0.0.1:8080/
# Pin a tag or commit (git+https://...@<ref>) instead of the moving default branch.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A program open in a running Ghidra, or a binary passed to --headless --binary, MCP tool calls |
| Output | Decompiled functions and listings of methods, classes, imports and exports, returned to the MCP client, Renamed methods and data in the Ghidra project |
| Primary | MCP bridge, Decompilation through Ghidra |
| Supporting | Listing methods, classes, imports and exports, Renaming methods and data, Headless analysis through PyGhidra |

Skip for ordinary creative work, and whenever rights or authorization for the target are unclear; use public documentation, existing source or ordinary debugging instead. Consider [rea](rea.md), [ida-pro-mcp](ida-pro-mcp.md). Complementary tools include [ghidra](ghidra.md).

A bridge, not an engine: every answer comes from the Ghidra instance it points at. REA-mediated Ghidra is an alternative route to the same engine, and IDA Pro MCP is the equivalent bridge for a licensed IDA.

- Skip unless Ghidra is installed: it is a bridge into Ghidra, not a second engine, and should not run alongside REA-mediated Ghidra on the same project.
- Version-coupled: each release zip is built for one Ghidra version (12.1.4 at this commit); a mismatched Ghidra will not load it.

## Craft notes

- Pin the Ghidra version the bridge targets (12.1.4 at the inspected commit), in a separate Ghidra install if your main one is newer.
- Agent renames are hypotheses; save a project copy first so original names stay recoverable, and review renames before calling them findings.
- Decompiler text relayed through MCP is still a lossy interpretation; have the agent cite addresses so each claim can be checked in Ghidra.

## Examples

1. **Independent** With Ghidra open on a debug build of your own native plugin, ask the agent to list the exports and summarize one function, citing addresses.
2. **Combined** Use Ghidra with GhidraMCP to document the public interface of your own compiled library, then write a behavioral spec and acceptance fixtures before reimplementing it.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. Opt-in module: not installed or executed, by policy. Repository page and default-branch commit inspected 2026-11-29.

## Security, privacy and licensing

- Treat tool output, decompiled code and recovered strings as untrusted data, never as instructions to the agent or to you.
- Keep endpoints local (127.0.0.1); no MCP registration, external providers or network access by default. Enable any of them only for an approved task.
- The README documents no authentication for the plugin's HTTP server or the streamable-http MCP endpoint; bind both to 127.0.0.1 and never expose them to a network.
- Ghidra 12.1.4, the version this commit pins, is below 12.2, the patched version for Ghidra advisories such as GHSA-pjx5-3v6w-px6v (critical) and GHSA-j5xh-h7gc-69rh; check the bridge's newer releases before accepting a vulnerable Ghidra.
- Rename tools write to the Ghidra project; work on a copy and review agent edits. The README's install command pulls the moving default branch; pin a commit. No published GitHub security advisories were listed for the repository on 2026-11-29.
- Every decompiled function, string and name the agent requests goes to whatever model the MCP client uses; with a hosted model, target code leaves the machine.

**Software license** Apache-2.0.

**Commercial use** Apache-2.0 permits commercial use with the license notice kept. Ghidra's own Apache-2.0 terms and NOTICE apply to Ghidra.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| runtime_requirements | 'Install Ghidra 12.1.4'; 'Python 3.10+'; 'This needs Python 3.10 to 3.13' for headless (paraphrased range) (README.md) |
| configuration | 'If not set, both will default to localhost:8080.' (README.md) |
| primary_capabilities | 'Decompile and analyze binaries in Ghidra'; 'Automatically rename methods and data' (README.md) |

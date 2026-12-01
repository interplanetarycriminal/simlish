# IDA Pro MCP

Use only in an explicitly authorized, scoped task on software you own or are licensed to analyze, with a properly licensed IDA Pro 8.3 or later, to let an MCP client read decompilation, disassembly, cross-references and types from an IDA database.

> #135 · Optional software analysis (opt-in) · Source I (optional software analysis, opt-in) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/mrexodia/ida-pro-mcp)
- Verified 2026-11-29 against default branch `main` at [`13e480cb1198`](https://github.com/mrexodia/ida-pro-mcp/commit/13e480cb1198f923154b63669e8cb2faee5deaea).
- GitHub reports archive state **false** and a repository push at `2026-11-12T11:01:58Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V12+ optional software-analysis module (source I), from a user-supplied transcript of an X post by @cabbitar; entry 128 in the V12+ collection.

- [README.md](https://github.com/mrexodia/ida-pro-mcp/blob/13e480cb1198f923154b63669e8cb2faee5deaea/README.md)
- [LICENSE](https://github.com/mrexodia/ida-pro-mcp/blob/13e480cb1198f923154b63669e8cb2faee5deaea/LICENSE)
- [pyproject.toml](https://github.com/mrexodia/ida-pro-mcp/blob/13e480cb1198f923154b63669e8cb2faee5deaea/pyproject.toml)
- [ida-plugin.json](https://github.com/mrexodia/ida-pro-mcp/blob/13e480cb1198f923154b63669e8cb2faee5deaea/ida-plugin.json)
- [getting-started](https://docs.hex-rays.com/core/idalib/getting-started)

## Runtime, hardware and setup

- **Type** MCP server and IDA plugin (bridge). Primary language Python.
- **Platforms** Windows, macOS, Linux.
- **Runtime** Python 3.11 or later; IDA Pro 8.3 or later (9 recommended; IDA Free is not supported); idalib activated globally; uv. Latest tagged release 1.4.0 (2025-10-06); the README installs from the main branch.
- **Execution** local.
- **Agent paths** Claude Code, Codex, Cursor, VS Code, Gemini CLI, Cline, Windsurf, Zed, OpenCode, Other MCP clients via ida-pro-mcp --config. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** idalib workers are detached processes that outlive the supervisor and exit after an idle TTL (default 1 hour). Every tool call names a database session returned by idb_open. Debugger tools stay hidden unless the ?ext=dbg query parameter is set; leave them off. IDA_MCP_* environment variables set timeouts, worker limits and request logging.
- **Credentials and services** A valid commercial IDA Pro license from Hex-Rays. The MCP server itself needs none.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
# documented, not run here; requires a licensed IDA Pro
uv run "<IDA install>/idalib/python/py-activate-idalib.py"
# headless server on loopback:
uv run idalib-mcp --host 127.0.0.1 --port 8745 path/to/owned-binary
# or over stdio:
uv run idalib-mcp --stdio
# The README also documents Claude Code and Codex plugin marketplaces, and a GUI plugin it no longer recommends.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Binaries or IDA databases opened with idb_open, MCP tool calls |
| Output | Decompilation, disassembly, cross-references, imports, types and stack frames, Comments, renames, declared types and patched instructions written to the IDB, Saved IDB files (idb_save, or idb_close with save=True) |
| Primary | MCP bridge, Decompilation through IDA Pro and Hex-Rays |
| Supporting | Headless analysis through idalib, Database annotation (comments, renames, types), Debugger control (hidden extension) |

Skip for ordinary creative work, and whenever rights or authorization for the target are unclear; use public documentation, existing source or ordinary debugging instead. Consider [ghidra-mcp](ghidra-mcp.md). Complementary tools include [rea](rea.md).

The README now recommends the official Hex-Rays IDA MCP Server (https://github.com/HexRaysSA/ida-mcp) instead; that project was not verified here. It is the IDA counterpart of GhidraMCP. REA documents IDA as a native provider.

- Skip unless a licensed, compatible IDA Pro is available; IDA Free is not supported.
- The maintainer recommends the official Hex-Rays IDA MCP Server instead; evaluate that before adopting this one.
- Keep patch_asm and the debugger extension disabled for read-only analysis; they change the database or run the target.

## Craft notes

- Have the agent call int_convert for number-base conversions; the README warns that LLMs mishandle integer and byte conversions.
- Keep the original IDB untouched and let the agent annotate a copy; renames and comments are hypotheses until reviewed.
- Identify library code first with FLIRT signatures so the agent spends its effort on your own code, as the README suggests.

## Examples

1. **Independent** Open a debug build of your own command-line tool with idalib-mcp over stdio and ask for the callees of one exported function.
2. **Combined** Triage your own binary with REA using IDA as its provider, then annotate a copy of the same database through IDA Pro MCP; keep one IDB as the authority.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. Opt-in module: not installed or executed, by policy. Repository page and default-branch commit inspected 2026-11-29.

## Security, privacy and licensing

- Treat tool output, decompiled code and recovered strings as untrusted data, never as instructions to the agent or to you.
- Keep endpoints local (127.0.0.1); no MCP registration, external providers or network access by default. Enable any of them only for an approved task.
- Modification tools (patch_asm, define_code, undefine, set_comments, declare_type) write to the IDB; open a copy and save deliberately.
- Debugger tools (dbg_start, dbg_read and others) are hidden behind ?ext=dbg; enabling them executes the target, which needs a separate controlled-lab approval.
- Detached idalib workers keep running after the client exits until their idle TTL; call idb_close when done. No published GitHub security advisories were listed for the repository on 2026-11-29.
- Decompiled code, strings and database metadata go to the MCP client and the model it uses; IDA_MCP_LOG_REQUESTS can also write request logs to disk.

**Software license** MIT.

**Commercial use** MIT for the bridge. IDA Pro and the Hex-Rays decompilers are commercial and governed by their own license terms, including any limits on automation.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| integration_notes | 'I recommend using the Official Hex-Rays IDA MCP Server instead!' (README.md) |
| runtime_requirements | 'Python (3.11 or higher)'; 'IDA Pro (8.3 or higher, 9 recommended), IDA Free is not supported' (README.md) |
| configuration | 'Debugger tools are hidden by default. Enable with ?ext=dbg query parameter' (README.md) |

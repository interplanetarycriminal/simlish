# Blender MCP Bridge

Use for letting an agent build, texture, render and print-check Blender geometry through a local MCP server, with sessions you can record and replay.

> #88 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/seehiong/blender-mcp-bridge)
- Verified 2026-11-30 against default branch `main` at [`e1cdb2c93804`](https://github.com/seehiong/blender-mcp-bridge/commit/e1cdb2c9380449eaf4cf04381381899286bd76ee).
- GitHub reports archive state **false** and a repository push at `2026-09-13T07:14:50Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/README.md)
- [tools.md](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/docs/tools.md)
- [LICENSE](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/LICENSE)
- [pyproject.toml](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/pyproject.toml)
- [config.py](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/blender_mcp_bridge/config.py)
- [utils.py](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/blender_mcp_addon/utils.py)
- [__init__.py](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/blender_mcp_addon/__init__.py)
- [.env.example](https://github.com/seehiong/blender-mcp-bridge/blob/e1cdb2c9380449eaf4cf04381381899286bd76ee/.env.example)

## Runtime, hardware and setup

- **Type** MCP server and Blender add-on. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Python 3.10 or later and uv for the server (uvx blender-mcp-bridge serve); Blender with the zipped blender_mcp_addon enabled. The add-on's bl_info minimum is Blender 4.0; the STL tools need 4.2 or later; developed against 5.0 (README). No maximum version is declared. Studio needs Node and npm.
- **Execution** local.
- **Agent paths** Claude Desktop (through the mcp-remote shim), Claude Code, n8n, Any MCP client that speaks HTTP streamable. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Environment or .env: MCP_BRIDGE_HOST (default 0.0.0.0), MCP_BRIDGE_PORT (8008), BLENDER_ADDON_HOST (127.0.0.1 for the bridge's client), BLENDER_ADDON_PORT (8888), BLENDER_ASSETS_DIR for relative paths. Optional ANTHROPIC_API_KEY, GEMINI_API_KEY or GOOGLE_API_KEY, OPENROUTER_API_KEY for the Studio assistant panel. serve --record session.json saves every tool call; play replays it with --branch and --param.
- **Credentials and services** None for the MCP tools. The Studio assistant reads an Anthropic, Google or OpenRouter key from the environment, or one pasted into the panel (kept in the browser).

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
uvx blender-mcp-bridge serve
claude mcp add --transport http blender http://127.0.0.1:8008/mcp/
# In Blender: zip the blender_mcp_addon folder, Preferences > Get Extensions > Install from Disk (4.2+) or Add-ons > Install (4.0, 4.1), enable it, then N panel > Blender MCP > Start MCP Server.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | MCP tool calls from a client, Model files for import (STL, OBJ, FBX, GLB, GLTF), Reference photos and HDRI or texture paths under BLENDER_ASSETS_DIR |
| Output | Blender scene changes, STL, 3MF or GLB exports, Viewport screenshots and rendered views, Recorded session.json files |
| Primary | 3D orchestration |
| Supporting | 3D authoring, 3D rendering, Mesh validation |

Skip when you need the agent to rig, skin, unwrap UVs or run its own Blender Python: the documented tool list has no such tool. Use the catalogue's Blender MCP or a reviewed headless script for that. Consider [blender-mcp](blender-mcp.md). Complementary tools include [blender](blender.md), [blender-mcp-assembly-skill](blender-mcp-assembly-skill.md), [gltf-blender-io](gltf-blender-io.md).

An alternative to the catalogue's Blender MCP, not an addition: pick one write authority per scene. At the pinned commit the generated tool reference lists 105 tools and none of them runs arbitrary Python, edits an armature or bones, sets skin weights or unwraps UVs, so rig and cloak work stays in reviewed Blender Python or the Blender UI. The tool count differs inside the upstream docs: the README says 98, 106 and 94 in three places and docs/tools.md says 105; discover tools at runtime.

- Skip on a shared machine or network until both hosts are set to 127.0.0.1: the bridge host and the add-on socket default to 0.0.0.0 in code, and CORS allows any origin.
- Skip running it in the same scene as Blender MCP: two writers on one scene break the one-authority rule.

## Craft notes

- It is built for 3D-print preparation: check_mesh_for_printing reports boundary and non-manifold edges, degenerate faces and volume, and apply_voxel_remesh deletes the original UV maps. Print-check before UV work, never after.
- apply_modifier only adds a modifier. Follow it with apply_all_modifiers, or the next operation sees unmodified geometry (tool description in docs/tools.md).
- Sessions are repeatable macros: serve --record writes the tool calls, play --branch --param re-runs a branch with new values. Treat a recorded session as the build script for a part.

## Examples

1. **Independent** Run uvx blender-mcp-bridge serve with both hosts on 127.0.0.1, create a 20 mm cube from the tools and call check_mesh_for_printing on it.
2. **Combined** Proposed handoff: block out props through the bridge, export a GLB with export_model, then run the catalogue's measured-Blender gates on the file.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Bridge default bind is 0.0.0.0:8008 (config.py, .env.example). The add-on's socket binds to BLENDER_ADDON_HOST or BLENDER_MCP_HOST, else 0.0.0.0, on port 8888 (blender_mcp_addon/utils.py). The README's loopback default applies to the bridge's client side only. Set both hosts to 127.0.0.1.
- No authentication is documented, and the bridge's CORS middleware allows all origins (allow_origins=["*"]), so a web page in your browser can call a reachable bridge.
- Tools take file paths (import_model, export_model, get_viewport_screenshot, project_and_bake_texture). The tool reference describes no path restriction. Run on a copy of the project with no secrets.
- uvx downloads the package from PyPI at run time; Claude Desktop use needs npx mcp-remote; Studio needs npm install. No code-execution tool appears in docs/tools.md or the add-on's dispatch, which lowers risk but is not a sandbox.
- The Studio assistant sends the conversation, tool results and attached screenshots or renders to the chosen provider (Anthropic, Google or OpenRouter) when a key is set.
- Recorded session.json files keep every tool call argument, including file paths; read one before sharing it.

**Software license** MIT (LICENSE: Copyright (c) 2026 seehiong).

**Commercial use** MIT for the code. data/design-rules.json holds 3D-printing rules extracted from video sources by a sibling project; the README says each rule cites its video, and the rights to that data were not inspected. Community sample models and images in community/ carry their own rights, which were not inspected.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| tool_count | README says 'The server exposes 106 tools'; docs/tools.md heading counts 105 |
| addon_minimum | bl_info 'blender': (4, 0, 0) (blender_mcp_addon/__init__.py) |
| bind | 'or "0.0.0.0"' fallback for DEFAULT_HOST (blender_mcp_addon/utils.py) |
| license | 'MIT License' (LICENSE) |

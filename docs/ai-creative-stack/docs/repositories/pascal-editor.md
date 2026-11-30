# Pascal Editor

Use for authoring an editable building (site, levels, walls, slabs, roofs, doors, windows, rooms, furniture) as a flat node graph that an agent can read, edit, verify and save over MCP, with file exports from the browser editor.

> #153 · World building and environments · Source Q (world building, V16) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/pascalorg/editor)
- Verified 2026-11-30 against default branch `main` at [`d1a23f1d2fff`](https://github.com/pascalorg/editor/commit/d1a23f1d2fff6fd1c6ef26c474daf319c82894b5).
- GitHub reports archive state **false** and a repository push at `2026-11-28T06:46:10Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/pascalorg/editor/blob/d1a23f1d2fff6fd1c6ef26c474daf319c82894b5/README.md)
- [README.md](https://github.com/pascalorg/editor/blob/d1a23f1d2fff6fd1c6ef26c474daf319c82894b5/packages/mcp/README.md)
- [README.md](https://github.com/pascalorg/editor/blob/d1a23f1d2fff6fd1c6ef26c474daf319c82894b5/packages/cli/README.md)
- [architecture.md](https://github.com/pascalorg/editor/blob/d1a23f1d2fff6fd1c6ef26c474daf319c82894b5/docs/architecture.md)
- [model-export.ts](https://github.com/pascalorg/editor/blob/d1a23f1d2fff6fd1c6ef26c474daf319c82894b5/packages/editor/src/lib/model-export.ts)

## Runtime, hardware and setup

- **Type** Browser building editor, CLI and MCP server. Primary language TypeScript.
- **Platforms** macOS (initial supported release), Linux arm64 (one container check).
- **Runtime** Node.js 22.23.4+ on 22.x, 24.22.1+ on 24.x or 26.12.1+ (Node 23 and 25 unsupported; package.json engines, SETUP.md). Bun 1.3+ to run from source. The viewer is built on the Three.js WebGPU renderer (docs/architecture.md); a fallback is not stated. The CLI downloads a web runtime of about 126 MiB compressed once per version and checks it against a SHA-256 digest in the npm package. Upstream reports macOS and one Linux arm64 container, and says this is not an x86_64 or Windows result.
- **Execution** local or hosted.
- **Agent paths** Claude Code (plugin and MCP), Codex (plugin and MCP), Cursor (plugin and MCP), Any MCP client. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Optional environment: PORT, PASCAL_PUBLIC_URL, PASCAL_ADMIN_PASSWORD (required on a network host), PASCAL_AUTH=proxy, PASCAL_SCENE_API_TOKEN, PASCAL_DATA_DIR (default ~/.pascal/data), PASCAL_HOME (separate local services) and PASCAL_ALLOWED_ASSET_ORIGINS (https origins scenes may load assets from).
- **Credentials and services** None for local use: no account or API key. The hosted workspace at editor.pascal.app needs an account, browser sign-in or an API key, and some hosted operations such as Architect runs use Pascal credits. A self-hosted instance on a network host needs PASCAL_ADMIN_PASSWORD.

| Hardware | Documented value |
| --- | --- |
| GPU | A WebGPU-capable browser GPU; no VRAM figure stated |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Runtime about 126 MiB compressed per version under ~/.pascal/runtime (old versions kept for rollback); projects in ~/.pascal/data/pascal.db |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | Upstream states no VRAM or RAM figures. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npx @pascal-app/cli editor
# agent access:
npm install --global @pascal-app/cli
pascal mcp setup claude    # or: pascal mcp setup codex
# container:
docker run -d -p 3000:3000 -v pascal-data:/data -e PASCAL_ADMIN_PASSWORD=change-me ghcr.io/pascalorg/pascal-editor:latest
# from source:
bun install && bun dev   # http://localhost:3002
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Mouse edits in the browser, MCP tool calls from an agent, A floor plan image or room photo through the vision tools (needs MCP host sampling), IFC files through @pascal-app/ifc-converter, 3D scans and 2D guide images as reference layers, A written design brief |
| Output | Scene graph JSON (export_json), Projects in a local SQLite database, From the browser export manager: GLB, USDZ, STL, OBJ, IFC, print STL and print 3MF, Floor plan sheet exports from the editor's floorplan code |
| Primary | Architecture, 3D authoring |
| Supporting | Level design, Interchange, 3D orchestration |

Skip when you need a GLB or IFC from a headless script: the open-source MCP server returns not_implemented for export_glb and derived geometry only exists in the browser. Consider [arcada](arcada.md). Complementary tools include [blender](blender.md), [three-js](three-js.md).

The scene graph is the authority for a building, not an interchange format. The headless MCP server stubs export_glb because wall mitering, slab triangulation, CSG cutouts and roof and stair generation run in React hooks, so geometry exists only in a running browser editor. To get a mesh, use the editor's export manager, or map node data (walls, openings, zones, items) into your own runtime. Use one active agent client per local service.

- Skip the CLI on Windows or x86_64 Linux unless you test it first: upstream reports only macOS and a Linux arm64 container.
- Skip when the target browser has no WebGPU: the viewer is built on the Three.js WebGPU renderer and no fallback is stated.
- Skip when you need a stable contract: the packages are pre-1.0, only the latest version gets security fixes (SECURITY.md), and the changelog records breaking changes such as the wall.assembly layers.

## Craft notes

- Scenes are a flat dictionary of nodes with type-prefixed ids, parentId and children, in meters: Site, Building, Level, then Wall, Slab, Ceiling, Roof, Zone, Scan and Guide, with doors and windows as items hosted on walls. Nodes carry a free metadata field, so keep your own stable ids there.
- A scene saved headless holds data, not meshes. Run verify_scene (schema and practical issues) and check_collisions after every edit, then get geometry from a browser export; treat export_glb not_implemented as unsupported and never claim a file exists.
- Furnishing tools are refused until a design brief is recorded, and an agent is told to build with the catalog or to author objects with a stated reason. Expect the brief step, and keep one agent per local service.

## Examples

1. **Independent** Build a one-bedroom flat with a hallway, doors between rooms and a living room window, run verify_scene, and save a checkpoint.
2. **Combined** Proposed handoff: export the saved scene JSON, read walls, openings and zones into a kit/worldkit manifest keeping Pascal's node ids, and let worldkit build, measure and walk the room outside the editor.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs a WebGPU browser session and a running local runtime; nothing was installed or run here.

## Security, privacy and licensing

- npx @pascal-app/cli editor installs a CLI, downloads a runtime archive and starts background editor and MCP processes on loopback ports; the archive is verified against a SHA-256 digest published in the npm package.
- The MCP tools can edit and save scenes and run authored scripts: add_object takes Three.js modules or Blender bpy modules, and a local MCP can run a Blender binary. Review each module before accepting it.
- The local HTTP runtime shares active scene state across clients. A host on the network needs PASCAL_ADMIN_PASSWORD or a trusted proxy; public embeds are off until a project's Share switch is turned on.
- The Claude Code plugin and pascal mcp setup claude can both register the server; upstream says to keep only one.
- Local mode keeps projects on your machine and uploads nothing (README). The hosted MCP endpoint works inside your Pascal account and sends scene data to that service.
- The viewer package can resolve item model URLs against the editor.pascal.app CDN (resolveCdnUrl).
- No analytics package appears in apps/editor/package.json; a full audit of network calls was not done.

**Software license** MIT (Copyright 2026 Pascal Group Inc.); packages/core/LICENSE adds a credit for rock-form adaptations. The Pascal Next demo videos are CC BY 4.0..

**Commercial use** Code is MIT. Hosted services at editor.pascal.app are separate and have their own account terms (README FAQ). The bundled item library (145 GLB models under apps/editor/public/items) has no separate license file in the pinned tree, so confirm its terms before shipping scenes that embed those models. Plugins are pinned GitHub dependencies with licenses that were not read. Next demo footage is CC BY 4.0: credit Pascal, link the license, note your edits.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| node | "Node.js 22.23.4+ on 22.x, 24.22.1+ on 24.x, or 26.12.1+" (packages/cli/README.md) |
| platform | "The initial supported release is macOS." (packages/cli/README.md) |
| export_glb | "`export_glb` returns `not_implemented`." (packages/mcp/README.md Limitations) |
| export_formats | ModelExportFormat = 'glb' / 'usdz' / 'stl' / 'obj' / 'ifc' / 'print-stl' / 'print-3mf' (packages/editor/src/lib/model-export.ts) |
| renderer | "Three.js (WebGPU renderer)" (docs/architecture.md) |
| license | "local-first, MIT-licensed building editor" (README.md) |
| hosted | "Hosted services at editor.pascal.app are separate from the open-source release" (README.md FAQ) |
| storage | "projects stay in `~/.pascal/data/pascal.db`" (README.md) |

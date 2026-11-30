# Unreal Engine

Use for a game, world or real-time film whose brief already requires Unreal, with gameplay checked by the engine's own automation tests in a headless editor and in the packaged build.

> #150 · Game development · Source P (Unreal runtime article, V15) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/EpicGames/UnrealEngine) (access is gated; the repository itself was not read)
- Status unavailable on 2026-11-30: no commit could be pinned. Facts below come from the official pages listed here.
- Attribution: Research-derived from the V15 article (https://x.com/0xcodio/status/2114351428433011132), read as indexed excerpts; not confirmed as a link inside the article itself.

- [README.md](https://github.com/EpicGames/.github/blob/b778561bf63962c5566d80731e9962c868fc4088/profile/README.md)
- [unreal-mcp-in-unreal-editor?application_version=5.8](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor?application_version=5.8)
- [unreal-engine-5-9-release-notes](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes)
- [UAutomationTestToolset?application_version=5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/AutomationTestToolset/UAutomationTestToolset?application_version=5.8)
- [ULiveCodingToolset?application_version=5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/LiveCodingToolset/ULiveCodingToolset?application_version=5.8)
- [UPCGToolset?application_version=5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCGToolset/UPCGToolset?application_version=5.8)
- [scripting-the-unreal-editor-using-python?application_version=5.7](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python?application_version=5.7)
- [run-automation-tests-in-unreal-engine?application_version=5.7](https://dev.epicgames.com/documentation/en-us/unreal-engine/run-automation-tests-in-unreal-engine?application_version=5.7)
- [hardware-and-software-specifications-for-unreal-engine?application_version=5.7](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.7)

## Runtime, hardware and setup

- **Type** game engine. Primary language C++.
- **Platforms** Windows.
- **Runtime** One pinned engine version per project. Windows editor per the 5.7 specification page: Windows 10 1703 minimum, Visual Studio 2022 for C++. The 5.9 Preview page raises this to Windows 10 22H2 and Visual Studio 2026. Editor Python is 3.11.8 (5.7 page) and runs in the editor only. The official Unreal MCP plugin starts at 5.8. macOS and Linux requirement pages were not read.
- **Execution** local.
- **Agent paths** Any agent that can run the editor command line and Editor Python, Claude Code, Cursor, VS Code, Gemini CLI and Codex through the official Unreal MCP plugin (5.8 or later). Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Install the chosen version from the Epic Games Launcher (an Epic account and the EULA are required); the GitHub source needs a linked account and is not needed for normal project work. Per-project: engine association in the .uproject, plugins enabled per project, test maps, and the target package platform. With 5.8 the MCP server is configured in Editor Preferences (port 8000, path /mcp, Auto Start Server off, Tool Search on). Snapshot the discovered toolsets and schemas before editing.
- **Credentials and services** An Epic Games account. GitHub source access also needs the GitHub account linked to it. Semantic Search (optional) needs an API key for an OpenAI-compatible embedding service.

| Hardware | Documented value |
| --- | --- |
| GPU | DirectX 12 class card with current drivers (5.9 specification page) |
| Minimum VRAM | Not documented |
| Recommended VRAM | 8 GB |
| System RAM | 32 GB |
| Storage | About 100 GB for a 5.8 launcher install, as reported by CraftBench-UE's README; Epic's page gives no figure |
| CPU fallback | Headless editor tests can run with -nullrhi; anything that must be seen needs a real renderer |
| Training versus inference | Not documented |
| Notes | 32 GB RAM and 8 GB VRAM are Epic's recommended figures on the 5.7 page, not minimums. CraftBench-UE reports that uncapped C++ builds can exhaust Windows commit charge even with free RAM. |

No install command is documented upstream. Follow the pinned documentation.

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | C++ modules, Blueprint and other .uasset files, levels, FBX meshes, skeletons and animation, glTF through Interchange, Editor Python scripts, PCG graphs, A behavior spec and automation tests |
| Output | Saved project and assets, Editor and Game builds with logs, Automation report (index.json and HTML), Cooked and packaged game, Rendered frames and film |
| Primary | Game engine, Runtime verification |
| Supporting | Physics, 3D rendering, Animation, Visual effects, Procedural geometry, Level design, Interchange |

Skip if the brief fits a browser page, a 2D game or a small open-source engine; the install, build times and license review cost more than the feature. Consider [godot](godot.md), [bevy](bevy.md), [babylonjs](babylonjs.md). Complementary tools include [craftbench-ue](craftbench-ue.md), [blender](blender.md), [gltf-blender-io](gltf-blender-io.md), [psk-psa](psk-psa.md).

FBX and glTF are documented import routes; at 5.7 Interchange FBX import is labeled experimental and the FBX pipeline pages describe collision and socket naming. No native integration with any other catalogue reference is asserted. The official Unreal MCP and PCG toolsets are engine plugins, not separate repositories.

- One primary runtime per project: do not run Unreal next to Godot, Bevy or Babylon.js for the same game.
- Do not migrate an existing project to a newer version only to get the MCP plugin.
- 5.9 is a Preview at this date, with no final release date; Epic says to test it on a copy, not to convert the project.

## Craft notes

- Best at real-time worlds with built-in test machinery: AFunctionalTest actors, a command-line test runner and a JSON report. Weakest for an agent when the only evidence is that an asset saved, because the editor can compile and save a feature that does nothing.
- An editor exit code of 0 is not a pass: CraftBench-UE's harness records that the process exits 0 on test failure, that index.json starts with a byte order mark, and that a trailing Quit can end the editor before a queued test starts. Count the tests you expected.
- Build the Editor and the Game target. An #if WITH_EDITOR mistake compiles in the editor and breaks only when packaged.
- What an agent can call changes by version: 5.7.3 ships no MCP plugin, 5.8 adds one that is off by default with AutomationTestToolset, LiveCodingToolset and PCGToolset among its toolsets, 5.9 Preview turns it on and adds Blueprint functions. Discover the tools; never assume them.

## Examples

1. **Independent** Implement a pressure-plate door in a small C++ project, build both targets, and run its functional test headless at 60 and 20 frames per second.
2. **Combined** Proposed handoff: model and rig a character in Blender, pass its GLB through kit/charbudget, then import it and check skeleton, clips, sockets and event times in an Unreal test map.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. The launcher build 5.7.3 (not the gated source) built a C++ module and ran 66 automation tests headless on 2026-11-30 in fixtures/runtime-door: C++ and Blueprint doors pass a locked 127-assertion contract, planted defects fail as predicted. Editor only; nothing was cooked or packaged.

## Security, privacy and licensing

- The 5.8 Unreal MCP server has no authentication layer and Epic says it is not safe to expose beyond the local machine; keep it on loopback, keep approvals on, and stop it when the task ends.
- Enabled Python runs with the editor's full rights, and an init_unreal.py found in a project's or plugin's Content/Python folder runs on startup: open only projects you trust.
- Project C++ modules, plugins and Build.cs files execute on build and load.
- 5.9 Preview starts the MCP server with the editor by default; 5.8 does not. Check the setting after any upgrade.
- Overlapping MCP tool calls are not supported: tools run serially on the game thread.
- Optional Semantic Search sends indexed asset data to the configured embedding service; Epic's page does not say what is sent.
- The MCP plugin has a ModelContextProtocol.EnableAnalytics console variable; its default and contents were not read.
- An MCP client sends whatever the tools return (asset names, graphs, screenshots) to its model provider.

**Software license** Unreal Engine EULA (proprietary; source available only to linked accounts). Not open source..

**Commercial use** Epic's GitHub organization README states a 5% royalty that starts when a title earns over 1 million USD, and says to treat any repository of unclear status as EULA-gated. The EULA page itself returned HTTP 403 to this review, so seat fees, royalty-free uses, redistribution of engine code and content terms were not read. Read the current EULA before shipping, and keep engine license, sample content rights and your own asset rights as three separate records.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| access | Epic's .github profile README: "requiring Epic account linkage and acceptance of the applicable Epic license agreement"; the repository API returned 404 to this review on 2026-11-30. |
| royalty | Epic's .github profile README: "a 5% royalty only kicks in when your title earns over $1 million USD" |
| mcp_security | Unreal MCP page (5.8): "the plugin is not safe to expose beyond the local machine." |
| live_coding_tool | ULiveCodingToolset (5.8 API): CompileLiveCoding "Triggers a Live Coding compile and waits for the result." |
| preview | 5.9 page title: "Unreal Engine 5.9 Preview Release Notes", last updated 11/19/26. |
| not_read | EULA and news pages (HTTP 403); 5.8 and 5.7 release note bodies and the l0R8y tutorial (page returned no body). |

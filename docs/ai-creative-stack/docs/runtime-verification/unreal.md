# Unreal Engine: what each version exposes

Version facts an agent needs before it touches an Unreal project: which tools exist, how to run headless, how to read a test result, and what the license asks. Read with [runtime verification](README.md).

Read from Epic's public documentation on 2026-11-30, and from [CraftBench-UE](../repositories/craftbench-ue.md)'s harness where marked CB. The engine source is behind an Epic account and license, and its GitHub address returns 404 without access, so nothing here comes from engine source. Nothing on this page is a test result. [fixtures/runtime-door](../../fixtures/runtime-door/README.md) is the catalogue's own headless run and carries its own.

## 5.7, 5.8 and 5.9

| | 5.7 | 5.8 (17 June 2026) | 5.9 Preview (November 2026) |
| --- | --- | --- | --- |
| Status | Released 12 November 2025 | Released; hotfixes to 5.8.4 listed | Preview 2. No final date; Epic's post says next year |
| Official Unreal MCP | None. A 5.7.3 launcher install has 778 plugin descriptors and no MCP or Toolset Registry plugin | Plugin `ModelContextProtocol`, Experimental. Enable it and All Toolsets by hand | Experimental. Enabled by default |
| Server start | Not applicable | Auto Start Server **off**. Start with `-ModelContextProtocolStartServer` or `ModelContextProtocol.StartServer` | Auto Start Server **on** |
| Endpoint | Not applicable | `http://127.0.0.1:8000/mcp`, HTTP and SSE only, no authentication | Same |
| Discovery | Not applicable | Tool Search on: three meta-tools, `list_toolsets`, `describe_toolset`, `call_tool` | Tool-search mode by default; more toolsets |
| Compile from the agent | Command line | `LiveCodingToolset.CompileLiveCoding` in the 5.8 API, plus command line | Not read |
| Run tests from the agent | Command line | `AutomationTestToolset`, seven functions, plus command line | Overview lists running automation tests |
| Blueprint editing | Editor, or Editor Python where exposed | Not in the 5.8 overview, yet the benchmark's 5.8 runs did write graphs: 95 of 175 runs with Unreal MCP (paper) | Python functions and toolsets for Blueprints, graphs, nodes and variables |
| PCG from the agent | Editor, or Python interop (beta) | `PCGToolset`, 30 functions | PCG graph skills documented |
| In-editor assistant | `AIAssistant` plugin, experimental, off by default | Unreal MCP clients | Unreal Assistant panel with access levels from Ask to Full |

Two facts worth keeping. **5.8 can compile and can run tests through its own toolsets.** The source article says compiling and Live Coding are out of reach of the official plugin; the 5.8 API reference documents `CompileLiveCoding()`, which "triggers a Live Coding compile and waits for the result". And **5.9's documentation disagrees with itself**: the release notes say All Toolsets is on by default in Preview 2, while Epic's Preview post lists as a known issue that new projects may have the toolset plugins off. Check the project.

Do not upgrade to get the plugin. Do not write a 5.8 gap into a rule for 5.9, or use a 5.9 feature in a 5.8 plan. Epic asks people to test the Preview on a copy of the project.

## Headless commands

Templates from Epic's 5.7 pages and CB. Check each flag against the installed version before relying on it.

```bat
:: Build both targets. CB adds -NoUBA and caps parallel actions.
"%UE%\Engine\Build\BatchFiles\Build.bat" MyGameEditor Win64 Development -project="%PROJECT%\MyGame.uproject" -waitmutex
"%UE%\Engine\Build\BatchFiles\Build.bat" MyGame       Win64 Development -project="%PROJECT%\MyGame.uproject" -waitmutex

:: Run automation tests at a fixed step, no renderer.
"%UE%\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "%PROJECT%\MyGame.uproject" /Game/Maps/L_Test ^
  -ExecCmds="Automation RunTests Project.Functional Tests;Quit" -ReportExportPath="%OUT%\report" ^
  -unattended -nopause -nosplash -nosound -nullrhi -deterministic -FPS=60 -log -stdout -testexit="Automation Test Queue Empty"

:: Editor Python, two ways.
UnrealEditor-Cmd.exe "%PROJECT%\MyGame.uproject" -run=pythonscript -script="%TOOLS%\\check.py"
UnrealEditor-Cmd.exe "%PROJECT%\MyGame.uproject" -ExecutePythonScript="%TOOLS%\check.py"

:: Package.
"%UE%\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project="%PROJECT%\MyGame.uproject" -clientconfig=Development
```

| Choice | Know before you use it |
| --- | --- |
| `-run=pythonscript` | Headless and fast. Does not load a level; the script must load one |
| `-ExecutePythonScript` | Opens the full editor and the startup level. Needs the Editor Scripting Utilities plugin |
| `-ReportExportPath` | Epic's current spelling (5.7 page). Older notes say `-ReportOutputPath`; CB's docstring still does while its code uses the new one |
| `RunTests` | Epic's 5.7 page writes `Automation RunTest A+B;Quit`; CB uses `RunTests`. Confirm the spelling by seeing the test start in the log |
| `-nullrhi` | No rendering. Right for state checks, useless for anything that must be seen. CB drops it for captures |
| `-deterministic -FPS=N` | Fixed step from the first frame (CB). Run the test again at a second N |
| `BuildCookRun` | Build, cook, stage, package, deploy, run. Epic suggests generating the arguments from a launch profile |

### Read the result, not the exit code

1. The editor process can exit 0 when tests fail (CB states this of UE 5.8; confirm it on your version before building a gate on either behavior).
2. Read `index.json` from the report folder. It starts with a byte order mark (CB), so strip it before parsing.
3. Compare the number of tests that ran with the number you expected. Zero is not a pass. `Quit` on the same line can end the editor before a queued test starts (CB calls this queued, never started).
4. A process that printed nothing and exited is a machine fault, not a failed feature: UNKNOWN, with the reason.
5. An editor left open with Live Coding blocks command-line builds (CB).
6. Uncapped parallel compiles can exhaust Windows commit memory and fail inside engine headers. CB measured a cap of 4 as safe on one 66 GB machine and recommends 2 on 32 GB. A build that died this way is UNKNOWN.

## Automation tests

| Kind | Use it for | Note |
| --- | --- | --- |
| C++ automation test or spec | Rules with no world | Fast, no map. Keep rules in plain classes so this is possible |
| Functional test (`AFunctionalTest`) | A placed actor doing its job in a test map | Override `PrepareTest`, `IsReady`, `OnTestStart`; call `FinishTest`. Epic's page recommends subclassing for anything complex |
| Screenshot comparison | Rendering regressions | Needs a real renderer. Never a gameplay gate |
| Gauntlet | A packaged session that runs tests | The 5.7.3 plugin is marked beta |

In 5.8 an agent can call `DiscoverTests` (once, takes seconds), `ListTests`, `RunTests`, `RunTestsByFilter`, `GetTestStatus`, `GetTestResults` and `StopTests`. `RunTests` returns one JSON summary for the whole run. Keep filters narrow, and paste the summary unedited into the evidence. If no test covers the requested behavior, write it first and name it.

Tests may run out of order or in parallel, so no test may depend on the state another leaves.

## Live Coding

On by default in new installs. It patches a running editor, Play In Editor and attached desktop builds. Use it to iterate, never as build evidence.

| Change | Live Coding |
| --- | --- |
| Function bodies, plain members | Good |
| Reflected types (`UCLASS`, `UFUNCTION`, `UPROPERTY`), large changes | Object Reinstancing handles them when it is on, which is the default. With it **off**, Epic warns of unpredictable behavior and crashes |
| Constructor defaults | A change in the `.cpp` does not reach existing instances; in the header it does |
| New MCP tools (`UFUNCTION` declarations) | Not picked up. Restart the editor |

The source article quotes the crash warning without its condition. The condition matters: check that Object Reinstancing is on before you decide what is safe to patch. Close the editor and build from clean for the build gate either way.

## PCG from an agent

1. Read the installed `Skill_PCGGraphGeneration` first. Epic treats it as required in every session.
2. Find an example graph that is close, and read it with `GetGraphStructure` before planning.
3. For each node you will add, call `GetNativeNodeSchema`. Pins and types come from the schema, not from memory.
4. Build a small graph, run it with `ExecuteGraphInstance`, and read it back with `GetNodeDataView`. The first request only turns inspection on, so run again. Nodes inside loops are not supported by it.
5. Record the seed, parameters, point count, bounds and exclusions. Rerun from the same seed and compare.
6. Keep queries narrow: most tools return their full result.

Semantic Search is optional. It needs a key for an embedding service and an indexing pass, and Epic's page does not say what is sent. Leave it off until the project owner has approved the data leaving the machine. PCG is production-ready in 5.7 according to Epic's release announcement (seen in search results; the announcement page itself refused the fetch). The 5.7.3 plugin descriptor is not marked beta or experimental, but the Python interop plugin is marked beta.

## Getting assets in

| Route | Status at 5.7 | Watch |
| --- | --- | --- |
| FBX, classic importer | The documented FBX route | Skeletal pivot is the root bone. Usually one animation per file. Only diffuse and normal textures are connected. Triangulate before export |
| FBX through Interchange | Labeled experimental, behind console flags | Do not switch importers in the middle of a project |
| glTF through Interchange | Supported; Import Into Level works with glTF | The runtime import node does not support skeletal meshes or animation |

Collision proxies travel by name: `UBX_`, `UCP_`, `USP_` or `UCX_`, then the exact render mesh name and a number. Static sockets: `SOCKET_`, then the mesh name. Animation notifies are not described on the FBX pages, so treat them as authored in the engine or through a script, and verify their times. [Workflow 37](../workflows/unreal-content-delivery.md) covers the checks.

## License and data

- Unreal Engine is licensed under Epic's EULA. It is not open source. Epic's GitHub profile says a 5% royalty starts when a title earns over 1 million USD, and asks people to treat any repository of unclear status as EULA-gated. The EULA page refused this review (HTTP 403): read the current text yourself for seat fees, royalty-free uses and redistribution.
- A launcher install is enough for project work. Do not clone engine source without need and a license. Never copy engine code or template content into a public repository.
- Keep four records apart: engine license, benchmark license, sample content, and your own assets.
- The MCP server has no login. Loopback only, approvals on, stop it when done. Everything a tool returns goes to the client's model provider.
- Enabled Python runs with the editor's rights, and `init_unreal.py` in a project's `Content/Python` runs at startup. Open only projects you trust.

## What could not be read

The EULA and Epic news pages (HTTP 403); the 5.7 and 5.8 release note bodies, the automation technical guide, the PCG generation-modes page and the community tutorial `l0R8y` (empty page bodies). The tutorial's claims about a personal Python bridge are therefore not used here. Plugin lists came from a long page read in two parts and may be incomplete.

Back to [runtime verification](README.md).

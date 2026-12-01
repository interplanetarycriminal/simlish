# Runtime door

One door with one lever switch, one locked contract, three sound implementations and eight defective ones. The doors run in a three.js page and in Unreal Engine 5.7.3, in C++ and in Blueprint. [runtimegate](../../kit/runtimegate/README.md) judges all of them on the same terms. This is the small exhibit that V15 section 5 asks for.

![Browser frames of the blocked closing scenario, with angles measured from the scene graph](out/door-sheet.png)

## Run

```sh
python run.py --work <disposable folder on a drive with 1 GB free>   # everything
python run.py --skip-unreal                                          # browser only
python run.py --recheck                                              # record nothing, check the committed evidence again
python contract/derive.py --check                                    # expected results against their derivation and a simulation
```

It needs Node 22, Chrome, Python 3.10 with Pillow, and network access to jsDelivr for three@0.187.0, which the page pins by SHA-384. The Unreal part needs 5.7.3 and Visual Studio 2022 C++ build tools (set `UE_ROOT` if it is elsewhere). Without them it is reported as NOT RUN, its last recorded result stays with its date and version, and the exit code is 2. A full run took 13 minutes on a machine that other jobs kept busy.

## The contract

`contract/contract.json` holds the frame, the state table, seven rules, ten scenarios with exact tick lengths and inputs, 114 runtime and 13 asset assertions, and log rules. The door opens 90 degrees in 1.2 s along `3p^2 - 2p^3`. A press while it moves reverses it from where it is. Presses within 40 ms of an accepted one are ignored. An obstacle reverses it at the exact contact time, even between two ticks. Reset stops it at once.

`contract/derive.py` writes `expected.json` in closed form with exact fractions: 127 values and 2,332 series samples. `--check` compares it with a brute-force simulation written from the rules alone. They differ by at most 4.7e-10 degrees. `contract/lock.json` locks both files. The lock was made before any recorded run. `contract/defects.json` predicts, for each planted defect, the complete set of assertions that must fail.

## How each door is observed

| | Browser | Unreal C++ | Unreal Blueprint |
| --- | --- | --- | --- |
| Door logic | 97 lines | `UDoorComponent`, 161 lines, world time | 165 nodes and 166 links, built node by node |
| Runs in | Headless Chrome, software WebGL, rendered every tick | Play in editor on a saved level, `-nullrhi`, fixed step from the contract | the same |
| Angle and tip | `matrixWorld` of the panel mesh | component transform of the panel mesh | the same |
| Doorway blocked | ray cast, first hit is the panel | line trace against the panel's body | the same |
| Asset gate | scene graph saved as JSON, fetched back and measured | saved level opened by a process that did not create it | the same, and the graph recompiled: 0 errors, 0 warnings |
| Loaded files | hash of every byte the page was served | SHA-1 of the DLLs and packages, computed by the process | the same |

Every door stands turned and off the origin, so a measurement in world axes would be wrong. Unreal's own 66 automation tests only fail when the harness could not observe. They all report Success for the defective doors too. The gate decides.

## Results

Recorded on 2026-11-30, three fresh processes per engine, one attempt each. Live verdicts, with sources, binaries and full logs at hand:

| Implementation | Verdict | Assertions failed |
| --- | --- | --- |
| `threejs`, `unreal-cpp`, `unreal-blueprint` | PASS | 0 of 127 |
| opens to 85 degrees (`threejs-open85`, `unreal-cpp-open85`) | FAIL | 31, as predicted |
| `opened` repeats after a second opening (`threejs-double-event`, `unreal-cpp-double-event`) | FAIL | 8, as predicted |
| reset leaves it moving (`threejs-reset-velocity`, `unreal-cpp-reset-velocity`) | FAIL | 4, as predicted |
| blocked door does not reverse (`unreal-blueprint-no-reverse`) | FAIL | 18, as predicted |
| panel turns about its own center (`threejs-center-pivot`) | FAIL | 13, as predicted |

For all eight defects the failed set equals the predicted set, with nothing extra and no integrity failure. No assertion was flaky. Every measured value was identical over the three runs, in every implementation.

**Compare.** Any two sound doors agree on all 127 assertions and all event orders. The largest difference between two recorded angle traces is 1e-5 degrees, the recording's resolution. The largest error against the locked series is 5e-6 degrees in the browser, 1.2e-5 in C++ and 1.4e-5 in Blueprint. The comparison also shows one real difference: the browser notices an end or a contact one tick later in some scenarios. It reports an open time of 1.2167 s where Unreal reports 1.2000 s, and its lever flips one tick later after a contact. The likely cause is rounding: JavaScript's summed 1/60 can fall just short, and Unreal's float tick is slightly longer than 1/60. The contract allows one tick, so both pass.

![Recorded curves against the locked expectation, with four defects](out/traces.svg)

**Recheck.** The committed copies reproduce every assertion. The browser bundles still PASS. The sound Unreal bundles become NEEDS_REVIEW, because the binaries are not committed and the editor logs are trimmed, and neither can be checked here. `evidence/<implementation>/report.json` keeps the live verdict.

**Packaged gate: NOT RUN.** Nothing was cooked or packaged. This is not a release acceptance.

### Measured times, Unreal 5.7.3

| Step | Seconds |
| --- | --- |
| Clean build of the editor target, 21 actions, 8 parallel, UnrealBuildTool without UBA | 253 |
| Commandlet that builds two Blueprints and the level | 15 |
| Editor start to the first test, run 1 (cold derived data cache) | 84 |
| Editor start to the first test, runs 2 and 3 | 12.6 and 11.8 |
| 66 tests, 60 of them separate play sessions | 85, 76 and 73 |

The CPU was shared with other jobs the whole time. An earlier first build got through 18 of its 21 actions in 67 s before it failed on three missing include paths. Toolchain: Visual Studio 2022 14.44.35223, Windows SDK 10.0.22621.

## What 5.7 lets Python do to a Blueprint

`unreal/Python/probe_blueprint_api.py` tries every step for real. `out/blueprint-python-api.json` holds each outcome.

- **Works:** create a Blueprint, add variables, add components (`SubobjectDataSubsystem`), add an empty function graph, find the event graph, compile, export as text.
- **Does not:** implement an interface, add an event, read `EdGraph.nodes`, name `K2Node_CallFunction`, set a node's function, allocate or read pins, add a node to a graph, connect pins, import the exported text, paste nodes. A node object can be constructed by class path, but it has no reachable properties or functions and never joins the graph.
- **The missing API:** `UEdGraph.Nodes` is protected, `UK2Node_CallFunction.FunctionReference` and `UEdGraphNode.Pins` are not exposed, and nothing in `UEdGraphSchema_K2` or `FEdGraphUtilities` is callable from Python.
- **Other graphs are different.** With the plugins on, Python can add nodes and links to PCG graphs (`PCGGraph.add_node_of_type`, `add_edge`) and to Control Rig graphs (`RigVMController`, 30 calls).

So the Blueprint here was built by an editor C++ module (`DoorGraphBuilder.cpp`, 553 lines) through the same calls the graph editor uses. It is a real asset: components, 11 variables, an interface, three functions and an event graph. `out/graph-BP_Door.json` lists its nodes and links as text. A search of the installed 5.7.3 plugin folders found no MCP plugin.

## What the gate found here

- **A scene saved before its first render loses its pose.** `Object3D.toJSON` stores local matrices, and they are stale until the first update. The first recorded browser bundle passed all 114 runtime assertions and failed three asset assertions on the reloaded copy. `updateMatrixWorld` before saving fixed it.
- **Right angle, wrong place.** The center-pivot door passes every angle, event and count. Only the tip position, the doorway ray and the hinge check catch it.
- **A defect can hide in a correct summary.** The reset defect keeps all counts and the event order. It fails on drift, on the series, on state against motion, and on one event time.

Other notes from the build:

- UnrealBuildTool accepted MSVC in folder 14.44.35207, although `Windows_SDK.json` bans versions up to 14.44.35210. It reads the compiler's own version, 14.44.35223.
- A file system DDC path longer than 119 characters is a fatal error.
- `AssetTools` import asserts inside a Python commandlet. The probe has to run in the editor.
- A normal Chrome close took up to 45 s here while the profile stayed locked. The runner kills the browser and leaves the profile in the work folder.
- Headless editor runs still write to the user's own files (recent projects, project records, a bug-report marker). `run.py` keeps their bytes and restores them.
- The crash monitor process starts before any setting is read. Its log shows no upload. Usage data and unattended reports are off, and HTTP goes to a dead proxy.

## Limits

- **Play in editor, not a packaged game.** Editor-only differences would not show.
- **Same author for all doors, the contract and the gate.** The representations are independent, the understanding of the rules is not. Unrecorded development runs of the Unreal doors came before the lock. The expected values were derived apart from them and did not change after it.
- **Unreal's fixed step comes from the harness.** Real frame jitter is covered by the `cadence` scenario only.
- **Nothing here judges looks, sound, feel or cost.** Build times are from one machine under load.
- **Only source, contract, telemetry, trimmed logs and reports are committed.** The Blueprint asset and the DLLs can be rebuilt, with a new build ID.
- The kit README lists what the gate itself cannot see, above all a consistent forgery.

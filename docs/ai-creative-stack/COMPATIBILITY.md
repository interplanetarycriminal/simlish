# Compatibility

A tool's type decides how it is integrated and what counts as evidence. A skill, an MCP server, a library, a model, a Blender add-on, a ComfyUI node pack and an application are not interchangeable.

| Integration surface | Examples | What counts as evidence | First controlled check |
| --- | --- | --- | --- |
| Agent skill | Taste Skill, Impeccable, Blender Skills, Anatomy, Dream Loop, cinetic, 3D Model Anything's scan-to-threejs, CineCode, Video Motion Craft, anidoodle, unslop | Upstream documents the host and discovery location | Load one skill and confirm its scope and the files it touches. |
| MCP server | Blender MCP, Figma Context MCP, 21st MCP, Designlang | Host, transport, auth and permission scope are documented | Configure it in a scoped test project and perform one approved read. |
| Library or framework | trimesh, Three.js, Rough.js, Remotion, HyperFrames, Motion, React Three Fiber, tldraw, Tweakpane, Phaser, Babylon.js, Matter.js, Rapier | Runtime and peer dependencies match | Build a fixture with the project's package manager and render it. |
| Game engine or editor | Godot, Bevy, Unreal Engine, Pixelorama, Blockbench, LDtk | Engine or editor version, export targets and importer versions match | Import one asset or level and play it in a disposable project. |
| Game server | Colyseus, Nakama | Server, schema and client SDK versions match | Run a room on loopback with two clients, invalid input and a reconnect. |
| Model and inference code | SAM 3D Objects, Stable Fast 3D, TRELLIS.2, MeshAnything V2, UniRig | GPU, VRAM, CUDA, PyTorch and weights access match | Run one authorized image in an isolated environment and validate the output. |
| Blender add-on or extension | Dream Textures, Blender MCP's add-on, and the V9 and V10 add-ons in the [compatibility matrix](docs/blender-technical-artistry/addon-compatibility.md); outside the registry, the 3D-Print Toolbox extension | Blender version matches | Open a disposable copy and export one asset. |
| ComfyUI node pack | ComfyUI-3D-Pack | ComfyUI, Python, PyTorch and CUDA builds match; each model's node exists | Run one pinned workflow JSON in a dedicated install. |
| Desktop application | Penpot, Scarlet, Open Design | Supported app build and OS | Open a disposable project and export one asset. |
| CLI | FFmpeg, Spec Kit, Graphify, the DESIGN.md CLI, vork (headless GPU renderer) | Version, executable and compute requirements match | Process one fixture and inspect output metadata and appearance. |
| Curated list | Awesome DESIGN.md, Awesome Claude Skills | Not applicable: each linked item needs its own review | Review one item end to end before using it. |

## Integrations by evidence

| Integration | Evidence | Where |
| --- | --- | --- |
| Blender → GLB → Three.js (skin, clip, scale, up axis, seek) | Tested | [fixtures/blender-glb](fixtures/blender-glb/README.md) |
| Three.js scene → DevTools frames → FFmpeg | Tested | [fixtures/seekable-scene](fixtures/seekable-scene/README.md) |
| Blender GLB → Babylon.js 9.38 (skin, bones, animation group, scale) | Tested | [fixtures/game-dev](fixtures/game-dev/README.md) |
| Blender GLB → React Three Fiber 9.8 with frameloop never (seeked pixels identical) | Tested | [fixtures/expressive-motion](fixtures/expressive-motion/README.md) |
| GSAP and Motion on one element (disjoint properties work; shared property fails silently) | Tested | [fixtures/expressive-motion](fixtures/expressive-motion/README.md) |
| pixelfx → transparent PNG sheet + Aseprite-style JSON | Tested | [fixtures/expressive-motion](fixtures/expressive-motion/README.md) |
| Ink → compiled JSON → inkjs (branches, save and load) | Tested | [fixtures/game-dev](fixtures/game-dev/README.md) |
| jsfxr → WAV | Tested | [fixtures/game-dev](fixtures/game-dev/README.md) |
| Colyseus server ↔ @colyseus/sdk 0.18 clients on loopback | Tested | [fixtures/game-dev](fixtures/game-dev/README.md) |
| Blender five-role character → GLB → Three.js (clips, sockets, events, state machine, film) | Tested | [fixtures/character-studio](fixtures/character-studio/README.md) |
| One door contract → three.js, Unreal 5.7.3 C++ and Unreal Blueprint | Tested, editor only | [fixtures/runtime-door](fixtures/runtime-door/README.md) |
| BVH or joint tracks → GLB clips on two rigs, read back in Blender 5.2.2 and Three.js | Tested on synthetic motion | [kit/retarget](kit/retarget/README.md) |
| Spring chains → glTF clip → Three.js playback | Tested | [kit/springbake](kit/springbake/README.md) |
| Atlas → GLB → Three.js image comparison | Tested | [kit/atlaspack](kit/atlaspack/README.md) |
| Fold kinematics → GLB, seekable page, film | Tested | [kit/popup](kit/popup/README.md) |
| Unreal editor Python → Blueprint graph nodes | Not possible in 5.7.3: no node, pin or link API | [fixtures/runtime-door](fixtures/runtime-door/README.md#what-57-lets-python-do-to-a-blueprint) |
| FreeMoCap → Blender | Documented: a keypoint skeleton mesh for MediaPipe only, so retargeting is required | [Motion sources](docs/character-studio/motion-sources.md) |
| Blender glTF export → effects | Not carried; needs a runtime or Effekseer's own exporter and loader | [Export and effects](docs/character-studio/export-and-effects.md) |
| Worldkit manifest → GLB → meshgate and Three.js | Tested | [fixtures/miniature-world](fixtures/miniature-world/README.md) |
| EZ-Tree, model-viewer and KayKit GLTF in headless Chrome | Tested | [fixtures/world-tools](fixtures/world-tools/README.md) |
| Elevation grid → metric tiles → printable solid, read back | Tested on synthetic grids | [kit/terrainkit](kit/terrainkit/README.md) |
| Pascal Editor MCP → GLB | Not available headless: `export_glb` throws `not_implemented`; the browser editor exports | [Pascal guide](docs/repositories/pascal-editor.md) |
| Arcada plan → 3D | Not available: pixel JSON with no heights; needs a reviewed adapter | [Arcada guide](docs/repositories/arcada.md) |
| BlenderGIS or Blosm scene → Blender → GLB | Documented import, proposed export | [Workflow 42](docs/workflows/terrain-diorama.md) |
| Google 3D Tiles → exported mesh | Not allowed by the Map Tiles policy as read | [Geodata and terrain](docs/world-building/geodata-and-terrain.md) |
| Gaussian PLY → SuperSplat → SOG, SPZ or an HTML viewer | Documented | [SuperSplat guide](docs/repositories/supersplat.md) |
| Phaser → bundled Matter.js | Documented | [Phaser guide](docs/repositories/phaser.md) |
| Godot → built-in Jolt | Documented | [Jolt guide](docs/repositories/jolt-physics.md) |
| Bevy → bevy_rapier (version-matched) | Documented | [Rapier guide](docs/repositories/rapier.md) |
| Theatre.js → React Three Fiber through @theatre/r3f | Documented conflict: needs R3F 8 | [Theatre.js guide](docs/repositories/theatre.md) |
| LDtk JSON → Godot or Phaser | Proposed: no loader named upstream | [Assets and levels](docs/game-development/assets-and-levels.md) |
| Open Design → HyperFrames | Documented | [Open Design guide](docs/repositories/open-design.md) |
| Video Use → HyperFrames or Remotion overlays | Documented | [Video Use guide](docs/repositories/video-use.md) |
| Remotion → HyperFrames port | Documented | [HyperFrames guide](docs/repositories/hyperframes.md) |
| Scarlet → transparent ProRes 4444 motion graphics | Documented | [Scarlet guide](docs/repositories/scarlet.md) |
| ComfyUI-3D-Pack → Stable Fast 3D, TRELLIS v1, Hunyuan3D, TripoSG, 3DGS nodes | Documented | [ComfyUI-3D-Pack guide](docs/repositories/comfyui-3d-pack.md) |
| UniRig → Blender (bpy merge, FBX) | Documented | [UniRig guide](docs/repositories/unirig.md) |
| Blender Skills → Blender MCP | Documented | [Blender Skills guide](docs/repositories/blender-skills.md) |
| Video Shotcraft → Remotion project | Documented | [Video Shotcraft guide](docs/repositories/video-shotcraft.md) |
| SAM 3D Objects, SF3D or TRELLIS.2 GLB → Blender | Proposed | [Image to 3D](docs/3d-pipeline/image-to-3d.md) |
| TRELLIS.2 → trimesh (its texturing example loads a mesh through trimesh) | Documented | [trimesh guide](docs/repositories/trimesh.md) |
| Blender MCP → Blender GLB → trimesh measurement | Proposed for the bridge; kit/meshgate's own test reads Blender-made GLBs with trimesh | [Verifiable Blender](docs/verifiable-blender/README.md) |
| trimesh check → Three.js load of the same GLB | Proposed | [Workflow 21](docs/workflows/measured-blender-part.md) |
| MeshAnything V2 OBJ → Blender UVs | Proposed | [Retopology](docs/3d-pipeline/retopology.md) |
| Gaussian PLY → polygon mesh | Proposed, lossy | [Gaussian Splatting](docs/3d-pipeline/gaussian-splatting.md) |
| SAM 3D Objects, TRELLIS.2, UniRig or MeshAnything V2 inside ComfyUI | Not available natively at the pinned commit | [ComfyUI orchestration](docs/3d-pipeline/comfyui-orchestration.md) |

Protocol compatibility alone leaves host discovery, approval behavior and transport flags to be tested. Figma Context MCP host mappings outside its documented examples, automatic editable-timeline conversion and cross-renderer transparency stay unresolved until checked on a fixture.

## Interchange rules

- **Blender → GLB → Three.js** is standard interchange, and it is tested here. Blender's Z up becomes glTF's Y up on export. Units are meters. glTF splits vertices along UV seams, carries four joint influences per vertex set and keeps clip names. FBX can rename clips.
- **A scene written to the [time contract](docs/contracts/time-contract.md)** avoids timeline interchange: every renderer calls the same `setTime(t)`.
- **FFmpeg** consumes a compatible media file, or numbered images at an explicit frame rate.
- **A Gaussian PLY is not a polygon PLY.** Splat viewers read it; mesh tools do not.
- **SVG tooling** can differ in filter, font and animation support.

# Effekseer

Use for authoring particle and emissive effects in a node-based editor and playing them through an engine runtime or as rendered image passes.

> #115 · Game development · Source M (character studio, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/effekseer/Effekseer)
- Verified 2026-11-30 against default branch `master` at [`b5700082b49b`](https://github.com/effekseer/Effekseer/commit/b5700082b49bc5f919610880dafddc90211a9a4e).
- GitHub reports archive state **false** and a repository push at `2026-10-30T14:06:47Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/README.md)
- [LICENSE](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/LICENSE)
- [LICENSE_TOOL](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/LICENSE_TOOL)
- [LICENSE_RUNTIME_VULKAN](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/LICENSE_RUNTIME_VULKAN)
- [readme_tool_win.txt](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/readme_tool_win.txt)
- [readme_tool_linux.txt](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/readme_tool_linux.txt)
- [readme_tool_mac.txt](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/readme_tool_mac.txt)
- [glTFExporter.cs](https://github.com/effekseer/Effekseer/blob/b5700082b49bc5f919610880dafddc90211a9a4e/Dev/Editor/EffekseerCore/Exporter/glTFExporter.cs)

## Runtime, hardware and setup

- **Type** particle effect editor and runtime libraries. Primary language C++ (runtime) and C# (editor).
- **Platforms** Windows, Linux, macOS.
- **Runtime** Editor packages: Windows 7 SP1 or later (D3DCompiler_47.dll may be needed), 64-bit Linux with an OpenGL 3.2 capable environment, macOS 12 or later. Playing effects in an application needs a separate runtime or engine plug-in. The README lists DirectX 9, 11 and 12, Metal, Vulkan, OpenGL, WebGL, Unity, GodotEngine, UnrealEngine, DX Library and Cocos2d-x.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Effects are saved as .efkproj (editable) or .efkefc (packed). The README calls master the 1.8 development branch and says not to use it for production; branches 1.3x to 1.7x are listed. The Recording window can output an effect as images. The editor source includes a glTF exporter (Dev/Editor/EffekseerCore/Exporter/glTFExporter.cs) that writes an 'Effekseer' extension bound to a node index or name.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download the tool package for your OS from the project's releases. Windows: run Tool/Effekseer.exe. Linux: chmod +x Tool/Effekseer Tool/bin/Effekseer if needed, then run Tool/Effekseer. macOS: open Effekseer.dmg. Engine runtimes come from separate repositories (EffekseerForUnity, ForUE, ForGodotEngine, Cocos2d-x, DXLib). The Linux package documents SHA256SUMS and a sigstore attestation check.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | An effect parameter graph authored in the editor, Textures, and models (the tree includes an .mqo to .efkmodel converter) |
| Output | .efkproj and .efkefc effect files, Image output from the Recording window, glTF or GLB carrying an Effekseer extension (exporter source present) |
| Primary | Visual effects |
| Supporting | Game engine |

Skip when the effect is a few emissive materials or a handful of native particles in your target engine; native runtime particles avoid a plug-in and an extra asset format. Consider the existing project toolchain. Complementary tools include [godot](godot.md), [blender](blender.md), [gltf-blender-io](gltf-blender-io.md).

Effekseer is an authoring tool plus runtimes, so a normal glTF from Blender holds no Effekseer effect. The editor's glTF exporter writes a file that lists 'Effekseer' in extensionsUsed and binds an effect to a node, but only an Effekseer-aware loader reads it. The README links runtimes for Unity, Unreal, Godot (the linked repository is named EffekseerForGodot3) and Cocos2d-x and lists WebGL, but names no Three.js adapter and no Godot 4 repository: verify both before committing a target. Keep the socket name in the event manifest and resolve it to a node in the runtime.

- Skip if your runtime is Three.js or Godot 4 and you cannot confirm a maintained Effekseer runtime for it; the pinned README names neither.
- Skip if you need a stable branch from master; the README calls master the development branch.

## Craft notes

- Effects ship as .efkefc or .efkproj plus textures and models, not inside the character's GLB. The one exception is the editor's own glTF exporter, which writes an Effekseer extension that other loaders ignore.
- The Windows readme says the Recording window can output an effect as images (it mentions 2D games). That makes a rendered pass for film from the same effect asset a plausible route; check the output's alpha before compositing.
- Branches 1.3x to 1.7x and master (1.8 WIP) are all listed and the latest GitHub release tag is 1808. Check that the engine plug-in's version matches the editor that saved the effect before you author a library of them.

## Examples

1. **Independent** Open a sample effect from the Sample folder, change node values, press play and save it as .efkefc.
2. **Combined** Proposed handoff: author a thruster glow and a landing dust burst once in Effekseer, trigger them in the engine runtime from the event manifest, and render the same effects as image sequences for the film.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- The editor and runtimes are native binaries; take packages from the project's releases and verify them. The Linux readme documents sha256sum --check and gh attestation verify against the build workflow.
- The source tree includes bundled executables (for example Dev/Cpp/3rdParty/flatbuffers/bin/flatc.exe); build from source only after reviewing them.
- No telemetry statement in the pinned readmes; the code was not audited.

**Software license** MIT (LICENSE, LICENSE_TOOL, LICENSE_RUNTIME_DIRECTX and LICENSE_RUNTIME_VULKAN; Copyright 2011 Effekseer Project). LICENSE_TOOL and LICENSE_RUNTIME_VULKAN append third-party notices (for example Ms-PL, BSD and MIT components)..

**Commercial use** MIT for the project's own code and runtimes allows commercial use; the appended third-party notices carry their own terms. The Windows readme says the bundled sample effects may be used freely when used with Effekseer. Engine plug-ins live in separate repositories with their own licenses, not inspected here.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| branch | 'Please don't use master branch for production.' (README.md) |
| platforms | 'Windows 7 SP1 or later PC'; 'macOS 12 Monterey or later PC' (readme_tool_*.txt) |
| formats | 'extension of .efkproj or .efkefc' (readme_tool_win.txt) |
| gltf | gltf.Add('extensionsUsed', new object[] { 'Effekseer' }) (glTFExporter.cs) |
| runtimes | 'GodotEngine' listed; linked repository 'EffekseerForGodot3' (README.md) |
| license | 'The MIT License (MIT) Copyright (c) 2011 Effekseer Project' (LICENSE) |

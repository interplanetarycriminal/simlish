# Material Maker

Use for building node-based procedural PBR materials and painting 3D models, then exporting texture maps and engine material files for Godot, Unity, Unreal or Blender.

> #164 · Core 3D authoring and rendering · Source Q (world building, V16) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/RodZill4/material-maker)
- Verified 2026-11-30 against default branch `master` at [`842d7e17cdf1`](https://github.com/RodZill4/material-maker/commit/842d7e17cdf1060793b4ae57d70d98f1b7b972a6).
- GitHub reports archive state **false** and a repository push at `2026-11-28T07:16:54Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/RodZill4/material-maker/blob/842d7e17cdf1060793b4ae57d70d98f1b7b972a6/README.md)
- [LICENSE.md](https://github.com/RodZill4/material-maker/blob/842d7e17cdf1060793b4ae57d70d98f1b7b972a6/LICENSE.md)
- [export.rst](https://github.com/RodZill4/material-maker/blob/842d7e17cdf1060793b4ae57d70d98f1b7b972a6/material_maker/doc/export.rst)
- [project.godot](https://github.com/RodZill4/material-maker/blob/842d7e17cdf1060793b4ae57d70d98f1b7b972a6/project.godot)
- [CHANGELOG.md](https://github.com/RodZill4/material-maker/blob/842d7e17cdf1060793b4ae57d70d98f1b7b972a6/CHANGELOG.md)

## Runtime, hardware and setup

- **Type** Desktop procedural texture and 3D painting application (Godot-based). Primary language GDScript.
- **Platforms** Windows, Linux, macOS.
- **Runtime** Prebuilt app from itch.io or Steam (also Scoop, Chocolatey, Homebrew). The project is a Godot game engine project; project.godot lists config feature 4.7 and the changelog records an upgrade to Godot 4.7.2. Latest release 1.8 (2026-10-25). Running the app does not require the engine for your game.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Material nodes have export presets. The Material node's export list at the pinned commit: Blender, GLTF Plane, Godot 3 Spatial, Godot 4 ORM, Godot 4 Standard, Unity 3D, Unity HDRP, Unity URP, Unreal Engine 4 and Unreal Engine 5. A command line export exists.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | No hardware requirements are stated. Materials are evaluated as shaders on the GPU through Godot. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download from itch.io or Steam, or: scoop install material-maker, choco install material-maker, brew install material-maker. Nightly builds from master are available at your own risk.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Node graphs (.ptex files), 3D models for painting, Environment HDRIs, Optional images and brushes |
| Output | PNG or EXR texture maps (albedo, normal, ORM and others), Godot .tres, Unity .mat, a Python script for Unreal 5, a .mm2ue file for Unreal 4, glTF plane export, Animation frames and temporal anti-aliased exports |
| Primary | Texturing |
| Supporting | Procedural geometry, Asset library |

Skip when you need photographic or scanned materials: it generates procedural patterns. Consider [glsl-studies](glsl-studies.md). Complementary tools include [blender](blender.md), [three-js](three-js.md), [godot](godot.md).

Blender export writes images only and the material must be built by hand in the shader editor (the doc suggests Node Wrangler's Principled Texture Setup). For Three.js, map the exported maps yourself and set color spaces: base color is sRGB, normal, roughness, metallic and ORM are data. The documentation page still describes the Godot export as a SpatialMaterial .tres, which is the Godot 3 target; the code lists Godot 4 targets too.

- Skip when you need a ready Blender material file or glTF material graph: Blender export is images only.
- Skip when you cannot check the license of bundled HDRIs and library items you plan to redistribute.

## Craft notes

- Export PNG maps with the channel meaning recorded: normal maps come out in the correct format for the target (OpenGL style for the targets it lists), and ORM packs occlusion, roughness and metallic in one image.
- Seeds and node parameters live in the .ptex file, so keep it as the source and re-export maps after any change instead of editing images.
- Check tiling at the scale you use: textures are generated at a chosen resolution, and a tile that looks fine at 1 meter can repeat visibly across a hillside.

## Examples

1. **Independent** Build a moss and rock material with a Godot 4 export target and bake albedo, normal and ORM maps at 2048.
2. **Combined** Proposed handoff: export maps, load them as Three.js or Godot materials with the color spaces recorded in the manifest, and compare a render of the sphere preview with the runtime.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- A desktop application that opens project files and plugins; .ptex files can contain shader code that runs on your GPU. Open files from untrusted sources only after reading them.
- The repository carries the godotsteam addon for the Steam build.
- No network use was found in the files read for local editing; the Steam build uses Steam services.

**Software license** MIT (LICENSE.md, Copyright 2018-present Rodolphe Suescun and contributors; files are MIT unless otherwise specified)..

**Commercial use** App and node library are MIT unless a file says otherwise. The pinned tree has no per-material license metadata in library/base.json, and the bundled HDRIs have no license text beside them, so confirm those before redistributing renders that show them. Fonts and the godotsteam and GUT addons carry their own license files. Third-party textures you bring in carry your own rights.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "create textures procedurally and paint 3D models" (README.md) |
| license | "files in this repository are licensed under the MIT license" (README.md) |
| godot | config/features=PackedStringArray("4.7") (project.godot) |
| blender | "Material Maker will only generate PNG/EXR images" for Blender (material_maker/doc/export.rst) |
| targets | shader_model exports: Blender, GLTF/Plane, Godot/Godot 3 Spatial, Godot 4 ORM, Godot 4 Standard, Unity 3D, HDRP, URP, Unreal 4, Unreal 5 (addons/material_maker/nodes/material.mmg) |

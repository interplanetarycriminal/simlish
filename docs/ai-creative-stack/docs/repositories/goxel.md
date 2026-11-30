# Goxel

Use for painting stylized voxel models and small scene details by hand, then exporting glTF or GLB, OBJ, PLY, MagicaVoxel, Qubicle or PNG slices.

> #160 · World building and environments · Source Q (world building, V16) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/guillaumechereau/goxel)
- Verified 2026-11-30 against default branch `master` at [`33be5c8ed826`](https://github.com/guillaumechereau/goxel/commit/33be5c8ed826105ab35746f893065e9ef00d3134).
- GitHub reports archive state **false** and a repository push at `2026-07-26T03:18:33Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/guillaumechereau/goxel/blob/33be5c8ed826105ab35746f893065e9ef00d3134/README.md)
- [CHANGELOG.md](https://github.com/guillaumechereau/goxel/blob/33be5c8ed826105ab35746f893065e9ef00d3134/CHANGELOG.md)
- [COPYING](https://github.com/guillaumechereau/goxel/blob/33be5c8ed826105ab35746f893065e9ef00d3134/COPYING)
- [gltf.c](https://github.com/guillaumechereau/goxel/blob/33be5c8ed826105ab35746f893065e9ef00d3134/src/formats/gltf.c)
- [wavefront.c](https://github.com/guillaumechereau/goxel/blob/33be5c8ed826105ab35746f893065e9ef00d3134/src/formats/wavefront.c)

## Runtime, hardware and setup

- **Type** Desktop voxel editor. Primary language C.
- **Platforms** Linux, BSD, Windows, macOS, iOS (App Store), Android (Play Store).
- **Runtime** Prebuilt binaries from the releases page, or scons from source (README). The C99 code, which uses GNU extensions, does not compile with MSVC; on Windows build with msys2. Version 0.15.1 at the pinned commit (latest release v0.15.1, 2024-07-28).
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Per-format export dialogs. glTF export has a simplify option and builds one palette texture; navigation mouse buttons are configurable (0.15.1).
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
| Notes | No hardware requirements are stated. The README lists 24-bit color, layers, marching-cubes rendering and ray tracing. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download a release, or: make release (Linux needs scons, pkg-config, libglfw3-dev, libgtk-3-dev; Windows needs msys2 with mingw packages).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Mouse painting with tools, layers and selections, Import of MagicaVoxel .vox, Qubicle .qb and .qbcl, .gox, OBJ (voxelized), Luanti .mts, .vxl and text files |
| Output | glTF (.gltf) and glTF binary (.glb), OBJ, PLY, MagicaVoxel .vox, Qubicle, .gox, PNG, PNG slices, POV-Ray, plain text (X Y Z RRGGBB) |
| Primary | 3D authoring |
| Supporting | Asset library, Interchange |

Skip when you need smooth surfaces, UV-unwrapped textures or rigging: voxel meshes are blocky with palette colors. Consider [blockbench](blockbench.md). Complementary tools include [blender](blender.md), [three-js](three-js.md).

Voxel data is not a mesh with collision. The glTF exporter meshes voxels (with an optional simplify step) and stores colors in a power-of-two palette texture, so a game collider and the grid size (voxel pitch and origin) must be recorded in the manifest. The README export list is stale: it names obj, ply, png, magica voxel and qubicle but the code registers gltf and glb as well.

- Skip when you need voxel collision or a voxel-aware runtime: only meshes and voxel files are exported, with no collider.
- Skip when you need the C build on MSVC: it is not supported.

## Craft notes

- Choose the voxel pitch before painting and write it down: export has no unit, so 16 voxels might mean 16 cm or 1.6 m only in your manifest.
- Export to GLB for a runtime, and turn on simplify to cut triangles; all colors share one palette image sized to the next power of two (minimum 16).
- Use .vox or .gox as the editable source and treat the GLB as a build output; re-export after every edit rather than hand-editing the mesh.

## Examples

1. **Independent** Paint a 32 by 32 voxel castle wall with a doorway and export castle.glb with simplify on.
2. **Combined** Proposed handoff: keep the .gox source, export GLB, record voxel pitch and origin in the manifest, and add a hand-made box collider in the runtime.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Desktop application that reads and writes model files; an import of a voxel file from an unknown source is parsed by C code, so keep it up to date and open untrusted files in a disposable session.
- Has very basic scripting support (changelog 0.12.0); do not run scripts you did not read.
- No network use was found in the files read. Mobile builds go through app stores.

**Software license** GPL-3.0 (COPYING is GPLv3; README: a commercial license is available on request)..

**Commercial use** The program is GPL-3.0; models you make are yours in the usual way for editor output, but the README does not say so, so confirm if it matters. The author offers a separate commercial license for using the code. Contributors sign a CLA so a mobile build can use another license.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "create voxel graphics (3D images formed of cubes)" (README.md) |
| readme_exports | "Export to obj, pyl, png, magica voxel, qubicle." (README.md Features) |
| gltf | FILE_FORMAT_REGISTER(glb, .exts = {"*.glb"}, .export_func = export_as_glb) (src/formats/gltf.c) |
| license | "Goxel is released under the GNU GPL3" (README.md Licence section) |
| release | "## [0.15.1] - 2024-07-28" (CHANGELOG.md) |

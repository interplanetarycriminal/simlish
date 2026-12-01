# PSK/PSA

Use for moving skeletal meshes and animation sequences between Blender and Unreal pipelines that read PSK and PSA files.

> #100 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/DarklightGames/io_scene_psk_psa)
- Verified 2026-11-30 against default branch `master` at [`27558f40118d`](https://github.com/DarklightGames/io_scene_psk_psa/commit/27558f40118d0df7f81340ec39360a3718ad6f79).
- GitHub reports archive state **false** and a repository push at `2026-11-12T23:21:40Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/DarklightGames/io_scene_psk_psa/blob/27558f40118d0df7f81340ec39360a3718ad6f79/README.md)
- [pyproject.toml](https://github.com/DarklightGames/io_scene_psk_psa/blob/27558f40118d0df7f81340ec39360a3718ad6f79/pyproject.toml)
- [blender_manifest.toml](https://github.com/DarklightGames/io_scene_psk_psa/blob/27558f40118d0df7f81340ec39360a3718ad6f79/io_scene_psk_psa/blender_manifest.toml)
- [COPYING](https://github.com/DarklightGames/io_scene_psk_psa/blob/27558f40118d0df7f81340ec39360a3718ad6f79/COPYING)

## Runtime, hardware and setup

- **Type** Blender extension (importer and exporter). Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender 5.0.0 or later (blender_manifest.toml, version 9.1.3). The project tests against Blender 5.0, 5.1, 5.2 and 5.3. Bundled wheel psk-psa-py 0.0.4. The README sends Blender 4.2 and later users to the Extensions platform, but the manifest minimum is 5.0, so 4.2 to 4.5 fall between the README and the legacy table.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** File > Import or Export > Unreal PSK or PSA. The README recommends Collection Exporters for repeatable exports. Bone collections can be excluded from export, materials can be reordered and renamed, and PSA sequences come from actions, timeline or pose markers, or NLA strips.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Blender 5.0 or later: Preferences > Get Extensions, search for the PSK/PSA extension, or install the extension zip. Older Blender: use the legacy table in the README (4.1 uses 7.0.0, 4.0 uses 6.2.1, 3.4 to 3.6 use 5.0.6, 2.93 to 3.3 use 4.3.0).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Armature and mesh objects, actions, PSK, PSKX and PSA files for import |
| Output | PSK mesh files, PSA animation files, Actions created from imported PSA sequences |
| Primary | Interchange |
| Supporting | Animation, Rigging |

Skip when the target is Godot, the web or a recent Unreal project that imports FBX or glTF: this format has no PBR material data and a smaller feature set. Consider [gltf-blender-io](gltf-blender-io.md). Complementary tools include [blender](blender.md), [unreal-engine](unreal-engine.md).

Use it only when the target pipeline reads PSK and PSA. For a modern Unreal import or a web or Godot target, FBX or glTF is the usual route. PSKX extras (normals, extra UV channels, vertex colors, shape keys) and scale keys are import only.

- Skip when you rely on custom split normals: the PSK format uses smoothing groups, so custom normals are ignored on export. Use sharp edges and Edge Split.
- Skip on Blender 4.2 to 4.5 with this version: its manifest needs 5.0 and the README's legacy table stops at 4.1, so look for a release built for your Blender before relying on it.

## Craft notes

- PSK has no unit system. Match the Blender scene unit scale to the game, or use the importer's Scale value, and keep the same scale on export.
- PSK shading comes from smoothing groups, not vertex normals, and UE Viewer exports do not rebuild them, so imported normals may need manual fixes.
- PSA export can be driven by actions, timeline markers, pose markers or NLA strips, and bone collections let you leave IK controllers out of the file. Importing a PSA creates actions but does not assign them to the armature.

## Examples

1. **Independent** Export a skinned character mesh as PSK and its idle and walk actions as one PSA from a collection exporter, then re-import both to check bone names and scale.
2. **Combined** Proposed handoff: finish deformation tests in Blender, export PSK and PSA for a PSK-based Unreal pipeline, and run the engine's own import and animation checks.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Reads and writes files on disk only (manifest permission: files). It bundles one wheel (psk_psa_py, 16 KB).
- Imported PSK files are untrusted input, as with any importer; check scale before trusting an import.
- No network permission is declared in the manifest.

**Software license** GPL-3.0-or-later (pyproject.toml, blender_manifest.toml); COPYING is the GPL version 3 text.

**Commercial use** GPL-3.0 for the add-on. PSK and PSA files are an Unreal-era format; rights to meshes and animations you export are yours or your source's. Unreal Engine's own license is separate.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| minimum | blender_version_min = "5.0.0" (io_scene_psk_psa/blender_manifest.toml) |
| pskx | 'Non-standard model data (.pskx) is supported for import only' (README.md) |
| releases | latest GitHub release tag is 7.1.0 (2024-07-18); manifest version is 9.1.3 |

# Ucupaint

Use for building editable layered materials in Blender (image, procedural and mask layers per channel) and baking the channels to images for delivery.

> #93 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/ucupumar/ucupaint)
- Verified 2026-11-30 against default branch `master` at [`64f829b1eef4`](https://github.com/ucupumar/ucupaint/commit/64f829b1eef4b1ef640f6d5eff42646ba37e81a8).
- GitHub reports archive state **false** and a repository push at `2026-11-27T13:19:10Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/ucupumar/ucupaint/blob/64f829b1eef4b1ef640f6d5eff42646ba37e81a8/README.md)
- [blender_manifest.toml](https://github.com/ucupumar/ucupaint/blob/64f829b1eef4b1ef640f6d5eff42646ba37e81a8/blender_manifest.toml)
- [__init__.py](https://github.com/ucupumar/ucupaint/blob/64f829b1eef4b1ef640f6d5eff42646ba37e81a8/__init__.py)
- [COPYING](https://github.com/ucupumar/ucupaint/blob/64f829b1eef4b1ef640f6d5eff42646ba37e81a8/COPYING)
- [Bake.py](https://github.com/ucupumar/ucupaint/blob/64f829b1eef4b1ef640f6d5eff42646ba37e81a8/Bake.py)

## Runtime, hardware and setup

- **Type** Blender add-on and extension. Primary language Python.
- **Platforms** Unverified.
- **Runtime** The extension build needs Blender 4.2.0 or later (blender_manifest.toml). bl_info says 2.80 and the README says all official versions from 2.76, with some features only on newer Blender. No maximum is declared. Version 3.0.2 (released 2026-11-16).
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Sidebar tab Ucupaint in the 3D View or Node Editor. Bake channels to images, or use Bake Targets to define the images a bake writes. An update checker is in the add-on preferences.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Blender 4.2+: Preferences > Get Extensions, search Ucupaint. Older Blender: download the zip that matches your version from the Releases page and install it (README). The extension build has no branch selection.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A mesh or other material object with UVs, Image, procedural and mask layers |
| Output | Layered Ucupaint node groups in the material, Baked channel images, Optional vertex-color bakes |
| Primary | Texturing |
| Supporting | — |

Skip when you only need one baked set of maps and no later edits: native Blender nodes and a bake are fewer moving parts. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [uvgami](uvgami.md), [material-combiner](material-combiner.md), [dream-textures](dream-textures.md), [gltf-blender-io](gltf-blender-io.md).

Layers are material nodes and do not export. Bake each channel to an image first, keep data maps Non-Color, and then export through the glTF exporter.

- Skip handing a .blend to someone without the add-on and expecting to edit the layers: the layer groups are its own nodes.
- Skip for a pipeline that cannot take an update checker: the manifest declares network use for updates and branch changes.

## Craft notes

- The layer stack is evaluated by nodes, so it renders in Eevee and Cycles but no engine reads it. Bake channels to images (Bake channels to Image, or Bake Ucupaint node with bake targets) before export.
- Transfer Layer UV re-bakes layers into another UV map and the tool says it takes quite some time. Settle UVs first, because a transfer resamples the image.
- Version 3.0.2 is recent (released 2026-11-16, last push 2026-11-27), so it is the best maintained of the texture add-ons in this area.

## Examples

1. **Independent** Add a Ucupaint node to a cloak material, paint a base color and a roughness layer with a mask, then bake the channels to 2048 px images.
2. **Combined** Proposed handoff: unwrap with UVgami, layer in Ucupaint, bake channels, then pack the finished maps with Material Combiner or an atlas tool.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- The manifest declares two permissions: files (load and save images) and network (update the add-on and change branch).
- addon_updater and addon_updater_ops can download and install new add-on code; the preferences include an auto-check setting. Turn it off for a pinned install.
- Contacts GitHub when the updater checks for versions. The wiki and Discord links are links only.

**Software license** GPL-3.0-or-later (blender_manifest.toml); COPYING is the GPL version 3 text.

**Commercial use** GPL-3.0 for the code. The bundled lib.blend files (7.5 MB) and icons have no separate terms stated; textures you paint are your own.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| extension_minimum | blender_version_min = "4.2.0" (blender_manifest.toml) |
| readme_range | 'all official versions of Blender starting from Blender 2.76' (README.md) |
| permissions | network = "Access to the network to update addon and change branch" (blender_manifest.toml) |

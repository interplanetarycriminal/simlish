# Material Combiner

Use for merging many materials and their textures into one atlas, with remapped UVs, to cut material slots and draw calls on models headed for a game engine.

> #94 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/Grim-es/material-combiner-addon)
- Verified 2026-11-30 against default branch `master` at [`eed9ca25baff`](https://github.com/Grim-es/material-combiner-addon/commit/eed9ca25baffe5463bdd6104360fcd9f6e32ba15).
- GitHub reports archive state **false** and a repository push at `2025-11-17T23:24:32Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/README.md)
- [__init__.py](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/__init__.py)
- [LICENSE](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/LICENSE)
- [pyproject.toml](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/pyproject.toml)
- [get_pillow.py](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/operators/get_pillow.py)
- [combiner_ops.py](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/operators/combiner/combiner_ops.py)
- [extend_types.py](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/extend_types.py)
- [materials.py](https://github.com/Grim-es/material-combiner-addon/blob/eed9ca25baffe5463bdd6104360fcd9f6e32ba15/utils/materials.py)

## Runtime, hardware and setup

- **Type** Blender add-on. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender; bl_info says 2.80.0 and the README instructions still mention User Preferences. No maximum is declared. pyproject targets Python 3.11. Needs Pillow, which the add-on tries to install itself with pip. Master is version 2.1.3.0 (2025-11-17); the latest release is 2.1.2.9 (2023-11-20).
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Tick the materials to include, set the size for materials without an image (default 32 px), pick atlas size mode (PO2, QUAD and others), gaps, and 'Atlas PBR Maps' (smc_include_extra_textures, default on), then Save atlas to.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download the master zip (the README says not the release source zip), install it in Blender, enable it, then open N panel > MatCombiner. If Pillow is missing, the panel offers an install button that runs pip.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Meshes whose materials use Principled, Diffuse, Specular, Emission, MToon or XPS shaders, Unpacked image textures |
| Output | An albedo atlas image, Optional separate atlases for metallic, roughness, specular, normal and emission, A combined material and remapped UVs on the meshes |
| Primary | Texturing |
| Supporting | UV unwrapping |

Skip when the atlas must hold transparent or alpha-blended regions you cannot test: no alpha or opacity mapping was found in utils/materials.py, so a cloak with its own blend mode should stay a separate material. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [ucupaint](ucupaint.md), [uvgami](uvgami.md), [gltf-blender-io](gltf-blender-io.md).

Run it last, on a validated texture set, and compare the result in the target engine. The README and the code disagree about multi-map atlases; test the output for each channel you ship.

- Skip when textures are packed in the .blend and you will not unpack them first: the README lists this as a cause of materials being merged without an atlas.
- Skip on a non-English Blender UI unless you rename nodes: node names are matched in English (README known issues).

## Craft notes

- The README says multi-map atlases and UV packing are not implemented in newer versions, but the pinned code has an 'Atlas PBR Maps' option, on by default, that builds separate metallic, roughness, specular, normal and emission atlases. Test each channel; do not trust either statement.
- It supports Principled, Diffuse, Specular, Emission, MToon and XPS shaders and finds nodes by English name. Anything else, or renamed nodes, makes it merge materials without making an atlas.
- Objects that already share one material and texture are not atlased again. Atlas size can be power of two or square, and a material with no image gets a flat color block of the size you set.

## Examples

1. **Independent** Select a character's four body materials, set the atlas to power of two and Save atlas to a texture folder, then compare the albedo and normal atlases with the source maps.
2. **Combined** Proposed handoff: bake channels from Ucupaint, combine compatible materials here, then export a GLB and count material sections in the target engine.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Installs Pillow with pip at run time and ships a 1.9 MB get-pip.py that it can run when pip is missing (operators/get_pillow.py, operators/get-pip.py). It reaches the network and changes Blender's Python.
- Bundles addon_updater modules that check for new versions over the network.
- Network access for the Pillow install and the update checker only; no other network use was found in the files read.

**Software license** GPL-3.0 (LICENSE file). The module docstring in __init__.py carries an MIT notice (Copyright (c) 2018 shotariya), so the pinned tree states two licenses..

**Commercial use** The repository states both GPL-3.0 (LICENSE) and MIT (source docstring); GitHub reports GPL-3.0. Settle which applies before redistributing the code. Atlases you generate are your own output.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| multi_map | 'Not implemented in newer versions / Supported in version 2.0.3.3' (README.md) |
| code | smc_include_extra_textures 'Atlas PBR Maps', default=True (extend_types.py) |
| license | GPL v3 text in LICENSE; MIT notice in the __init__.py docstring |

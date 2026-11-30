# UVgami

Use for automatic UV unwrapping of finished topology, hard-surface or organic, with seam restrictions, symmetry, packing and per-part control.

> #95 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/danielboxer/UVgami)
- Verified 2026-11-30 against default branch `master` at [`6f27f002b202`](https://github.com/danielboxer/UVgami/commit/6f27f002b202489de12ee79043a1cba8a1408e60).
- GitHub reports archive state **false** and a repository push at `2026-11-23T01:04:07Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/danielboxer/UVgami/blob/6f27f002b202489de12ee79043a1cba8a1408e60/README.md)
- [blender_manifest.toml](https://github.com/danielboxer/UVgami/blob/6f27f002b202489de12ee79043a1cba8a1408e60/blender_manifest.toml)
- [CHANGELOG.md](https://github.com/danielboxer/UVgami/blob/6f27f002b202489de12ee79043a1cba8a1408e60/CHANGELOG.md)
- [LICENSE](https://github.com/danielboxer/UVgami/blob/6f27f002b202489de12ee79043a1cba8a1408e60/LICENSE)
- [install.py](https://github.com/danielboxer/UVgami/blob/6f27f002b202489de12ee79043a1cba8a1408e60/src/engines/partuv/install.py)
- [venv_commands.py](https://github.com/danielboxer/UVgami/blob/6f27f002b202489de12ee79043a1cba8a1408e60/src/engines/partuv/partfield/venv_commands.py)
- [download.py](https://github.com/danielboxer/UVgami/blob/6f27f002b202489de12ee79043a1cba8a1408e60/src/engines/download.py)

## Runtime, hardware and setup

- **Type** Blender extension with downloadable unwrap engines. Primary language Python.
- **Platforms** Windows x64, Windows arm64, Linux x64, macOS arm64.
- **Runtime** Blender 4.3.0 or later (blender_manifest.toml 2.5.0; no maximum). The engine binaries are not in the add-on zip: press Download Engine in the N panel. PartUV's AI segmentation also builds a Python 3.11 virtual environment with uv and installs CUDA PyTorch 2.3.0.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Modes: Auto (default since 2.3.0, picks hard surface or organic per part), hard surface, organic. Options include proxy, symmetry, keep quads, seam restrictions, seams on material borders, plan mode for part edits, pack after unwrap (default on) and a 60 minute timeout.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA GPU, for PartUV AI segmentation only; OptCuts and xatlas run on the CPU |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | OptCuts engine about 3 MB and PartUV engine about 2 MB (install.py); the AI segmentation model and its environment are a separate download |
| CPU fallback | OptCuts and xatlas are the CPU engines; PartUV's geometric and tree segmentation are offered in the engine without the NVIDIA model |
| Training versus inference | Not documented |
| Weights | PartField checkpoint, downloaded by the add-on's AI segmentation button (Downloaded from inside the add-on; gating not checked) |
| Weights size | Not documented |
| Notes | The README names three engines. macOS has no AI segmentation (no NVIDIA GPU). |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download UVgami.zip from the latest release, drag it into Blender, then press Download Engine in the N panel. Optional update repository: https://uvgami.com/index.json added in Blender (README).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A mesh with final topology, exported to the engine as OBJ, Optional seam restrictions and weights |
| Output | UV islands written back to the mesh, Packed UVs |
| Primary | UV unwrapping |
| Supporting | — |

Skip when commercial work would use PartUV AI segmentation: the README says it cannot be used commercially. Use OptCuts, xatlas or PartUV's geometric or tree modes, and read their terms. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [ucupaint](ucupaint.md), [material-combiner](material-combiner.md).

Unwrap after topology is frozen. If topology changes, unwrap again and transfer any painted layers with a re-bake. Pair with an atlas tool only after checking island padding and texel density.

- Skip on an offline build machine until the engine is installed: the add-on zip does not contain the unwrap engines.
- Skip when topology is still changing: UVs are produced for the mesh sent to the engine, and edits afterward invalidate them.

## Craft notes

- Auto mode picks hard surface or organic for each part, which suits a character with armor, cloth and skin in one object. Plan mode (2.5.0) lets you change a part's mode and edit segmentation regions by hand.
- Seams on material borders (2.5.0) puts seams where materials change, which keeps an atlas or layered-material region on its own island.
- Pack after unwrap defaults on, autosave defaults off and timeout is 60 minutes (2.0.0 breaking changes). Check island padding and texel density after packing; the add-on does not promise a target density.

## Examples

1. **Independent** Download the xatlas engine, unwrap a retopologized cape in Auto mode with seams on material borders, and inspect the islands in the UV editor.
2. **Combined** Proposed handoff: unwrap in UVgami, paint layers in Ucupaint, bake channels, then run the catalogue's UV and material checks on the export.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Downloads engine executables from uvgami.com at run time. install.py lists SHA-256 values for the PartUV archives; check the same for each engine you use.
- PartUV AI segmentation creates a virtual environment with uv and installs CUDA PyTorch 2.3.0 and torch-scatter from pytorch.org and data.pyg.org, plus a checkpoint.
- Runs engine processes on OBJ copies of your mesh. The manifest declares files (import and export OBJ) and network (download the engines).
- The manifest declares network use only to download engines. The web unwrapper at uvgami.com is a separate product; this add-on's unwrap runs locally.

**Software license** Add-on GPL-3.0-or-later (LICENSE, blender_manifest.toml). Engine binaries: UVgami Engine License at uvgami.com/engine/LICENSE.txt, not read here; the README says they are free to use, including commercially, when you unwrap with the add-on. OptCuts, xatlas and PartUV carry their own upstream licenses, not inspected..

**Model license** Non-commercial only (NVIDIA license), per the README: PartUV AI segmentation cannot be used commercially.

**Commercial use** The add-on code is GPL-3.0. Commercial use of the engine binaries is allowed by the README when unwrapping with the add-on. The PartUV AI segmentation model is non-commercial only, so do not use that mode on paid work. Read the engine license text before relying on any of this.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| commercial | 'PartUV AI segmentation can't be used commercially (NVIDIA license)' (README.md) |
| minimum | blender_version_min = "4.3.0" (blender_manifest.toml) |
| gpu | 'Needs an NVIDIA GPU' (src/engines/partuv/partfield/__init__.py) |

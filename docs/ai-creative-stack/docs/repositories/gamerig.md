# GameRig

Use for generating game-engine friendly control rigs from Rigify metarigs, with the deformation bones in one hierarchy, no deformation scaling and no bendy bones.

> #111 · Blender technical artistry · Source M (character studio, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/Arminando/GameRig)
- Verified 2026-11-30 against default branch `main` at [`f5529583aae7`](https://github.com/Arminando/GameRig/commit/f5529583aae75c304f70cc258a341fa1e51cea6b).
- GitHub reports archive state **false** and a repository push at `2026-02-26T13:54:29Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/Arminando/GameRig/blob/f5529583aae75c304f70cc258a341fa1e51cea6b/README.md)
- [LICENSE.txt](https://github.com/Arminando/GameRig/blob/f5529583aae75c304f70cc258a341fa1e51cea6b/LICENSE.txt)
- [__init__.py](https://github.com/Arminando/GameRig/blob/f5529583aae75c304f70cc258a341fa1e51cea6b/__init__.py)
- [gamerig_generate.py](https://github.com/Arminando/GameRig/blob/f5529583aae75c304f70cc258a341fa1e51cea6b/gamerig_generate.py)
- [ui.py](https://github.com/Arminando/GameRig/blob/f5529583aae75c304f70cc258a341fa1e51cea6b/ui.py)

## Runtime, hardware and setup

- **Type** Blender add-on (Rigify feature set). Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender with the Rigify add-on enabled. The README says the current version was developed for Blender 4.5.4 LTS and 5.0, and that other versions might work but need testing. The add-on's rigify_info declares version 2.1.0 and blender (4, 5, 4).
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Build a metarig as with Rigify, using only rig types with the 'game.' prefix, or build a normal Rigify metarig and press Generate GameRig instead of Generate Rig (v2.0 and later convert the rig types and show upgrade buttons for older game types and the old face rig). Scaling on deformation bones is disabled by default.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download the latest release zip from the GitHub releases page (latest tag v2.1). In Blender: Edit > Preferences > Add-ons, enable Rigify, then Install Feature Set From File... and pick the zip.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A Rigify metarig armature using game.* rig types, A character mesh to bind |
| Output | A generated rig armature with controls and a single-hierarchy DEF- deformation skeleton |
| Primary | Rigging |
| Supporting | Animation |

Skip when only a film render needs the rig and deformation fidelity matters more than a clean export skeleton; plain Rigify or BlenRig fits better. Consider [blenrig](blenrig.md), [unirig](unirig.md). Complementary tools include [blender](blender.md), [gltf-blender-io](gltf-blender-io.md), [godot](godot.md), [three-js](three-js.md), [blender-mcp](blender-mcp.md), [rokoko-studio-live](rokoko-studio-live.md).

GameRig subclasses Rigify's Generator and overrides name-mangled private methods (root creation, bone renaming, transform locking), so it depends on Rigify internals; the README says Rigify updates often and can break it. It builds the control rig only: weights are still your job, and the export step is Blender's glTF exporter with deformation bones only, checked for one root.

- Skip if your Blender is outside 4.5.4 and 5.0 and you cannot test it; the README says other versions need further testing, and this catalogue pins Blender 5.2.2.
- Skip if you want automatic skeleton placement from a mesh; this takes a hand-placed metarig.

## Craft notes

- It fixes three Rigify problems for games (README): deformation bones are not in one hierarchy, so extra bones export and Unreal complains about several root bones; deformation bones are scaled; bendy bones deform. GameRig gives one hierarchy, no deform scaling by default and no bendy bones.
- Since v2.0 you do not need to pick game.* types by hand: press Generate GameRig and the types are converted. Edit the game-specific type properties on the converted metarig afterward.
- The author states the maintenance risk: Rigify changes often. After any Blender upgrade, generate a known metarig and compare the bone list with the previous export before trusting it.

## Examples

1. **Independent** Enable Rigify, install GameRig 2.1 as a feature set, build a human metarig, press Generate GameRig and export only the deformation bones.
2. **Combined** Proposed handoff: generate the armored character's rig with GameRig, add four socket empties parented to named bones, export with Blender's glTF exporter with deformation bones only, and check for one root.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- A Python add-on with Blender's full user rights; read it before enabling, as with any add-on.
- No network calls in the generation and UI files read.
- Local only; no telemetry in the generation and UI code read.

**Software license** GPL-2.0 (LICENSE.txt, GNU General Public License version 2).

**Commercial use** The GitHub description says it can be used for personal and commercial projects. GPL-2.0 obligations apply if you redistribute or modify the add-on itself; no statement about generated rigs was found in the pinned tree.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| runtime_requirements | 'developed for use with Blender 4.5.4 LTS and 5.0' (README.md); 'blender': (4, 5, 4) (__init__.py) |
| differences | 'Deformation bones are scaled.' and 'Bendy bones are used for deformation.' (README.md) |
| usage | 'press the Generate GameRig button instead of Generate Rig' (README.md) |
| maintenance | 'Rigify updates, and it often does' (README.md) |
| license | GNU GENERAL PUBLIC LICENSE Version 2, June 1991 (LICENSE.txt) |

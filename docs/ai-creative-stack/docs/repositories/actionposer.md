# ActionPoser

Use for building pose and corrective rigs on an existing armature from authored actions that action constraints play as a control bone or property moves.

> #91 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/Arminando/ActionPoser)
- Verified 2026-11-30 against default branch `main` at [`b26a7e846ce9`](https://github.com/Arminando/ActionPoser/commit/b26a7e846ce9ac98d3d6f911597f4681cb7de41b).
- GitHub reports archive state **false** and a repository push at `2026-03-07T08:19:39Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/Arminando/ActionPoser/blob/b26a7e846ce9ac98d3d6f911597f4681cb7de41b/README.md)
- [__init__.py](https://github.com/Arminando/ActionPoser/blob/b26a7e846ce9ac98d3d6f911597f4681cb7de41b/__init__.py)
- [LICENSE.txt](https://github.com/Arminando/ActionPoser/blob/b26a7e846ce9ac98d3d6f911597f4681cb7de41b/LICENSE.txt)
- [operators.py](https://github.com/Arminando/ActionPoser/blob/b26a7e846ce9ac98d3d6f911597f4681cb7de41b/operators.py)

## Runtime, hardware and setup

- **Type** Blender add-on. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender. bl_info minimum is 3.1.0; no maximum is declared and the README names no versions. Latest release v.1.0.1 (2022-11-06); the last commit is 2026-03-07.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Pose list (Execute rebuilds everything, Purge removes all poses), Poses (type Pose, driven by a Bone transform or a single-value property data path, with Min and Max), Action (start and end frame, Edit Action) and Bones lists.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
The README has no install steps. The repository root is the add-on package; bl_info places the panel at Side Panel (N) > Rig Tools.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | An armature with control and deform bones, One authored action per pose |
| Output | Action constraints on pose bones that evaluate live in Blender |
| Primary | Rigging |
| Supporting | Animation |

Skip when the engine rig must keep these controls alive at run time: the setup is Blender action constraints, and an engine only sees baked keys unless it rebuilds the controls. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [unirig](unirig.md), [animaide](animaide.md), [gltf-blender-io](gltf-blender-io.md), [springbones](springbones.md).

Works on an armature that already exists; it does not make the skeleton. Constraints do not reach glTF, so bake deform bones with Visual Keying before export.

- Skip when the character has no corrective or finger-curl needs: direct keyframes on deform bones are simpler and need no add-on.
- Skip pressing Execute on a rig with hand-made action constraints you want to keep: it purges all existing poses and rebuilds.

## Craft notes

- Each pose is an action played between its start and end frame as the driver (a bone channel or a property) moves from Min to Max. This is how finger curls, twist helpers and shoulder correctives are authored from poses.
- Edit Action resets the armature to hide transforms that are not in the action, so you author only the pose's bones. Press it again to restore the state.
- Property drivers take a data path to a single value, not a vector. Create one pose per channel.

## Examples

1. **Independent** Author a fist action, add a Pose driven by a control bone's rotation range and press Execute.
2. **Combined** Proposed handoff: drive corrective actions from control bones, bake the deform bones with Visual Keying, then export a GLB.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Execute purges all existing poses and rebuilds them. Keep a .blend copy before using it on a finished rig.
- Only README.md, __init__.py and operators.py were read; the add-on imports its own modules and bpy.
- No network use is documented in the README.

**Software license** GPL-2.0 (LICENSE.txt is the GNU GPL version 2 text; source files read carry no header, so 'or later' is not stated for this code).

**Commercial use** GPL-2.0 applies to the add-on code. Rigs you build with it are your own scenes; the README states nothing about them.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| declared | bl_info 'blender': (3, 1, 0) (__init__.py) |
| scope | 'Currently only the Pose type is supported' (README.md) |
| purge | 'Execute - purges all existing poses and builds everything' (README.md) |

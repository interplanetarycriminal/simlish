# BlenRig

Use for building a feature-film-quality biped body and face rig, with guided fitting and weighting, for expressive film characters in Blender 5.0 or later.

> #112 · Blender technical artistry · Source M (character studio, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/jpbouza/BlenRig)
- Verified 2026-11-30 against default branch `master` at [`24ef3de6edd7`](https://github.com/jpbouza/BlenRig/commit/24ef3de6edd78f8356369398e60c33214d59d66a).
- GitHub reports archive state **false** and a repository push at `2026-11-16T02:19:43Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [readme.rst](https://github.com/jpbouza/BlenRig/blob/24ef3de6edd78f8356369398e60c33214d59d66a/readme.rst)
- [LICENSE](https://github.com/jpbouza/BlenRig/blob/24ef3de6edd78f8356369398e60c33214d59d66a/LICENSE)
- [__init__.py](https://github.com/jpbouza/BlenRig/blob/24ef3de6edd78f8356369398e60c33214d59d66a/__init__.py)
- [ops_baking.py](https://github.com/jpbouza/BlenRig/blob/24ef3de6edd78f8356369398e60c33214d59d66a/ops_baking.py)
- [rigging_and_baking.py](https://github.com/jpbouza/BlenRig/blob/24ef3de6edd78f8356369398e60c33214d59d66a/ui/panels/rigging_and_baking.py)

## Runtime, hardware and setup

- **Type** Blender add-on (rigging system). Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender 5.0 or later: bl_info declares 'BlenRig 6', version (5, 0, 0) and blender (5, 0, 0), and the readme heading reads 'BlenRig 6 (Beta) ... for Blender 5.0+'. Biped characters only.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Add the BlenRig armature, then run the Automated Rigging Guides in the Rigging Assistant (N panel): reproportion, data transfer, mesh deform, lattices, actions, weights, rig settings and shape keys. The Rigging and Baking panel has Bake All and Bake Armature, and blenrig.mesh_pose_baker bakes the current pose to the mesh. v5.0.0 added MOCAP compatibility properties on limbs, which disable simultaneous IK and FK by default.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
The pinned readme gives no install steps. The latest release is tagged 6_v5_0_0. Install it as a Blender add-on; the rig then appears under Add > Armature.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A biped character mesh, The bundled rigged weight-transfer meshes, used for automatic weighting |
| Output | A BlenRig armature with body and facial rig, a Mesh Deform cage and lattices, A baked pose on the armature or the mesh (baker operators) |
| Primary | Rigging |
| Supporting | Facial animation, Animation |

Skip when the character is not a biped, or when the delivery is a light real-time asset; the readme says only biped characters are supported. Consider [gamerig](gamerig.md), [unirig](unirig.md). Complementary tools include [blender](blender.md), [blender-mcp](blender-mcp.md), [freemocap](freemocap.md), [rokoko-studio-live](rokoko-studio-live.md), [gltf-blender-io](gltf-blender-io.md).

The facial and body deformation relies on a Mesh Deform cage, lattices and corrective actions. glTF carries skin, morph targets and node animation, not deformer modifiers, so a game export needs a bake or a different rig; keep the BlenRig file as the film render source. Only a biped preset exists ('more presets will be supported in the future').

- Skip if you are on Blender 4.x or earlier: the pinned add-on needs 5.0 and the changelog says Blender 3 and prior are no longer supported.
- Skip if you need a stable release: the readme title says Beta.

## Craft notes

- Rigging is a guided, step-by-step process (a Rigging Assistant with separate guides for reproportion, data transfer, mesh deform, lattices, actions, weights, rig settings and shape keys), not a one-click rig. Budget time per character.
- The readme contradicts itself on versions: its heading says Blender 5.0+, its introduction says 3.1+ families, and its changelog drops Blender 3. The code's bl_info says 5.0.0. Trust bl_info.
- v5.0.0 moved most rig properties from animation bones to properties bones and added MOCAP compatibility properties on limbs, which matters when you retarget captured motion onto the rig.

## Examples

1. **Independent** Add the BlenRig armature to a scene with a biped model, run the Reproportion guide, then the Weights guide, and pose the result.
2. **Combined** Proposed handoff: rig a human-proportioned film character with BlenRig, retarget a cleaned FreeMoCap or Rokoko take onto it, and bake to an armature before any real-time export.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- A Python add-on with Blender's full user rights; the tree also commits compiled .pyc files (shape_Keys/__pycache__) that cannot be reviewed as source.
- Ships a 3.8 MB .blend (blenrig_biped.blend); keep Blender's auto-run of Python scripts off when opening any .blend.
- Local only; no network or telemetry code in the init and baking files read.

**Software license** GPL-3.0 (LICENSE file); the file headers state GNU GPL version 2 or later..

**Commercial use** GPL-3.0 governs redistributing or modifying the add-on itself; no statement about generated rigs was found in the pinned tree. The readme advertises a separate paid skeleton character on Blender Market ('Fredegund'), a different product with its own terms.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| runtime_requirements | 'version': (5,0,0), 'blender': (5, 00, 0) (__init__.py); 'Updated everything to work on Blender 5+' (readme.rst) |
| scope | 'The current version only supports Biped characters' (readme.rst) |
| version_conflict | 'Blender 3 and prior are not supported anymore' (readme.rst) |
| mocap | 'Added MOCAP Compatibility properties to limbs.' (readme.rst) |
| baking | bl_description 'Bake current pose to armature' and 'Bake current pose to mesh' (ops_baking.py) |
| license | GNU GENERAL PUBLIC LICENSE Version 3 (LICENSE); 'version 2 of the License, or (at your option) any later version' (__init__.py) |

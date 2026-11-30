# glTF-Blender-IO

Use for exporting a Blender character to glTF 2.0 or GLB with skin, morph targets, named animations and a node hierarchy, and for importing a GLB back to check it.

> #117 · Core 3D authoring and rendering · Source M (character studio, V10) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/KhronosGroup/glTF-Blender-IO)
- Verified 2026-11-30 against default branch `main` at [`620515ef37b8`](https://github.com/KhronosGroup/glTF-Blender-IO/commit/620515ef37b8f420b71b37fd8f4140637eb2b176).
- GitHub reports archive state **false** and a repository push at `2026-11-26T16:40:23Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/KhronosGroup/glTF-Blender-IO/blob/620515ef37b8f420b71b37fd8f4140637eb2b176/README.md)
- [LICENSE.txt](https://github.com/KhronosGroup/glTF-Blender-IO/blob/620515ef37b8f420b71b37fd8f4140637eb2b176/LICENSE.txt)
- [__init__.py](https://github.com/KhronosGroup/glTF-Blender-IO/blob/620515ef37b8f420b71b37fd8f4140637eb2b176/addons/io_scene_gltf2/__init__.py)
- [nodes.py](https://github.com/KhronosGroup/glTF-Blender-IO/blob/620515ef37b8f420b71b37fd8f4140637eb2b176/addons/io_scene_gltf2/blender/exp/nodes.py)
- [animations.py](https://github.com/KhronosGroup/glTF-Blender-IO/blob/620515ef37b8f420b71b37fd8f4140637eb2b176/addons/io_scene_gltf2/blender/exp/animation/animations.py)

## Runtime, hardware and setup

- **Type** Blender add-on (bundled glTF 2.0 importer and exporter). Primary language Python.
- **Platforms** Unverified.
- **Runtime** Bundled with Blender 2.80 and later, so no separate install. The pinned main branch carries add-on version 5.4.23 with bl_info blender (5, 3, 0); the README lists manual pages for Blender 4.5 LTS, 5.0, 5.1 and dev. GitHub's latest release is 2.79 (2020), kept for Blender 2.79 only.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** File > Export > glTF 2.0, or bpy.ops.export_scene.gltf(...). Defaults at the pinned commit that matter for characters: export_def_bones False (all bones exported), export_extras False (custom properties dropped), export_apply False (modifiers not applied), export_animation_mode 'ACTIONS', export_force_sampling True, export_optimize_animation_size True, export_influence_nb 4, export_yup True, export_leaf_bone False, export_khr_node_visibility False.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Enabled by default in Blender 2.8 and later. To test a newer copy, copy addons/io_scene_gltf2 into scripts/addons_core/ of the Blender install and enable it under Add-ons.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A Blender scene: meshes, armatures, Principled BSDF materials, actions, NLA tracks, cameras, lights, empties |
| Output | GLB, or glTF with .bin and texture files, Optional Draco or meshopt mesh compression and KTX2 textures |
| Primary | Interchange |
| Supporting | 3D authoring |

Skip when you would install a separate copy: Blender bundles this add-on, the README says no third-party install is required, and the pinned main branch targets Blender 5.3, newer than the catalogue's Blender 5.2.2. Consider [psk-psa](psk-psa.md). Complementary tools include [blender](blender.md), [three-js](three-js.md), [godot](godot.md), [babylonjs](babylonjs.md), [gamerig](gamerig.md), [unirig](unirig.md), [trimesh](trimesh.md), [actionposer](actionposer.md), [blender-mcp-bridge](blender-mcp-bridge.md), [blenrig](blenrig.md), [effekseer](effekseer.md), [material-combiner](material-combiner.md), [rokoko-studio-live](rokoko-studio-live.md), [springbones](springbones.md), [sverchok](sverchok.md), [tissue](tissue.md), [trellis](trellis.md), [ucupaint](ucupaint.md), [unreal-engine](unreal-engine.md), [blendergis](blendergis.md), [blosm](blosm.md), [model-viewer](model-viewer.md).

Objects parented to a bone export as child nodes of that bone's joint node (blender/exp/nodes.py, get_objects_parented_to_bones), which is how an empty becomes a socket in the GLB. With export_extras on, custom properties on objects, bones and actions are written as glTF extras, a place to carry a socket name or an event list; no timeline-marker export appears in animation/animations.py or action.py. The importer round-trips for checks. Active development is on main, mirrored into Blender, not in GitHub releases.

- Skip if the target needs constraints, drivers, simulations, procedural node graphs or effect emitters in the file: glTF carries none of them, so bake them first or ship them as separate assets.

## Craft notes

- Defaults export everything: Export Deformation Bones Only is off, so control and IK bones travel into the GLB unless you turn it on. Custom Properties and Apply Modifiers are also off.
- Animation Mode defaults to ACTIONS, one named clip per action. Always Sample Animations and Optimize Animation Size are on, with an option to keep channels for all bones; compare clip names and durations in the consumer, not in Blender.
- Skinning is limited to 4 bone influences by default. Include All Bone Influences exists, but its own description warns models may appear incorrectly in many viewers.

## Examples

1. **Independent** Export the active armature and mesh with +Y up, deformation bones only, ACTIONS mode and extras on, then re-import the GLB and compare bone and clip names.
2. **Combined** Proposed handoff: export the rigged armored character with four socket empties parented to bones and a manifest of their names; confirm in Three.js that each socket node exists and follows its bone.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. The exporter and importer bundled with Blender 5.2.2 round trip a skinned, animated asset in fixtures/blender-glb and kit/meshgate. The standalone repository was not built.

## Security, privacy and licensing

- Runs inside Blender with its Python rights. Installing the main-branch copy replaces reviewed bundled code with whatever is in the repository.
- The gltfpack and KTX2 options are off by default; check what each optional compression step runs before enabling it.
- No telemetry code in the files read. A GLB can carry custom properties (extras), object and bone names and texture names you did not mean to share; review before publishing.

**Software license** Apache-2.0 (LICENSE.txt).

**Commercial use** Apache-2.0 allows commercial use and carries no restriction on exported files. It ships inside Blender, so a normal export needs no separate license decision.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| bundled | 'Blender 2.80 and higher bundle this addon' (README.md) |
| version | 'version': (5, 4, 23), 'blender': (5, 3, 0) (__init__.py) |
| def_bones | export_def_bones default=False, 'Export Deformation Bones Only' (__init__.py) |
| extras | export_extras default=False, 'Export custom properties as glTF extras' (__init__.py) |
| influences | export_influence_nb default=4 (__init__.py) |
| sockets | get_objects_parented_to_bones (blender/exp/nodes.py) |
| license | Apache License Version 2.0 (LICENSE.txt) |

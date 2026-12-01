# Spring Bones

Use for adding bouncy follow-through to child bones such as cloak, tail or hair chains, and baking the result to keyframes, in a setup you can test and throw away.

> #90 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/artellblender/springbones)
- Verified 2026-11-30 against default branch `master` at [`77ee0fb0de80`](https://github.com/artellblender/springbones/commit/77ee0fb0de80c6b580d18a664b700e36c0a4a23d).
- GitHub reports archive state **false** and a repository push at `2026-03-29T22:38:37Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/artellblender/springbones/blob/77ee0fb0de80c6b580d18a664b700e36c0a4a23d/README.md)
- [spring_bones.py](https://github.com/artellblender/springbones/blob/77ee0fb0de80c6b580d18a664b700e36c0a4a23d/spring_bones.py)

## Runtime, hardware and setup

- **Type** Blender add-on (single file). Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender, with numpy (bundled). One file, spring_bones.py (34,961 bytes). bl_info declares Blender 2.80.0 and version 1.10.10; the README says Blender 2.8. The last commit message reads 'Updated to Blender 5x', but the README and bl_info were not changed.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Enable Bone on a child bone, set Bouncy, Speed and collision options, then Start (interactive) or Start - Animation Mode (frame change only, supports baking). Bake with F3 > NLA Bake.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Install spring_bones.py as an add-on file in Blender. In Pose Mode open the Spring Bones panel in the Bone tools (README).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | An armature in Pose Mode with parent and child bone chains, Parent bone animation |
| Output | Dynamic bone motion in the viewport, Baked keyframes through NLA Bake |
| Primary | Simulation |
| Supporting | Animation, Rigging |

Skip when the chain must respond to live gameplay input: a baked clip repeats the same motion whatever the player does. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [unirig](unirig.md), [gltf-blender-io](gltf-blender-io.md), [actionposer](actionposer.md).

Authoring-time only: the spring runs in Blender and the bake leaves ordinary keyframes on the bones. For motion that must react to live input, use an engine-side system instead (see cloak ownership).

- Skip as a production dependency without a test on your Blender build: the README calls it an alpha proof of concept, not production ready, with no user support.
- Skip on a chain with two writers: if constraints, a cloth bake or an engine spring also drive the same bones, pick one.

## Craft notes

- Springs apply to child bones only, and the child follows the parent with bounce set by Bouncy and Speed. Collision is optional and per bone.
- Start - Animation Mode evaluates on frame change, so scrubbing and baking give repeatable results. Start (interactive) is for playing with settings.
- After NLA Bake the motion is plain keyframes that export as a normal action. The spring settings do not export.

## Examples

1. **Independent** In Pose Mode enable Spring on a cape chain, run Animation Mode over a walk cycle and bake with NLA Bake.
2. **Combined** Proposed handoff: bake springs onto the cloak chains of a rigged character in Blender, then export the actions through the glTF exporter.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Registers a frame_change_post handler that runs spring code on every frame change while enabled (spring_bones.py).
- A single script you install into Blender runs with its full rights. Read it first; it imports bpy, time, mathutils, math and numpy.
- No network module is imported in the script.

**Software license** No license file in the pinned tree (README.md, spring_bones.py, two media files); GitHub reports none..

**Commercial use** No license is stated, so no right to redistribute the script is granted. The README gives no terms for animation baked with it.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| status | 'it's currently in a very early state, alpha-proof of concept' (README.md) |
| declared | bl_info 'blender': (2, 80, 0) (spring_bones.py) |
| license | TREE.txt lists no LICENSE file at the pinned commit |

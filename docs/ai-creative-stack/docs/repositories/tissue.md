# Tissue

Use for tessellating a component mesh over the faces of a base surface, plus weight, reaction-diffusion and contour tools, for armor detail, trim and ornament.

> #97 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/alessandro-zomparelli/tissue)
- Verified 2026-11-30 against default branch `master` at [`896cc8ea7a1d`](https://github.com/alessandro-zomparelli/tissue/commit/896cc8ea7a1d0c6273e842cadf001aa39d4c3a05).
- GitHub reports archive state **false** and a repository push at `2026-10-31T14:52:50Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/alessandro-zomparelli/tissue/blob/896cc8ea7a1d0c6273e842cadf001aa39d4c3a05/README.md)
- [blender_manifest.toml](https://github.com/alessandro-zomparelli/tissue/blob/896cc8ea7a1d0c6273e842cadf001aa39d4c3a05/blender_manifest.toml)
- [__init__.py](https://github.com/alessandro-zomparelli/tissue/blob/896cc8ea7a1d0c6273e842cadf001aa39d4c3a05/__init__.py)
- [utils_pip.py](https://github.com/alessandro-zomparelli/tissue/blob/896cc8ea7a1d0c6273e842cadf001aa39d4c3a05/utils_pip.py)
- [README.md](https://github.com/alessandro-zomparelli/tissue/blob/896cc8ea7a1d0c6273e842cadf001aa39d4c3a05/docs/README.md)

## Runtime, hardware and setup

- **Type** Blender add-on and extension. Primary language Python.
- **Platforms** Unverified.
- **Runtime** The extension manifest needs Blender 4.5.0 or later (version 0.3.76); the embedded bl_info fallback says 5.0.0. The README says tests run on every push in Blender 4.5 LTS, 5.0, 5.1, 5.2 and the current beta. Tissue also ships with Blender, and the README recommends installing the latest release over it.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Tessellate operator with Base and Component objects, fill modes (Quad, Patch, Frame, Fan), Use Modifiers options and weight sources. Docs in docs/README.md.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download the latest release from GitHub Releases, Preferences > Add-ons > Install, and activate only the second Tissue entry if two appear (README).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A Base surface object, A Component object, Optional vertex-group weights |
| Output | Tessellated mesh objects, Vertex groups and curves from the weight and contour tools |
| Primary | Procedural geometry |
| Supporting | 3D authoring |

Skip when the pattern has to stay live and parametric across many objects: a node-graph tool or Geometry Nodes edits it more directly. Consider [sverchok](sverchok.md). Complementary tools include [blender](blender.md), [gltf-blender-io](gltf-blender-io.md).

Pick it for surface-pattern work (armor scales, trim, lattices). The result is real geometry: measure the triangle cost, then keep it as geometry or bake it into a normal map.

- Skip on a mesh that is already skinned and weighted: tessellating a base changes topology, so skin weights and UVs must be transferred and checked.
- Skip adding it on top of the bundled copy without checking which one is active: two versions can appear in the add-on list.

## Craft notes

- Tessellate makes copies of the Component morphed onto each face of the Base, so triangle count is roughly base faces times component triangles. Budget before you run it.
- Patch mode needs a Subdivision Surface modifier on the Base and uses the last one if there are several. Use Modifiers controls whether each object's modifiers are evaluated first (docs/README.md).
- The weight tools write vertex groups from curvature, distance, edge deformation or reaction-diffusion, which can drive tessellation scale or a displacement.

## Examples

1. **Independent** Tessellate a small scale mesh over a cuirass base in Quad mode, then check triangle count and silhouette.
2. **Combined** Proposed handoff: build trim with Tissue, apply it, retopologize or decimate if the budget is exceeded, then bake the fine detail into the normal map.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- utils_pip.py runs Blender's Python with -m pip through subprocess, which can install packages into the user site on demand.
- A third-party add-on running with Blender's full rights; the manifest declares no permissions.
- pip installs, when you trigger them, contact PyPI. No other network use was found in the files read.

**Software license** GPL-3.0-or-later (blender_manifest.toml and SPDX headers); no LICENSE file in the pinned tree; GitHub reports none..

**Commercial use** GPL-3.0-or-later per the manifest. Geometry you generate is your own output; the README states nothing about it.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| minimum | blender_version_min = "4.5.0" (blender_manifest.toml) |
| ci | 'GitHub Actions runs it on every push in Blender 4.5 LTS, 5.0, 5.1, 5.2' (README.md) |
| license | TREE.txt lists no LICENSE file at the pinned commit |

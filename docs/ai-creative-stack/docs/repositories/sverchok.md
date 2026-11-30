# Sverchok

Use for building parametric geometry with node graphs over lists of vertices, edges, polygons and matrices, then freezing the result into a regular mesh.

> #96 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/nortikin/sverchok)
- Verified 2026-11-30 against default branch `master` at [`2c65d4aa2c00`](https://github.com/nortikin/sverchok/commit/2c65d4aa2c00bd5c8c735adc374628057e14738d).
- GitHub reports archive state **false** and a repository push at `2026-11-26T22:13:41Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/nortikin/sverchok/blob/2c65d4aa2c00bd5c8c735adc374628057e14738d/README.md)
- [__init__.py](https://github.com/nortikin/sverchok/blob/2c65d4aa2c00bd5c8c735adc374628057e14738d/__init__.py)
- [LICENSE](https://github.com/nortikin/sverchok/blob/2c65d4aa2c00bd5c8c735adc374628057e14738d/LICENSE)

## Runtime, hardware and setup

- **Type** Blender add-on (node editor). Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender. The README lists Blender 5.1, 4.5, 3.6 and 2.8; bl_info says minimum 3.5.0 and version 1.4.0. Blender 5.2 is not listed. It is a legacy add-on zip with no extension manifest. Optional nodes need scipy, marching cubes, geomdl, scikit-image, shapely, circlify or FreeCAD libraries.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Opens in a Sverchok node tree editor. The in-panel Check for new version and Update Sverchok buttons update from GitHub; press F8 to reload add-ons afterward.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download the master zip from GitHub, Preferences > Add-ons > Install, enable Node: Sverchok. Do not unpack the zip first. A folder named sverchok-master.x.y.z must be renamed because dots are invalid in package names (README).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Parameters and node graphs, Optional CSV, SVG, DXF, BREP, NURBS or IFC data |
| Output | Evaluated meshes, curves and solids in the scene, SVG and DXF drawings |
| Primary | Procedural geometry |
| Supporting | 3D authoring |

Skip when Geometry Nodes already cover the pattern: two procedural graphs on one mesh double the review and the failure surface. Consider [tissue](tissue.md). Complementary tools include [blender](blender.md), [gltf-blender-io](gltf-blender-io.md).

A node tree is not an exchange format. Freeze the geometry you need into a plain mesh before UVs, skinning or export. Native Geometry Nodes cover many of the same jobs, so use one procedural authority per object.

- Skip when you need a declared Blender 5.2 build: the README lists up to 5.1 and the legacy bl_info says 3.5.0.
- Skip loading a node tree you did not write: Scripted and exec nodes run Python.

## Craft notes

- More than 600 nodes work on lists: vectors, edges and polygons, matrices, curves, surfaces, fields and solids. Adaptive Polygons is a vectorized version of Tissue-style tessellation (README).
- The result stays live as a tree. Bake or apply it to a normal mesh, check the triangle count against the character budget, and keep the tree as the editable source.
- Some nodes only exist with extra libraries, so a tree built on one machine may lose nodes on another. List the dependencies in the asset notes.

## Examples

1. **Independent** Build a parametric scale-armor pattern on a surface from a node graph, tune three sliders and freeze the mesh.
2. **Combined** Proposed handoff: generate armor trim here, freeze it, check triangles with the character budget gate, then unwrap and bake the detail into maps.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Features include a Scripted node that codes custom nodes in Python, and ExecNodeMod (README). Review any tree you did not author before enabling it.
- The in-panel updater downloads and installs add-on code from GitHub. Optional dependencies install through pip (wiki page named in the README).
- The update check contacts GitHub when you use it. No other network use was found in the files read.

**Software license** GPL-3.0 (LICENSE and README). The __init__.py header block says GPL version 2 or later..

**Commercial use** GPL for the code. Geometry you generate is your own output; the README states nothing about it.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| versions | 'Addon for: Blender version 5.1, 4.5, 3.6, 2.8' (README.md) |
| declared | bl_info 'blender': (3, 5, 0), version (1, 4, 0) (__init__.py) |
| scripting | 'Code custom nodes in Python using the Scripted node' (README.md) |

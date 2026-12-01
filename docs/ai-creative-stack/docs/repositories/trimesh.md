# trimesh

Use for loading, measuring and checking triangle meshes outside a DCC application: bounds, oriented boxes, watertightness, winding, volume, connected components, ray queries and format conversion, as an independent check on what Blender or a generator exported.

> #124 · Core 3D authoring and rendering · Source H (verifiable Blender engineering) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/mikedh/trimesh)
- Verified 2026-11-28 against default branch `main` at [`28802bd988de`](https://github.com/mikedh/trimesh/commit/28802bd988de46663ed599de475f72f3315f5d7c).
- GitHub reports archive state **false** and a repository push at `2026-11-23T20:28:21Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Named in the recovered @0xCodio article (source H), which uses it outside Blender to check that a mesh is a closed volume. Listed as entry 124 in the V12 collection.

- [README.md](https://github.com/mikedh/trimesh/blob/28802bd988de46663ed599de475f72f3315f5d7c/README.md)
- [LICENSE.md](https://github.com/mikedh/trimesh/blob/28802bd988de46663ed599de475f72f3315f5d7c/LICENSE.md)
- [pyproject.toml](https://github.com/mikedh/trimesh/blob/28802bd988de46663ed599de475f72f3315f5d7c/pyproject.toml)
- [trimesh.html](https://trimesh.org/trimesh.html)

## Runtime, hardware and setup

- **Type** Python library and CLI. Primary language Python.
- **Platforms** Windows, macOS, Linux.
- **Runtime** Python 3.10 or later; numpy is the only hard dependency (pyproject 5.2.2). scipy, networkx, rtree, embreex, shapely, lxml and manifold3d add features as soft dependencies.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Load with process=False to keep the file's vertices exactly as written; the default light processing merges vertices and removes NaN values. Load multi-mesh files as a Scene (load_scene) to keep instances and transforms, since load_mesh concatenates them irreversibly.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install trimesh
# soft dependencies that install from binaries on common platforms:
pip install "trimesh[easy]"
# for a frozen application the README recommends naming dependencies (e.g. trimesh scipy) instead of extras
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | STL, OBJ, PLY, OFF, GLTF/GLB 2.0, 3MF and other mesh files, numpy vertex and face arrays |
| Output | Measurements: bounds, oriented bounding box, volume, mass properties, Euler number, Checks: is_watertight, is_winding_consistent, is_volume, Exported GLB/GLTF, STL, PLY, OBJ and other formats, Sections, slices and ray hits |
| Primary | Mesh validation |
| Supporting | 3D authoring |

Skip when you need to model or edit artistically; trimesh measures and converts geometry, it is not an authoring tool. Consider the existing project toolchain. Complementary tools include [blender-mcp](blender-mcp.md), [trellis-2](trellis-2.md), [three-js](three-js.md), [gltf-blender-io](gltf-blender-io.md), [hunyuan3d-2](hunyuan3d-2.md), [taichi](taichi.md), [trellis](trellis.md), [triposg](triposg.md), [triposr](triposr.md), [openscad](openscad.md).

No native integration is asserted. TRELLIS.2's texturing example loads an existing mesh through trimesh; Blender and Three.js exchange GLB files with it as a file handoff. kit/meshgate uses it to load files and adds the checks it lacks.

- is_volume and is_watertight do not prove the absence of self-intersections, a minimum wall thickness or manufacturability.
- The README says the API is mostly stable but not guaranteed: pin a version for anything deployed.

## Craft notes

- Measure before you look: bounds in metres, winding, watertightness and volume catch defects a render hides. is_volume (watertight, consistent winding and outward normals) is the stronger check than is_watertight alone.
- Load with process=False when auditing, or the default vertex merge will quietly hide split vertices and duplicate geometry you meant to find.
- STL and OBJ carry no unit; record the export scale and compare measured bounds on import. glTF is metres and +Y up.

## Examples

1. **Independent** Load a GLB with process=False, print its bounds, is_winding_consistent, is_watertight and volume, and compare them with the spec.
2. **Combined** Export a part from Blender as GLB, then check it with trimesh (or kit/meshgate) before loading it in Three.js. This is a file handoff.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. trimesh 4.12.2 is installed locally and loads every fixture in kit/meshgate's test (cubes, split-vertex STL, assemblies, skinned GLB made in Blender 5.2.2); see kit/meshgate/out/result.json. The latest release is 5.2.2 and was not installed.

## Security, privacy and licensing

- Loading untrusted files runs format parsers, some through soft dependencies; read only files you have reason to trust, in a project-local environment.
- Repair functions (fix_normals, fill_holes, merge on load) change geometry; keep the original and write repaired copies separately.
- Runs locally; no network calls are documented beyond package installation and loading remote resources you name.

**Software license** MIT.

**Commercial use** MIT allows commercial use with the copyright and license notice kept. Soft dependencies carry their own licenses; check each one you ship.

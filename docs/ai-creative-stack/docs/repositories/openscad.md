# OpenSCAD

Use for describing precisely dimensioned parametric parts as code (constructive solid geometry and 2D extrusion), rendering them with the Manifold backend and exporting STL, 3MF, OBJ, OFF or 2D drawings.

> #161 · Core 3D authoring and rendering · Source Q (world building, V16) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/openscad/openscad)
- Verified 2026-11-30 against default branch `master` at [`edbc49b3e4ad`](https://github.com/openscad/openscad/commit/edbc49b3e4ada43b4cb7762b43e233d30cf870c2).
- GitHub reports archive state **false** and a repository push at `2026-11-30T00:50:48Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/openscad/openscad/blob/edbc49b3e4ada43b4cb7762b43e233d30cf870c2/README.md)
- [COPYING](https://github.com/openscad/openscad/blob/edbc49b3e4ada43b4cb7762b43e233d30cf870c2/COPYING)
- [CMakeLists.txt](https://github.com/openscad/openscad/blob/edbc49b3e4ada43b4cb7762b43e233d30cf870c2/CMakeLists.txt)
- [openscad.cc](https://github.com/openscad/openscad/blob/edbc49b3e4ada43b4cb7762b43e233d30cf870c2/src/openscad.cc)
- [export_enums.h](https://github.com/openscad/openscad/blob/edbc49b3e4ada43b4cb7762b43e233d30cf870c2/src/io/export_enums.h)

## Runtime, hardware and setup

- **Type** Scripted solid CAD application and command line. Primary language C++.
- **Platforms** Linux, Windows, macOS, WebAssembly (experimental builds).
- **Runtime** Installers from openscad.org, or build with a C++17 compiler, CMake 3.5+, Qt 5.15+, CGAL 5.4+ (README). The stable release is 2021.01 (2021-02-07); the pinned master is newer and the repository has a 2026.11-RC0 pre-release (2026-11-07). At the pinned commit the --backend option says Manifold is the default and CGAL is the old, slow choice.
- **Execution** local.
- **Agent paths** Generic coding agent via project files, Any agent that can run a command line. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Parameters in the .scad file (and parameter sets); command line options --backend, --export-format, -D name=value. The 3MF exporter has color mode, unit and material-type options. The experimental Python interpreter is off by default (ENABLE_PYTHON OFF).
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | not required |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not applicable |
| Training versus inference | Not documented |
| Notes | No hardware requirements are stated. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Install a binary from openscad.org. Command line: openscad model.scad -o model.stl --backend=manifold
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A .scad script, Imports: STL, OFF, OBJ, 3MF, DXF, SVG, JSON |
| Output | STL, OFF, OBJ, 3MF (when built with lib3mf), DXF, SVG, PDF, PNG preview, POV-Ray, WRL |
| Primary | Solid CAD, Procedural geometry |
| Supporting | Interchange, Mesh validation |

Skip for organic or artist-driven shapes: OpenSCAD is a compiler for CAD parts, not a sculpting or polygon tool. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [touchterrain](touchterrain.md), [trimesh](trimesh.md).

STL holds triangles only: no units, colors, materials or hierarchy. 3MF can carry colors and units (enums for micron, millimeter, centimeter, meter, inch, foot), so use 3MF for multi-color prints and STL only with a stated unit. Keep the .scad and every dimension as the source of truth; the mesh is a build output.

- Skip when you need materials or PBR: STL has none, and 3MF carries colors only.
- Skip structural claims: a valid solid is not an engineering analysis.

## Craft notes

- Use the Manifold backend (default at the pinned commit): the old CGAL path is slower, and the README's WebAssembly example passes --backend=manifold explicitly. Re-render after switching and compare volumes.
- Render with enough circle segments ($fn) for round parts; a coarse default shows facets in the exported mesh and changes hole diameters.
- Export 3MF when you need color or an explicit unit; for STL, state the unit in the file name or manifest, since the format has none.

## Examples

1. **Independent** Write a parametric 20 mm cube with a 6 mm through-hole and export STL and 3MF.
2. **Combined** Proposed handoff: export a precision part from SCAD, import it to Blender or the runtime at a declared scale, and check it with kit/meshgate for closed shells and dimensions.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- A script can read and write files and, in builds with it, run the experimental Python interpreter; open a .scad from an untrusted source like any program. Library folders on the search path are executed as code.
- No network use in the files read; the application can check for updates in its GUI (not read).

**Software license** GPL-2.0-or-later with a special exception allowing linking with CGAL (COPYING; source headers say version 2 or any later version)..

**Commercial use** GPL covers the program, not the models you make with it. The CGAL linking exception is for distributors of the executable.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "focuses on the CAD aspects rather than the artistic aspects of 3D modeling" (README.md) |
| backend | "'CGAL' (old/slow) or 'Manifold' (new/fast) [default]" (src/openscad.cc) |
| release | latest stable tag openscad-2021.01; pre-release openscad-2026.11-RC0 on 2026-11-07 (GitHub releases) |
| license | "version 2 of the License, or (at your option) any later version" (src/openscad.cc header) |
| 3mf_units | enum Export3mfUnit: micron, millimeter, centimeter, meter, inch, foot (src/io/export_enums.h) |

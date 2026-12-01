# Taichi

Use for writing custom parallel particle, fluid or cloth kernels in Python that run on CPU or GPU, when Blender and the engine's native simulation cannot do the job.

> #116 · Core 3D authoring and rendering · Source M (character studio, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/taichi-dev/taichi)
- Verified 2026-11-30 against default branch `master` at [`ba0e81dce559`](https://github.com/taichi-dev/taichi/commit/ba0e81dce559fb63a5958bf82feb1d00c55c02fe).
- GitHub reports archive state **false** and a repository push at `2026-10-05T20:58:47Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/taichi-dev/taichi/blob/ba0e81dce559fb63a5958bf82feb1d00c55c02fe/README.md)
- [LICENSE](https://github.com/taichi-dev/taichi/blob/ba0e81dce559fb63a5958bf82feb1d00c55c02fe/LICENSE)
- [setup.py](https://github.com/taichi-dev/taichi/blob/ba0e81dce559fb63a5958bf82feb1d00c55c02fe/setup.py)
- [version.txt](https://github.com/taichi-dev/taichi/blob/ba0e81dce559fb63a5958bf82feb1d00c55c02fe/version.txt)
- [_version_check.py](https://github.com/taichi-dev/taichi/blob/ba0e81dce559fb63a5958bf82feb1d00c55c02fe/python/taichi/_version_check.py)
- [taichi_core.h.md](https://github.com/taichi-dev/taichi/blob/ba0e81dce559fb63a5958bf82feb1d00c55c02fe/c_api/docs/taichi/taichi_core.h.md)
- [export_results.md](https://github.com/taichi-dev/taichi/blob/ba0e81dce559fb63a5958bf82feb1d00c55c02fe/docs/lang/articles/visualization/export_results.md)
- [json](https://pypi.org/pypi/taichi/json)

## Runtime, hardware and setup

- **Type** Python-embedded parallel programming language and JIT compiler. Primary language C++ (compiler) and Python (frontend).
- **Platforms** Windows, Linux, macOS.
- **Runtime** Python: the README says 3.6 to 3.10, setup.py requires >=3.9,<4.0 with classifiers for 3.9 to 3.11, and the PyPI 1.7.4 release publishes wheels for CPython 3.9 to 3.13 (PyPI JSON, 2026-11-30). Backends: x64 and ARM CPUs, CUDA, Vulkan, OpenGL 4.3+, Apple Metal, WebAssembly (experimental).
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** ti.init(arch=...) selects the backend; write @ti.kernel functions over ti.field data. Data leaves as NumPy arrays, images (ti.tools.imwrite), videos, or meshes and PLY (python/taichi/tools/np2ply.py and the io examples). A C API (c_api/include/taichi/taichi_core.h) runs ahead-of-time modules from C or C++ and is documented as under development and subject to change. Set TI_SKIP_VERSION_CHECK=ON to stop the daily version ping.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | Optional: CUDA, Vulkan, OpenGL 4.3+ or Metal |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | Yes: x64 and ARM CPU backends are listed. |
| Training versus inference | Not a model; kernels are compiled just in time. |
| Notes | The README example calls ti.init(arch=ti.gpu). No benchmark figures are quoted in the README. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install --upgrade taichi
# nightly, which the README warns may crash:
pip install -i https://pypi.taichi.graphics/simple/ taichi-nightly
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Python simulation code, NumPy arrays or PyTorch tensors |
| Output | Computed fields as NumPy arrays, Caches, images, videos, meshes or PLY files written by your own code, Ahead-of-time compiled modules for the C API |
| Primary | Simulation |
| Supporting | Physics, Visual effects, Procedural geometry |

Skip when Blender's or the engine's built-in particles, cloth or fluid already meet the brief; Taichi adds a kernel to write, a data boundary and a determinism check. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [trimesh](trimesh.md), [three-js](three-js.md).

Nothing in the pinned tree connects Taichi to Blender, glTF or a game engine's particle system: the boundary is files and arrays you define. Two workable boundaries are a per-frame cache (PLY, NumPy or images) read by Blender or the runtime, or an ahead-of-time module through the C API. Time is whatever your kernel steps, so bake to a fixed frame rate and record the seed and step size before any film or seek test. The pip release (1.7.4) is older than the pinned tree, whose version.txt reads v1.8.0.

- Skip if you want a ready-made VFX editor: it is a language, with no timeline, emitter UI or glTF output.
- Skip if your Python is outside the wheels that exist for it; the README, setup.py and PyPI disagree on supported versions, so test the exact wheel first.

## Craft notes

- It is a compiler, not a VFX tool: the README demos are simulations and renders, and the integration is yours to write. Decide the cache format (PLY, NumPy or image sequence) before you write kernels.
- Python support is stated three ways (README 3.6 to 3.10, setup.py 3.9 or later, PyPI wheels up to 3.13). Pin the Python and the wheel you tested.
- The C API is documented as in development; only Vulkan is listed as tier 1 and stabilized there. Prefer a Python process that writes caches unless you must embed.

## Examples

1. **Independent** Run the fractal example from the README with ti.init(arch=ti.gpu), then switch to ti.cpu and compare.
2. **Combined** Proposed handoff: simulate a debris or dust burst for the landing effect in a Taichi kernel at a fixed step, write per-frame PLY or images, and pull them into the film render and the runtime as a baked cache.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Nightly wheels come from a self-hosted index (pypi.taichi.graphics) that the README says are untested.
- Kernels are compiled to native code at run time and cached on disk (an offline cache), so the cache folder is executable content to treat like build output.
- Importing Taichi starts a background thread that POSTs the Taichi version, platform tag, Python version and a stored random UUID to metadata.taichi.graphics, at most once a day (python/taichi/_version_check.py, started from lang/misc.py). Set TI_SKIP_VERSION_CHECK=ON to disable it, which matters on an air-gapped or private-asset machine.

**Software license** Apache-2.0 (LICENSE).

**Commercial use** Apache-2.0 allows commercial use. The example scenes and data in the repository were not reviewed.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| python | 'Python: 3.6 ~ 3.10 (64-bit only)' (README.md); python_requires '>=3.9,<4.0' (setup.py) |
| telemetry | payload posted to 'https://metadata.taichi.graphics/check_version' (_version_check.py) |
| opt_out | os.environ.get('TI_SKIP_VERSION_CHECK') (_version_check.py) |
| c_api | 'still under development and subject to change' (taichi_core.h.md) |
| version | 'v1.8.0' in version.txt; latest release tag v1.7.4 |
| license | Apache License Version 2.0 (LICENSE) |

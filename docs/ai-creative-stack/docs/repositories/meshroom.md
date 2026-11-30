# Meshroom

Use for running node graphs on overlapping photographs (through the AliceVision plugin) to get camera poses, a point cloud, a textured mesh and optional Gaussian splats, locally or on a render farm.

> #162 · World building and environments · Source Q (world building, V16) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/alicevision/Meshroom)
- Verified 2026-11-30 against default branch `develop` at [`6552e5af5d64`](https://github.com/alicevision/Meshroom/commit/6552e5af5d6467d9d9fb05fd54e18ca12fce856f).
- GitHub reports archive state **false** and a repository push at `2026-11-28T19:19:53Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/alicevision/Meshroom/blob/6552e5af5d6467d9d9fb05fd54e18ca12fce856f/README.md)
- [INSTALL.md](https://github.com/alicevision/Meshroom/blob/6552e5af5d6467d9d9fb05fd54e18ca12fce856f/INSTALL.md)
- [INSTALL_PLUGINS.md](https://github.com/alicevision/Meshroom/blob/6552e5af5d6467d9d9fb05fd54e18ca12fce856f/INSTALL_PLUGINS.md)
- [COPYING.md](https://github.com/alicevision/Meshroom/blob/6552e5af5d6467d9d9fb05fd54e18ca12fce856f/COPYING.md)
- [requirements.txt](https://github.com/alicevision/Meshroom/blob/6552e5af5d6467d9d9fb05fd54e18ca12fce856f/requirements.txt)

## Runtime, hardware and setup

- **Type** Node-based pipeline framework with a photogrammetry plugin. Primary language Python.
- **Platforms** Windows, Linux.
- **Runtime** Python 3.9+ and PySide6 (6.12 on Python 3.10+; INSTALL.md). Photogrammetry nodes come from AliceVision, a separate repository whose binaries must be on PATH with ALICEVISION_ROOT set. AliceVision's own INSTALL.md (read at its default branch, not pinned here) lists CUDA 11.0 or newer for feature extraction and depth maps, and ALICEVISION_USE_CUDA defaults to ON. This repository states no CUDA requirement itself; a plugin manifest example shows requirements = "CUDA >= X.X".
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Environment: ALICEVISION_ROOT, MESHROOM_NODES_PATH, MESHROOM_PIPELINE_TEMPLATES_PATH, QML2_IMPORT_PATH, QT_PLUGIN_PATH. Plugins are folders with a pyproject.toml whose tool.meshroom table sets requirements, env and downloadable assets with sha256.
- **Credentials and services** None for local use. Some plugins download model weights from URLs listed in their manifests.

| Hardware | Documented value |
| --- | --- |
| GPU | CUDA GPU for AliceVision depth maps, per AliceVision's INSTALL.md (not pinned here) |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | Meshroom's own pinned files give no VRAM or RAM figures. Check AliceVision's current release notes for the exact CUDA and draft-quality options. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download a release from the releases page, or from source: pip install -r requirements.txt, install AliceVision and QtAliceVision, set the environment variables from INSTALL.md, then run the UI or python bin/meshroom_batch --input IMAGES --output OUT.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Overlapping photographs in a folder, Pipeline templates, Optional camera calibration and segmentation or depth plugins |
| Output | Graph files and cached node outputs, Camera poses, sparse and dense point clouds, a textured mesh (from the AliceVision pipeline), Splat data through the MrGSplat plugin |
| Primary | Spatial reconstruction, 3D orchestration |
| Supporting | Geodata and terrain, Image generation |

Skip without a CUDA GPU for the default photogrammetry nodes unless you have checked AliceVision's CPU options. Consider [gaussian-splatting](gaussian-splatting.md). Complementary tools include [blender](blender.md), [supersplat](supersplat.md).

Meshroom does not set absolute scale: add a known measurement or a scale marker and verify against it. The splat plugin (MrGSplat) is a separate repository; the geolocation plugin downloads OSM, NASA elevation and IGN lidar for placing reconstructions. Neither was read here. Keep the graph file, the image list and camera data with the result.

- Skip for moving subjects, mirrors, glass or textureless surfaces: matching fails on them and the mesh will have holes or noise.
- Skip when you want a splat only: Gaussian Splatting trains one directly, and Meshroom's splat support is a separate plugin.

## Craft notes

- Capture quality decides the result: static scene, steady light, 60 to 80 percent overlap in orbits at several heights. Absolute scale needs a known reference in the frame.
- A change to a node invalidates only downstream nodes and keeps cached results, so tune one parameter at a time and compare outputs.
- Do the texture and geometry review in Blender: look for scale, holes, floating fragments and topology before the mesh enters a scene manifest. Keep a collider mesh separate.

## Examples

1. **Independent** Shoot 80 overlapping photos of a statue on a turntable-free walk-around, run the default pipeline and view the textured mesh.
2. **Combined** Proposed handoff: record the capture rights and a scale reference, reconstruct, clean and decimate in Blender, export a GLB with a collider, and check it with kit/meshgate.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs AliceVision binaries, a CUDA GPU and a photo set; not run here.

## Security, privacy and licensing

- Plugins are Python that runs with your rights, can download weights (sha256 listed in the manifest) and set environment variables; install only plugins you reviewed.
- meshroom_submit and the local farm daemon run jobs on other processes or machines; do not expose them on a network.
- Photographs of private interiors, faces or addresses end up in the cache and meshes. The geolocation plugin reads GPS from photos and downloads map data for that place.

**Software license** MPL-2.0 (COPYING.md and LICENSE-MPL2.md). AliceVision and QtAliceVision are also MPL-2.0 per COPYING.md. GitHub shows NOASSERTION because the repository carries several license files..

**Commercial use** MPL-2.0 is file-level copyleft: changes to MPL files you distribute must be shared, while your own separate files can stay under other terms. Photos you feed in carry their own rights, and the output mesh and textures inherit them. Plugin models, such as segmentation or depth models, have their own licenses that were not read.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "an open-source, node-based visual programming framework" (README.md) |
| license | "The project is released under MPLv2" (README.md) |
| alicevision | "AliceVision's binaries must be in the path while running Meshroom." (INSTALL.md) |
| cuda_example | requirements = "CUDA >= X.X" in a plugin manifest example (INSTALL_PLUGINS.md) |
| alicevision_cuda | AliceVision INSTALL.md lists "Cuda >= 11.0 (feature extraction and depth map computation)"; default branch develop at f450d62, not pinned in this record |
| sample_data | No sample images or datasets appear in the pinned tree (TREE.txt). |

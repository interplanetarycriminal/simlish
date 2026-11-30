# Blender

Use for authoring, rigging, retargeting, animating, simulating and rendering scenes, and for exporting validated GLB and FBX assets.

> #83 · Core 3D authoring and rendering · Source J (filmmaking, V8), also listed in Source H (verifiable Blender engineering), Source M (character studio, V10) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/blender/blender)
- Verified 2026-11-30 against default branch `main` at [`b4c236fc8535`](https://github.com/blender/blender/commit/b4c236fc85351d65ce956c59d0a5c7aa7edb6fbb).
- GitHub reports archive state **false** and a repository push at `2026-11-29T22:01:53Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/blender/blender/blob/b4c236fc85351d65ce956c59d0a5c7aa7edb6fbb/README.md)
- [COPYING](https://github.com/blender/blender/blob/b4c236fc85351d65ce956c59d0a5c7aa7edb6fbb/COPYING)

## Runtime, hardware and setup

- **Type** application. Primary language C++.
- **Platforms** Unverified.
- **Runtime** Use a released build for production (the GitHub repository is the official source mirror). Headless runs use `blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python script.py -- args`. Building from source follows developer.blender.org build instructions.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Pin one version per project and record it with `kit/meshgate probe`. Prefer the bundled glTF exporter over a separate glTF-Blender-IO copy.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download a release build from blender.org, or build the source following the handbook linked in README.md.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Blender scenes, OBJ, FBX, glTF, BVH and other imports, Python scripts (bpy) |
| Output | .blend, GLB and FBX, Image sequences (PNG, EXR), Video |
| Primary | 3D authoring, 3D rendering |
| Supporting | Animation, Rigging, Simulation, Video editing, Interchange, Lighting and camera, UV unwrapping, Texturing |

Skip when a code-driven page can render the shot exactly; HTML or SVG scenes in a frame-clocked renderer need no 3D application. Consider the existing project toolchain. Complementary tools include [blender-mcp](blender-mcp.md), [unirig](unirig.md), [momask](momask.md), [4d-humans](4d-humans.md), [audio2face-3d](audio2face-3d.md), [freemocap](freemocap.md), [rokoko-studio-live](rokoko-studio-live.md), [gltf-blender-io](gltf-blender-io.md), [ffmpeg](ffmpeg.md), [actionposer](actionposer.md), [animaide](animaide.md), [auto-editor](auto-editor.md), [blender-mcp-assembly-skill](blender-mcp-assembly-skill.md), [blender-mcp-bridge](blender-mcp-bridge.md), [blenrig](blenrig.md), [camera-shakify](camera-shakify.md), [colour](colour.md), [effekseer](effekseer.md), [escapement](escapement.md), [gamerig](gamerig.md), [hunyuan3d-2](hunyuan3d-2.md), [hunyuan3d-2-1](hunyuan3d-2-1.md), [lightstudio](lightstudio.md), [material-combiner](material-combiner.md), [mg-styles-15](mg-styles-15.md), [mmaudio](mmaudio.md), [psk-psa](psk-psa.md), [rife](rife.md), [smplx](smplx.md), [springbones](springbones.md), [sverchok](sverchok.md), [taichi](taichi.md), [tissue](tissue.md), [trellis](trellis.md), [triposg](triposg.md), [triposr](triposr.md), [ucupaint](ucupaint.md), [unreal-engine](unreal-engine.md), [uvgami](uvgami.md), [blendergis](blendergis.md), [blosm](blosm.md), [glsl-studies](glsl-studies.md), [goxel](goxel.md), [kaykit-city-builder-bits](kaykit-city-builder-bits.md), [kaykit-furniture-bits](kaykit-furniture-bits.md), [material-maker](material-maker.md), [meshroom](meshroom.md), [model-viewer](model-viewer.md), [openscad](openscad.md), [pascal-editor](pascal-editor.md), [touchterrain](touchterrain.md).

The production application for this area: it assembles generated meshes, retargeted actions and facial tracks, and renders shots. Blender MCP is a control adapter, not a replacement. The glTF exporter is bundled.

- Skip the interactive UI for repeatable builds; run scripts headless so the runtime and result can be recorded.
- Skip a source build unless you need to develop Blender itself; use the official release.

## Craft notes

- Headless runs need `--python-exit-code 1`; without it a script exception still exits 0 (blender-glb fixture, Blender 5.2.2 LTS). Record the executable, version and build hash with `kit/meshgate probe` so a run can be reproduced.
- Exporters and importers change names and vertices: glTF splits vertices at UV seams and hard edges, so a raw export looks open until welded. FBX renamed the action `bend` to `toy_rig|toy_rig|bend`, and the glTF importer adds an Icosphere bone-display helper. Check names and counts after re-import.
- Automatic weights can pass every numeric check and still crease at a joint. Pose each joint and look; that is how the fixture caught it. Read engine and enum lists from the running build (the probe found BLENDER_EEVEE, BLENDER_WORKBENCH and CYCLES where the static enum listed only BLENDER_EEVEE).

## Examples

1. **Independent** Run the blender-glb fixture's `make_asset.py` headless to build a rigged toy limb and export GLB and FBX.
2. **Combined** Proposed handoff: import a retargeted BVH action onto a rig built from a triposg mesh, bake it, export a GLB with the bundled exporter and validate it with kit/meshgate.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. Blender 5.2.2 LTS headless: builds and exports the rigged asset in fixtures/blender-glb, runs kit/autorig, kit/meshgate and kit/inflate3d checks, and fixtures/character-studio. Windows 11, CPU Cycles only.

## Security, privacy and licensing

- Python scripts and add-ons run with your user's full rights. Use --disable-autoexec for untrusted .blend files and run generated scripts in a disposable copy.
- Blender exits 0 when a --python script raises unless you pass --python-exit-code 1 (found in this catalogue's fixtures); a crashed check otherwise looks like a pass.
- The pinned README does not describe telemetry or network use.

**Software license** GNU General Public License, Version 3 as a whole; individual files may carry other compatible licenses (README.md, COPYING). GitHub label NOASSERTION..

**Commercial use** COPYING says 'Apart from the GNU GPL, Blender is not available under other licenses.' The pinned files do not address the license of your renders or of scripts that import bpy; see blender.org/about/license (not read here). Add-ons carry their own licenses.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | 'Blender as a whole is licensed under the GNU General Public License, Version 3.' (README.md) |
| no_other_license | 'Apart from the GNU GPL, Blender is not available under other licenses.' (COPYING) |
| mirror | GitHub description: 'Official mirror of Blender' (META.json) |

# SuperSplat

Use for inspecting, cleaning, transforming, optimizing and publishing existing 3D Gaussian splat scenes in the browser, including crop by region, camera keyframes and export to PLY, SPLAT, SOG, SPZ or a standalone viewer.

> #163 · World building and environments · Source Q (world building, V16) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/playcanvas/supersplat)
- Verified 2026-11-30 against default branch `main` at [`70bbed773cc8`](https://github.com/playcanvas/supersplat/commit/70bbed773cc8fb52753dc1f602f9254905a52d6a).
- GitHub reports archive state **false** and a repository push at `2026-11-27T21:42:00Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/playcanvas/supersplat/blob/70bbed773cc8fb52753dc1f602f9254905a52d6a/README.md)
- [package.json](https://github.com/playcanvas/supersplat/blob/70bbed773cc8fb52753dc1f602f9254905a52d6a/package.json)
- [import-formats.ts](https://github.com/playcanvas/supersplat/blob/70bbed773cc8fb52753dc1f602f9254905a52d6a/src/import-formats.ts)
- [export-options.ts](https://github.com/playcanvas/supersplat/blob/70bbed773cc8fb52753dc1f602f9254905a52d6a/src/export-options.ts)
- [webmcp.md](https://github.com/playcanvas/supersplat/blob/70bbed773cc8fb52753dc1f602f9254905a52d6a/docs/webmcp.md)

## Runtime, hardware and setup

- **Type** Browser Gaussian splat editor. Primary language TypeScript.
- **Platforms** A WebGPU-capable browser.
- **Runtime** Node.js 20.19 or newer to run from source (package.json engines); a live editor is at superspl.at/editor. The app creates its graphics device with deviceTypes ['webgpu'] only (src/pc-app.ts), so a WebGPU browser is required. Version 3.9.2 at the pinned commit.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files, WebMCP-capable browser agents. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Language by ?lng=<locale>. Export dialog options: filename, SH bands, compressed PLY, SOG iterations, SPZ version 3 or 4, viewer HTML or ZIP with background color, FOV and camera animation.
- **Credentials and services** None for local editing. Publishing to superspl.at needs a signed-in account (bearer token).

| Hardware | Documented value |
| --- | --- |
| GPU | A WebGPU-capable GPU; no VRAM figure stated |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | Upstream states no hardware figures. Splat selection and histograms run as GPU compute. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Use the hosted editor, or: git clone, npm install, npm run develop, open http://localhost:3000
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Splat files: .ply (including compressed and per-frame sequences), .splat, .ksplat, .spz, .sog, SOG bundles (meta.json plus webp), streamed SOG (lod-meta.json), LCC (.lcc, .lcc2), animated .gsaf, A project .ssproj, Camera poses from COLMAP images.txt or a camera JSON |
| Output | PLY (optionally compressed), SPLAT, SOG, SPZ, A standalone HTML or ZIP viewer with a start camera and optional camera animation, Images and video from the timeline (render and video dialogs), A SuperSplat project file |
| Primary | Spatial reconstruction, 3D rendering |
| Supporting | Interchange, Video composition |

Skip when you need a mesh: it does not convert splats to polygons or produce colliders. Consider the existing project toolchain. Complementary tools include [gaussian-splatting](gaussian-splatting.md), [meshroom](meshroom.md), [three-js](three-js.md).

Coordinates are right-handed and Y-up in the model's units. A PLY can hold splat attributes and no faces; do not pass it to a mesh parser. It edits and exports splats; it does not train them and does not convert splats to meshes. pick_points returns composited Gaussian depth, which is not a solid surface, so keep a separate collision proxy for interactive worlds.

- Skip when the browser has no WebGPU: the device list is webgpu only.
- Skip when the scene is confidential and you would use publish: publishing uploads to the hosted service.

## Craft notes

- To crop a scene, select the outside of a box or sphere region, preview the match count, then delete the selection; hidden splats stay in exports, deleted ones do not.
- Export keeps the source spherical-harmonic bands unless you lower them; fewer SH bands and SOG or SPZ cut file size, so measure the viewer's frame time on the target device.
- Camera keyframes and a standalone viewer export let you ship a guided fly-through with no runtime of your own, but the viewer is a splat viewer, not a physics world.

## Examples

1. **Independent** Open a captured room splat, crop away floaters outside a 4 by 3 by 4 m box, save SOG and export a standalone HTML viewer with a short camera move.
2. **Combined** Proposed handoff: clean the splat here, export a compact format for the runtime's splat renderer, and keep a separately built collision mesh and scale record in the world manifest.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. The editor was not run. The PlayCanvas engine version it pins (2.24.3) read this catalogue's 48,000-splat PLY correctly in fixtures/world-tools.

## Security, privacy and licensing

- WebMCP exposes 32 tools to browser agents (selection, delete, transform, export, import_url, a sandboxed generator); the docs say there is no separate server or network listener. import_url fetches from a URL you supply.
- Generator modules run in a sandboxed iframe without allow-same-origin and with a CSP that blocks network; they must finish within 10 seconds.
- Editing and export happen in the browser tab; files are read through the File System Access API or drag and drop. Publish sends the scene to superspl.at with your token. Splats of real rooms can contain faces and documents.

**Software license** MIT (Copyright 2011-2026 PlayCanvas Ltd)..

**Commercial use** The editor is MIT. The splat data you open carries its capture rights: people, places and private interiors baked into a splat stay there after editing. Published scenes go to a third-party service with its own terms.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "free and open source tool for inspecting, editing, optimizing and publishing 3D Gaussian Splats" (README.md) |
| import | modelExtensions = ['.ply', '.splat', '.ksplat', '.spz', '.sog'] (src/import-formats.ts) |
| export | type ExportType = 'ply' / 'splat' / 'sog' / 'spz' / 'viewer' (src/export-options.ts) |
| webgpu | deviceTypes: ['webgpu'] (src/pc-app.ts) |
| axes | "right-handed, Y-up world, in the model's units" (docs/webmcp.md) |
| license | MIT (package.json and LICENSE) |

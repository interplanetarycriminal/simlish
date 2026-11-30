# 3D Model Anything

Use for capturing a room or interior with a LiDAR iPhone or iPad, then having a coding agent rebuild it as an editable, measured Three.js scene and refine it against matched-camera photo comparisons.

> #118 · Visual direction and spatial production · Source G (visual and spatial production) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/wesbos/3d-model-anything)
- Verified 2026-11-28 against default branch `main` at [`31b2dc9da3fb`](https://github.com/wesbos/3d-model-anything/commit/31b2dc9da3fb541e501f2f0936e55b32afb70ee8).
- GitHub reports archive state **false** and a repository push at `2026-10-27T15:08:22Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V11 user-supplied collection (sketch, scan, style, animate, premiere). Author and original post URL not supplied.

- [README.md](https://github.com/wesbos/3d-model-anything/blob/31b2dc9da3fb541e501f2f0936e55b32afb70ee8/README.md)
- [README.md](https://github.com/wesbos/3d-model-anything/blob/31b2dc9da3fb541e501f2f0936e55b32afb70ee8/apps/house-capture/README.md)
- [SKILL.md](https://github.com/wesbos/3d-model-anything/blob/31b2dc9da3fb541e501f2f0936e55b32afb70ee8/.agents/skills/scan-to-threejs/SKILL.md)
- [ASSETS-LICENSE.md](https://github.com/wesbos/3d-model-anything/blob/31b2dc9da3fb541e501f2f0936e55b32afb70ee8/ASSETS-LICENSE.md)
- [LICENSE](https://github.com/wesbos/3d-model-anything/blob/31b2dc9da3fb541e501f2f0936e55b32afb70ee8/LICENSE)
- [package.json](https://github.com/wesbos/3d-model-anything/blob/31b2dc9da3fb541e501f2f0936e55b32afb70ee8/package.json)
- [release-status.md](https://github.com/wesbos/3d-model-anything/blob/31b2dc9da3fb541e501f2f0936e55b32afb70ee8/docs/release-status.md)

## Runtime, hardware and setup

- **Type** iOS capture app, Three.js viewer and agent skill. Primary language Swift.
- **Platforms** iOS 17+ on a LiDAR iPhone or iPad (capture), macOS with Xcode (app build), Browser (viewer).
- **Runtime** Node.js 22.12+ for the viewer (three ^0.186.0, dev server on http://localhost:5188). Python 3 for skill helpers; Pillow for photo comparisons; NumPy, Open3D and Pillow for optional depth reconstruction; the agent-browser CLI for capture scripts. The iOS app builds with xcodegen and Xcode (version not stated).
- **Execution** local.
- **Agent paths** Agents that load local skills (.agents/skills/scan-to-threejs), Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Extract a shared room export into the git-ignored data/captures-in/<room>/ directory. A new room goes in demos/<id>/ and is registered in demos/index.ts. The playground takes room and mode query parameters (for example /play.html?room=office-v4&mode=fpv).
- **Credentials and services** None documented. The iOS app is built from source; the README says not to assume an App Store download is available yet.

| Hardware | Documented value |
| --- | --- |
| GPU | none documented (the viewer is a WebGL page in the browser) |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not applicable |
| Training versus inference | Not documented |
| Notes | Scanning needs an iPhone or iPad with LiDAR running iOS 17+; non-LiDAR devices can only import and review scans. Depth frames are 256x192 Float16 with confidence plus a 640x480 color JPEG, up to 5 per second. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm ci
npm run dev   # viewer at http://localhost:5188
npm run build && npm run preview
# iOS app: see apps/house-capture/README.md (xcodegen generate, then build with Xcode)
# Skill: open the repository in an agent that supports local skills, or copy .agents/skills/scan-to-threejs into your agent's skill directory (the repo's viewer/runtime is still needed)
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | house-capture/5 scan bundle (manifest.json, house.json, mesh/, photos/, depth/) shared as a .zip from the iPhone app, RoomPlan JSON, GLB/glTF scans |
| Output | Editable Three.js room scene registered in demos/<id>/, Browser viewer with dollhouse, walking, overhead, wireframe and knolling views, Matched-camera render and photo comparison images, Static production build of the viewer |
| Primary | Spatial reconstruction, 3D authoring |
| Supporting | 3D rendering |

Skip if you need a one-click scan-to-mesh converter or a single object rather than a room; the README calls it "an iterative reconstruction workflow" that "focuses on rooms and interiors". Consider the existing project toolchain. Complementary tools include [three-js](three-js.md).

Output is native Three.js (three ^0.186.0; captures use metres, +Y up and right-handed axes, "same as three.js"), so rebuilt rooms drop into the catalogue's three-js workflow. No other native integration with catalogue peers is asserted.

- Scanning needs a LiDAR iPhone or iPad on iOS 17+ and an app built from source; docs/release-status.md claims no physical-device or App Review success.
- The bundled office demo ships without its original scans and photo collections, so Scan and Overlay are disabled for it.

## Craft notes

- Evidence is split by job: the skill treats captured geometry as measurement evidence and posed photos (exact pose and intrinsics per photo) as visual evidence, and establishes floor, wall planes, openings, ceiling steps and object dimensions before adding detail.
- Refinement is a loop the agent judges, not the tool: matched-camera tools capture and stitch render-versus-photo comparisons but "do not evaluate similarity", so the agent inspects, fixes the largest discrepancy and repeats.
- One capture session on one ARSession yields RoomPlan-labeled walls, doors, windows, openings and furniture boxes, a LiDAR mesh per room as PLY, posed photos and depth frames, which is why the rebuilt scene starts from measured dimensions.

## Examples

1. **Independent** Use scan-to-threejs to rebuild the room in data/captures-in/my-room. Inspect the measurements and photos, create an editable scene, and compare rendered views with the original photographs.
2. **Combined** Proposed handoff: rebuild a scanned studio with scan-to-threejs, then light and stage the resulting scene in the catalogue's three-js workflow under explicit runtime budgets.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Skill helpers run Python scripts and the agent-browser CLI locally; review them before letting an agent run them.
- GitHub reports the license as NOASSERTION because code and assets have different terms; read ASSETS-LICENSE.md before reusing any file under data/.
- Scans record the inside of a home or office (walls, furniture, posed photos, depth). The README says to keep captures private and inspect assets before publishing your own demo.
- apps/house-capture/README.md states the iOS app makes no network requests and asks for no local-network access; exports leave the device only through the system share sheet.

**Software license** MIT (code and the scan-to-threejs skill); files under data/ and docs/images/thumb-1.png excluded under ASSETS-LICENSE.md.

**Commercial use** Code and the skill are MIT (Copyright (c) 2026 Wes Bos), so commercial use is allowed with the notice kept. ASSETS-LICENSE.md excludes everything under data/ and the promotional thumbnail: the office measurement data and images may be copied with the repository only to run and study the example and display its viewer; they may not be sold, sublicensed, redistributed as standalone assets or used to imply endorsement, and other reuse needs permission from Wes Bos. The thumbnail may only be shown with the project and linked to its video. Third-party logos, screen content, artwork and depicted products are not licensed. Poly Haven and ambientCG materials keep their upstream licenses, and the file says a per-file provenance ledger has not yet been reconstructed. Rooms you scan yourself are your own data.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "Capture a room on an iPhone, then use its geometry and photographs to build an editable Three.js scene with an AI coding agent." (README.md) |
| installation | "Use Node.js 22.12+ (or a newer supported release)." then "npm ci" / "npm run dev" (README.md Run the viewer) |
| hardware | "Requires an iPhone or iPad with LiDAR running iOS 17+." (apps/house-capture/README.md) |
| license | "Reusable source code and the skill are MIT licensed." (README.md Privacy and licensing) |
| asset_license | "Do not sell, sublicense, or redistribute them as standalone assets or use them to imply endorsement." (ASSETS-LICENSE.md) |
| model_license | Not applicable; no model. |
| inputs | "Rebuild editable Three.js rooms from 3D Model Anything iPhone exports, RoomPlan JSON, or GLB/glTF scans." (.agents/skills/scan-to-threejs/SKILL.md) |
| outputs | "Explore the office in dollhouse, walking, overhead, wireframe and knolling views." (README.md) |
| method | "Use captured geometry as measurement evidence and posed photos as visual evidence." (.agents/skills/scan-to-threejs/SKILL.md) |
| accuracy | "Conversion produces a measured baseline; detailed reconstruction requires modeling and visual review." (.agents/skills/scan-to-threejs/SKILL.md) |
| privacy | "The iOS app does not make network requests or request local-network access." (apps/house-capture/README.md) |
| release_status | "No physical-device or App Review success is claimed by the simulator build." (docs/release-status.md) |

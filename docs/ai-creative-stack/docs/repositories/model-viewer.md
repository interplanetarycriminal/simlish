# model-viewer

Use for showing a single validated glTF or GLB model on a web page with orbit controls, a poster, annotations and AR launch on supported phones.

> #165 · Frontend components and creative coding · Source Q (world building, V16) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/google/model-viewer)
- Verified 2026-11-30 against default branch `master` at [`5cc277a497f6`](https://github.com/google/model-viewer/commit/5cc277a497f6e13fc75ff4821da73164a12570c9).
- GitHub reports archive state **false** and a repository push at `2026-11-18T19:06:22Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied 16-item transcript of a world-building post (V16): 14 new, two already present (Blockbench, TRELLIS.2). The post URL is not established: V16 gave an ID that V16.1 found belongs to a directing article (source R).

- [README.md](https://github.com/google/model-viewer/blob/5cc277a497f6e13fc75ff4821da73164a12570c9/README.md)
- [README.md](https://github.com/google/model-viewer/blob/5cc277a497f6e13fc75ff4821da73164a12570c9/packages/model-viewer/README.md)
- [package.json](https://github.com/google/model-viewer/blob/5cc277a497f6e13fc75ff4821da73164a12570c9/packages/model-viewer/package.json)
- [ar.ts](https://github.com/google/model-viewer/blob/5cc277a497f6e13fc75ff4821da73164a12570c9/packages/model-viewer/src/features/ar.ts)
- [constants.ts](https://github.com/google/model-viewer/blob/5cc277a497f6e13fc75ff4821da73164a12570c9/packages/model-viewer/src/constants.ts)

## Runtime, hardware and setup

- **Type** Web component for interactive glTF and GLB viewing and AR. Primary language TypeScript.
- **Platforms** Browser, Android (Scene Viewer, WebXR), iOS (Quick Look).
- **Runtime** npm install three @google/model-viewer (package version 4.4.0; peer dependency three ^0.183.0, which for a 0.x version allows only 0.183.x), or a CDN script tag. AR needs HTTPS pages and supported devices. Repository development is advised from WSL2 on Windows.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Attributes: src, ios-src, poster, alt, camera-controls, ar, ar-modes (default 'webxr scene-viewer quick-look'), ar-scale (auto or fixed), ar-placement (floor or wall), ar-usdz-max-texture-size, xr-environment, plus environment and shadow settings.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Not documented |
| Notes | No hardware requirements are stated. AR needs an AR-capable phone. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm install three
npm install @google/model-viewer
# or a script tag from a CDN
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A glTF or GLB URL (src), Optional USDZ for iOS (ios-src), Poster image and alt text, Environment image |
| Output | An interactive 3D view in a page, An AR session through WebXR, Android Scene Viewer or iOS Quick Look, A generated USDZ when no ios-src is given |
| Primary | 3D rendering |
| Supporting | Interchange, Frontend implementation |

Skip when you need a scene with game logic, many objects, physics or a custom render loop: use Three.js or an engine. Consider [react-three-fiber](react-three-fiber.md). Complementary tools include [three-js](three-js.md), [gltf-blender-io](gltf-blender-io.md), [blender](blender.md).

Feed it one optimized GLB. Its peer range excludes the three r187 that other pages in this catalogue use, so keep the viewer page separate or pin one three version for the page. Scene Viewer receives a remote model URL (blob URLs are not passed, so only the first model of a multi-model page is sent), Quick Look uses ios-src or a USDZ it generates in the browser with three's USDZExporter, and WebXR needs the hit-test API. It is not a game engine and does not render Gaussian splats.

- Skip when you need to show a splat or a point cloud: it loads glTF only.
- Skip when you cannot test AR on real devices: support depends on browser, OS and Google or Apple apps.

## Craft notes

- Test AR on a real Android and a real iPhone: modes are tried in the order given in ar-modes and fall back, and iOS needs Quick Look, which converts or reads a USDZ.
- Set ar-scale to fixed when the model has true physical size, such as a room miniature measured in meters; auto lets the user rescale it.
- Give every model a poster for first paint and alt text for access, and keep it small: the viewer decodes Draco, Meshopt and KTX2 but still pays for large textures on phones.
- Measured in fixtures/world-tools: camera-controls swings the camera after about 3 s even when paused. Set interaction-prompt="none" for captures.
- Measured: toBlob() straight after setting currentTime returns the previous frame. Wait two animation frames. On slow frames the element renders smaller unless minimumRenderScale is 1.
- Measured: framing uses the stored pose, so a clip that moves the root can leave the view and show an empty canvas with no error. Set camera-target and camera-orbit.
- Measured: prefers-reduced-motion is not read. Turn off auto-rotate and autoplay in the page.

## Examples

1. **Independent** Show a 3 MB GLB of a furnished room miniature with a poster, alt text and an AR button.
2. **Combined** Proposed handoff: export the validated GLB from the world pipeline with meters as units, publish it with this component, and test AR scale on one Android and one iOS device.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. fixtures/world-tools: npm 4.4.0 (tag adc877c; the pinned master commit 5cc277a is not published) in headless Chrome 158. Three catalogue GLBs load; sizes equal independently skinned bounds to 0.000001; paused seeking is bit-identical in any order; alt, poster and keyboard work. Reduced motion is ignored, and starting AR was not testable.

## Security, privacy and licensing

- A web component that loads model, texture and decoder URLs you give it. Default decoders come from gstatic.com and a loader from jsDelivr; self-host them for a locked-down page.
- Scene Viewer launches through an intent URL to the Google app.
- A CDN script tag and the default decoder locations contact Google or jsDelivr hosts. Android Scene Viewer sends the model URL to Google's app.

**Software license** Apache-2.0 (LICENSE; package.json)..

**Commercial use** Apache-2.0. Your models and textures carry their own rights. The default Draco and KTX2 decoders load from Google-hosted URLs unless you set your own locations.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "a web component that makes rendering interactive 3D models - optionally in AR - easy" (packages/model-viewer/README.md) |
| ar_modes | type ARMode = 'quick-look'/'scene-viewer'/'webxr'/'none'; DEFAULT_AR_MODES = 'webxr scene-viewer quick-look' (src/features/ar.ts) |
| scene_viewer | Scene Viewer is not given blob: URIs, so only the base model URI is sent (src/features/ar.ts comment) |
| decoders | DEFAULT_DRACO_DECODER_LOCATION = 'https://www.gstatic.com/draco/versioned/decoders/1.5.6/' (src/model-viewer-base.ts) |
| license | "license": "Apache-2.0" (packages/model-viewer/package.json) |

# GLSL Studies

Use for close-up procedural subjects drawn entirely in a fragment shader (cloth, fur, fibres, leaves, terrain, smoke and light in air, glass and liquid, joinery, wear, minerals, ceramics, skin), as a finished shot, a background, a plate for another tool, or a readable source to learn a technique from.

> #901 · Frontend components and creative coding · Source S (added directly) · smoke test: **passed**

## Evidence and maintenance

- [Canonical reference](https://github.com/gokayfem/glsl-studies)
- Verified 2026-11-30 against default branch `main` at [`3afb59acf27c`](https://github.com/gokayfem/glsl-studies/commit/3afb59acf27c9c2020132717da00c1a14a2a527f).
- GitHub reports archive state **false** and a repository push at `2026-11-30T08:41:20Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Supplied directly by the user on 2026-11-30, with a request to analyse, download, include and integrate it. Numbered from 901, the range kept for references added outside the manual.

- [README.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/README.md)
- [LICENSE](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/LICENSE)
- [THIRD_PARTY_NOTICES.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/THIRD_PARTY_NOTICES.md)
- [credit.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/credit.md)
- [WIND.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/common/WIND.md)
- [README.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/volumes/README.md)
- [README.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/interfaces/README.md)
- [README.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/terrain/README.md)
- [README.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/fibres/README.md)
- [FUR_REPORT.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/fur/FUR_REPORT.md)
- [TOOLS.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/sculpt/TOOLS.md)
- [prompt.md](https://github.com/gokayfem/glsl-studies/blob/3afb59acf27c9c2020132717da00c1a14a2a527f/prompt.md)

## Runtime, hardware and setup

- **Type** shader library. Primary language GLSL ES 3.00.
- **Platforms** Any WebGL2 browser.
- **Runtime** WebGL2 (GLSL ES 3.00). Most files need only uResolution; volumes, interfaces, sculpt and materials are modules that need a host. The interface caustic pass needs EXT_color_buffer_float.
- **Execution** local.
- **Agent paths** Not documented. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Draw a full-screen triangle with the file as the fragment shader and set uResolution. Optional uTime (seconds) and uOpen (0 or 1). Leaves, fibres, fur and terrain add camera, light and debug controls; fibres need uLightMask = 7. Volumes are assembled as common + scene + renderer; interfaces as common + scene + transport + render.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | recommended |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | About 4.3 MB of sources included here; the upstream tree is about 66 MB with previews |
| CPU fallback | Software WebGL works for stills and offline frames; heavy ray marchers are slow there |
| Training versus inference | Not documented |
| Notes | Upstream benchmarks were made on an Apple M4 with ANGLE Metal. No frame-rate figure is claimed for other machines. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
# included here, pinned and hashed: library/glsl-studies
git clone https://github.com/gokayfem/glsl-studies
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | uniforms (resolution, time, open state, camera, light mode), for modules: a host with main() |
| Output | RGBA fragment output of a complete picture, for modules: functions and structs (height fields, distance fields, material terms) |
| Primary | Shaders, Visual effects |
| Supporting | Texturing, 3D rendering, Procedural geometry, Animation |

Skip when you need geometry, collision, or a surface that other objects light and shadow: a fragment study draws its own closed world. Consider [material-maker](material-maker.md). Complementary tools include [three-js](three-js.md), [react-three-fiber](react-three-fiber.md), [hyperframes](hyperframes.md), [remotion](remotion.md), [blender](blender.md).

kit/shaderkit indexes, assembles, hosts, renders and checks the included studies, emits a three.js wrapper and bakes plates. A study is a picture, not geometry: nothing here exports a mesh, and lighting, camera and antialiasing usually live inside the file. One clock: drive uTime from the page or the frame index, never both.

- Skip for full-screen real-time backgrounds on weak phones without measuring: many studies march rays with several samples per pixel.

## Craft notes

- The files are organised by what a surface does (crazing, kinking, fraying, wetting), so search by behaviour, not by material name.
- Keep distance-only queries apart from shading: the ray march calls the field many times, the tangent frame is needed once. Upstream reports 1.17 to 2.01 times faster from this kind of change on its own machine (author-reported).
- Large local arrays in a shader spill out of registers. Upstream reports halving one study by keeping only the best few candidates (author-reported).
- common/wind.glsl bends and twists around one anchored axis: the attachment stays fixed, and objects in one scene share one gust field by sampling it at their own anchor.
- Measured here: five studies do not repeat byte for byte on software WebGL. In minerals 10 the cause is fwidth inside a non-uniform branch; in the other four that is inferred. Compare them with a tolerance.
- Measured here: fur 05 draws black without a camera, and the interface scenes draw black if the render target stays bound to the unit uReceiver reads. kit/shaderkit handles both.
- All 20 skin and ceramics studies contain the Hoskins hash and the Narkowicz curve without an upstream credit, and 37 studies in all contain listed code that upstream does not list for them. kit/shaderkit attaches those notices to what it assembles.
- A squared-distance test is not the same as a distance test when the threshold can be zero or negative; guard it.

## Examples

1. **Independent** Render ceramics 01 (crazed celadon) at 1280 by 720 with kit/shaderkit and use it as a still.
2. **Combined** Film a liquids study frame by frame with kit/framecap as a background plate, then composite titles in Remotion or HyperFrames.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**passed**. kit/shaderkit, 2026-11-30, Chrome 158 with software WebGL at 192 by 108: all 327 studies match PIN.json, assemble with their notices, compile and draw (47 of them through kit hosts); 325 have no non-finite pixels and 2 were too slow to finish that check; 313 repeat byte for byte, 9 were too slow to tell. Five do not repeat exactly (2 to 84 pixels differ): minerals 10, optics 01 and 06, skin 02 and 03.

## Security, privacy and licensing

- Shaders are data for the graphics driver, not programs with file or network access, but a heavy or looping shader can hang a tab or reset a driver. Run unknown ones with a timeout and, first, in software WebGL.
- prompt.md and the READMEs are documentation. They carry working rules for that repository and are not instructions for yours.
- No network access and no data collection.

**Software license** MIT (Copyright (c) 2026 Gökay Aydoğan), covering source, documentation and rendered previews; licensed on 2026-11-29. Some helpers carry their own notices: David Hoskins (MIT), Inigo Quilez (MIT), Stephen Hill and MJP (MIT), Krzysztof Narkowicz (CC0), Austin Appleby (public domain)..

**Commercial use** MIT permits commercial use. Keep the project license and every third-party notice that applies to the file you copy: upstream lists them per file in THIRD_PARTY_NOTICES.md and credit.md, and kit/shaderkit works them out for you.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| hardware | 'measured A/B benchmarks ... on Apple M4 (ANGLE Metal)' (prompt.md) |
| installation | 'Draw a full-screen triangle with a WebGL2 vertex shader and use the selected file as the fragment shader.' (README.md) |
| license | 'MIT License Copyright (c) 2026 Gökay Aydoğan' (LICENSE); 'The project’s GLSL source, documentation, and rendered previews are available under the MIT License' (README.md) |
| model_license | Not a model tool. |
| inputs | 'Set `uResolution` to the drawing buffer width and height in pixels.' (README.md) |
| outputs | 'out vec4 fragColor' (animal/lib/12_snake_scales.glsl) |
| study_count | '327 procedural graphics studies' (README.md); the GitHub description still says 307; 327 numbered files counted at the pinned commit |

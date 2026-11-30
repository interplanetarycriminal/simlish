# World-tools fixture

This fixture runs upstream world-building tools in a browser and measures what they really do: EZ-Tree, model-viewer, the KayKit City Builder Bits and Furniture Bits, and the PlayCanvas engine that SuperSplat pins. It asks the questions a world needs answered before it trusts a tool: is it repeatable, can one frame clock drive it, what size is it, does it line up, does it instance, and what breaks quietly.

It is a smoke test of the upstream tools, not a reimplementation. The only upstream code that runs is the pinned builds below, fetched by headless Chrome at run time. Nothing is installed, and no upstream file is saved or committed. The screenshots in `out/` are our renders.

## Run it

Requirements: Node 22 or newer, Chrome or Chromium (set `CHROME` if it is not found) and network access to cdn.jsdelivr.net, esm.sh, data.jsdelivr.com and api.github.com. model-viewer loads `../blender-glb/out/toy_limb.glb`, `../character-studio/out/skerry.glb` and `../../kit/popup/out/lantern-rock.glb`. The optional splat check needs Python with numpy and scipy for [kit/splatview](../../kit/splatview/README.md).

```sh
node run.mjs                              # everything
node run.mjs --only kaykit,model-viewer   # a subset; other tools keep their last entries
node run.mjs --evidence <folder>          # also compare the KayKit trees with saved GitHub trees (TREE.txt)
node run.mjs --offline                    # blocks every outside host; must report NOT RUN and exit 2
```

A full run takes 3 to 8 minutes, depending on how busy the CPU is. Exit codes: 0 all gates and controls pass, 1 one failed, 2 a required tool was NOT RUN (CDN or offline). A NOT RUN is never a pass. `--offline` writes `out/offline.json` and leaves the recorded evidence alone.

| File | Role |
| --- | --- |
| `run.mjs` | Runs the checks, computes the expected values independently and writes the evidence |
| `pages/shared.js` | Pins with SHA-256, CDN failure handling, mesh measurements, our own GLB reader |
| `pages/solid.js` | Triangles, vertical rays and flat-area histograms on raw glTF data |
| `pages/eztree.html`, `modelviewer.html`, `kaykit.html`, `splat.html` | One probe page per tool |
| `out/result.json` | `pass`, `checks`, `not_run` and `findings` |
| `out/<tool>.json` | Measurements per tool |

Every check has a kind. A **gate** must pass: the tool has to do it, or our measurement has to agree with a second implementation. A **control** is a defect we planted, and PASS means the measurement caught it. A **property** is an upstream fact. A property that says FAIL is a recorded finding about the tool, not a broken fixture, so top-level `pass` can be true beside failed properties. Read `findings`.

## Pinned versions

| Tool | What ran | Relation to the catalogue pin |
| --- | --- | --- |
| EZ-Tree (159) | npm `@dgreenheck/ez-tree` 1.1.0 from jsDelivr, SHA-256 checked (gitHead `89083a0`, tag v1.1.0); and commit `dcf309b` built by esm.sh | The pin `dcf309b` is 10 commits after v1.1.0. Its changelog calls it 2.0.0, but npm's latest is 1.1.0 and its `package.json` still says 1.1.0. |
| model-viewer (165) | npm `@google/model-viewer` 4.4.0 `dist/model-viewer.min.js`, SHA-256 checked (gitHead `adc877c`, tag v4.4.0) | The pin `5cc277a` on master diverges from that tag (12 commits ahead, 1 behind) and is not published. |
| KayKit City Builder Bits (155) | glTF files at `6397691` through jsDelivr | Exactly the pin |
| KayKit Furniture Bits (154) | glTF files at `96d5930` through jsDelivr | Exactly the pin |
| SuperSplat (163) | Not the editor. PlayCanvas engine 2.24.3, SHA-256 checked: the version SuperSplat 3.9.2 pins at `70bbed7` | Renderer only |
| three.js | 0.187.0, SHA-256 checked | |

## Results

Recorded on 2026-11-30 with Chrome 158 headless (SwiftShader WebGL). Run with `--evidence`, which adds 2 gates: gates 67 of 67, planted controls 17 of 17, properties 16 pass, 49 fail (findings) and 2 unknown. The offline run reported NOT RUN for every tool and exited 2.

| Tool | Check | Result | Key numbers |
| --- | --- | --- | --- |
| EZ-Tree | Seeded geometry | Pass, both builds | SHA-256 of all position, normal, uv and index bytes: identical for 6 seeds on repeat, regeneration, interleaving and a fresh browser; 6 of 6 seeds differ |
| EZ-Tree | Triangle counts | Pass | All 16 presets equal a count derived from the parameters alone: 3,616 (Aspen Small) to 22,566 (Oak Large) |
| EZ-Tree | GLB round trip | Pass | Three's exporter to GLTFLoader and to our own reader: same triangles, same bounds, 0 position difference |
| EZ-Tree | Wind | Seekable | `update(t)` sets one uniform. Nothing moves it alone. Same `t` gives identical pixels in any order and in a fresh browser |
| EZ-Tree | Textures | 1.1.0 pass, commit fail | 1.1.0 embeds five 1024 px maps as data URIs. The commit bundles none, and the CDN serves its texture paths as Git LFS pointer text |
| EZ-Tree | Units | Fail | Oak Medium is 64.7 units tall (71.7 at the commit), bushes 18 to 31. About 0.31 gives a 20 m oak |
| EZ-Tree | Instanced leaves | Fail, one-line fix passes | 3 instances: leaf pixels 0 / 4654 / 0 instead of 4654 each. With the fix, 0 pixels differ from meshes |
| EZ-Tree | 200 Oak Small | Measured | 2 draw calls as instances, 400 as clones, 1,361,200 triangles either way; clones add 402 geometries |
| model-viewer | Load, size, clips | Pass, 3 of 3 models | `getDimensions()` equals our own skinned bounds to 0.000001 units; clip names match the files |
| model-viewer | Paused seeking | Pass, 3 of 3 | Bit-identical captures out of order and in a fresh browser, with drawn pixels counted |
| model-viewer | Accessibility | Pass | `alt` becomes the name of a focusable `role="img"`; Tab, arrows and Page Down work; a status says "View from stage left"; the poster is a labeled button |
| model-viewer | Reduced motion | Fail | In 1.5 s, auto-rotate turned 0.147 rad and the clip advanced 1.50 s with `prefers-reduced-motion`; 0.149 rad and 1.52 s without |
| model-viewer | AR | Button only | Scene Viewer button on an Android user agent; none on desktop, for WebXR, or for Quick Look headless. Starting AR is UNKNOWN |
| KayKit | Inventory | Pass | City 41 glTF (33 without the `_withoutBase` variants, README says 32+), furniture 53 (50+). All 94 load; two readers agree on triangles and bounds |
| KayKit | Grid module | Pass | 2 x 2 units, side planes off by at most 2.4e-7. 15 open road edges and 13 closed edges each share one profile over 401 samples |
| KayKit | Toy city | Pass | 49 tiles, 84 neighbor pairs: gap 2.4e-7, step 1.3e-7, 0 color mismatches, 0 background pixels of 541,696. 47 draw calls instanced against 161 |
| KayKit | Human scale | Fail | City door is 0.499 units: about 4.25 times too small. Furniture seats fit meters, the rest does not |
| PlayCanvas | Splat PLY | Pass (optional) | 48,000 splats and bounds match our parser; sphere colors within 1 of 255; a mesh PLY is refused |

![The toy city built from the KayKit grid module with InstancedMesh](out/kaykit-city.png)

The layout is computed. `run.mjs` measures which sides of each road tile are open, then picks tile and rotation from a road mask. The wooden plinth and table are ours.

## What we planted, and what caught it

| Defect | Caught by |
| --- | --- |
| Seed 35729 changed to 35730; one vertex moved by one unit in the last place | Geometry hash |
| Wind and animation driven by the wall clock | Pixel hashes of repeated times |
| A chair at 1.5 times and in centimeters; model-viewer `scale` of 1.1 | Seat height range; dimension check |
| A road tile shifted 0.05, 0.01 and 0.001, and raised 0.01 | Side planes, edge profiles, world-space gaps; background pixels at 0.05 (318 pixels, see [the control image](out/kaykit-seam-control.png)) |
| One instance moved by 0.1 | Pixel difference (4,452 against a tolerance of 512) |
| An upside-down splat PLY | Projected colors |
| The CDN blocked | Reported as NOT RUN |

## Using each tool safely

| Tool | Do this | Because |
| --- | --- | --- |
| EZ-Tree | Store preset JSON, seed and build together | The same preset and seed give different trees in 1.1.0 and at the commit (Oak Small 44.7 and 50.9 units tall) |
| EZ-Tree | Render once, call `update(t)`, then keep the next frame. Repeat after every `generate()` | `update` is ignored until the leaf shader has compiled, so the first offline frame is at t = 0 |
| EZ-Tree | To instance leaves, insert `#ifdef USE_INSTANCING mvPosition = instanceMatrix * mvPosition; #endif` before `mvPosition = modelViewMatrix * mvPosition;` in `onBeforeCompile` | The leaf material replaces `project_vertex` and drops `instanceMatrix` |
| EZ-Tree | Build meshes from its geometry instead of `clone()` | A clone has two extra empty meshes, and its `update()` does nothing |
| EZ-Tree | Keep leaves under 65,536 vertices per tree | Indices are always 16-bit. A dense oak with 453,024 leaf vertices is corrupted silently |
| EZ-Tree | Export before the first render (1.1.0), and expect a still tree | After a render the GLB carries 19 KB of GLSL in its extras. Wind is a shader, so no clip is exported. The textured GLB is 6.9 MB because maps become PNG |
| EZ-Tree | Do not expect closed meshes, and check pines and Bush 3 | Trunks are open tubes. Pines have 8 degenerate triangles each and Bush 3 has 198. Bushes reach 0.02 to 3.2 units below ground |
| EZ-Tree | Vary seeds in a forest | Wind noise is sampled in local space, so copies sway in perfect step |
| model-viewer | Set `interaction-prompt="none"` for captures | `camera-controls` swings the camera after 3 s, even when paused: 6 captures of one time, 6 images |
| model-viewer | Wait two animation frames after `currentTime = t` | `toBlob()` straight after returns the previous frame |
| model-viewer | Set `ModelViewerElement.minimumRenderScale = 1` | On slow frames a 1400 x 1000 element was captured at 1106 x 790, 868 x 620 and 700 x 500 |
| model-viewer | Set `camera-target` and `camera-orbit` for clips that move the root | Framing uses the stored pose. Skerry's hover plays 2.4 units up, out of view: an empty canvas, no error |
| model-viewer | Handle reduced motion in the page | It does not read `prefers-reduced-motion` |
| model-viewer | Use a file or base64 poster | A quoted SVG data URI breaks its unquoted CSS `url()` |
| KayKit | Assign one shared material per pack | GLTFLoader made 41 textures for 41 city files that name one atlas. Instancing is safe otherwise |
| KayKit | Scale the city by about 4.25 and furniture by about 0.9, or restyle | See the next section |
| KayKit | Lift cars by 0.061 plus the road surface (0.07) | Car pivots sit above the tires |
| KayKit | Leave room beside buildings D to H | E to H are 2.007 wide and D is 2.02 deep, so cornices overlap neighbors by 0.007 |

## Scale of the KayKit packs

City cues, as meters per unit needed: door 4.07, storey 4.43, bench seat 4.5, car length 4.8, two-lane road 3.61, hydrant 3.34. The middle is 4.25, where a road tile is 8.5 m. The door is measured on all 8 buildings and is the same on each (0.499 units).

| Furniture cue | Units | People need (m) | Factor |
| --- | --- | --- | --- |
| Chair seat | 0.499 | 0.40 to 0.51 | 0.91 |
| Couch seat | 0.499 | 0.38 to 0.50 | 0.88 |
| Coffee table | 0.50 | 0.35 to 0.50 | 0.85 |
| Table top | 1.00 | 0.71 to 0.76 | 0.74 |
| Bed, length x width | 3.0 x 1.6 | 1.9 to 2.15 x 0.8 to 1.1 | 0.68, 0.59 |
| Chair width | 0.75 | 0.40 to 0.58 | 0.65 |
| Floor lamp | 2.52 | 1.4 to 1.8 | 0.63 |

No single factor makes the furniture human: it is chunky by design. The table is 2.0 times the seat height, where people use about 1.65. The two packs are also not on one scale, so a chair needs about 0.21 to fit inside a city building. The red figures below are 1.7 m tall.

![Furniture as delivered, next to a 1.7 m figure on a 1 m grid](out/kaykit-furniture-scale.png)
![City pieces scaled by 4.25, next to a 1.7 m figure](out/kaykit-city-scale.png)

## More pictures

`out/ez-tree-npm.png` and `out/ez-tree-sha.png` show the same presets in both builds (the second without textures, as delivered). `out/ez-tree-instancing.png` shows the instanced leaves before and after the one-line fix. `out/model-viewer.png` shows the three catalogue models, and `out/playcanvas-splat.png` the splat scene.

## Not run

- **SuperSplat editor (163).** It is an application without a pinned CDN build. Only its engine ran, on our own PLY.
- **OpenSCAD WASM (161).** The openscad organization publishes no npm package, and its WebAssembly releases are zip files. The npm copies are third-party repackages with no link to the pinned commit.
- **AR on devices, and Draco, KTX2 or Meshopt models in model-viewer.** UNKNOWN. By default the component fetches those decoders from www.gstatic.com.

## Limits

- Network is required. jsDelivr files are checked by SHA-256 where the table says so. esm.sh builds the EZ-Tree commit itself, so that build could change. The KayKit files are pinned by commit, not by hash.
- Identical pixels are expected only on one machine, browser build and graphics backend (SwiftShader here). Draw calls and triangles carry over; `softwareFrameMs` in the evidence does not.
- The 0.001 tile shift is caught by numbers but shows as 1 pixel, so do not rely on pixels alone for seams.
- Instances and meshes differ in 124 of 1,024,000 pixels of the city, at edges, from float rounding.
- Human ranges are common furniture and building sizes, used as plausibility ranges, not as a standard.
- EZ-Tree was tested on geometry, wind, export and instancing. Its shadows, trellis forces and web app were not.
- The KayKit sample is every glTF file. FBX and OBJ were counted, not loaded. The paid extras were not touched.
- KayKit assets are CC0 (each pack's `LICENSE.txt`), EZ-Tree and PlayCanvas are MIT, model-viewer is Apache-2.0.

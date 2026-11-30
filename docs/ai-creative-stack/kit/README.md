# The kit: our own versions

Original, working implementations of what the catalogue's key tools do. Each was written for this catalogue from first principles, not copied from the upstream project it stands in for. Each tool runs locally and offline, and has a README and a test that builds its own fixtures and checks real properties of the output.

```sh
python kit/run-tests.py            # all 28 tool tests; writes kit/results.json
python kit/run-tests.py remesh     # one tool
```

## The 3D chain

```text
image ──inflate3d──▶ GLB v1 ──remesh──▶ GLB v2 (budget) ──autorig──▶ GLB v3 (rig + clip)
                                   │                                       │
                                   ├──mesh2splat──▶ Gaussian PLY ──▶ splatview
                                   └──validate_asset.py (Blender) ◀────────┘
materialforge ──▶ tileable PBR maps            assetpipe runs the whole chain per image, with manifests
```

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [inflate3d](inflate3d/README.md) | One image to a closed, textured GLB by inflating the silhouette; optional depth map | SAM 3D Objects, Stable Fast 3D, TRELLIS.2 |
| [remesh](remesh/README.md) | Quadric-error decimation to a face budget, manifold-safe, UVs kept | MeshAnything V2, Blender retopology |
| [autorig](autorig/README.md) | Centreline bone chain, our own segment weights, swim or bend clip; GLB and FBX | UniRig |
| [materialforge](materialforge/README.md) | Six tileable PBR presets with correct color spaces and normals from height | Dream Textures |
| [splatview](splatview/README.md) | Mesh to 3D Gaussian Splatting PLY, synthetic scenes, and our own WebGL2 splat renderer | Gaussian Splatting viewers |
| [assetpipe](assetpipe/README.md) | JSON workflows over image batches, a versioned manifest per asset, rejects with reasons | ComfyUI-3D-Pack batch processing |

## Design, motion and intelligence

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [designlint](designlint/README.md) | 17 deterministic rules on rendered pages at four widths, tiered Floor, Reflex and Finish | Impeccable's detector, Hallmark's gates |
| [tokenextract](tokenextract/README.md) | Color, type, spacing, radius, shadow, breakpoint and motion tokens from a page; DTCG JSON, CSS and a draft DESIGN.md | Designlang (design-extract) |
| [framecap](framecap/README.md) | Frame-exact video of any seekable page or CSS animation; H.264, ProRes 4444 alpha, PNG; audio mux; ffprobe checks | HyperFrames and Remotion rendering, Motion Canvas export |
| [silencecut](silencecut/README.md) | Silence-based cutting with an EDL, 30 ms fades, A/V sync and a self-checking render | Video Use's editing pass |
| [sketchy](sketchy/README.md) | Seeded hand-drawn SVG shapes and paths with hachure and zigzag fills | Rough.js |
| [projectgraph](projectgraph/README.md) | Local knowledge graph of files, headings, symbols, links and imports, with BM25 search | Graphify |
| [decisionlog](decisionlog/README.md) | Append-only, hash-chained, approval-gated decision log with private-text stripping | Claude Mem |
| [specflow](specflow/README.md) | Constitution, spec, clarify, plan, tasks and a traceability check | Spec Kit |
| [workledger](workledger/README.md) | Work packages checked for cycles and scope overlap, run in waves under a monitor, with an execution ledger, a decision log that needs two alternatives, and a measured comparison with direct execution | The strategy layer (no upstream reference) |

## Visual direction and spatial production

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [designmd](designmd/README.md) | Parses, lints, diffs and exports `DESIGN.md`: CSS, Tailwind 3 and 4, DTCG, plus Three.js materials and lights, a Blender script and GSAP easing, which upstream lacks; builds a `DESIGN.md` from tokenextract's tokens | The DESIGN.md CLI |
| [tunepanel](tunepanel/README.md) | An accessible live parameter pane, plus frozen, hashed presets that validate in Node and the browser and drive repeatable renders with no pane | Tweakpane |
| [roomkit](roomkit/README.md) | A measured room spec to a GLB and a Three.js viewer, measured back from the geometry, with matched-camera scoring and a heatmap that shows where the model disagrees with the evidence | 3D Model Anything's scan-to-threejs loop |

## Verifiable Blender engineering

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [meshgate](meshgate/README.md) | Measures a mesh against a spec in 11 gates with PASS, FAIL, UNKNOWN or N/A: dimensions in world or oriented frames per part and assembly, edges after welding, winding, scale-aware degeneracy, shells, an exact self-intersection test, sampled wall thickness and part clearance, solid semantics, a GLB round trip and skin weights. Records the real Blender runtime, measures evaluated geometry inside Blender, and renders a six-view contact sheet on CPU for a person to judge | The V12 package's starter mesh gate and Blender probe, and the analysis half of the 3D-Print Toolbox; uses trimesh to load files |

## Characters

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [retarget](retarget/README.md) | Maps BVH or joint tracks onto a named rig: rest poses, proportions, units, axes, rates, root scale, two-bone contact locking. Measures slide, penetration, flips, drift and bone lengths, and writes a performance manifest | The retarget stage between MoMask, 4D-Humans, FreeMoCap or Rokoko and Blender |
| [springbake](springbake/README.md) | Deterministic spring chains for cloaks, tails and antennas with colliders and angle limits, baked to a glTF clip | Spring Bones, for offline motion |
| [charbudget](charbudget/README.md) | A census of a GLB against a target budget: geometry, sections, textures, UVs, skin, clips, sockets and events. Unmeasured values stay null | The V9 and V10 character contracts (no upstream reference) |
| [atlaspack](atlaspack/README.md) | Packs textures into shared atlases, remaps UVs, checks mip bleed and proves the result by rendering both | Material Combiner |

## Paper, loops and lessons

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [popup](popup/README.md) | Pop-up spreads from five fold mechanisms, solved rigidly at any opening angle; seekable scene, film, GLB and cut pattern | papercraft's fold checks, for pop-up books |
| [loopgate](loopgate/README.md) | Fifteen checks on frames, video or a seekable page: seam, duplicated end frame, seeking, dropped frames, alpha edges, flicker, container | The V13 loop and alpha contract (no upstream reference) |
| [lessonkit](lessonkit/README.md) | A lesson player and a browser checker: model against independent cases, readouts and drawing against the model, keyboard, reduced motion, widths, film | Anatomy's checks and the V14 lesson contract |

## Runtime proof

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [runtimegate](runtimegate/README.md) | Build, asset and runtime gates on a locked contract: hashed evidence, build identity, telemetry order and units, logs, repeated runs, comparison of two implementations | The V15 package's synthetic gate, and CraftBench-UE's method for your own features |

## Specs and oracles

| Tool | What it does | Stands in for |
| --- | --- | --- |
| [oraclegate](oraclegate/README.md) | Runs any implementation, case by case in its own process with a timeout, against an independent answer key: exact or tolerance comparison, invalid inputs that must be rejected, and an oracle locked by SHA-256 so changed expected values give NEEDS_REVIEW until relocked with a recorded reason. Also lints scope manifests and evidence ledgers, with a secret scan | The V12+ package's synthetic frame-clock unit test and its scope, evidence and spec templates (source I) |

## Skills

Guidance-type references are skills upstream, so our versions are skills too, written to drive the kit's tools.

| Skill | Stands in for |
| --- | --- |
| [creative-direction](skills/creative-direction/SKILL.md) | Taste Skill, Anthropic Frontend Design, UI/UX Pro Max, Meng To's direction skills |
| [design-critique](skills/design-critique/SKILL.md) | Impeccable's commands, Hallmark's fresh review |
| [blender-craft](skills/blender-craft/SKILL.md) | Blender Skills, Blender MCP's agent loop, Dream Loop's generate-and-judge cycle |
| [shot-planning](skills/shot-planning/SKILL.md) | Video Shotcraft's planning, HyperFrames and Remotion workflows, Video Use's pass |

## Coverage of the 133 references

| Covered by the kit | References |
| --- | --- |
| A kit tool | SAM 3D Objects, Stable Fast 3D, TRELLIS.2 (inflate3d) · MeshAnything V2 (remesh) · UniRig (autorig) · Dream Textures (materialforge) · Gaussian Splatting (splatview, viewing only) · ComfyUI-3D-Pack (assetpipe) · Impeccable, Hallmark (designlint) · Designlang (tokenextract) · HyperFrames, Remotion, Motion Canvas (framecap) · Video Use, Scarlet's cutting (silencecut) · Rough.js (sketchy) · Graphify (projectgraph) · Claude Mem (decisionlog) · Spec Kit (specflow) · DESIGN.md (designmd) · Tweakpane (tunepanel) · 3D Model Anything, without the LiDAR capture app (roomkit) · trimesh, which meshgate uses to load files and extends with the checks it lacks (meshgate) |
| A kit skill | Taste Skill, Anthropic Frontend Design, UI/UX Pro Max, Meng To Skills, Blender Skills, Blender MCP, Dream Loop, Video Shotcraft, Remotion's skills, and the film pipelines anything2explainer, OneTake, Huashu Motion, Lemo Opuscar and cinetic (shot-planning plus framecap cover their render path, not their styles, narration or music) |
| Used as is, not rebuilt | Three.js and FFmpeg are the runtimes the kit is built on. GSAP is used as is too: framecap seeks GSAP pages. Motion, Theatre.js and React Three Fiber are seekable libraries that framecap's approach already covers (tested in fixtures/expressive-motion) |
| Not rebuilt | Penpot, Open Design and Stitch (design applications and hosted generation); Figma Context MCP (needs Figma); Astryx, Magic UI, React Bits and 21st MCP (component libraries, which are project-specific by nature); Sakuga VFX and Line Art Animation (hand-crafted art styles); Anatomy (explainer illustration); tldraw (a full canvas SDK; a JSON shot manifest covers the planning need); vork (a GPU renderer; Three.js and Blender are the kit's renderers); Real-ESRGAN (needs a trained super-resolution model); OpenScreen and EffectCraft (desktop applications); ComfyUI (assetpipe batches the kit's own tools, not diffusion graphs); Awesome DESIGN.md and Awesome Claude Skills (curated lists; the kit's skills are our own small collection). The game references (engines, physics, editors, audio, Ink, servers) and pixelfx, motionmaxxing and reanimate: mature libraries and editors with no gap to fill; the fixtures test them directly instead |
| A kit tool or fixture (V8 to V15) | MoMask, 4D-Humans, FreeMoCap and Rokoko output (retarget takes the motion; it does not capture or generate it) · Spring Bones (springbake) · Material Combiner (atlaspack) · papercraft (popup, for pop-up books) · Auto-Editor (silencecut) · Every Frame is Code and Motion Lab's frame capture (framecap) · Tweakpane (tunepanel) · DESIGN.md (designmd) · 3D Model Anything's measured rooms (roomkit) · trimesh (meshgate) · CraftBench-UE's method (runtimegate) |
| Used as is (V8 to V15) | Blender and its bundled glTF exporter, and Unreal Engine 5.7.3 (the door fixture) |
| Not rebuilt (V8 to V15) | Trained models: FLUX, TripoSG, TripoSR, TRELLIS, Hunyuan3D-2 and 2.1, SMPL-X, Audio2Face-3D, MMAudio, RIFE, rembg. Blender add-ons: Ucupaint, UVgami, Sverchok, Tissue, LightStudio, Camera Shakify, ActionPoser, AnimAide, GameRig, BlenRig, PSK/PSA, the MCP Bridge and the Assembly Skill. Capture hardware: FreeMoCap, Rokoko. Applications and libraries: Excalidraw, tldraw, Lottie Web, Effekseer, Taichi, Colour. Direction skills and style libraries: CineCode, Marketing Videos, Cinematic Video Skill, Video Motion Craft, ESCAPEMENT, anidoodle, mg-styles-15, unslop |
| Strategy layer | No reference; the recovered @0xCodio article (source H) turned out to be about verifiable Blender work, not this layer. workledger is the kit's own runner for it |

## Test results

One full run of `python kit/run-tests.py` on 2026-11-30: **27 of 27 tools pass** in about 36 minutes on a machine that other jobs kept busy. Windows 11, Python 3.14, Node 24, Chrome 158 headless with software WebGL, Blender 5.2.2, FFmpeg 7.1.

| Tool | Checks | Time | Key result |
| --- | --- | --- | --- |
| inflate3d | 9/9 | 40 s | Watertight; silhouette IoU 0.913; Blender Floor and Reflex pass |
| remesh | 17/17 | 39 s | 8,032 → 1,600 faces, mean error 0.044 % of size, 99.4 % volume kept |
| autorig | 12/12 | 29 s | Root at the head; tail sweeps 0.10 m; weights normalized, at most 4 influences |
| materialforge | all | 20 s | Six presets tile in both directions; normals unit length within 0.0063 |
| splatview | 6/6 | 24 s | Texture colors 98.7–100 % correct; renders byte-identical when repeated |
| assetpipe | 15/15 | 144 s | Two toys accepted, empty image rejected with a reason, stages byte-repeatable |
| designlint | 24/24 | 4 s | Bad page: every planted problem found; clean page: zero findings |
| tokenextract | 31/31 | 3 s | Planted brand colors, spacing scale, fonts, radii, breakpoint and easing recovered |
| framecap | 6/6 | 43 s | CSS within 0.27 px, GSAP within 0.054 px; ProRes alpha; audio mux |
| silencecut | 6/6 | 4 s | Three segments found; click-free cuts; A/V sync off by 0 frames |
| sketchy | 5/5 | 2 s | Deterministic by seed; 0 of about 26,000 fill samples outside their shapes |
| projectgraph | 32/32 | 5 s | Catalogue graph with 0 broken links; the right Gaussian docs ranked first |
| decisionlog | 39/39 | 4 s | Tampering detected; private text never written; redaction keeps the chain valid |
| specflow | 29/29 | 4 s | Full flow traced; all five planted breaks fail `analyze` |
| workledger | 17/17 | 6 s | Governed 8 attempts against 16 for direct execution on 7 packages; repeated failure stopped early, out-of-scope write caught, blocked dependent skipped |
| designmd | 65/65 | 9 s | 15 planted problems found, clean file zero; #808080 → 0.2158605; Three.js and Blender colors within 1e-6; easing within 4.4e-6 of Chrome's; catches circular references and motion problems the official CLI 0.4.0 misses |
| tunepanel | 51/51 | 6 s | Browser and Node presets byte-identical with the same SHA-256; six planted bad presets each refused with their own code; two fresh renders from one preset byte-identical |
| roomkit | 49/49 | 17 s | 48 of 48 measurements within 1 mm of the spec; identical model scores 1.0; a wall moved 20 cm and a window moved 30 cm found, with the hottest heatmap region 10.8 to 47.6 times the image-wide rate on the moved element |
| meshgate | 78/78 | 110 s | 21 fixture runs give the expected verdict on every gate; 0 crossings on clean cube, sphere and torus, 12 and 32 on the planted overlaps; 0.4 mm wall and 0.2 mm gap measured exactly; split-vertex STL welds 36 to 8 vertices; GLB round trip residual 0; real Blender 5.2.2 probe, evaluated-versus-exported check and CPU contact sheet; the V12 starter caught 1 of 6 planted defects on the same fixtures |
| retarget | 72/72 | 66 s | Closed-form retarget within 0.0002 mm; Blender and Three.js agree within 0.012 mm; small character's worst slide 43.9 to 0 mm; 35 of 35 planted failures caught, 18 clean bakes unflagged |
| charbudget | 97/97 | 66 s | A 7,588-triangle, 63-joint character; trimesh and Blender agree; 47 planted defects caught; 40 damaged files handled without a crash. On the character-studio GLB, which it had never seen, it counts the 56,088 triangles and 111 draws that three.js measured |
| springbake | 42/42 | 142 s | Pendulum within 0.013% of closed form; length drift 2e-15; penetration 0.88 mm against 189 without colliders |
| atlaspack | 47/47 | 146 s | 7 materials to 4, color error 0.49 of an 8-bit step, SSIM at least 0.9999; texture memory rose from 7.98 to 9.33 MiB |
| popup | 38/38 | 27 s | Five mechanisms, nested three deep; within 5.5e-12 mm of an independent solver; hinge gap 6.9e-7 mm; 13 planted spec defects caught |
| loopgate | 77/77 | 149 s | Fifteen checks; every planted defect caught; no clean case flagged, including a hard cut and a fast loop |
| lessonkit | 61/61 | 1155 s | Two lessons: involute gears within 9e-14 mm of closed form with no overlap, and a Peaucellier-Lipkin linkage within 8e-14 mm of a Newton solve; 36 planted defects caught, 2 clean variants not flagged; the V14 page passes 26 checks and fails 9 |
| runtimegate | 133/133 | 8 s | 64 of 64 planted tricks rejected by the check named beforehand (the V15 starter: 22); 5 clean bundles pass |
| oraclegate | 55/55 | 31 s | A correct frame clock passes all 10 cases; off-by-one and lax implementations fail with the case ids named; a hanging one is killed at the timeout; sRGB-to-linear passes within 1e-6 and fails exact; an edited expected value gives NEEDS_REVIEW until relocked with a reason; six malformed cases files exit 3 and write no lock; all six planted secret patterns found and never echoed |

Per-tool details are in each tool's `out/result.json`. `kit/results.json` is written by a full run.

## Honest limits

- No tool here is a trained model. inflate3d reads depth from the silhouette, not from learned shape priors.
- remesh decimates; it does not lay out quad edge flow.
- autorig handles single chains, not bipeds.
- splatview renders splats but does not train them from photographs.
- silencecut cuts on loudness, not on words.
- oraclegate's pass is limited evidence: it proves agreement on the cases given, not equivalence, and certifies no clean room. It never inspects third-party software.
- retarget maps the bones you name; it does not guess a mapping, and it has only met synthetic motion.
- springbake is not cloth, and 30 fps keys miss fast events.
- popup paper does not bend, and its pattern is not verified for making.
- runtimegate cannot see through evidence that was forged consistently.
- roomkit builds straight walls, one flat ceiling and simple objects, and compares only views rendered from a known camera pose; it does not estimate a photo's pose.
- designmd's YAML parser is a subset, and its `materials` and `lighting` groups are our own extension.
- meshgate samples wall thickness with about 1,500 rays rather than proving a minimum, is pure numpy (an 82,000-face mesh takes about 16 s), and never runs the target engine: playback stays UNKNOWN unless evidence is supplied. It certifies nothing for manufacture.

Each README states its own limits. Where a learned model is needed, use the catalogue's guide for the upstream tool.

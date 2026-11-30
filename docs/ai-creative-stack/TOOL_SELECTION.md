# Tool selection

Start with the host project. Choose a new capability only when it closes a documented gap in the brief or the acceptance checks. The strongest outcome is the smallest coherent toolchain, not the largest. Use the [repository guides](REPOSITORIES.md) for pinned evidence, and [registry/compatibility.json](registry/compatibility.json) for the machine-readable version of the comparisons below.

![Alternatives, complementary tools and tested versus documented handoffs](docs/diagrams/compatibility-overlap.svg)

## Classifications

| Classification | Meaning |
| --- | --- |
| Complementary | Different jobs that combine well. |
| Recommended alternative | Pick one; the brief decides which. |
| Optional | Adds value only for specific briefs. |
| Redundant | Same job; both together add cost without benefit. |
| Potentially conflicting | Both try to own the same asset, timeline, hook or rule set. |
| Unverified | No evidence either way yet. |

Every tool also has a role. **Guidance** shapes decisions (skills, lists). **Execution** produces artifacts (libraries, models, apps). **Orchestration** runs other tools in order (ComfyUI, compositors). **Storage** keeps project knowledge (memory, graphs, logs). Two tools in different roles rarely conflict; two in the same role on the same artifact usually do.

## Direction, design and frontend

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Project already meets the brief | Existing stack | Recommended. Keeps the established components and build path. |
| Establish a visual direction | Taste Skill, Anthropic Frontend Design or UI/UX Pro Max; a single Meng To skill for one effect | Recommended alternatives. Redundant as co-authors. One authority writes `DESIGN.md`. |
| Visual review | Existing direction + Impeccable or Hallmark | Recommended alternatives per pass. Impeccable's detector can still run in CI while Hallmark owns a review. |
| Learn from references | Designlang to extract tokens from your own or permitted sites; Awesome DESIGN.md as examples | Complementary. Both describe real brands. Take principles, never a brand's look, trademarks or proprietary fonts. |
| Prototype | Penpot (self-hostable), Stitch (hosted), Open Design (local-first agent workspace) | Recommended alternatives. One prototype owner. |
| Implement from Figma | Figma Context MCP with authorized Figma API access | Optional. Only when Figma is the authority. |
| Components and effects | Existing components; Magic UI or React Bits for effects; 21st MCP for hosted generation; Astryx for a React 19+ system | Magic UI and React Bits are redundant. React Bits is MIT plus Commons Clause: ship it inside a product, never resell the components. Competing component authorities conflict. |
| Augment a scene | Rough.js sketch paths, Line Art Animation figures, Sakuga VFX controls, Anatomy machine explainers | Optional. Different scopes. Several effects on one control conflict on timing and accessibility. |

## Intelligence and planning

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Remember decisions | A plain decision log in the repository | Recommended default. No hooks, no telemetry, no external calls. |
| Project knowledge graph | Graphify | Optional. Code is parsed locally; documents, PDFs and images go to the configured model provider. Queries are logged locally by default. |
| Session memory | Claude Mem | Optional, with care. Analytics are on by default; raw tool input and output are kept indefinitely by default; its README addresses agents directly. |
| Graphify and Claude Mem together | One of them | Potentially conflicting. Both install hooks that can block file reads. |
| Specification-driven work | Spec Kit | Optional. Tested here: `specify init` with the Claude integration. |
| Discover more skills | Awesome Claude Skills | Discovery only. No license file; review every linked skill on its own. |

## 3D assets and spatial capture

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Image to 3D | Stable Fast 3D (about 6 GB), SAM 3D Objects (32 GB, mask, real photos) or TRELLIS.2 (24 GB, PBR GLB) | Recommended alternatives. Run one per asset. Benchmark only on the same authorized images. See [image to 3D](docs/3d-pipeline/image-to-3d.md). |
| Low-poly artist mesh | MeshAnything V2 | Optional. At most 1,600 faces, untextured, non-commercial code license. |
| Deformation topology | Blender retopology | Recommended over MeshAnything V2 for characters. |
| Rig and skin | UniRig to predict, Blender to correct | Complementary. Rig only assets with skeletal motion. |
| Texture generation | Dream Textures inside Blender | Complementary with Blender's material nodes, which assemble the full PBR set. GPL-3.0. |
| Agent access to Blender | Blender MCP (1.6.5 or later); Blender Skills as guidance on top; or a reviewed headless script | Complementary. Blender Skills can run headless or through Blender MCP. One write authority per scene. Any bridge runs code with Blender's rights; see [SECURITY.md](SECURITY.md). |
| Generate-and-judge loop | Dream Loop | Potentially conflicting with a Blender-first pipeline: it routes image-to-3D to fal.ai (paid) and tells agents not to model in Blender. |
| Node-based batch runs | ComfyUI with ComfyUI-3D-Pack, or kit/assetpipe | ComfyUI is the host; the pack adds 3D nodes (SF3D, TRELLIS v1, Hunyuan3D, TripoSG, InstantMesh, 3DGS). Give the pack its own install, because its installer can replace PyTorch. kit/assetpipe runs the kit's own chain with manifests. |
| Real places from photos | Gaussian Splatting | A different representation, not an alternative mesh. Research-only license. |
| Interactive delivery | Three.js with a validated GLB | Recommended. Tested here with a Blender-built skinned GLB. |
| 3D craft recipes | One Meng To 3D skill | Optional. Load the single skill that matches the scene. |
| One scene, live and as film | Three.js to the [time contract](docs/contracts/time-contract.md) | Recommended for explainers and learning. Tested by the [seekable scene fixture](fixtures/seekable-scene/README.md). |

## Checking geometry

See the [verifiable Blender guide](docs/verifiable-blender/README.md) and workflows [21](docs/workflows/measured-blender-part.md) and [22](docs/workflows/generated-mesh-hardening.md).

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Measure a mesh against a spec | kit/meshgate `check` | Recommended. Eleven gates with PASS, FAIL, UNKNOWN or N/A; a required UNKNOWN gives NEEDS REVIEW. Tested in `kit/run-tests.py`. |
| An independent look at an exported file | trimesh | Complementary with Blender. Reads the file the target reads; `is_volume` is stronger than `is_watertight`. Neither proves the absence of self-intersections or thin walls. MIT. |
| Floor checks inside Blender, with UVs, color spaces and rig weights | `scripts/blender/validate_asset.py` | Complementary with kit/meshgate. Tested on the Blender GLB fixture. Reads base mesh data, not evaluated modifiers. |
| Evaluated geometry and the export round trip | kit/meshgate `blender-check` | Recommended when modifiers, Booleans or deformation change the mesh. |
| Proportion and placement | kit/meshgate `contact-sheet` and a person | A separate gate, after the numbers pass. A render never proves dimensions or topology. |
| Print-specific analysis | The 3D-Print Toolbox extension (Blender-hosted, GPL-3.0-or-later) | Optional, only for physical prints; not run here. Measure again after any repair it makes, and get process-specific tolerances. |
| Gaussian splats or point clouds | Their own checks in [Gaussian Splatting](docs/3d-pipeline/gaussian-splatting.md) | The mesh census does not apply. |

## Game development

![Pick one primary runtime, then build a playable vertical slice](docs/diagrams/game-engine-selection.svg)

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Game runtime | Godot (editor-driven 2D and 3D, native exports), Phaser (browser-first 2D), Bevy (Rust ECS), Babylon.js (browser 3D with a game toolkit) | Recommended alternatives. One runtime per game. Phaser and Babylon.js are tested here; Godot and Bevy are documented only. |
| Browser 3D without a game toolkit | Three.js, or React Three Fiber in a React project | Recommended alternative to Babylon.js. React Three Fiber renders Three.js; it is not a second engine. |
| Agent access to Godot | Godot MCP | Optional. Runs projects with full script execution and reads console output; it cannot see the running scene tree. |
| Physics | The engine's own solver: Godot Physics or Jolt (built in since 4.4, the default for new projects since 4.6), Phaser Arcade or its bundled Matter.js, bevy_rapier, Babylon.js Havok | One solver per world. Rapier, Jolt and Matter.js are alternatives, never co-owners. Matter.js and Rapier repeat bitwise on one machine (tested); none is promised to match across platforms. |
| Sprites and tiles | Pixelorama; pixelfx for effects | Complementary. Pixelorama's JSON is its own project format; pixelfx writes Aseprite-style atlases (tested). |
| Blocky low-poly models | Blockbench; Blender for anything else | Complementary. Export glTF or GLB and validate in the engine. GPL-3.0 editor; exported models are yours. |
| Levels | LDtk | Optional. Its JSON is documented with a schema, but the pinned repo names no Godot or Phaser loader: review a community loader or write an adapter. |
| Sound effects | jsfxr, then engine audio or Howler.js | Complementary. jsfxr WAVs tested; Howler.js documented (audio unlocks on the first user gesture). |
| Branching story | Ink with one runtime (inkjs on the web) | Optional. Compile, branch coverage and save/load tested. No Godot integration in the pinned files. |
| Online play | Colyseus (authoritative rooms in Node.js) or Nakama (accounts, storage, matchmaking, leaderboards, chat) | Recommended alternatives per responsibility. A Colyseus room is tested on loopback; Nakama is documented and sends telemetry by default. |

## Expressive motion

![One motion owner per property, one clock per scene](docs/diagrams/motion-ownership.svg)

| Need | Pick | Classification and reason |
| --- | --- | --- |
| UI motion in React | Motion | Recommended. Gestures, springs, layout animation; seekable (tested). Reduced motion is opt-in. |
| Coded timelines | GSAP | Recommended. Seekable through framecap (tested). |
| Keyframes edited by a person | Theatre.js | Optional. Core seeks exactly (tested); the public repo has been frozen since August 2024 and the studio is AGPL-3.0. |
| Two libraries on one element | Disjoint properties only | Potentially conflicting. When GSAP and Motion both animate `x`, the last writer wins silently and GSAP's state goes stale (tested). |
| Theatre.js with React Three Fiber | Drive R3F from Theatre's core sequence | Potentially conflicting. `@theatre/r3f` needs R3F 8 (React 18); current R3F is 9 (React 19). |
| A kinetic type piece or motion critique | motionmaxxing | Optional. Builds on GSAP and vendors Three.js; keep whichever compositor already owns the timeline. Voice and music services need approval. |
| Rebuild motion from a reference | reanimate | Optional. Authorized references and original assets only; compare within a tolerance. Needs Bun on macOS or Linux. |
| Pixel-art hits and spells | pixelfx | Recommended alternative to Sakuga VFX, which suits web interaction bursts instead. |

## Motion and video

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Shot planning | Your shot list; Video Shotcraft when the film is made from real web pages | Optional. Video Shotcraft outputs MP4 plus an editable Remotion project. |
| Topic or product in, finished film out | One of anything2explainer (Remotion explainers), OneTake (one-take motion films), Huashu Motion (launch films with locally composed music) or Lemo Opuscar (99 film styles) | Recommended alternatives. Each owns its own timeline. OneTake and Opuscar seek a page by time, like the time contract. |
| Animation engine inside pages | GSAP | Complementary with HyperFrames, and with kit/framecap, which seeks GSAP timelines (tested). |
| Motion graphics and compositing app | EffectCraft | Optional; alpha software. Exports ProRes 4444 with alpha without FFmpeg. |
| Screen-recorded demos | OpenScreen | Optional. Records screen, camera and audio with auto-zoom; agents drive it through a CLI or MCP. |
| Remotion skills for agents | Remotion's skills repository | Complementary with Remotion. |
| Compose | HyperFrames, Remotion or Motion Canvas | Redundant for a single timeline. HyperFrames documents a Remotion port skill. |
| Design workspace + HTML video | Open Design + HyperFrames | Complementary, documented natively upstream. |
| Edit footage | Scarlet or Video Use | Potentially conflicting as co-editors. Both make HTML-based motion graphics: Video Use through HyperFrames or Remotion, Scarlet to transparent ProRes 4444. |
| Upscale | Real-ESRGAN | Optional, after an A/B test at delivery size. Never on text, UI captures or faces that must stay accurate. |
| Deliver | FFmpeg and ffprobe | Recommended. Tested here. Avoid duplicate lossy encodes. |

## Visual direction and spatial production

See the [guide area](docs/visual-spatial/README.md) and [workflow 20](docs/workflows/sketch-to-premiere.md).

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Storyboard or plan shots on a canvas | tldraw, or a JSON shot manifest | Optional. tldraw is an SDK you build into an app; a production deployment needs a license key. A board never becomes the edit timeline. |
| An editable model of a real room | 3D Model Anything with a LiDAR iPhone or iPad, or kit/roomkit from measurements | Recommended alternatives. Both compare matched camera views against the evidence. Gaussian Splatting is a different deliverable: captured appearance, not editable geometry. |
| Explain how a mechanism works | Anatomy | Optional. Illustrative geometry; check the mechanism against a real source or a simulation. |
| A portable design contract | DESIGN.md, linted, diffed and exported with kit/designmd | Recommended. kit/designmd adds Three.js, Blender and GSAP exports the upstream CLI lacks. Designlang or kit/tokenextract extract a draft; they are not the contract. |
| Tune parameters live | Tweakpane, or kit/tunepanel when presets must be frozen, hashed and validated | Recommended alternatives. The pane owns only approved parameters; no animation library writes them at the same time. |
| A code-native VFX shot | Three.js, Blender or vork | Recommended alternatives per shot. vork is a source-available research preview that needs Vulkan or Metal on a recent GPU; check its license before shipping. |
| A launch or product film | cinetic, or another single director from Motion and video | Recommended alternative to Huashu Motion, Video Shotcraft and OneTake. One director per film. |

## Character performance and film finishing

See the [guide area](docs/character-performance/README.md) and workflows [23](docs/workflows/character-performance.md) and [24](docs/workflows/animated-short.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Character reference sheets and storyboard frames | FLUX (schnell if commercial) or an existing ComfyUI workflow | Prompt-only continuity; use Kontext editing from one approved reference (proposed). Dev-family weights are non-commercial. |
| Textured base mesh from one image | Hunyuan3D 2.1, paint before retopology | TripoSG when you need shape only or have 8 GB; paint remeshes and re-unwraps by default. |
| Shape-only base mesh, low VRAM | TripoSG | Hunyuan3D 2.1 when texture matters; both are sculpt references, not rigs. |
| Body motion from text | MoMask | Hand animation for nonhuman or stylized motion. Human, 22 joints, 20 fps, no hands or face. |
| Body motion from authorized footage | 4D-Humans | FreeMoCap when calibrated multi-camera capture is available. Root motion needs calibration. |
| Captured body and face | FreeMoCap or Rokoko Studio Live | MoMask or 4D-Humans for the same action; one source per action. |
| Facial animation from speech | An Audio2Face-3D backend | Hand animation. Needs a facial rig; no Blender add-on listed. |
| Parametric body for fitting | SMPL-X (non-commercial) | A Blender armature and bone map for a stylized character. |
| Retarget and bake | kit/retarget | Keemap or Rokoko add-ons, one owner per action. |
| Character census | kit/charbudget | Eyeballing bone and triangle counts. |
| Candidate effects and ambience | MMAudio for non-commercial drafts | Recorded or licensed audio for commercial work and for all dialogue and music. |
| Verify color transform math | Colour | Blender's compositor or an approved tool for the grade. |
| Frame interpolation | RIFE per shot, A/B tested | Native render at the target rate. |
| First-pass cut of recorded footage | Auto-Editor | kit/silencecut or Video Use; never on rendered animation or after lock. |

## Blender technical artistry

See the [guide area](docs/blender-technical-artistry/README.md), its [add-on compatibility matrix](docs/blender-technical-artistry/addon-compatibility.md), and workflows [25](docs/workflows/game-ready-character.md) and [26](docs/workflows/character-showcase.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Agent access to Blender for modeling and print prep | Blender MCP Bridge, or Blender MCP | One write authority per scene; the Bridge has no rig, UV or run-Python tool; set hosts to 127.0.0.1 |
| Measured assembly guidance | Assembly Skill method with workflow 21 | Skill text has no license; `finalize()` never on rigged assets |
| Pose correctives from authored actions | ActionPoser | Direct keys when no correctives are needed; bake before export |
| Offline cloak or tail motion | kit/springbake, native constraints, or hand keys | Spring Bones only as a tested experiment; engine system for live response |
| Curve cleanup | Native Graph Editor | AnimAide optional; unmaintained |
| Layered materials | Ucupaint, then bake | Layers do not reach the engine |
| Atlas | A test first, then Material Combiner or kit/atlaspack | Not for transparent or tiling materials |
| Automatic UV unwrap | UVgami (OptCuts, xatlas, PartUV geometric) | PartUV AI segmentation is non-commercial |
| Procedural ornament | Geometry Nodes, Tissue or Sverchok; one per object | Freeze, budget triangles, bake detail |
| Studio lighting | LightStudio with a separate neutral rig | Inspection renders use the neutral rig |
| Camera shake | Camera Shakify on a hero camera | Never on inspection or turntable renders |
| Unreal pipeline that reads PSK and PSA | PSK/PSA | glTF or FBX for other targets |
| Character budget census | kit/charbudget on the exported file | Blender counts are not draw calls |
| Generated draft to engine asset | Workflow 25 | Workflow 12 for rig tests, 21 and 22 for geometry |
| Character presentation | Workflow 26 | Hero render never replaces the inspection render |

## Character studio

See the [guide area](docs/character-studio/README.md) and workflow [28](docs/workflows/character-studio.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Character base from a concept image, 16 GB Linux GPU | TRELLIS (MIT, Gaussians, mesh, baked-color GLB) | TRELLIS.2 when you need PBR or open surfaces and have 24 GB. Separate repositories; do not mix |
| Fast shape study, about 6 GB | TripoSR | TripoSG is a separate shape-only model; Stable Fast 3D is the follow-up its card names |
| Draft mesh plus a separate texture pass, or texturing a hand-made mesh | Hunyuan3D-2 (or 2.1 for PBR) | Check the Tencent license territory and user cap first. 2.0 and 2.1 do not share checkpoints or figures |
| Engine-bound character rig with a clean deformation hierarchy | GameRig on Rigify | BlenRig and UniRig. Never two rig systems on one armature. Blender 5.2.2 is outside its stated range: test |
| Expressive film biped on Blender 5.0+ | BlenRig | GameRig for a light real-time export; bake before any glTF export |
| Human reference motion | One of MoMask, 4D-Humans, FreeMoCap, Rokoko Studio Live per [motion sources](docs/character-studio/motion-sources.md) | Hand animation for any flight |
| Particle and emissive effects for a character | Native runtime particles; Effekseer when a designer needs an editor and a runtime exists | Effects are not inside the GLB. Confirm a Godot 4 or Three.js runtime before choosing Effekseer |
| A custom simulation no engine provides | Taichi behind a fixed-step cache | Blender or engine simulation first |
| Exporting a character | Blender's bundled glTF exporter with pinned arguments | A second copy of glTF-Blender-IO |
| A character with rig, clips, sockets, effects, runtime and film | Workflow 28, [five-role studio](docs/character-studio/README.md) | |

## Code-driven cinema

See the [guide area](docs/code-driven-cinema/README.md) and workflow [27](docs/workflows/code-driven-film.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Method for each shot in a film | The router in `docs/code-driven-cinema/README.md` | One method per shot, the cheapest that meets the brief. Write the rejected route down. |
| Code-drawn short | Every Frame is Code, or CineCode for a gated, question-led flow | Recommended alternatives; both are single directors. CineCode runs hooks on every prompt under Claude Code and has not been tried for a whole film on Windows. |
| Product showcase from real UI | Video Shotcraft or Marketing Videos | Recommended alternatives. Shotcraft: recipe cards. Marketing Videos: scaffold, 3D device stage, still-approval gate for AI footage. |
| Fact-checked documentary | Cinematic Video Skill | Instead of anything2explainer for commercial work (PolyForm Noncommercial). Layout is probed, facts are not. |
| Cut real footage, add motion | Video Motion Craft with FFmpeg and Whisper | Potentially conflicting with Video Shotcraft and Video Use. Load one motion authority. |
| Several video pipelines in one repo | Motion Lab, as a reference | No license file in the pinned tree. |
| Procedural offline 3D film | Blender scripts, ESCAPEMENT as architecture | Potentially conflicting with Blender MCP on the same scene: one writer. |
| Prove a shot's frames | kit/framecap plus the repeat checks | Tested on toy pages; see `docs/code-driven-cinema/deterministic-frames.md`. |

## Illustration, paper and delivery

See the [guide area](docs/illustration-paper/README.md) and workflows [29](docs/workflows/hand-drawn-loop.md) to [33](docs/workflows/product-ui-motion.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Storyboard and name parts on one editable board | Excalidraw | tldraw when you need an SDK with custom shapes (license key in production). One board per project; no timeline export either way. |
| Procedural hand-drawn illustration, drawing timelapses and loops | anidoodle | Rough.js for sketch primitives; Line Art Animation for a walking figure. One stroke system per figure. |
| Pop-up paper diorama as a scene or film | papercraft | Three.js or Blender for general 3D. Not for printable patterns or authoritative game physics. |
| Study a motion style, then write an original short | mg-styles-15 | cinetic, Lemo Opuscar or motionmaxxing as the film method. A reference collection, not a timeline director. |
| Vector UI animation exported from After Effects | Lottie Web | Motion or GSAP for interactive state. Plays Lottie JSON only; supply your own reduced-motion path. |
| Cut the background from an authorized still | rembg | Manual masking for hard cases. Not for art with clean alpha; not a video matting tool. |
| Cut keyed prop sheets | papercraft's `extract_cutouts.py` | rembg for photos and scans. One mask authority per asset. |
| Redesign an AI-looking interface | unslop | Impeccable or Hallmark as the one editing reviewer; kit/designlint for measured checks. |
| Loop seam, seek determinism, alpha edge and flicker checks | kit/loopgate | Frame-by-frame human review remains required. |
| Fold rigidity and collisions for a paper model | kit/popup | papercraft's own hero-card check is narrower. |

## Runtime proof and interactive lessons

See [runtime verification](docs/runtime-verification/README.md), [interactive learning](docs/interactive-learning/README.md) and workflows [34](docs/workflows/model-first-exhibit.md) to [37](docs/workflows/unreal-content-delivery.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Prove a gameplay feature works | Contract, three gates and wrong variants, with [kit/runtimegate](kit/runtimegate/README.md) | Not a screenshot or an exit code. Recommended; any engine |
| Where gameplay rules live in Unreal | Native code for interacting rules, the existing graph for local edits and presentation | Neither by default. Project conventions decide. One owner per value |
| Run Unreal from an agent | Command line at 5.7; official MCP plus command line at 5.8; check the 5.9 Preview on a copy | Not an unofficial bridge. Discover tools first. Optional |
| Compare agents on Unreal work | CraftBench-UE | Optional. 5.8 only, about 100 GB engine, bounded features, no quality score |
| Generate a world | PCG with a seed and one measured tile | Not a placement by hand at scale, not PCG for one prop. Optional |
| Teach a mechanism with numbers | [kit/lessonkit](kit/lessonkit/README.md), or Anatomy for a crafted machine, after a tested model | Not an animation that computes its own numbers. Recommended alternatives per figure |
| Film of a lesson | Workflow 35 with kit/framecap, or one compositor | Not a screen recording, not a second animation |
| Unreal as a runtime | Unreal only when the brief needs it | Alternative to Godot, Bevy, Babylon.js, Phaser. One primary runtime |

## World building

See [world building](docs/world-building/README.md) and workflows [40](docs/workflows/furnished-room.md) to [45](docs/workflows/miniature-film-showcase.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Draw a plan before 3D | A tape measure and a spec; Pascal Editor for browser editing; Arcada for a quick 2D plan | One only. Arcada is 2D with a backend; Pascal cannot export GLB headless. |
| Build, measure and walk a room | [kit/worldkit](kit/worldkit/README.md) from a manifest | Not a flattened GLB made by hand. |
| Furnish a stylized room | KayKit Furniture Bits | Not image-to-3D for items with measured sizes. |
| Build a toy city | KayKit City Builder Bits with a road graph and parcel rules | Not real OSM data unless the brief needs a real place. |
| Real terrain in Blender | BlenderGIS or Blosm | Pick one. Terms of the data are separate. |
| Real terrain outside Blender | A local GeoTIFF through [kit/terrainkit](kit/terrainkit/README.md) | Not degrees as meters; not Google 3D Tiles as a source. |
| Printable terrain | TouchTerrain (local DEM), optional OpenSCAD base, slicer check | Not a game-terrain add-on. |
| Trees | EZ-Tree or [kit/treeforge](kit/treeforge/README.md) | Seeded, with LODs; library exports no GLB. |
| Precise parts and print bases | OpenSCAD (Manifold) | Not an artistic modeling tool. |
| Blocky voxel props | Goxel | Not for collision or smooth surfaces. |
| Procedural materials | Material Maker | Blender export is images only. |
| Capture to mesh | Meshroom (AliceVision) then Blender cleanup | Not a splat. |
| Capture to look | Gaussian Splatting then SuperSplat | Not a collider or a building. |
| One model on a web page with AR | model-viewer | Not a game engine, not a splat viewer. |
| Film of a world | [kit/framecap](kit/framecap/README.md) plus [kit/filmgate](kit/filmgate/README.md) | One scene for live and film. |

## Directing and proving a film

See [directing](docs/directing/README.md) and workflow [46](docs/workflows/directed-short.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| Decide what a film must do, shot by shot | [Director contract](templates/director-contract.json) and `scripts/check-director-contract.py` | Instead of adjectives or a bare shot list. For films with a story, not for interface motion. A valid contract is not a good film |
| One clock for picture and sound | The contract's event list, `--timing` for `timing.json` | Instead of cue sheets typed beside the animation |
| Check the finished film against its numbers | [kit/filmgate](kit/filmgate/README.md) on the encoded file | Instead of a contact sheet or a whole-frame freeze figure. It does not listen or judge |
| Check a loop | kit/loopgate plus the period rule | A hash of the first and last frame rewards a repeated frame |
| Loudness and peak | FFmpeg `ebur128=peak=true` on the encoded file | Not on the WAV. Target from the platform on the day |
| Storyboard | Excalidraw or tldraw, or numbered stills | One board per film, never the timeline |
| Approve playback | A person | No tool. Pending until it happens |
| Agent-side browser checks while building | Chrome DevTools MCP (supplementary, not registered) | Use an isolated test profile |

## Procedural shaders

See [procedural shaders](docs/shaders/README.md) and workflow [47](docs/workflows/procedural-shader.md).

| Need | Pick | Instead of, and boundary |
| --- | --- | --- |
| A close-up surface or optical effect with no model | A [GLSL Studies](docs/repositories/glsl-studies.md) study through [kit/shaderkit](kit/shaderkit/README.md) | Not a generated mesh. It draws its own lit world |
| Smoke, light shafts, glass, liquid | The volumes and interfaces collections | Not a blurred overlay. Heavy: render frames unless the device was measured |
| A tileable map set for an engine | [kit/materialforge](kit/materialforge/README.md) or Material Maker | Not a study, unless its seam was measured |
| Bend foliage or cloth in one shared wind | `common/wind.glsl`, one gust field sampled at each anchor | Not a separate random sway per object |
| Use a shader in Blender, Unreal or Godot | A baked plate or height map | The GLSL itself does not cross |

## Checking behavior against an oracle

See [workflow 38](docs/workflows/spec-oracle-conformance.md).

| Need | Pick | Classification and reason |
| --- | --- | --- |
| A utility checked against independent expected results | kit/oraclegate `run` | Recommended. Each case runs in its own process with a timeout; exact or tolerance comparison; invalid inputs must be rejected; the oracle is locked by hash, so changed expected values give NEEDS_REVIEW. Tested in `kit/run-tests.py`. |
| Unit tests inside one codebase | The project's own test runner | Complementary. oraclegate is for behavior defined outside the code, such as a published standard or owner-approved fixtures. |
| Learning behavior by inspecting software | Not offered here | Only through the opt-in [software-analysis module](docs/optional/software-analysis/README.md), when the user explicitly asks for an authorized, scoped analysis of software they own or are licensed to analyze. |

## Judgment

| Need | Pick | Classification and reason |
| --- | --- | --- |
| Judge pages | Impeccable or Hallmark against `DESIGN.md` | Recommended alternatives per pass. |
| Judge 3D or motion | The [quality gates](QUALITY_GATES.md), kit/meshgate, trimesh, `scripts/blender/validate_asset.py`, Blender MCP `look`, a Meng To scorecard | Partial. The first three measure geometry; the rest judge the picture. |
| Judge understanding | The Learning gate with a real learner | No tool in the catalogue does this. |
| Judge a game | A playtest against the vertical-slice criteria, plus the Games gate | No tool in the catalogue does this. |

## Strategy and governance

| Need | Pick | Classification and reason |
| --- | --- | --- |
| A short, direct task | Do it | Recommended. Governance costs more than it saves on small work. |
| Several packages, agents or hours | The [strategy layer](docs/strategy/README.md) with kit/workledger | Optional. Tested against direct execution on the same 7 work packages: half the attempts, a scope deviation caught, a blocked dependent skipped. |
| A consequential choice | `workledger decide` with at least two alternatives | Recommended. Refuses a decision with one option. |


Cloud and credential dependencies: Stitch, 21st MCP, motionmaxxing's optional ElevenLabs voice and music, Nakama's default telemetry and any hosted game server, the Figma API, Video Use transcription (ElevenLabs), Dream Loop (fal.ai), HyperFrames Studio Pro and cloud rendering, and the gated weights of SAM 3D Objects, Stable Fast 3D and TRELLIS.2's dependencies (Hugging Face). Everything else has a documented local path.

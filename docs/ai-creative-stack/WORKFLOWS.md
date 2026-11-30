# Integrated workflows

Each workflow states its objectives, prerequisites, tool selection, rejected alternatives, execution steps, handoff contracts, diagram, quality gates and deliverables. Use one as a starting point and cut what the brief does not need.

## Web and product

1. [Premium marketing website](docs/workflows/premium-website.md). Creative direction → design system → components → implementation → motion → critique → testing.
2. [Production application interface](docs/workflows/application-interface.md). Requirements → specification → information architecture → prototype → components → accessibility → testing.
3. [Interactive 3D website](docs/workflows/interactive-3d.md). Concept → validated asset → optimization → GLB → Three.js → interaction and performance testing.
4. [Design-system extraction and adaptation](docs/workflows/design-system-extraction.md). Authorized reference analysis → principles → an original `DESIGN.md` → components → audit.

## Story, motion and learning

5. [Illustrated and animated storytelling](docs/workflows/illustration-and-animation.md). Direction → illustration → scalable assets → animation → composition → accessible delivery.
6. [Cinematic promotional video](docs/workflows/cinematic-video.md). Concept → storyboard → shot plan → assets → composition → editing → encoding.
7. [Interactive 3D learning](docs/workflows/interactive-learning.md). Beats → a seekable scene → an explorable and a film from the same module, with a prediction before the reveal.
8. [Surreal cinematic 3D art](docs/workflows/surreal-cinematic-3d.md). An original glass head of liquid and toys, used to show which tools a shot needs and which it does not.
9. [Expressive motion production](docs/workflows/expressive-motion-production.md). A hand-drawn interactive character, motion rebuilt from an authorized reference, or a cinematic motion pass with a scoped critique; one owner per property throughout.
10. [Interactive React 3D](docs/workflows/interactive-react-3d.md). Validated GLB → React Three Fiber → optional Theatre.js keyframes for a human-editable camera → performance checks → fixed-frame capture when a film is needed.

## 3D production and capture

11. [AI-assisted 3D asset factory](docs/workflows/3d-asset-factory.md). Reference images → one image-to-3D model → cleanup → optional retopology → UVs → materials → validation → export.
12. [Animation-ready character production](docs/workflows/animation-ready-character.md). Reference → deformation topology → UVs and materials → UniRig → Blender correction → test poses → animation → validated export.
13. [Real-world spatial reconstruction](docs/workflows/spatial-reconstruction.md). Authorized photographs → camera calibration → Gaussian Splatting → validation → splat viewer → optional verified conversion.
14. [Repeatable ComfyUI asset processing](docs/workflows/comfyui-asset-processing.md). An approved workflow JSON → verified nodes → generation → geometry → baking → export → batch QA.

## Games

15. [2D web game](docs/workflows/web-2d-game.md). Phaser with its bundled physics → sprites, effects and levels → jsfxr with engine audio or Howler.js → optional Ink → browser tests.
16. [Standalone game](docs/workflows/standalone-game.md). A 2D indie game in Godot, a low-poly 3D adventure in Godot or Babylon.js, or a Rust simulation in Bevy with Rapier; then a launch trailer from real gameplay.
17. [Multiplayer arena](docs/workflows/multiplayer-arena.md). A chosen client engine → Colyseus or Nakama with server authority → two-client, invalid-input and reconnect tests.

## Whole projects

18. [Coordinated creative ecosystem](docs/workflows/full-creative-pipeline.md). One identity governs the site, app, illustrations, 3D assets, animation and promotional media.
19. [Persistent project intelligence](docs/workflows/persistent-intelligence.md). Authorized documents → relevant context → specification → execution → validation → approved decision log.
20. [Sketch to premiere](docs/workflows/sketch-to-premiere.md). Board → measured evidence → named geometry → `DESIGN.md` contract → frozen parameters → matched-view check → one director → premiere master.

## Verifiable Blender engineering

21. [Measured Blender part](docs/workflows/measured-blender-part.md). Parameter spec → pinned runtime → data-API script run headless → evaluated census → contact sheet → GLB re-measured outside Blender → target import.
22. [Generated mesh hardening](docs/workflows/generated-mesh-hardening.md). Original kept → raw report → profile per part → targeted repair → optional retopology → rig and test poses → exported file re-measured → runtime playback.

## Characters, performance and film

23. [Character performance](docs/workflows/character-performance.md). Text, footage, speech or capture → one source per action → retarget to a validated rig → contact and limit tests → baked, versioned action.
24. [Animated short](docs/workflows/animated-short.md). Character bible and storyboard → acting → shots → picture lock → sound, color and optional retime → master.
25. [Game-ready character](docs/workflows/game-ready-character.md). A written budget → draft kept → frozen game mesh → layered materials, atlas test, rig, cloak → census → engine run.
26. [Character showcase](docs/workflows/character-showcase.md). Steady inspection turntable first, then a separate hero shot; procedural ornament and measured assembly on the way.
27. [Code-driven film](docs/workflows/code-driven-film.md). A method per shot (code-drawn, product, sourced, footage, offline 3D) → frames proven → one assembly timeline.
28. [Character studio](docs/workflows/character-studio.md). Five roles with separate write scopes: model, rig, animate, effects, integrate. Proved by the [character-studio fixture](fixtures/character-studio/README.md).

## Illustration, paper and interface motion

29. [Hand-drawn loop](docs/workflows/hand-drawn-loop.md). One approved hand → frame table → seam and seek samples → loop, film and still.
30. [Paper world](docs/workflows/paper-world.md). Named parts and hinges → fold checks → capture, with kit/popup for fold kinematics.
31. [Style study short](docs/workflows/style-study-short.md). One style's grammar written as a card → an original story → draft against the card → final.
32. [Cutout explainer](docs/workflows/cutout-explainer.md). Cut only what lacks clean alpha → edges on two mattes → temporal check → alpha format or matte.
33. [Product UI motion](docs/workflows/product-ui-motion.md). Baseline → one reviewer → scoped patches → parity, contrast and reduced motion → before and after.

## Lessons and runtime proof

34. [Model-first exhibit](docs/workflows/model-first-exhibit.md). Question and evidence → tested model → view that reads the model → picture checked against numbers → learner.
35. [Exhibit to film](docs/workflows/exhibit-film.md). The same lesson sampled at frame times → order, jumps, sound and stream checked → film and collection.
36. [Tested gameplay feature](docs/workflows/tested-gameplay-feature.md). Cases and wrong variants first → implementation (code or graph) → build, asset and runtime gates on one build hash. Proved by the [door fixture](fixtures/runtime-door/README.md).
37. [Content into Unreal](docs/workflows/unreal-content-delivery.md). A measured PCG tile and a checked character → import → reopen and compare → play → package.

## Specs, oracles and authorized analysis

38. [Spec and oracle conformance](docs/workflows/spec-oracle-conformance.md). Spec in your own words → oracle fixtures written separately → implementation from the spec only → oraclegate with the oracle locked by hash → fix by evidence within a retry budget.
39. [Owned build diagnostics (opt-in)](docs/workflows/owned-build-diagnostics.md). Written authorization and scope → public sources first → one read-only engine in a disposable lab → review gate → spec and oracle → independent implementation. Only for software you own or are licensed to analyze; see the [optional module](docs/optional/software-analysis/README.md).

## World building

40. [Furnished room](docs/workflows/furnished-room.md). Dimensioned plan → room manifest → props by name → GLB measured back → a walk through every door → runtime.
41. [Toy city](docs/workflows/toy-city.md). Grid and road graph → parcel rules → placement by name → instancing → roads proven to connect → navigation and draw calls.
42. [Terrain diorama](docs/workflows/terrain-diorama.md). Licensed elevation or a seeded function → one metric heightfield → tiles with shared edges → trees and paths → seams, heights and terms checked.
43. [Printable terrain](docs/workflows/printable-terrain.md). Extent, print scale and exaggeration declared → tiled solids → optional base → measured files → the slicer decides.
44. [Captured environment](docs/workflows/captured-environment.md). Rights first → mesh, splat or measured room → cleanup → scale against a known length → a separate collider.
45. [Miniature film and showcase](docs/workflows/miniature-film-showcase.md). One versioned scene → a camera path by frame index → film gates on the delivered file → a web page with one GLB. See the [miniature-world fixture](fixtures/miniature-world/README.md).

## Directing

46. [Directed short](docs/workflows/directed-short.md). One change per shot and a director contract → approved stills → one shot → a measured draft → a measured final → playback by a person; room-first and terrain-first paths.

## Shaders

47. [Procedural shader](docs/workflows/procedural-shader.md). Brief → study chosen by behavior → notices → host → compiles, draws and repeats → frames by index or a measured plate → delivered with credits.

Numbers 38 and 39 belong to the opt-in module of the V16.3+ edition.

A measured assembly (parts that must fit) follows workflow 20 with kit/roomkit for the room and kit/meshgate's clearance gate for the parts.

## Contracts

- [Time contract](docs/contracts/time-contract.md). Scene state as a function of story time, so one scene plays live, renders frame-exact and reopens any paused frame. Proved by the [seekable scene fixture](fixtures/seekable-scene/README.md).
- [Asset contract example](docs/examples/asset-contract.md) and the machine-readable [asset manifest](templates/asset-manifest.json). Producer, consumer, format, versioned stages and validation.
- [Export contracts](docs/3d-pipeline/export-contracts.md). Which format carries what, and what each one loses.
- [Game artifact contracts](docs/game-development/artifact-contracts.md). Game design, assets, levels, audio, narrative, multiplayer and delivery.
- [Motion ownership contract](docs/expressive-motion/ownership.md). One owner per property and per clock, proved by the [expressive-motion fixture](fixtures/expressive-motion/README.md).
- [Performance, shot and edit manifests](docs/character-performance/README.md), the [shot render manifest](docs/code-driven-cinema/README.md#shot-render-manifest), [character work packages and effect events](docs/character-studio/README.md), the [lesson contract](docs/interactive-learning/README.md) and the [runtime contract](docs/runtime-verification/README.md). Schemas are in `registry/contracts/` and `templates/`.
- [Director contract](templates/director-contract.json). Story change, shots, one event list, caps and evidence slots for a short film; checked by `scripts/check-director-contract.py`.
- [World manifest](templates/manifests/world-manifest.json). Units, axes, rooms, openings, props, paths and terrain tiles with stable ids; read by [kit/worldkit](kit/worldkit/README.md).
- [Strategy contracts](docs/strategy/README.md). Work packages, the execution ledger and the decision log, as JSON Schemas in `registry/contracts/`.

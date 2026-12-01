# Pattern crosswalk

The manual lists 80 workflow patterns from V1 to V16.1. This page maps each one to where the catalogue covers it, so nothing is dropped silently. The manual numbers its patterns; the catalogue numbers its 45 workflows separately, because several patterns share one method.

## V1 to V7

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 1 | A. Production website or application | [1](workflows/premium-website.md), [2](workflows/application-interface.md) |
| 2 | B. Interactive 3D product experience | [3](workflows/interactive-3d.md) |
| 3 | C. Animated explainer or illustrated sequence | [5](workflows/illustration-and-animation.md) |
| 4 | D. Product launch video | [6](workflows/cinematic-video.md) |
| 5 | E. Edit existing footage | [6](workflows/cinematic-video.md); [cinematic pipeline](cinematic-pipeline/README.md) |
| 6 | F. End-to-end campaign | [18](workflows/full-creative-pipeline.md) |
| 7 | Project intelligence | [19](workflows/persistent-intelligence.md) |
| 8 | Design-system adaptation | [4](workflows/design-system-extraction.md) |
| 9 | AI-assisted prop factory | [11](workflows/3d-asset-factory.md) |
| 10 | Rigged character | [12](workflows/animation-ready-character.md) |
| 11 | Spatial capture | [13](workflows/spatial-reconstruction.md) |
| 12 | ComfyUI batch assets | [14](workflows/comfyui-asset-processing.md) |
| 13 | Surreal cinematic 3D | [8](workflows/surreal-cinematic-3d.md) |
| 14 | Launch trailer | [6](workflows/cinematic-video.md), [27](workflows/code-driven-film.md) |
| 15 | Narrated lesson | [7](workflows/interactive-learning.md), [35](workflows/exhibit-film.md) |
| 16 | Product walkthrough | [6](workflows/cinematic-video.md); OpenScreen in [tool selection](../TOOL_SELECTION.md#motion-and-video) |
| 17 | Continuous-camera short | [6](workflows/cinematic-video.md); OneTake in [tool selection](../TOOL_SELECTION.md#motion-and-video) |
| 18 | 2D indie game | [16](workflows/standalone-game.md) |
| 19 | 2D web game | [15](workflows/web-2d-game.md) |
| 20 | Low-poly 3D adventure | [16](workflows/standalone-game.md) |
| 21 | Rust simulation or game | [16](workflows/standalone-game.md) |
| 22 | Branching narrative | [Audio and narrative](game-development/audio-and-narrative.md); Ink branches are tested in fixtures/game-dev |
| 23 | Multiplayer arena | [17](workflows/multiplayer-arena.md) |
| 24 | Game launch campaign | [16](workflows/standalone-game.md), [6](workflows/cinematic-video.md) |
| 25 | Hand-drawn interactive character | [9](workflows/expressive-motion-production.md) |
| 26 | Pixel-art game effects | [Pixel effects](expressive-motion/pixel-effects.md) |
| 27 | Reference-inspired motion | [9](workflows/expressive-motion-production.md); [reference comparison](expressive-motion/reference-comparison.md) |
| 28 | Interactive React 3D | [10](workflows/interactive-react-3d.md) |
| 29 | Cinematic motion refinement | [9](workflows/expressive-motion-production.md) |
| 30 | Human-editable camera sequence | [10](workflows/interactive-react-3d.md) |

## V8: character performance and filmmaking

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 31 | Storyboard and character bible | [24](workflows/animated-short.md) steps 1 and 2 |
| 32 | PBR character asset | [11](workflows/3d-asset-factory.md), [12](workflows/animation-ready-character.md), [25](workflows/game-ready-character.md) |
| 33 | Text-directed performance | [23](workflows/character-performance.md) |
| 34 | Video-directed performance | [23](workflows/character-performance.md) |
| 35 | Dialogue-driven actor | [23](workflows/character-performance.md) |
| 36 | Animated short | [24](workflows/animated-short.md) |
| 37 | Sound and finishing | [24](workflows/animated-short.md); [sound and finishing](character-performance/sound-and-finishing.md) |

## V9: Blender technical artistry

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 38 | Measured modular assembly | [26](workflows/character-showcase.md), [21](workflows/measured-blender-part.md) |
| 39 | Procedural armor and ornament | [25](workflows/game-ready-character.md), [26](workflows/character-showcase.md) |
| 40 | Layered PBR and atlas | [25](workflows/game-ready-character.md); [UVs, materials and atlases](blender-technical-artistry/uv-materials-atlas.md) |
| 41 | Cloaked game character | [25](workflows/game-ready-character.md); [cloaks](blender-technical-artistry/cloaks-and-secondary-motion.md) |
| 42 | Studio character showcase | [26](workflows/character-showcase.md) |
| 43 | Game import and optimization | [25](workflows/game-ready-character.md) steps 10 to 13 |

## V10: code-driven cinema and the character studio

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 44 | Deterministic code-only short | [27](workflows/code-driven-film.md) |
| 45 | Product showcase in code | [27](workflows/code-driven-film.md) |
| 46 | Fact-checked documentary | [27](workflows/code-driven-film.md) |
| 47 | Hybrid footage or motion edit | [27](workflows/code-driven-film.md) |
| 48 | Procedural Blender cinematic | [27](workflows/code-driven-film.md) |
| 49 | Captured performance | [23](workflows/character-performance.md); [motion sources](character-studio/motion-sources.md) |
| 50 | Five-role character studio | [28](workflows/character-studio.md); proved by [fixtures/character-studio](../fixtures/character-studio/README.md) |

## V11: sketch, scan, style, animate, premiere

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 51 | Interactive mechanical manual | [34](workflows/model-first-exhibit.md); Anatomy in [visual direction](visual-spatial/README.md) |
| 52 | Measured interior digital twin | [20](workflows/sketch-to-premiere.md) |
| 53 | Visual planning and live art direction | [20](workflows/sketch-to-premiere.md) |
| 54 | Code-native VFX shot | [20](workflows/sketch-to-premiere.md) |
| 55 | Premiere-quality product film | [20](workflows/sketch-to-premiere.md) |

## V12: verifiable Blender engineering

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 56 | Version-pinned procedural part | [21](workflows/measured-blender-part.md) |
| 57 | Generated character mesh hardening | [22](workflows/generated-mesh-hardening.md) |
| 58 | Measured spatial or assembly reconstruction | [20](workflows/sketch-to-premiere.md), [21](workflows/measured-blender-part.md) |

## V13: draw to post

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 59 | Hand-drawn identity and seamless loop | [29](workflows/hand-drawn-loop.md) |
| 60 | Pop-up paper world | [30](workflows/paper-world.md) |
| 61 | Motion style study and original short | [31](workflows/style-study-short.md) |
| 62 | Clean cutout explainer | [32](workflows/cutout-explainer.md) |
| 63 | Product UI motion and redesign | [33](workflows/product-ui-motion.md) |

## V14: interactive visual learning (unnumbered, A to E)

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 14A | Mechanism-first educational illustration | [34](workflows/model-first-exhibit.md) |
| 14B | Interactive parameter experiment | [34](workflows/model-first-exhibit.md) |
| 14C | Deterministic explainer film from a scene | [35](workflows/exhibit-film.md) |
| 14D | Reusable learning collection | [Collections](interactive-learning/collections.md) |
| 14E | Simlish interactive technical exhibit | [34](workflows/model-first-exhibit.md), [35](workflows/exhibit-film.md), [37](workflows/unreal-content-delivery.md) |

## V15: runtime proof (unnumbered, A to E)

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 15A | Tested hybrid gameplay feature | [36](workflows/tested-gameplay-feature.md) |
| 15B | Blueprint-only feature with deterministic evaluation | [36](workflows/tested-gameplay-feature.md) |
| 15C | PCG world generation | [37](workflows/unreal-content-delivery.md) |
| 15D | Character-to-Unreal delivery | [37](workflows/unreal-content-delivery.md) |
| 15E | Model-first interactive exhibit in Unreal | [34](workflows/model-first-exhibit.md), [36](workflows/tested-gameplay-feature.md) |

## V16: world building

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 74 | Editable furnished room | [40](workflows/furnished-room.md) |
| 75 | Toy city | [41](workflows/toy-city.md) |
| 76 | Real terrain diorama | [42](workflows/terrain-diorama.md) |
| 77 | Printable mountain | [43](workflows/printable-terrain.md) |
| 78 | Captured environment | [44](workflows/captured-environment.md) |
| 79 | Code-first miniature film and web showcase | [45](workflows/miniature-film-showcase.md); proved in part by [fixtures/miniature-world](../fixtures/miniature-world/README.md) |

## V16.1: directing (unnumbered)

| Pattern | Name in the manual | Covered by workflow |
| --- | --- | --- |
| 16.1 | World-to-film | [46](workflows/directed-short.md), with the world from [40](workflows/furnished-room.md) or [42](workflows/terrain-diorama.md) |

## Not carried

Each entry is deliberate.

- Per-version counts and execution targets (for example "131 references, 63 workflows, 29 diagrams") are historical statements in the manual. The [registry validator](../scripts/validate-registry.py) computes current ones.
- Instructions to publish, branch or open a pull request belong to whoever runs the merge, not to the catalogue.
- The V14 package's gear page is not copied. [kit/lessonkit](../kit/lessonkit/README.md) has its own gears lesson and tests the package's page.
- The V15 package's synthetic gate is not copied. [kit/runtimegate](../kit/runtimegate/README.md) replaces it and reports what it missed.
- The V16 package's world gate is not copied. [kit/worldkit](../kit/worldkit/README.md) and [kit/terrainkit](../kit/terrainkit/README.md) replace it and measure real geometry.
- The V16.1 package's direction validator is not copied. It checks a declared timing file; [kit/filmgate](../kit/filmgate/README.md) measures the film.
- The V12 package's mesh checker is not copied. [kit/meshgate](../kit/meshgate/README.md) replaces it.
- Article figures that could not be confirmed (build times, shader and cook times, audience numbers) and the personal Python bridge, whose page could not be read.
- The opt-in module's four patterns and the V14+ interoperable lesson are in the [module guide](optional/software-analysis/README.md) and workflows [38](workflows/spec-oracle-conformance.md) and [39](workflows/owned-build-diagnostics.md), not in the core.

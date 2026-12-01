# Repository index

One guide per reference, generated from [the registry](registry/repositories.json) by `scripts/build-guides.py`. Each guide carries pinned evidence, hardware, licenses, craft notes and a smoke-test status. The [taxonomy](TAXONOMY.md) sorts the same references by how they behave in a workflow, and [SOURCES.md](SOURCES.md) records where each came from.

## A. Creative direction and design intelligence

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 01 | [Taste Skill](docs/repositories/taste-skill.md) | skill | Creative direction | MIT | Source A | not run |
| 02 | [Impeccable](docs/repositories/impeccable.md) | skill and CLI | Design critique | Apache-2.0 | Sources A and B | not run |
| 03 | [Hallmark](docs/repositories/hallmark.md) | skill | Creative direction, Design critique | MIT | Sources A and B | not run |
| 04 | [Anthropic Frontend Design](docs/repositories/anthropic-frontend.md) | skill | Creative direction | Apache-2.0 | Source A | not run |
| 05 | [UI/UX Pro Max](docs/repositories/ui-ux-pro-max.md) | skill and CLI | Creative direction | MIT | Source A | not run |
| 23 | [Meng To Skills](docs/repositories/mengto-skills.md) | skill collection | Creative direction | MIT | Source B | not run |
| 131 | [unslop](docs/repositories/unslop.md) | agent skill for UI audit and targeted redesign | Design critique, Frontend implementation | CC BY 4.0 (LICENSE; skill metadata and CITATI… | Source N (draw to post, V13) | not run |

## B. Design and prototyping

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 06 | [Stitch Skills](docs/repositories/stitch-skills.md) | skill collection | Prototyping | Apache-2.0 | Source A | not run |
| 09 | [Open Design](docs/repositories/open-design.md) | design application and MCP | Prototyping | Apache-2.0 | Source A | not run |
| 10 | [Penpot](docs/repositories/penpot.md) | design application | Prototyping | MPL-2.0 | Source A | not run |
| 11 | [Figma Context MCP](docs/repositories/figma-context.md) | MCP server | Prototyping | MIT | Source A | not run |
| 12 | [Astryx](docs/repositories/astryx.md) | design system and CLI | Frontend implementation | MIT | Source A | not run |

## C. Frontend components and creative coding

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 07 | [Magic MCP](docs/repositories/magic-mcp.md) | MCP client package and service | Component generation | ISC | Source A | not run |
| 08 | [Magic UI](docs/repositories/magic-ui.md) | component registry | Frontend implementation | MIT | Source A | not run |
| 17 | [Sakuga VFX](docs/repositories/sakuga-vfx.md) | web component reference and skill | Visual effects | MIT | Source B | not run |
| 18 | [Rough.js](docs/repositories/rough-js.md) | JavaScript library | Illustration | MIT | Source B | passed |
| 165 | [model-viewer](docs/repositories/model-viewer.md) | Web component for interactive glTF and GLB viewing and AR | 3D rendering | Apache-2.0 (LICENSE; package.json). | Source Q (world building, V16) | passed |
| 901 | [GLSL Studies](docs/repositories/glsl-studies.md) | shader library | Shaders, Visual effects | MIT (Copyright (c) 2026 Gökay Aydoğan), cover… | Source S (added directly) | passed |

## D. Illustration and animation

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 16 | [Line Art Animation](docs/repositories/line-art-animation.md) | skill and TypeScript library | Illustration, Animation | MIT | Source B | not run |
| 19 | [Motion Canvas](docs/repositories/motion-canvas.md) | programmatic motion framework | Animation, Video composition | MIT | Source B | not run |

## E. Core 3D authoring and rendering

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 13 | [Three.js](docs/repositories/three-js.md) | 3D rendering library | 3D rendering | MIT | Sources A and B | passed |
| 14 | [Blender MCP](docs/repositories/blender-mcp.md) | MCP server and Blender add-on | 3D authoring | MIT | Sources A and B | not run |
| 83 | [Blender](docs/repositories/blender.md) | application | 3D authoring, 3D rendering | GNU General Public License, Version 3 as a wh… | Source J (filmmaking, V8) | passed |
| 116 | [Taichi](docs/repositories/taichi.md) | Python-embedded parallel programming language and JIT compiler | Simulation | Apache-2.0 (LICENSE) | Source M (character studio, V10) | not run |
| 117 | [glTF-Blender-IO](docs/repositories/gltf-blender-io.md) | Blender add-on (bundled glTF 2.0 importer and exporter) | Interchange | Apache-2.0 (LICENSE.txt) | Source M (character studio, V10) | passed |
| 124 | [trimesh](docs/repositories/trimesh.md) | Python library and CLI | Mesh validation | MIT | Source H (verifiable Blender engineering) | passed |
| 161 | [OpenSCAD](docs/repositories/openscad.md) | Scripted solid CAD application and command line | Solid CAD, Procedural geometry | GPL-2.0-or-later with a special exception all… | Source Q (world building, V16) | not run |
| 164 | [Material Maker](docs/repositories/material-maker.md) | Desktop procedural texture and 3D painting application (Godot-based) | Texturing | MIT (LICENSE.md, Copyright 2018-present Rodol… | Source Q (world building, V16) | not run |

## F. Video composition and post-production

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 15 | [HyperFrames](docs/repositories/hyperframes.md) | HTML video framework, CLI and editor | Video composition | Apache-2.0 | Sources A and B | not run |
| 20 | [Scarlet](docs/repositories/scarlet.md) | desktop video editor | Video editing | MIT | Source B | not run |
| 21 | [Video Use](docs/repositories/video-use.md) | skill and Python editing workflow | Video editing | MIT | Source B | not run |
| 22 | [Real-ESRGAN](docs/repositories/real-esrgan.md) | restoration model and CLI scripts | Upscaling | BSD-3-Clause | Source B | not run |
| 24 | [Remotion](docs/repositories/remotion.md) | React video framework | Video composition | Remotion License | Source B | not run |
| 25 | [FFmpeg](docs/repositories/ffmpeg.md) | CLI and media libraries | Media processing | LGPL-2.1-or-later baseline; build-dependent | Source B | passed |
| 85 | [Colour](docs/repositories/colour.md) | library | Color management | BSD-3-Clause (LICENSE; Copyright 2013 Colour … | Source J (filmmaking, V8) | not run |
| 86 | [RIFE](docs/repositories/rife.md) | model and inference code | Frame interpolation | MIT (LICENSE; Copyright Megvii Inc.) | Source J (filmmaking, V8) | not feasible here |
| 87 | [Auto-Editor](docs/repositories/auto-editor.md) | CLI application | Video editing | Unlicense (public domain) for everything in t… | Source J (filmmaking, V8) | not run |

## G. AI-assisted 3D asset production

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 26 | [SAM 3D Objects](docs/repositories/sam-3d-objects.md) | model and inference code | Image-to-3D, Spatial reconstruction | SAM License (custom Meta license, covers code… | Source C (3D) | not feasible here |
| 27 | [Stable Fast 3D (SF3D)](docs/repositories/stable-fast-3d.md) | model and inference code | Image-to-3D | Stability AI Community License Agreement (LIC… | Source C (3D) | not feasible here |
| 28 | [MeshAnything V2](docs/repositories/meshanything-v2.md) | model and inference code | Retopology | S-Lab License 1.0 (non-commercial) | Source C (3D) | not feasible here |
| 29 | [UniRig](docs/repositories/unirig.md) | model and inference code | Rigging | MIT (repository); vendored src/model/michelan… | Source C (3D) | not feasible here |
| 30 | [Dream Textures](docs/repositories/dream-textures.md) | Blender add-on | Texturing, Illustration | GPL-3.0 | Source C (3D) | not feasible here |
| 31 | [ComfyUI-3D-Pack (Comfy3D)](docs/repositories/comfyui-3d-pack.md) | ComfyUI custom nodes | Image-to-3D, Spatial reconstruction, Texturing | MIT License | Source C (3D) | not feasible here |
| 32 | [Gaussian Splatting](docs/repositories/gaussian-splatting.md) | model and inference code | Spatial reconstruction, 3D rendering | Gaussian-Splatting License (Inria and MPII; r… | Source C (3D) | not feasible here |
| 67 | [TRELLIS.2](docs/repositories/trellis-2.md) | model and inference code | Image-to-3D, Texturing | MIT (code and TRELLIS.2-4B model) | Source Q (world building, V16) | not feasible here |
| 77 | [TripoSG](docs/repositories/triposg.md) | model and inference code | Image-to-3D | MIT (LICENSE) for the repository, with third-… | Source J (filmmaking, V8) | not feasible here |
| 78 | [Hunyuan3D 2.1](docs/repositories/hunyuan3d-2-1.md) | model and inference code | Image-to-3D, Texturing | Tencent Hunyuan 3D 2.1 Community License Agre… | Source J (filmmaking, V8) | not feasible here |
| 108 | [TRELLIS](docs/repositories/trellis.md) | model and inference code | Image-to-3D | MIT (code and models). The submodules diffoct… | Source M (character studio, V10) | not feasible here |
| 109 | [TripoSR](docs/repositories/triposr.md) | model and inference code | Image-to-3D | MIT (code and model; Copyright 2024 Tripo AI … | Source M (character studio, V10) | not feasible here |
| 110 | [Hunyuan3D-2](docs/repositories/hunyuan3d-2.md) | model family and inference code | Image-to-3D, Texturing | Tencent Hunyuan 3D 2.0 Community License Agre… | Source M (character studio, V10) | not feasible here |

## H. Supplementary research candidates

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 58 | [Graphify](docs/repositories/graphify.md) | CLI | Project intelligence | Apache-2.0 | Supplementary | not run |
| 59 | [Spec Kit](docs/repositories/spec-kit.md) | framework | Specification | MIT | Supplementary | passed |
| 60 | [Claude Mem](docs/repositories/claude-mem.md) | plugin | Project intelligence | Apache-2.0 (open core) | Supplementary | not run |
| 61 | [Awesome DESIGN.md](docs/repositories/awesome-design-md.md) | curated list | Design-system extraction | MIT | Supplementary | not run |
| 62 | [Designlang (design-extract)](docs/repositories/designlang.md) | CLI | Design-system extraction | MIT | Supplementary | not run |
| 65 | [Dream Loop](docs/repositories/dream-loop.md) | skill | Creative direction, Design critique, 3D orchestration | MIT License | Supplementary | not run |
| 66 | [Blender Skills](docs/repositories/blender-skills.md) | skill collection | 3D authoring, 3D orchestration | MIT License | Supplementary | not run |
| 68 | [React Bits](docs/repositories/react-bits.md) | library | Component generation, Animation | MIT + Commons Clause License Condition v1.0 (… | Supplementary | not run |
| 69 | [Awesome Claude Skills](docs/repositories/awesome-claude-skills.md) | curated list | Discovery | No LICENSE file at the repository root (GitHu… | Supplementary | not run |

## I. Motion films, explainers and engines

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 33 | [Huashu Motion](docs/repositories/huashu-motion.md) | skill | Video composition, Animation, Creative direction | MIT (code and docs), with bundled GSAP under … | Source D (cinema) | not run |
| 34 | [anything2explainer](docs/repositories/anything2explainer.md) | skill | Video composition, Animation | PolyForm Noncommercial License 1.0.0 (toolkit… | Source D (cinema) | not run |
| 35 | [OpenScreen](docs/repositories/openscreen.md) | application | Video editing, Media processing | MIT | Source D (cinema) | not run |
| 36 | [OneTake](docs/repositories/onetake.md) | skill | Animation, Video composition | PolyForm Noncommercial License 1.0.0 | Source D (cinema) | not run |
| 37 | [Lemo Opuscar](docs/repositories/lemo-opuscar.md) | plugin | Video composition, Animation, Creative direction | Mixed: code MIT; all Markdown docs and image-… | Source D (cinema) | not run |
| 38 | [EffectCraft](docs/repositories/effectcraft.md) | application | Visual effects, Animation, Video composition | MIT OR Apache-2.0 (dual, at your option); Art… | Source D (cinema) | not run |
| 39 | [GSAP](docs/repositories/gsap.md) | library | Animation, Frontend implementation | GreenSock Standard 'no charge' license (https… | Source D (cinema) | passed |
| 40 | [ComfyUI](docs/repositories/comfyui.md) | application | Media processing, Illustration | GPL-3.0 | Source D (cinema) | passed |
| 41 | [Remotion skills](docs/repositories/remotion-skills.md) | skill collection | Video composition, Animation | No license stated in the pinned repo (no LICE… | Source D (cinema) | not run |

## J. Game development

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 42 | [Godot Engine](docs/repositories/godot.md) | game engine | Game engine | MIT | Source E (games) | not run |
| 43 | [Godot MCP](docs/repositories/godot-mcp.md) | MCP server | Game engine, Prototyping | MIT | Source E (games) | not run |
| 44 | [Phaser](docs/repositories/phaser.md) | framework | Game engine | MIT | Source E (games) | passed |
| 45 | [Bevy](docs/repositories/bevy.md) | game engine | Game engine | MIT OR Apache-2.0 (dual, at your option) | Source E (games) | not run |
| 46 | [Babylon.js](docs/repositories/babylonjs.md) | framework | 3D rendering, Game engine | Apache-2.0 | Source E (games) | passed |
| 47 | [Rapier](docs/repositories/rapier.md) | physics engine | Physics | Apache-2.0 | Source E (games) | passed |
| 48 | [Jolt Physics](docs/repositories/jolt-physics.md) | physics engine | Physics | MIT | Source E (games) | not run |
| 49 | [Matter.js](docs/repositories/matter-js.md) | physics engine | Physics | MIT | Source E (games) | passed |
| 50 | [Pixelorama](docs/repositories/pixelorama.md) | application | Pixel art, Animation | MIT | Source E (games) | not run |
| 51 | [Blockbench](docs/repositories/blockbench.md) | application | 3D authoring, Texturing | GPL-3.0 (source code); plugins and themes are… | Source E (games) | not run |
| 52 | [LDtk (Level Designer Toolkit)](docs/repositories/ldtk.md) | application | Level design | MIT | Source E (games) | not run |
| 53 | [howler.js](docs/repositories/howler.md) | library | Game audio | MIT | Source E (games) | not run |
| 54 | [jsfxr](docs/repositories/jsfxr.md) | library | Game audio | Unlicense (public domain dedication) | Source E (games) | passed |
| 55 | [ink (inkle)](docs/repositories/ink.md) | framework | Narrative | MIT | Source E (games) | passed |
| 56 | [Colyseus](docs/repositories/colyseus.md) | framework | Multiplayer | MIT | Source E (games) | passed |
| 57 | [Nakama](docs/repositories/nakama.md) | application | Multiplayer | Apache-2.0 | Source E (games) | not run |
| 115 | [Effekseer](docs/repositories/effekseer.md) | particle effect editor and runtime libraries | Visual effects | MIT (LICENSE, LICENSE_TOOL, LICENSE_RUNTIME_D… | Source M (character studio, V10) | not run |
| 150 | [Unreal Engine](docs/repositories/unreal-engine.md) | game engine | Game engine, Runtime verification | Unreal Engine EULA (proprietary; source avail… | Source P (Unreal runtime article, V15) | passed |
| 151 | [CraftBench-UE](docs/repositories/craftbench-ue.md) | benchmark and evaluation harness | Runtime verification | MIT for the harness, tasks, references and te… | Source P (Unreal runtime article, V15) | not feasible here |

## K. Expressive motion

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 70 | [pixelfx](docs/repositories/pixelfx.md) | library | Visual effects, Pixel art | MIT (code and effects); the Patch Pixel font … | Source F (expressive motion) | passed |
| 71 | [motionmaxxing](docs/repositories/motionmaxxing.md) | skill | Video composition, Animation, Creative direction | Apache-2.0 (original work); bundled GSAP is u… | Source F (expressive motion) | not run |
| 72 | [reanimate](docs/repositories/reanimate.md) | skill | Animation, Frontend implementation | MIT | Source F (expressive motion) | not run |
| 73 | [Motion (formerly Framer Motion)](docs/repositories/motion.md) | library | Animation, Frontend implementation | MIT | Source F (expressive motion) | passed |
| 74 | [Theatre.js](docs/repositories/theatre.md) | library | Animation | Apache-2.0 for @theatre/core and most package… | Source F (expressive motion) | passed |
| 75 | [React Three Fiber (@react-three/fiber)](docs/repositories/react-three-fiber.md) | library | 3D rendering, Frontend implementation | MIT | Source F (expressive motion) | passed |

## L. Visual direction and spatial production

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 63 | [Anatomy](docs/repositories/anatomy.md) | skill | Illustration, Animation | MIT | Source G (visual and spatial production) | not run |
| 118 | [3D Model Anything](docs/repositories/3d-model-anything.md) | iOS capture app, Three.js viewer and agent skill | Spatial reconstruction, 3D authoring | MIT (code and the scan-to-threejs skill); fil… | Source G (visual and spatial production) | not run |
| 119 | [tldraw](docs/repositories/tldraw.md) | infinite canvas SDK (React library) | Frontend implementation, Prototyping | tldraw license (custom, source-available, tld… | Source G (visual and spatial production) | not run |
| 120 | [cinetic](docs/repositories/cinetic.md) | skill | Video composition, Shot planning, Animation | MIT | Source G (visual and spatial production) | not run |
| 121 | [vork](docs/repositories/vork.md) | headless GPU rendering engine (CLI, TypeScript and Python SDKs, agent skill) | 3D rendering, Visual effects | vork Preview License (Nullframe, Inc.), sourc… | Source G (visual and spatial production) | not run |
| 122 | [Tweakpane](docs/repositories/tweakpane.md) | library | Frontend implementation | MIT | Source G (visual and spatial production) | not run |
| 123 | [DESIGN.md](docs/repositories/design-md.md) | format specification and CLI | Specification | Apache-2.0 | Source G (visual and spatial production) | not run |
| 127 | [Excalidraw](docs/repositories/excalidraw.md) | whiteboard editor, embeddable React component and hosted app | Shot planning, Creative direction | MIT (LICENSE; Copyright (c) 2020 Excalidraw) | Source N (draw to post, V13) | not run |

## N. Character performance and filmmaking

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 76 | [FLUX](docs/repositories/flux.md) | model and inference code | Image generation | Apache-2.0 (repository code) | Source J (filmmaking, V8) | not feasible here |
| 79 | [MoMask](docs/repositories/momask.md) | model and inference code | Animation | MIT (LICENSE) | Source J (filmmaking, V8) | not feasible here |
| 80 | [4D-Humans](docs/repositories/4d-humans.md) | model and inference code | Motion capture | MIT (LICENSE.md, Copyright 2023 UC Regents, S… | Source J (filmmaking, V8) | not feasible here |
| 81 | [SMPL-X](docs/repositories/smplx.md) | library and model files | Rigging | Software Copyright License for non-commercial… | Source J (filmmaking, V8) | not feasible here |
| 82 | [Audio2Face-3D](docs/repositories/audio2face-3d.md) | hub of SDKs, plugins and models | Facial animation | No LICENSE file in the pinned tree. The READM… | Source J (filmmaking, V8) | not feasible here |
| 84 | [MMAudio](docs/repositories/mmaudio.md) | model and inference code | Audio generation | MIT (LICENSE; Copyright 2024 Sony Research In… | Source J (filmmaking, V8) | not feasible here |
| 113 | [FreeMoCap](docs/repositories/freemocap.md) | desktop application with Python backend (markerless motion capture) | Motion capture | AGPL-3.0 (LICENSE). The README says a differe… | Source M (character studio, V10) | not feasible here |
| 114 | [Rokoko Studio Live](docs/repositories/rokoko-studio-live.md) | Blender add-on (live data receiver, recorder and retargeter) | Motion capture | LGPL-3.0 (LICENSE.md); the README license bad… | Source M (character studio, V10) | not feasible here |

## O. Blender technical artistry

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 88 | [Blender MCP Bridge](docs/repositories/blender-mcp-bridge.md) | MCP server and Blender add-on | 3D orchestration | MIT (LICENSE: Copyright (c) 2026 seehiong) | Source K (Blender technical artistry, V9) | not run |
| 89 | [Blender MCP Assembly Skill](docs/repositories/blender-mcp-assembly-skill.md) | skill | 3D authoring | No license file in the pinned tree (README.md… | Source K (Blender technical artistry, V9) | not run |
| 90 | [Spring Bones](docs/repositories/springbones.md) | Blender add-on (single file) | Simulation | No license file in the pinned tree (README.md… | Source K (Blender technical artistry, V9) | not run |
| 91 | [ActionPoser](docs/repositories/actionposer.md) | Blender add-on | Rigging | GPL-2.0 (LICENSE.txt is the GNU GPL version 2… | Source K (Blender technical artistry, V9) | not run |
| 92 | [AnimAide](docs/repositories/animaide.md) | Blender add-on | Animation | GPL-3.0-or-later (license header in __init__.… | Source K (Blender technical artistry, V9) | not run |
| 93 | [Ucupaint](docs/repositories/ucupaint.md) | Blender add-on and extension | Texturing | GPL-3.0-or-later (blender_manifest.toml); COP… | Source K (Blender technical artistry, V9) | not run |
| 94 | [Material Combiner](docs/repositories/material-combiner.md) | Blender add-on | Texturing | GPL-3.0 (LICENSE file). The module docstring … | Source K (Blender technical artistry, V9) | not run |
| 95 | [UVgami](docs/repositories/uvgami.md) | Blender extension with downloadable unwrap engines | UV unwrapping | Add-on GPL-3.0-or-later (LICENSE, blender_man… | Source K (Blender technical artistry, V9) | not run |
| 96 | [Sverchok](docs/repositories/sverchok.md) | Blender add-on (node editor) | Procedural geometry | GPL-3.0 (LICENSE and README). The __init__.py… | Source K (Blender technical artistry, V9) | not run |
| 97 | [Tissue](docs/repositories/tissue.md) | Blender add-on and extension | Procedural geometry | GPL-3.0-or-later (blender_manifest.toml and S… | Source K (Blender technical artistry, V9) | not run |
| 98 | [LeoMoon LightStudio](docs/repositories/lightstudio.md) | Blender extension | Lighting and camera | GPL-3.0-or-later (lightstudio/blender_manifes… | Source K (Blender technical artistry, V9) | not run |
| 99 | [Camera Shakify](docs/repositories/camera-shakify.md) | Blender extension | Lighting and camera | Code GPL-3.0-or-later (LICENSE_CODE.md, blend… | Source K (Blender technical artistry, V9) | not run |
| 100 | [PSK/PSA](docs/repositories/psk-psa.md) | Blender extension (importer and exporter) | Interchange | GPL-3.0-or-later (pyproject.toml, blender_man… | Source K (Blender technical artistry, V9) | not run |
| 111 | [GameRig](docs/repositories/gamerig.md) | Blender add-on (Rigify feature set) | Rigging | GPL-2.0 (LICENSE.txt, GNU General Public Lice… | Source M (character studio, V10) | not run |
| 112 | [BlenRig](docs/repositories/blenrig.md) | Blender add-on (rigging system) | Rigging | GPL-3.0 (LICENSE file); the file headers stat… | Source M (character studio, V10) | not run |

## P. Code-driven cinema

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 64 | [Video Shotcraft](docs/repositories/video-shotcraft.md) | skill | Video composition, Shot planning, Animation | Apache-2.0 | Source L (code-driven cinema, V10) | not run |
| 101 | [CineCode](docs/repositories/cinecode.md) | skill and toolkit | Video composition, Shot planning, Audio generation | MIT (Copyright (c) 2026 Sarp Yildiz). 51 of t… | Source L (code-driven cinema, V10) | not run |
| 102 | [Every Frame is Code](docs/repositories/every-frame-is-code.md) | skill and runtime kit (packaged as motion-kit) | Video composition, Animation, Visual effects | MIT (Copyright (c) 2026 Aleksandr) | Source L (code-driven cinema, V10) | not run |
| 103 | [Marketing Videos](docs/repositories/marketing-videos.md) | skill pack and Remotion scaffold | Video composition, Animation, Shot planning | MIT (Copyright (c) 2026 Sub Level). Example c… | Source L (code-driven cinema, V10) | not run |
| 104 | [Cinematic Video Skill](docs/repositories/cinematic-video-skill.md) | skill and project template | Video composition, Narrative, Audio generation | MIT (Copyright (c) 2026 mylxsw) | Source L (code-driven cinema, V10) | not run |
| 105 | [Video Motion Craft](docs/repositories/video-motion-craft.md) | skill (motion rules, FFmpeg scripts) | Animation, Video editing, Video composition | MIT for original parts (Copyright (c) 2026 vi… | Source L (code-driven cinema, V10) | not run |
| 106 | [Motion Lab](docs/repositories/motion-lab.md) | lab repository with agent skills | Video composition, Animation, Video editing | No license file in the pinned tree; GitHub re… | Source L (code-driven cinema, V10) | not run |
| 107 | [ESCAPEMENT](docs/repositories/escapement.md) | reference implementation (one finished film) | 3D rendering, Procedural geometry, Shot planning | Code: MIT (Copyright (c) 2026 Leon Lin). Musi… | Source L (code-driven cinema, V10) | not feasible here |

## Q. Illustration, paper and delivery

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 125 | [anidoodle](docs/repositories/anidoodle.md) | agent skill and plugin with a deterministic code-drawing engine | Illustration, Animation | Apache-2.0 (LICENSE; Copyright 2026 Alex Gree… | Source N (draw to post, V13) | not run |
| 126 | [papercraft](docs/repositories/papercraft.md) | agent skill with a browser paper-scene kit, templates and capture scripts | Illustration, Animation | MIT (LICENSE; Copyright (c) 2026 Shikhar) | Source N (draw to post, V13) | not run |
| 128 | [mg-styles-15](docs/repositories/mg-styles-15.md) | reference collection of 15 motion-design films with prompts, source and a deterministic renderer | Animation, Creative direction | MIT (LICENSE; Copyright (c) 2026 Vincentwei10… | Source N (draw to post, V13) | not run |
| 129 | [Lottie Web](docs/repositories/lottie-web.md) | browser animation player (JavaScript) with an After Effects export extension | Animation, Frontend implementation | MIT (LICENSE.md; Copyright (c) 2015 Bodymovin) | Source N (draw to post, V13) | not run |
| 130 | [rembg](docs/repositories/rembg.md) | Python library, CLI, HTTP server and Docker image for background removal | Background removal | MIT (LICENSE.txt; Copyright (c) 2020 Daniel G… | Source N (draw to post, V13) | not run |

## R. World building and environments

| # | Reference | Type | Primary | License | Source | Smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 152 | [Arcada](docs/repositories/arcada.md) | Browser floor-plan editor (client plus separate backend) | Architecture, Level design | Apache-2.0 (LICENSE at the pinned commit) | Source Q (world building, V16) | not run |
| 153 | [Pascal Editor](docs/repositories/pascal-editor.md) | Browser building editor, CLI and MCP server | Architecture, 3D authoring | MIT (Copyright 2026 Pascal Group Inc.); packa… | Source Q (world building, V16) | not feasible here |
| 154 | [KayKit Furniture Bits](docs/repositories/kaykit-furniture-bits.md) | Asset pack (CC0 low-poly furniture) | Asset library | CC0 1.0 (LICENSE.txt reads "Creative Commons … | Source Q (world building, V16) | passed |
| 155 | [KayKit City Builder Bits](docs/repositories/kaykit-city-builder-bits.md) | Asset pack (CC0 low-poly city kit) | Asset library, Level design | CC0 1.0 (LICENSE.txt reads "Creative Commons … | Source Q (world building, V16) | passed |
| 156 | [Blosm](docs/repositories/blosm.md) | Blender add-on (geographic importer) | Geodata and terrain, 3D authoring | GPL-3.0-or-later on the release branch (blend… | Source Q (world building, V16) | not feasible here |
| 157 | [BlenderGIS](docs/repositories/blendergis.md) | Blender add-on (GIS bridge) | Geodata and terrain, 3D authoring | GPL-3.0 (LICENSE is GPLv3; __init__.py header… | Source Q (world building, V16) | not feasible here |
| 158 | [TouchTerrain](docs/repositories/touchterrain.md) | Python library, notebooks and web app (DEM to printable terrain) | Geodata and terrain, Procedural geometry | GPL-3.0 (the LICENSE file is a two-line state… | Source Q (world building, V16) | not feasible here |
| 159 | [EZ-Tree](docs/repositories/ez-tree.md) | JavaScript library and browser app (procedural trees for Three.js) | Procedural geometry, 3D rendering | MIT (Copyright 2024 Daniel Greenheck). Bark t… | Source Q (world building, V16) | passed |
| 160 | [Goxel](docs/repositories/goxel.md) | Desktop voxel editor | 3D authoring | GPL-3.0 (COPYING is GPLv3; README: a commerci… | Source Q (world building, V16) | not run |
| 162 | [Meshroom](docs/repositories/meshroom.md) | Node-based pipeline framework with a photogrammetry plugin | Spatial reconstruction, 3D orchestration | MPL-2.0 (COPYING.md and LICENSE-MPL2.md). Ali… | Source Q (world building, V16) | not feasible here |
| 163 | [SuperSplat](docs/repositories/supersplat.md) | Browser Gaussian splat editor | Spatial reconstruction, 3D rendering | MIT (Copyright 2011-2026 PlayCanvas Ltd). | Source Q (world building, V16) | not run |

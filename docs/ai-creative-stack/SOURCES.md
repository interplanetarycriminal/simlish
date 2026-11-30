# Sources and provenance

Where all 148 references came from, how sure that attribution is, and how each URL was checked. Attribution and verification are tracked separately: a repository can be fully verified while its source attribution stays provisional.

![Collection provenance from fourteen collections, a research-derived pair and a separate research list](docs/diagrams/collection-provenance.svg)

## Counts

| Group | References | Attribution status |
| --- | --- | --- |
| Source A only | 10 | Provisional |
| Source B only | 10 | Provisional |
| Shared by A and B | 5 | Provisional |
| **First two collections** | **25** | 15 + 15 − 5 shared |
| Source C: 3D post | 7 | Confirmed from the user-supplied transcript |
| Source D: cinematic post | 9 new (18 listed) | User-supplied transcript; repeats not identified |
| Source E: game-development post | 16 | User-supplied transcript |
| Source F: expressive-animation post | 6 new (12 listed) | User-supplied transcript; 6 repeats recorded as associations |
| Source G: visual and spatial production collection (V11) | 7: 6 new and Anatomy promoted (17 listed) | User-supplied list; 10 other repeats recorded as associations |
| Source H: verifiable Blender engineering article (V12) | 1 new (trimesh) | Read through an indexed mirror; Blender MCP, TRELLIS.2 and Blender recorded as associations |
| Source J: filmmaking post (V8) | 12 new (15 listed) | User-supplied transcript; 3 repeats recorded |
| Source K: Blender technical-artistry post (V9) | 13 | User-supplied transcript; no duplicates |
| Source L: code-driven cinema post (V10) | 8: 7 new and Video Shotcraft promoted (8 listed) | User-supplied transcript |
| Source M: character-studio post (V10) | 10 new (14 listed) | User-supplied transcript; 4 repeats recorded |
| Source N: draw-to-post collection (V13) | 7 new (15 listed) | User-supplied transcript; 8 repeats recorded |
| Source Q: world-building collection (V16) | 15: 14 new and TRELLIS.2 promoted (16 listed) | User-supplied transcript; post URL not established; Blockbench recorded as a repeat |
| **Collection-associated** | **136** | |
| Source O: interactive learning article (V14) | 0 new | Read through an indexed mirror; deepens Anatomy |
| Source P: Unreal runtime article (V15) | 2, research-derived | Unreal Engine (gated) and CraftBench-UE; not confirmed as links in the article |
| Source R: directing article (V16.1) | 0 new | Read in full through a mirror; seven repeats recorded |
| Source S: added directly by the user | 1 | GLSL Studies, supplied with its link on 2026-11-30 |
| Supplementary candidates | 9 | Not attributable to any post |
| **Standard registry** | **148** | The manual's stable numbers, 1 to 131 and 150 to 165, and 901 |

Not counted above: **source I**, the opt-in software-analysis module, 18 references kept in [their own registry](registry/optional/software-analysis.json) and numbered 132 to 149, which makes 166 in this edition. See [below](#source-i-optional-software-analysis-module-18-opt-in).

The validator recomputes these counts from [the registry](registry/repositories.json) and fails if they change without this page.

## The posts

| Source | Post | How the list was obtained |
| --- | --- | --- |
| A | https://x.com/0xnicc0/status/2125567907522379841 | Recovered from a likely matching mirrored post. 15 references. |
| B | https://x.com/flxrnc/status/2125681086722097551 | Recovered from a likely matching mirrored post. 15 references. |
| C | https://x.com/thegreatest_sv/status/2125614738943934706 | A transcript supplied by the user, naming exactly seven repositories. |
| D | Not supplied | A transcript of a cinematic-production post supplied by the user: 18 names, 9 new. |
| E | Not supplied | A transcript of a game-development post supplied by the user: 16 names, all new. |
| F | Not supplied | A transcript of an expressive-animation post supplied by the user: 12 names, 6 new. |
| G | Not supplied | The V11 release (28 November 2026), from a user-supplied list of 17 references titled sketch, scan, style, animate, premiere: 6 new. Author and post URL not supplied. |
| H | https://x.com/0xcodio/status/2109275834984915150 | The recovered @0xCodio article, read through an indexed mirror on 2026-11-28: 1 new GitHub reference. See below. |
| I | https://x.com/cabbitar/status/2125997373507944531 | The V12+ edition (29 November 2026), carried into V16.3+, from a user-supplied transcript; the X page returned a cache miss. 18 GitHub references and two methods, kept as an opt-in module. |
| J | Not supplied | V8: a transcript of a filmmaking post, 15 names, 12 new. |
| K | Not supplied | V9: a transcript of a Blender technical-artistry post, 13 names, all new. Author not supplied. |
| L | Not supplied | V10: a transcript of a code-driven cinema post, 8 names, 7 new. |
| M | Not supplied | V10: a transcript of a character-studio post, 14 names, 10 new. |
| N | Not supplied | V13: a transcript titled "Loops. Paper. Styles. Cutouts. Upscale. Taste.", 15 names, 7 new. |
| O | https://x.com/elvar_official/status/2111831136171151589 | V14: an article on interactive learning machines, read through an indexed mirror on 2026-11-30. No new reference. |
| P | https://x.com/0xcodio/status/2114351428433011132 | V15: an article on Unreal C++ and Blueprints, read through a mirror on 2026-11-30. Two references added by research. |
| Q | Not established | V16: a transcript of a world-building list supplied by the user, 16 names, 14 new. V16 gave a post ID that V16.1 found belongs to source R. |
| R | https://x.com/0xclayo/status/2124125885632590224 | V16.1: an article on directing films with an agent, read in full through a mirror on 2026-11-30. No new reference. |
| S | Not a post | 30 November 2026: a repository link supplied by the user. 1 reference. |

Apart from sources H, O, P and R (read through mirrors), the posts themselves were not readable from this environment. The A/B split below follows the order of the seed list in the `simlish` README and catalogue v1, where the first 15 entries form one set. Treat which set belongs to which post as provisional until someone checks the posts.

## Source A (15, provisional)

| Reference | Original URL | Verification |
| --- | --- | --- |
| [Taste Skill](docs/repositories/taste-skill.md) | https://github.com/Leonxlnx/taste-skill | verified |
| [Impeccable](docs/repositories/impeccable.md) | https://github.com/pbakaus/impeccable | verified |
| [Hallmark](docs/repositories/hallmark.md) | https://github.com/Nutlope/hallmark | verified |
| [Anthropic Frontend Design](docs/repositories/anthropic-frontend.md) | https://github.com/anthropics/skills/tree/main/skills/frontend-design | verified |
| [UI/UX Pro Max](docs/repositories/ui-ux-pro-max.md) | https://github.com/nextlevelbuilder/ui-ux-pro-max-skill | verified |
| [Stitch Skills](docs/repositories/stitch-skills.md) | https://github.com/google-labs-code/stitch-skills | verified |
| [Open Design](docs/repositories/open-design.md) | https://github.com/nexu-io/open-design | verified |
| [Penpot](docs/repositories/penpot.md) | https://github.com/penpot/penpot | verified |
| [Figma Context MCP](docs/repositories/figma-context.md) | https://github.com/GLips/Figma-Context-MCP | verified |
| [Astryx](docs/repositories/astryx.md) | https://github.com/meta/astryx | verified |
| [Magic MCP](docs/repositories/magic-mcp.md) | https://github.com/21st-dev/magic-mcp | verified |
| [Magic UI](docs/repositories/magic-ui.md) | https://github.com/magicuidesign/magicui | verified |
| [Three.js](docs/repositories/three-js.md) | https://github.com/mrdoob/three.js | verified |
| [Blender MCP](docs/repositories/blender-mcp.md) | https://github.com/ahujasid/mcp-for-blender | verified |
| [HyperFrames](docs/repositories/hyperframes.md) | https://github.com/heygen-com/hyperframes | verified |

## Source B (15, provisional)

| Reference | Original URL | Verification |
| --- | --- | --- |
| [Impeccable](docs/repositories/impeccable.md) | https://github.com/pbakaus/impeccable | verified |
| [Hallmark](docs/repositories/hallmark.md) | https://github.com/Nutlope/hallmark | verified |
| [Meng To Skills](docs/repositories/mengto-skills.md) | https://github.com/MengTo/Skills | verified |
| [Rough.js](docs/repositories/rough-js.md) | https://github.com/rough-stuff/rough | verified |
| [Sakuga VFX](docs/repositories/sakuga-vfx.md) | https://github.com/finktheartist/sakuga-vfx | verified |
| [Line Art Animation](docs/repositories/line-art-animation.md) | https://github.com/JDhruv14/line-art-animation | verified |
| [Motion Canvas](docs/repositories/motion-canvas.md) | https://github.com/motion-canvas/motion-canvas | verified |
| [Three.js](docs/repositories/three-js.md) | https://github.com/mrdoob/three.js | verified |
| [Blender MCP](docs/repositories/blender-mcp.md) | https://github.com/ahujasid/mcp-for-blender | verified |
| [HyperFrames](docs/repositories/hyperframes.md) | https://github.com/heygen-com/hyperframes | verified |
| [Remotion](docs/repositories/remotion.md) | https://github.com/remotion-dev/remotion | verified |
| [Scarlet](docs/repositories/scarlet.md) | https://github.com/Forward-Future/scarlet | verified |
| [Video Use](docs/repositories/video-use.md) | https://github.com/browser-use/video-use | verified |
| [Real-ESRGAN](docs/repositories/real-esrgan.md) | https://github.com/xinntao/Real-ESRGAN | verified |
| [FFmpeg](docs/repositories/ffmpeg.md) | https://github.com/FFmpeg/FFmpeg | verified |

## Source C (7, confirmed)

None of these duplicates a URL from sources A or B.

| Reference | Original URL | Verification |
| --- | --- | --- |
| [SAM 3D Objects](docs/repositories/sam-3d-objects.md) | https://github.com/facebookresearch/sam-3d-objects | verified |
| [Stable Fast 3D (SF3D)](docs/repositories/stable-fast-3d.md) | https://github.com/Stability-AI/stable-fast-3d | verified |
| [MeshAnything V2](docs/repositories/meshanything-v2.md) | https://github.com/buaacyw/MeshAnythingV2 | verified |
| [UniRig](docs/repositories/unirig.md) | https://github.com/VAST-AI-Research/UniRig | verified |
| [Dream Textures](docs/repositories/dream-textures.md) | https://github.com/carson-katri/dream-textures | verified |
| [ComfyUI-3D-Pack (Comfy3D)](docs/repositories/comfyui-3d-pack.md) | https://github.com/MrForExample/ComfyUI-3D-Pack | verified |
| [Gaussian Splatting](docs/repositories/gaussian-splatting.md) | https://github.com/graphdeco-inria/gaussian-splatting | verified |

## Source D: cinematic post (9 new of 18 listed)

A transcript supplied by the user on 2026-11-26 listed 18 tools; nine were new to the catalogue. The V7 manual identifies the post only as the fourth collection, without a URL, and does not say which nine entries were repeats, so no repeat association is recorded for D. These nine were first catalogued as "added by the user"; V7 reattributes them to this post.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 33 | [Huashu Motion](docs/repositories/huashu-motion.md) | https://github.com/alchaincyf/huashu-motion | verified |
| 34 | [anything2explainer](docs/repositories/anything2explainer.md) | https://github.com/Vincentwei1021/anything2explainer | verified |
| 35 | [OpenScreen](docs/repositories/openscreen.md) | https://github.com/getopenscreen/openscreen | verified |
| 36 | [OneTake](docs/repositories/onetake.md) | https://github.com/feitangyuan/onetake | verified |
| 37 | [Lemo Opuscar](docs/repositories/lemo-opuscar.md) | https://github.com/lemomo-ai/lemo-opuscar | verified |
| 38 | [EffectCraft](docs/repositories/effectcraft.md) | https://github.com/storytold/effectcraft | verified |
| 39 | [GSAP](docs/repositories/gsap.md) | https://github.com/greensock/GSAP | verified |
| 40 | [ComfyUI](docs/repositories/comfyui.md) | https://github.com/Comfy-Org/ComfyUI | verified |
| 41 | [Remotion skills](docs/repositories/remotion-skills.md) | https://github.com/remotion-dev/skills | verified |

## Source E: game-development post (16)

A transcript supplied by the user on 2026-11-27, without a post URL. All 16 are new; none duplicates an earlier URL. Every repository was resolved through the GitHub API and pinned on 2026-11-27.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 42 | [Godot Engine](docs/repositories/godot.md) | https://github.com/godotengine/godot | verified |
| 43 | [Godot MCP](docs/repositories/godot-mcp.md) | https://github.com/Coding-Solo/godot-mcp | verified |
| 44 | [Phaser](docs/repositories/phaser.md) | https://github.com/phaserjs/phaser | verified |
| 45 | [Bevy](docs/repositories/bevy.md) | https://github.com/bevyengine/bevy | verified |
| 46 | [Babylon.js](docs/repositories/babylonjs.md) | https://github.com/BabylonJS/Babylon.js | verified |
| 47 | [Rapier](docs/repositories/rapier.md) | https://github.com/dimforge/rapier | verified |
| 48 | [Jolt Physics](docs/repositories/jolt-physics.md) | https://github.com/jrouwe/JoltPhysics | verified |
| 49 | [Matter.js](docs/repositories/matter-js.md) | https://github.com/liabru/matter-js | verified |
| 50 | [Pixelorama](docs/repositories/pixelorama.md) | https://github.com/Orama-Interactive/Pixelorama | verified |
| 51 | [Blockbench](docs/repositories/blockbench.md) | https://github.com/JannisX11/blockbench | verified |
| 52 | [LDtk (Level Designer Toolkit)](docs/repositories/ldtk.md) | https://github.com/deepnight/ldtk | verified |
| 53 | [howler.js](docs/repositories/howler.md) | https://github.com/goldfire/howler.js | verified |
| 54 | [jsfxr](docs/repositories/jsfxr.md) | https://github.com/chr15m/jsfxr | verified |
| 55 | [ink (inkle)](docs/repositories/ink.md) | https://github.com/inkle/ink | verified |
| 56 | [Colyseus](docs/repositories/colyseus.md) | https://github.com/colyseus/colyseus | verified |
| 57 | [Nakama](docs/repositories/nakama.md) | https://github.com/heroiclabs/nakama | verified |

## Source F: expressive-animation post (6 new of 12 listed)

A transcript supplied by the user on 2026-11-27, without a post URL. It lists 12 tools. Six are new:

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 70 | [pixelfx](docs/repositories/pixelfx.md) | https://github.com/patch-gg/pixelfx | verified |
| 71 | [motionmaxxing](docs/repositories/motionmaxxing.md) | https://github.com/Tejashmakwana/motionmaxxing | verified |
| 72 | [reanimate](docs/repositories/reanimate.md) | https://github.com/NiazMorshed2007/reanimate | verified |
| 73 | [Motion (formerly Framer Motion)](docs/repositories/motion.md) | https://github.com/motiondivision/motion | verified |
| 74 | [Theatre.js](docs/repositories/theatre.md) | https://github.com/theatre-js/theatre | verified |
| 75 | [React Three Fiber (@react-three/fiber)](docs/repositories/react-three-fiber.md) | https://github.com/pmndrs/react-three-fiber | verified |

The other six repeat existing references, which keep their original source group and gain F in `source_associations`: [Hallmark](docs/repositories/hallmark.md), [Blender MCP](docs/repositories/blender-mcp.md), [Line Art Animation](docs/repositories/line-art-animation.md), [Sakuga VFX](docs/repositories/sakuga-vfx.md), [Rough.js](docs/repositories/rough-js.md), [GSAP](docs/repositories/gsap.md).

## Source G: visual and spatial production collection (6 new and 1 promoted of 17 listed)

A list of 17 references supplied by the user with the V11 release on 2026-11-28, without an author or post URL. Neither the V11 package nor this catalogue assigns it to the @0xCodio article (source H). Six are new, each pinned to its head commit on 2026-11-28:

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 118 | [3D Model Anything](docs/repositories/3d-model-anything.md) | https://github.com/wesbos/3d-model-anything | verified |
| 119 | [tldraw](docs/repositories/tldraw.md) | https://github.com/tldraw/tldraw | verified |
| 120 | [cinetic](docs/repositories/cinetic.md) | https://github.com/Leonxlnx/cinetic | verified |
| 121 | [vork](docs/repositories/vork.md) | https://github.com/voyager-so/vork | verified |
| 122 | [Tweakpane](docs/repositories/tweakpane.md) | https://github.com/cocopon/tweakpane | verified |
| 123 | [DESIGN.md](docs/repositories/design-md.md) | https://github.com/google-labs-code/design.md | verified |

Ten repeat existing references, which keep their original source group and gain G in `source_associations`: [Rough.js](docs/repositories/rough-js.md), [Lemo Opuscar](docs/repositories/lemo-opuscar.md), [Impeccable](docs/repositories/impeccable.md), [Hallmark](docs/repositories/hallmark.md), [ComfyUI](docs/repositories/comfyui.md), [Blender MCP](docs/repositories/blender-mcp.md), [Three.js](docs/repositories/three-js.md), [Video Use](docs/repositories/video-use.md), [HyperFrames](docs/repositories/hyperframes.md), [Remotion](docs/repositories/remotion.md). The eleventh, [Anatomy](docs/repositories/anatomy.md) (63), is promoted from the supplementary list: V11 lists it, so G is now its source group.

## Source H: verifiable Blender engineering article (1 new)

"Opus 5.5 Writes Blender Python for the Wrong Blender - and the Render Won't Tell You", by @0xCodio, dated October 11 (the year is not shown). Original: https://x.com/0xcodio/status/2109275834984915150. The X page itself was not readable from this environment. The article was read through the indexed mirror https://teapaw.org/0xCodio/article/2109275834984915150 on 2026-11-28; the title and the status ID match. This is the article that earlier versions of this catalogue listed as "source pending". Its recovery came with the user's V12 package.

**What it says.** A model's Blender Python fails because the API changed after the model was trained, and the defects that matter (non-manifold edges, thin walls, self-intersections) do not show in a render. Its method: pin the Blender version in the prompt and the command; pass `--python-exit-code` so tracebacks fail the run; write through `bpy.data` and `bmesh` rather than `bpy.ops`; one unit is one meter, with named dimension constants; a measured census as hard asserts; a six-view render only for proportion and placement; then numeric-only patches.

**What it names.**

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 124 | [trimesh](docs/repositories/trimesh.md) | https://github.com/mikedh/trimesh | verified |

It also names two references already in the registry, which keep their original source group and gain H in `source_associations`: [Blender MCP](docs/repositories/blender-mcp.md) (it reports the path-traversal fix in 1.6.5 and an unauthenticated TCP port) and [TRELLIS.2](docs/repositories/trellis-2.md) (its output can be non-manifold or open). Two more projects it names are hosted on Blender's own infrastructure, not GitHub, so they are tracked outside the registry and not counted: the official Blender Lab MCP Server (Blender 5.1+, which warns that it runs generated code without guards and recommends a virtual machine) and the 3D-Print Toolbox extension (no longer bundled with Blender). Neither was run here.

**What is attributed, and what is not.**

- Attributed: the two failure modes, the method above, and the facts about the tools it names. The [verifiable Blender guide](docs/verifiable-blender/README.md) says which parts come from it.
- Author-reported, not reproduced: a benchmark of 30 tasks on four Blender builds with ten models, in which the share of scripts that ran fell from 91% on Blender 3.6 to 70% on 5.0, and its token prices for Opus 5.5. Do not plan from either.
- Not attributed: the [strategy layer](docs/strategy/README.md). The article does not contain those practices; they stay this catalogue's own proposal, tested only through [kit/workledger](kit/workledger/README.md). Social-media summaries found while the article was missing are not treated as evidence.
- Ours: the gate table, the asset profiles, the PASS, FAIL, UNKNOWN and N/A rules, [kit/meshgate](kit/meshgate/README.md) and workflows 21 and 22. From V15 the catalogue uses the manual's stable reference numbers; its workflow numbers stay its own (see the [pattern crosswalk](docs/pattern-crosswalk.md)).

## Source J: filmmaking post (12 new of 15 listed)

V8, 28 November 2026. The post's idea is prompt, characters, acting, render, film. The manual's own synthesis separates identity, performance and presentation. FLUX is the FLUX.1 reading of a shortened link.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 76 | [FLUX](docs/repositories/flux.md) | https://github.com/black-forest-labs/flux | verified |
| 77 | [TripoSG](docs/repositories/triposg.md) | https://github.com/VAST-AI-Research/TripoSG | verified |
| 78 | [Hunyuan3D 2.1](docs/repositories/hunyuan3d-2-1.md) | https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1 | verified |
| 79 | [MoMask](docs/repositories/momask.md) | https://github.com/EricGuo5513/momask-codes | verified |
| 80 | [4D-Humans](docs/repositories/4d-humans.md) | https://github.com/shubham-goel/4D-Humans | verified |
| 81 | [SMPL-X](docs/repositories/smplx.md) | https://github.com/vchoutas/smplx | verified |
| 82 | [Audio2Face-3D](docs/repositories/audio2face-3d.md) | https://github.com/NVIDIA/Audio2Face-3D | verified |
| 83 | [Blender](docs/repositories/blender.md) | https://github.com/blender/blender | verified |
| 84 | [MMAudio](docs/repositories/mmaudio.md) | https://github.com/hkchengrex/MMAudio | verified |
| 85 | [Colour](docs/repositories/colour.md) | https://github.com/colour-science/colour | verified |
| 86 | [RIFE](docs/repositories/rife.md) | https://github.com/hzwer/ECCV2022-RIFE | verified |
| 87 | [Auto-Editor](docs/repositories/auto-editor.md) | https://github.com/WyattBlue/auto-editor | verified |

Repeated: [UniRig](docs/repositories/unirig.md), [Blender MCP](docs/repositories/blender-mcp.md) and [Real-ESRGAN](docs/repositories/real-esrgan.md). See the [character performance guide](docs/character-performance/README.md).

## Source K: Blender technical-artistry post (13)

V9, 28 November 2026. The post's case study (Hollow Warden: 395,358 triangles to about 80k, 78 of 129 bones for the cloak) is author-reported and was not reproduced.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 88 | [Blender MCP Bridge](docs/repositories/blender-mcp-bridge.md) | https://github.com/seehiong/blender-mcp-bridge | verified |
| 89 | [Blender MCP Assembly Skill](docs/repositories/blender-mcp-assembly-skill.md) | https://github.com/ProfRino/Blender-MCP-Assembly-Skill | verified |
| 90 | [Spring Bones](docs/repositories/springbones.md) | https://github.com/artellblender/springbones | verified |
| 91 | [ActionPoser](docs/repositories/actionposer.md) | https://github.com/Arminando/ActionPoser | verified |
| 92 | [AnimAide](docs/repositories/animaide.md) | https://github.com/aresdevo/animaide | verified |
| 93 | [Ucupaint](docs/repositories/ucupaint.md) | https://github.com/ucupumar/ucupaint | verified |
| 94 | [Material Combiner](docs/repositories/material-combiner.md) | https://github.com/Grim-es/material-combiner-addon | verified |
| 95 | [UVgami](docs/repositories/uvgami.md) | https://github.com/danielboxer/UVgami | verified |
| 96 | [Sverchok](docs/repositories/sverchok.md) | https://github.com/nortikin/sverchok | verified |
| 97 | [Tissue](docs/repositories/tissue.md) | https://github.com/alessandro-zomparelli/tissue | verified |
| 98 | [LeoMoon LightStudio](docs/repositories/lightstudio.md) | https://github.com/leomoon-studios/leomoon-lightstudio | verified |
| 99 | [Camera Shakify](docs/repositories/camera-shakify.md) | https://github.com/EatTheFuture/camera_shakify | verified |
| 100 | [PSK/PSA](docs/repositories/psk-psa.md) | https://github.com/DarklightGames/io_scene_psk_psa | verified |

See the [technical artistry guide](docs/blender-technical-artistry/README.md).

## Source L: code-driven cinema post (7 new and 1 promoted of 8 listed)

V10, 28 November 2026. [Video Shotcraft](docs/repositories/video-shotcraft.md) (64) moves from the supplementary list to this source. Its "124 recipe cards, 150 shots" was rechecked and holds; 150 counts shots, not preview files.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 64 | 101 | [CineCode](docs/repositories/cinecode.md) | https://github.com/sarpstar/cinecode | verified |
| 102 | [Every Frame is Code](docs/repositories/every-frame-is-code.md) | https://github.com/kiselas/every-frame-is-code | verified |
| 103 | [Marketing Videos](docs/repositories/marketing-videos.md) | https://github.com/sub-level/marketing-videos | verified |
| 104 | [Cinematic Video Skill](docs/repositories/cinematic-video-skill.md) | https://github.com/mylxsw/cinematic-video-skill | verified |
| 105 | [Video Motion Craft](docs/repositories/video-motion-craft.md) | https://github.com/vibegameengine/video-motion-craft | verified |
| 106 | [Motion Lab](docs/repositories/motion-lab.md) | https://github.com/berlinify/motion-lab | verified |
| 107 | [ESCAPEMENT](docs/repositories/escapement.md) | https://github.com/Leonxlnx/escapement | verified |

See the [code-driven cinema guide](docs/code-driven-cinema/README.md).

## Source M: character-studio post (10 new of 14 listed)

V10, 28 November 2026.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 108 | [TRELLIS](docs/repositories/trellis.md) | https://github.com/microsoft/TRELLIS | verified |
| 109 | [TripoSR](docs/repositories/triposr.md) | https://github.com/VAST-AI-Research/TripoSR | verified |
| 110 | [Hunyuan3D-2](docs/repositories/hunyuan3d-2.md) | https://github.com/Tencent-Hunyuan/Hunyuan3D-2 | verified |
| 111 | [GameRig](docs/repositories/gamerig.md) | https://github.com/Arminando/GameRig | verified |
| 112 | [BlenRig](docs/repositories/blenrig.md) | https://github.com/jpbouza/BlenRig | verified |
| 113 | [FreeMoCap](docs/repositories/freemocap.md) | https://github.com/freemocap/freemocap | verified |
| 114 | [Rokoko Studio Live](docs/repositories/rokoko-studio-live.md) | https://github.com/Rokoko/rokoko-studio-live-blender | verified |
| 115 | [Effekseer](docs/repositories/effekseer.md) | https://github.com/effekseer/Effekseer | verified |
| 116 | [Taichi](docs/repositories/taichi.md) | https://github.com/taichi-dev/taichi | verified |
| 117 | [glTF-Blender-IO](docs/repositories/gltf-blender-io.md) | https://github.com/KhronosGroup/glTF-Blender-IO | verified |

Repeated: [Blender MCP](docs/repositories/blender-mcp.md), [Blender](docs/repositories/blender.md), [Godot Engine](docs/repositories/godot.md) and [Three.js](docs/repositories/three-js.md). See the [character studio guide](docs/character-studio/README.md) and its [fixture](fixtures/character-studio/README.md).

## Source N: draw-to-post collection (7 new of 15 listed)

V13, 29 November 2026. Lottie is the manual's reading of a truncated link (`airbnb/lottie-web`); the original URL was never seen.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 125 | [anidoodle](docs/repositories/anidoodle.md) | https://github.com/alexgreensh/anidoodle | verified |
| 126 | [papercraft](docs/repositories/papercraft.md) | https://github.com/xikhar/papercraft | verified |
| 127 | [Excalidraw](docs/repositories/excalidraw.md) | https://github.com/excalidraw/excalidraw | verified |
| 128 | [mg-styles-15](docs/repositories/mg-styles-15.md) | https://github.com/Vincentwei1021/mg-styles-15 | verified |
| 129 | [Lottie Web](docs/repositories/lottie-web.md) | https://github.com/airbnb/lottie-web | verified |
| 130 | [rembg](docs/repositories/rembg.md) | https://github.com/danielgatis/rembg | verified |
| 131 | [unslop](docs/repositories/unslop.md) | https://github.com/heydamir/unslop | verified |

Repeated: [Real-ESRGAN](docs/repositories/real-esrgan.md), [Hallmark](docs/repositories/hallmark.md), [Open Design](docs/repositories/open-design.md), [ComfyUI](docs/repositories/comfyui.md), [Three.js](docs/repositories/three-js.md), [Blender MCP](docs/repositories/blender-mcp.md), [HyperFrames](docs/repositories/hyperframes.md) and [Remotion](docs/repositories/remotion.md). See the [illustration and paper guide](docs/illustration-paper/README.md).

## Source O: interactive learning article (no new reference)

V14. "How I Turn Any Question Into a Machine You Can Run", by @elvar_official: https://x.com/elvar_official/status/2111831136171151589. The X page was not readable; the teapaw.org mirror of the exact ID was read on 2026-11-30 (nine steps and a bonus). It is about [Anatomy](docs/repositories/anatomy.md) (63), which gains O. Its audience and production-time figures are author-reported. The lesson model, contracts, checks and kit are this catalogue's own: see [interactive learning](docs/interactive-learning/README.md).

## Source P: Unreal runtime article (2, research-derived)

V15. "Opus 5.5 Writes Unreal C++ Well. It Writes Blueprints Thirty Points Worse.", by @0xCodio, 25 October 2026: https://x.com/0xcodio/status/2114351428433011132. Read through a mirror on 2026-11-30. The two references were found by research; neither is confirmed as a link in the article.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 150 | [Unreal Engine](docs/repositories/unreal-engine.md) | https://github.com/EpicGames/UnrealEngine | gated, not read |
| 151 | [CraftBench-UE](docs/repositories/craftbench-ue.md) | https://github.com/ramenvr/craftbench-ue | verified |

**What checks out.** The study behind it, CraftBench-UE ([arXiv 2609.23142](https://arxiv.org/abs/2609.23142)), does report C++ ahead of Blueprint by 30.0 and 42.9 points (46 against 25, and 50 against 20, of 70) and 42.2% and 50.0% of on-time Blueprint submissions failing play tests after passing asset checks. These remain author-reported.

**What does not.** No Opus model is among the study's seven, so the title is not supported. The pinned repository ships no run results. The article says the official MCP cannot compile; Epic's 5.8 API documents a Live Coding compile tool. See [what the benchmark measures](docs/runtime-verification/benchmarks.md).

**Ours.** The three gates, the contracts, [kit/runtimegate](kit/runtimegate/README.md) and the [door fixture](fixtures/runtime-door/README.md), which runs in Unreal Engine 5.7.3 on the machine this catalogue was built on.

## Source Q: world-building collection (15: 14 new, 1 promoted)

V16, from a transcript supplied by the user: 16 names. Two were already here. [TRELLIS.2](docs/repositories/trellis-2.md) (67 in this catalogue's numbering) moves from the supplementary list to this collection, and [Blockbench](docs/repositories/blockbench.md) gains Q as a repeat. Every URL resolved on 2026-11-30 and is pinned to its head commit.

**The post is not established.** V16 attributed this list to post 2124125885632590224. V16.1 found that ID belongs to the directing article (source R), and reading that article confirms it: it is about directing films and does not list these repositories. The list's own post URL stays unknown.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 67 | [TRELLIS.2](docs/repositories/trellis-2.md) | https://github.com/microsoft/TRELLIS.2 | verified |
| 152 | [Arcada](docs/repositories/arcada.md) | https://github.com/mehanix/arcada | verified |
| 153 | [Pascal Editor](docs/repositories/pascal-editor.md) | https://github.com/pascalorg/editor | verified |
| 154 | [KayKit Furniture Bits](docs/repositories/kaykit-furniture-bits.md) | https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0 | verified |
| 155 | [KayKit City Builder Bits](docs/repositories/kaykit-city-builder-bits.md) | https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0 | verified |
| 156 | [Blosm](docs/repositories/blosm.md) | https://github.com/vvoovv/blosm | verified |
| 157 | [BlenderGIS](docs/repositories/blendergis.md) | https://github.com/domlysz/BlenderGIS | verified |
| 158 | [TouchTerrain](docs/repositories/touchterrain.md) | https://github.com/ChHarding/TouchTerrain_for_CAGEO | verified |
| 159 | [EZ-Tree](docs/repositories/ez-tree.md) | https://github.com/dgreenheck/ez-tree | verified |
| 160 | [Goxel](docs/repositories/goxel.md) | https://github.com/guillaumechereau/goxel | verified |
| 161 | [OpenSCAD](docs/repositories/openscad.md) | https://github.com/openscad/openscad | verified |
| 162 | [Meshroom](docs/repositories/meshroom.md) | https://github.com/alicevision/Meshroom | verified |
| 163 | [SuperSplat](docs/repositories/supersplat.md) | https://github.com/playcanvas/supersplat | verified |
| 164 | [Material Maker](docs/repositories/material-maker.md) | https://github.com/RodZill4/material-maker | verified |
| 165 | [model-viewer](docs/repositories/model-viewer.md) | https://github.com/google/model-viewer | verified |

Repeated: [Blockbench](docs/repositories/blockbench.md). See [world building](docs/world-building/README.md).

## Source R: directing article (no new reference)

V16.1. "Directing Fable 5.2: How to Get a Real Film Out of One Prompt", by @0xclayo, 21 November: https://x.com/0xclayo/status/2124125885632590224. The X page was not readable; the teapaw.org mirror of the exact ID was read in full on 2026-11-30. The V16.1 package worked from indexed excerpts.

- **Links already in this catalogue:** [Excalidraw](docs/repositories/excalidraw.md), [tldraw](docs/repositories/tldraw.md), [Penpot](docs/repositories/penpot.md), [Remotion](docs/repositories/remotion.md), [Remotion Skills](docs/repositories/remotion-skills.md), [HyperFrames](docs/repositories/hyperframes.md) and [Blender Skills](docs/repositories/blender-skills.md). Each gains R. The package said the blender-skills mention could not be identified; the page links EL4CTEO/blender-skills, number 66 here.
- **Named or linked, not counted:** ChromeDevTools/chrome-devtools-mcp (Apache-2.0), bradautomates/claude-video (MIT), emollick/ai-portals (license label NOASSERTION), greensock/gsap-skills, and motion2code, which has no URL on the page (lovisdotio/motion2code matches its description but is unconfirmed).
- **Author-reported, not reproduced:** the cost and score per effort level, forty loops made, about 100 of 160 seconds found frozen across five review sessions, and the effect of a "finishing work" block.
- **Ours:** the shot contract, the evidence list and [kit/filmgate](kit/filmgate/README.md). The article's numbers are starting points; see [directing](docs/directing/README.md).

## Source S: added directly (1)

Supplied by the user on 2026-11-30 with the request to analyse, download, include and integrate it.

| # | Reference | Original URL | Verification |
| --- | --- | --- | --- |
| 901 | [GLSL Studies](docs/repositories/glsl-studies.md) | https://github.com/gokayfem/glsl-studies | verified |

Read and downloaded at commit 3afb59acf27c (2026-11-30). 366 text files (4.3 MB: every shader, the documentation, the license and the credits) are in [library/glsl-studies](library/glsl-studies/README.md), each checked against its git blob and recorded with its SHA-256. The preview and review images (about 62 MB) are not included. The README counts 327 studies, the numbered files agree, and the GitHub description still says 307. Numbers from 901 keep directly added references apart from the numbers the manual assigns.

## Source I: optional software-analysis module (18, opt-in)

The V12+ edition branches from V12 and adds one module: 18 GitHub references for software analysis and interoperability, and two methods (REA guided investigations and a clean-room-style spec and oracle loop), from a user-supplied transcript of https://x.com/cabbitar/status/2125997373507944531. The package changed none of the V12 files. The V12+ package numbered these entries 125 to 142; V14+ to V16.3+ use 132 to 149, and so does this catalogue ([id-migration.json](registry/id-migration.json)).

**Kept apart on purpose.** The references are opt-in: they sit in [registry/optional/software-analysis.json](registry/optional/software-analysis.json) with guides under [docs/optional/software-analysis/](docs/optional/software-analysis/REPOSITORIES.md), the validator forbids any core entry from linking to them, and [TOOL_SELECTION.md](TOOL_SELECTION.md) never offers them. Each guide records the default-branch commit and license inspected on 2026-11-29; none was installed or run.

**What is attributed, and what is not.**

- Attributed: the list of 18 repositories and the two method names.
- Not repeated: the post's claims of universal binary or app reconstruction and automatic rebuilding. Decompilation is a lossy interpretation, not recovery of the original source.
- Ours: the [module guide](docs/optional/software-analysis/README.md) and its authorization questions, the scope and evidence contracts, workflows [38](docs/workflows/spec-oracle-conformance.md) and [39](docs/workflows/owned-build-diagnostics.md), and [kit/oraclegate](kit/oraclegate/README.md), which replaces the package's single synthetic unit test with a reusable conformance gate.
- The two curated lists (Awesome AI Reverse Engineering and Awesome Reverse Engineering) are discovery catalogues; nothing they list is counted or vetted.

## Supplementary candidates (9, not from any post)

Identified during related research. Kept as a separate collection: they are evaluated on their merits and never presented as part of the posts.

| Reference | Original URL | Verification |
| --- | --- | --- |
| [Graphify](docs/repositories/graphify.md) | https://github.com/Graphify-Labs/graphify | verified |
| [Spec Kit](docs/repositories/spec-kit.md) | https://github.com/github/spec-kit | verified |
| [Claude Mem](docs/repositories/claude-mem.md) | https://github.com/thedotmack/claude-mem | verified |
| [Awesome DESIGN.md](docs/repositories/awesome-design-md.md) | https://github.com/VoltAgent/awesome-design-md | verified |
| [Designlang (design-extract)](docs/repositories/designlang.md) | https://github.com/Manavarya09/designlang | redirected |
| [Dream Loop](docs/repositories/dream-loop.md) | https://github.com/achimala/dream-loop | verified |
| [Blender Skills](docs/repositories/blender-skills.md) | https://github.com/EL4CTEO/blender-skills | verified |
| [React Bits](docs/repositories/react-bits.md) | https://github.com/DavidHDev/react-bits | verified |
| [Awesome Claude Skills](docs/repositories/awesome-claude-skills.md) | https://github.com/ComposioHQ/awesome-claude-skills | verified |

## Verification method

On 2026-11-26 for the first 53 references, 2026-11-27 for the 22 from sources E and F, 2026-11-28 and 29 for the 7 from G and H, and 2026-11-30 for the 51 from J to P the 14 from Q and the 1 from S:

1. Resolved the original URL through the GitHub API, recording the canonical owner and repository and the default branch.
2. Recorded the head commit of the default branch as the inspected commit. Every documentation link in a guide is pinned to that commit, except a source read at a named release tag (Godot's 4.4-stable changelog), which the validator allows explicitly.
3. Read the README, license and the manifests, requirements or setup files needed for runtime and hardware facts, at that commit. Hugging Face API metadata was used for model sizes, gating and model licenses.
4. Recorded archive state and last push as maintenance signals.
5. Ran a smoke test where it needed no gated or multi-gigabyte download. See [smoke tests](docs/examples/smoke-tests.md).

`python scripts/check-repositories.py` repeats steps 1 and 4 and reports drift.

## Corrections

| Original URL | Finding | Recorded as | Evidence |
| --- | --- | --- | --- |
| https://github.com/Manavarya09/designlang | 404 on 2026-11-26. The owner account exists. | https://github.com/Manavarya09/design-extract (status `redirected`) | The npm package `designlang` 13.4.1 lists `git+https://github.com/Manavarya09/design-extract.git` as its repository. No other project was substituted. |
| https://github.com/ahujasid/mcp-for-blender | Resolves. Catalogue v1 noted the Python package is now published as `mcp-for-blender`. | Unchanged | Pinned README |
| https://github.com/21st-dev/magic-mcp | Resolves. Upstream points new setups to the 21st MCP. | Unchanged | Pinned README |
| https://github.com/NiazMorshed2007/reanimate | The V7 draft says its GitHub page could not be fetched and confirms the path from the project site. | Unchanged, `verified` | The GitHub API resolves it; the pinned commit has `skills/reanimate/SKILL.md` and an MIT license. |
| Godot's Jolt claims in the V7 draft | 4.4 introduced Jolt; 4.6 makes it the default. | Confirmed, with a nuance | 4.4-stable CHANGELOG adds Jolt; the pinned ProjectSettings.xml says new projects from 4.6 use Jolt, but the setting's DEFAULT still maps to GodotPhysics3D for older projects or ones made outside the editor. The pinned commit is 4.8 rc. |

All other URLs resolved to themselves. 146 references are `verified`, 1 is `redirected` and 1 (Unreal Engine) is gated by Epic's account linkage and EULA, so no commit is pinned. Corrections to the V8 to V16.1 manual have [their own page](docs/manual-corrections.md). Where the [V7 draft](AI_CREATIVE_STACK_V7_DRAFT.md) and the registry differ, the registry is correct.

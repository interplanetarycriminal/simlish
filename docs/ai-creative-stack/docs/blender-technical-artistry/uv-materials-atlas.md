# UV, materials and atlas

Three decisions decide whether a character's surface survives the engine: how it is unwrapped, what is kept as editable source, and whether materials are merged. This page gives the order, the contract for each step and the cases where an add-on should not be used. The base rules (color spaces, seams, texel density) live in [UVs and materials](../3d-pipeline/uv-and-materials.md); this page adds what the new references change.

![Final topology and a high-res reference are unwrapped, layered, and baked to channel maps. A test decides between an atlas and separate materials, and either way the asset is imported and compared in the engine, then measured for sections, draws and memory](../diagrams/material-delivery.svg)

[Editable diagram](../diagrams/material-delivery.mmd)

## Order, and why it is fixed

Topology is frozen first, then UVs, then layers, then bakes, then any atlas. A change upstream sends you back: new topology invalidates UVs, new UVs invalidate every painted or baked map, and an atlas that was made before the final bake holds stale pixels. Ucupaint's Transfer Layer UV re-bakes layers into another UV map and says it takes quite some time, and a transfer resamples the image. Treat it as a rescue, not a plan.

## Choose the UV method

| Situation | Pick | Notes |
| --- | --- | --- |
| Test asset or simple prop | Native Smart UV Project | The catalogue's Blender fixture used it. Tested there on a small mesh |
| Hero character where seams matter | Native seams and Unwrap | You place seams where armor, hair and cloth meet |
| Dense, many-part or hard-surface-plus-organic mesh | [UVgami](../repositories/uvgami.md), Auto mode | Picks hard surface or organic per part. Plan mode edits a part's mode and its segmentation regions |
| Commercial work | UVgami with OptCuts, xatlas or PartUV's geometric or tree segmentation | PartUV's AI segmentation is non-commercial only (README). Read each engine's terms |
| Offline machine | Native tools, or install the engines first | The add-on zip holds no engine; engines are downloaded from the vendor's site |

Facts that change how you run UVgami, all from the pinned README, manifest and source: it needs Blender 4.3 or later; OptCuts and xatlas run on the CPU; PartUV's AI segmentation needs an NVIDIA GPU, builds a Python environment with CUDA PyTorch 2.3.0 and downloads a checkpoint; pack after unwrap defaults on and the timeout is 60 minutes. The engine license text at the vendor's site was not read here.

After any unwrap, check seam placement, stretch, overlap policy, island padding and texel density. [validate_asset.py](../../scripts/blender/validate_asset.py) reports the share of UVs outside 0 to 1. A mirrored overlap is fine only if the bake accounts for it.

## Layers are source, bakes are delivery

[Ucupaint](../repositories/ucupaint.md) keeps layers, masks and modifiers as material nodes. That is the editable source and it stays in the `.blend`. No engine reads it. What you deliver is a set of baked images, so the bake is the contract.

| Channel | Color space in Blender | Rule |
| --- | --- | --- |
| Base color | sRGB | No baked lighting |
| Roughness, metallic, ambient occlusion | Non-Color | Often packed into one ORM image |
| Normal | Non-Color | Tangent space, +Y up as in Blender and glTF. Confirm the engine's convention before import |
| Emission | sRGB | Only where the design needs it |
| Opacity | Non-Color | Carried in the base color alpha, with the material's blend or clip mode set by hand |

Ucupaint's Bake Targets define which images a bake writes. After the bake, read each resulting image's color space instead of trusting the tool's default. Record resolution per channel in the manifest.

Keep a cloak's transparency separate. A cloth with its own blend mode or opacity should stay its own material unless you have tested the merged result in the engine.

## Decide the atlas

An atlas reduces material slots. It does not by itself reduce draw calls, because shadow and depth passes, transparency and engine batching decide that. Decide with a test, not a rule.

| Atlas | Keep separate |
| --- | --- |
| Many small opaque materials on the same shader model | Transparent or alpha-blended regions |
| Flat color blocks and small decals | Tiling materials that repeat outside 0 to 1 |
| Parts that share one draw anyway | Materials with different shader behavior (emissive, subsurface, special blend) |

[Material Combiner](../repositories/material-combiner.md) is one way to make the atlas, and it has three traps. Its README says multi-map atlases are not implemented in newer versions, but the pinned code has an "Atlas PBR Maps" option, on by default, that builds separate metallic, roughness, specular, normal and emission atlases; test each channel against the source. It finds shader nodes by English name and supports Principled, Diffuse, Specular, Emission, MToon and XPS. It installs Pillow with pip at run time, and its source states both GPL-3.0 (the LICENSE file) and MIT (a docstring). No alpha or opacity mapping was found in the file that reads materials, which is another reason to keep the cloak apart.

[kit/atlaspack](../../kit/atlaspack/README.md) packs images with UV remapping and bleed checks and is the tool to compare against. Padding has to cover the mip levels you ship: test the engine's mip chain, because a seam that is clean at full size can bleed at distance.

## One mesh is not one draw call

Blender cannot tell you the draw count. Record these in the target engine, on the target device:

| Measure | Source | Why |
| --- | --- | --- |
| Material sections per mesh | Engine import | Each section is a separate draw in most engines |
| Draw calls | Engine profiler, same camera and pose | Shadow, depth and transparency passes add to the visible count |
| Texture memory | Engine, after compression | A 4096 map costs far more than the file on disk suggests |
| Visual difference | Same frame in Blender and the engine, same light | Normal orientation and compression show up here |

Mark any figure you did not measure as null in the manifest. Do not carry a number from another asset.

## What is documented and what is proposed

Documented, from the pinned upstream files: the UVgami engine list, platforms and commercial limit; Ucupaint's bake and update-check behavior; Material Combiner's supported shaders, Pillow install and README-versus-code gap. Proposed, not run: the handoff order above and every measurement step. [Workflow 25](../workflows/game-ready-character.md) uses this order and the [quality gates](../../QUALITY_GATES.md) for UVs and materials.

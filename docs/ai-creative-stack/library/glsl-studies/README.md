# GLSL Studies, by Gökay Aydoğan

327 procedural shader studies: materials, animals, textiles, terrain, liquids, ice, minerals, optics, volumes, glass and liquid interfaces, skin, ceramics and more. All of it is the author's work, from [github.com/gokayfem/glsl-studies](https://github.com/gokayfem/glsl-studies). Nothing in `upstream/` is ours and nothing in it has been changed.

| | |
| --- | --- |
| Commit | `3afb59acf27c9c2020132717da00c1a14a2a527f`, 2026-11-30 |
| License | MIT, Copyright (c) 2026 Gökay Aydoğan ([LICENSE](upstream/LICENSE)) |
| Third-party notices | [THIRD_PARTY_NOTICES.md](upstream/THIRD_PARTY_NOTICES.md), and per file in [credit.md](upstream/credit.md) |
| Included | Every `.glsl` and `.md` file and the license, 352 shader files, checked against their git blobs. [PIN.json](PIN.json) has the size and SHA-256 of each |
| Left out | `previews/` and review images (about 62 MB) and repository configuration. Look at them [upstream](https://github.com/gokayfem/glsl-studies/tree/main/previews) |

## What is in it

| Kind | Count | Where | How it runs |
| --- | ---: | --- | --- |
| Complete fragment shaders | 230 | animal, ceramics, construction, deformation, fibres, fur, ice, leaves, liquids, mechanical, minerals, optics, plants, print, skin, terrain, textiles, wear | Draw one full-screen triangle, set `uResolution`. Some take more controls |
| Scenes | 50 | volumes (40), interfaces (10) | Assembled from common functions, the scene and a renderer. Interfaces also draw a caustic map first |
| Function modules | 47 | sculpt (28), materials (19) | Functions without `main()`. Sculpt 21 to 28 have a renderer upstream; the other 39 need a host |

Also here: [wind.glsl](upstream/common/WIND.md), a wind library for meshes and distance fields.

## Use one

```sh
node kit/shaderkit/shaderkit.mjs assemble minerals/04 --out pyrite.frag     # one file, with license header and notices
node kit/shaderkit/shaderkit.mjs render liquids/01 --t 2 --size 960x720 --out crown.png
```

[kit/shaderkit/out/index.json](../../kit/shaderkit/out/index.json) lists every study with its controls, sane defaults, the files it is made of and the notices it needs. [The contact sheet](../../kit/shaderkit/out/sheet.jpg) shows 44 of them.

## Use one legally and well

- Ship the MIT license text and the copyright line with any copy, also inside a bundle or a minified build. The assembled header names them; the full texts are in `upstream/`.
- Ship the notices that the index names for that study. Public domain and CC0 entries ask for nothing, and naming them costs nothing.
- Say where it came from. The credit entry of each study also lists the papers and photographs behind it.
- These are studies, not game assets: most are raymarchers made for one framed picture. Read the cost before you put one on a page, bake a plate when the picture does not need to move, and draw at a lower resolution when it does.
- Set the controls. Fibres are dark with `uLightMask` 0 and need a camera. Fur draws on black unless `uBgColor` is negative. Terrain chooses its own camera when `uEye` and `uTarget` are both zero. The index has working defaults.
- Studies take time as a plain uniform, so a host can follow the [time contract](../../docs/contracts/time-contract.md). 313 repeat byte for byte on software WebGL; minerals 10, optics 01, optics 06, skin 02 and skin 03 do not. In minerals 10 the cause is a derivative taken inside a branch, where the language leaves it undefined; for the other four that is inferred.

## What we found when we read the code

Reported as facts for anyone who copies a file. They are patterns in code, not legal advice, and none of them is a complaint about generous work.

- Skin and ceramics (20 studies, the newest) have no entry in `credit.md`, no credit line in the file and no mention in `THIRD_PARTY_NOTICES.md`. All 20 contain the Hoskins hash and the Narkowicz curve, 13 the quadratic blend, 5 the Voronoi edge search, 12 the box distance. The index attaches those notices anyway.
- Elsewhere: the box distance in animal 10 and in the interfaces common layer, the Voronoi edge search in fur 03 and the quadratic blend in plants 05 are in the code and not in that file's credits. Upstream credits the box distance as a method in 56 other files; the index attaches the notice there too, to be on the safe side.
- The ten files credited to `fmix32` use its shifts with other multipliers (2246822519 and 3266489917, where MurmurHash3 has 2246822507 and 3266489909). The same construction is in fern frond, grass blade, hemp rope and birch peat upland, which do not credit it.
- The README counts 327 studies, which is right. The repository's one-line description says 307.

# shaderkit

Finds, assembles, draws and checks the 327 shader studies in [library/glsl-studies](../../library/glsl-studies/README.md).

**The studies are the work of Gökay Aydoğan** ([gokayfem/glsl-studies](https://github.com/gokayfem/glsl-studies), MIT), included byte for byte at a pinned commit. This folder is our harness around them: the index, the assembler, the WebGL host, the checks and the tests are original code. It replaces nothing upstream, and upstream ships no harness, so it also stands in for none.

![Forty-four of the studies, drawn by this tool](out/sheet.jpg)

## Usage

```sh
node shaderkit.mjs index                                   # out/index.json: all 327, with controls, recipes and notices
node shaderkit.mjs assemble interfaces/08 --out dish.frag  # one self-contained GLSL ES 3.00 shader
node shaderkit.mjs render ceramics/03 --open 1 --size 960x720 --out kintsugi.png
node shaderkit.mjs render leaves/01 --t 2.4 --set uWindStrength=1
node shaderkit.mjs sheet                                   # out/sheet.jpg; or: sheet minerals
node shaderkit.mjs check minerals                          # or an id, or all
node shaderkit.mjs check liquids --deep --previews <clone>/previews    # with the five slower checks
node shaderkit.mjs notices                                 # where upstream's lists and the code disagree
node shaderkit.mjs selftest                                # upstream's own numerical checks on this backend
```

Exit 0 pass, 1 a check failed, 2 something is unknown or did not run, 3 bad input. Needs Node 22 or newer and Chrome. The preview check also needs FFmpeg and a clone of upstream, because the previews are not vendored. No GPU, no network, no packages.

An id is `collection/NN_name`, and `collection/NN` is enough.

## What you get

**The index** ([out/index.json](out/index.json), 237 kB, one study per line) has for every study: title, kind, the files it is made of, every uniform with its type and upstream's comment, defaults that draw a picture, the credit anchor, the notices that must travel with the file, which of those the code shows and which upstream lists.

**Assembly** writes one shader with a header that names the author, the commit, the license and the notices. Volumes and interfaces are put together from upstream's common functions, scene and renderer. Interfaces also get the caustic pass: 384 x 384 light packets into a 256 x 256 RGBA16F map. Sculpt 21 to 28 use the renderer upstream ships for them. The other 39 sculpt and material studies are functions without an entry point: without a host in lib/hosts.mjs they are reported as "compiles, not hosted". The recorded run was made without hosts, so it claims nothing about their picture.

**For other tools** [lib/assemble.mjs](lib/assemble.mjs) exports `loadIndex()` and `assemble(id, opts)`, with the source, the passes, the uniforms, the defaults and the notices. [host/host.js](host/host.js) draws what it returns.

## The checks

| Check | Question | How it decides |
| --- | --- | --- |
| `hash` | Is this the pinned file? | SHA-256 of every file in the recipe against `PIN.json` |
| `assembles` | Does it go together? | Every file is there |
| `notices` | Does the output name what it must? | Upstream's list, upstream's per-file credits and code patterns, all three. A missing one fails even when the index forgets it |
| `compiles` | ANGLE and SwiftShader | Compile and link, with the log |
| `draws` | Is there a picture? | Not black, not one flat color, at 192 x 108 |
| `finite` | NaN or infinity? | A second draw into RGBA32F, where nothing is clamped |
| `repeats` | Same bytes twice? | Two draws, then a fresh page. On a difference it counts the pixels and tries again with the derivatives replaced by constants, which tells an undefined derivative from anything else |
| `seek` | Does time work in any order? | 0.8 s, 3.1 s, 7.45 s, then 0.8 s again, byte for byte |
| `moves` | Does `uTime` do anything? | Declared and unused is N/A and reported. Read without visible change is UNKNOWN. Wind studies are tried at full strength |
| `loop` | Does it repeat, and when? | 97 small frames, then a search between the samples, so 2 pi / 1.7 s is found. A period must hold at three unrelated times |
| `aspect` | Does another shape break it? | Our picture in upstream's shape is matched with 16:9 or 4:3, 1:1 and 9:16. Stretching fails. Cutting the subject at 1:1 or 9:16 is reported, not failed, since upstream promises no such shape |
| `preview` | Is it the picture upstream shows? | Blurred structure and color against upstream's JPEG at the same size and the default controls. The bar is measured: 99% of the wrong previews of the same collection stay under it. Under the bar is UNKNOWN, since a hidden camera is no defect |

The last five run with `--deep`. Time is recorded and never judged. Every study has a time limit. A shader that hangs is ended by ending the browser we started, by its process id, and the others go on.

Frames are small, so a check says what it saw at that size and nothing about fine detail. Software WebGL is one backend: a difference there is a fact about that backend first.

## Findings

Full run over all 327 on 2026-11-30, Chrome 158, ANGLE on SwiftShader, 192 x 108, 7 Chrome processes, 6.7 minutes on a busy PC, then seven studies again alone with a longer limit. Per study: [out/check-all.json](out/check-all.json).

| Check | PASS | FAIL | UNKNOWN or not run | N/A |
| --- | ---: | ---: | ---: | ---: |
| `hash`, `assembles`, `notices`, `compiles` | 327 each | 0 | 0 | 0 |
| `draws` | 327 | 0 | 0 | 0 |
| `finite` | 325 | 0 | 2 (too slow) | 0 |
| `repeats` | 313 | 5 | 9 (too slow; 2 of them not run) | 0 |
| `seek`, `moves`, `loop`, `aspect`, `preview` | 0 | 0 | 327 not run | 0 |

The last five checks are built and tested on planted defects, and were tried on ten real studies only. All ten matched their own preview best, and the periods found agree with the sources: 5 s for ginkgo (documented), 2 pi / 5 for pulsating dust cavity, 1 / 0.112 for impact splash crown, 2 pi / 0.91 for oriented inclusions. The full sweep over 327 was not run, so no claim is made for the others.

The 5 FAILs stay, so `check all` exits 1.

- **Everything compiles.** All 327 compile and link on ANGLE and SwiftShader with no change. No NaN or infinite pixel was found in the 325 that were drawn into a float target.
- **Five studies do not repeat byte for byte:** minerals 10, optics 01, optics 06, skin 02 and skin 03. Between two draws, 2 to 84 of 20,736 pixels differ, by up to 98 of 255 in optics 01 and by 1 or 2 in the skin studies. Each takes `fwidth` inside a branch that not every pixel of a quad enters (for example `cover(oxide)` inside `if(top<.006)` in minerals 10), where GLSL ES 3.00 leaves derivatives undefined. With the derivative functions replaced by constants, all five repeat exactly, so the host is not the cause. The picture is fine to look at. A pixel-exact film of these five needs the derivative moved out of the branch.
- **Notices:** 37 studies hold code of a kind upstream lists elsewhere and not for them, 20 of them the whole of skin and ceramics. See [the library's README](../../library/glsl-studies/README.md#what-we-found-when-we-read-the-code). 81 studies need no third-party notice at all.
- **Controls that do nothing:** `uTime` is declared and unused in nine fibres (documented), seven leaves, fur 07, skin 03 and nine interfaces (only ripple dish moves). `uDebug` and `uReference` reach only some of volumes 21 to 40, as documented.
- **Fur 05 needs a camera.** The other fur studies fall back to one when `uCamPos` is zero; lion mane draws black. The index gives it the camera that fur 01 and 02 fall back to.
- **Upstream's own numerical checks:** 11 of 12 hold strictly on SwiftShader, 2,048 pixels each, and the negative control is caught. The geometry check's 2e-6 bar, met on Metal, is missed in 1,970 and 3,918 of 4,096 pixels; at 3e-4 all pass. That is the precision of software `sin`, `cos` and `atan`, so it is UNKNOWN here and no fault upstream.
- **Cost:** the slowest at 192 x 108 are birch peat upland (73 s), redwood ravine (47 s), autumn drumlins and tepui cloud forest (30 s each) on a busy CPU. The median is about 1 s, first-draw shader compile included.
- **A bug of ours, found by the checks:** the first full run drew all ten interfaces black. Our own render target was still bound to the texture unit that the unset `uReceiver` sampler reads, so WebGL refused the draw. Nothing stays bound now.

## Test

```sh
node test.mjs
```

The test builds its own studies, hosts and previews. Each planted defect names the check that must catch it before anything runs.

| Group | Cases |
| --- | --- |
| Clean studies that must pass | A disc, a timed disc, a disc with a named hash |
| Planted in a study | Syntax error, black, flat, NaN in a corner, one altered byte, a shader that never ends (UNKNOWN, and the others still finish) |
| Planted in the host | Unseeded randomness and a wall clock (caught by `repeats`), a clock that only runs forward (caught by `seek` alone) |
| Notices | A hash found in code, a removed notice, an index that forgot it |
| Time | A period of 3 s, one of 2 pi / 1.7 s that falls between samples, two rates with an irrational ratio, unused time, time that changes nothing |
| Framing and previews | Stretched, short-side and height framing; previews drawn by a second implementation in JavaScript, one of them swapped |
| The library | Counts from the folder listing, 230 with `main()` and 97 without, 20 studies without credits, every recipe against the pin, every header, four studies read by eye, upstream's 12 numerical checks, the recorded run against its own counts |

Result on 2026-11-30: **41 of 41 checks pass**, about 4 minutes on a busy PC ([out/result.json](out/result.json)).

## Limits

- One backend (ANGLE on SwiftShader). Metal, D3D, mobile and other browsers are not covered, and speed here says nothing about a GPU.
- A notice found by pattern is a reason to keep the notice, not a legal opinion. A helper with renamed constants can escape a pattern.
- `aspect` judges what edges show. A subject without edges, or a scene without a subject, is answered as "fills the frame" or left unknown.
- `loop` looks at 64 x 36 pixels and periods under 15 s.
- No ports to Godot, Unreal or Blender nodes.

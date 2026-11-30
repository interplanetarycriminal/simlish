# mg-styles-15

Use to study a motion-design style's grammar through a finished 10-second film, its prompt and its source, then write an original film in that style.

> #128 · Illustration, paper and delivery · Source N (draw to post, V13) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/Vincentwei1021/mg-styles-15)
- Verified 2026-11-30 against default branch `main` at [`51703de5019b`](https://github.com/Vincentwei1021/mg-styles-15/commit/51703de5019bd945e8b1ffe1417f425615f9c144).
- GitHub reports archive state **false** and a repository push at `2026-11-29T06:01:54Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the draw-to-post collection (V13): 15 listed, 7 new, eight already present. The post URL and author were not supplied.

- [README.md](https://github.com/Vincentwei1021/mg-styles-15/blob/51703de5019bd945e8b1ffe1417f425615f9c144/README.md)
- [LICENSE](https://github.com/Vincentwei1021/mg-styles-15/blob/51703de5019bd945e8b1ffe1417f425615f9c144/LICENSE)
- [render.mjs](https://github.com/Vincentwei1021/mg-styles-15/blob/51703de5019bd945e8b1ffe1417f425615f9c144/harness/render.mjs)
- [requirements.txt](https://github.com/Vincentwei1021/mg-styles-15/blob/51703de5019bd945e8b1ffe1417f425615f9c144/requirements.txt)
- [package.json](https://github.com/Vincentwei1021/mg-styles-15/blob/51703de5019bd945e8b1ffe1417f425615f9c144/package.json)

## Runtime, hardware and setup

- **Type** reference collection of 15 motion-design films with prompts, source and a deterministic renderer. Primary language JavaScript and Python.
- **Platforms** Unverified.
- **Runtime** Node 22.12 or later, Google Chrome (set MG_CHROME off macOS), ffmpeg, Python 3.11 or later with the pinned requirements, and Blender only for the 3D film. The font files are not in the repository.
- **Execution** local.
- **Agent paths** Claude Code, Any agent that can write code and run commands. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Each film is a page that defines window.DEMO and window.renderAt(t). render.mjs seeks it frame by frame in headless Chrome (also seeking CSS and WAAPI animations) and muxes audio.wav with ffmpeg. Options include --fps, --w, --h, --duration, --stills, --from, --to, --crf and --mkv for lossless output. To make your own film, paste a prompt from prompts/ into an agent and change only the Creative seed.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm install
pip install -r requirements.txt
python3 demos/01-flat-vector/audio.py
node harness/render.mjs demos/01-flat-vector
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A prompt from prompts/ with your own Creative seed, Fonts you license yourself, CC0 or public-domain images and audio samples |
| Output | MP4 with a synthesized soundtrack, PNG stills, Lossless MKV (ffv1), cues.json timing sheets |
| Primary | Animation, Creative direction |
| Supporting | Video composition, Audio generation, Visual effects |

Skip as a second timeline director: each film is built and timed by its own page and cues.json, so use it as a style reference for the one film method you chose. Consider [lemo-opuscar](lemo-opuscar.md), [motionmaxxing](motionmaxxing.md), [cinetic](cinetic.md). Complementary tools include [ffmpeg](ffmpeg.md), [hyperframes](hyperframes.md), [remotion](remotion.md), [three-js](three-js.md), [blender](blender.md), [rembg](rembg.md).

A standalone harness with its own audio toolkit (lib/audio). Using a film as a style reference for another film method is a proposed handoff: keep one timeline owner and copy the grammar, not the film.

- Skip for long-form or app-specific work: each film is 10 seconds, and the 3D film needs Blender and a separate frame sequence.
- Skip as a drop-in template: the README says the same prompt makes a different film every time and one run usually misses the published finish.

## Craft notes

- The 15 films are line boil, isometric 2.5D, flat vector, line art, 3D render, shape morph, sticker explainer, cyberpunk HUD, collage, aurora and glass, Bauhaus, synthwave and VHS, pixel art, liquid motion and variety captions in 9:16. Keep a prompt's Signature features, the part that makes the style recognizable, and replace the Creative seed.
- Frame-addressable by design: window.renderAt(t) draws any moment. Reproducibility is measured, not byte identity: render.mjs notes about 38 to 51 dB PSNR between NVIDIA Linux and Mac renders, and only 4 of 15 soundtracks matched the published audio within the least significant bit when rerun.
- The jury scores of 7.57 to 8.21 out of 10 come from a second AI the author ran against rubric.md; they are author-reported and not independent evidence of quality.

## Examples

1. **Independent** Open prompts/05-cel-boil.md, change only the Creative seed to an original story, and render a 10-second draft with render.mjs.
2. **Combined** Proposed handoff: write a one-page style card from the line-boil film (grammar, palette, motion rules, sound), then build the original scene in the film method you already chose.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- render.mjs serves the repository from a local static server on 127.0.0.1 and launches Chrome; on Linux it defaults to --no-sandbox unless MG_GPU_ARGS is set.
- A film's audio.py and any agent-written film code run on your machine; use a project copy with no secrets.
- Install pulls many npm and pip packages, including numba and pedalboard; review before installing in a shared environment.
- No telemetry is documented. The showcase page is a public GitHub Pages site; the repository needs no account to run.

**Software license** MIT (LICENSE; Copyright (c) 2026 Vincentwei1021) for code, prompts, docs and films. Third-party material keeps its own license..

**Commercial use** MIT for the original code, prompts, docs and films. The README says the instrument samples, HDRI, paper texture, photos and Natural Earth map data are CC0 or public domain, highlight.min.js is BSD-3-Clause, and glyph outlines from OFL fonts stay under the OFL. Font files are not included; license them yourself. A link back is requested, not required.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| count | "Fifteen styles, one 10-second film each" (README.md) |
| frame_addressable | "window.renderAt = async (t)" draws the frame for time t (harness/render.mjs) |
| runtime | "Node.js 22.12 or later" (README.md Run the source) |
| audio_repeat | "4 of them match the films' audio" within the least significant bit (README.md Good to know) |
| fonts | "The font files are not in the repository" (README.md Good to know) |
| license | "released under the MIT License" for code, prompts, docs and films (README.md License) |

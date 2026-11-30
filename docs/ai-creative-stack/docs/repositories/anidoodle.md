# anidoodle

Use to draw stills, drawing timelapses, loops, stickers and web art from versioned code in one of 32 hand-made styles, so every render is rebuilt from source and a seed.

> #125 · Illustration, paper and delivery · Source N (draw to post, V13) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/alexgreensh/anidoodle)
- Verified 2026-11-30 against default branch `main` at [`4ae27d2c281f`](https://github.com/alexgreensh/anidoodle/commit/4ae27d2c281fcfd01bce87ab13dc5ad4df81a795).
- GitHub reports archive state **false** and a repository push at `2026-11-05T20:35:49Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the draw-to-post collection (V13): 15 listed, 7 new, eight already present. The post URL and author were not supplied.

- [README.md](https://github.com/alexgreensh/anidoodle/blob/4ae27d2c281fcfd01bce87ab13dc5ad4df81a795/README.md)
- [LICENSE](https://github.com/alexgreensh/anidoodle/blob/4ae27d2c281fcfd01bce87ab13dc5ad4df81a795/LICENSE)
- [NOTICE](https://github.com/alexgreensh/anidoodle/blob/4ae27d2c281fcfd01bce87ab13dc5ad4df81a795/NOTICE)
- [formats.md](https://github.com/alexgreensh/anidoodle/blob/4ae27d2c281fcfd01bce87ab13dc5ad4df81a795/skills/anidoodle/references/formats.md)
- [determinism-and-contract.md](https://github.com/alexgreensh/anidoodle/blob/4ae27d2c281fcfd01bce87ab13dc5ad4df81a795/skills/anidoodle/references/determinism-and-contract.md)

## Runtime, hardware and setup

- **Type** agent skill and plugin with a deterministic code-drawing engine. Primary language TypeScript.
- **Platforms** Unverified.
- **Runtime** Node 20 or newer. Stills need a Playwright Chromium; anything that moves also needs ffmpeg. The engine pins esbuild 0.25.12 and three 0.170.0 (vendored); Remotion 4.0.522 is optional. Four backends share one art core: playwright, html-player, remotion and hyperframes. Optional narration needs ffmpeg and whisper.cpp.
- **Execution** local.
- **Agent paths** Claude Code, Codex, Grok Build, Any agent that reads skill folders. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Ask in plain words; the skill runs an intake (what, style, shape, length, sound, characters) and writes a short brief. scaffold.mjs creates a project with a still and or film; width, height, fps and duration come from the film's meta. A still is a one-frame film. Seed and parameters live in the source module, so a family of images is a list of seeds.
- **Credentials and services** None for drawing. The cloud narration providers (gemini, openai, elevenlabs) need their own API keys and send each line of text to that company; the skill says to ask first.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
# Claude Code
/plugin marketplace add alexgreensh/anidoodle
/plugin install anidoodle@alexgreensh-anidoodle
# Codex
codex plugin marketplace add alexgreensh/anidoodle
# any other agent: copy skills/anidoodle/ into its skills folder
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A brief: what, style, shape (1x1, 9x16, 16x9, 4x5 or any width by height), length, sound, characters, A seed and parameters in the source module, Optional reference image to match a style, or a photo to recreate, Optional brand file or product screens for launch films, Optional narration script |
| Output | PNG stills at any scale, MP4 with score, GIF, WebM with alpha (VP9), APNG with alpha, One self-contained offline HTML file that redraws the piece, SRT and VTT captions for launch films, Poster frames, Per-frame md5 hashes |
| Primary | Illustration, Animation |
| Supporting | Video composition, Audio generation, Media processing |

Skip when the look must come from pixels or a generative model: every mark is code, and the README says nothing is generated except optional narration. Consider [line-art-animation](line-art-animation.md), [rough-js](rough-js.md). Complementary tools include [excalidraw](excalidraw.md), [ffmpeg](ffmpeg.md), [remotion](remotion.md), [hyperframes](hyperframes.md).

No native integration with catalogue peers is asserted. anidoodle brings its own timeline, score and gates; Remotion and HyperFrames are documented as render backends, not as places to re-time the film. Any handoff to another editor is proposed.

- Skip the whole engine for one static icon or a single sketch-style diagram; Rough.js or plain SVG is lighter.
- Skip when the delivery must open as layers in a timeline or paint app: the documented outputs are flat PNG, GIF, MP4, WebM, APNG and one HTML file.

## Craft notes

- The 32 styles are 32 ways of making a mark, not palettes, and each ships a film of the same picture being drawn. INDEX.md and the README table both list 32; the references/styles folder holds 30 per-style recipe files and no file for crayon or single-line engraving, while the README text says thirty-one recipes.
- Frame purity is the contract: a frame is a pure function of frame and env with a seeded rng and no ctx.filter. The doctrine's own bar is matching hashes first, then PSNR above 45 dB; one probe frame differed by a few anti-aliased pixels across page counts, and a first cold run once reported 0 of 12 identical and could not be reproduced. Test byte identity on your machine before promising it.
- Loops are periodic by construction: drive motion with whole-number periodic functions of t so frame DURATION equals frame 0, then run verify-export --loop, which judges the last-to-first step against the loop's own mid-loop deltas. Leave the background unpainted for WebM or APNG alpha.

## Examples

1. **Independent** Draw a colored-pencil lighthouse still at 1600x900 from a seed, render it twice with still.mjs and keep the printed reproducible line with the source.
2. **Combined** Proposed handoff: render a six-second transparent APNG loop of an approved mascot from anidoodle, then place it as one layer in the Remotion or HyperFrames timeline that owns the final film.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Runs Node scripts (scaffold, still, render, gate, ship) that launch a Playwright Chromium and ffmpeg; npm install and npx playwright-core install chromium run in the scaffolded project. Read the plugin before enabling it.
- soundfetch.mjs downloads the 373 MB sound pack, verified by hash, only after the user agrees; the skill says never to download unasked.
- Optional cloud narration providers send script text to Google, OpenAI or ElevenLabs and bill the user's key.
- Drawing and rendering run on the local machine and the pinned docs describe no telemetry.
- Cloud narration sends each line of script to the chosen provider. Images you bring in may be embedded by hash in the piece.

**Software license** Apache-2.0 (LICENSE; Copyright 2026 Alex Greenshpun). NOTICE lists third-party material..

**Commercial use** Apache-2.0 for the code. The optional sound pack is separate and not in the repository: instrument recordings from the Versilian Community Sample Library are CC0, and the three room impulse responses from OpenAIR (University of York) are CC BY 4.0, so redistribution must carry that attribution (NOTICE). The Van Gogh reference image is public domain and not covered by the Apache grant. Poppins Bold for 3D type is SIL OFL 1.1. Check any font, audio or image you bring in separately.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| styles | "Illustrations, drawing timelapses, films, explainers and interactive web art in 32 styles." (README.md) |
| runtime | "Node 20 or newer. Stills need only the browser above" (README.md Get started) |
| alpha_formats | "WebM and animated PNG with transparency" (README.md What it packs) |
| determinism_bar | "visually identical, PSNR above 45 dB" (references/determinism-and-contract.md) |
| loop_check | "judges the last-to-first step against the loop's own mid-loop deltas" (references/formats.md) |
| sound_pack_license | "Attribution is required" for the OpenAIR rooms (NOTICE) |
| license | "Licensed under the Apache License 2.0" (README.md) |

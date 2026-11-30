# Every Frame is Code

Use for having a coding agent draw motion graphics, explainers, pixel-art films, 3D scenes or small games as one HTML page where each frame is a pure function of time, then render it frame by frame to MP4.

> #102 · Code-driven cinema · Source L (code-driven cinema, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/kiselas/every-frame-is-code)
- Verified 2026-11-30 against default branch `main` at [`603357f9fc28`](https://github.com/kiselas/every-frame-is-code/commit/603357f9fc280c8dbd8f67e4f43636857e8427be).
- GitHub reports archive state **false** and a repository push at `2026-10-01T12:24:10Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the code-driven cinema post (V10): 8 listed, 7 new; Video Shotcraft was already here. The post URL was not supplied.

- [README.md](https://github.com/kiselas/every-frame-is-code/blob/603357f9fc280c8dbd8f67e4f43636857e8427be/README.md)
- [SKILL.md](https://github.com/kiselas/every-frame-is-code/blob/603357f9fc280c8dbd8f67e4f43636857e8427be/SKILL.md)
- [00-agent-brief.md](https://github.com/kiselas/every-frame-is-code/blob/603357f9fc280c8dbd8f67e4f43636857e8427be/00-agent-brief.md)
- [01-pipeline.md](https://github.com/kiselas/every-frame-is-code/blob/603357f9fc280c8dbd8f67e4f43636857e8427be/01-pipeline.md)
- [README.md](https://github.com/kiselas/every-frame-is-code/blob/603357f9fc280c8dbd8f67e4f43636857e8427be/render/README.md)

## Runtime, hardware and setup

- **Type** skill and runtime kit (packaged as motion-kit). Primary language JavaScript.
- **Platforms** Unverified.
- **Runtime** Node 18+, Google Chrome (CHROME_PATH overrides the location), ffmpeg on PATH, and playwright-core ^1.45 from render/package.json. Libraries such as three.js load from a CDN. contact-sheet.sh needs ffmpeg with drawtext and a font file on builds without fontconfig (it uses Consolas on Windows).
- **Execution** local.
- **Agent paths** Claude Code, Codex, ChatGPT (plan and write code only), Claude.ai and Claude Desktop (plan and write code only). Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Page contract: window.__meta = { W, H, FPS, DURATION }, window.__draw(t), window.__ready = true after fonts load, optional window.__renderAudio. A page opened with ?render must not run its own requestAnimationFrame. render.mjs flags include --from, --to, --draft, --workers, --scale, --fps, --format, --crf, --shot, --voice, --music, --loudnorm and --profile.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | Not stated; parallel browser workers share one GPU |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | Not stated |
| Training versus inference | Not applicable |
| Notes | Default workers are a quarter of the CPU cores, 1 to 6. On a laptop iGPU throughput stops growing at 4 to 6 workers. The 60 s demo at 1080p60 renders in about 3 minutes on a laptop (author-reported). |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/kiselas/every-frame-is-code ~/.claude/skills/motion-kit
# Codex: ~/.agents/skills/motion-kit
# then: cd render && npm install
# ChatGPT and Claude.ai: upload motion-kit.zip from the latest release
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A brief or a SCRIPT.md plan as data, One HTML page exposing the render contract, Optional voice-over and music files, A reference video for analyze.mjs, A music track for beatmap.mjs |
| Output | MP4 (H.264, yuv420p) rendered frame by frame, with page audio, Draft previews at half size and 30 fps, Contact sheets and full-size stills, Reference breakdown report and beat map JSON, A single-file film.inline.html |
| Primary | Video composition, Animation, Visual effects |
| Supporting | Audio generation, Pixel art, Media processing, Narrative |

Skip when the deliverable is an editable React or timeline project: the output is one HTML page and an MP4. Consider [cinecode](cinecode.md), [huashu-motion](huashu-motion.md), [hyperframes](hyperframes.md). Complementary tools include [three-js](three-js.md), [ffmpeg](ffmpeg.md).

Its renderer captures frames over the DevTools protocol in parallel chunks and joins them. kit/framecap does the same job for catalogue-tested pages but looks for window.__scene.seek(t) or setTime(t), while this skill uses window.__draw(t); a one-line shim between them is a proposal, not run here. Use the page as the scene's single clock owner.

- Stateful simulations do not render in parallel: 01-pipeline.md says the render script proceeds sequentially, but render.mjs splits the film into chunks for several browsers, so use --workers 1 or cached snapshots.
- Rendering needs a terminal; in ChatGPT and Claude.ai the skill only plans and writes, and you render locally.

## Craft notes

- A frame is draw(ctx, t) with seeded randomness only (mulberry32); Math.random() is forbidden in drawing code. Trails and motion blur sample past times t - k*dt instead of painting over the last frame, so any frame can be seeked and two renders match.
- Parallel render chunks several browsers out of order, so caches must be keyed by look (glyph, color, blur level), never by time or frame order; getImageData in the frame loop moves the canvas to the CPU and slows every draw.
- Review is part of the loop: a contact sheet at 2 frames per second, single frames at full size with still.mjs, and render.mjs --profile naming the slowest timecodes. The checklist includes that two renders produce identical results.

## Examples

1. **Independent** Make a 20-second film about the history of clocks in an engraving style, 1080p with music, as one HTML page, and render it with render.mjs.
2. **Combined** Proposed handoff: render the page to MP4 here, then place the MP4 as footage in an FFmpeg or Remotion assembly; never let two engines drive the same scene's clock.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- render.mjs launches Chrome through playwright-core against the page you give it; the page's code runs with browser rights.
- npm install pulls playwright-core, and libraries load from a CDN at page load, so a page is only as reproducible as the CDN version it pins.
- No account, key or hosted service is documented; rendering and analysis run locally.

**Software license** MIT (Copyright (c) 2026 Aleksandr).

**Commercial use** MIT allows commercial use of the kit. The films draw everything in code; any CDN library, font or music you add keeps its own terms.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "MIT License", Copyright (c) 2026 Aleksandr (LICENSE) |
| contract | "A frame is a pure function of time, `draw(ctx, t)`" (00-agent-brief.md) |
| random | "`Math.random()` is forbidden in drawing code" (00-agent-brief.md) |
| runtime_requirements | "Requires Node 18+, Google Chrome and ffmpeg" (README.md) |
| workers | "default: auto = a quarter of the CPU cores, 1 to 6" (render/render.mjs header) |

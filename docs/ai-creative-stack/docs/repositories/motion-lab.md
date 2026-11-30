# Motion Lab

Use for building videos in code with three separate pipelines (Remotion for final MP4, Motion Canvas for 2D explainer scenes, Satori with resvg for static images) plus scripts that analyze, transcribe and cut real footage.

> #106 · Code-driven cinema · Source L (code-driven cinema, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/berlinify/motion-lab)
- Verified 2026-11-30 against default branch `main` at [`06daab8f3cd9`](https://github.com/berlinify/motion-lab/commit/06daab8f3cd96c3a590786197f862d7a3ec95bcf).
- GitHub reports archive state **false** and a repository push at `2026-10-25T13:22:17Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the code-driven cinema post (V10): 8 listed, 7 new; Video Shotcraft was already here. The post URL was not supplied.

- [README.md](https://github.com/berlinify/motion-lab/blob/06daab8f3cd96c3a590786197f862d7a3ec95bcf/README.md)
- [CLAUDE.md](https://github.com/berlinify/motion-lab/blob/06daab8f3cd96c3a590786197f862d7a3ec95bcf/CLAUDE.md)
- [package.json](https://github.com/berlinify/motion-lab/blob/06daab8f3cd96c3a590786197f862d7a3ec95bcf/package.json)
- [skills-lock.json](https://github.com/berlinify/motion-lab/blob/06daab8f3cd96c3a590786197f862d7a3ec95bcf/skills-lock.json)
- [setup.sh](https://github.com/berlinify/motion-lab/blob/06daab8f3cd96c3a590786197f862d7a3ec95bcf/.claude/skills/video-transcribe/scripts/setup.sh)

## Runtime, hardware and setup

- **Type** lab repository with agent skills. Primary language TypeScript.
- **Platforms** macOS, Linux.
- **Runtime** Node.js 20+ (developed on 24); a full ffmpeg and ffprobe on PATH (scdet, silencedetect, ebur128, drawtext); git, cmake and a C or C++ compiler for whisper.cpp; network access at render time for ThreeScene's HDRI. Remotion and every @remotion package pinned to 4.0.537, React ~19.2, Vite 5, TypeScript 5.
- **Execution** local.
- **Agent paths** Claude Code. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Compositions register in src/remotion/Root.tsx. Commands: npm run render -- <CompositionId> out/x.mp4, npm run still, npm run mc for Motion Canvas, npm run thumbnail for Satori. Pass props with --props. WebM with alpha: --codec=vp9 --image-format=png --pixel-format=yuva420p.
- **Credentials and services** None; transcription needs no API key.

| Hardware | Documented value |
| --- | --- |
| GPU | The ANGLE GL renderer is set for headless WebGL; whisper.cpp uses CPU on Linux and Metal on Apple Silicon |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Whisper models are 0.5 to 1 GB each, cached under ~/.cache/whisper.cpp |
| CPU fallback | Transcription runs on CPU on Linux |
| Training versus inference | Not applicable |
| Notes | The default model processes audio at about 2.7x real time on 8 CPU cores (README, author-reported). Windows is not mentioned. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/berlinify/motion-lab.git
cd motion-lab
npm install
npm run studio
# transcription once: bash .claude/skills/video-transcribe/scripts/setup.sh
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Compositions in code, Videos and photos to analyze, caption or cut, plan.json for exact-length social cuts, Brand logos to trace into SVG paths |
| Output | MP4 and WebM from Remotion, Motion Canvas frames or MP4 in output/, PNG thumbnails and cards from Satori, Word-timed captions JSON, SRT, VTT and Markdown, edl.json and a social cut rendered by Highlights |
| Primary | Video composition, Animation, Video editing |
| Supporting | Media processing, Illustration, 3D rendering |

Skip when you need a license you can rely on: there is no license file in the pinned tree. Consider [video-use](video-use.md). Complementary tools include [remotion](remotion.md), [motion-canvas](motion-canvas.md), [gsap](gsap.md), [three-js](three-js.md), [ffmpeg](ffmpeg.md), [remotion-skills](remotion-skills.md).

Each pipeline renders on its own: Satori PNGs feed either video pipeline, GSAP and three.js run inside Remotion compositions, and the Highlights composition renders an edl.json made by plan.ts. Motion Canvas has its own tsconfig because its JSX runtime differs from React's. Pick one pipeline per scene.

- Skip when you want one engine for a film: three pipelines share one package.json, and React components must not be imported into Motion Canvas scenes.
- There is no test suite; verification is rendering a still at a frame where the change shows.

## Craft notes

- Every Remotion frame must be a pure function of useCurrentFrame(); GSAP uses a paused timeline built in one useLayoutEffect and sought with tl.seek(frame / fps) in a second one declared after it, otherwise remotion still shows blank frames.
- Three.js scenes use ThreeCanvas from @remotion/three with the ANGLE renderer and interpolate(frame) instead of useFrame; an Environment preset downloads an HDRI at render time, so offline renders fail.
- Scene lengths minus transition overlaps must equal durationInFrames, and a continuous Backdrop sits outside the TransitionSeries so the background never cuts.

## Examples

1. **Independent** Render the PaymentsPromo composition, then change the IntroScene copy and check a still at the transition frame.
2. **Combined** Proposed handoff: keep Remotion as the one composition owner, bring Satori title cards in as PNGs, and render Motion Canvas explainer scenes separately as footage.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- setup.sh clones whisper.cpp v1.9.5 from GitHub, builds it with cmake and downloads ggml models from Hugging Face into ~/.cache/whisper.cpp.
- package.json sets allowScripts for esbuild and the ffmpeg installer packages; ThreeScene downloads an HDRI from a CDN at render time.
- The README says transcription runs locally and nothing is uploaded; no API key is needed. Footage you analyze becomes frames and transcripts in your own folders.

**Software license** No license file in the pinned tree; GitHub reports none. Vendored official remotion-dev/skills keep their own terms, which are not in the tree..

**Commercial use** Without a license grant the repository's own code and prompts have no stated reuse rights, so treat it as a reference and ask the author before copying it into a product. Remotion's license, the whisper.cpp and ggml model terms, and any logo or brand you trace are separate. The example brand is the fictional Acme Pay.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | No license file in the pinned tree (TREE.txt lists none) |
| pure_function | "Every frame must be a pure function of `useCurrentFrame()`" (README.md) |
| no_tests | "There is no test suite." (README.md Commands) |
| transcription | "nothing is uploaded and no API key is needed" (README.md) |
| pins | "exact, all the same version (`4.0.537`)" (README.md Version pins) |

# Marketing Videos

Use for having Claude Code build launch films as editable Remotion compositions with a measured motion grammar, an optional real 3D device stage, an AI-footage pipeline gated by approved stills, and layered sound design.

> #103 · Code-driven cinema · Source L (code-driven cinema, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/sub-level/marketing-videos)
- Verified 2026-11-30 against default branch `main` at [`696073f59607`](https://github.com/sub-level/marketing-videos/commit/696073f596079c137cb8dffa00c4bb56dc508308).
- GitHub reports archive state **false** and a repository push at `2026-10-07T03:39:23Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the code-driven cinema post (V10): 8 listed, 7 new; Video Shotcraft was already here. The post URL was not supplied.

- [README.md](https://github.com/sub-level/marketing-videos/blob/696073f596079c137cb8dffa00c4bb56dc508308/README.md)
- [CLAUDE.md](https://github.com/sub-level/marketing-videos/blob/696073f596079c137cb8dffa00c4bb56dc508308/CLAUDE.md)
- [package.json](https://github.com/sub-level/marketing-videos/blob/696073f596079c137cb8dffa00c4bb56dc508308/package.json)
- [.mcp.json.example](https://github.com/sub-level/marketing-videos/blob/696073f596079c137cb8dffa00c4bb56dc508308/.mcp.json.example)
- [gotchas.md](https://github.com/sub-level/marketing-videos/blob/696073f596079c137cb8dffa00c4bb56dc508308/docs/gotchas.md)

## Runtime, hardware and setup

- **Type** skill pack and Remotion scaffold. Primary language TypeScript.
- **Platforms** Unverified.
- **Runtime** Node 18+, Remotion 4.0.454 with every @remotion package on the same version, React 19, ffmpeg on PATH for render:masters. WebGL compositions need --gl=angle. Optional: the Higgsfield connector for image and video models, and an Epidemic Sound MCP server for music.
- **Execution** local or hosted.
- **Agent paths** Claude Code. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Rebrand by editing COLORS and FONT in src/tokens.ts and the loadFont calls in src/Root.tsx; put assets in public/<film>/ loaded with staticFile(). Copy .mcp.json.example to .mcp.json and keep tokens in the environment (EPIDEMIC_SOUND_TOKEN). Each film gets its own tokens.ts and script.ts.
- **Credentials and services** None to render the two example films. Optional: a Higgsfield account for AI footage and an Epidemic Sound token for music and SFX.

| Hardware | Documented value |
| --- | --- |
| GPU | Not stated |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | Not stated |
| Training versus inference | Not applicable |
| Notes | render:best uses --scale=2 with --concurrency=50%. A 3D device stage renders reliably at --concurrency=2 with --gl=angle. Remotion renders on your own CPU. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/sub-level/marketing-videos.git
cd marketing-videos
npm install
npm run dev
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Product brief with one promise and three beats, Real product UI recordings or screenshots, A reference film to measure frame by frame, Brand tokens, fonts and logo, Optional licensed music and AI-generated footage |
| Output | Editable Remotion compositions (16:9 and 9:16 from one scene tree), Dark, light and mixed editions as context flags, Stills for verification at exact frames, Supersampled masters: 2x render, Lanczos downscale, 4K archival master (render:best) |
| Primary | Video composition, Animation, Shot planning |
| Supporting | Audio generation, Creative direction, Media processing, Visual effects |

Skip when the film is not a marketing or launch film: the invariants (16:9 and 9:16 from one scene tree, no AI clip before an approved still, no em dashes) are tuned to product launches. Consider [video-shotcraft](video-shotcraft.md), [cinetic](cinetic.md), [video-motion-craft](video-motion-craft.md). Complementary tools include [remotion](remotion.md), [ffmpeg](ffmpeg.md), [three-js](three-js.md).

The film is a Remotion project: render with Remotion's CLI and keep it as the single timeline owner. Real product UI is rebuilt in code or played as recordings on a 3D device through @remotion/three. Editions are React context flags (VerticalLayoutContext, ThemeContext), not re-edits.

- Several launch-film skills overlap (cinetic, Video Shotcraft, Video Motion Craft); load one director so their timing rules do not conflict.
- The AI-footage route depends on a hosted provider and a music subscription; the code-only examples are the part that needs neither.

## Craft notes

- Method order: lock the story and a look bible first; if a reference film is the brief, extract its frames and measure cap heights, per-letter arrival frames and holds. Keep one piece of geometry alive across a sequence instead of fresh geometry per card, which reads as slides.
- Invariants that save reruns: TOTAL_FRAMES is computed from the SCENE table, every interpolate is clamped on both sides, no AI video clip is generated before a human approves its still, and deliveries render supersampled at 2x.
- A Remotion still or render with a WebGL canvas is blank without --gl=angle and nothing says why; an upgrade must move every @remotion package to the same exact version.

## Examples

1. **Independent** Make a 30-second launch film for our app with one message and three beats, dark, 16:9 and 9:16, with no AI footage yet.
2. **Combined** Proposed handoff: build the film as a Remotion project here, then use FFmpeg only for platform encodes of the supersampled masters.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- The MCP example sets a bearer token from the environment; an explicit Authorization header disables the OAuth fallback, so an expired token fails with a bare 401.
- npm install pulls Remotion and React, and Remotion downloads a headless Chrome on first render unless a browser is configured.
- Prompts, character references and stills go to the AI footage provider; music searches go to Epidemic Sound. Product UI you record becomes frames in the film, so check it for customer data. Invariant 8: no real person's likeness is generated without verifiable consent.

**Software license** MIT (Copyright (c) 2026 Sub Level). Example compositions and committed assets are brand-neutral placeholders; the showcase films are linked, not vendored..

**Commercial use** The README calls the Remotion side free, which is not a license opinion; Remotion has its own license and company thresholds, so verify before commercial use. AI footage costs provider credits (low hundreds for a 40 s film when the still-approval gate is respected, multiples of that when it is not). Music from a subscription library is licensed to you while you subscribe and must stay out of Git.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "MIT. The example compositions and all committed assets are brand-neutral placeholders." (README.md) |
| no_provider_needed | "Both example films need no AI provider, no MCP server and no credits" (README.md) |
| still_gate | "No AI video clip is generated before a human approves the still" (CLAUDE.md) |
| webgl | "A render or still without `--gl=angle` is blank" (docs/gotchas.md) |
| music | "licensed to YOU while you subscribe" (README.md License) |

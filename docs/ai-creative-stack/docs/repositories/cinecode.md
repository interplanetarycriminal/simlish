# CineCode

Use for having a coding agent make a short film, ad, explainer, music video or long documentary from code, with a question flow, approval gates, designed sound and an MP4 mastered to -14 LUFS.

> #101 · Code-driven cinema · Source L (code-driven cinema, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/sarpstar/cinecode)
- Verified 2026-11-30 against default branch `main` at [`c8a3e7552699`](https://github.com/sarpstar/cinecode/commit/c8a3e7552699360a2b0142c9620882af2069eedb).
- GitHub reports archive state **false** and a repository push at `2026-11-12T21:40:34Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the code-driven cinema post (V10): 8 listed, 7 new; Video Shotcraft was already here. The post URL was not supplied.

- [README.en.md](https://github.com/sarpstar/cinecode/blob/c8a3e7552699360a2b0142c9620882af2069eedb/README.en.md)
- [SKILL.md](https://github.com/sarpstar/cinecode/blob/c8a3e7552699360a2b0142c9620882af2069eedb/SKILL.md)
- [LICENSES.csv](https://github.com/sarpstar/cinecode/blob/c8a3e7552699360a2b0142c9620882af2069eedb/templates/LICENSES.csv)
- [AGENTS.md](https://github.com/sarpstar/cinecode/blob/c8a3e7552699360a2b0142c9620882af2069eedb/AGENTS.md)
- [LICENSE-lemo-opuscar](https://github.com/sarpstar/cinecode/blob/c8a3e7552699360a2b0142c9620882af2069eedb/styles/LICENSE-lemo-opuscar)

## Runtime, hardware and setup

- **Type** skill and toolkit. Primary language Python.
- **Platforms** macOS, Windows, Linux.
- **Runtime** Node.js 22+, Python 3.9+, ffmpeg, and Google Chrome, Chromium or Edge with a usable GPU; the agent checks each one (capture.mjs --probe names the GPU) and offers installs after consent. Claude Code 2.1.295 or newer for the guard hooks. three.js and postprocessing load as pinned versions from a CDN.
- **Execution** local.
- **Agent paths** Claude Code, Cursor, Codex, Antigravity. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** The agent asks the mode (Quick or Film) and the purpose (cinematic film, or ad and product) first, records both in STATE.md, and works in one folder per film. Keys (optional narration and Pixabay) live in ~/.cinecode/keys.env, entered once with keys.py.
- **Credentials and services** None required. Optional: a Gemini API key (free tier) or an ElevenLabs key for narration, and a free Pixabay key for stock photos and video, kept in ~/.cinecode/keys.env and never in a film folder.

| Hardware | Documented value |
| --- | --- |
| GPU | A GPU Chrome can use: any recent Mac, or a PC with a working graphics driver |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Quick mode: a few hundred MB. Film mode: a few GB per film while rendering. A 30 s Quick film used 50 to 100 MB through its drafts. |
| CPU fallback | Headless Chrome without a GPU falls back to the CPU: fine for tests, slow for a whole film |
| Training versus inference | Not applicable |
| Notes | No VRAM or RAM figures are stated. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/sarpstar/cinecode.git ~/.claude/skills/cinecode

or ask Claude Code: Install the cinecode skill from https://github.com/sarpstar/cinecode
Cursor: clone into ~/.cursor/skills/cinecode. Install in one place only.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | One-sentence idea or a complete brief, Your own song (beat grid is measured), A reference video to match in form, not frames, Your own footage or screen recording (word-timed cut, needs Whisper), Brand colors, fonts, logo and call to action for ads, References in refs/ for mood only |
| Output | <title>.mp4 mastered to -14 LUFS, Quick mode: one self-contained film.html, Film mode: three.js scenes under engine/, ROADMAP.md, SCRIPT.md and STATE.md per film, <title>-credits.txt and LICENSES.csv, 9:16, 1:1 and 16:9 variants with safe areas for ads |
| Primary | Video composition, Shot planning, Audio generation |
| Supporting | Animation, Creative direction, Narrative, Media processing, Visual effects |

Skip when you need an editable Remotion or HyperFrames project: the film is one HTML page or three.js scenes drawn by the kit's own tools. Consider [cinetic](cinetic.md), [huashu-motion](huashu-motion.md), [every-frame-is-code](every-frame-is-code.md), [lemo-opuscar](lemo-opuscar.md). Complementary tools include [ffmpeg](ffmpeg.md), [three-js](three-js.md).

Renders with its own capture.mjs in headless Chrome, not kit/framecap, and the result is a finished MP4 plus a page or three.js scenes, not a Remotion or HyperFrames project. Its footage rule (numbered frames, never a video element) matches the time contract. Treat it as the single director for a film; hand its MP4 to FFmpeg for platform encodes.

- Skip when another film director skill already owns the film: under Claude Code it registers three hooks that run on every prompt, stop and tool call.
- Whole-film production on Windows is not yet tried upstream, and the guard hooks need Claude Code 2.1.295 or newer; elsewhere the checks run but the guard does not.

## Craft notes

- Two modes, chosen by size: Quick keeps the whole film in one film.html with scenes as functions of time and Web Audio sound rendered offline (up to about 3 minutes); Film mode adds roadmap, script, style frame and animatic with approvals. A Quick film can move to Film mode and keeps its beats.
- Real footage enters as numbered frames drawn at floor((t - shot start) x fps) + 1, never through a video element, so every re-render stays exact; a clip needs tags that name the subject, no legible brands and no AI generation.
- The first 2 seconds must move from frame 1 (measured), music is always the user's choice made by ear from candidates, and a complete brief skips the questions and goes straight to a draft.

## Examples

1. **Independent** Make a 45-second vertical explainer on why the sky is blue, in Quick mode with a narrator and a recorded open-license score.
2. **Combined** Proposed handoff: let CineCode produce and approve the film, then use FFmpeg for platform encodes; do not feed its pages to a second compositor.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Under Claude Code the skill registers UserPromptSubmit, Stop and PreToolUse hooks (matcher *) that run node -e and load scripts/hook.cjs and guard.py from the skill folder; they restrict the agent, but they are code that runs on every prompt and tool call.
- The agent installs missing tools (winget, brew, apt) after your OK; three.js and postprocessing load from a CDN at render time.
- asset_search.py contacts Wikimedia Commons, the Internet Archive, Pixabay, NASA, several museum APIs, Poly Haven, Openverse and FilmGrab; tts.py calls Gemini or ElevenLabs when you choose a narrator.
- Search queries go to those public archives; narration text goes to Gemini or ElevenLabs only if you pick them.
- A taste log of your picks and cached downloads persist in ~/.cinecode/ across films; keys are kept out of film folders. The README does not say where Whisper runs for footage edits.

**Software license** MIT (Copyright (c) 2026 Sarp Yildiz). 51 of the 58 style recipes in styles/ come from lemo-opuscar and ship with their own MIT license file (Copyright (c) 2026 LemoLab); 7 are the kit's own..

**Commercial use** The README says films may be used commercially as far as the kit is concerned: fonts are open licenses (OFL, Apache, MIT, Ubuntu, CC0) plus four Fontshare faces you download yourself; outside material is limited to CC0, public domain and CC BY or CC BY-SA, logged per file in LICENSES.csv with a credits file for the video description. Copyrighted references are mood only. Free Turkish voices are optional: Ahenk weights are CC BY 4.0 and need credit. The vendored style recipes carry the MIT license Lemo Opuscar used before its 2.0.0 release (2026-11-12); that project says earlier versions keep the license they were published under. Newer recipes are CC BY-NC 4.0, so do not refresh the vendored set without checking.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "MIT License", Copyright (c) 2026 Sarp Yıldız (LICENSE) |
| runtime_requirements | "Node.js 22+, Python 3.9+, ffmpeg and Google Chrome" (README.en.md Requirements) |
| windows | "a whole film made on Windows is not tried yet" (README.en.md Requirements) |
| hooks | "the guard hooks ... run only in Claude Code" (README.en.md) |
| styles | "58 style recipes (51 from lemo-opuscar, MIT; 7 the kit's own)" (README.en.md) |
| first_two_seconds | "the first 2 seconds move from frame 1 (measured)" (README.en.md) |

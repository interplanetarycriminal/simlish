# cinetic

Use for having a coding agent direct, build and render a short launch film, update video, logo sting, feature loop or UI walkthrough from code, cut to a licensed music track and checked by scripted gates before delivery.

> #120 · Visual direction and spatial production · Source G (visual and spatial production) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/Leonxlnx/cinetic)
- Verified 2026-11-28 against default branch `main` at [`f4bbfc844877`](https://github.com/Leonxlnx/cinetic/commit/f4bbfc844877891fe92279d47b7874fb44d485ae).
- GitHub reports archive state **false** and a repository push at `2026-11-28T01:26:22Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V11 user-supplied collection (sketch, scan, style, animate, premiere). Author and original post URL not supplied.

- [README.md](https://github.com/Leonxlnx/cinetic/blob/f4bbfc844877891fe92279d47b7874fb44d485ae/README.md)
- [SKILL.md](https://github.com/Leonxlnx/cinetic/blob/f4bbfc844877891fe92279d47b7874fb44d485ae/skills/cinetic/SKILL.md)
- [setup.md](https://github.com/Leonxlnx/cinetic/blob/f4bbfc844877891fe92279d47b7874fb44d485ae/docs/setup.md)
- [LICENSE](https://github.com/Leonxlnx/cinetic/blob/f4bbfc844877891fe92279d47b7874fb44d485ae/LICENSE)

## Runtime, hardware and setup

- **Type** skill. Primary language TypeScript.
- **Platforms** Linux, macOS, Windows (Git Bash).
- **Runtime** Node 22+ (Remotion 4.0.529 by default, or HyperFrames 0.8.79); ffmpeg 6+ with libx264 and ffprobe; Python 3.11+ with numpy, scipy, soundfile, pyloudnorm, opencv-python and librosa (plus fonttools, brotli, uharfbuzz and pillow); bash 3.2+; Chromium or Chrome Headless Shell; earshot 0.4+ in its own virtual environment (EARSHOT_PYTHON) for sound.
- **Execution** local.
- **Agent paths** Claude Code (skill and plugin), Codex, Cursor, Other agents via the skills CLI. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** The agent writes BRIEF.md with a spec line (for example 1920x1080@60, 25s, pace: calm, format: launch) and scaffolds with new-film.sh (--template, --brand, --music, --record, --type calm|bold, --like <clip>, --pace crisp, --engine hyperframes, --fps, --size). Environment: PYTHON, EARSHOT_PYTHON, REMOTION_BROWSER or CHROMIUM_PATH; optional PEXELS_API_KEY, UNSPLASH_ACCESS_KEY or PIXABAY_API_KEY for imagery.
- **Credentials and services** None required. Optional PEXELS_API_KEY, UNSPLASH_ACCESS_KEY or PIXABAY_API_KEY widen imagery search; docs/setup.md says keys are read from the environment only, never printed or written.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npx skills add Leonxlnx/cinetic
# global for Claude Code, no prompts:
npx skills add Leonxlnx/cinetic -g -a claude-code -y
# or the Claude Code plugin marketplace:
/plugin marketplace add Leonxlnx/cinetic
/plugin install cinetic@cinetic
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A one- or two-sentence brief naming the product, message and length, Optional brand kit (logo, colors, fonts, screenshots), Product photos or footage, A reference clip whose grammar, not content, the film borrows, A licensed music track, or one found with music.mjs, Names of integrated products whose marks it fetches |
| Output | 16:9 master MP4 cut to its track (BT.709, true motion blur), 9:16 and 1:1 re-layouts from the same timeline, Poster still, MP4, WebM and GIF loops with a checked loop seam, ProRes 4444 alpha logo stings, SRT captions for UI walkthroughs, Brand kit (SVG and PNG marks, favicons, avatar) when the brand is invented, CREDITS.md and a qa/ folder (contact sheets, reports, manifest), Editable Remotion or HyperFrames project source |
| Primary | Video composition, Shot planning, Animation |
| Supporting | Creative direction, Media processing, Design critique |

Skip for quick clips on a tight budget: a full launch film takes one to two hours and several hundred thousand tokens, and in round 7 a cinetic run averaged 95 minutes and 626k tokens against 33 minutes and 231k for the baseline. Consider [huashu-motion](huashu-motion.md), [video-shotcraft](video-shotcraft.md), [motionmaxxing](motionmaxxing.md), [remotion-skills](remotion-skills.md), [cinecode](cinecode.md), [marketing-videos](marketing-videos.md), [mg-styles-15](mg-styles-15.md). Complementary tools include [remotion](remotion.md), [hyperframes](hyperframes.md).

Builds with Remotion (React) by default or HyperFrames (HTML and a paused GSAP timeline) with --engine hyperframes; film templates are Remotion-only. Sound comes from earshot, a separate tool by the same author. Its evaluation used the same agent with the official Remotion agent skills as the baseline.

- The invented house look bans serif and italic type, orange, beige, purple and neon accents, emoji and sparkles; briefs that want those looks must supply them as part of a brand kit.
- Without earshot or a rendered kit the soundtrack fails its gate. macOS is less tested and WSL2 is untested.
- The neutral judge was split across rounds (2 of 4 wins in round 7), and versions 1.1.0 and 1.5.0 have not had a judged round of their own.

## Craft notes

- Copy comes first: the script must pass copy-check.py (what the product is by 3 s, one thing per line, 2-7 plain words a line) before any picture work, and the check fails vague words, slogans and keyword piles.
- Everything hangs off one grid: track.py writes src/music.ts from the edited track, every frame number comes from one bar helper, and sounds are placed on contact, settle and velocity-peak frames computed from the same constants the acts animate with, so picture, cues and audits cannot drift apart.
- Directions and devices are dealt, not habitual: deck.py offers three of 35 art directions, pick.py draws about one device per beat from 724 entries with a printed seed, and each script line gets a different text animation from 23 tested ones.
- Finishing is gated: look-audit.py fails flat or frozen pictures and unmotivated light, forensics.py fails motion that snaps, freezes or stops dead, and social versions are re-laid out from the timeline, never cropped from the master.

## Examples

1. **Independent** Make a 25-second launch film with music for our database branching tool, for the announcement on X. Invent the brand.
2. **Combined** Proposed handoff: let cinetic build and render the film in its default Remotion project, then keep that source in a Remotion workflow for later copy, accent or track changes and re-renders.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Scripts contact the network when scaffolding a film, adding a font, finding imagery or marks, or downloading a track; Remotion downloads Chrome Headless Shell on first render unless REMOTION_BROWSER or CHROMIUM_PATH is set.
- new-film.sh installs npm dependencies into each film project; review them as you would any scaffolded project.
- Renders run offline; music, imagery and logo searches send query words from the brief to public catalogues (for example Mixkit, Openverse and Wikimedia Commons).
- Logo collection indexes are cached for a week in ~/.cinetic/logos.

**Software license** MIT.

**Commercial use** cinetic is MIT (Copyright (c) 2026 Leonxlnx). Remotion, the default engine, has its own license: free for individuals and companies of up to 3 people, a company license from 4; HyperFrames is Apache-2.0. Music comes from free catalogues whose license needs no credit, with a license record kept beside each track. logos.mjs records source, license and trademark owner for other products' marks, but showing another company's mark in a film still carries trademark obligations.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "cinetic (cinema + kinetic) is an agent skill that makes your coding agent direct a short film instead of arranging animation components." (README.md) |
| installation | "npx skills add Leonxlnx/cinetic" (README.md Install) |
| runtime_requirements | "It needs Node 22+, ffmpeg 6+, Python 3.11+ and a headless Chromium" (README.md Quick start) |
| hardware | "Renders are CPU-heavy." (README.md Requirements) |
| license | "MIT, copyright (c) 2026 Leonxlnx." (README.md License) |
| remotion_license | "free for individuals and companies of up to 3 people, a company licence from 4" (README.md Requirements) |
| model_license | Not applicable; cinetic ships no model. earshot's "listening (`listen.py`) downloads two open models (~1.1 GB) on first use" (docs/setup.md) |
| inputs | "Describe the film in a sentence or two." (README.md Use) |
| outputs | "Social versions are re-laid out from the same timeline, never cropped from the master." (README.md Use) |
| engines | "It builds with Remotion (React) by default, or HyperFrames (HTML and GSAP)." (README.md) |
| cost | "A full launch film takes the agent one to two hours and several hundred thousand tokens" (README.md Use) |
| windows | "Windows is supported through Git Bash" (docs/setup.md Requirements) |

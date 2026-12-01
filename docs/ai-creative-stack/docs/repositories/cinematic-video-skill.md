# Cinematic Video Skill

Use for having Claude Code research and verify a company, product or topic history, script it as a timeline, and build a Remotion motion-graphics film whose numpy-synthesized score reads the same timeline.json and whose layout is gated by an in-page probe.

> #104 · Code-driven cinema · Source L (code-driven cinema, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/mylxsw/cinematic-video-skill)
- Verified 2026-11-30 against default branch `main` at [`0fbcccc997f5`](https://github.com/mylxsw/cinematic-video-skill/commit/0fbcccc997f594352dfca1c82cafd389667a264a).
- GitHub reports archive state **false** and a repository push at `2026-09-28T04:33:32Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the code-driven cinema post (V10): 8 listed, 7 new; Video Shotcraft was already here. The post URL was not supplied.

- [README.md](https://github.com/mylxsw/cinematic-video-skill/blob/0fbcccc997f594352dfca1c82cafd389667a264a/README.md)
- [SKILL.md](https://github.com/mylxsw/cinematic-video-skill/blob/0fbcccc997f594352dfca1c82cafd389667a264a/SKILL.md)
- [qa.md](https://github.com/mylxsw/cinematic-video-skill/blob/0fbcccc997f594352dfca1c82cafd389667a264a/references/qa.md)
- [setup.sh](https://github.com/mylxsw/cinematic-video-skill/blob/0fbcccc997f594352dfca1c82cafd389667a264a/template/tools/setup.sh)
- [package.json](https://github.com/mylxsw/cinematic-video-skill/blob/0fbcccc997f594352dfca1c82cafd389667a264a/template/video/package.json)

## Runtime, hardware and setup

- **Type** skill and project template. Primary language TypeScript.
- **Platforms** Unverified.
- **Runtime** Node 18+, ffmpeg, Python 3.10+ with uv (numpy, scipy, fonttools, brotli, pillow), and Chromium that Remotion downloads. The template pins Remotion ^4.0.529. setup.sh and build.sh are bash scripts.
- **Execution** local.
- **Agent paths** Claude Code. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** video/src/timeline.json is the single source of truth: scene id, duration (even integer seconds), intensity level 0 to 8, act cards, year and HUD. bash tools/build.sh NAME runs fonts, music, the QA gate, render, mux and a 720p copy.
- **Credentials and services** None stated. The agent searches the web for facts.

| Hardware | Documented value |
| --- | --- |
| GPU | Not stated |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | The template's node_modules is about 638 MB per its setup.sh comment; REUSE_NODE_MODULES hard-links an existing copy. |
| CPU fallback | Not stated |
| Training versus inference | Not applicable |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/mylxsw/cinematic-video-skill ~/.claude/skills/cinematic-video
cp -r ~/.claude/skills/cinematic-video/template my-film && cd my-film
bash tools/setup.sh
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A one-line brief with subject, end date, tone, language, palette and length, Researched events with sources, timeline.json and scene code from the template archetypes |
| Output | 1080p master MP4, 720p share copy under 50 MB, A timeline document with sources, QA stills and contact sheets |
| Primary | Video composition, Narrative, Audio generation |
| Supporting | Shot planning, Animation, Media processing, Runtime verification |

Skip when the film must be balanced or critical: the default tone is upbeat and never plateaus, and the skill says an upbeat film may leave out lawsuits and shut-down products (it also says to tell the user what was excluded). Consider [anything2explainer](anything2explainer.md). Complementary tools include [remotion](remotion.md), [ffmpeg](ffmpeg.md).

timeline.json drives both the Remotion scenes and the score, so cuts land on bar lines. Hand the muxed MP4 and the sourced timeline document to delivery; the Remotion project can be re-rendered later. The in-page probe is the layout gate; it does not replace a human look at contact sheets.

- Skip for short punchy spots: it is built for 2 to 8 minute retrospectives of about 40 scenes.
- Defaults are Chinese-first: Noto Sans SC, trigger words such as 宣传片, and timeline files named 时间线_vN.md.

## Craft notes

- Two QA gates before a full render: an in-page probe over every data-qa element that logs OUT, CLIP, SPILL and OVERLAP and must read FAILS 0, then an eye pass over contact sheets for what the probe misses (orphan characters, lines through text, unequal cards).
- Pacing formula: text reveals finish by 40 to 60 percent of a scene, then a 3 to 5 s hold; durations are even integers at 120 BPM so every cut lands on a downbeat; intensity only rises across acts.
- Fact rule: every on-screen date and number needs a source the agent actually checked, post-cutoff events must be searched, and unverified company claims get attribution. The skill also says it cannot listen, so the score's feel is reported as unjudged.

## Examples

1. **Independent** Make a 3-minute film on the history of an open-source database project in its brand colors, with sourced dates and an original score.
2. **Combined** Proposed handoff: keep the sourced timeline as the claim ledger, render in Remotion, then verify the master with ffprobe before delivery.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- setup.sh downloads three font files with curl from raw GitHub (google/fonts) and installs Python packages with uv; build.sh runs Remotion and ffmpeg.
- The agent does web research during the brief and research phases.
- Research queries leave the machine through the agent's web search; no other service is documented.

**Software license** MIT (Copyright (c) 2026 mylxsw).

**Commercial use** Remotion has its own license: the README says free for individuals and small teams, with a company license for larger companies, so check it before commercial use. Fonts (Noto Sans SC, Inter, JetBrains Mono) are SIL OFL, downloaded at setup and not redistributed. The example film is an unofficial retrospective; company and product names belong to their owners, and the template emblem is an original abstract shape.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "MIT" (README.md License; LICENSE names mylxsw) |
| single_source | "`timeline.json` is the single source of truth" (README.md) |
| probe | "the result must be `FAILS 0 / N`" (SKILL.md Phase 6) |
| remotion_license | "free for individuals and small teams" (README.md Notes) |
| exclusions | "may skip lawsuits or shut-down products" (SKILL.md Phase 2) |

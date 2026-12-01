# Video Motion Craft

Use for giving an agent calibrated motion-design rules and FFmpeg and Whisper edit scripts, so Remotion films avoid linear easing and silence and real footage can be trimmed, captioned and cut to a beat.

> #105 · Code-driven cinema · Source L (code-driven cinema, V10) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/vibegameengine/video-motion-craft)
- Verified 2026-11-30 against default branch `main` at [`c17ab30ee376`](https://github.com/vibegameengine/video-motion-craft/commit/c17ab30ee376379c84d84315b886ae4282d7a96c).
- GitHub reports archive state **false** and a repository push at `2026-09-07T21:16:15Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the code-driven cinema post (V10): 8 listed, 7 new; Video Shotcraft was already here. The post URL was not supplied.

- [README.md](https://github.com/vibegameengine/video-motion-craft/blob/c17ab30ee376379c84d84315b886ae4282d7a96c/README.md)
- [SKILL.md](https://github.com/vibegameengine/video-motion-craft/blob/c17ab30ee376379c84d84315b886ae4282d7a96c/SKILL.md)
- [THIRD-PARTY-NOTICES.md](https://github.com/vibegameengine/video-motion-craft/blob/c17ab30ee376379c84d84315b886ae4282d7a96c/THIRD-PARTY-NOTICES.md)
- [LICENSE](https://github.com/vibegameengine/video-motion-craft/blob/c17ab30ee376379c84d84315b886ae4282d7a96c/LICENSE)
- [transcribe.sh](https://github.com/vibegameengine/video-motion-craft/blob/c17ab30ee376379c84d84315b886ae4282d7a96c/scripts/transcribe.sh)

## Runtime, hardware and setup

- **Type** skill (motion rules, FFmpeg scripts). Primary language Shell.
- **Platforms** Unverified.
- **Runtime** Node.js with remotion, @remotion/cli, react and react-dom installed on demand; ffmpeg and ffprobe (system or the ffmpeg-static and ffprobe-static npm packages); openai-whisper through pipx for captions. Nothing is required up front.
- **Execution** local.
- **Agent paths** Claude Code. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Copy assets/theme.ts to src/theme.ts and set the brand palette; every deliberate break from the 12 rules is written into the project README. Remotion 30 fps by default, 1080x1920 for reels, 1920x1080 for landscape.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | Not stated |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | Not stated |
| Training versus inference | Not applicable |
| Notes | transcribe.sh defaults to the Whisper base model and accepts tiny to large. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/vibegameengine/video-motion-craft.git ~/.claude/skills/video-motion-craft
# dependencies are installed as needed, for example: npm install remotion @remotion/cli react react-dom
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A brief or storyboard, Existing footage to trim, caption or cut, A chosen music track for beat sync, Clean game or app captures without the interface |
| Output | Remotion compositions rendered with npx remotion render, Trimmed, jump-cut, captioned or sped-up video via FFmpeg, SRT captions from Whisper, A synthesized WAV SFX kit from scripts/gen-sfx.mjs |
| Primary | Animation, Video editing, Video composition |
| Supporting | Shot planning, Audio generation, Media processing, Creative direction |

Skip when Video Shotcraft or another film director already drives the film: most of this skill is Video Shotcraft's case law translated to English, its technique list keeps names only (157 across 10 categories), and its SKILL.md asks to be loaded always before the first line of video code. Consider [video-shotcraft](video-shotcraft.md), [remotion-skills](remotion-skills.md), [video-use](video-use.md), [marketing-videos](marketing-videos.md). Complementary tools include [remotion](remotion.md), [ffmpeg](ffmpeg.md).

Route by job: Remotion for new video, FFmpeg for existing footage, footage as an OffthreadVideo layer for hybrid packaging, beat-sync.md first when the music is chosen. It is guidance and scripts, not a renderer; Remotion or FFmpeg owns the output.

- Two skills that both set easing, stagger and rhythm rules give the agent conflicting instructions; load one motion authority per film.
- It does not ship the card gallery or demo code; those stay in the source project.

## Craft notes

- Twelve non-negotiable rules: no linear easing, entrances animate two or three properties, stagger by 3 to 6 frames, five layers per scene, Ken Burns on every still, idle motion on anything held over 2 s, and deterministic renders (no Date.now or Math.random, seeded mulberry32).
- Process rule: render, extract frames, look at them, fix, re-render; the first review is never handed to the user. Scene rhythm is HIT, hold 15 to 20 still frames, build, HIT, with motion in the first 15 frames.
- When music is already chosen, read beat-sync.md before storyboarding: the beat grid must pass acceptance first, and sound is done only after picture lock because any shot duration change rebuilds the SFX table.

## Examples

1. **Independent** Edit this screen recording into a 30-second Short with word captions, then add a 3-second Remotion intro.
2. **Combined** Proposed handoff: use this skill's motion rules for a Remotion project, run Whisper and FFmpeg passes on the footage first, and keep one skill as the motion authority.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Scripts run ffmpeg and whisper on local files; dependencies are npm and pipx installs run on demand. No hosted service is documented.
- Transcription is the local openai-whisper command, so audio is not documented as leaving the machine.

**Software license** MIT for original parts (Copyright (c) 2026 vibegameengine). Borrowed material keeps its license: Apache-2.0 for the video-shotcraft case law (the largest part), MIT for the other three sources, per THIRD-PARTY-NOTICES.md..

**Commercial use** Remotion has its own license and company thresholds. Keep the Apache-2.0 text and the notice of changes when redistributing the translated video-shotcraft material.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "Original work: MIT" with borrowed material under Apache-2.0 and MIT (README.md) |
| origin | "Assembled from four open projects" (README.md) |
| rule_11 | "`Date.now()` and `Math.random()` are banned" (SKILL.md rule 11) |
| taxonomy | "the taxonomy of 157 techniques across 10 categories" (THIRD-PARTY-NOTICES.md) |
| review | "An unverified render is not delivered." (SKILL.md rule 10) |

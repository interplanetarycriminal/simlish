# Auto-Editor

Use for a first-pass cut of dialogue or walkthrough footage by removing silence or motionlessness, or for exporting the cut to an editor timeline.

> #87 · Video composition and post-production · Source J (filmmaking, V8) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/WyattBlue/auto-editor)
- Verified 2026-11-30 against default branch `master` at [`433d261da74c`](https://github.com/WyattBlue/auto-editor/commit/433d261da74caeefe5abee04a0f687e1edbabd00).
- GitHub reports archive state **false** and a repository push at `2026-11-29T21:52:22Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/WyattBlue/auto-editor/blob/433d261da74caeefe5abee04a0f687e1edbabd00/README.md)
- [LICENSE](https://github.com/WyattBlue/auto-editor/blob/433d261da74caeefe5abee04a0f687e1edbabd00/LICENSE)
- [installing.md](https://github.com/WyattBlue/auto-editor/blob/433d261da74caeefe5abee04a0f687e1edbabd00/docs/src/installing.md)
- [whisper.md](https://github.com/WyattBlue/auto-editor/blob/433d261da74caeefe5abee04a0f687e1edbabd00/docs/src/docs/subcommands/whisper.md)
- [SKILL.md](https://github.com/WyattBlue/auto-editor/blob/433d261da74caeefe5abee04a0f687e1edbabd00/skills/auto-editor/SKILL.md)

## Runtime, hardware and setup

- **Type** CLI application. Primary language Nim.
- **Platforms** Windows, macOS, Linux.
- **Runtime** Official unsigned binary from GitHub Releases (renamed to auto-editor), or Homebrew or AUR. Building from source needs nim, nimble, cmake, meson and ninja; `nimble makeff` downloads and builds dependencies. Not published on pip.
- **Execution** local.
- **Agent paths** Generic coding agent via project files, Agent skills in skills/ (installed with npx skills add WyattBlue/auto-editor). Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `auto-editor video.mp4` (default `--edit audio:threshold=0.04,stream=all`, `--margin 0.2s`); `--edit motion:threshold=0.02`; `--preview` prints cuts without rendering; `--export premiere|resolve|final-cut-pro|shotcut|kdenlive|edl|clip-sequence`; `auto-editor whisper <file> <ggml model>` transcribes.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download the release binary for your platform, rename it to auto-editor, `chmod +x` on macOS and Linux, and put it on PATH. Or `brew install auto-editor`.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Video or audio files, Microphone (:mic), Subtitle files for subtitle and word edit methods |
| Output | Edited media (name_ALTERED.ext), Timeline files for Premiere Pro, DaVinci Resolve, Final Cut Pro, ShotCut, Kdenlive and CMX 3600 EDL, Individual clips, SRT or JSON transcripts |
| Primary | Video editing |
| Supporting | Media processing |

Skip when the footage is rendered animation: silence and motion analysis is not narrative judgment and will cut deliberate pauses and reaction shots. Consider [video-use](video-use.md), [scarlet](scarlet.md). Complementary tools include [ffmpeg](ffmpeg.md), [blender](blender.md), [real-esrgan](real-esrgan.md).

Its timeline exports let a person finish in a desktop editor. For this area, use it on recorded voice or walkthrough footage before facial animation and picture lock, and keep original sources.

- Skip after lip sync is generated or picture is locked; cutting then breaks sync, captions and timecode.
- Skip if you need word-accurate cuts from a transcript you control; a transcript-driven editor such as Video Use fits that.

## Craft notes

- Everything is a label per time span: 0 silent (cut), 1 active (kept), and up to 255 labels with their own actions, for example speed up the loud parts. `--edit` combines audio, motion, blackdetect, subtitle regex and word methods with or, and, xor and not.
- Run `--preview` first, and use `--when-active cut --when-inactive nil` to export what would be removed. Pad with `--margin` (default 0.2 s) so word starts and ends are not clipped, and keep original sources beside the edit.
- It exports timelines (Premiere XML, Resolve, Final Cut Pro, ShotCut, Kdenlive, CMX 3600 EDL) and clip sequences, and its source also holds JSON, OTIO and MLT exporters. A timeline hands the decisions to a person; frame rates and timecode still need checking in the target editor.

## Examples

1. **Independent** Run `auto-editor interview.mp4 --edit audio:-19dB --margin 0.3s --preview` to see the proposed cuts, then render or `--export premiere`.
2. **Combined** Proposed handoff: trim a recorded voice take with auto-editor before audio2face-3d runs, then keep the trimmed audio as the dialogue stem against a blender render and master with ffmpeg.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Binaries are unsigned, so the OS shows 'Unknown developer' warnings (installing docs). Verify the release you download.
- `npx skills add WyattBlue/auto-editor` installs agent skill files from the repository; read them first. They are instructions for an agent, not part of the CLI.
- The CLI and its whisper subcommand run locally with ggml models you download. The separate online app (app.auto-editor.com) is a hosted service whose handling of uploads the pinned README does not describe.

**Software license** Unlicense (public domain) for everything in the repository (README.md, LICENSE). Release binaries 'may be under various open source licenses'..

**Commercial use** The source is public domain. The patches/ folder carries patches for ffmpeg, x264, x265, libvpl and whisper, so a static build bundles those, and the README says release binaries may be under various open source licenses. Check the licenses of the binary you ship. The hosted app and desktop app have separate proprietary assets.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | 'This is free and unencumbered software released into the public domain.' (LICENSE) |
| pip | 'The auto-editor cli is no longer being published on pip.' (docs/src/installing.md) |
| defaults | '`audio:threshold=0.04,stream=all` is the default.' (skills/auto-editor/SKILL.md) |
| export | '--export premiere' creates an XML file for Adobe Premiere Pro (README.md) |

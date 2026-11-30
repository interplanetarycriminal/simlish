# ESCAPEMENT

Use for studying how an agent-driven procedural Blender short is organized (shot list, per-act scene scripts, a locked render queue, code edit and grade, cue-based mix) before building a new original film with the same architecture.

> #107 · Code-driven cinema · Source L (code-driven cinema, V10) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/Leonxlnx/escapement)
- Verified 2026-11-30 against default branch `main` at [`02cf7a489e10`](https://github.com/Leonxlnx/escapement/commit/02cf7a489e10975f6e18ab3af68d103758220b36).
- GitHub reports archive state **false** and a repository push at `2026-11-08T22:30:25Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the code-driven cinema post (V10): 8 listed, 7 new; Video Shotcraft was already here. The post URL was not supplied.

- [README.md](https://github.com/Leonxlnx/escapement/blob/02cf7a489e10975f6e18ab3af68d103758220b36/README.md)
- [BRIEF.md](https://github.com/Leonxlnx/escapement/blob/02cf7a489e10975f6e18ab3af68d103758220b36/BRIEF.md)
- [rb.py](https://github.com/Leonxlnx/escapement/blob/02cf7a489e10975f6e18ab3af68d103758220b36/tools/rb.py)
- [render_queue.py](https://github.com/Leonxlnx/escapement/blob/02cf7a489e10975f6e18ab3af68d103758220b36/tools/render_queue.py)
- [LICENSE](https://github.com/Leonxlnx/escapement/blob/02cf7a489e10975f6e18ab3af68d103758220b36/LICENSE)

## Runtime, hardware and setup

- **Type** reference implementation (one finished film). Primary language Python.
- **Platforms** Windows.
- **Runtime** Windows, Blender 5.2 (EEVEE) run through its bundled Python with numpy, and ffmpeg on PATH. Set BLENDER to your blender.exe. The sounds listed in audio/manifest.json must be downloaded separately. tools/stay_awake.ps1 is a PowerShell helper.
- **Execution** local.
- **Agent paths** Claude Code. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** shotlist.json is the authority per shot (cut_frames, handles, render_frames, cut_in_local, cut_out_local). render_queue.py renders only the frames the edit uses. make_edl.py, make_cues.py and assemble.py build the edit and mix. Paths and timings were tuned for one laptop.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | Rendered on a laptop with an integrated AMD Radeon 780M; no minimum is stated |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | Not stated |
| Training versus inference | Not applicable |
| Notes | Rendering all shots could take many hours on the iGPU. One Blender process at a time after a 0x119 VIDEO_SCHEDULER_INTERNAL_ERROR bluescreen; fast-motion shots were rendered at 83% resolution and 16 samples then upscaled. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
No installer. Set BLENDER to your blender.exe, download the sounds named in audio/manifest.json, then run python tools/rb.py shots/act1_gears.py -- --shot 1A --stills 30 --pct 50 for a test still.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | BRIEF.md and shotlist.json, Python scene scripts per act in shots/ and lib/, Sounds downloaded per audio/manifest.json |
| Output | A 36 s, 24 fps, 1920x1080 short film (release asset), edit/edl.json and edit/cues.json, Per-act iteration notes in notes/ |
| Primary | 3D rendering, Procedural geometry, Shot planning |
| Supporting | Lighting and camera, Video editing, Audio generation, 3D authoring, Visual effects |

Skip when you want a reusable movie engine or installer: the repository is one finished film with laptop-specific tuning and does not run without its sounds. Consider [blender-mcp](blender-mcp.md). Complementary tools include [blender](blender.md), [ffmpeg](ffmpeg.md).

Everything runs as Python inside Blender's bundled interpreter through tools/rb.py; edit, grade and mix are numpy plus ffmpeg. It is architecture to study, not a reusable engine. Keep one scene-writing authority: this headless script style or an MCP bridge, not both on the same scene.

- Skip on non-Windows machines unless you port rb.py and gpu_guard.py (they call tasklist) and stay_awake.ps1.
- The shipped shot script act4_temple.py contains a later cloud rework that was too heavy to render on the author's laptop and froze the GPU.

## Craft notes

- The shot is the unit: shotlist.json gives each shot cut_frames, handles and render_frames, and render_queue.py renders only the cut range plus handles (6 frames beside a dissolve, luma, diag or whiteout transition, 2 elsewhere), so retiming slack costs few frames.
- Every Blender run goes through rb.py with MAX_SLOTS = 1 and a global GPU lock held only while rendering, because several EEVEE renders on one iGPU bluescreened the laptop once; a lock older than 15 minutes counts as stale.
- Edit, grade and mix are code: edit/edl.json conforms 27 of 30 planned shots to 877 frames at 24 fps (about 36.5 s), cues.json places effects on a 120 BPM grid (12 frames per beat), and exposure_check.py scores stills for clipped highlights and lifted blacks.

## Examples

1. **Independent** Study shotlist.json, shots/act1_gears.py and tools/render_queue.py, then write a 10-second procedural Blender short on a different subject with the same shot-by-shot structure.
2. **Combined** Proposed handoff: render shots as numbered frames from headless Blender with a shot-render manifest, then conform them under one timeline in FFmpeg or Remotion.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs Blender 5.2 on Windows and several hours of GPU rendering; the sounds are not in the repository.

## Security, privacy and licensing

- Scene scripts run in Blender with full rights; rb.py launches Blender processes with a 6-hour timeout and a lock file in tools/.
- stay_awake.ps1 calls SetThreadExecutionState to keep Windows awake while it runs and releases it on exit.
- No account or hosted service is documented; audio/manifest.json lists public source URLs for sounds.

**Software license** Code: MIT (Copyright (c) 2026 Leon Lin). Music (Mixkit Stock Music Free License) and sound effects (Mixkit and Freesound CC0) keep their own licenses..

**Commercial use** The audio files are not in the repository because the Mixkit license does not allow redistributing them as standalone files; audio/manifest.json records source URL, license and author per file. The README states a license for the code only, so the film's own terms are unstated and the release assets were not inspected. Build an original film; do not copy this one.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | "Code: MIT" and sounds keep their own licenses (README.md License) |
| length | "A 36-second cinematic short film" (README.md) |
| compromises | "Fast-motion shots were rendered at 83% resolution and 16 samples" (README.md) |
| gpu_lock | "one Blender process at a time after the 0x119 bluescreen" (tools/rb.py) |
| audio | "doesn't allow redistributing them as standalone files" (README.md) |

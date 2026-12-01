# ESCAPEMENT as a production engineering case study

[ESCAPEMENT](../repositories/escapement.md) is a 36-second short film made by Claude Code driving headless Blender from Python, on a Windows laptop with an integrated GPU. Study its architecture. Do not treat it as a speed benchmark, a reusable movie engine or a source of assets. This page is the offline 3D route of the [code-driven cinema router](README.md) and feeds step 5E of [workflow 27](../workflows/code-driven-film.md).

Evidence level: **documented** from the pinned README, BRIEF, shot list, edit list and tools. Nothing was run here, because it needs Blender 5.2 on Windows, hours of rendering and sounds that are not in the repository. Figures are the authors' own.

## What the repository holds

| Part | Files | Job |
| --- | --- | --- |
| Brief | `BRIEF.md` | Production bible: acts, style targets, rules for the builder agents |
| Shot list | `shotlist.json` | Every shot: ID, script, `cut_frames`, `handles`, `render_frames`, cut range |
| Scene scripts | `shots/act*.py`, `lib/*.py` | One script per act, `--shot <ID>` builds and renders that shot. No downloaded 3D models or image textures |
| Render control | `tools/rb.py`, `gpu_guard.py`, `render_queue.py` | One Blender job at a time, a GPU lock, a resumable queue |
| Edit | `edit/edl.json`, `trims.json`, `tools/edit.py` | Conform shots, transitions, grade, halation, grain, letterbox |
| Sound | `edit/cues.json`, `audio/manifest.json`, `tools/mix.py` | Cue sheet on a 120 BPM grid, a source and license record per sound |
| Quality | `tools/exposure_check.py`, `notes/act*.md` | Exposure scoring, and the agents' iteration logs per act |

## The numbers that matter

| Figure | Value | Where |
| --- | --- | --- |
| Planned length | about 42 s | `BRIEF.md` |
| Shot list total | 1082 cut frames, 45.08 s at 24 fps, 30 shots | `shotlist.json` |
| Conformed edit | 877 frames, about 36.5 s, 27 of 30 shots | `edit/edl.json` |
| Published length | 36 s | `README.md` |
| Shots cut | 4A (cloud emergence), 4D and 4E (temple close-ups) | README caveats against the EDL |
| Fast-motion shots | rendered at 83% resolution, 16 samples, then upscaled | README |
| Concurrent Blender jobs | 1 (`MAX_SLOTS = 1`), 6-hour timeout per job | `tools/rb.py` |

The plan lost about a fifth of its length between the shot list and the edit. That is normal for a hard render budget, and it is why shots stay replaceable.

## Lessons to adopt

1. **The shot is the unit.** `shotlist.json` is the authority per shot, with handles. Our manifest keeps `frame_start` and `frame_end` for the cut and lists handles beside them.
2. **Render only what the edit uses.** The queue renders the cut range plus handles: 6 frames beside a dissolve, luma, diagonal or whiteout transition, 2 elsewhere. Retiming slack costs few frames, and the queue skips frames that exist, so it can resume.
3. **Cheap tests before expensive renders.** A test still at 30 frames and 50 percent resolution comes before any queue run, and an exposure script scores stills for clipped highlights, lifted blacks and dull color. Our draft gate does the same job for every route.
4. **GPU concurrency is a hardware limit.** Several EEVEE renders on one integrated GPU bluescreened the laptop once. Every run now goes through one runner that holds a lock only while rendering and treats a lock older than 15 minutes as stale. Record the limit in the project's hardware notes.
5. **Separate the edit from the renders.** Conforming, transitions, grade and mix read `edl.json`, `trims.json` and `cues.json`. A cut shot is a line in a list, not a rebuild. This is what made the dropped cloud shots cheap to lose.
6. **Keep audio source and rights as data.** Every sound has a source URL, license and author in `audio/manifest.json`. The audio files themselves are not in the repository, because the Mixkit license does not allow redistributing them standalone.
7. **One agent per act, with logs.** Five builder agents worked in parallel, a director agent critiqued each act, and a second pass applied the fixes; the logs are in `notes/`. This matches the ledger idea in [kit/workledger](../../kit/workledger/README.md): write attempts and evidence down.
8. **Take style, never the film.** The brief names reference sets, then says: do not replicate them, take their style, light, grade and detail density, and design everything yourself. Our rule is stricter: write a new brief and an original film.

## Mapping to the manifest

| ESCAPEMENT | `shot-render-manifest.json` field |
| --- | --- |
| `shotlist.json` ID, `cut_in_local`, `cut_out_local`, `handles` | `shot_id`, `frame_start`, `frame_end` |
| 24 fps in the shot list and edit list | `rational_fps` (24/1) |
| `shots/act*.py` plus `lib/` | `scene_revision` (a content hash) |
| Blender 5.2, EEVEE, samples, `--pct` | `renderer`, `render_evidence` |
| `edit/cues.json` cue IDs | `audio_cue_ids` |
| `audio/manifest.json` | `assets` with `license_ref` |
| Not recorded upstream: seed, cache policy, color transform, alpha mode | Fill them. A frame range from Blender is repeatable only if the seeds and settings are fixed and written down. |

## What not to conclude

- **Not a benchmark.** Paths, timings and sample counts were tuned for one laptop. The default Blender path in `rb.py` is the author's own drive.
- **Windows only as shipped.** The lock code calls `tasklist`, and a PowerShell helper keeps the machine awake. Port both before using another OS.
- **Not complete as shipped.** `act4_temple.py` holds a later cloud rework that froze the GPU, and the released film uses the earlier cloud deck. The film does not render without the sounds.
- **Not a proof of determinism.** The repository measures exposure, not repeatability. The manifest and the repeat checks in [deterministic frames](deterministic-frames.md) are ours.
- **Terms.** Code is MIT. The film's own terms are not stated separately and the release assets were not inspected. Do not copy the film, do not redistribute its sounds, and do not reuse its brief's reference images.

## Before you borrow the pattern

- Is a lit offline render really needed, or would a code-drawn page do? Use the [router](README.md#choose-a-method-per-shot).
- Is there a per-shot budget for compute, and a replaceable cheaper version of each costly shot?
- Is there a test-still step and an exposure or probe check before the queue runs?
- Is exactly one process allowed on the GPU, with the limit in writing?
- Is the edit a list that a script conforms, with sound source and rights in data?
- Is the brief original, and the audio licensed for your use?

[Workflow 27](../workflows/code-driven-film.md) · [Cinematic pipeline](../cinematic-pipeline/README.md)

# Code-driven cinema

How to make a film where code describes the frames, the edit or the 3D render, and how to pick the method shot by shot. The step-by-step path is [workflow 27, code-driven film](../workflows/code-driven-film.md). Shot and timeline ownership, engines and masters are already covered in the [cinematic pipeline](../cinematic-pipeline/README.md); this section adds the method router, the frame contract between shots and the render manifest. What a shot is for, and the evidence that the film did it, are in [directing](../directing/README.md).

![Four questions route each shot to one method: sourced claims, real screens, real footage, lit 3D, otherwise a code-drawn page](../diagrams/production-method-router.svg)

[Editable diagram](../diagrams/production-method-router.mmd)

Evidence on this page: the seven references from this collection are **documented** from their pinned guides. Nothing from them was installed or run. The catalogue's own **tested** pieces are [kit/framecap](../../kit/framecap/README.md) and the [seekable scene fixture](../../fixtures/seekable-scene/README.md). Routing rules and the manifest are **proposed**.

## Three decisions, kept apart

Separate the production method from the execution engine and from the asset representation.

| Decision | Question | Examples |
| --- | --- | --- |
| Method | What makes the pixels of this shot? | Code-drawn page, captured screen, licensed clip, offline 3D render |
| Engine | Which tool owns the timeline of the scene? | One of HyperFrames, Remotion, Motion Canvas, a method's own renderer, Blender |
| Representation | What file crosses to the next step? | A seekable page, a composition, numbered frames, an MP4, a clip |

Code can draw every pixel, assemble real or generated footage, or drive an offline 3D render. These are alternatives per shot, and they coexist in one film through the manifest below. Choose the cheapest sufficient representation per shot, and reuse assets across film, web and game outputs.

Code-only does not mean free. Count agent tokens, research, rendering time, fonts, music, storage and review. Hybrid work adds generation credits, rights review and continuity risk. Author-reported scale: Marketing Videos puts AI footage for a 40 s film in the low hundreds of credits when its still-approval gate is kept, and multiples of that when it is not. ESCAPEMENT's renders took many hours on a laptop iGPU.

## Choose a method per shot

| Route | Choose when | Primary pick | Boundary |
| --- | --- | --- | --- |
| Code-drawn | Type, explainers, diagrams, stylized motion, procedural worlds | [Every Frame is Code](../repositories/every-frame-is-code.md) for a bare seekable page; [CineCode](../repositories/cinecode.md) for a question-led, gated flow with sound design | Time-addressable code, audio events, MP4. Both are single directors; use one. |
| Product showcase | Actual screens, feature demos, timed device shots | [Video Shotcraft](../repositories/video-shotcraft.md) or [Marketing Videos](../repositories/marketing-videos.md) | Approved UI captures, shot plan, editable Remotion project. A recipe library is not a renderer. |
| Fact-checked documentary | Factual narrative, timelines, charts, narration | [Cinematic Video Skill](../repositories/cinematic-video-skill.md); [anything2explainer](../repositories/anything2explainer.md) only if its noncommercial license fits | Source ledger, scene timeline, captions, score. Automated checks cover layout, not truth. |
| Real or generated footage | Natural imagery, actors, material code cannot draw cheaply | [Video Motion Craft](../repositories/video-motion-craft.md) for cuts and packaging; Marketing Videos for an AI-footage pipeline | Licensed clips, edit list, one grade, frame and audio timing. |
| Offline 3D | Lit materials, complex camera work, reusable 3D | Blender scripts; study [ESCAPEMENT](../repositories/escapement.md) | Versioned scripts, numbered frames, edit and cue manifests. |

[Motion Lab](../repositories/motion-lab.md) supports experiments in the first four routes. It has no license file in its pinned tree, so use it as a reference, not as a dependency.

Ask in order, and stop at the first yes: do claims need sources, must the shot show real screens, must it show real footage, does it need lit 3D cameras. If all answers are no, draw it in code. Write the route and the cheaper route you rejected into the shot list.

## Who owns what

| Artifact | One owner | Rule |
| --- | --- | --- |
| Brief and shot list | A person, using the [shot list template](../../templates/shot-list.md), and the [director contract](../../templates/director-contract.json) when the film tells a story | Stable shot IDs, the same in both. Each shot names its route. |
| Scene timeline | One engine per scene | See [one composition engine per scene](../cinematic-pipeline/README.md#one-composition-engine-per-scene). |
| Frame clock | The driver, from a frame index | No wall clock in a scene. See [deterministic frames](deterministic-frames.md). |
| Animated property | One animator | See [property and clock ownership](../expressive-motion/ownership.md). |
| Audio cues | The event list the picture also reads: `events` in the director contract when there is one | Integer frames and samples, rounded once. Sample rate and duration recorded. Cues are never retyped by hand. |
| Claims | A source ledger (documentary route) | Each on-screen date or number has a source URL and a checked date. |
| Assets and rights | An asset ledger with hashes | Code, model, media, font and sample terms recorded separately. |
| Render evidence | One shot render manifest per shot | See the contract below. |
| Final assembly | One compositor, one timeline | Every shot enters as a seekable page, a composition or numbered frames. |

## Guidance without conflicts

Several of these are skills that all want to direct the film. Load one motion authority per film.

- **Video Motion Craft is mostly Video Shotcraft's case law**, translated, with names only for its 157 techniques. Its notices say so. Do not load both, and do not load either beside cinetic.
- **CineCode** registers hooks that run on every prompt and tool call under Claude Code. Its checks run elsewhere; its guard does not. Whole-film production on Windows is not yet tried upstream.
- **Marketing Videos** carries five skills and invariants (16:9 and 9:16 from one scene tree, no AI clip before an approved still). They are tuned for launch films.
- **Cinematic Video Skill** defaults to an upbeat tone and says a film may leave out lawsuits and shut-down products. Fact-checked is not the same as balanced. Record what was excluded.

## Shot render manifest

One `shot-render-manifest.json` per shot. This catalogue proposes it; no tool writes it. kit/framecap's `.report.json` already holds a subset (Chrome version, size, fps, frame count, ffprobe checks).

| Field | Meaning |
| --- | --- |
| `shot_id` | Stable ID from the shot list. |
| `route` | `code`, `capture`, `sourced`, `footage` or `offline3d`. |
| `frame_start`, `frame_end` | Integer frames on the film clock, `frame_end` exclusive. Handles are listed separately. |
| `rational_fps` | `{ "num": 24, "den": 1 }`. Time is derived, `t = n * den / num`. |
| `width`, `height` | Pixels of the delivered frames. |
| `renderer` | Name, version, build hash and engine clock (`frame-index`, `seek(t)`, `blender-frame`). |
| `scene_revision` | Commit or content hash of the scene source. |
| `assets` | List of `{ id, path, sha256, license_ref }`. |
| `seed` | The seed, or `null` when nothing is random. |
| `cache_policy` | `none`, `fixed-step-cache` or `sequential`, with the step in frames. |
| `color_transform` | Working space, display transform and output tag. |
| `alpha_mode` | `none`, `straight` or `premultiplied`. |
| `outputs` | List of `{ kind, path, sha256, frame_count }` for frames, clips or alpha files. |
| `audio_cue_ids` | Event IDs from the director contract, or IDs from the cue list, that this shot uses. |
| `tolerance` | The declared pixel or digest tolerance for the repeat checks. |
| `render_evidence` | Command, tool versions, host class, timings and the check results with their evidence files. |

```json
{ "shot_id": "S04", "route": "code", "frame_start": 96, "frame_end": 168,
  "rational_fps": { "num": 24, "den": 1 }, "width": 1920, "height": 1080,
  "renderer": { "name": "framecap", "version": "chrome-158", "clock": "seek(t)" },
  "scene_revision": "git:3f2a9c1", "seed": 1337, "cache_policy": "none",
  "color_transform": "sRGB to Rec.709 tag", "alpha_mode": "none",
  "outputs": [{ "kind": "video", "path": "renders/S04.mp4", "sha256": "...", "frame_count": 72 }],
  "audio_cue_ids": ["hit-04", "riser-04"], "tolerance": { "kind": "byte", "scope": "same host" },
  "render_evidence": { "same_frame_twice": "pass", "after_later_frame": "pass", "transition_seek": "pass" } }
```

## Rights, one line per route

Review code, model, media, font, sample and asset terms separately for every tool. Verify Remotion's license for each company. Marketing Videos documents optional hosted AI footage and subscription music, not free production. CineCode and cinema skills may call narration APIs and stock sources, so keep keys out of Git and get consent for external calls. ESCAPEMENT's code and audio licenses are separate, and its audio is not in the repository. Never copy a reference film or a performer's identity without the right to.

## Pages

- [Deterministic frames](deterministic-frames.md): the frame contract and the repeat checks.
- [ESCAPEMENT as a case study](escapement-case-study.md): production lessons, no copying.
- [Workflow 27: code-driven film](../workflows/code-driven-film.md)
- [Cinematic pipeline](../cinematic-pipeline/README.md) and the [time contract](../contracts/time-contract.md)

## Filming a world, and proving a film

A film of a built world follows [workflow 45](../workflows/miniature-film-showcase.md). Any film can be directed and checked with [directing](../directing/README.md), [workflow 46](../workflows/directed-short.md) and [kit/filmgate](../../kit/filmgate/README.md).

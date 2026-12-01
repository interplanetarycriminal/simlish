# Workflow 46: Directed short

Take one idea to a finished short film that does what the director said it would, and can show it. The worked frame is an eight-second film made from a world you can also play: a room-first film with one inhabitant, or a terrain-first film with a planned camera journey. Both share one contract, one event list and one read-only world. This is a method. The choice of engine is in the [cinematic pipeline](../cinematic-pipeline/README.md), the method per shot is in [workflow 27](code-driven-film.md), and the reasons for the gates are in [directing](../directing/README.md).

![An idea becomes a room-first or terrain-first film with one director contract; stills and one shot are approved before a measured draft, the final encode is measured again, and a person watches it before it is finished](../diagrams/directed-short.svg)

## Objectives

- A story with a beginning, a development and a payoff, where every shot changes something you can state in two sentences.
- One [director contract](../../templates/director-contract.json) that passes `check-director-contract.py`, with one event list that picture and sound both read.
- Style frame, storyboard and one finished shot approved before the rest is animated, inside the still, render and revision caps.
- Subject size, contact, visibility, region motion, seek order and sync measured on the draft, and measured again on the delivered file.
- The film reads the world manifest and changes nothing in it. The same manifest still drives the playable scene.
- A finished status only after a person has watched at speed with sound. Until then, the film is `awaiting_playback`, and says so.

## Prerequisites

- **A brief.** Audience, length, where it will be seen, sound on or off, what it must never show. Original characters and worlds only.
- **A world, if the film comes from one.** A manifest built and measured with [kit/worldkit](../../kit/worldkit/README.md) for rooms or [kit/terrainkit](../../kit/terrainkit/README.md) for elevation. Walkable, scaled in meters, with named props. [fixtures/miniature-world](../../fixtures/miniature-world/README.md) is the catalogue's example.
- **A `DESIGN.md`** for palette and type. One renderer for the film: a seekable web scene or a scripted Blender scene, not both without a reason.
- **Tools.** Chrome, FFmpeg and ffprobe on PATH, Python 3.10 or later with `jsonschema`. CPU is enough for a web scene.
- **Rights** for every font, sound and asset. Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Board | [Excalidraw](../repositories/excalidraw.md) or [tldraw](../repositories/tldraw.md), or numbered stills | One board. It never becomes the timeline |
| Contract and event list | [director-contract.json](../../templates/director-contract.json) and `scripts/check-director-contract.py` | Tested here against planted defects. Writes `timing.json` |
| World | [kit/worldkit](../../kit/worldkit/README.md), [kit/terrainkit](../../kit/terrainkit/README.md), or an engine scene exported to GLB | Measured rooms and terrain; the film only reads them |
| Frames | [kit/framecap](../../kit/framecap/README.md) on a page that keeps the [time contract](../contracts/time-contract.md), or headless [Blender](../repositories/blender.md) | One owner of frames. framecap is tested here |
| A compositor with titles or data | [Remotion](../repositories/remotion.md) or [HyperFrames](../repositories/hyperframes.md), one of them | It owns time for the whole film |
| Secondary motion, characters | [kit/springbake](../../kit/springbake/README.md), [kit/retarget](../../kit/retarget/README.md) | Baked, so frames stay seekable |
| Film gates | [kit/filmgate](../../kit/filmgate/README.md) | Size, freeze, event and sound sync, loudness, sheets and coverage on real files |
| Loop, container | [kit/loopgate](../../kit/loopgate/README.md) | Seam, repeats, seek order, stream |
| Geometry and contact | [kit/meshgate](../../kit/meshgate/README.md), [trimesh](../repositories/trimesh.md) | Contacts are numbers, not impressions |
| Encode and probe | [FFmpeg](../repositories/ffmpeg.md) | The delivery boundary |

## Rejected alternatives

- **Animating before the story change is written.** Motion makes a weak shot expensive, not better.
- **A list of adjectives as direction.** "Cinematic, smooth, premium" cannot fail, so it cannot be met.
- **Stills as proof of motion.** A 0.2 s stall gave a pixel-identical contact sheet in the [probes](../directing/evidence.md#stills-cannot-see-freezes).
- **One freeze threshold for the whole frame.** It calls a small moving hero frozen and misses a frozen actor under a moving camera.
- **Wide shots as an escape from the size rule.** A wide shot names a landmark with its own floor, and wide frames have a cap.
- **Two sources of timing.** A cue sheet typed beside an animation drifts. One list, generated files.
- **A film that changes the world.** Film-only props and light live in shot layers on top of the manifest.
- **Full-resolution renders to find staging problems.** Half size and half rate find them for a fraction of the time.
- **A reviewer that was never launched.** One agent may review in a second pass. Call it that.

## Execution

1. **Idea.** Write the response you want at the last frame, then one sentence before and after per shot. Three shots is plenty for eight seconds. Name the one thing the film must never show.
2. **Pick the first subject.** Room-first or terrain-first, as below. If both matter, the film is room-first and the terrain is one shot.
3. **Style frame.** One finished frame at delivery size. Approve it, record its hash, and take palette and type from `DESIGN.md`.
4. **Storyboard.** One still per shot, in order, with the subject's size roughly right. Approve the set. Count stills against the cap.
5. **Contract.** Fill every field. Lens with its sensor, subject size on a named axis at named frames, moving and held intervals for the subject, the camera and anything else that matters, text with its time on screen. Run the checker until it says VALID, then write `timing.json` with `--timing`.
6. **Layout.** Place cameras in the real world scene. Keep walking lanes, moving props and foreground effects apart. Render stills at the planned frames and measure visible size. Fix framing here.
7. **One shot.** Finish the shot most likely to fail: motion, light, sound, at draft size. Approve it. The approval is a file with a hash.
8. **Draft of everything.** Seekable frames from integer indices, sound placed from the event list, 960x540 at 30 fps. Check events on odd frames on the final, not here.
9. **Draft evidence.** Seek order on the scene. Then on the draft: cuts, size at the planned frames, region motion against intervals, contacts at the frames that claim contact, event sync, text time. A freeze report is a lead: match each interval to a declared hold.
10. **Revise.** One shot at a time, one named failed check at a time, logged with a number. At the cap: raise it on the record, simplify the shot, or stop with a blocker.
11. **Full render and encode.** Explicit size, rate and pixel format, color tags set, AAC audio. Record the command and the source manifest.
12. **Final evidence.** Everything again on the encoded file, plus loudness and true peak after the encode, the last frame, the sheet, focus, clipping and text at delivery size and at half size. Fill the slots with files and hashes.
13. **Playback.** Play it at speed with sound, then at phone size. If you cannot, set `awaiting_playback` and hand it to a person.
14. **Close.** A person accepts or rejects, and signs the final approval. Save the contract, sources, timing, reports, revisions and deviations.

### Room-first

One room, one inhabitant, one act with a consequence. The [example contract](../../templates/director-contract.json) is this pattern.

- Pick the prop that carries the change before the camera. Everything else in the room supports it.
- Open on the place with one establishing shot (a declared wide with a landmark), act at 50 mm, and pay off at 85 mm. Approve exactly three stills, one per shot, before any motion.
- Contact is the story: feet on boards, hands on the prop. Put each contact in the event list, and measure it on the scene.
- Check that the inhabitant stays visible in every frame where it acts. Doorways and furniture are the usual cause.
- Reuse the same manifest in the playable scene. The film's inhabitant is an actor on top of it and leaves no state behind.

### Terrain-first

A journey over a landscape, where scale and silhouette are the subject.

- Work from a metric heightfield with its nodata and tile seams already handled. State the vertical exaggeration in the contract as a deviation. A landscape at 3 times height is a choice, not an error, as long as it is written down.
- Give each shot one landmark (a ridge line, a tower, a river bend) with a pixel floor, and plan where it enters and leaves. Wide exceptions are expected. If every shot is wide, a person must accept that by name in `controls.all_wide_approved_by`.
- Plan the camera as a path with speeds in meters per second and a height above ground. Check the whole path for clearance against the terrain, not only the keyframes. Slow a pass over near ground: apparent speed comes from distance, not from the number.
- Put something of known size in frame at least once, or nobody can read the scale.
- Motion regions are the camera, the sky or water, and any life on the ground. A fly-through with nothing alive is a camera move over a still. Decide if that is the film.
- Sound follows height and distance. Wind is a bed; arrivals are events.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Director | Everyone | `director-contract.json`, VALID | Story change per shot; numbers with their reasons |
| Timing | Picture, sound, captions | `timing.json`, generated, hashed | Integer frames, exact samples, no hand edits |
| World | Layout | World manifest and GLB, read-only, hashed | Scale in meters, named props, walkable paths |
| Layout | Animation, look | Cameras, measured stills | Size floors met at planned frames, lanes clear |
| Animation | Renderer | `renderFrame(index)` or `seek(t)` | Any order, fresh load, seeded |
| Sound | Encoder | Stems and one mix, samples from the list | Offsets declared, overlaps declared, rights |
| Renderer | Encoder | Numbered frames and a source manifest | Count, size, no gaps |
| Encoder | Reviewer | The delivered file and its hash | Decoded frame count, rate, color tags |
| Reviewer | Director | Filled slots with reports | No PASS without a file; UNKNOWN left as UNKNOWN |
| Person | Release | `human_playback`, final approval | Watched, heard, phone size, the same hash |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Directed film** for the contract, the evidence slots and playback, **Motion and video** for the stream, **Time contract** for a scene that also plays live, **Expressive motion** for owners, **Sound and finishing** when there is a picture lock, **Illustration and loops** when it loops, and **Delivery**. Floor: a VALID contract, every applicable slot measured on the delivered file, no UNKNOWN reported as a pass, and the world manifest unchanged. Reflex: sizes, holds, offsets and loudness inside the contract or logged as deviations. Finish: the second reviewer's weakest-shot note is answered. Playback by a person is a separate sign-off and is never inferred.

## Deliverables

The approved style frame and storyboard; the director contract with its revisions and deviations; `timing.json`; the source manifest; the world manifest hash before and after; draft and final films with hashes; every report and the contact sheet; stems, mix and asset ledger; the playback record or the words "not watched by a person"; and an execution report listing each slot as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/directed-short.mmd)

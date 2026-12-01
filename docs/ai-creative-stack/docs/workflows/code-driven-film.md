# Workflow 27: Code-driven film

Make a short film in which each shot uses the cheapest sufficient method: a code-drawn page, a captured screen, a sourced documentary scene, licensed footage or an offline Blender render. Prove each shot's frames, then join them on one timeline. The worked frame is a 30 to 60 second original film with at least two different routes, so the join is exercised. This is a method, not a tool list. Shot and timeline ownership are in the [cinematic pipeline](../cinematic-pipeline/README.md); the router, the manifest and the repeat checks are in [code-driven cinema](../code-driven-cinema/README.md).

![Each shot is routed to code, capture or offline 3D, rendered with a manifest, gated, then joined on one timeline](../diagrams/code-driven-film.svg)

## Objectives

- One route per shot, chosen by the [router](../code-driven-cinema/README.md#choose-a-method-per-shot), with the cheaper route you rejected written down.
- A `shot-render-manifest.json` per shot with renderer version, seed, asset hashes, tolerance and evidence.
- The repeat checks pass for every shot: same frame twice, after a later frame, at transitions, and in the stream.
- One compositor and one timeline. Audio cues come from the same event list as the picture.
- Rights, claims and costs are recorded. A person watched the master at delivery size.

## Prerequisites

- **Rights.** Licenses for every font, clip, track and sample; consent for any person on screen; a license check for the video engine (Remotion has company thresholds). Keep keys and subscription music out of Git.
- **A brief and a shot list** using the [shot list template](../../templates/shot-list.md), with stable shot IDs and a target device.
- **Hardware.** Code-drawn and Remotion routes need Node, Chrome and ffmpeg and no GPU. An offline Blender route is hours of render time, and GPU jobs run one at a time. ESCAPEMENT is Windows only as shipped, and CineCode has not yet been tried upstream for a whole film on Windows.
- **Skills discipline.** Choose one motion authority per film. Several of these skills load on every video prompt.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Method per shot | The router in [code-driven cinema](../code-driven-cinema/README.md) | One method per shot; the cheapest that meets the brief. |
| Code-drawn page | [Every Frame is Code](../repositories/every-frame-is-code.md), or [CineCode](../repositories/cinecode.md) for its question-led, gated flow | Documented: `window.__draw(t)` pages; a guided pipeline with sound design. Pick one. |
| Render a page | [kit/framecap](../../kit/framecap/README.md), or the tool's own renderer | framecap is tested here on CSS, `__scene.seek` and GSAP pages. |
| Product showcase | [Video Shotcraft](../repositories/video-shotcraft.md) or [Marketing Videos](../repositories/marketing-videos.md) | Documented: recipe cards, or a scaffold with an approved-still gate. Both end in a Remotion project. |
| Documentary | [Cinematic Video Skill](../repositories/cinematic-video-skill.md) | Documented: researched timeline, layout probe, score from the same timeline. Not [anything2explainer](../repositories/anything2explainer.md) for commercial work. |
| Footage edit | [Video Motion Craft](../repositories/video-motion-craft.md), with FFmpeg and Whisper | Documented: edit scripts and beat-sync method. |
| Offline 3D | Blender with reviewed scripts; [ESCAPEMENT](../repositories/escapement.md) as architecture | See the [case study](../code-driven-cinema/escapement-case-study.md). One writer per scene. |
| Experiments | [Motion Lab](../repositories/motion-lab.md) | No license file in its pinned tree: reference only. |
| Assembly and master | One engine per scene ([Remotion](../repositories/remotion.md), [HyperFrames](../repositories/hyperframes.md) or [Motion Canvas](../repositories/motion-canvas.md)), then [FFmpeg](../repositories/ffmpeg.md) | Engine rules are in the cinematic pipeline. |

## Rejected alternatives

- **One tool for every shot by habit.** A screen capture drawn as a fake 3D scene, or a plain title rendered in Blender, wastes the budget.
- **Two compositors or two motion skills on one film.** Video Motion Craft is mostly Video Shotcraft's rules; cinetic, CineCode and Marketing Videos each want to direct. One authority.
- **A preview as proof.** Drafts and live previews do not show final frames. Re-run the repeat checks on the final render.
- **A live page captured at real speed.** It reads the wall clock. Render by frame index.
- **AI footage before the still is approved.** Stills are cheap, clips are where credits go.
- **Letting a skill's default tone choose what is omitted.** Decide the exclusions in the brief and say what was left out.
- **Copying a reference film.** Study ESCAPEMENT's architecture and write an original brief.

## Execution

1. **Brief and shot list.** Fill the template: intent, length, target device, rights owner. Give every shot an ID, duration and one sentence on what it must show. A film with a story also gets a [director contract](../../templates/director-contract.json) with the same shot IDs ([workflow 46](directed-short.md)).
2. **Route each shot.** Ask in order: sourced claims, real screens, real footage, lit 3D cameras, else code. Write the route, the authority tool and the cheaper route rejected. Add a compute, token and credit budget per shot.
3. **One authority per route.** Do not load competing skills. Note licenses and hosted calls (narration, footage, music) as optional and approve each.
4. **Cheap draft.** Render stills, a contact sheet and a half-size draft of every shot. Judge pacing and framing here, never final quality.
5. **Build by route.**
   - **A. Code-drawn short.** Write the page as `draw(t)` with seeded randomness and an event list shared with the audio. Render with the page's renderer or kit/framecap. Run any simulation with one worker or cached checkpoints.
   - **B. Product showcase.** Use approved UI captures (clean plates, no baked interface text) and a recipe set or scaffold. Run the code-only example first. Keep a license ledger for fonts, music and logos.
   - **C. Fact-checked documentary.** Build the source ledger first: claim, source URL, checked date, and who said it. Attribute unverified company claims. Record what was left out. Run the layout probe until it reports zero failures, then a contact-sheet pass.
   - **D. Hybrid footage.** Record clip rights, an edit list and one grade. Bring clips in as numbered frames or an engine's frame-accurate layer, never through a live video element. Align cuts to words or beats, and review transcripts.
   - **E. Procedural Blender.** Write original scenes and a shot list with handles. Render test stills at low percent first, then one GPU job at a time, only cut range plus handles. Output numbered frames.
6. **Gate and record.** Write one manifest per shot, then run the [repeat checks](../code-driven-cinema/deterministic-frames.md#repeat-checks). A shot that fails goes back to its route, not to the assembly.
7. **Assemble once.** Hand all shots to one compositor. Page shots enter as seekable pages, composition shots as compositions, Blender shots as frames. Place audio from the shared cue list and keep each file's sample rate and duration.
8. **Sound, grade, QA.** Check cut points, captions inside safe areas and a consistent grade. Measure loudness and true peak on the encoded file, not on the mix. Look at full-size frames at delivery size and play the film through, or record playback as pending.
9. **Master and log.** Encode the master with FFmpeg, verify it with ffprobe against the shot list, and keep the editable source. Log actual tool versions, render times, credits and revision effort. Proposed experiment: build a code-only teaser and a Blender-shot-plus-code-assembly teaser from one brief and compare time, revisions, cost and quality.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Brief | Router | Shot list with IDs, durations, rights owner | Every shot has a route and a rejected alternative. |
| Code route | Manifest | Page or composition, seed, event list, frames or MP4 | Same frame twice agrees; no wall clock. |
| Capture route | Composition | Approved captures with hashes and consent | Clean plates; no customer data in frame. |
| Documentary route | Composition | Source ledger, timeline file, captions | Each claim has a source and checked date; exclusions listed. |
| Footage route | Composition | Licensed clips, edit list, grade | Rights per clip; frame and audio timing. |
| Blender route | Assembly | Numbered frames, shot list, manifest | Frame count equals the manifest; handles trimmed. |
| Every route | Assembly | `shot-render-manifest.json` | Status PASS for the repeat checks, or the waiver is written. |
| Assembly | Delivery | Master, editable source, stream report | ffprobe matches the shot list; one final timeline. |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Time contract** for every scene that plays live and renders, **Motion and video** for the master, **Expressive motion** for property and clock owners, **Code-driven film** for the manifests, claims and route record, **Directed film** when there is a director contract, and **Delivery** for rights and reproducible commands. Floor: a manifest and passing repeat checks for every shot, a source for every on-screen claim, rights recorded, and an ffprobe report that matches. Reflex: a cost log and a rejected-route record. Finish: an equivalent-task comparison across routes. Blocked checks are marked, never passed.

## Deliverables

Shot list with routes; one manifest per shot; source ledger (documentary) and asset ledger; reviewed scene scripts or pages; numbered frames or clips; cue list and audio files with their metadata; one timeline project; the master and its stream report; a cost log; and a short report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/code-driven-film.mmd)

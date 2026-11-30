# Directing

A short film fails in two ways that a stream probe never reports: nothing changes in a shot, or something changed and nobody could see or hear it. This area turns a director's intent into a contract that the renderer, the sound and the reviewer can all be held to, and it says what has to be measured and what has to be watched before a film is called finished. It is source R of this catalogue (V16.1). It adds no tools.

![A story change per shot becomes a contract; stills and a motion draft are cheap and capped; a failed check revises one shot; the final file is measured again and then a person watches it](../diagrams/directing-loop.svg)

[Editable diagram](../diagrams/directing-loop.mmd)

Use it for shorts, trailers, loops with a story, and films made from a playable world. Do not apply it to interface motion, a texture loop, a data animation or a still. Those have their own gates, and a shot contract would only slow them down.

## Where this sits

| Question | Owner | This area adds |
| --- | --- | --- |
| Which tool draws the shot, which engine owns the timeline | [Cinematic pipeline](../cinematic-pipeline/README.md) | Nothing. Choose there first |
| Which method per shot, and is frame `n` always frame `n` | [Code-driven cinema](../code-driven-cinema/README.md), [deterministic frames](../code-driven-cinema/deterministic-frames.md) | What the shot is for, and what the frames must show |
| Who writes each animated property | [Property and clock ownership](../expressive-motion/ownership.md) | Which intervals should move and which should hold |
| How a scene can be both live and film | [Time contract](../contracts/time-contract.md) | The film reads the world and never writes to it |
| Picture lock, stems, retime, color | [Sound and finishing](../character-performance/sound-and-finishing.md) | One event list that picture and sound share before the lock |
| Is the loop, alpha or container sound | [kit/loopgate](../../kit/loopgate/README.md) | What a loop is for, and how to read a seam number |
| Did the film meet the director's numbers | [kit/filmgate](../../kit/filmgate/README.md) | The contract those numbers come from |

One authority, as everywhere else: the director contract owns intent, shot intervals, events and targets. `DESIGN.md` owns palette and type. The engine owns the timeline. A tool's own executable spec (kit/filmgate has one) is written from the contract and named in the evidence. When they disagree, the contract wins and the spec is stale.

## The order

1. **Story change.** One sentence before and one after for each shot. If the two sentences say the same thing, cut the shot.
2. **Focal subject.** One per shot, named by what it reads as, not by what it is. "Both arms on a key as wide as its head" can be checked in a still. "Character" cannot.
3. **Style frame.** One finished frame that shows palette, light, material and type. Approve it before any layout.
4. **Storyboard.** One cheap still per shot, in order, approved as a set. It is the last moment when changing the story is free.
5. **Contract and event list.** Fill [director-contract.json](../../templates/director-contract.json). See [time and sound](timebase-and-sound.md).
6. **Layout stills.** Camera, lens and subject size measured on rendered stills, inside the still cap.
7. **One shot, finished.** The shot most likely to fail. Approve it before the rest are animated.
8. **Motion draft of everything.** Half size and half rate. Judge pacing and run the motion checks here.
9. **Full render, encode, measure the encoded file.** See [evidence](evidence.md).
10. **A person watches and listens.**

## Numbers are controls

An adjective cannot be checked or argued with. A number can, so replace "bigger, snappier, calmer" with a value, and write the quality it serves next to it. Then judge the picture, not the value. The values below are starting points from the V16.1 article and package. They are the author's and were not reproduced here unless a row says so.

| Control | Start with | What it buys | What it cannot tell you |
| --- | --- | --- | --- |
| Frame and length | 1920x1080, 60 fps, 480 frames | Room for fast motion | 24 or 30 fps may be the better film. Declare it |
| Beat grid | 120 BPM, so 30 frames a beat at 60 fps | Cuts and hits agree | Other tempos do not divide evenly. See [time and sound](timebase-and-sound.md#beats-without-drift) |
| Subject size | 170 px of 1920, measured as visible pixels on a named axis | The eye finds the subject, half size still reads | Whether the silhouette is clear. 170 px of width is a close shot of a standing figure and a wide shot of a truck |
| Lens | 35 mm rooms, 50 mm action, 85 mm faces, with the sensor written down | Distance and scale feel intended | "50 mm" alone is 39.6 degrees on a 36 mm sensor and 28.0 on 24.89 mm (computed) |
| Damping ratio | 1.0 interface, 0.8 product, 0.5 character | How a landing feels | It is a ratio, not a library's `damping` setting. 0.5 typed into a spring with stiffness 100 and mass 1 is a ratio of 0.025, which rings for seconds |
| Overshoot | Follows from damping: 0, 1.5 and 16.3 percent (computed) | A check on the pose, in pixels | A count of visible bounces. Look at it |
| Entrance, exit, pop | `cubic-bezier(0.16,1,0.3,1)`, `(0.7,0,0.84,0)` at 40 to 50 percent less time, `(0.34,1.56,0.64,1)` | Arriving and leaving differ | The pop peaks 9.8 percent past its target (computed), far more than a product damping of 0.8 |
| Squash and stretch | Crouch 1.2 by 0.75, take-off 0.85 by 1.28, landing 1.25 by 0.75 | Weight | These do not keep area (0.90, 1.09, 0.94) or volume. In 3D set depth to 1 / (x times y) or say why not |
| Reading time | 0.3 s a word plus 0.5 s | Text stays long enough | Whether the words are needed |
| Holds | Declared, with a reason, at most half of the film | Stillness that means something | Undeclared stillness is a freeze until someone explains it |
| Loudness | Measured after encoding, target from the platform | Delivery without surprises | Whether the mix is any good |

Two starting values collide. One beat at 120 BPM and 60 fps is 30 frames, and a run of 30 still frames is where the article starts to call a picture frozen. So a good one-beat hold is always flagged. That is fine if holds are declared and wrong if they are not.

When a value changes, log it in `deviations` with the starting value, the used value and the reason. The example contract logs two: a sound one frame late, and a quiet film at -20 LUFS.

## The contract

[director-contract.json](../../templates/director-contract.json) is a worked plan for an eight-second room film. [director-contract.schema.json](../../templates/director-contract.schema.json) is its shape. `python scripts/check-director-contract.py contract.json` checks the shape, the rules between fields and the hash of every evidence file.

| Field | Holds | Prevents |
| --- | --- | --- |
| `intent` | Audience, response, beginning, development and payoff by shot, original identity, forbidden motifs, rights | A film with no point, or someone else's |
| `style` | `DESIGN.md`, named palette, style frame, storyboard, each with a hash once approved | A look that drifts |
| `format`, `controls` | Frame size, rational frame rate, frame count, loop policy, the numbers this film chose | Arguing about adjectives |
| `timebase`, `events` | Beat grid, one event list, integer frames, exact samples, a sound or a reason for silence per event | Picture and sound keeping separate notes |
| `shots[]` | Interval, story change, subject, action, camera, lens with sensor, focus, size, palette, materials, light, motion and holds per region, events, text, forbidden motifs | A shot nobody can check |
| `wide_exception` | Reason, who accepted it, and a landmark with its own pixel floor | "It is a wide shot" as an excuse for nothing to see |
| `audio` | Loudness and peak targets on the encoded file, beds, rights | A mix judged before the encoder changed it |
| `world` | The manifest the film reads, `read_only` | A film that edits the game |
| `roles`, `caps` | Who made it, who reviewed it, how many stills, renders and revisions | Endless polishing and invented reviewers |
| `evidence`, `human_playback` | PASS, FAIL, UNKNOWN or N/A per check, bound to files; playback apart | A claim in place of a measurement |

A wide shot does not skip the size rule. It swaps the subject for a landmark, and the share of wide frames has a cap. A film that is all wides (a terrain fly-through) needs a person's name on that decision.

## Roles

| Role | Owns | Hands over |
| --- | --- | --- |
| Director | Story, style frame, shot contract, deviations | The contract |
| Timing | Beat grid, event list, score | Frames and samples |
| Layout | Storyboard, camera, lens, staging | Measured stills |
| Animation | Seekable frame evaluation | Frames on the clock |
| Look | Light, material, grade | A shot that matches the style frame |
| Reviewer | Evidence, and the case against the film | Slots filled, one named failure per rejection |

One agent may play several roles in turn. Say so: `same_agent_second_pass`. Give that second pass the contract and the film only, not the maker's notes, and ask it for the worst frame and the weakest shot. Never write `independent_agent` for an agent that also made something; the checker rejects it. Separate walking lanes, moving props and foreground effects in layout, because a collision found in animation costs a revision.

## Caps

Start with 12 approval stills, two renders in parallel and three revisions per shot. On a shared or single GPU, one render at a time ([why](../code-driven-cinema/escapement-case-study.md)). At a cap, do one of three things: raise it on the record with a name and a reason, cut or simplify the shot, or set the status to `stopped` and write the blocker. A fourth try at the same fix is not a plan. Effort and model settings belong to the deployment, not to the contract: plan with a cheap one, build with a strong one, and escalate only with a reason.

## What counts as finished

| Status | Means |
| --- | --- |
| `planned` | Contract valid. Nothing measured. Every slot UNKNOWN or N/A |
| `approved`, `in_production` | Style frame and storyboard accepted |
| `in_review` | First shot accepted, evidence coming in |
| `awaiting_playback` | Every slot PASS or N/A on the delivered file. Nobody has watched it yet. This is as far as an agent can go alone |
| `finished` | A person watched at full speed with sound, checked it at phone size, and approved the final cut |
| `stopped` | A blocker is written down, and the work so far is kept |

## Proven here, and proposed

| Claim | Status |
| --- | --- |
| The contract's schema and checker accept the example and five other clean contracts and reject 81 planted defects for the predicted reason | Tested: `python scripts/check-director-contract.py --selftest` |
| The measured blind spots on [evidence](evidence.md) and the arithmetic on [time and sound](timebase-and-sound.md) | Tested on synthetic clips: [probes.py](../examples/film-evidence/probes.py), results in [result.json](../examples/film-evidence/result.json) |
| Gates on real films, and a furnished room with an eight-second film | [kit/filmgate](../../kit/filmgate/README.md) and [fixtures/miniature-world](../../fixtures/miniature-world/README.md); read their own results |
| The starting numbers make better films | Author-reported. Not reproduced |
| Fewer rules, moderate planning effort and separate reviewers improve results | Author-reported. Not reproduced |
| The status ladder, caps and role records in real use by several people | Proposed |

## Pages

- [Time and sound](timebase-and-sound.md): one event list, exact frames and samples, sync and loudness after encoding, loops.
- [Evidence](evidence.md): every check, how to measure it, and what it cannot see.
- [Workflow 46: directed short](../workflows/directed-short.md), from idea to finished film, with a room-first and a terrain-first path.
- [Film director prompt](../../prompts/film-director.md), [shot list template](../../templates/shot-list.md) and [quality gates](../../QUALITY_GATES.md).

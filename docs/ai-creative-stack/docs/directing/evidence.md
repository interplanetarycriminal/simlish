# Evidence

Every check a film needs before it is called finished, how to measure it with a tool, and what the tool cannot see. A check is only as good as its blind spot is known. The result goes into a slot of the [director contract](../../templates/director-contract.json), bound to the file it was measured on.

![The scene, the encoded picture and the encoded sound are each measured, compared with the contract's own targets, and recorded as PASS, FAIL or UNKNOWN; none of that implies a person watched it](../diagrams/film-evidence.svg)

[Editable diagram](../diagrams/film-evidence.mmd)

Figures marked **measured** come from [probes.py](../examples/film-evidence/probes.py) and are in [result.json](../examples/film-evidence/result.json): clips drawn for the purpose, so the right answer is known, on one machine with FFmpeg 7.1. [kit/filmgate](../../kit/filmgate/README.md) is the catalogue's tool for running these on a real film; its README says what it checks and how it was tested. [kit/loopgate](../../kit/loopgate/README.md) covers seams, repeats, alpha and the container.

## The slots

| Slot | Measured with | Pass when | Cannot see |
| --- | --- | --- | --- |
| `stream` | `ffprobe -v error -count_frames -show_streams -show_format -of json film.mp4` | Codec, size, rational rate, **decoded** frame count and duration equal the contract. Color tags present | Whether the frames are right. FFmpeg's default H.264 here carried no color tags, so players guess (**measured**: loopgate's `colorTags` is UNKNOWN) |
| `shot_durations` | Decode, find the cuts, compare with the shot intervals | Every cut falls on its frame | A dissolve, or a cut between two similar frames |
| `subject_size` | Render an object-ID mask at the planned frames, count what is visible | Visible pixels on the named axis reach the floor | Contrast, silhouette, whether the eye goes there |
| `freeze` | `ffmpeg -i film.mp4 -vf freezedetect=n=-60dB:d=0.5 -an -f null -` | Every frozen interval is a declared hold | Frozen actors under a moving camera, short stalls, anything under grain |
| `region_motion` | Per-frame change inside an aligned subject mask | Moving intervals move, holds hold | Whether the acting is any good |
| `seek_order` | Same frame in order, out of order and after a fresh load, on the scene | Identical, or inside a declared tolerance | Another machine |
| `loop_seam` | [kit/loopgate](../../kit/loopgate/README.md) with `--loop` | The wrap step looks like the other steps, N fits the period | Symmetric subjects (below), light and sound |
| `final_frame` | `ffprobe -select_streams v -show_entries packet=pts_time,duration_time -of csv film.mp4`, the packet with the largest time | The film ends on its last frame for one frame time | A player that holds or drops it |
| `event_sync` | Decode both streams, first frame of the hit, first sample of the sound | Within the declared tolerance of the declared sample | The right sound. An onset is an onset |
| `loudness`, `true_peak` | `ebur128=peak=true` on the encoded file | Inside the contract's target | Everything else about the mix |
| `contacts` | Geometry on the scene: [kit/retarget](../../kit/retarget/README.md) for feet, [kit/meshgate](../../kit/meshgate/README.md) for parts and clearance | Contacts touch, nothing else does | Contact that is right and looks wrong |
| `contact_sheet` | One frame every 0.25 s, plus every cut and event frame | Someone looked, and says which frames | Time. All of it |
| `focus_and_clipping` | Full-size frames at cuts and events | Subject sharp, highlights and near plane clean | Focus breathing between the frames |
| `text_legibility` | Frames with text, at delivery size and at half size | Words, size, contrast, and time on screen match the contract | Whether a viewer wanted to read it |
| `human_playback` | A person, at speed, with sound, and at phone size | They say so, with a date and a device | Nothing replaces it |

## Blind spots, with numbers

### Projected bounds over-estimate

| Subject in a 1920 px frame | Projected box | Silhouette on screen | Visible span | Widest visible piece |
| --- | --- | --- | --- | --- |
| Standing figure, in the open | 165 px | 160 | 160 | 160 |
| Same figure, behind a fence | 165 px | 160 | 112 | **30** |
| Same figure, half behind a wall | 165 px | 160 | **90** | 90 |
| Same figure, leaving the frame | 219 px | **66** | 66 | 66 |
| Thin rod seen end on | 747 px | **40** | 40 | 40 |

(**measured**) A box around a turned object is wide because the box is. Occluders and the frame edge are not in the projection at all. Even a visible span over-reads behind a fence. Use a rendered mask, take the widest connected piece, and sample several frames per shot, including the worst one.

### Whole-frame motion numbers depend on subject size

| Clip, 1920x1080 at 60 fps, 4 s | Mean gray change per frame | `freezedetect` 0.5 s | "Below 0.5 is still" |
| --- | --- | --- | --- |
| Hero 170 px, turning the whole time | 0.028 | **All 4 s frozen** | **All 239 steps still** |
| Hero 170 px, sliding 2 px a frame | 0.049 | Not frozen | **All still** |
| Hero 600 px, turning | 0.091 | **All frozen** | **All still** |
| Slow push-in on a full picture | 0.079 | Not frozen | **All still** |
| Camera follows, **actor freezes at half** | 1.86 | **Not frozen** | **Not still** |
| Everything stops for 1 s | 1.40 | 1.50 to 2.52 s, right | 60 steps, right |
| Everything stops for 1 s, under grain | 1.78 | **Not frozen** | **30 of 60 steps** |

(**measured**) Wrong answers in bold. Four clips that never stop are called still by at least one method. Of the two freezes that are hard to see, one is missed by both methods, and the other is missed by `freezedetect` and half found by the other. A 170 px hero is about 1 percent of the frame, so its motion cannot move a whole-frame mean. The two methods also disagree with each other, because `freezedetect` compares with the first frame of the run and the other compares neighbors. Use both as leads, never as the verdict. With the article's numbers, a film that obeys the hero size rule against a plain background fails the freeze rule.

### Camera motion hides a frozen actor, and a loose box does too

In the clip where the camera follows, the change inside a 170 px box around the actor only fell from 2.78 to 0.78 when it froze, because background slides through the corners of the box. Inside a 120 px box within the silhouette it fell from 0.85 to 0.15, and all 119 frozen steps were found. When the camera panned past, a fixed screen region missed the freeze completely (2.79 to 2.62) and a box that followed the actor found it (0.71 to 0.02) (**measured**). [kit/loopgate](../../kit/loopgate/README.md)'s `repeats`, which looks at whole frames, passed the first clip and the grain clip.

So: render the subject's mask, move it with the subject, erode it, and only then compare neighbors. Compare with the declared `moving` and `holds` intervals of that region, not with a global threshold.

### Stills cannot see freezes

A 12-frame stall (0.2 s) was drawn between two contact-sheet samples, with the motion resuming on schedule. The two contact sheets, stalled and smooth, were identical to the pixel. A sheet every 0.25 s shows 16 of 240 frames. `freezedetect` at 0.5 s missed it as well, and at 0.1 s found it; loopgate reported it as an undeclared hold (**measured**). Sheets are for composition, text and continuity.

### Hashes and pixel differences hide a seam

| Five-spoke wheel, 1.5 degrees a frame, period 48 | Ordinary step | Seam step | loopgate | N fits the period |
| --- | --- | --- | --- | --- |
| 48 frames, right | 3.45 | 3.47 | PASS | Frame 0 does not return |
| 49 frames, frame 0 shown twice | 3.45 | 0.01 | FAIL at `terminalDuplicate` | FAIL |
| 50 frames, ticks back one step | 3.45 | 3.45 | **PASS at all three seam checks** | FAIL |
| 46 frames, skips two steps | 3.45 | 10.40 | FAIL at `seam` | Frame 0 does not return |
| 96 frames, two turns | 3.45 | 3.47 | PASS | PASS |

(**measured**) A backward tick is the same size as a forward one. loopgate already compares flow and velocity, and a turning wheel's ordinary velocity change is large enough to hide the reversal. The period rule (if frames 0 and 1 come back at k and k+1, N must be a multiple of k) found it. It finds loops that are too long, and the seam step finds loops that are too short, so use both, and derive N from the beat grid.

### Meters do not prove anyone listened

One mix, the same mix reversed, and the same mix with its halves swapped all read -14.7 LUFS and -1.8 dBTP (**measured**). An onset detector would have found sounds in all three. Meters answer "is it too loud". They do not answer "is it the right sound, at the right moment, worth hearing".

## Binding

A slot that says PASS or FAIL carries the tool with its version, the exact command, the stage (`source`, `draft`, `final`), the hash of what was measured, the report file with its own hash, and for each number a pointer into that report, the operator and the target. The checker then:

- refuses a PASS whose number does not meet the target, whose target is not the contract's own, or whose number is not in the report;
- refuses evidence about another export, an edited or missing report, and draft evidence for a finished film;
- refuses N/A for a check that applies, and any word other than the four.

| Result | Means |
| --- | --- |
| PASS | Measured on this file, meets the contract |
| FAIL | Measured on this file, does not |
| UNKNOWN | Not measured, or measured on something else. Never a pass |
| N/A | The film has no such thing (no loop, no sound, no text), with the reason |

The checker reads JSON, not video. A consistent forgery of the film, the report and the contract would pass, as it would for [kit/runtimegate](../../kit/runtimegate/README.md). The answer to that is a reviewer who reruns one command.

## Human playback

`human_playback` is not an evidence slot and has no PASS. Its states are `pending`, `accepted` and `rejected`. To leave `pending` it needs a person's name, the date, the device, full speed, whether sound was heard, whether it was seen at phone size, the hash of the film they watched, and a note. Its only legal basis is `watched`. The schema has no field for a tool, and the checker rejects a name that belongs to an agent in the contract.

An agent that cannot watch and listen leaves it pending and says so in its report, in plain words: "not watched by a person". That is a complete and honest result. Do not fill it from a contact sheet, a transcript, a loudness figure, another agent's description, or a tool that samples frames.

## Write it down

Save the contract, the source manifest, `timing.json`, every report, the contact sheet, the draft and final files, the revision list and the deviations. A later run should be able to repeat each number from its recorded command.

[Directing](README.md) · [Time and sound](timebase-and-sound.md) · [Workflow 46](../workflows/directed-short.md) · [Quality gates](../../QUALITY_GATES.md)

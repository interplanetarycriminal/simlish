# Workflow 30: Paper world

Build an original pop-up paper scene from named parts and hinges, check that its folds open without passing through each other, then capture a still and a short fold-open sequence. The scene and the film stay independently deliverable. The worked plan is the catalogue's proposed first test for Simlish: one recurring character or an original placeholder, a fold-open introduction, and a short teaser. It is a plan; nothing here has been run.

![Named parts, hinges and print art become one scene; fold checks pass before any frame is captured](../diagrams/paper-world.svg)

## Objectives

- A part table: every part named, with a parent, pivot, rest and open angles, declared thickness, fold order and allowed contacts.
- Original layered print art for every part, with rights noted. The gallery is a quality bar, not content.
- Folds that open in the declared order with no unintended intersections, checked by two independent routes.
- A scene that reads at the target frame sizes, including a vertical frame, with the subject clear of platform captions.
- A captured clip with a verified frame count and a still, plus the scene source that regenerates both.

## Prerequisites

- **Rights.** Original art or authorized assets. An image tool is used only when the user asks, and its prompts and inputs go to that tool. Papercraft's gallery images are a quality bar, not content; do not ship them.
- **Runtime.** A modern browser; Python 3 with numpy and Pillow; Playwright with Chrome and ffmpeg for capture, per the [papercraft guide](../repositories/papercraft.md). The templates load three.js 0.187.0 from a CDN. Vendor and pin it if the project is offline or locked down.
- **A board.** A sketch with part names, from [Excalidraw](../repositories/excalidraw.md) or similar.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Paper look, structures, light and lens | [papercraft](../repositories/papercraft.md) with its popup-3d or popup-2d template | Documented method and numbers from a shipped game. Guidance plus libraries, not a physics engine. |
| General 3D, or a mesh you must measure | [Three.js](../repositories/three-js.md) or Blender, with the [Geometry gate](../../QUALITY_GATES.md) | Papercraft's engine ports are untested notes. |
| Fold feasibility | [kit/popup](../../kit/popup/README.md) | Rigidity and collisions from the fold kinematics, independent of the renderer. |
| Hand-drawn emblem inside the scene | [anidoodle](../repositories/anidoodle.md) | Render it to a transparent loop and place it as a layer; do not mix its timeline with the scene's. |
| Parameter tuning | [kit/tunepanel](../../kit/tunepanel/README.md) or [Tweakpane](../repositories/tweakpane.md) | Tune live, then freeze hinge values in a hashed preset. |
| Capture and probe | papercraft's `capture.py`, or [kit/framecap](../../kit/framecap/README.md) for a seekable page | Frame count is read back with ffprobe. |
| Final film | [HyperFrames](../repositories/hyperframes.md) or [Remotion](../repositories/remotion.md) | One final timeline; import rendered clips only. |

## Rejected alternatives

- **Engine physics and decorative hinges driving the same part.** Pick one owner per part. In a game, movement and collision stay in the engine and the paper spring only decorates.
- **A paper texture on arbitrary 3D shapes.** The look comes from built structures: slotted crosses, box folds, layered flats, an open deck for anything walked on.
- **Scaling or fading pieces in.** Paper rotates about creases. Papercraft's laws forbid scaling, stretching and fading in.
- **Copying the gallery or the example world.** Blind tests copied the example's colors into a space station. Derive the palette from your own subject.
- **Claiming a printable pattern.** Visual fold plausibility does not certify a cut and fold pattern. The skill says it is not for fabrication.

## Execution

1. **Sketch.** Draw the scene and name every part. Fix the camera idea and the target frame sizes, including 9:16 if a Reel is planned.
2. **Part table.** Write one row per part: `part_id`, `parent_id`, `pivot`, `axis`, `rest_deg`, `open_deg`, `thickness`, `fold_order`, `contacts`, `print_id`. See [paper and loops](../illustration-paper/paper-and-loops.md#the-paper-scene-contract). Declare thickness; papercraft uses 1.5 to 3 percent of the hero's height.
3. **Print art.** Make each print a small layered collage: 3 to 5 inks in 3 or more value steps, bold motifs that contrast with the base, a thin dark cut edge with a pale lip only on lit edges. Record rights per print.
4. **Scene source.** Copy the template's lib and harness, write your own `scene.js`, and point the `papercraft/` import-map entry at the folder that holds `lib/`. Serve the assets over http and open the page. Use `?size=1080x1920` to see a vertical frame.
5. **Fold checks.** Run `capture.py` review frames, which report whether the hero's cards cut into each other (only if the scene has a hero) and the slowest prints. Run kit/popup on the part table for rigidity and collisions. Both must agree before you continue.
6. **Gate.** On a failure, change hinge order, pivots or angles in the table, not the renderer, and rerun step 5. If the structure itself must change, change the sketch and the table first and say why.
7. **Light, lens and safe area.** Check a key light 45 to 65 degrees off the camera axis, matte surfaces with no specular, shadows tinted by the world, and a long lens looking down. Check the subject against platform caption zones on the vertical frame. Treat the numbers as starting points; the brief wins.
8. **Capture.** Render a still and the fold-open sequence with a fixed clock, for example `capture.py ... --size reel "clip:timeline=8,30" --audio`. Add `--verify-frames N` and open the saved frames. If the clip loops, design the last frame to lead back to the first.
9. **Playback check.** Read back frame count, rate and size with ffprobe; play the MP4 and the interactive page on the target device; if you used music and paper sounds, confirm the paper peak sits 16 to 20 dB under the music, as the skill specifies.
10. **Package.** Scene source, part table, preview, clip and manifest. Keep the interactive scene and the film deliverable on their own.

## Failure modes

| Symptom | Likely cause | Response |
| --- | --- | --- |
| A card reads as a sticker or as foam board | Thickness missing or far outside 1.5 to 3 percent of the hero's height | Declare thickness per part and rebuild the edge |
| Parts pass through each other mid-opening | Fold order or pivot wrong; hinge angles not rigid together | Reorder or move pivots in the table, then rerun both fold checks |
| Everything looks like gray plastic | Specular light, gray shadows, or a colored fog or filter over the frame | Dead matte light and shadows tinted by the world; no colored fog or filter |
| The vertical frame crowds the subject | Short-side lens not kept, or captions overlap the subject | Check the 9:16 frame on the target and re-frame |
| A frame count mismatch after capture | A dropped frame in a fast path | Use the PNG-frame route, then read the count back with ffprobe |

## Evidence status

Documented upstream, at the pinned commit: the material model and light rules, the structure types, the part motion numbers, `capture.py` and its ffprobe frame-count check, the hero-card check, and the engine ports marked not tested. Proposed here: the part-table fields, running kit/popup beside papercraft's own checks, and the packaging split between scene and film. Not run: every command in this workflow.

## Handoff contracts

| Producer | Consumer | Artifact | What to check |
| --- | --- | --- | --- |
| Board | Part table | Sketch with part names | Every part has one name and one parent |
| Part table | Scene source | Rows as data, not prose | Angles, thickness and order read by the code |
| Print author | Scene source | Layered print per `print_id` | Original or authorized; rights recorded |
| Scene source | Fold check | Page and part table | No unintended intersection; contacts match the declaration |
| Scene source | Capture | Page with a fixed clock | Time-addressed stills match playback |
| Capture | Compositor | MP4 or frames | Frame count and size match the manifest |
| Whole run | Reviewer | Manifest and evidence | Each pass has a command, not an assumption |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md). **Expressive motion** Floor: each animated property and clock has one owner; seeking to a frame gives the same image as playing to it. **Motion and video** Floor: ffprobe matches the declared size, rate and frame count. **Geometry** Floor for any mesh output: the V12 census, with UNKNOWN never counting as a pass. **Delivery** Floor: rights for every print, font and sound. Scene readability, expected contacts and viewport framing are Reflex. A physical product made from this design needs its own process-specific verification; see [what this does not prove](../verifiable-blender/README.md#what-this-does-not-prove).

## Deliverables

Editable scene source and the part table; the print art with rights notes; a preview still and the fold-open clip; fold-check reports from both routes; the filled manifest; and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/paper-world.mmd)

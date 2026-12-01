# Paper and loops

The clock and structure contracts behind [workflow 29, hand-drawn loop](../workflows/hand-drawn-loop.md) and [workflow 30, paper world](../workflows/paper-world.md). Read [the area overview](README.md) first for who owns what.

![Sample frames are judged before the full render; a failed seam or style pass sends you to the source](../diagrams/style-loop-contract.svg)

[Editable diagram](../diagrams/style-loop-contract.mmd)

## The frame table

Declare it once, in [the manifest](../../templates/illustration-motion-spec.json), before anything renders. The fields are `fps_numerator`, `fps_denominator`, `frames`, `loop`, `duplicate_terminal_frame` and `style.seed`.

- Frames are indexed 0 to N-1. The time of frame `i` is `i * fps_denominator / fps_numerator` seconds, kept rational. 30000 over 1001 is a legal rate; 29.97 as a float is not a declaration.
- For a loop, the period is N frames. Do not encode a frame N that equals frame 0. Set `duplicate_terminal_frame` to true only when the target demands it, and say why in the brief. The schema rejects a duplicate terminal frame on a non-loop.
- Seeded procedural parameters belong in the source, with the seed in the manifest. A new seed gives a sister image, not a repair.
- One owner per animated property and per clock. If two tools both advance the same part, pick one and remove the other.

## Testing the seam

A nonzero difference between the last frame and the first is not a defect. Motion makes every adjacent pair differ. The test is whether the last-to-first step looks like the other steps.

1. Compute the step between each adjacent pair, including the wrap from N-1 to 0.
2. Compare the wrap step with the distribution of the others. anidoodle's `verify-export --loop` does this on the rendered file: it judges the last-to-first step against the loop's own mid-loop deltas ([formats.md](https://github.com/alexgreensh/anidoodle/blob/4ae27d2c281fcfd01bce87ab13dc5ad4df81a795/skills/anidoodle/references/formats.md)). [kit/loopgate](../../kit/loopgate/README.md) is the catalogue's tool for the same question on any frames or video.
3. Look at three frames across the wrap on the device. A number that passes can still hide a pop in a small element.
4. For cyclic physics, check that state and velocity match across the wrap, or reset out of view. Papercraft lists `checkContinuity` for cuts and loop seams in `paper-motion.js`; it checks motion curves, not image content.

Never say a loop was rendered unless the file exists and was played.

## Seek and determinism, in three levels

Seekable means frame `i` comes out the same whether you play to it or jump to it. Test the claim at the level you need, and write the threshold in the brief.

| Level | What you can claim | How to test | What upstream documents |
| --- | --- | --- | --- |
| Same machine, same page | Identical hashes | Render the frame twice | anidoodle's `still.mjs` draws twice and prints `reproducible` |
| Same machine, other order | Identical hashes, or PSNR above a stated bar | Render probe frames forward on one page and reversed on another | anidoodle's gate; its own bar is hash equality first, then PSNR above 45 dB |
| Other machine | PSNR above a stated bar, not byte identity | Compare renders from two machines | mg-styles-15's renderer notes about 38 to 51 dB between NVIDIA Linux and Mac |

Two cautions from upstream's own records. First, halftone-style output is brutally sensitive: a sub-pixel registration shift cost 17 dB while looking identical. Second, anidoodle recorded a first cold run that reported 0 of 12 frames identical and then could not reproduce it. If that happens, run the direct probes before you accept a green second run.

Audio needs the same care. mg-styles-15's soundtrack scripts are deterministic in one environment, but with the pinned requirements only 4 of 15 matched the published audio within the least significant bit. Bake the soundtrack to a file, hash it, and treat the hash as the source of truth.

## Loop policy by tool

| Tool | Loop route | Check it yourself |
| --- | --- | --- |
| anidoodle | Whole-number periodic functions of t, so frame DURATION equals frame 0; background left unpainted for alpha | `verify-export --loop` on the file |
| papercraft | The picture loop is yours to design: formats.md says the last frame should lead back (world settled, or folding flat). `capture.py --loop` only leaves the music unfaded | Frame count by ffprobe, three frames across the wrap |
| mg-styles-15 | None: each film is a 10-second one-shot | Not applicable |
| Lottie Web | `loop` option, `loopComplete` event, `playSegments`; the seam is authored in the source animation | `goToAndStop(frame, true)` at the last and first frames |

## Lottie as a clock

Lottie frames are authored frames. `setSubframe` defaults to true, so playback interpolates between them; set it false when you sample frames so the authored rate is respected. To make a video from a Lottie animation, render explicit frames in a page at the declared rate and capture them, for example with [kit/framecap](../../kit/framecap/README.md). Do not screen-record real time. Arbitrary SVG, canvas, WebGL effects and papercraft geometry do not become Lottie by being played in the same page.

## Reduced motion and static fallbacks

Every loop ships with a still, and every web delivery with a `prefers-reduced-motion` path. Lottie Web documents no reduced-motion handling, so the page must call `freeze()` or show a poster frame itself. Choose the poster for how it reads at rest, not by defaulting to frame 0. For platforms that show frame 0 as the thumbnail, anidoodle's `--poster-frame N` opens the file on a chosen frame and dissolves into the real opening.

## The paper scene contract

Papercraft documents the look; the part list is this catalogue's proposal. Name every part and keep one row each.

| Field | Meaning |
| --- | --- |
| `part_id`, `parent_id` | Identity and the transform parent |
| `pivot`, `axis` | Crease line in parent space |
| `rest_deg`, `open_deg` | Angles at rest and fully open |
| `thickness` | Declared in scene units. Papercraft uses 1.5 to 3 percent of the hero's height |
| `fold_order` | Integer order of opening |
| `contacts` | Pairs of parts allowed to touch |
| `print_id` | The layered print on the part |

Rules that follow from the evidence:

1. Paper rotates about creases. Papercraft documents a rise with 8 to 15 percent overshoot and a short quiver, parts staggered 0.05 to 0.1 s, and nothing scaling or fading in. Its own text calls these numbers starting points; the brief wins.
2. Thickness is declared, not implied. A zero-thickness plane reads as a sticker and a thick one as foam board.
3. Fold plausibility on screen is not a fabrication pattern. The skill says it is not for real folding instructions or printable craft patterns. A physical object needs a physical design and process-specific verification.
4. Check intersections two ways. Papercraft reports whether a hero's cards cut into each other and measures look metrics. [kit/popup](../../kit/popup/README.md) is the catalogue's check of rigidity and collisions from the fold kinematics. Run both when a part must open without passing through another.
5. Keep decoration and authority apart. In a game, movement and collision live in the engine; the paper spring only decorates. Never let engine physics and a hinge spring drive the same part.
6. Camera safe areas matter for vertical frames. Papercraft's harness reframes to the short side and keeps the subject clear of platform captions; check the result on the target.
7. Mesh outputs still face the [Geometry gate](../../QUALITY_GATES.md). Papercraft's engine ports for Godot, Unity, Unreal and Blender are marked not tested upstream.
8. The gallery is a quality bar, never content. Write your own pieces and your own palette.

## What papercraft checks, and what it does not

| Checked upstream | Not checked upstream |
| --- | --- |
| MP4 frame count read back with ffprobe | Rigid-body feasibility of a fold sequence |
| Hero cards cutting into each other | Collisions between arbitrary parts |
| Look metrics (focus band, palette) from `measure.py` | Printable or cuttable patterns |
| Encoder color range and matrix, with a first-frame patch test | Loop seam in the rendered image |

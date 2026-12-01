# loopgate

Checks that a loop, a film or a seekable page is technically sound, and says so with numbers. Point it at a folder of frames, a video or a page. Each of 16 checks returns PASS, FAIL, UNKNOWN or N/A.

It stands in for the review passes that V13's motion references describe and leave to the reader: the seam, alpha and container rules of the illustration-motion contract, **mg-styles-15**'s render review, and the edge and flicker inspection asked for around **rembg** and **Real-ESRGAN** output. It is our own code, written from the checks' definitions.

![Seam steps and matte edges as the gate sees them](out/sheet.png)

## Usage

```sh
python loopgate.py frames/ --loop seamless --fps 24
python loopgate.py film.mp4 --loop none --fps 24 --frames 156 --size 1200x800 --hold 0-10
python loopgate.py cutout.mov --alpha straight
python loopgate.py film/ --mask masks/                          # flicker of a separate mask sequence
python loopgate.py scene.html --loop seamless --fps 24 --size 640x360   # seekable page
python loopgate.py film.mp4 --spec spec.json --json report.json
```

Exit 0 pass, 1 a check failed, 2 a required check is unknown, 3 bad input. `colorTags` is optional unless the spec gives `color` or you pass `--require colorTags`. `--optional a,b` makes other checks optional.

| Check | Question | How it decides |
| --- | --- | --- |
| `container` | Is the file what it claims? | ffprobe frame rate, counted and decoded frames, header frames, duration, pixel format, codec, size, against the spec and each other |
| `timestamps` | Are frames evenly spaced? | Every presentation interval against the median |
| `colorTags` | Are matrix, primaries, transfer and range tagged? | Missing is UNKNOWN, different from the spec is FAIL |
| `alphaPresent` | Is the alpha real? | The format has an alpha channel and the decoded alpha is neither all opaque nor all clear |
| `sequence` | Is the folder complete? | Gaps and repeats in frame numbers, mixed sizes, count |
| `seam` | Does the last frame lead into the first? | The last-to-first difference and flow length against the steps next to the seam and the spread of ordinary steps, with hard cuts set aside. Zero is not the target |
| `seamVelocity` | Does the motion carry through? | Change of the optical-flow field across the seam against ordinary changes, backed by difference energy; falls back to the latter where flow does not explain the picture |
| `terminalDuplicate` | Is the first frame stored again at the end? | Seam step against neighbouring steps, byte identity |
| `overrun` | Does the loop run past its own period? | The last m frames replay the first m, and frame m is not frame 0, so the wrap jumps back. Measured only where the picture ever changes, so a small subject counts |
| `repeats` | Do frames freeze or repeat? | Still steps inside motion. Holds and animation on twos are UNKNOWN until declared with `--hold` or `--cadence` |
| `dropped` | Is a frame missing? | One step about twice its steady neighbours that flow still explains. A hard cut is not explained by flow, so it is not a drop |
| `seek` | Does the page draw the same frame in any order? | Hashes in order, shuffled and after a fresh load |
| `alphaConvention` | Straight or premultiplied, as declared? | Edge color against the nearest solid color under both readings; premultiplied color can never exceed its alpha |
| `alphaFringe` | Halo, dark fringe or color spill? | Least-squares drift of edge color as alpha falls, with its color, and the mean shift on black and on white |
| `matteHoles` | Pinholes, or holes that come and go? | Filled-hole analysis; a hole in every sampled frame counts as part of the subject |
| `maskFlicker` | Does the outline jitter? | Each subpixel signed-distance outline against the average of its neighbours after aligning position and turn. Flicker alternates from frame to frame, real motion does not |

`--loop seamless | cut | none` declares the loop policy; the default is `none`, which makes the three seam checks N/A. Page input needs `window.seek(t)` or `window.__scene.seek/setTime`, and `window.duration` unless `--frames` or `--duration` is given.

## What it does not do

- It does not judge style, story or beauty, and it never edits anything.
- It does not listen to audio.
- Compared with the V13 references it renders nothing: it only measures.

## Test

```sh
python test.py
```

Result on 2026-11-30: **77 of 77 checks pass**, about 5 minutes on a busy PC (Windows 11, Python 3.14, Node 24, Chrome 158 headless, FFmpeg 7.1).

| Group | Cases | Result |
| --- | --- | --- |
| Clean films that must not be flagged | Steady loop, loop at rest at the seam, fast loop (about 26 degrees of turn and 40 px per frame), grain loop, hard-cut film, hard-cut loop, pan, declared twos, declared hold, declared duplicate end | none flagged |
| Clean alpha | Straight, premultiplied, donut, star turning 22.5 degrees per frame, separate masks, ProRes 4444, VP9 | none flagged |
| Clean files and pages | Tagged MP4, untagged MP4, seekable page, the pop-up tool's film | none flagged |
| Planted loop and cadence defects | Seam jump, velocity jump, duplicate end, eased jump, undeclared cut at the seam, frozen run, one repeated frame, broken cadence, dropped frame (twice), missing number, mixed sizes, undeclared twos and hold (UNKNOWN) | all caught |
| Planted alpha defects | Premultiplied read as straight and the reverse, dark fringe, white halo, green spill, pinholes, hole that comes and goes, edge flicker, area flicker, one-frame pop, no alpha, opaque alpha, undeclared alpha (UNKNOWN), flickering mask folder | all caught |
| Planted container and page defects | Wrong fps, frame count, pixel format and color, timestamp gap, frozen MP4, alpha lost in H.264, opaque ProRes alpha, truncated file, stepped page, random page, page that changes on reload, page without seek | all caught |

Numbers checked against what was drawn, not against the tool:

| Measure | Drawn | Measured |
| --- | --- | --- |
| Pan speed | 3.000 px per frame | 3.003 |
| Dropped frame in a pan | 2 times the step, into frame 20 | 2.001 times, frame 20 |
| Hard cuts in a 3-shot film | after frames 15 and 31 | 15 and 31 |
| Seam step of a steady loop | same as every other step | 6.40 px against 6.45 px |
| White halo, drift per channel (background minus foreground) | 0.14, 0.50, 0.66 | 0.15, 0.51, 0.67 |
| Green spill | -0.76, 0.35, -0.14 | -0.75, 0.36, -0.13 |
| Pinholes | 3 per frame, 4 px each | 3 per frame, 4 px |
| Outline departure | clean, then flickering | 0.05 px, then 1.43 px |

Found while building it: a five-fold symmetric test wheel hid a 65 degree seam jump from the pixel difference, so `seam` also compares flow length; and an outline built from whole pixels reads 0.28 px of false jitter on a clean matte, so outlines are found at three times the resolution (0.05 px). A stricter VP9 check found that reading single frames back used the native decoder, which silently drops the alpha layer; libvpx is now used for both reads.

## Honest limits

- A seam that skips about as far as the film's largest ordinary steps passes `seam`. `seamVelocity` usually catches it (`eased_seam_jump` in the test is one such case).
- Motion is measured on frames 320 pixels wide. Motion smaller than about 0.2 pixels there counts as still.
- Optical flow is not trusted where it explains less than a quarter of the change. `seamVelocity` then uses difference statistics and `dropped` reports UNKNOWN.
- `dropped` needs steady motion around the gap. A drop inside strongly uneven motion is not found.
- A film matted on pure black and stored as straight is the same data as premultiplied, and is reported as such.
- `alphaFringe` needs solid color beside the edge. Hair, smoke and glass have none and report UNKNOWN.
- `maskFlicker` aligns shift and turn only. An outline that truly deforms by more than about 6 pixels per frame reports UNKNOWN rather than FAIL.
- `repeats` looks at whole frames. It passed a film whose actor froze while the camera followed it, and a one-second freeze under grain. Use kit/filmgate or a subject mask for those.
- H.264 noise hides freezes whose neighbours barely move.
- Seek determinism holds for one machine, one Chrome build and software WebGL.

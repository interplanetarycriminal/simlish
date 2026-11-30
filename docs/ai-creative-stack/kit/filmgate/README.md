# filmgate

Holds a finished film against its director contract and measures everything itself. It opens the film, decodes every frame and every audio sample, and when the seekable page that made the film is available it renders subject masks from that page. It trusts no reported number. Each of 33 checks returns PASS, FAIL, UNKNOWN or N/A.

It stands in for the evidence section of the V16.1 package (its section 6) and replaces the package's starter validator, which reads numbers that someone else reported and never opens a film. It uses [loopgate](../loopgate/README.md) for seek order, loop seams and frame cadence, and is our own code otherwise.

![Timeline of the report for the catalogue's teaser](out/report.jpg)

The picture above is the top of `out/teaser.html`, the report on this catalogue's own teaser.

## Usage

```sh
python filmgate.py check contracts/teaser.json --out out     # report as HTML, contact sheet and JSON
python filmgate.py check contract.json --film draft.mp4 --no-page
python filmgate.py check contract.json --measured-only       # exit code leaves out the human checks
python filmgate.py compare contract.json old.mp4 new.mp4 --out cmp
python filmgate.py verify report.json film.mp4               # is this report about this file?
python filmgate.py adopt ../../templates/director-contract.json --out contract.json
```

Exit 0 pass, 1 a check failed, 2 a check is unknown, 3 bad input. A film nobody has watched exits 2 even when everything measured is clean. `compare` exits 1 when any check got worse.

Needs Python 3.10+ with numpy, scipy, opencv-python and Pillow, FFmpeg, and for contracts with a page Node 22+ and Chrome. CPU only.

## What it checks

| Check | How it decides |
| --- | --- |
| `evidence` | The report carries the film's SHA-256. A contract that names a hash must match |
| `container`, `decode`, `faststart` | Rational frame rate, decoded against declared frames, duration, size, codec, profile and pixel format; a full decode without an error; the MP4's own boxes in order |
| `colorTags` | Matrix, primaries, transfer and range. With a page, the matrix that really made the picture is measured on vivid pixels, and a film whose tags or size make players assume the other one fails |
| `cadence`, `loopSeam`, `seek` | loopgate on the film and on the page as it is. Its repeated and dropped frames are cross-checked against declared words and against the two frames themselves |
| `coverage`, `cuts` | No gap or overlap against the decoded length. Cuts are found by matching small blocks of fine detail, so light changes, flashes and pans are not cuts, then compared with the declared ones: missing, undeclared, or off by one |
| `freezeFrame` | `freezedetect`, confirmed by motion in blocks, plus our own stillness measure. Declared holds are honored |
| `freezeSubject` | Motion of the subject apart from the camera. Two frames half a second apart are cropped to the subject's mask, put on plain gray, aligned by one affine map, and what is left over is the body's own motion. A character whose pose does not change while the camera moves is frozen, whatever its parallax. A rigid subject must move against the background, and one that moves exactly in proportion to the background is UNKNOWN. A page may also give the pose as numbers |
| `holdBudget`, `wideExceptions` | Holds and exceptions need a reason in words and may not cover the film. Every shot cannot be an exception, and a shot without a subject counts as one |
| `subjectSize` | Occupied columns of the visible mask, so two slivers do not make a hero, at least 90% of samples over the minimum (170 px on a 1920 px picture, scaled). Seen only in pieces is UNKNOWN. Projected bounds over-estimate: they can fail a shot and never pass it |
| `framing` | Subject and words inside the safe area (5%) and not cut by the edge unless the shot allows it with a reason |
| `eventList` | One list drives picture and sound. Beats are computed in fractions and rounded once, samples exactly; ids, order, bounds, bounded offsets |
| `eventPicture` | Start, stop, hit, peak, light or cut found in the pixels near the frame, or page state that first becomes true there |
| `eventSound`, `soundExtra` | Onsets in the encoded audio against each event plus its offset, one to one. Onsets that belong to no event fail. Where onsets are so dense that one would be there by chance, the answer is UNKNOWN until the event declares a band |
| `loudness`, `truePeak` | EBU R128 by FFmpeg and by our own meter, which must agree, after encoding; peak at eight times the rate |
| `clipping`, `silence`, `balance`, `audioStream`, `audioLength` | Over-scale and pinned samples, undeclared holes, channel level and phase, stream facts, length against picture |
| `readingTime` | 0.3 s per word plus 0.5 s, against the time the words can really be read in the pixels, not the declared time |
| `textContrast` | Letters found in the box at half size, WCAG contrast of their cores against what surrounds them, and their height |
| `pageMatch` | Frames drawn by the page against the film, with neighbors to find a time shift. A page that did not make this film proves nothing about it |
| `humanWatch`, `humanListen`, `humanPhone` | PENDING until a signed record for this exact file exists |

## The contract

One JSON file. Unknown keys, rounded floats and empty reasons are refused. See [contracts/](contracts/) for three real ones.

| Field | Holds |
| --- | --- |
| `media` | `fps` as `"30000/1001"`, `frames`, `size`, `duration`, `codec`, `profile`, `pixFmt`, `color`, `cadence` |
| `timing` | `bpm` as a number or fraction, `beat0` frame |
| `subjects` | `kind` (`character` deforms, `rigid` does not) and one `mask`: `hook`, `chroma` with a color, `idPass` with a second film, `boxes`, or `bounds` |
| `shots` | `id`, `start`, `end` (exclusive), `enter` (`cut`, `continuous`, `dissolve`), `subject` or `noSubject`, `wide`, `minWidth`, `allow`, `holds` |
| `events` | `id`, `frame` or `beat`, `picture` (`kind`, `subject` or `box`, `tolerance`), `sound` (`offset` in frames, `band`, `burst`, `tolerance` in ms) |
| `audio` | `null` for a silent film, or stream facts, `loudness`, `truePeak`, `silences`, `bed`, `unlisted` |
| `text` | `words`, `from`, `to`, `box` in film pixels |
| `page` | `file`, `root`, `query`, `size`, an `inject` script, text `patch`es applied in memory, `maskEvery` |
| `rules`, `freeze`, `loop`, `human.signoff` | Limits, all with defaults |

**Page hooks**, none of them required: `__mask(id, t)` draws the subject white and everything solid in front of it black, `__mask(null)` restores; `__pose(id, t)` returns numbers in subject heights; `__bounds(id)`. A page that has none can be given them by a contract's `inject` file without touching the page (the three in [contracts/hooks/](contracts/hooks/) do). Hooks are checked too: masks must be black and white and their outline must follow edges in the film.

**Sign-off record:** `{"film_sha256", "person", "date", "watched_full_speed", "listened", "watched_phone_size", "remarks"}`. `false` fails, missing stays PENDING. The tool cannot tell whether a person really wrote it.

## What it does not do

- It does not judge story, style or acting, and it edits nothing.
- It does not render films. [framecap](../framecap/README.md) does.
- Focus, silhouette quality and physical contact are not measured. [meshgate](../meshgate/README.md) and [retarget](../retarget/README.md) measure contact on the scene.
- Compared with the V16.1 article's checklist, caps on renders, revisions and spend belong to the plan, not to the film.

## Test

```sh
python test.py                                        # add --starter <V16.1 package>/examples/v16_1-direction, or set V16_DIRECTION
```

Result on 2026-11-30: **151 of 151 checks pass** in 835 s on a PC under full shared load (Windows 11, Python 3.14, Node 24, Chrome 158 headless with software WebGL, FFmpeg 7.1). Without the package's folder its checks are listed under `not_run`.

| Group | Cases | Result |
| --- | --- | --- |
| Planted defects | 90, each with the one check that must catch it named in `test.py` beforehand | All caught by that check, and nothing else failed except checks that describe the same defect |
| Clean films that look suspicious | 20: an intentional hold, an actor's hold under a pan, nine hard cuts, a slow push-in, a still title card, a whip pan, a strobing light, white flashes, music with a note every 125 ms, a seamless loop, 60 fps at 128 BPM, 23.976 fps, a dissolve, an honest wide, a clipped close-up, a small hero on a plain set, a crate moving under a pan, a page and its film, a signed film | None flagged |
| Measures against what was drawn | 14 | Below |
| Command line | Exit codes 0, 1, 2 and 3, ten kinds of bad input, `verify`, `compare` | Pass |
| The V16.1 starter's `validate.py` | 17 crafted manifests and 4 malformed ones, the outcome of each written down before running | As predicted, below |

| Measure | Drawn | Measured |
| --- | --- | --- |
| Pan speed, cuts | 4.00 px per frame, frames 60 and 120 | 4.01, 60 and 120 |
| Subject width after H.264 | 40, 57, 120, 211 px | 40, 56, 120, 210 |
| Two 6 px slivers of a 150 px hero | 12 px visible | 12 (its box is 150) |
| Frozen frames 78 to 102 | 78 to 103 | 78 to 103, by freezedetect and by ours |
| Start, stop, turn, light step | Frames 21, 40, 70, 90 | 21, 40, 70, 90 |
| 24 sounds after AAC | Known samples | Clicks 0.9 ms, bells 0.8, noise bursts 0.5, low thumps 3.4 at worst, none false |
| 997 Hz stereo sine at 0.1 and 0.5 | -20.00 and -6.02 LUFS by definition | -20.00 and -6.02 (FFmpeg -20.0 and -6.0) |
| Quarter-rate sine, peak between samples | -4.44 dBTP | -4.42 (samples alone read 3.01 dB lower) |
| 400 beats at 110 BPM, 29.97 fps | Integer arithmetic | Equal. Adding a rounded step is 139 frames off by then |

**What the starter accepts and filmgate refuses.** `validate.py` returned no error for all 17: a hero reported as 190 px that is 37 to 51 px on film; every shot a wide exception; a wide reason of one space; a required width of 1 px; a required width of 5000 px on a 640 px film; 60 fps claimed for a 30 fps film; a film one frame short; a cut one frame late; an undeclared cut; a film frozen for 0.8 s; an actor frozen under a pan; a sound two frames late; a missing sound; an unlisted sound; a sound 40 frames before its picture; no events under a film full of sounds; and a claim of finished review. filmgate fails the first 16 by the check named for each and reports the last as PENDING. `validate.py` also accepts a misspelled `evnts` key, and crashes on `events: null`, a list, or a shot that is a string.

## This catalogue's own films

Contracts are in [contracts/](contracts/), written from each film's own scene files, and reports in `out/`. All three films failed when first measured. The first column is that first run and stays here as evidence that the gate finds things.

| Film | Found | Changed | Now |
| --- | --- | --- | --- |
| [The Ninth Light](../../fixtures/character-studio/README.md) | 8 checks failed (21 passed). Made with BT.601 and untagged, so an HD player moved vivid colors from 1.9 to 3.3 levels off. She did not visibly move for 1.17 s at 15.0 s, 0.92 s at 0.4 s, 0.67 s and 0.54 s, while the camera did. Pennant cut by the top edge at frame 328, feet 16 px past the safe edge. Caption readable 1.71 s of 2.0 and at 3.4 to 1, subtitle 1.12 s of 2.0. -18.1 LUFS and -1.9 dBTP against starting values of -14 and -2. A reload changed 1 to 201 edge pixels per frame | An acting layer for the two grounded shots; headroom for the pennant and a wider last shot; a shaded caption shown longer and a last shot 1.25 s longer; cuts on whole frames; a mastered mix; BT.709 with tags; draw order by name instead of by load order | **29 checks pass, none fails**, human checks PENDING. Subject moves in all 8 shots, 139 px in the last one, which lost its wide exception. Words at 11.2, 11.1 and 7.3 to 1, tightest reading margin +0.21 s. -14.3 LUFS, -2.65 dBTP. 12 sounds within 14 ms. Frames identical in shuffled order and after a reload |
| [Lantern Rock](../popup/README.md) | BT.601 and untagged (4.3 levels off instead of 3.0). Nothing but the camera and the lamp moved for the last 2.29 s, 35% of the film | Boat and whale hang on hand-pulled tabs and move from 4.05 s to the last frame; BT.709 with tags. In the contract: the hash, color tags required, the note and one action | **18 checks pass, none fails**, human checks PENDING. Subject moves in all 3 shots, page and film agree on BT.709 and within 1.4 gray levels, seek order and cadence clean |
| [gears](../lessonkit/README.md) | 863 frames where 864 were due. Every fourth step 1.86 times the others, because 30 fps was decimated to 24. Five of six captions left too soon (28 words need 8.9 s and got 3.8). Readout labels 5 px tall at 2.4 to 1 at half size. Caption text up to 16 px past the 5% edge. Frames differ by antialiasing in another order, which lessonkit documents | Rendered by the page at 24 fps and 960x540, BT.709 with tags; short film captions filled from the same state; a 5% margin; larger, darker labels; whole-frame painting. In the contract: the hash, page size, words and boxes of the new texts (a caption's words now count its title), color tags required, the close-up's safe-area allowance removed | **18 checks pass, none fails**, human checks PENDING. 864 frames, even cadence, 19 texts readable (tightest margin +0.03 s), readout labels 6 px tall at 4.7 to 1 or better, frames identical in shuffled order and after a reload. The three answer options are not timed before the answer |

The teaser's contract changed only where the film did: frame count and duration, the boxes and frames of its three texts, the end of its last shot. Two changes are stricter (color tags required, the last shot's wide exception removed), and the hook now poses the acting layer. No limit, tolerance, hold or allowance was widened.

## What building it taught

- **The gate's first verdict on the teaser's launch sound was wrong.** It said 33 ms late. Looking at 10 ms slices showed the sound on time: walking back from the peak of a noise burst stops at the first dip. Onsets are now the moment that best splits the energy into before and after, and every cue of the teaser reads within 7 ms.
- **Dense optical flow called a frozen actor alive.** A quarter of its pixels had spurious residual flow. Aligning with one robust affine map and comparing pixels leaves 0.0 to 0.7% of a frozen actor unexplained under a pan, parallax or a push-in, and 17 to 39% of a waving one. Where the wave returns to the same pose half a second later, a second, shorter lag tells them apart.
- **A correct mask failed its own outline check** on a dark book whose gold frame sits just inside its edge. The outline is now judged as a ridge, against 4 to 7 px to either side.
- **loopgate reads a title that pops on as a missing frame, and slow motion under a strobe as repeats.** filmgate cross-checks both.
- **FFmpeg 7.1 with `-err_detect explode` hung on damaged H.264** for ten minutes. The full decode uses the normal error log.
- [docs/directing/evidence.md](../../docs/directing/evidence.md) measured freezedetect calling a small turning hero frozen, so here it only counts where the block measure agrees.

## Honest limits

- Pixels cannot separate a camera orbiting a frozen 3D body from a body that moves: the affine fit explains a pan, a push or parallax, not a turn. `__pose` answers it. A character that glides in a fixed pose under a moving camera is called frozen.
- Subject motion below about 1 pixel over half a second counts as still. Windows are half a second long and start every eighth, so a shorter freeze is not reported.
- A box is a place to look, not a measurement: size and framing stay UNKNOWN, and parallax inside a box is UNKNOWN.
- Cuts between two shots that share most of their picture can be missed, and cuts inside motion too fast to follow are UNKNOWN.
- Onsets are found within 1 ms for clicks, bells and noise bursts and 4 ms for low thumps in the test. A sound that swells in has no onset. Sounds within 30 ms of each other are one.
- Clipping that was turned down before encoding is not found.
- Letters are found by contrast with their surroundings. Words on a background that changes under them, and scripts with very fine strokes, need a person.
- `pageMatch` compares ten frames. Masks rendered by a page are as good as its hook; the outline check catches a wrong shape, not a subtle one.
- Seek and page results hold for one machine, one Chrome build and software WebGL.

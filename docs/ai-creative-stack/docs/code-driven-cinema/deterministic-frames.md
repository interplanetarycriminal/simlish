# Deterministic frames

The [time contract](../contracts/time-contract.md) says scene state is a pure function of time. This page applies it to films: how a frame index becomes a time, what each reference in this collection promises, what to do with state that has history, and which repeat checks prove a shot. The renderer behind the checks is [kit/framecap](../../kit/framecap/README.md); the shot record they feed is the [shot render manifest](README.md#shot-render-manifest).

![A manifest and a frame index give the scene state; stateful effects use cached steps; the same frame must come back twice in any order](../diagrams/deterministic-frames.svg)

[Editable diagram](../diagrams/deterministic-frames.mmd)

## From frame index to time

For offline rendering compute everything from a frame index `n`, an explicit rate and fixed inputs. Never read elapsed browser time, frame order or an unseeded random call.

- `t = n * den / num` with the rate kept as a fraction. 24/1 and 30/1 are exact. 30000/1001 is not a decimal.
- kit/framecap takes `--fps` as a decimal number and computes `t = i / fps`. That is exact for integer rates only. For NTSC rates, compute `t` yourself from the fraction and expose it through `window.__scene.seek(t)`. This is a proposal; the NTSC case was not run here.
- Cut and cue times are stored in frames of the shot's own rate, and converted once. Sample rate and duration travel with every audio file.
- Seeds come from asset and event IDs, never from `Math.random()`, the date or the load order.
- Wait for fonts, images, shaders and scene setup before the first capture. Freeze source versions and assets, and record them in the manifest.

## What each reference promises

| Tool | Frame contract (documented) | Gap to close |
| --- | --- | --- |
| [Every Frame is Code](../repositories/every-frame-is-code.md) | A page exposes `window.__meta`, `window.__draw(t)`, `window.__ready`; seeded RNG only; trails drawn from past times | Parallel chunks (see below). Audio comes from `__renderAudio`. |
| [CineCode](../repositories/cinecode.md) | Every frame a pure function of time, re-renders identical; footage drawn from numbered frames, never a video element | Its own capture, not framecap. Claims are the author's; run the checks. |
| [Remotion](../repositories/remotion.md) as used by Marketing Videos, Cinematic Video Skill, Video Motion Craft, Motion Lab | `useCurrentFrame()` is the clock; frames render out of order in parallel tabs | No `useState` animation, no CSS transitions, no timers. |
| GSAP in [Motion Lab](../repositories/motion-lab.md) | Paused timeline built in one `useLayoutEffect`, sought with `tl.seek(frame / fps)` in a second | Declare the seek effect after the build effect, or stills come out blank. |
| Three.js in Motion Lab | `ThreeCanvas` from `@remotion/three`, motion from `interpolate(frame)`, not `useFrame` | HDRI presets download at render time. |
| Marketing Videos | `TOTAL_FRAMES` computed from the `SCENE` table; every `interpolate` clamped; supersampled delivery | WebGL stills are blank without `--gl=angle`. |
| Video Motion Craft | Rule 11: no `Date.now()` or `Math.random()`, seeded mulberry32 | A rule in text; nothing enforces it. |
| [ESCAPEMENT](../repositories/escapement.md) | Blender renders a frame range from a scene script and a shot list | No time contract. Repeatability rests on seeds and settings it does not record. |

## State with history

Trails, fluids, cloth and collisions are not functions of `t`. Pick one and write it into `cache_policy`.

1. **Closed form.** Replace integration with a formula of `t`. A trail becomes the object drawn at `t - k*dt` for a few samples. This is the default.
2. **Fixed-step cache.** Step with a fixed `dt` from frame 0, store checkpoints every N frames, and seek by replaying from the nearest one. The checkpoints are versioned assets.
3. **Sequential render.** Render in order, in one worker, and say so. Never call the result seekable.

Every Frame is Code's pipeline note says the render script proceeds sequentially, so a stepped simulation works. Its `render.mjs` does not: it cuts the film into chunks and runs several browsers, by default a quarter of the CPU cores up to six. A stepped simulation needs `--workers 1`, or cached checkpoints. Remotion also renders out of order, so stateful animation there is a bug, not a choice.

A film timeline and a game simulation keep separate clocks. They share semantic action names, such as `liftoff` or `landing`, and nothing else.

## Repeat checks

Run these on one representative shot before batch rendering. Declare the tolerance first.

| Check | Procedure | Passes when | Proven here by |
| --- | --- | --- | --- |
| Same frame twice | Render frame `n` in a fresh page, twice | Identical within the tolerance | Seekable fixture `repeatable` (Three.js, SwiftShader) |
| After a later frame | Render `n`, then `n+k`, then `n` again | The two copies of `n` match | Seekable fixture `seekable` |
| Seek to transitions | Capture at the start, middle and end of each transition, plus one frame either side | A measured probe sits where the formula says | framecap `cssPosition`, `timeContract`, `gsapTimeline` |
| Stream | ffprobe: size, rate, decoded frame count, duration | All equal the manifest | framecap verify, fixture `stream` |
| Audio cue timing | Cue frame is the event's integer frame. If only a time is known, one owner computes `floor(t * fps + 1/2)` once (Python and JavaScript round halves differently); audio stream length is within one frame of the video | Both within one frame | framecap `audioMux` covers length only |
| Contact sheet and playback | A person looks at a sheet and plays the shot at delivery size | Nothing flickers, clips or stalls | Not automatable |
| Loops and alpha | Seam, seek determinism, alpha edge and flicker on loops and keyed output | Per the tool's own report | [kit/loopgate](../../kit/loopgate/README.md) |

What the numbers prove: framecap's tests on toy pages found worst per-frame position errors of 0.27 px (CSS), 0.11 px (`window.__scene.seek`) and 0.054 px (GSAP). The cue check is only a 2 s sine wave. None of the seven references was run here, so treat their claims as claims.

## Determinism under load

framecap found that Chrome runs CSS opacity and transform animations on its compositor thread. A JavaScript `pause()` plus `currentTime` seek then did not reliably reach the next captured frame: under load about half of the runs captured a frame from the wrong moment. Two changes fixed it: `--disable-threaded-animation`, and capturing again until two consecutive captures match. The lesson is general. A seek that works on an idle machine is not proof. Run the repeat checks while the machine is busy.

## Tolerance and previews

- Pixel equality is expected only on the same machine, browser build and graphics backend. Across machines compare `digest()` values or a declared pixel tolerance, and write which one into the manifest.
- A draft is not a proof. Drafts use half size, 30 fps or JPEG frames (Every Frame is Code's `--draft`, CineCode's half-size draft). Use them for pacing. Re-run the repeat checks on the final render.
- A Studio, live or browser preview never proves offline quality. State the preview-to-render difference in the manifest when you know it.
- Alpha and color: framecap writes ProRes 4444 or RGBA PNG (tested). Marketing Videos' master settings tag `bt709`. Record both in `alpha_mode` and `color_transform`, and check an alpha edge on a dark and a light background.

[Cinematic pipeline](../cinematic-pipeline/README.md) · [Workflow 27](../workflows/code-driven-film.md)

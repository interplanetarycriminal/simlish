# Time and sound

One event list, written before anything moves, read by the picture, the sound, the captions and the checks. The rules for scene state are in the [time contract](../contracts/time-contract.md), and the repeat checks are in [deterministic frames](../code-driven-cinema/deterministic-frames.md). This page covers what a film adds: whole frames, whole samples, beats that do not drift, sync and loudness after the encoder has had its turn, and loops.

Evidence: figures marked **measured** come from [probes.py](../examples/film-evidence/probes.py) ([results](../examples/film-evidence/result.json)), run on 2026-11-30 with FFmpeg 7.1 on one Windows machine. Figures marked **computed** are arithmetic.

## One event list

The `events` array in the [director contract](../../templates/director-contract.json) is the authority. `python scripts/check-director-contract.py contract.json --timing` prints `timing.json` from it, and the checker fails if a generated file has been edited by hand. Every consumer loads that file. Nobody retypes a frame number.

| Field | Rule |
| --- | --- |
| `id`, `shot_id` | The event names its shot, and the shot lists the event. Both directions are checked |
| `frame` | An integer, inside the shot's interval |
| `beat` | A fraction, or null. If present, the frame must be the one the beat grid gives |
| `sound.sample` | An integer: the frame's sample plus the declared offset |
| `sound.offset_samples`, `offset_reason` | Zero unless the film wants otherwise, and then with a reason |
| `sound.bus`, `length_samples` | Two sounds on one bus may overlap only with a reason |
| `silent_reason` | Required when there is no sound. A missing sound is never an accident |

The package this area came from checked event order and bounds. Its validator accepted an empty event list, a sound seven seconds after its picture and an event that named a shot that did not exist (run here on 2026-11-30).

## Whole frames

- The film is frames 0 to N-1. At 60 fps, eight seconds is 480 frames, the last one is 479, and it starts at 7.983 s.
- The rate is a fraction: 60/1, 24/1, 30000/1001. 29.97 is not a rate.
- `t = n * den / num`. Compute it from `n` every time. Never add `1/60` to a running total.
- A shot's interval excludes its end frame, so the next shot starts on the number where the last one ended.

**Do not turn time back into a frame with a bare `floor`.** In JavaScript and Python alike, `floor((n / 60) * 60)` is not `n` for 47 of the first 3,600 frames; the first is frame 123. At 25 fps it is 208. Inside a shot that starts at 2 s, `floor((t - 2) * 60)` is wrong for 66 of 360 frames, and at 1.6 s for 138 (**measured**). The result is a repeated frame and a skipped one, which a freeze check at half a second will not see. Pass the integer. If you only have `t`, use `floor(t * fps + 1e-6)`: zero errors in all of those tests. This applies to sprite sheets, numbered footage and any `renderAt(seconds)` that picks an index.

## Whole samples

`sample = half_up(frame * sample_rate * den / num)`.

| Rate | 48,000 Hz | 44,100 Hz |
| --- | --- | --- |
| 24 fps | 2,000 | 1,837.5 |
| 30 fps | 1,600 | 1,470 |
| 60 fps | 800 | 735 |
| 30000/1001 | 1,601.6 | 1,471.47 |
| 24000/1001 | 2,002 | 1,839.34 |

Samples per frame (**computed**). Where the value is not whole, only the rule above keeps the sound on its frame. Use 48 kHz for film unless the source says otherwise.

## Beats without drift

Frames per beat is `fps * 60 / BPM`. Keep it as a fraction, multiply by the beat number, and round **once**.

| Tempo and rate | Frames per beat | Drift at beat 64 if the step is rounded first | Worst error if rounded once |
| --- | --- | --- | --- |
| 120 BPM, 60 fps | 30 | 0 | 0 |
| 128 BPM, 60 fps | 225/8 | 8 frames early (133 ms) | half a frame |
| 128 BPM, 24 fps | 45/4 | 16 frames early (667 ms) | half a frame |
| 140 BPM, 30 fps | 90/7 | 9.1 frames late (305 ms) | 0.43 frame |
| 120 BPM, 25 fps | 25/2 | 32 frames late (1.28 s) | half a frame |
| 120 BPM, 30000/1001 fps | 15000/1001 | 0.96 frame late | 0.50 frame |

(**computed**)

**Two languages round halves differently.** At 128 BPM and 60 fps, 8 of the first 65 beats land exactly on a half frame. Python's `round` sends halves to the even number and JavaScript's `Math.round` sends them up, so they disagree on 4 of the 8 (**measured**). A picture written in JavaScript and a score written in Python would be a frame apart on those beats. `half_up_once` means `floor(x + 1/2)` in integers, done by the timing owner, stored, and never done again.

A tempo that divides the frame rate evenly (120 at 24, 30 or 60) is a kindness. It is not a requirement.

## Offsets are choices

The article lands each sound one frame after its picture. That is a taste, not a law, and at 60 fps it is 16.7 ms. Set zero by default. Where a late sound reads better (a tick that confirms a hand, a thud after a landing), write `offset_samples` and the reason. Check against the declared sample, so that a choice and a mistake do not look alike. A cap on offsets (`max_sound_offset_frames`, two in the example) catches a cue that slipped a beat.

## Sync after the encode

Judge sync on the file that ships. The check is simple when the events are known: decode the picture and the sound, find the first frame of each visible hit and the first sample of each sound, and compare with the contract.

A click and a white flash were both placed on frame 60 and encoded to H.264 and AAC in an MP4 (**measured**):

| What was decoded | Sound late by |
| --- | --- |
| The MP4, read normally | 1 sample |
| The same MP4, by a reader that ignores the edit list | 1,025 samples: 21.4 ms, or 1.28 frames at 60 fps |
| The AAC stream copied out on its own | 1,025 samples |
| The MP4 stream-copied to MKV | 1,025 samples |

The AAC encoder adds 1,024 samples of lead-in, and the MP4 hides them with an edit list. Copying the stream to another container with FFmpeg 7.1 lost that information here. So a "lossless remux" can move every sound by more than the one-frame offset you chose on purpose. Re-measure after any remux, and test the player the film is for.

Also check the head, the middle and the tail. One good sync point hides drift.

## Loudness after the encode

```sh
ffmpeg -nostdin -hide_banner -i film.mp4 -map 0:a:0 -af ebur128=peak=true:framelog=quiet -f null -
```

Read the integrated loudness (I) and the true peak. Measure the encoded file, because the encoder changes both (**measured**, AAC from FFmpeg 7.1, every source limited to -2 dBTP):

| Source | WAV | AAC 128k | AAC 192k | AAC 320k |
| --- | --- | --- | --- | --- |
| Beat, limited gently | -16.5 LUFS, -2.0 dBTP | -2.9 dBTP | -2.4 dBTP | -1.6 dBTP |
| Beat, limited hard | -11.8 LUFS, -1.8 dBTP | +0.3 dBTP | -0.1 dBTP | -0.4 dBTP |
| Noise bursts, clipped | -5.8 LUFS, -1.7 dBTP | +1.6 dBTP, 1.7 LU quieter | +1.2 dBTP, 1.1 LU quieter | +2.2 dBTP |

A mix that met -2 dBTP as a WAV went over full scale as AAC. The hotter the limiting, the worse. No fixed margin covers it, so measure and turn down.

**-14 LUFS and -2 dBTP are starting targets, not a standard, and a quiet film cannot have both.** A synthetic eight-second mix of room tone, six small hits and one chord read -24.9 LUFS with a peak of -6.2 dBTP. Reaching -14 would need 10.9 dB of gain and put the peak at +4.7 dBTP (**measured**). Something would have to be crushed. Choose the target from the film and the platform, check the platform's published figure on the day, and log the change. Short clips are also fragile: one loud second decides the reading of an eight-second film.

## Loops

A loop of N frames exports 0 to N-1. Frame N would be frame 0 again, so do not write it. The frame table and the seam method are in [paper and loops](../illustration-paper/paper-and-loops.md#the-frame-table), and [kit/loopgate](../../kit/loopgate/README.md) measures them. Three things to add when you judge the result:

- **The last and first frames should differ, by about one ordinary step.** A seam step of zero is a repeated frame. A first-equals-last hash test rewards the mistake.
- **Same size is not same direction.** A five-spoke wheel exported with 50 frames instead of 48 ticks backward one step at the seam. Its seam step was 3.45 against an ordinary 3.45, and loopgate passed `seam`, `seamVelocity` and `terminalDuplicate` (**measured**). Symmetric subjects hide it. The frame count gives it away: if frame 0 comes back inside the loop at frame k, N must be a multiple of k. Derive N from the beat grid and check that too.
- **Check the other things that loop.** Light, focus, camera velocity and the sound's tail. A loop whose picture closes and whose reverb is cut off is not closed.

Then watch six passes without stopping. If you can say where it starts, it is not done.

## Random access

`renderFrame(index)` must give the same picture whatever was drawn before, in a page that has loaded its fonts, images and shaders. The checks (same frame twice, frame after a later frame, fresh load) are in [deterministic frames](../code-driven-cinema/deterministic-frames.md#repeat-checks). For state with history, cache a fixed-step run. Compare within one pinned environment, and use a declared tolerance across GPUs.

A draft at half rate does not show odd frames. In the example contract the look at frame 345 first appears on draft frame 173, which is frame 346, and a flash one frame long on an odd frame is never drawn at all. Use the draft for pacing and re-run the event checks on the final.

## A score from one list

A musical film can make both picture and sound from one score: note events with beats become samples for the synthesizer and frames for the drawing. The benefit is that nothing can drift. The cost is that a wrong note is wrong in both places, and no check will disagree. Someone has to listen. Use original or properly licensed audio, and keep a hash and a license for each file in the asset ledger.

[Directing](README.md) · [Evidence](evidence.md) · [Workflow 46](../workflows/directed-short.md)

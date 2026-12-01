# Shot list

One timeline authority owns this list. Every asset entry names the version it uses.

| Field | Value |
| --- | --- |
| Project | |
| Resolution | |
| Director contract | Path and hash, or why none |
| Frame rate (fraction) | |
| Frames (N, shown 0 to N-1) | |
| Duration | |
| Color space and transfer | |
| Audio sample rate | |
| Captions | Required / not required |
| Composition engine | HyperFrames, Remotion, Motion Canvas or Blender |

## Shots

| # | Start frame | End frame (exclusive) | Change (before, after) | Framing, lens and sensor | Camera move and curve | Subject, action and visible size | Moves and holds | Assets (id@version) | Transition out | Event IDs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | | | | | | | | | |

## Rules

- Transitions:
- Safe areas:
- Motion curves:
- Moments that must never be cut:

## Exports

| Deliverable | Codec | Container | Bitrate or CRF | Checked with |
| --- | --- | --- | --- | --- |
| Master | | | | `ffprobe -count_frames` |

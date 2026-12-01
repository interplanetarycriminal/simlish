# papercraft

Use to build an original pop-up paper world as a three.js or Canvas scene with hinged printed cards, soft shadows and procedural paper motion, then capture stills or MP4 from it.

> #126 · Illustration, paper and delivery · Source N (draw to post, V13) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/xikhar/papercraft)
- Verified 2026-11-30 against default branch `main` at [`30e9aaff8aa2`](https://github.com/xikhar/papercraft/commit/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8).
- GitHub reports archive state **false** and a repository push at `2026-11-28T00:04:30Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the draw-to-post collection (V13): 15 listed, 7 new, eight already present. The post URL and author were not supplied.

- [README.md](https://github.com/xikhar/papercraft/blob/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8/README.md)
- [LICENSE](https://github.com/xikhar/papercraft/blob/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8/LICENSE)
- [SKILL.md](https://github.com/xikhar/papercraft/blob/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8/skills/papercraft/SKILL.md)
- [formats.md](https://github.com/xikhar/papercraft/blob/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8/skills/papercraft/references/formats.md)
- [index.html](https://github.com/xikhar/papercraft/blob/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8/skills/papercraft/assets/templates/popup-3d/index.html)

## Runtime, hardware and setup

- **Type** agent skill with a browser paper-scene kit, templates and capture scripts. Primary language JavaScript.
- **Platforms** Unverified.
- **Runtime** A modern browser for the templates and kit (the template's import map loads three 0.187.0 from jsDelivr). Python 3 with numpy and Pillow for the scripts; capture.py also needs Playwright with Chrome, and ffmpeg for video. Node runs tests/unit.mjs.
- **Execution** local.
- **Agent paths** Claude Code, Codex, Cursor, Gemini CLI, OpenCode, Any agent that supports Agent Skills. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Serve skills/papercraft/assets over http (python -m http.server -d skills/papercraft/assets 8000) and open templates/popup-3d/ or popup-2d/. In your own project copy assets/lib and the template harness, write your own scene.js, and point the papercraft/ import-map entry at the folder that holds lib/. ?size=1080x1920 or ?aspect=9:16 changes the frame. capture.py renders stills and MP4 at standard sizes (--size reel, square, 4k) with --audio, --loop and --verify-frames.
- **Credentials and services** None for the kit. An image tool is used only when the user asks, with that tool's own credentials.

| Hardware | Documented value |
| --- | --- |
| GPU | Optional. capture.py's fast path encodes through Chrome's WebCodecs H.264 encoder on the GPU and falls back to PNG screenshots. |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Repository is about 5.9 MB at the pinned commit, most of it gallery images. |
| CPU fallback | The screenshot path works without the GPU encoder; formats.md compares 60 to 200 fps with about 3 fps. |
| Training versus inference | No models; it is rendering code. |
| Notes | The browser test suite takes about three minutes per tests/browser.py. No VRAM figure is stated. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npx skills add xikhar/papercraft
# or copy skills/papercraft/ into the agent's skills folder
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A brief and a written style card, Optional reference images, a photo of a paper model, sketches or a moodboard, Concept frames from an image tool, only when the user asks |
| Output | Interactive three.js or Canvas scene, Stills and MP4 clips (H.264, yuv420p, BT.709) from capture.py, Procedural paper sound and a felt-piano score, mixed to AAC with --audio, Look metrics and a build report from measure.py |
| Primary | Illustration, Animation |
| Supporting | 3D rendering, Frontend implementation, Audio generation |

Skip for real folding instructions, printable craft patterns or cut files: the skill says it is not for them, and a convincing fold on screen does not show that paper can make it. Consider the existing project toolchain. Complementary tools include [three-js](three-js.md), [ffmpeg](ffmpeg.md), [remotion](remotion.md), [hyperframes](hyperframes.md), [excalidraw](excalidraw.md).

Self-contained: its own harness, fixed clock, capture script and audio mixer. Placing the captured MP4 or frames into another timeline is a proposed handoff. The engine ports for Godot, Unity, Unreal and Blender in references/engines.md are marked not tested.

- Skip when a game's authoritative movement and collision must live in an engine: the hinge motion is a decorative paper spring, and the engine ports are untested notes.
- Skip for a flat paper-texture overlay on arbitrary 3D: the look depends on built structures, a tilt-shift lens and layered prints.

## Craft notes

- Paper reads as paper through numbers: card thickness 1.5 to 3 percent of the hero's height, dead matte light with no specular, a thin dark cut edge with a pale lip only on lit sides, and shadows tinted by the world, never gray.
- Volume is built, not sculpted: trees are two planes slotted at 90 degrees, buildings are folded boxes, and walkable height is an open deck on posts. A standing flat where a structure belongs breaks the skill's own laws.
- Paper moves by rotating about creases: rise with 8 to 15 percent overshoot and a short quiver, and nothing scales or fades in. paper-motion.js has checkContinuity for cuts and loop seams, and capture.py checks every MP4's frame count with ffprobe and reports whether the hero's cards cut into each other.

## Examples

1. **Independent** Build a 20-second 16:9 harbor-town diorama where printed cards fold up from the ground, and capture it to MP4 with paper sound.
2. **Combined** Proposed handoff: capture the diorama as a vertical clip with --loop, place the MP4 as one clip in the film timeline, and keep hinge parameters in the scene source.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- The templates import three.js from a public CDN when the page loads; vendor and pin it for offline or locked-down use.
- capture.py drives headless Chrome through Playwright and writes MP4 files with ffmpeg; you serve the assets folder from a local http server.
- The skill calls an image tool only when the user asks; review what each call sends.
- No telemetry is documented. Loading the template contacts jsDelivr, which sees the requesting IP address.
- Image-tool use is opt-in and sends the prompt and any image inputs to that tool.

**Software license** MIT (LICENSE; Copyright (c) 2026 Shikhar).

**Commercial use** MIT for the repository. The gallery holds five worlds from the source game and sixteen generated direction frames, shipped as a quality bar; the README says none of it is content to copy, so keep them out of deliverables. three.js comes from a CDN under its own license. Images from an image tool carry that tool's terms.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| scope | "Not for real folding instructions, printable craft patterns" (skills/papercraft/SKILL.md) |
| runtime | "Scripts need Python 3 with numpy and Pillow" (skills/papercraft/SKILL.md) |
| cdn | import map loads three@0.187.0 from cdn.jsdelivr.net (templates/popup-3d/index.html) |
| capture | "Every MP4's frame count is read back with ffprobe" (references/formats.md) |
| license | "MIT" (README.md License) |

# Lottie Web

Use to play vector animation exported as Bodymovin JSON in a web page with the SVG, canvas or HTML renderer, seekable by frame.

> #129 · Illustration, paper and delivery · Source N (draw to post, V13) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/airbnb/lottie-web)
- Verified 2026-11-30 against default branch `master` at [`bede03d25d23`](https://github.com/airbnb/lottie-web/commit/bede03d25d232826e0c9dca1733d542d8a7754fb).
- GitHub reports archive state **false** and a repository push at `2025-09-01T09:01:31Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the draw-to-post collection (V13): 15 listed, 7 new, eight already present. The post URL and author were not supplied.

- [README.md](https://github.com/airbnb/lottie-web/blob/bede03d25d232826e0c9dca1733d542d8a7754fb/README.md)
- [LICENSE.md](https://github.com/airbnb/lottie-web/blob/bede03d25d232826e0c9dca1733d542d8a7754fb/LICENSE.md)
- [package.json](https://github.com/airbnb/lottie-web/blob/bede03d25d232826e0c9dca1733d542d8a7754fb/package.json)
- [CHANGELOG.md](https://github.com/airbnb/lottie-web/blob/bede03d25d232826e0c9dca1733d542d8a7754fb/CHANGELOG.md)

## Runtime, hardware and setup

- **Type** browser animation player (JavaScript) with an After Effects export extension. Primary language JavaScript.
- **Platforms** Web browsers.
- **Runtime** Browser JavaScript. npm install lottie-web (version 5.13.0 at the pinned commit) or copy files from build/player, which include lottie_light, canvas and svg builds and ES module builds. The authoring route needs After Effects and the Bodymovin extension.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** lottie.loadAnimation({ container, renderer: 'svg' | 'canvas' | 'html', loop, autoplay, path or animationData }). goToAndStop(value, true) addresses frames; setSubframe(false) respects the authored fps; playSegments, setSpeed and freeze control playback; rendererSettings accepts title and description for accessibility. Deep-clone animationData that has repeaters if you load it more than once.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm install lottie-web
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Bodymovin or Lottie JSON, Optional images folder referenced by the JSON, Expressions inside the JSON |
| Output | Animation rendered into the DOM as SVG, canvas or HTML elements, Events: enterFrame, drawnFrame, loopComplete, complete, SVG snapshot of a frame for a poster |
| Primary | Animation, Frontend implementation |
| Supporting | Visual effects |

Skip when the motion does not start in After Effects or another Lottie exporter: no path from arbitrary SVG, canvas or WebGL motion to Lottie JSON is documented. Consider [motion](motion.md), [gsap](gsap.md). Complementary tools include [unslop](unslop.md).

It plays Lottie JSON. It does not convert SVG, canvas, WebGL or other animation formats into Lottie, and the README lists image sequences, video and audio as unsupported. Keep the source animation and the exported JSON as separate artifacts.

- Skip when the animation needs audio, video or image sequences; the README lists them as unsupported.
- Skip when interactive state or arbitrary property animation is the point; Motion or GSAP fits that.

## Craft notes

- Frame-exact work needs care: goToAndStop(value, true) addresses frames, but setSubframe defaults to true, so playback interpolates between frames; set it to false to respect the authored fps when you sample frames.
- Feature coverage is the failure point, not the player. Shapes, precomps, masks, time remapping, text and expressions are supported; image sequences, video and audio are not, negative layer stretching corrupts data, and extra mask modes cost performance. Test the JSON in the renderer you ship.
- The pinned commit is from November 2024 (5.13.0), no GitHub release is published, and the last repository push was September 2025. No reduced-motion handling is documented, so the page must pause or show a poster frame itself.

## Examples

1. **Independent** Load an exported onboarding icon animation with the svg renderer, seek to frames 0, 30 and the last frame with goToAndStop, and compare them with the After Effects preview.
2. **Combined** Proposed handoff: play the approved Lottie JSON for a redesigned button inside the page that unslop revised, with a poster frame for reduced motion.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Installing the extension from the repository by hand means editing the CEP PlayerDebugMode registry key and allowing scripts to write files and access the network in After Effects; prefer the aescripts or Adobe store installs.
- The player supports After Effects expressions, which run script from the animation JSON; load only JSON you trust. Separate lottie_light builds exist; check in your version whether they omit expressions.
- The repository carries a 19.7 MB bodymovin.zxp extension package that is not part of the player.
- No telemetry is documented; the player loads the JSON and images you point it at.

**Software license** MIT (LICENSE.md; Copyright (c) 2015 Bodymovin).

**Commercial use** MIT for the player. After Effects and the Bodymovin extension (sold or distributed through aescripts and the Adobe store) are separate software with their own terms. The animation JSON and the images it references carry their own rights.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| scope | "animations exported as json with Bodymovin" (README.md) |
| unsupported | "image sequences, videos and audio are not supported" (README.md AE Feature Support) |
| frame_seek | "goToAndStop(value, isFrame)" (README.md Usage) |
| subframe | "Default is true." for setSubframe (README.md Usage) |
| version | "version": "5.13.0" (package.json) |
| license | "The MIT License (MIT)" (LICENSE.md) |

# Excalidraw

Use to sketch story beats, blocking, hierarchy and annotations on one editable board that is saved as open .excalidraw JSON and exported to PNG or SVG.

> #127 · Visual direction and spatial production · Source N (draw to post, V13), also listed in Source R (directing article, V16.1) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/excalidraw/excalidraw)
- Verified 2026-11-30 against default branch `master` at [`a0d99e7191a5`](https://github.com/excalidraw/excalidraw/commit/a0d99e7191a5a0c6c08268c7a3742a36bb5c0fe6).
- GitHub reports archive state **false** and a repository push at `2026-11-29T20:20:38Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the draw-to-post collection (V13): 15 listed, 7 new, eight already present. The post URL and author were not supplied.

- [README.md](https://github.com/excalidraw/excalidraw/blob/a0d99e7191a5a0c6c08268c7a3742a36bb5c0fe6/README.md)
- [LICENSE](https://github.com/excalidraw/excalidraw/blob/a0d99e7191a5a0c6c08268c7a3742a36bb5c0fe6/LICENSE)
- [package.json](https://github.com/excalidraw/excalidraw/blob/a0d99e7191a5a0c6c08268c7a3742a36bb5c0fe6/package.json)

## Runtime, hardware and setup

- **Type** whiteboard editor, embeddable React component and hosted app. Primary language TypeScript.
- **Platforms** Web browser, Node.js 18 or newer for local development.
- **Runtime** Editor package: npm install react react-dom @excalidraw/excalidraw, in a parent element with a set height. Monorepo development needs Node 18 or newer and yarn 1.22. The separate Excalidraw CLI renders .excalidraw files to PNG through npx.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files and the open CLI, Excalidraw+ MCP server (needs a paid workspace login). Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Import { Excalidraw } and the package's index.css, and give the parent element a height. Save the scene as .excalidraw JSON; export PNG, SVG or clipboard. The CLI also converts Mermaid to .excalidraw. Use frames and text labels with stable shot IDs if a script will read the board.
- **Credentials and services** None for the editor package or the open CLI. The hosted app's generative AI features and Excalidraw+ (cloud scenes, MCP server, REST API) need an account.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm install react react-dom @excalidraw/excalidraw
# optional, separate repository:
npx @excalidraw/cli render drawing.excalidraw --out drawing.png
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Drawn shapes, arrows, text, frames, sticky notes and images, Pasted Mermaid definitions or spreadsheet data, Shape libraries, A .excalidraw JSON file |
| Output | Editable .excalidraw JSON, PNG, SVG, Clipboard image, Read-only share link on the hosted app |
| Primary | Shot planning, Creative direction |
| Supporting | Illustration, Prototyping |

Skip when the board must drive an animation timeline directly: the documented outputs are scene JSON, PNG, SVG and share links, not shot timings or a rig. Consider [tldraw](tldraw.md). Complementary tools include [anidoodle](anidoodle.md), [papercraft](papercraft.md).

No export to a timeline, rig or video format is documented. A shot list read from the scene's frames and text is a proposed handoff written by you or an agent. Keep one editable board; do not let it become the edit timeline.

- Skip for confidential boards if you are not ready to use the hosted service; the npm editor runs inside your own app.
- Skip when the project already standardized on tldraw; use one board tool per project.

## Craft notes

- The board is an editable scene (.excalidraw JSON, which the README calls an open format) plus raster or vector exports. Give each shot a frame and a stable ID in its label so a script or agent can read it; no timeline export exists.
- Mermaid pasted into the editor becomes editable shapes, and charts can be pasted from spreadsheet data. Mermaid conversion lives in a separate repository.
- The open CLI renders a drawing to PNG on your machine without an account, which gives a repeatable export step for a pipeline. Its use here is documented, not run.

## Examples

1. **Independent** Sketch a six-shot storyboard with one frame per shot, save the .excalidraw file and export a PNG of each frame for review.
2. **Combined** Proposed handoff: read the frame labels and positions from the saved scene into a shot manifest with stable IDs and timings, then let anidoodle or papercraft build each shot.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Embedding adds a large React component and its dependency tree to your app; pin the version and review the install.
- The hosted app adds collaboration, share links and generative AI that go through excalidraw.com services. The local editor package does not need them.
- The README says collaboration on the hosted app is end-to-end encrypted and that the app is local-first, autosaving to the browser.
- The hosted app lists text to diagram and wireframe to code; read its terms before running private boards through them.

**Software license** MIT (LICENSE; Copyright (c) 2020 Excalidraw).

**Commercial use** MIT for the repository. Excalidraw+ and the hosted service are separate products with their own terms, and the README says collaboration, encryption and AI features of the hosted app are not yet drop-in plugins for the npm package. Images and shape libraries you add carry their own rights.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| scope | "An open source virtual whiteboard with a hand-drawn style" (README.md) |
| format | "an `.excalidraw` JSON file, an open format" (README.md Features) |
| cli | "npx @excalidraw/cli render drawing.excalidraw --out drawing.png" (README.md Excalidraw CLI) |
| node | "node": ">=18.0.0" (package.json engines) |
| license | "MIT License" (LICENSE) |

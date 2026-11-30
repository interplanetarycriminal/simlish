# Tweakpane

Use for adding a compact on-page panel that tunes numbers, colors, points and toggles of a creative-coding sketch or 3D scene while it runs, monitors live values and saves presets as JSON.

> #122 · Visual direction and spatial production · Source G (visual and spatial production) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/cocopon/tweakpane)
- Verified 2026-11-28 against default branch `main` at [`50a18c3dba67`](https://github.com/cocopon/tweakpane/commit/50a18c3dba67cb78431d7248dbe4d5a76336885a).
- GitHub reports archive state **false** and a repository push at `2026-03-15T08:28:50Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V11 user-supplied collection (sketch, scan, style, animate, premiere). Author and original post URL not supplied.

- [README.md](https://github.com/cocopon/tweakpane/blob/50a18c3dba67cb78431d7248dbe4d5a76336885a/README.md)
- [package.json](https://github.com/cocopon/tweakpane/blob/50a18c3dba67cb78431d7248dbe4d5a76336885a/packages/tweakpane/package.json)
- [LICENSE.txt](https://github.com/cocopon/tweakpane/blob/50a18c3dba67cb78431d7248dbe4d5a76336885a/LICENSE.txt)
- [getting-started](https://tweakpane.github.io/docs/getting-started/)
- [misc](https://tweakpane.github.io/docs/misc/)
- [monitor-bindings](https://tweakpane.github.io/docs/monitor-bindings/)
- [plugins](https://tweakpane.github.io/docs/plugins/)

## Runtime, hardware and setup

- **Type** library. Primary language TypeScript.
- **Platforms** Browser.
- **Runtime** Browser ES modules: tweakpane 4.0.5 ("type": "module", no runtime dependencies). Use 3.x for CommonJS. @tweakpane/core as a dev dependency for TypeScript types.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Create a pane with new Pane() and bind object properties with pane.addBinding(PARAMS, 'key'); organize controls with folders, tabs, buttons and separators; set a monitor's interval in milliseconds (default 200); apply a theme or plugins.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm install --save tweakpane
npm install --save-dev @tweakpane/core   # TypeScript types
# or from a CDN:
# import {Pane} from 'https://cdn.jsdelivr.net/npm/tweakpane@4.0.5/dist/tweakpane.min.js';
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Plain JS objects whose number, string, boolean, color and 2D/3D/4D point properties are bound, Saved pane state JSON for importState() |
| Output | On-page control panel that writes changes back to the bound object, Read-only monitors of live values, Pane state JSON from exportState() |
| Primary | Frontend implementation |
| Supporting | Prototyping |

Skip when the controls are part of the shipped product's interface and must follow its design system; Tweakpane is a compact developer pane with its own look, themable but not a component library. Consider the existing project toolchain. Complementary tools include [three-js](three-js.md).

No native integration with catalogue peers is asserted. It binds to any JS object, so tuning three.js parameters in the page is a proposed handoff.

- It does not detect changes made to bound values in code; call refresh() or use monitors.
- Version 4 is ES modules only, so CommonJS projects need 3.x. The last push was 2026-03-15.

## Craft notes

- Bindings cover Number, String, Boolean, Color and Point 2D/3D/4D, and read-only monitors poll at a 200 ms default interval that each monitor can change.
- exportState() and importState() round-trip the whole pane as JSON, which makes presets and before-and-after comparisons of tuned values easy to save.
- Tweakpane does not watch bound objects: values changed by code only show after refresh(), so call it after programmatic changes such as loading a preset from your own code.
- Dependency-free and extensible: the official Essentials and Camerakit plugins add more blade types and camera-flavoured controls, and the README links a Figma design kit for building your own plugin.

## Examples

1. **Independent** Bind a sketch's particle count, speed and palette color to a Pane, tune them live, then call exportState() to save the preset.
2. **Combined** Proposed handoff: bind a three.js scene's light intensity, fog color and camera position to Tweakpane while art-directing, then hard-code the exported values for production.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- No network calls; loading from the jsDelivr CDN trusts that CDN, so pin the version or self-host the file.
- No external service in the documented workflow.

**Software license** MIT.

**Commercial use** MIT: commercial use is allowed with the copyright notice kept.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "Tweakpane is a compact pane library for fine-tuning parameters and monitoring value changes, inspired by dat.GUI." (README.md) |
| installation | "$ npm install --save tweakpane" (tweakpane.github.io/docs/getting-started) |
| runtime_requirements | "From version 4, Tweakpane has been migrated to ES modules." (README.md) |
| version | "version": "4.0.5" (packages/tweakpane/package.json) |
| license | "MIT License. See `LICENSE.txt` for more information." (README.md) |
| hardware | Not stated in README.md. |
| model_license | Not applicable; no model. |
| inputs | "Number, String, Boolean, Color, Point 2D/3D/4D" (README.md Bindings) |
| outputs | "Tweakpane can import/export a blade state with `exportState()`." (tweakpane.github.io/docs/misc) |
| refresh | "By default, Tweakpane doesn't detect changes of bound parameters." (tweakpane.github.io/docs/misc) |
| monitor_interval | "The default value is 200(ms)." (tweakpane.github.io/docs/monitor-bindings) |

# tunepanel

A compact, accessible live parameter pane for browser scenes, plus a frozen-preset contract so production renders read approved values, not the editor UI.

It stands in for **[Tweakpane](../../docs/repositories/tweakpane.md)**. This is original code written from the idea of a dependency-free tuning pane and from the catalogue's workflow ("bind scene parameters, bounded visual adjustments, versioned JSON preset; freeze presets for deterministic renders"). No upstream code was read or copied.

## What it does

Three files, no dependencies:

| File | Runs in | Role |
| --- | --- | --- |
| `tunepanel.js` | browser (ES module) | `mount(target, spec, options)` draws the pane from a parameter spec and binds it to a plain object |
| `preset.mjs` | browser and Node | Canonical JSON, spec hash, clamp and snap, `freeze`, `validate`, `applyPreset`, `diffPresets` |
| `tunepanel.mjs` | Node | CLI: `freeze`, `validate`, `diff`, `panel` |

### The parameter spec

A spec is plain JSON. Parameters have a unique `key`; folders, buttons, monitors and separators are layout only.

| Type | Fields | Control | Legal values |
| --- | --- | --- | --- |
| `number` | `min`, `max`, `step` (0 means continuous), `unit`, `log`, `default` | range slider plus number field; log sliders use 1000 positions on a log scale | finite, inside `[min, max]`, on the grid `min + k * step` |
| `boolean` | `default` | checkbox | `true` or `false` |
| `color` | `default` | color swatch plus hex text field | lowercase `#rrggbb` (input `#abc` and `ABC` are accepted and normalized) |
| `select` | `options` (values, or `{ value, label }`) | `select` | one of the option values, with its original type |
| `text` | `maxLength` | text field | a string no longer than `maxLength` characters |
| `vec2`, `vec3` | per axis `x`, `y`, `z`: `{ min, max, step }`, or shared `min`, `max`, `step` | one number field per axis in a labeled group | `{ x, y[, z] }`, each axis inside its own bounds and grid |
| `folder` | `label`, `items`, `expanded` | `details` and `summary` | |
| `button` | `id`, `label` | `button`, emits a `button` event | |
| `monitor` | `key`, `label`, `unit`, `digits`, `graph`, `history`, `min`, `max` | `output`, with an SVG sparkline when `graph` is true | read-only, not part of presets |
| `separator` | | `hr` | |

`checkSpec` refuses duplicate keys, numbers without finite `min < max`, log scales from 0 or below, empty selects and invalid defaults.

### The pane

```js
import { mount } from './kit/tunepanel/tunepanel.js';
const params = {};                                     // the bound object your scene reads
const pane = mount(document.body, spec, { object: params, float: true, monitors: stats });
pane.on('change', ({ key, value, previous, source }) => render(params));
pane.on('button', ({ id }) => { /* ... */ });
pane.set({ size: 1e6 });                               // clamped to max, snapped to step
const preset = await pane.exportPreset({ name: 'hero shot' });
await pane.importPreset(preset);                       // validated first; refused with PresetError if bad
pane.dispose();                                        // removes the DOM, every listener and the monitor timer
```

| API | Does |
| --- | --- |
| `get()` | A copy of the current values |
| `set(partial)` | Clamps and snaps, writes the bound object, updates the controls, emits `change` for values that changed. Unknown keys and wrong types throw `PresetError` and nothing is applied |
| `on('change' \| 'button', fn)` | Subscribes; returns an unsubscribe function. `off(type, fn)` also works |
| `monitor(key, value)` | Pushes a value to a monitor. With `options.monitors` (an object), monitors poll it every `monitorInterval` ms (default 250) |
| `refresh()` | Re-reads the bound object after scene code changed it directly |
| `exportPreset(meta)` | `freeze(spec, values, meta)` in the browser |
| `importPreset(preset)` | `validate`, then `set` |
| `dispose()` | Aborts every listener through one `AbortController`, clears the timer and handlers, removes the pane and, for the last pane, its stylesheet. Later calls to `set` throw |

Options: `object`, `title`, `float` (fixed top right), `theme` (`auto`, `light`, `dark`), `expanded`, `monitors`, `monitorInterval`, `onChange`, `presetTools` (adds Export and Import buttons with a status line).

Accessibility and look: real form controls, each with a `label` or `aria-label` (the number field beside a slider is "Size value", vec axes are "Offset x"); native keyboard behavior (arrows step sliders by `step`, Tab order follows the spec); a 2 px `:focus-visible` outline; transitions removed under `prefers-reduced-motion: reduce`; light and dark themes through CSS custom properties (`--tp-bg`, `--tp-fg`, `--tp-muted`, `--tp-border`, `--tp-field`, `--tp-accent`, `--tp-focus`, `--tp-graph`, `--tp-width`), following `prefers-color-scheme` when `theme` is `auto`. Typed values that cannot be read (for example `zz` in a hex field) are not applied and the field shows the last good value again.

### The preset contract

```json
{
  "format": "kit.tunepanel/1",
  "meta": { "name": "A" },
  "sha256": "d03ce2c5…",
  "spec_hash": "a7a8bf6f…",
  "values": { "angle": 42.5, "color": "#2a9d8f", "offset": { "x": 12, "y": -8 } }
}
```

- **Canonical JSON**: keys sorted by UTF-16 code unit, numbers rounded to 15 significant digits (`0.1 + 0.2` is `0.3`), `-0` is `0`, NaN and Infinity refused. `serialize` writes the same order indented, so files are byte-stable too.
- **`spec_hash`**: SHA-256 of the canonical value contract only (keys, types, bounds, steps, log flag, option values, axes, `maxLength`). Renaming a label, moving a folder or changing a unit keeps old presets valid; changing a bound does not.
- **`sha256`**: SHA-256 of the canonical body (`format`, `spec_hash`, `values`, `meta`), so any edit after freezing is detected.
- **Hashing**: `node:crypto` in Node, Web Crypto in the browser, and a pure-JS SHA-256 when neither exists (for example a page on a plain-http LAN address). All three give the same hex.
- **`freeze(spec, values, meta)`** fills missing keys from defaults, clamps and snaps, and refuses unknown keys and wrong types. It adds no timestamps, so the same input always gives the same bytes.
- **`validate(spec, preset)`** is strict and repairs nothing. Error codes: `format`, `spec-hash`, `sha256`, `unknown-key`, `missing-key`, `type`, `out-of-bounds`, `off-step`, `option`.
- **`applyPreset(spec, preset, defaults, { fallback })`** is the production path with no UI: spec defaults, then your defaults, then the validated preset values. An invalid preset throws `PresetError`, or with `fallback: true` returns the defaults and calls `onError`.

## Usage

```sh
node kit/tunepanel/tunepanel.mjs freeze spec.json values.json --out presets/hero.json --meta name=hero --meta approved_by=Sam
node kit/tunepanel/tunepanel.mjs validate spec.json presets/hero.json          # exit 0 valid, 1 invalid
node kit/tunepanel/tunepanel.mjs diff presets/hero.json presets/hero-v2.json   # exit 0 same values, 1 different
node kit/tunepanel/tunepanel.mjs panel spec.json --page scene/index.html?mode=edit --out scene/index.tune.html
```

`freeze` prints each value it had to adjust (`adjusted size: 500 -> 80`) on stderr. `diff --json` and `validate --json` print machine-readable results; `diff` also checks each file's `sha256` without needing the spec.

`panel` writes a live-tuning page: the scene in a full-window iframe and the pane floating over it, with Export and Import buttons. The scene page keeps its own parameter object and exposes it as `window.sceneParams` and a redraw function as `window.sceneRender` (rename with `--global` and `--render`). Serve a folder that contains both the page and `kit/tunepanel/` over http (for example the repo root); the scene must be same-origin with the page.

The production scene does not load the pane at all:

```js
import { applyPreset } from './kit/tunepanel/preset.mjs';
const values = await applyPreset(spec, await (await fetch('presets/hero.json')).json());
render(values);
```

## Outputs

- A preset file per `freeze`, in the canonical indented form.
- A tuning page per `panel`.
- Nothing else; the pane itself writes nothing to disk (Export downloads through the browser).

## What it does not do, compared with Tweakpane

- No plugin system, no tabs, no blade API and no interval, list-of-monitors or multiline monitor bindings.
- No 2D point picker pad, color picker popup with alpha, or 4D points. Colors are opaque `#rrggbb`; vectors are number fields only.
- Values are flat (one key per parameter). Tweakpane binds to arbitrary nested object properties.
- Change events fire on every slider movement; there is no separate "drag finished" flag.
- The pane does not watch the bound object; call `refresh()` after changing it from scene code.
- Monitors take numbers; the graph is a simple min-max sparkline without axes.
- Pane state (which folders are open) is not saved; presets carry values only, by design.
- `serialize` and `canonical` round numbers to 15 significant digits, so a value that needs 16 or 17 digits is stored slightly rounded. Use a `step` to keep values exact.
- The fixed-position `float` layout is a simple corner pane; it does not drag or dock.

## Test

```sh
node kit/tunepanel/test.mjs
```

The test writes a spec, two value sets and a canvas 2D scene into `out/fixtures/`. The scene draws a ring of shapes whose color, background, count, size, angle, spread (log scale), shape, outline, offset (vec2) and caption come from the parameters. It has three modes: with the pane, with a frozen preset and no pane, and bare for the `panel` page. The test drives the pane in headless Chrome through [fixtures/lib/cdp.mjs](../../fixtures/lib/cdp.mjs) with real mouse, keyboard and text-input events, plants six bad presets, renders the scene from presets in fresh page loads, and writes `out/result.json`.

Result on 2026-11-28 (Chrome 158 headless with software rendering, Node 24): **pass, 51/51 checks**, about 7 s.

- The pane mounts one labeled control for each of the 10 parameters, and every control has an accessible name. Tab reaches the Angle slider with a 2 px solid focus outline.
- A mouse click at 90% of the Size slider set Size to 77 and changed the render; three ArrowRight presses moved Angle from 30 to 31.5 and one ArrowLeft to 31. Typed Count values 999, -5 and 7.6 became 40, 1 and 8; Offset x and y typed as 500 became 100 and 50 (each axis has its own bounds). A bad hex value reverted; `#ABC` became `#aabbcc`.
- Text contrast in the pane: labels 6.89:1 light and 7.74:1 dark, fields 16.70:1 and 11.96:1. Transitions go from 0.15 s to 0 s under reduced motion.
- `exportPreset` in the browser (Web Crypto) and `freeze` in Node (`node:crypto`) gave byte-identical canonical JSON and serialized files, sha256 `d03ce2c5017b9e17…`. The pure-JS SHA-256 matched `node:crypto` on 9 inputs, including block edges and Unicode.
- `validate`, the CLI and `importPreset` each caught all six planted presets with exactly their own code: out-of-bounds, unknown key, type error, spec hash mismatch, tampered value (sha256) and off-step. A tampered preset at runtime fell back to defaults.
- `applyPreset` on a page that never loads `tunepanel.js` gave exactly the frozen values, and its canvas matched the pane-mode render of the same values pixel for pixel.
- Determinism: two fresh loads of preset A gave byte-identical screenshots (11,435 bytes, sha256 `9a289ceace7dfd55…`); preset B, with Angle one 0.5 step higher, gave a different image (`0bf4d626a7027c25…`). `diff` reported only that one change.
- After `dispose`: no pane DOM and no stylesheet; input listeners on a kept slider went from 1 to 0 (`getEventListeners`); synthetic input and change events on the old controls reached neither `onChange` nor the bound object; the monitor stopped updating; `set` threw.
- The `panel` page bound the pane to the scene's object inside its iframe: typing 5 in Count re-rendered the scene with 5 shapes.
- `out/` is about 140 KB.

Two bugs were found by looking, then fixed:

- The log-scale slider stuck under the keyboard. One of its 1000 positions near 1 is a change of about 0.46%, which snapped back to the same 0.01 step, so ArrowRight did nothing. The first version of the check passed anyway because it only compared with the snapped value. The slider now moves one whole step when the position moves but the snapped value does not, and the check now requires 1 to become 1.01 and 100 presses to keep the slider position on the log scale (1 to 2 at position 651).
- In the first screenshots, the "deg" unit overflowed the pane edge and sliders with units were shorter than those without. Number rows now share one unit column sized to the longest unit.

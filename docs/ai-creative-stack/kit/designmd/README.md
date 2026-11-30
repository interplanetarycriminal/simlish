# designmd

Parses, lints, diffs and exports `DESIGN.md` files, and carries the same tokens into Three.js, Blender and GSAP so 3D and motion match the UI.

It stands in for **[DESIGN.md](../../docs/repositories/design-md.md)** (google-labs-code/design.md: the format spec plus its `lint`, `diff` and `export` CLI). This is original code written from the published format description. No upstream code was read or copied. The upstream CLI was run once, pinned, to compare findings (see [Cross-check](#cross-check-against-the-official-cli)).

## What it does

A `DESIGN.md` holds design tokens as YAML (front matter, or fenced ` ```yaml ` blocks under `##` sections) and the reasons for them as Markdown. One module, `designmd.mjs`, is both the CLI and an importable library.

| Command | What it does |
| --- | --- |
| `parse` | Front matter and interleaved YAML blocks (each top-level key once per document, as the spec requires), `##` sections with their prose, token groups flattened to dot paths (`colors.surface.raised`). YAML is read by our own small parser: maps, lists, flow `[..]` and `{..}`, quoted and plain scalars, comments, `\|` and `>` block scalars, duplicate-key errors. |
| `lint` | Structured JSON findings (`severity`, `rule`, `path`, `message`, and `value` where there is a number). Exit 1 when any error exists. |
| `diff` | Token-level added, removed and modified per group (authored values, so a changed reference counts), prose sections added, removed and changed, metadata changes, and `regression: true` when the after file has more errors or warnings. Exit 1 on a regression. |
| `export` | `css`, `tailwind3`, `tailwind4`, `dtcg`, and the gap upstream lacks: `three`, `blender`, `gsap`. |
| `from-tokens` | Builds a `DESIGN.md` from kit/tokenextract's `tokens.json` (or from our own `dtcg` export), so the chain page → tokens → DESIGN.md → lint → exports runs end to end. |

### Token references

`"{colors.primary}"` points at a token; `"{typography.h1.fontSize}"` at one property of a composite token. Chains resolve to the end. A cycle is reported at every token in it, with the cycle spelt out. A dangling reference is reported only where it is written, not again at every token that depends on it. A reference to a group (`{colors.surface}`) is an error. An unquoted `{colors.primary}` (which YAML reads as a map) is accepted as a reference, with a warning to quote it.

### Lint rules

| Rule | Severity | What it checks |
| --- | --- | --- |
| `broken-ref` | error | Reference to a token that does not exist, or to a group |
| `circular-ref` | error | Reference cycle, named at each member (`colors.loop-a -> colors.loop-b -> colors.loop-a`) |
| `invalid-color` | error | Not a CSS color. Reads hex (3, 4, 6, 8 digits), `rgb()`, `hsl()`, `hwb()`, the 148 named colors, `lab()`, `lch()`, `oklab()`, `oklch()`, `color(srgb …)`. An empty value gets a hint that an unquoted `#hex` starts a YAML comment. `color-mix()` and wide-gamut `color()` spaces are valid CSS but not converted, so they get the warning `unsupported-color` instead |
| `invalid-dimension`, `invalid-duration`, `invalid-easing`, `invalid-typography`, `invalid-motion` | error | Dimensions are number + `px`, `rem`, `em` (spacing may be a bare number, component sizes may be `%`); durations number + `ms` (or `s`); easings are CSS keywords, `cubic-bezier()` with x in 0..1, `steps()` or `linear()`; font weight 1..1000 |
| `type-mismatch` | error | A reference resolves to the wrong kind of value (a color slot pointing at a dimension) |
| `contrast-ratio` | error | WCAG 2.2 AA contrast for each component's `textColor` on `backgroundColor`, and for `on-X` on `X` color pairs. 4.5:1, or 3:1 when the component's typography is large (24 px, or 18.66 px at weight 700+). Variants such as `button-primary-hover` inherit a missing color from their base component. Translucent colors are composited (backgrounds over white). The ratio is in `value`, and every pair measured is listed in `metrics.contrast` |
| `near-duplicate-color` | warning | Two literal palette colors closer than CIEDE2000 2.0 (`--de`). Exact repeats get the note `duplicate-color` (info), since white used for several roles is normal |
| `off-scale-spacing` | warning | Spacing tokens and literal component padding off the inferred base unit. The base is the candidate (8, 6, 5, 4, 3, 2 px) covering the most spacing values, ties to the larger, needing 75%; half and quarter base are allowed below the base. `no-spacing-scale` when no base covers 75% |
| `type-scale` | warning | Non-monotonic sizes: `h1` > `h2` > … by level, and within one role `xl` > `lg` > `md` > `sm` > `xs` (`body-lg`, `body-md`) |
| `motion-duration-range` | warning | Durations outside 50 to 1000 ms (`--max-duration`), delays over 1000 ms |
| `reduced-motion` | warning | Motion tokens exist but no prose says what happens under `prefers-reduced-motion` |
| `missing-section` | warning or info | Warning when a token group exists without its section (colors → Colors, spacing → Layout, rounded → Shapes, motion → Motion, and so on) or when Overview is missing; info for the rest. `omitted:` (section or group names, or `{ section, reason }`) silences them |
| `section-order`, `duplicate-section` | warning, error | The spec's section order (aliases such as "Brand & Style", "Colors" and "Motion" accepted); unknown sections are kept and ignored |
| `duplicate-key`, `token-collision`, `yaml` | error | Key defined twice, a flat name colliding with a nested group, YAML syntax |
| `unknown-key`, `token-like-ignored` | warning | Top-level key within edit distance 2 of a known one (`colors` → `colors`), or an unknown key holding token-like values |
| `unknown-component-property` (and material, light, typography, motion) | warning | A property the group does not define |
| `missing-primary`, `missing-typography` | warning | Colors without `primary`, or colors without typography |
| `orphaned-token`, `token-summary` | info | Colors nothing references, and counts per group |

### Exports

| Format | Output |
| --- | --- |
| `css` | `:root` custom properties: `--color-*`, `--typography-<name>` (font shorthand) and its `-font-family`, `-font-size`, `-font-weight`, `-line-height`, `-letter-spacing`, `--rounded-*`, `--spacing-*`, `--motion-<name>-duration`, `-delay`, `-easing`, and `--component-<name>-<prop>`, with references kept as `var(--color-primary)`. Colors keep their authored form. A `prefers-reduced-motion: reduce` block sets every duration and delay to `0ms`. |
| `tailwind3` | `{ "theme": { "extend": … } }` with `colors` (nested groups kept), `fontFamily`, `fontSize` (with line height, letter spacing, weight), `borderRadius`, `spacing`, `transitionDuration`, `transitionTimingFunction`, `transitionDelay` |
| `tailwind4` | `@theme { … }` with `--color-*`, `--font-*`, `--text-*` (and `--line-height`, `--letter-spacing`, `--font-weight` modifiers), `--radius-*`, `--spacing-*`, `--ease-*`. Durations go in a separate `:root` block because v4 has no theme namespace for them |
| `dtcg` | W3C DTCG JSON in kit/tokenextract's shape: colors as `{ colorSpace, components, hex, alpha }`, dimensions and durations as `{ value, unit }`, `cubicBezier` arrays, `typography` and `transition` composites. Group names match tokenextract (`color`, `typography`, `space`, `radius`, `duration`, `easing`, `transition`). Values are resolved; the original reference is kept in `$extensions["kit.designmd"].ref`, and components in the root `$extensions` |
| `three` | `three-preset.json` and `three-materials.mjs` (see below) |
| `blender` | A Python script for `blender -b --python design_blender.py -- [--save out.blend]` |
| `gsap` | `motion.mjs`: `ease.<name>` functions, `duration.<name>` in seconds, `motion.<name>` with delay, `progress(token, elapsed)` and `prefersReducedMotion()`. GSAP takes a function as `ease`, so no plugins are needed |

**The 3D and motion gap.** The upstream CLI stops at web formats. Here, every valid color token becomes a material:

- **Colors** are converted from sRGB to linear with the exact IEC 61966-2-1 transfer function (`c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ^ 2.4`). They are set through `color.setRGB(r, g, b, THREE.LinearSRGBColorSpace)` in Three.js and as Principled BSDF Base Color in Blender, so the rendered color is the token under each renderer's color management.
- **Materials:** `three-materials.mjs` exports `materialParams` (plain objects), `createMaterials(THREE)` (MeshStandardMaterial, or MeshPhysicalMaterial when a physical-only property such as clearcoat is set) and `createLightRig(THREE)` (a Group of DirectionalLights aimed at the origin).
- **Motion:** the module also exports `ease`, `duration`, `motion` and `progress` for an animation loop.
- **Shared easing code:** the Three.js and GSAP modules embed the same cubic Bezier evaluator source (Newton steps with a bisection fallback), so UI and 3D motion follow one curve.

### Extension groups: `materials` and `lighting`

These two top-level groups are our documented extension. The upstream CLI warns that it does not know them (it does not read them), and they are optional: without them every color role gets `roughness 0.5, metalness 0` and the light rig below.

```yaml
materials:
  default: { roughness: 0.55, metalness: 0 }        # applies to every color role
  primary: { roughness: 0.35, clearcoat: 0.6, clearcoatRoughness: 0.15 }   # overrides colors.primary's material
  glow:                                              # a new material needs a color
    color: "{colors.tertiary}"
    emissive: "{colors.tertiary}"
    emissiveIntensity: 2.5
lighting:
  key:  { temperature: 5600K, intensity: 3, azimuth: 40deg, elevation: 35deg }
  fill: { temperature: 7500K, intensity: 0.8, azimuth: -55deg, elevation: 10deg }
  rim:  { color: "{colors.accent}", intensity: 2, azimuth: 170deg, elevation: 45deg }
```

| Group | Properties |
| --- | --- |
| `materials.<role or name>` | `color`, `emissive` (colors or references); `roughness`, `metalness`, `clearcoat`, `clearcoatRoughness`, `transmission`, `sheen`, `iridescence`, `specularIntensity`, `opacity` (0..1); `emissiveIntensity` (≥ 0); `ior` (1..2.333) |
| `lighting.<name>` | `color` or `temperature` (1667 to 25000 K; Planckian locus from the Kim et al. cubic fits, converted to linear sRGB and normalized to a peak of 1), `intensity` (≥ 0), `azimuth` (0 = in front of the subject towards the camera, positive towards camera right), `elevation`, `distance` (default 10), `type: ambient` |

The default rig is key 5600 K at 3 (azimuth 45°, elevation 35°), fill 6500 K at 1 (−60°, 15°), rim 7000 K at 2 (165°, 50°). Intensity is a relative number used as is for Three.js `DirectionalLight.intensity` and Blender Sun strength; set exposure per renderer. Three.js uses y up and +z towards the camera; Blender gets the same rig with z up and the camera on −y.

## Usage

```sh
node kit/designmd/designmd.mjs lint DESIGN.md [--out report.json] [--de 2.0] [--max-duration 1000]
node kit/designmd/designmd.mjs diff DESIGN.md DESIGN-v2.md [--out diff.json]
node kit/designmd/designmd.mjs export DESIGN.md --format css|tailwind3|tailwind4|dtcg|three|blender|gsap [--out file-or-dir]
node kit/designmd/designmd.mjs from-tokens tokens.json [--out DESIGN.md] [--name "Name"]
node kit/designmd/designmd.mjs parse DESIGN.md
```

Any input may be `-` for stdin. Without `--out`, output goes to stdout (for `three`, the JSON preset; give `--out <dir>` for both files). Exit codes: `lint` 1 on errors, `diff` 1 on a regression, `export` 1 on an unknown format, and 2 on unreadable input or bad usage. `export` skips unresolved tokens and names them on stderr.

As a library:

```js
import { lint, diff, buildModel, exportCss, exportThree, fromTokens, parseColor, srgbToLinear } from './kit/designmd/designmd.mjs';
const { findings, summary, metrics } = lint(readFileSync('DESIGN.md', 'utf8'));
```

The full chain from a page:

```sh
node kit/tokenextract/tokenextract.mjs page.html --out out/extract
node kit/designmd/designmd.mjs from-tokens out/extract/tokens.json --out DESIGN.md --name "My system"
node kit/designmd/designmd.mjs lint DESIGN.md
node kit/designmd/designmd.mjs export DESIGN.md --format three --out out/three
```

`from-tokens` keeps tokenextract's names and nesting (`colors.brand.brand-1`, `spacing.space-3`, `motion.transition-1`). It adds `primary` (the first brand color), `background` and `on-background` (from the measured roles), `on-primary` (the neutral with the best contrast on primary) and `button-primary` and `page` components. Shadows and breakpoints have no DESIGN.md token group, so they go into the Elevation and Layout prose. The identity, voice and rules sections are left marked "to fill in".

## Outputs

- `lint`: `{ findings, summary: { errors, warnings, infos }, metrics: { tokens, spacingBase, contrast, typeScale, sections } }`.
- `diff`: `{ tokens: { <group>: { added, removed, modified } }, meta, prose: { added, removed, changed }, findings: { before, after, delta }, regression }`.
- `export`: the files in the table above.

## What it does not do, compared with DESIGN.md

- No `spec` command, and no external `@path#fragment` reference checks in prose (upstream's `broken-ref` covers those).
- The YAML reader is a subset: no anchors, aliases, tags, multi-line flow collections or multi-document streams. Files that use them should be simplified, or parsed elsewhere.
- `color-mix()`, `display-p3` and other wide-gamut `color()` spaces are accepted as valid but not converted, so they are skipped by contrast, near-duplicate and 3D export. Out-of-gamut `oklch` and `lab` colors are clipped to sRGB.
- Contrast is judged per declared pair only, never on a rendered page (kit/designlint does that). Translucent backgrounds are composited over white.
- Severity choices differ on purpose: failing contrast is an error here (a Floor failure in this catalogue's [quality gates](../../QUALITY_GATES.md)) but a warning upstream; orphaned colors are info here, a warning upstream.
- `diff` compares authored values. A change to a referenced token does not mark the components that use it as modified.
- The `materials` and `lighting` groups are our extension, not part of the spec. Other DESIGN.md tools ignore them. Light intensities are relative, not calibrated photometric units.
- Exports are generated by our code only: Tailwind output was checked for structure, not compiled by Tailwind.

## Cross-check against the official CLI

`crosscheck.mjs` ran `npx -y -p @google/design.md@0.4.0 designmd lint` once inside `out/` on both test fixtures, on 2026-11-28. That is the only network use apart from the Three.js CDN. The upstream findings and the comparison are saved in [crosscheck.json](crosscheck.json), and the test copies them into `out/result.json`. Matching needs both the same subject (the message means the same as our rule) and the same token or component path.

| Fixture | Official CLI 0.4.0 | Ours |
| --- | --- | --- |
| clean | 0 errors, 3 warnings, 1 info | 0 errors, 0 warnings, 6 infos |
| broken | 3 errors, 6 warnings, 1 info (exit 1) | 7 errors, 8 warnings, 5 infos (exit 1) |

- **Both flag** (5 of our 15 planted problems): the dangling `{colors.brand-blue}`, the empty `colors.ink`, the white-on-`#777777` button (both measure **4.48:1**; error here, warning there), the out-of-order Layout section, and `colours` as a typo of `colors`.
- **Only ours** (10): both circular references (upstream reported nothing for `loop-a` and `loop-b`), the bad duration `fast`, the 2500 ms duration, the missing reduced-motion note, the near-duplicate `primary-alt`, the off-scale 13 px, the `h3` larger than `h2`, the missing Typography section, and the out-of-range material roughness. Most motion findings are missed upstream because 0.4.0 does not recognize the spec's own `motion` group: it warns that `motion` "is not a recognized schema key … will be silently ignored by export commands".
- **Only upstream**: orphaned colors as warnings (`surface.sunken` on the clean file, `primary-alt` on the broken one; ours are infos), the unknown `motion` and `lighting` groups, a second warning on `colours`, and `card`'s `{colors.ink}` as an unresolved reference. Ours reports the empty `colors.ink` once, at its source, and does not repeat it at the tokens that use it.

## Test

```sh
node kit/designmd/test.mjs
```

The test writes three fixtures into `out/fixtures/`:

- **`clean.md`** ("Harbour"). Colors in hex, `rgb()`, `hsl()`, a named color and `oklch()`, with a nested group. Eight type styles, radii, a 4 px spacing scale and five motion tokens (three Motion objects, one easing and one duration). Six components. All ten spec sections plus Materials and Lighting sections, whose tokens are in interleaved ` ```yaml ` blocks.
- **`broken.md`**, with 15 planted problems: a dangling reference, a two-token cycle, white on `#777777`, an off-scale 13 px, a near-duplicate `#1E6B85` next to `#1D6A84`, the bad duration `fast`, a 2500 ms duration, an `h3` larger than `h2`, no reduced-motion note, an unquoted `#17201E` that YAML reads as a comment, roughness 1.4, a missing Typography section, `colors:`, and Layout out of order.
- **`clean-v2.md`**, which adds a color, removes a radius, changes a spacing step, a motion duration and two components, and edits the Overview.

The test then:

- Lints all three.
- Diffs clean against v2 and against broken.
- Writes every export.
- Loads the CSS and the Three.js and GSAP modules in headless Chrome through [fixtures/lib/cdp.mjs](../../fixtures/lib/cdp.mjs), with Three.js r187 from the CDN.
- Runs the Blender script headless, saves a `.blend` and reads it back in a second Blender process.
- Round-trips a hand-written `tokens.json` in tokenextract's shape.
- Runs the whole chain on a small page through kit/tokenextract.

It writes `out/result.json`.

Result on 2026-11-28 (Windows 11, Node 24, Chrome 158 headless with software WebGL, Three.js r187, Blender 5.2.2 LTS on CPU): **pass, 65/65 checks** in 9.2 s through `python kit/run-tests.py designmd`.

**Color, YAML and easing units**
- `#808080` → **0.2158605**. Linear back to sRGB inverts within 3.0e-8; the leftover is the standard's own gap where its two pieces meet at 0.04045.
- CIEDE2000 gives 2.0425 and 31.9030 on two published Sharma pairs.
- `oklch(62.796% 0.25768 29.2339)` → (1.0000, 0.0001, 0.0000).
- White on `#777777` → 4.4781:1.
- 3000 K → (1, 0.478, 0.154) linear; 6500 K → (1, 0.943, 0.992).
- The CSS `ease` curve at 0.5 → 0.8024034.

**Lint**
- Clean: 0 errors, 0 warnings, exit 0. Spacing base inferred as 4 px. Nine contrast pairs measured and passing: button-primary 6.09, button-primary-hover 8.14 (text inherited), button-tertiary 5.23, card 16.64, chip 6.57, page 15.05, on-primary 6.09, on-secondary 9.28, on-tertiary 5.23.
- Broken: exactly the 15 planted problems at the expected paths (7 errors, 8 warnings) and nothing else, exit 1. Contrast value 4.48.
- The upstream README's Heritage example: 0 errors.
- A key repeated across front matter and a YAML block: error.

**Diff**
- v2: exactly `colors +info`, `rounded −full`, `spacing ~2xl`, `motion ~standard`, `components ~card ~chip`, and prose changed in Overview only. No regression, exit 0.
- Clean to broken: regression, +7 errors and +8 warnings, exit 1.

**Chrome**
- All 95 CSS custom properties compute to the token values, including `var()` component references.
- All 11 color tokens agree with Chrome's own parsing within 1/255, and all 148 named colors match exactly.
- Under emulated `prefers-reduced-motion: reduce`, durations compute to `0ms` and `prefersReducedMotion()` is true.

**Three.js**
- 12 materials (11 color roles plus `glow`) have the expected linear colors within 1e-6.
- `primary` is a MeshPhysicalMaterial with clearcoat 0.6; the others are MeshStandardMaterial at roughness 0.55 from `materials.default`.
- Three.js's own decoding of each hex agrees with our transfer function within 1e-6.
- Light colors: key 5600 K = (1, 0.860, 0.779), fill 7500 K = (0.828, 0.842, 1), and rim the accent color.
- All 12 spheres render lit (`out/render.png`).

**Easing**
- Our cubic Bezier matches Chrome's Web Animations timing at 20 points (4 easings, 5 points each), with a maximum difference of **4.4e-6**.
- The GSAP and Three.js modules give identical values.

**Blender**
- 12 Principled BSDF materials, named by role, read back from the saved file.
- Base colors equal the linear values within **2.6e-8**.
- Coat 0.6 on primary, emission 2.5 on glow.
- Three Sun lamps at the rig intensities, each aimed at the origin (dot product 1.00000).

**From-tokens and the chain**
- `tokens.json` → DESIGN.md (0 errors, 0 warnings) → `dtcg` gives back every color, typography, space, radius, duration, easing and transition token at the same path.
- A second pass is a fixed point.
- The chain page → tokenextract → from-tokens → lint gives 0 errors, with `primary` = the page's `#2363cf` button blue. Its one warning is real: tokenextract kept `#fbfcff` and `#ffffff` apart (CIEDE2000 1.63, under our 2.0 lint threshold but over its 1.5 merge threshold).

`out/` is about 270 KB.

Found by looking, then fixed:

- **Spacing base.** The first version took the largest base unit that covered 75% of spacing values. Laying out the clean fixture by hand showed that a 4, 8, 12, 16, 24, 32, 48 px scale would come out as base 8 and flag 12 px. The base is now the unit that covers the most values. This was caught before the first test run.
- **Cross-check matching.** `crosscheck.mjs` first matched findings by path alone, which counted upstream's "unknown motion group" and "orphaned primary-alt" warnings as agreement with our motion and near-duplicate findings. It now needs the same subject as well.

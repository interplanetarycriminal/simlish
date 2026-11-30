# DESIGN.md

Use for writing a project's visual identity as one DESIGN.md file (YAML tokens plus prose rationale) that coding agents read, and for linting, diffing and exporting it to Tailwind or W3C DTCG tokens.

> #123 · Visual direction and spatial production · Source G (visual and spatial production) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/google-labs-code/design.md)
- Verified 2026-11-28 against default branch `main` at [`db977b3c1d1f`](https://github.com/google-labs-code/design.md/commit/db977b3c1d1f309269f43d5d17ae828d54bd6ae3).
- GitHub reports archive state **false** and a repository push at `2026-11-18T02:55:33Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V11 user-supplied collection (sketch, scan, style, animate, premiere). Author and original post URL not supplied.

- [README.md](https://github.com/google-labs-code/design.md/blob/db977b3c1d1f309269f43d5d17ae828d54bd6ae3/README.md)
- [PHILOSOPHY.md](https://github.com/google-labs-code/design.md/blob/db977b3c1d1f309269f43d5d17ae828d54bd6ae3/PHILOSOPHY.md)
- [package.json](https://github.com/google-labs-code/design.md/blob/db977b3c1d1f309269f43d5d17ae828d54bd6ae3/packages/cli/package.json)
- [spec.md](https://github.com/google-labs-code/design.md/blob/db977b3c1d1f309269f43d5d17ae828d54bd6ae3/docs/spec.md)
- [LICENSE](https://github.com/google-labs-code/design.md/blob/db977b3c1d1f309269f43d5d17ae828d54bd6ae3/LICENSE)

## Runtime, hardware and setup

- **Type** format specification and CLI. Primary language TypeScript.
- **Platforms** Unverified.
- **Runtime** Node.js 18 or later (engines >=18.0.0) for the @google/design.md 0.4.1 CLI. The format itself is plain Markdown with YAML.
- **Execution** local.
- **Agent paths** Generic coding agent via project files, Google Stitch. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Tokens sit in YAML front matter or fenced yaml blocks (colors, typography, rounded, spacing, motion, components; version is currently "alpha"). ## sections follow a fixed order from Overview to Do's and Don'ts and may be omitted or declared under omitted:. CLI commands: lint, diff, export (--format json-tailwind, css-tailwind, tailwind or dtcg) and spec (--rules, --rules-only); output defaults to JSON.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm install @google/design.md
# or run directly from the public npm registry:
npx @google/design.md lint DESIGN.md
# Windows/PowerShell (the .md bin name collides with the Markdown file association):
npx -p @google/design.md designmd lint DESIGN.md
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | DESIGN.md file (path, or - for stdin), Two DESIGN.md versions for diff |
| Output | Lint findings JSON with error, warning and info severities, Token-level and prose diff JSON with a regression flag, Tailwind v3 theme.extend JSON, Tailwind v4 @theme CSS block, W3C DTCG tokens.json, The specification as Markdown or JSON for agent prompts |
| Primary | Specification |
| Supporting | Design critique, Creative direction, Frontend implementation |

Skip if your design tokens already have a maintained source of truth (for example Figma variables or a DTCG file) that agents read directly; a DESIGN.md would become a second authority. Consider the existing project toolchain. Complementary tools include [awesome-design-md](awesome-design-md.md), [designlang](designlang.md), [unslop](unslop.md).

awesome-design-md files follow the Google Stitch DESIGN.md format, and designlang emits DESIGN.md files and checks UI against one, so this CLI's lint and diff are a proposed check on both. The repository homepage is the Google Stitch specification page.

- The format is alpha: the README says to "Expect changes to the format as it matures."
- Component tokens accept only backgroundColor, textColor, typography, rounded, padding, size, height and width, so richer component states must live in prose or external @-references.

## Craft notes

- Two layers with different jobs: tokens give exact values and prose says why they exist and how to apply them. PHILOSOPHY.md calls the prose "the most vital part" and says token values "serve as context and are not rendering instructions", while the README calls tokens "the normative values", so write both with care.
- lint runs eleven rules, including broken token references, a missing primary color, WCAG AA contrast on component color pairs and orphaned tokens, and exits 1 on errors, so it can gate CI.
- diff compares two versions at token and prose level and exits 1 on regression; export turns the same file into Tailwind v3 JSON, a Tailwind v4 @theme block or W3C DTCG tokens, so one file stays the authority.
- PHILOSOPHY.md argues for specific references over adjectives: "Adjectives describe a region. A specific reference describes a point."

## Examples

1. **Independent** Write a DESIGN.md for your product, run npx @google/design.md lint DESIGN.md, fix contrast and broken-reference findings, then export --format css-tailwind to theme.css.
2. **Combined** Proposed handoff: run designlang on your own site to draft a DESIGN.md, lint and diff it with the @google/design.md CLI, and compare its structure with an awesome-design-md reference file.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Agents treat a DESIGN.md as instructions; review a file before placing it in a project.
- npx always resolves from the public npm registry; ENOVERSIONS usually means a custom registry or mirror. Pin the version in package.json for CI.
- The repository's .agents/skills folder holds maintainer development skills (agent-dx-cli-scale, ink, tdd, typed-service-contracts), not a DESIGN.md authoring skill.
- The README says the project is not eligible for Google's open-source vulnerability rewards programme.
- lint, diff and export run locally; no network calls are documented beyond installing the package.

**Software license** Apache-2.0.

**Commercial use** Apache-2.0 allows commercial use, modification and distribution with license and notice obligations and an express patent grant. It covers the specification and CLI only; brand names, logos and fonts described in your own DESIGN.md keep their own rights.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "A format specification for describing a visual identity to coding agents." (README.md) |
| installation | "npm install @google/design.md" (README.md CLI Reference) |
| runtime_requirements | "engines": {"node": ">=18.0.0"} (packages/cli/package.json) |
| license | Apache-2.0 per the repository LICENSE; packages/cli/package.json has no license field. |
| hardware | Not stated in README.md. |
| model_license | Not applicable; no model. |
| inputs | "All commands accept a file path or `-` for stdin." (README.md CLI Reference) |
| outputs | "Output defaults to JSON." (README.md CLI Reference) |
| status | "The DESIGN.md format is at version `alpha`." (README.md Status) |
| lint_exit | "Exit code `1` if errors are found, `0` otherwise." (README.md lint) |
| philosophy | "The prose is the most vital part of the specification." (PHILOSOPHY.md) |
| windows | "Run the dot-free `designmd` alias instead" (README.md Installation) |

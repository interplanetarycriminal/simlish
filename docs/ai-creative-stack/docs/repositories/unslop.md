# unslop

Use to audit an existing interface for AI-looking defaults, agree a product-specific direction, then fix it in nine ordered passes without changing features or content.

> #131 · Creative direction and design intelligence · Source N (draw to post, V13) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/heydamir/unslop)
- Verified 2026-11-30 against default branch `main` at [`620163eedb35`](https://github.com/heydamir/unslop/commit/620163eedb3529d9cd23a3994ed8d287d06f760d).
- GitHub reports archive state **false** and a repository push at `2026-11-15T00:55:20Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the draw-to-post collection (V13): 15 listed, 7 new, eight already present. The post URL and author were not supplied.

- [README.md](https://github.com/heydamir/unslop/blob/620163eedb3529d9cd23a3994ed8d287d06f760d/README.md)
- [LICENSE](https://github.com/heydamir/unslop/blob/620163eedb3529d9cd23a3994ed8d287d06f760d/LICENSE)
- [SKILL.md](https://github.com/heydamir/unslop/blob/620163eedb3529d9cd23a3994ed8d287d06f760d/skills/unslop/SKILL.md)
- [visuals.md](https://github.com/heydamir/unslop/blob/620163eedb3529d9cd23a3994ed8d287d06f760d/skills/unslop/references/visuals.md)
- [snapshot.mjs](https://github.com/heydamir/unslop/blob/620163eedb3529d9cd23a3994ed8d287d06f760d/skills/unslop/scripts/snapshot.mjs)

## Runtime, hardware and setup

- **Type** agent skill for UI audit and targeted redesign. Primary language JavaScript.
- **Platforms** Unverified.
- **Runtime** The skill folder alone covers audit and edits. Optional: Playwright with Chromium for snapshot.mjs and the story video, and ffmpeg for the story video.
- **Execution** local.
- **Agent paths** Claude Code, Codex, Google Antigravity. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Type /unslop with a target in Claude Code, or $unslop in Codex. The agent audits, writes a five-line direction and stops for your answer unless you said to just do it. Heavy slop runs the full nine passes; light slop runs polish mode that keeps the existing brand; no slop gets at most a few refinements. It renders the screen at most three times per run.
- **Credentials and services** None for the skill. Image generation goes through whichever image-service MCP server you connect (fal, Replicate, OpenAI images and Higgsfield are named), with that service's key.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
claude plugin install unslop --marketplace heydamir/unslop
# Codex
$skill-installer install https://github.com/heydamir/unslop/tree/main/skills/unslop
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Source files of one screen, A live URL saved with snapshot.mjs, or a screenshot rebuilt as one static HTML file, Optional right-to-left language context |
| Output | Audit list with locations, Direction in five lines, Edited screen in the project's own stack, Report with any image prompts, Optional square story video under 10 seconds (MP4) |
| Primary | Design critique, Frontend implementation |
| Supporting | Creative direction, Animation, Video composition |

Skip when the screen already follows a design system you own and only needs measured checks; a detector gives findings without proposing a new direction. Consider [impeccable](impeccable.md), [hallmark](hallmark.md), [taste-skill](taste-skill.md). Complementary tools include [design-md](design-md.md), [ffmpeg](ffmpeg.md), [lottie-web](lottie-web.md).

No native integration with catalogue peers is asserted. unslop proposes and edits; detectors such as Impeccable's or kit/designlint measure. Running one beside the other, with unslop reading the findings, is a proposed handoff. Use one editing reviewer per pass.

- Skip as an accessibility checker: the pinned README, SKILL.md and references do not mention reduced motion or screen readers, and the checklist covers contrast and a visible focus ring only.
- Skip when two redesign agents would edit the same files in the same pass; pick one reviewer.

## Craft notes

- The order matters: spacing, color, icons, copy, type, layout, details, visuals, motion. Copy comes before type because headline length decides size and place; visuals and motion come last because the screen has to work without them.
- It stops after the audit and the five-line direction and waits, since changing direction later means redoing everything. It also says to leave a good screen alone and to keep the product's features, content and section order.
- The story video is one story.html with three to five CSS steps, square, about 10 seconds. The result that ships is ordinary code without story classes. Treat the video as a presentation piece, not evidence of the redesign.

## Examples

1. **Independent** Run /unslop on one vibecoded dashboard, approve the written direction, then compare before and after screenshots at the same viewport sizes.
2. **Combined** Proposed handoff: run kit/designlint or Impeccable's detector first to list measurable findings, give unslop the approved findings plus the brand tokens, and rerun the detector after the patches.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- snapshot.mjs opens a live URL in Playwright Chromium and saves the page; story.mjs renders video with ffmpeg. Both run on your machine.
- It can offer to connect an image-generation MCP server. It says it shows the prompt and asks before every paid generation, but a connected server can spend money.
- Marketplace auto-update can be turned on for heydamir; pin the version if you need a stable review process.
- snapshot.mjs fetches whatever URL you give it, and the saved HTML stays in the project folder. Do not point it at a private staging site unless that is acceptable.
- Image prompts, and any images you attach, go to the connected generation service.

**Software license** CC BY 4.0 (LICENSE; skill metadata and CITATION.cff say CC-BY-4.0). Credit Damir Sokolovsky (@heydamir) and link to https://github.com/heydamir/unslop..

**Commercial use** CC BY 4.0 allows commercial use and adaptation if you give credit, link the source, indicate changes and link the license (LICENSE section 3). The README and SKILL.md say to keep the credit in any copy or adaptation, and the story video carries an unslop by @heydamir credit. The text speaks of the skill and its copies, not of the interfaces it helps you build; ask a lawyer before relying on that reading. CC BY on software is unusual.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| scope | "turns vibecoded, AI-looking UI into a designed interface" (README.md) |
| license | "CC BY 4.0" ... "as long as you credit Damir Sokolovsky" (README.md License) |
| credit_in_copies | "keep this credit in any copy or adaptation" (skills/unslop/SKILL.md) |
| wait_for_user | "wait for their answer before editing" (skills/unslop/SKILL.md Run it) |
| paid_generation | "asks before every paid generation" (README.md What it does) |
| agents | "a skill for Claude Code, Codex and Google Antigravity" (README.md) |

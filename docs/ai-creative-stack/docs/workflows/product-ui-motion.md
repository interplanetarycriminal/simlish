# Workflow 33: Product UI motion and redesign

Audit an existing interface, agree one direction, patch it in scoped passes without changing what the product does, add approved vector motion where it earns its place, and prove parity and accessibility before and after. The worked plan is one vibecoded dashboard screen with one animated state icon. It is a plan; nothing here has been run.

![One reviewer owns the redesign; parity, accessibility and playback are checked before and after the patch](../diagrams/product-ui-motion.svg)

## Objectives

- A baseline that existed before any edit: screenshots at fixed viewports, the list of user flows, and the test and lint results.
- One reviewer owns the redesign. One written direction is approved before editing.
- Patches are scoped and ordered. Features, content and section order stay unless the user asks for more.
- Any Lottie animation uses only features the player supports, plays in the renderer you ship, and has a reduced-motion path.
- Functional parity, keyboard operation, visible focus, contrast and reduced motion are checked on the result, with the same viewports as the baseline.
- Attribution is kept where a license requires it.

## Prerequisites

- **Authority.** The user authorizes edits to the screen and any external image generation. unslop can offer to connect an image service and says it asks before each paid generation; a connected service can still spend money. Private screens are not sent anywhere without approval.
- **Runtime.** An agent that runs the chosen skill: unslop lists Claude Code, Codex and Google Antigravity. Optional Playwright with Chromium and ffmpeg for a live-site snapshot and a story video. See the [unslop guide](../repositories/unslop.md).
- **A design contract.** A `DESIGN.md` or token set where one exists, linted with [kit/designmd](../../kit/designmd/README.md).
- **A test path.** The project's own tests and [kit/designlint](../../kit/designlint/README.md) for measured checks.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

Pick one editing reviewer. The detectors measure; the skills propose.

| | [unslop](../repositories/unslop.md) | [Impeccable](../repositories/impeccable.md) | [Hallmark](../repositories/hallmark.md) | [kit/designlint](../../kit/designlint/README.md) |
| --- | --- | --- | --- | --- |
| What it is | Agent skill: audit, direction, nine ordered passes | Skill and CLI with named verb commands and a detector | Skill with tiered gates and optional edit-time hooks | Our own deterministic rules on a rendered page |
| Method | Audit first, stop for approval, then spacing, color, icons, copy, type, layout, details, visuals, motion | 24 named commands; detector with 62 rules, JSON or SARIF | Floor, Reflex and Finish gates; lints at eight widths, then a fresh-context reviewer | 17 rules at four widths, tiered Floor, Reflex and Finish |
| Edits files | Yes | Commands steer an agent | Yes, as a design skill | No |
| Deterministic checks | No detector; a written checklist | Yes | Yes, for its lint | Yes; exit 1 on a Floor finding |
| Accessibility coverage documented | Contrast and a visible focus ring in the checklist; nothing on reduced motion or screen readers | Not examined here | Not examined here | Contrast, names, focus outline, touch size, headings, reduced-motion rule |
| Extras | Story video; live-site snapshot; optional image generation | Reads PRODUCT.md and DESIGN.md | Nothing invented pre-flight | CPU-friendly, no external service |
| License | CC BY 4.0, credit required | Apache-2.0 | MIT | Our code |

Rules of thumb. Use a detector when you need numbers or a CI gate. Use one skill when you need a direction and edits. A skill and a detector can run together: the detector lists findings and the skill acts on the approved ones. Do not run two redesign skills over the same files. None of these is judged best here; the brief decides.

| Need | Pick | Why |
| --- | --- | --- |
| Vector UI motion in the browser | [Lottie Web](../repositories/lottie-web.md) | Plays Bodymovin JSON with SVG, canvas or HTML renderers; frame-seekable. |
| Interactive state or arbitrary properties | [Motion](../repositories/motion.md) or [GSAP](../repositories/gsap.md) | Lottie plays authored animation only. |
| Before and after film | [kit/framecap](../../kit/framecap/README.md) or the project compositor | unslop's story video is a presentation piece; do not use it as test evidence. |

## Rejected alternatives

- **Three critique skills editing at once.** They rewrite the same lines. One reviewer, one pass at a time.
- **Banning gradients or emoji as a goal.** Judge against the actual brief and brand constraints.
- **Treating the story video as proof.** It is a CSS-morph rendition made for sharing, not a test of the shipped code.
- **Assuming Lottie plays any animation.** Image sequences, video and audio are unsupported, and nothing converts SVG, canvas or WebGL into Lottie.
- **Relying on the skill for accessibility.** Pinned upstream docs do not cover reduced motion or screen readers. Test them yourself.

## Execution

1. **Baseline.** Screenshot the screen at the viewport widths you will ship. List the user flows. Run the project's tests and kit/designlint and keep the reports.
2. **Audit.** One reviewer lists every sign with its location. For a live site with no code, save the page with the skill's snapshot script and work on that copy. Decide the mode: full process, polish, or leave it alone.
3. **Direction.** Write the five-line direction from the product itself and show it. Wait for approval before editing, as the skill instructs.
4. **Scoped patches.** Apply the passes in order: spacing, color, icons, copy, type, layout, details, visuals, motion. Keep a diff per pass. Do not rename the product or change its features.
5. **Motion assets.** If a state needs vector motion, export Lottie JSON from the authoring route and check supported features. Load it with the renderer you ship, seek to its first, middle and last frames with `goToAndStop(frame, true)`, and package its images folder. Add a poster frame and a `prefers-reduced-motion` path yourself; Lottie Web documents none.
6. **Parity and accessibility.** Run the project's tests. Tab through every control and check the focus ring. Check contrast, names, headings and touch targets with kit/designlint. Switch reduced motion on and confirm motion stops.
7. **Gate.** If parity or contrast fails, make the smallest fix or revert that pass, then rerun step 6. Stop after the retry limit and report.
8. **After render.** Screenshot the same viewports. Put before and after side by side at matching sizes.
9. **Optional film.** Use the existing rendering stack for a short before and after. Credit unslop in it.
10. **Credit and ship.** Keep the attribution below and deliver patches, screenshots and test output.

## Attribution

unslop is CC BY 4.0. If you share the skill or an adaptation, credit Damir Sokolovsky (@heydamir), link https://github.com/heydamir/unslop, link the license and say if you changed it. The skill says to keep its credit in any copy or adaptation, and its story video carries an `unslop by @heydamir` line. The license speaks of the skill, not of your interface; ask a lawyer before relying on that reading.

## Handoff contracts

| Producer | Consumer | Artifact | What to check |
| --- | --- | --- | --- |
| Baseline run | Reviewer | Screenshots, flow list, test and lint output | Same viewports as the after set |
| Reviewer | User | Audit and written direction | Approved before any edit |
| Reviewer | Codebase | One diff per pass | Scope limited to the approved list |
| Motion author | Page | Lottie JSON, images folder, poster, reduced-motion path | Supported features; plays in the shipped renderer |
| Checks | Reviewer | Test, focus, contrast and reduced-motion results | Parity holds |
| Whole run | Archive | Patches, screenshots, reports, attribution | Credit present where required |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md). **Visual design** Floor: screenshots at every target size, nothing overlaps or clips, contrast at least 4.5:1, or 3:1 for large text. **Accessibility** Floor: keyboard reaches every control with a visible focus, controls have names, reduced motion is honored. **Engineering** Floor: no console errors on the primary path and error and empty states still exist. **Expressive motion** Floor: one owner per animated property; Reflex: no default easing left unchanged. **Delivery** Floor: rights and attribution recorded. Visual coherence is Reflex; a screen reader pass is Finish.

## Deliverables

Baseline and after screenshots; the audit and approved direction; one diff per pass; Lottie assets with poster and reduced-motion path where used; test, designlint and focus results; the attribution text; an optional before and after film; and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/product-ui-motion.mmd)

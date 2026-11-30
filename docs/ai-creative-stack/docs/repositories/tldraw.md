# tldraw

Use for building an infinite-canvas app in React (whiteboard, diagramming, storyboard or node-based tool) with custom shapes, tools and bindings, self-hosted real-time collaboration, and an Editor API that code or an AI agent can drive.

> #119 · Visual direction and spatial production · Source G (visual and spatial production), also listed in Source R (directing article, V16.1) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/tldraw/tldraw)
- Verified 2026-11-28 against default branch `main` at [`98c344ce90e4`](https://github.com/tldraw/tldraw/commit/98c344ce90e47001c5a1752cdec681362fc88b54).
- GitHub reports archive state **false** and a repository push at `2026-11-27T21:05:15Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V11 user-supplied collection (sketch, scan, style, animate, premiere). Author and original post URL not supplied.

- [README.md](https://github.com/tldraw/tldraw/blob/98c344ce90e47001c5a1752cdec681362fc88b54/README.md)
- [LICENSE.md](https://github.com/tldraw/tldraw/blob/98c344ce90e47001c5a1752cdec681362fc88b54/LICENSE.md)
- [package.json](https://github.com/tldraw/tldraw/blob/98c344ce90e47001c5a1752cdec681362fc88b54/packages/tldraw/package.json)
- [README.md](https://github.com/tldraw/tldraw/blob/98c344ce90e47001c5a1752cdec681362fc88b54/templates/agent/README.md)
- [pricing](https://tldraw.dev/pricing)

## Runtime, hardware and setup

- **Type** infinite canvas SDK (React library). Primary language TypeScript.
- **Platforms** Browser (desktop, touch screens, tablets and mobile).
- **Runtime** React and react-dom ^18.2.0 or ^19.2.1 (peer dependencies of tldraw 5.6.2) in a browser, with tldraw/tldraw.css imported. Repository development needs Node.js ^20.0.0 and pnpm through corepack. The multiplayer starter kit runs @tldraw/sync on Cloudflare Durable Objects; the agent kit deploys to Cloudflare Workers.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Render <Tldraw /> inside a sized container and import 'tldraw/tldraw.css'. Extend with custom shapes, tools, bindings, UI components, side effects and event hooks; drive the canvas at runtime through the Editor API. Production deployments need a license key from tldraw.dev. The agent kit reads provider keys from a .dev.vars file.
- **Credentials and services** A tldraw license key for any production deployment (free in development; tldraw.dev/pricing lists a commercial SDK license with a 100-day trial and a free hobby license). The agent starter kit needs at least one of ANTHROPIC_API_KEY, GOOGLE_API_KEY or OPENAI_API_KEY, or OPENROUTER_API_KEY.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
npm i tldraw
# starter kits (multiplayer, agent, workflow, chat, image pipeline, branching chat, shader):
npx create-tldraw@latest
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Pointer, pressure-sensitive pen and touch input, Images and video, Embedded websites (YouTube, Figma, GitHub and more), Editor API calls from code or an LLM agent |
| Output | Interactive infinite canvas inside your React app, Image export of canvas content, Real-time multiplayer sessions through self-hosted @tldraw/sync |
| Primary | Frontend implementation, Prototyping |
| Supporting | Illustration, Multiplayer |

Skip if you need an open-source canvas or cannot obtain a license key for production; production use without one breaches LICENSE.md. Consider [excalidraw](excalidraw.md). Complementary tools include [video-shotcraft](video-shotcraft.md).

The Agent starter kit is a documented in-canvas LLM agent that creates, updates and deletes shapes, draws pen strokes and moves the viewport, using Anthropic, Google, OpenAI or OpenRouter models. Links to catalogue peers are proposed handoffs.

- The SDK may collect and transmit usage data to tldraw for license compliance, which some privacy reviews will not accept.
- The project is not accepting code contributions; bugs and requests go through issues.

## Craft notes

- It is an engine, not just a whiteboard: the default tool set can be replaced with custom shapes, tools, bindings and UI components, and the Editor API drives the canvas at runtime, which is what lets a script or agent place, move and read shapes.
- Agent-friendly docs: tldraw.dev/llms.txt, and from 5.1.x each published package includes DOCS.md and a generated RELEASE_NOTES.md in node_modules, so an agent can read docs that match the installed version.
- Seven MIT starter kits from npx create-tldraw@latest cover common canvas apps; the multiplayer kit uses the same @tldraw/sync and Cloudflare Durable Objects stack as tldraw.com.

## Examples

1. **Independent** Scaffold the Agent starter kit with npx create-tldraw@latest, add an ANTHROPIC_API_KEY to .dev.vars, and ask the in-canvas agent to lay out a six-panel storyboard grid with captions.
2. **Combined** Proposed handoff: sketch and annotate a launch film's shot order on a tldraw board, export it as an image, and give it to video-shotcraft as the shot plan for the Remotion film.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- LICENSE.md describes technical measures that verify license keys, detect deployment environments and ensure watermark display; the license forbids disabling or changing them.
- The agent starter kit has no usage limits: a public deployment pays for every request with your API keys, so add authentication and rate limits before exposing it.
- Embed shapes load third-party websites inside the canvas; limit which embeds users can add.
- LICENSE.md: the Software may collect and transmit usage data to tldraw for license compliance purposes.
- The agent, chat and branching-chat kits send prompts and canvas context to the chosen LLM provider.
- Multiplayer sync is self-hosted (the starter kit runs on your own Cloudflare deployment), so collaborative canvas data stays on infrastructure you control.

**Software license** tldraw license (custom, source-available, tldraw, Inc.); starter kits MIT.

**Commercial use** The SDK is not open source. LICENSE.md allows use and modification in development, testing and staging, but its conditions include "Not to use the Software in Production Environments" without a license, not to interfere with license-key enforcement, not to remove notices, not to distribute it as a standalone product, and to follow tldraw's trademark policy; it is governed by Delaware law and ends automatically on breach. LICENSE.md says alternative commercial and non-commercial licenses are available; tldraw.dev/pricing offers a commercial SDK license (100-day trial, startup discounts) and a free hobby license whose terms were not reviewed. The starter kits are MIT but run on the SDK, so the SDK license still governs production use. The agent kit README says the SDK may be used in commercial or non-commercial projects if the "Made with tldraw" watermark is kept, which reads differently from LICENSE.md; confirm terms with tldraw, Inc. before shipping.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "Build infinite canvas apps in React with the tldraw SDK." (README.md) |
| installation | "npm i tldraw" (README.md Quick start) |
| runtime_requirements | "react": "^18.2.0 // ^19.2.1" in peerDependencies (packages/tldraw/package.json) |
| license | "You can use the SDK freely in development. Production use requires a license key." (README.md License) |
| license_condition | "Not to use the Software in Production Environments." (LICENSE.md) |
| alternative_licences | "Alternative licenses are available from tldraw for commercial and non-commercial use." (LICENSE.md) |
| usage_data | the Software "may collect and transmit usage data to tldraw for license compliance purposes" (LICENSE.md) |
| starter_kits | "Each kit is MIT-licensed." (README.md Starter kits) |
| agent_kit | "This starter kit demonstrates how to build an agent that can manipulate the tldraw canvas." (templates/agent/README.md) |
| hardware | Not stated in README.md. |
| model_license | Not applicable; no model. The agent kit calls hosted LLM APIs (templates/agent/README.md). |
| inputs | "pressure-sensitive drawing, geometric shapes, rich text, arrows, snapping to shapes" (README.md Feature highlights) |
| outputs | "image and video support, image export" (README.md Feature highlights) |
| agent_docs | "For more agent-friendly docs, see our LLMs.txt." (README.md Documentation) |

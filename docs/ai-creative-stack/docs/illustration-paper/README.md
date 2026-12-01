# Illustration, paper worlds and clean delivery

How the V13 references (source N) fit together: draw something with a stable identity, animate it on one clock, fix its style, clean any raster inputs, and post one master per target. The new references are [anidoodle](../repositories/anidoodle.md), [papercraft](../repositories/papercraft.md), [Excalidraw](../repositories/excalidraw.md), [mg-styles-15](../repositories/mg-styles-15.md), [Lottie Web](../repositories/lottie-web.md), [rembg](../repositories/rembg.md) and [unslop](../repositories/unslop.md). Working paths are [workflows 29 to 33](#workflows). Nothing here was run: every claim is documented upstream at a pinned commit or proposed by this catalogue, and the guides say which.

![One brief and one clock carry drawn, paper or raster assets to a master reviewed on the device](../diagrams/draw-to-post.svg)

[Editable diagram](../diagrams/draw-to-post.mmd)

## The slogan is not an order

"Draw, animate, style, clean, post" names five concerns, not five phases. Settle the creative direction before the first mark and keep it fixed. Then run the concerns in whatever order the asset needs: a procedural drawing never passes through the clean step, and a photographed prop never passes through the draw step. Review on the device that will play the result, not on a desktop screenshot.

## Keep four things apart

A style is a set of choices about shape, texture, palette, edge, composition, motion and sound. It is not a post-processing checkbox. These layers change at different speeds, so keep each as its own artifact with one owner.

| Layer | What it is | What it is not |
| --- | --- | --- |
| Visual grammar | The style card: rules about marks, palette, edges, motion and sound | A filter applied after rendering |
| Asset representation | Procedural marks, a paper scene, a vector, or a cleaned raster | The final film |
| Motion clock | One frame table: indices, rational fps, loop period, seed | A set of per-tool timers |
| Delivery format | Opaque MP4, alpha WebM or APNG, Lottie JSON, PNG, one HTML file | The source of truth |

The same approved character and palette can then feed a still, a drawing timelapse, a web interaction and a short film without regenerating the identity.

## Who owns what

| Responsibility | Pick one | Boundary |
| --- | --- | --- |
| Visual planning | [Excalidraw](../repositories/excalidraw.md), [tldraw](../repositories/tldraw.md), or [Open Design](../repositories/open-design.md) when an editable screen design is the central artifact | One editable board. It exports shot IDs and annotations; it never becomes the timeline and has no documented timeline export. |
| Procedural ink and drawing loops | [anidoodle](../repositories/anidoodle.md) | [Rough.js](../repositories/rough-js.md) for sketch primitives, [Line Art Animation](../repositories/line-art-animation.md) for gait and figures. One stroke system per figure. |
| Paper environments | [papercraft](../repositories/papercraft.md) | Guidance plus browser libraries, not a physics engine and not a fabrication tool. [Three.js](../repositories/three-js.md) or Blender for general 3D. |
| Motion style reference | [mg-styles-15](../repositories/mg-styles-15.md) | Reference films, prompts and source. Not a second timeline director. [cinetic](../repositories/cinetic.md), [Lemo Opuscar](../repositories/lemo-opuscar.md) and [motionmaxxing](../repositories/motionmaxxing.md) are alternatives; choose one primary language. |
| Web playback of vector motion | [Lottie Web](../repositories/lottie-web.md) | Plays Lottie JSON only. [Motion](../repositories/motion.md) or [GSAP](../repositories/gsap.md) when state or arbitrary properties matter. |
| Raster cutouts | [rembg](../repositories/rembg.md) | One mask authority per asset. Not for art that already has clean alpha. Not a video matting tool. |
| Optional upscale | [Real-ESRGAN](../repositories/real-esrgan.md) | Raster only, after the cutout, with alpha checked apart. Re-render vector art instead. |
| UI redesign | [unslop](../repositories/unslop.md), [Impeccable](../repositories/impeccable.md) or [Hallmark](../repositories/hallmark.md) | One editing reviewer per pass. Measured checks come from [kit/designlint](../../kit/designlint/README.md). See [workflow 33](../workflows/product-ui-motion.md). |
| Film assembly | [HyperFrames](../repositories/hyperframes.md) or [Remotion](../repositories/remotion.md), rendered with [kit/framecap](../../kit/framecap/README.md) | One final timeline. Imports validated, rendered assets only. |
| Loop, seek and alpha checks | [kit/loopgate](../../kit/loopgate/README.md) | Checks frames or video; it does not decide the style. |
| Pop-up fold checks | [kit/popup](../../kit/popup/README.md) | Rigidity and collisions of a hinge model; it does not render the look. |

## The draw, animate, style, clean, post contract

Each stage hands the next one a named artifact. A stage that cannot name its output has not finished.

| Stage | Input | Owner | Output artifact | Check before handoff |
| --- | --- | --- | --- | --- |
| Draw | Brief, board, identity | anidoodle, papercraft, or an existing vector or raster | Source program or scene with a seed and part names | One approved sample, rendered twice with matching hashes |
| Animate | Source, frame table | The one motion owner | Frames or a seekable page | Seek to random frames and compare with in-order frames |
| Style | Style card | The creative owner | Style card with the rules to keep | Representative frames judged against the card |
| Clean | Authorized rasters | rembg or a reviewed mask | RGBA files, masks, a cutout log | Edges on light and dark mattes; no re-cut of clean alpha |
| Post | Frames, layers, audio | The film compositor | One master and the delivery files | Files probed, played on the target, spec updated |

## One manifest

[templates/illustration-motion-spec.json](../../templates/illustration-motion-spec.json) and its [schema](../../templates/illustration-motion-spec.schema.json) hold the style and asset version, seed, frame count, rational fps, loop policy, alpha convention, color space, rights, planned outputs and observed validation. The example is a plan, not a report: its status is `planned_not_executed` and every validation field is `not_run`. The schema refuses `validated` while any check is `not_run` or `fail`.

Two choices worth knowing. The field is spelled `color_space`, matching the catalogue's US English; the first version used `colour_space`, so the schema accepts exactly one of the two and old files still validate. And `render.matte` names the color an opaque output is flattened over, because an alpha source delivered as an MP4 otherwise has no declared background.

## What is proven here and what is proposed

Proven by this catalogue: nothing about the seven references. No upstream project was installed, run or rendered. Their records say `not run`.

Documented upstream, at the pinned commits: anidoodle's 32 styles, its VP9 alpha WebM and APNG outputs and its `verify-export --loop` check; papercraft's hinge, light and lens rules, its fixed-clock capture and its refusal to be a fabrication tool; mg-styles-15's 15 films and its `window.renderAt(t)` contract; Lottie Web's frame-seek calls and its unsupported features; rembg's edge modes, model license caveat and `rembg b` frame stream; unslop's ordered passes, approval stop and CC BY 4.0 credit.

Proposed: every handoff between two of them, the manifest, and the checks the new [kit](../../kit/README.md) tools make. [kit/framecap](../../kit/framecap/README.md) and [kit/designlint](../../kit/designlint/README.md) are tested in this catalogue; kit/loopgate and kit/popup have their own READMEs for their own results.

## Where the manual and the evidence differ

- mg-styles-15 has 15 films, and the manual's list of families names 14: it leaves out line art.
- anidoodle's 32 are styles in `INDEX.md` and the README table; the folder holds 30 recipe files, and the README text says thirty-one.
- rembg's default model is bria-rmbg, whose weights need a paid agreement for commercial use. The code license is MIT.
- unslop documents render comparison and a checklist. It does not document running tests, reduced motion or screen readers, so the [Quality gates](../../QUALITY_GATES.md) must be applied by you.
- No upstream guarantees byte identity across machines. anidoodle's own bar is matching hashes, then PSNR above 45 dB; mg-styles-15 measured 38 to 51 dB between machines.

## Proposed first test

One original paper-world scene with an existing recurring character or an original placeholder, a fold-open introduction, one hand-drawn animated emblem and a short product teaser. Keep the interactive scene and the film independently deliverable, reuse one palette and one character definition, compare the previews with the storyboard, and validate the final files against the manifest. Treat it as a plan; none of it has been executed.

## Pages

- [Paper and loops](paper-and-loops.md): frame tables, loop policy, seek and determinism levels, hinge and fold contracts.
- [Cutouts and alpha](cutouts-and-alpha.md): alpha conventions, rembg modes, mattes, video flicker, upscale and format routing.

<a id="workflows"></a>
## Workflows

- [Workflow 29: Hand-drawn loop](../workflows/hand-drawn-loop.md)
- [Workflow 30: Paper world](../workflows/paper-world.md)
- [Workflow 31: Style study short](../workflows/style-study-short.md)
- [Workflow 32: Cutout explainer](../workflows/cutout-explainer.md)
- [Workflow 33: Product UI motion](../workflows/product-ui-motion.md)

Related diagrams: [style and loop contract](../diagrams/style-loop-contract.svg) and [alpha and output routing](../diagrams/alpha-delivery.svg).

## Rights to record

License facts never steer a recommendation, but each is a delivery risk. anidoodle: the optional sound pack mixes CC0 samples with CC BY 4.0 room recordings that need attribution. mg-styles-15: fonts are not bundled. Lottie: After Effects and the animation assets are separate. rembg: model weights carry their own licenses. unslop: CC BY 4.0, so credit Damir Sokolovsky and link the repository when you copy or adapt it. Any external image generation or private data transfer needs the user's authorization.

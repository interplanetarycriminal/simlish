# Workflow 32: Cutout explainer

Turn authorized raster assets into clean RGBA layers, compose them into an explainer with explicit alpha and color conventions, and encode a file that is inspected on the target. Originals are never overwritten and already-clean art is never re-cut. The worked plan is a short explainer built from a few product photos and one drawn emblem. It is a plan; nothing here has been run.

![Originals stay untouched; cutouts are logged, reviewed on two mattes and checked across frames](../diagrams/cutout-explainer.svg)

## Objectives

- Every input is authorized, hashed and kept read-only. A cutout is a new file with a log row.
- Only assets that lack clean alpha are cut. Vector, procedural and transparent assets pass through untouched.
- One mask authority per asset, with the model, its license and the edge mode recorded.
- Edges checked on light and dark mattes, and on consecutive frames if anything moves.
- A declared alpha convention and color space through composition, and a delivery format that matches the target.
- A native-resolution master kept beside any enhanced version.

## Prerequisites

- **Rights.** Written authorization for every photo and scan. Model weights carry their own licenses; the default rembg model needs a paid agreement for commercial use per its README. Record which model you used.
- **Runtime.** Python 3.11 to 3.13 with rembg and a chosen backend (CPU, NVIDIA CUDA or AMD ROCm); the first run downloads the model, up to about 1.02 GB for the default. See the [rembg guide](../repositories/rembg.md). Use a project-local environment.
- **A compositor.** The project's one timeline: [HyperFrames](../repositories/hyperframes.md), [Remotion](../repositories/remotion.md) or [kit/framecap](../../kit/framecap/README.md).
- **A spec.** [The manifest](../../templates/illustration-motion-spec.json) with `alpha`, `color_space` and `matte` set.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guide from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Cut a still raster | [rembg](../repositories/rembg.md) | Documented CLI and library; mask-only output; edge modes for hair and halos. Not run here. |
| Hard or translucent subjects | Manual masking in your paint tool | A person is the mask authority when the model fails. Do not stack authorities on one asset. |
| Keyed prop sheets | papercraft's `extract_cutouts.py` | A chroma-key splitter with despill for generated sheets on a flat key color. Documented, not run here. |
| Moving cutouts | A tracked or hand-keyed mask, or cut a still and animate it | rembg processes frames independently and flickers. |
| Optional enhancement | [Real-ESRGAN](../repositories/real-esrgan.md) | Only after an A/B at delivery size; never to claim 4K. |
| Edge and flicker checks | [kit/loopgate](../../kit/loopgate/README.md) | Alpha edge and flicker checks on frames or video. A person still reviews. |
| Composition and encode | The project compositor, [kit/framecap](../../kit/framecap/README.md) for alpha MOV or PNG frames, ffmpeg | One timeline; one place alpha is converted. |

## Rejected alternatives

- **Blanket segmentation of every asset.** Procedural and transparent artwork gains nothing and loses edge pixels. Decide per asset.
- **Per-frame rembg as video matting.** Independent frames flicker. `rembg b` streams frames from ffmpeg but has no temporal model.
- **Running rembg and a second masker on the same asset.** Two authorities disagree at the edges. Pick one and record it.
- **Upscaling to look sharper.** Real-ESRGAN invents detail. Test at delivery size and keep the native master.
- **Overwriting the original.** The cutout is a derivative; the original is the evidence.
- **Using the Hugging Face, Colab or Streamlit demos for private images.** They are hosted services.

## Execution

1. **Authorize and freeze.** List every asset with its source and rights. Copy the originals into a read-only folder and record a SHA-256 for each.
2. **Decide per asset.** Does it have clean alpha already? If yes, record `reuse alpha` and skip steps 3 to 4.
3. **Cut.** Choose the model by license first. Run `rembg i -om` to keep the mask, and add `-dc` for a colored halo, or `-a` or `-vm` when hair or fur shape is wrong. Save the RGBA PNG and the mask. If you use `rembg s`, bind it to 127.0.0.1.
4. **Log.** One row per cutout with the fields in [cutouts and alpha](../illustration-paper/cutouts-and-alpha.md): hashes, tool and version, model and its license, mode, alpha and color space.
5. **Edge review.** Composite over light, dark, mid-gray and one saturated matte, at 400 percent. Look at hair and fur, translucency, contact shadows and background spill. Fix by mode, model or hand mask; record the decision.
6. **Compose.** Place layers in the one compositor. Name the alpha convention (`straight`) and the color space (sRGB), convert premultiplication once, and declare the matte for any opaque output.
7. **If anything moves.** Check consecutive frames for edge flicker and mask jumps with kit/loopgate and by eye. If it flickers, switch to a tracked mask or animate a still cutout. Do not ship per-frame results unchecked.
8. **Optional upscale.** A/B at delivery size, color and alpha apart, alpha checked for halos. Keep the native master.
9. **Encode.** Opaque MP4 over the declared matte, or an alpha format: WebM (VP9), APNG, or ProRes 4444 MOV and RGBA PNG frames through kit/framecap. Match the target.
10. **Inspect.** ffprobe the file; decode a frame and read its alpha; play it in the target over its real background on the target device.

## Failure modes

| Symptom | Likely cause | Response |
| --- | --- | --- |
| Dark halo around hair on a light page | Premultiplied alpha treated as straight, or a bad matte | One conversion point; check the matte and use `-dc` |
| Soft edge crisp in one tool, ragged in another | Different alpha conventions between steps | Declare once; flatten at the compositor |
| The explainer shimmers at the edge | Per-frame masks | Tracked mask, or animate a still cutout |
| A vector asset lost its fine lines | It was cut although it already had alpha | Reuse the original alpha |
| The file plays opaque | Format or player does not keep alpha | Choose APNG or confirm WebM in the target; otherwise flatten on purpose |

## Handoff contracts

| Producer | Consumer | Artifact | What to check |
| --- | --- | --- | --- |
| Rights owner | Cut step | Authorized originals, read-only, hashed | Source and permission recorded |
| rembg or hand mask | Edge review | RGBA PNG and mask | Model, license and mode logged |
| Edge review | Compositor | Accepted RGBA layers | Reviewed on light and dark mattes |
| Compositor | Encoder | Layers with declared alpha and color space | One conversion point; matte named |
| Encoder | Player | MP4, WebM, APNG or MOV | Pixel format matches the alpha promise |
| Whole run | Reviewer | Manifest, cutout log, probe output | Each claim has a command |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md). **Visual design** Floor: nothing clips, overlaps or overflows at the target sizes. **Motion and video** Floor: ffprobe matches the declared codec, size, rate and count; Reflex: no flicker at cutout edges on consecutive frames. **Delivery** Floor: every declared artifact opens and matches its format, and rights are recorded for each asset and each model. Unintended background loss, visible edge artifacts and a wrong alpha treatment fail the Floor; fix them or cut the asset.

## Deliverables

Original assets with hashes; masks and RGBA layers; the cutout log; the compositing manifest with alpha and color space; the master and delivery files; the probe output; and a report listing each gate as PASS, FAIL, UNKNOWN or N/A.

[Editable diagram](../diagrams/cutout-explainer.mmd)

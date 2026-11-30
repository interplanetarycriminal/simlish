# Cutouts and alpha

How to take raster inputs through a cutout without losing the original, and how to choose a delivery format for the result. It backs [workflow 32, cutout explainer](../workflows/cutout-explainer.md) and the clean step of the [area contract](README.md).

![Cut only what lacks clean alpha, check edges and adjacent frames, then match the format to the target](../diagrams/alpha-delivery.svg)

[Editable diagram](../diagrams/alpha-delivery.mmd)

## When to cut and when not to

Cut an authorized external raster that has no alpha: a photo, a scan, a generated still. Do not cut art that already has clean alpha. Vector and procedural work should never pass through a segmenter; it can only lose edge pixels. anidoodle's own advice for transparent art is to leave the background unpainted, so there is nothing to remove.

One more case: a generated sheet of props on a flat key color. Papercraft ships `extract_cutouts.py`, a chroma-key splitter with despill, tested on drawn sheets with known answers. That is a different mask authority from a neural cut. Pick one per asset and record which.

## Alpha conventions

| Field | What to decide | Why |
| --- | --- | --- |
| `render.alpha` | `straight`, `premultiplied` or `opaque` | Mixing the two causes dark or bright fringes. Convert once, in the compositor, at a named step. |
| `render.color_space` | For example sRGB | Blending in the wrong space moves edge colors. |
| `render.matte` | The color an opaque output is flattened over | An MP4 has no alpha, so the background must be declared. |

PNG stores straight alpha by the format's definition. anidoodle's motion blur averages in linear light and weights by alpha, so a transparent WebM or APNG gets no dark fringe; that is documented, and it shows the convention matters downstream.

## What to record per cutout

This log is a proposal. rembg does not write it for you.

| Field | Example |
| --- | --- |
| `asset_id`, `source_sha256`, `rights` | `prop-lamp-01`, hash, who authorized it |
| `tool`, `version` | rembg, the release you installed |
| `model`, `model_license` | Name, and the license read from the model's source |
| `mode` | default, `-dc`, `-a`, `-vm` or `-ppm`, with the checkpoint for `-vm` |
| `mask_sha256`, `rgba_sha256` | Hashes of the saved mask (`-om`) and the cutout |
| `alpha`, `color_space` | `straight`, sRGB |
| `reviewed_on` | Mattes the edges were inspected on |
| `decision` | accepted, redo with another mode, or hand-masked |

## Choosing the model and the edge mode

Read the model's license first, then judge edge quality. The code is MIT, but the default model is bria-rmbg (RMBG-2.0), about 1.02 GB, released under a BRIA license that requires a paid agreement for commercial use. Other models carry their own source licenses. The README says to check each before commercial use.

The README's edge guidance, in short. The default suits hard edges such as products and logos. `-dc` removes a colored halo left by a strongly colored background; it changes color only and is cheap enough for a batch. `-a` and `-vm` re-estimate coverage when the mask shape is wrong on hair or fur; `-vm` recovers more strands and cannot fail to converge, at the cost of an extra download. `-dc` and `-a` are alternatives, not layers. `-ppm` makes a binary mask, so it leaves no soft pixels and makes `-dc` pointless. Newer models give a soft alpha and rarely need `-a`; older u2net-family models give blockier edges and benefit more.

## Review the edges

Composite the RGBA over a light, a dark, a mid-gray and one saturated accent matte, and look at 400 percent. Judge the matte that will actually ship, but let the others catch problems.

| Defect | Likely cause | Response |
| --- | --- | --- |
| Colored rim on hair or fur | Old background mixed into soft pixels | `-dc`, or a different model |
| Chewed or stair-stepped edge | Mask shape wrong | `-a` or `-vm`, or a better model, or a hand mask |
| Glass, smoke or shadow lost | Segmenters pick a subject, not translucency | Mask by hand, or rebuild that part as a drawn layer |
| Object floats | The cutout removed its contact shadow | Add a drawn contact shadow on purpose |
| Holes filled or opened | Enclosed background between limbs | Fix the mask for that region |

## Video and flicker

rembg segments each image on its own. `rembg b` reads raw RGB24 frames from ffmpeg and writes numbered PNGs, but it has no temporal model, so independent frames can flicker. Do not call that video matting. Choose one of these: cut a still and animate the layer; use a tracked or hand-keyed mask; or use a method with temporal consistency that this catalogue has not evaluated. Then check consecutive frames. [kit/loopgate](../../kit/loopgate/README.md) checks alpha edges and flicker on frames or video; a person still looks at the sequence.

## Upscaling

[Real-ESRGAN](../repositories/real-esrgan.md) is optional spatial enhancement, not guaranteed detail recovery. Its record notes that upscaling invents detail and that repository activity stopped in 2024. A/B test at delivery size. Upscale color and alpha apart and check the alpha for halos. Keep the native-resolution master, and never upscale to claim 4K. Re-render vector and procedural art at the target size instead. Both orders (cut then upscale, or upscale then cut) can work; pick by A/B and record it.

## Format routing

| Target | Format | Alpha | Notes |
| --- | --- | --- | --- |
| Social or general video | H.264 MP4 | No | Flatten over `render.matte`. Generally opaque. |
| Web overlay or sticker | WebM (VP9) | Kept, per anidoodle | Confirm alpha in the real player. |
| Web alpha loop | APNG | Kept | anidoodle describes it as playing in every browser. |
| Editor handoff | ProRes 4444 `.mov` or RGBA PNG sequence | Kept | [kit/framecap](../../kit/framecap/README.md) writes both and is tested. |
| UI motion | Lottie JSON | Vector only | Raster layers need an images folder; video and audio are unsupported. |
| Still | PNG | Straight | Keep the original beside it. |

Verify alpha in the delivered file, not in the source. ffprobe reports the pixel format; an alpha-bearing name ends in `a`, for example `yuva420p`. Decode one frame and read its alpha range. Then play it on the target device over the real background.

## Rights and privacy

Only authorized inputs go in; keep the originals read-only. Local models process images on your machine. The withoutbg and atlascloud sessions send the image to those companies, up to 20 MB. `rembg s` starts an HTTP server, and its example binds 0.0.0.0 and can fetch a URL you pass, so bind to 127.0.0.1 unless you mean to expose it. The Hugging Face, Colab and Streamlit demos in the README are hosted; keep private images out of them. Model downloads are checksum-verified unless you disable that. Treat any external generation or private data transfer as needing the user's approval first.

# rembg

Use to cut the background from an authorized still image, keep the mask and the original, and hand a straight-alpha PNG to a compositor.

> #130 · Illustration, paper and delivery · Source N (draw to post, V13) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/danielgatis/rembg)
- Verified 2026-11-30 against default branch `main` at [`61fca30e68a3`](https://github.com/danielgatis/rembg/commit/61fca30e68a34082da41bbe6197f07bee0a7d36b).
- GitHub reports archive state **false** and a repository push at `2026-11-24T13:54:32Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the draw-to-post collection (V13): 15 listed, 7 new, eight already present. The post URL and author were not supplied.

- [README.md](https://github.com/danielgatis/rembg/blob/61fca30e68a34082da41bbe6197f07bee0a7d36b/README.md)
- [LICENSE.txt](https://github.com/danielgatis/rembg/blob/61fca30e68a34082da41bbe6197f07bee0a7d36b/LICENSE.txt)
- [pyproject.toml](https://github.com/danielgatis/rembg/blob/61fca30e68a34082da41bbe6197f07bee0a7d36b/pyproject.toml)

## Runtime, hardware and setup

- **Type** Python library, CLI, HTTP server and Docker image for background removal. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Python 3.11 to 3.13 (>=3.11,<3.14). Choose one backend: rembg[cpu], rembg[gpu] (NVIDIA CUDA through onnxruntime-gpu) or rembg[rocm] (AMD, Linux), and add cli for the command line. Models download on first use.
- **Execution** local.
- **Agent paths** Generic coding agent via shell. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** rembg i input.png output.png for one file, rembg p for a folder, rembg s for an HTTP server on port 7000, rembg b for raw RGB24 frames from ffmpeg. Flags: -m model (default bria-rmbg), -om mask only, -dc decontaminate colors, -a alpha matting, -vm ViTMatte, -ppm binary mask. REMBG_HOME sets the model folder.
- **Credentials and services** None for local models. The withoutbg and atlascloud cloud backends need WITHOUTBG_API_KEY or ATLASCLOUD_API_KEY.

| Hardware | Documented value |
| --- | --- |
| GPU | Optional: NVIDIA CUDA or AMD ROCm; CPU works. |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | bria-rmbg, the default, is about 1.02 GB and the largest local model; ViTMatte checkpoints add about 110 MB or 380 MB; silueta is 43 MB. |
| CPU fallback | Yes: rembg[cpu] with onnxruntime. |
| Training versus inference | Inference only. |
| Weights | ONNX models downloaded on first use from GitHub release assets and original sources such as Hugging Face; stored per model under the rembg home (REMBG_HOME). (Automatic download on first use; no token is stated. Hash verification stays on unless MODEL_CHECKSUM_DISABLED is set.) |
| Weights size | Varies by model; bria-rmbg is about 1.02 GB. |
| Notes | The README says model inference dominates runtime. birefnet-general-fp16 is about 30 percent faster on CUDA and does not reduce VRAM. No VRAM figure is stated. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install "rembg[cpu,cli]"
# NVIDIA: pip install "rembg[gpu,cli]"   AMD on Linux: pip install "rembg[rocm,cli]"
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Still images as files, bytes, PIL or OpenCV arrays, RGB24 frame stream through rembg b, Optional SAM prompt points, An image URL when using the server |
| Output | RGBA PNG cutout, Mask-only image, Numbered PNG frames from the b command |
| Primary | Background removal |
| Supporting | Media processing |

Skip on art that already has clean alpha, such as vector or procedural output: segmenting it can only lose edge pixels. Consider the existing project toolchain. Complementary tools include [real-esrgan](real-esrgan.md), [ffmpeg](ffmpeg.md), [comfyui](comfyui.md), [remotion](remotion.md), [hyperframes](hyperframes.md), [mg-styles-15](mg-styles-15.md).

Produces still-image cutouts and masks. Passing frames through rembg b gives per-frame results with no temporal model. Composition, upscaling and encoding belong to the tools downstream.

- Skip as a video matting tool: rembg b treats every frame independently, so flicker needs a separate check or a tracked mask.
- Skip the default model for commercial work until you hold a BRIA agreement, or switch to a model whose license you have checked.

## Craft notes

- Pick the edge mode by the subject. The default suits hard edges. -dc fixes colored halos cheaply and changes color only. -a and -vm re-estimate coverage when the mask shape is wrong on hair or fur; -dc and -a are alternatives, not layers, and -ppm makes a binary mask with no soft pixels.
- The default model runs at 1024x1024 and gives a soft alpha; the older u2net family gives firmer, blockier edges and benefits more from -a. Inspect every cutout on light and dark backgrounds, and keep the original.
- The PNG format stores straight (non-premultiplied) alpha. Record that, the model name and the edge mode in the spec, because rembg does not write them for you.

## Examples

1. **Independent** Cut a licensed product photo with rembg i -m birefnet-general -dc, save the mask with -om, and keep the original beside both.
2. **Combined** Proposed handoff: cut a still prop with rembg, check the edges on light and dark mattes, then place the RGBA PNG as one layer in the film timeline with the alpha convention recorded in the spec.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Models download on first use from GitHub releases and other hosts; keep hash verification on (do not set MODEL_CHECKSUM_DISABLED).
- rembg s starts an HTTP server. The README example binds 0.0.0.0 and the API can fetch an image from a URL you pass; bind to 127.0.0.1 unless you mean to expose it.
- Cloud models are off in the server by default because a request without its own key is billed to the server's key (--allow-remote-models). A custom model_path must sit inside the rembg home.
- Local models process images on your machine. The withoutbg and atlascloud sessions send the image to those companies' servers, with a 20 MB upload limit.
- The Hugging Face Spaces, Colab and Streamlit links in the README are hosted demos; do not put private images through them.

**Software license** MIT (LICENSE.txt; Copyright (c) 2020 Daniel Gatis).

**Model license** Per model. The default bria-rmbg (RMBG-2.0) is under a BRIA license that requires a paid agreement for commercial use; the README says to check each model's source before commercial use..

**Commercial use** The code is MIT, but the default weights are not free for commercial use per the README. Choose the model by its license first and by edge quality second, and record the model name and its license with each cutout. The README carries sponsor and referral links to hosted services; they do not change the license.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| scope | "Rembg is a tool to remove image backgrounds." (README.md) |
| python | "python: >=3.11, <3.14" (README.md Requirements) |
| default_model | bria-rmbg is "The default." at "~1.02 GB" (README.md Models) |
| model_license | RMBG-2.0 "requires a paid agreement for commercial use" (README.md Models) |
| cloud | "Images are sent to withoutBG's servers" (README.md Models) |
| license | "Licensed under the MIT License" (README.md License) |

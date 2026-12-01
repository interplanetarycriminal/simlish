# FLUX

Use for generating and editing images with the FLUX.1 open-weight models: storyboard frames, look development and character reference sheets.

> #76 · Character performance and filmmaking · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/black-forest-labs/flux)
- Verified 2026-11-30 against default branch `main` at [`802fb4713906`](https://github.com/black-forest-labs/flux/commit/802fb4713906133fcbd0d8dc5351620ca4773036).
- GitHub reports archive state **false** and a repository push at `2025-07-31T13:58:55Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/black-forest-labs/flux/blob/802fb4713906133fcbd0d8dc5351620ca4773036/README.md)
- [LICENSE](https://github.com/black-forest-labs/flux/blob/802fb4713906133fcbd0d8dc5351620ca4773036/LICENSE)
- [LICENSE-FLUX1-dev](https://github.com/black-forest-labs/flux/blob/802fb4713906133fcbd0d8dc5351620ca4773036/model_licenses/LICENSE-FLUX1-dev)
- [text-to-image.md](https://github.com/black-forest-labs/flux/blob/802fb4713906133fcbd0d8dc5351620ca4773036/docs/text-to-image.md)
- [image-editing.md](https://github.com/black-forest-labs/flux/blob/802fb4713906133fcbd0d8dc5351620ca4773036/docs/image-editing.md)
- [content_filters.py](https://github.com/black-forest-labs/flux/blob/802fb4713906133fcbd0d8dc5351620ca4773036/src/flux/content_filters.py)
- [FLUX.1-dev](https://huggingface.co/api/models/black-forest-labs/FLUX.1-dev)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Python 3.10 virtual environment and `pip install -e ".[all]"`. The optional TensorRT build needs an NVIDIA PyTorch container (the README uses enroot). Weights download from Hugging Face on first run. The hosted API (docs.bfl.ai) is separate and needs a BFL_API_KEY.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `python -m flux t2i --name flux-schnell|flux-dev`, `python -m flux kontext --img_cond_path <image> --prompt <edit>`, plus fill, control and redux commands. Environment variables FLUX_MODEL and FLUX_AE point at local weights; otherwise files go to checkpoints/. The optional --track_usage flag reports usage to the BFL API.
- **Credentials and services** Hugging Face token (HF_TOKEN) and accepted model terms for the gated dev-family weights. BFL_API_KEY only for --track_usage or the hosted API.

| Hardware | Documented value |
| --- | --- |
| GPU | Unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Inference code only. The Gradio demo has an --offload flag that moves the model to CPU when not in use (docs/text-to-image.md). |
| Weights | Hugging Face black-forest-labs: FLUX.1-schnell, FLUX.1-dev, FLUX.1-Fill-dev, Canny-dev, Depth-dev, Redux-dev, Kontext-dev and Krea-dev (README table) (Hugging Face. The dev-family repositories report gated: auto (HF API, 2026-11-30).) |
| Weights size | Not documented |
| Notes | The pinned README and docs state no VRAM or disk figures. TensorRT exports exist in BF16, FP8 and FP4, and ONNX exports need height and width between 768 and 1344. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/black-forest-labs/flux
cd flux
python3.10 -m venv .venv
source .venv/bin/activate
pip install -e ".[all]"
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Text prompt, Reference image for Kontext editing, Redux variation and Canny or Depth conditioning, Image and mask for Fill (inpainting and outpainting) |
| Output | Images (PNG from the CLI and demos) |
| Primary | Image generation |
| Supporting | Shot planning |

Skip if the film is commercial and you cannot license FLUX.1 [dev]; use FLUX.1 [schnell] or another model with clear terms. Consider the existing project toolchain. Complementary tools include [comfyui](comfyui.md), [triposg](triposg.md), [hunyuan3d-2-1](hunyuan3d-2-1.md), [trellis-2](trellis-2.md), [real-esrgan](real-esrgan.md).

Proposed handoff: approved reference sheets (PNG with prompt, seed and model variant recorded) feed a mesh generator or serve as storyboard frames in the shot manifest. No integration with Blender or the mesh generators is documented upstream.

- Skip prompt-only generation for character continuity: independent generations do not keep identity. Use Kontext editing from an approved reference image and review continuity.
- Skip the repository for ComfyUI-only work; the same weights load in ComfyUI without this code.

## Craft notes

- The repository is more than text-to-image: Fill (in and outpainting), Canny and Depth (structure), Redux (variations) and Kontext (edit an input image by instruction) are documented commands. For continuity across storyboard frames, Kontext from one approved reference is the in-repo route. That use is proposed here, not tested.
- The dev-or-schnell choice is also a rights choice. Only schnell is Apache-2.0. Kontext, Fill, Canny, Depth, Redux and Krea all carry the dev non-commercial license, so changing tool inside the family does not change the terms.
- Weights are fetched automatically to checkpoints/ unless FLUX_MODEL and FLUX_AE are set. docs/text-to-image.md lists sha256 values; pin the variant and hash in the character manifest so a reference sheet can be regenerated.

## Examples

1. **Independent** Run `python -m flux t2i --name flux-schnell --prompt "front, side and back view of a fox courier in a yellow raincoat, flat gray background"` to make a first reference sheet.
2. **Combined** Proposed handoff: make an approved front view with flux, edit it with Kontext into side and back views, and feed the front view to hunyuan3d-2-1 for a base mesh that Blender then cleans up.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs multi-gigabyte gated weights and a CUDA GPU that is shared; not downloaded for documentation.

## Security, privacy and licensing

- Downloads multi-gigabyte weights from Hugging Face at first run and can use HF_TOKEN (src/flux/util.py).
- The Gradio demo has a --share option that creates a public link; leave it off for unreleased material.
- TensorRT setup pulls an NVIDIA PyTorch image through enroot with an NGC token.
- Local inference sends no prompts anywhere. --track_usage reports usage to the BFL API and needs BFL_API_KEY (README).
- src/flux/content_filters.py defines prompts for checking text and images for copyrighted characters, logos and public figures, and imports vision-language models to run them.

**Software license** Apache-2.0 (repository code).

**Model license** FLUX.1 [schnell]: Apache-2.0. FLUX.1 [dev], Fill, Canny, Depth, Redux, Kontext and Krea: FLUX.1-dev Non-Commercial License v1.1.1..

**Commercial use** Schnell weights are Apache-2.0. All other open weights are non-commercial and non-production under the dev license; commercial use needs a license from Black Forest Labs, and its code reports usage through the BFL API. The dev license says the company claims no ownership of Outputs and lets you use them for any purpose including commercial (section 2(d)), yet section 4(a) bars using the model 'or any data produced by' it for commercial or production purposes. Treat output rights for a dev-family film as an open legal question and ask counsel before release.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| weights_download | 'The weights will be downloaded automatically to `checkpoints/` from HuggingFace' (docs/text-to-image.md) |
| model_license | 'FLUX.1 [dev] Non-Commercial License' for every open-weight row except schnell (README.md) |
| dev_license | 'solely for your Non-Commercial Purposes' (model_licenses/LICENSE-FLUX1-dev, section 2(a)) |
| code_license | 'Apache License Version 2.0, January 2004' (LICENSE) |

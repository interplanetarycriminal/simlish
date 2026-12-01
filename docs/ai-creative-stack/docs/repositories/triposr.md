# TripoSR

Use for fast single-image reconstruction of an object mesh, as a quick shape study before committing to a slower generator.

> #109 · AI-assisted 3D asset production · Source M (character studio, V10) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/VAST-AI-Research/TripoSR)
- Verified 2026-11-30 against default branch `main` at [`107cefdc244c`](https://github.com/VAST-AI-Research/TripoSR/commit/107cefdc244c39106fa830359024f6a2f1c78871).
- GitHub reports archive state **false** and a repository push at `2026-06-04T07:11:09Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/README.md)
- [LICENSE](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/LICENSE)
- [requirements.txt](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/requirements.txt)
- [run.py](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/run.py)
- [gradio_app.py](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/gradio_app.py)
- [README.md](https://huggingface.co/stabilityai/TripoSR/raw/main/README.md)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Python 3.8 or later; PyTorch built for the same CUDA major version as the installed CUDA (a mismatch breaks torchmcubes); setuptools upgraded; torchmcubes built from a Git URL. requirements.txt pins transformers 4.35.0, trimesh 4.0.5, Pillow 10.1.0, omegaconf 2.3.0, einops 0.7.0, xatlas 0.0.9 and moderngl 5.10.0; rembg, gradio, huggingface-hub and imageio[ffmpeg] are unpinned.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** python run.py examples/chair.png --output-dir output/. Defaults: --mc-resolution 256, --foreground-ratio 0.85, --model-save-format obj (obj or glb), vertex colors. --bake-texture writes a UV atlas and texture.png (--texture-resolution 2048); --render saves a NeRF video; --no-remove-bg expects an RGB image on a gray background.
- **Credentials and services** None documented for the code. The model card lists gating form fields; the HF API reported gated false.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU recommended; run.py switches to CPU when CUDA is unavailable |
| Minimum VRAM | 6 GB |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | model.ckpt is 1.68 GB on Hugging Face (stabilityai/TripoSR, HF API). |
| CPU fallback | run.py sets the device to cpu when torch.cuda.is_available() is false; CPU speed is not documented. |
| Training versus inference | Inference. Author-reported: under 0.5 s on an NVIDIA A100 (README). Training took 5 days on 22 nodes of 8 A100 40 GB GPUs (HF model card). |
| Weights | Hugging Face stabilityai/TripoSR (model.ckpt and config.yaml) (public (the card defines gating form fields, but the HF API reports gated false on 2026-11-30)) |
| Weights size | 1.68 GB (model.ckpt) |
| Notes | The 6 GB figure is the README's stated footprint for default options and one image. --chunk-size (default 8192) trades VRAM for time; --mc-resolution defaults to 256. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install --upgrade setuptools
# install PyTorch for your CUDA version first
pip install -r requirements.txt
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | One or more images; the background is removed by rembg unless --no-remove-bg, With --no-remove-bg, an RGB image of a properly sized foreground on gray |
| Output | Mesh as OBJ or GLB with vertex colors by default, With --bake-texture, a mesh with xatlas UVs plus texture.png, Processed input image and optional render frames and MP4 |
| Primary | Image-to-3D |
| Supporting | Texturing |

Skip when you need fine detail, clean topology or exact proportions; this is a fast shape study and the visible side is the only evidenced side. Consider [stable-fast-3d](stable-fast-3d.md), [triposg](triposg.md), [hunyuan3d-2](hunyuan3d-2.md), [hunyuan3d-2-1](hunyuan3d-2-1.md), [trellis](trellis.md). Complementary tools include [trimesh](trimesh.md), [blender](blender.md), [blender-mcp](blender-mcp.md), [three-js](three-js.md), [unirig](unirig.md).

TripoSR is a feed-forward reconstruction (LRM family) that predicts surface color. TripoSG (id triposg) is a separate Tripo repository: its README describes shape synthesis with a 1.5B rectified-flow model and shows no texture step. The two share a vendor and a naming style, not weights, CLI or output type; do not mix them. The Hugging Face card names Stable Fast 3D as the follow-up from Stability.

- Skip if you need PBR maps: the documented outputs are vertex colors or a baked color atlas.
- Skip if you want the vendor's current model: the model card itself points to SF3D for faster generation and more game-ready assets.

## Craft notes

- The input is flattened onto 50 percent gray after background removal and the subject is rescaled to a foreground ratio of 0.85; give it a clean, centered cutout instead of a busy photo.
- The default mesh has vertex colors only. --bake-texture adds a 2048 px atlas with xatlas UVs, which is what a glTF viewer or a rigger needs.
- The README reports under 0.5 s on an A100 (author-reported), so it is cheap to try several crops of one concept; judge hidden surfaces separately because only the visible side is evidenced.

## Examples

1. **Independent** Run python run.py concept_front.png --bake-texture --model-save-format glb --output-dir out/ to get a UV-mapped GLB draft in one command.
2. **Combined** Proposed handoff: use TripoSR to block out silhouette variants of the armored character, pick one, then rebuild clean topology in Blender for the rigger.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs a torchmcubes build and a 1.7 GB checkpoint download; not run for documentation.

## Security, privacy and licensing

- The checkpoint is a PyTorch model.ckpt file (pickle-based); load it only from the official Hugging Face repository.
- requirements.txt installs torchmcubes from a Git URL and leaves rembg, gradio and huggingface-hub unpinned.
- gradio_app.py has --listen (binds 0.0.0.0) and --share (public Gradio link) flags; leave both off.
- Local run after the model download; --share would route the demo and uploaded images through Gradio's relay.
- rembg and Hugging Face downloads contact their hosts on first use.

**Software license** MIT (code and model; Copyright 2024 Tripo AI and Stability AI).

**Model license** MIT (HF metadata and model card).

**Commercial use** MIT for code and weights per the README and model card. Training-data terms (Objaverse per the model card) are not reviewed here. The model card points to Stable Fast 3D as the newer model; that one has a separate Stability AI Community License (see the stable-fast-3d guide).

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| hardware | 'takes about 6GB VRAM for a single image input' (README.md) |
| speed | 'less than 0.5 seconds on an NVIDIA A100 GPU' (README.md) |
| defaults | '--model-save-format' default 'obj'; '--mc-resolution' default 256 (run.py) |
| license | 'The model is released under the MIT license' (README.md); MIT text (LICENSE) |
| gradio | '--listen' binds 0.0.0.0; '--share' enables public sharing (gradio_app.py) |
| successor | Model card: 'Try our new model: SF3D' (stabilityai/TripoSR README) |

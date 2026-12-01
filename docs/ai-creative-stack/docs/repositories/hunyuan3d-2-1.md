# Hunyuan3D 2.1

Use for turning one image into a 3D shape and, as a separate stage, painting a mesh with PBR textures.

> #78 · AI-assisted 3D asset production · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1)
- Verified 2026-11-30 against default branch `main` at [`82920d643c0d`](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/commit/82920d643c0dc2f7bfd7255f45f62d386edfe60c).
- GitHub reports archive state **false** and a repository push at `2025-10-17T10:10:07Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/82920d643c0dc2f7bfd7255f45f62d386edfe60c/README.md)
- [LICENSE](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/82920d643c0dc2f7bfd7255f45f62d386edfe60c/LICENSE)
- [Notice.txt](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/82920d643c0dc2f7bfd7255f45f62d386edfe60c/Notice.txt)
- [requirements.txt](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/82920d643c0dc2f7bfd7255f45f62d386edfe60c/requirements.txt)
- [textureGenPipeline.py](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/82920d643c0dc2f7bfd7255f45f62d386edfe60c/hy3dpaint/textureGenPipeline.py)
- [uvwrap_utils.py](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/82920d643c0dc2f7bfd7255f45f62d386edfe60c/hy3dpaint/utils/uvwrap_utils.py)
- [simplify_mesh_utils.py](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/82920d643c0dc2f7bfd7255f45f62d386edfe60c/hy3dpaint/utils/simplify_mesh_utils.py)
- [Hunyuan3D-2.1](https://huggingface.co/api/models/tencent/Hunyuan3D-2.1)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** macOS, Windows, Linux.
- **Runtime** Python 3.10 and PyTorch 2.5.1+cu124 (the tested stack). requirements.txt pins about 54 packages and adds Tencent and Aliyun pip mirrors. The paint stage compiles hy3dpaint/custom_rasterizer and runs compile_mesh_painter.sh, and needs RealESRGAN_x4plus.pth downloaded into hy3dpaint/ckpt.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Python API: Hunyuan3DDiTFlowMatchingPipeline.from_pretrained('tencent/Hunyuan3D-2.1') for shape, then Hunyuan3DPaintPipeline(Hunyuan3DPaintConfig(max_num_view=6, resolution=512)) called with mesh_path and image_path. Or `python3 gradio_app.py --model_path tencent/Hunyuan3D-2.1 --subfolder hunyuan3d-dit-v2-1 --texgen_model_path tencent/Hunyuan3D-2.1 --low_vram_mode`.
- **Credentials and services** None stated; weights are public on Hugging Face.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU |
| Minimum VRAM | 10 GB |
| Recommended VRAM | 29 GB |
| System RAM | Not documented |
| Storage | About 14.9 GB for the tencent/Hunyuan3D-2.1 repository (HF API, 2026-11-30), plus DINOv2-giant and RealESRGAN weights for painting. |
| CPU fallback | not documented; the paint config sets device 'cuda' |
| Training versus inference | Inference is documented; the README says full weights and training code are released. |
| Weights | Hugging Face tencent/Hunyuan3D-2.1: hunyuan3d-dit-v2-1 (Shape, 3.3B), hunyuan3d-paintpbr-v2-1 (Paint, 2B), hunyuan3d-vae-v2-1 (public; the paint config also loads facebook/dinov2-giant) |
| Weights size | About 14.9 GB total; shape DiT checkpoint 7.37 GB; paint UNet 3.93 GB (HF API) |
| Notes | README: 'It takes 10 GB VRAM for shape generation, 21GB for texture generation and 29GB for shape and texture generation in total.' The Gradio command shows a --low_vram_mode flag. These are upstream figures. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install torch==2.5.1 torchvision==0.20.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
cd hy3dpaint/custom_rasterizer && pip install -e . && cd ../..
cd hy3dpaint/DifferentiableRenderer && bash compile_mesh_painter.sh && cd ../..
wget https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth -P hy3dpaint/ckpt
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | One image, For painting: a mesh file path (loaded with trimesh or pymeshlab) plus a reference image |
| Output | Untextured mesh from the shape stage, Textured OBJ and GLB from the paint stage (PBR textures per README) |
| Primary | Image-to-3D, Texturing |
| Supporting | UV unwrapping |

Skip if the product ships in the EU, UK or South Korea, or you cannot meet the Tencent license; the Output restriction is territorial too. Consider [triposg](triposg.md), [trellis-2](trellis-2.md), [stable-fast-3d](stable-fast-3d.md), [sam-3d-objects](sam-3d-objects.md), [hunyuan3d-2](hunyuan3d-2.md), [trellis](trellis.md), [triposr](triposr.md). Complementary tools include [flux](flux.md), [blender](blender.md), [unirig](unirig.md).

Shape and paint are separate pipelines. Paint accepts any mesh path, but it remeshes and re-unwraps by default (see craft notes). Handoff to Blender is by OBJ or GLB.

- Skip the paint stage on a mesh you have already retopologized, rigged or UV-mapped unless you accept a new topology and UVs; bake textures back instead.
- Skip single-session shape plus paint on a card with less than 29 GB of VRAM; run the stages one after the other.

## Craft notes

- Two models, two jobs: Hunyuan3D-Shape-v2-1 (3.3B) makes the mesh and Hunyuan3D-Paint-v2-1 (2B) paints PBR textures. The manual's 10, 21 and 29 GB VRAM figures are the README's own.
- The paint pipeline does not respect an existing topology. In textureGenPipeline.py `use_remesh` defaults to True, which writes white_mesh_remesh.obj and decimates to 40,000 faces when the mesh is larger. Then mesh_uv_wrap runs xatlas on every mesh, remeshed or not. Paint before retopology and rigging, or bake the texture onto your own mesh and UVs.
- Paint config defaults to a 4096 texture and a 2048 render size, and the README example selects 6 views (max_num_view=6, resolution=512). Check seams and the back of the character from the camera angles you will actually film.

## Examples

1. **Independent** Run the shape pipeline on assets/demo.png, then paint the result with Hunyuan3DPaintPipeline using the same image.
2. **Combined** Proposed handoff: generate a flux reference sheet, produce a textured base mesh here, then retopologize in blender and rebake before rigging with unirig.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs 10 to 29 GB of VRAM, native compilation and about 15 GB of weights; not downloaded for documentation.

## Security, privacy and licensing

- Compiles native extensions (custom_rasterizer, mesh painter) and downloads a Real-ESRGAN checkpoint with wget during setup.
- requirements.txt adds --extra-index-url mirrors.cloud.tencent.com and mirrors.aliyun.com, so pip can resolve packages from those indexes as well as PyPI; use a locked, isolated environment.
- Checkpoints include .ckpt and .bin files (pickle-based formats). The Gradio app serves a local web UI.
- Runs locally. The license asks you to disclose the real service provider to end users if you build a service on it (section 3(e)).

**Software license** Tencent Hunyuan 3D 2.1 Community License Agreement (LICENSE); third-party components in Notice.txt keep their own licenses. GitHub label NOASSERTION..

**Model license** Tencent Hunyuan 3D 2.1 Community License Agreement (HF API tag 'tencent-hunyuan-community').

**Commercial use** The license is territory-limited: Territory excludes the EU, UK and South Korea, and section 5(c) forbids using the Works, Output or results outside it. A separate Tencent license is needed above 1 million monthly active users (section 4). Section 5(b) forbids using the Works or any Output to improve another AI model. Section 3(e) requires disclosing the actual service provider and implying no Tencent endorsement. Tencent claims no rights in Outputs (6(d)). Review before any commercial or EU distribution.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| hardware | 'It takes 10 GB VRAM for shape generation, 21GB for texture generation' (README.md) |
| territory | 'Any such use outside the Territory is unlicensed and unauthorized under this Agreement.' (LICENSE 5(c)) |
| no_model_training | 'to improve any other AI model' is barred for the Works and Output (LICENSE 5(b)) |
| remesh_default | `use_remesh=True` in __call__ and `target_count=40000` (textureGenPipeline.py, simplify_mesh_utils.py) |

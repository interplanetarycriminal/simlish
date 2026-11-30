# TRELLIS

Use for generating a textured mesh, 3D Gaussians or a radiance field from one image, or from several images of one object, as a draft base for a character or prop that must be cleaned before rigging.

> #108 · AI-assisted 3D asset production · Source M (character studio, V10) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/microsoft/TRELLIS)
- Verified 2026-11-30 against default branch `main` at [`193e0502b5cb`](https://github.com/microsoft/TRELLIS/commit/193e0502b5cb3eb5997ec457d5340e95d09b158e).
- GitHub reports archive state **false** and a repository push at `2026-10-27T05:03:08Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/microsoft/TRELLIS/blob/193e0502b5cb3eb5997ec457d5340e95d09b158e/README.md)
- [LICENSE](https://github.com/microsoft/TRELLIS/blob/193e0502b5cb3eb5997ec457d5340e95d09b158e/LICENSE)
- [setup.sh](https://github.com/microsoft/TRELLIS/blob/193e0502b5cb3eb5997ec457d5340e95d09b158e/setup.sh)
- [trellis_image_to_3d.py](https://github.com/microsoft/TRELLIS/blob/193e0502b5cb3eb5997ec457d5340e95d09b158e/trellis/pipelines/trellis_image_to_3d.py)
- [TRELLIS-image-large](https://huggingface.co/api/models/microsoft/TRELLIS-image-large)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Linux.
- **Runtime** Linux (tested; Windows setup is pointed to an issue and called not fully tested); NVIDIA GPU with at least 16 GB; CUDA Toolkit 11.8 or 12.2 tested; Python 3.8 or later (setup.sh --new-env creates a conda env 'trellis', default PyTorch 2.4.0 with CUDA 11.8); flash-attn by default or xformers with ATTN_BACKEND=xformers; extensions built from source: diffoctreerast, spconv, mip-splatting, kaolin, nvdiffrast. The image pipeline also loads DINOv2 through torch.hub and uses rembg.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** TrellisImageTo3DPipeline.from_pretrained('microsoft/TRELLIS-image-large'), then pipeline.run(image, seed=1) with optional sparse_structure_sampler_params (steps 12, cfg_strength 7.5) and slat_sampler_params (steps 12, cfg_strength 3). Set SPCONV_ALGO=native for a single run. GLB export takes simplify (0.95 in the example) and texture_size (1024).
- **Credentials and services** None documented; TRELLIS-image-large is public.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU |
| Minimum VRAM | 16 GB |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | About 3.3 GB for TRELLIS-image-large (HF API file sizes, 2026-11-30); DINOv2 and rembg weights are fetched at run time; text models are separate repositories. |
| CPU fallback | not documented |
| Training versus inference | Inference needs a 16 GB+ NVIDIA GPU, verified on A100 and A6000. Training code is included (Linux, A100 GPUs, multi-node), with dataset toolkits for TRELLIS-500K. |
| Weights | Hugging Face microsoft/TRELLIS-image-large (public, safetensors); text models TRELLIS-text-base, -large and -xlarge; DINOv2 through torch.hub from facebookresearch/dinov2 (public) |
| Weights size | About 3.3 GB for TRELLIS-image-large (1.2B parameters) |
| Notes | No generation speed figure in the README. TRELLIS.2 (separate repository) raises the floor to 24 GB. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone --recurse-submodules https://github.com/microsoft/TRELLIS.git
cd TRELLIS
. ./setup.sh --new-env --basic --xformers --flash-attn --diffoctreerast --spconv --mipgaussian --kaolin --nvdiffrast
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | One image, background removed by rembg, Several images of one object (tuning-free multi-image conditioning), A text prompt through the text models (less detailed) |
| Output | GLB with a baked texture from postprocessing_utils.to_glb, 3D Gaussians as PLY, Preview videos of the Gaussian, radiance field and mesh outputs |
| Primary | Image-to-3D |
| Supporting | Texturing |

Skip when you have under 16 GB of VRAM or no Linux machine; TRELLIS.2 and Hunyuan3D 2.1 need more, so a small-GPU job belongs to TripoSR or Stable Fast 3D. Consider [trellis-2](trellis-2.md), [triposr](triposr.md), [hunyuan3d-2](hunyuan3d-2.md), [stable-fast-3d](stable-fast-3d.md), [hunyuan3d-2-1](hunyuan3d-2-1.md), [triposg](triposg.md). Complementary tools include [comfyui-3d-pack](comfyui-3d-pack.md), [unirig](unirig.md), [trimesh](trimesh.md), [blender](blender.md), [blender-mcp](blender-mcp.md), [three-js](three-js.md), [gltf-blender-io](gltf-blender-io.md).

This is the first-generation repository. TRELLIS.2 (id trellis-2) is a separate repository with a 4B model, a 24 GB floor, the O-Voxel representation and PBR GLB output; they share a name and an author group, not an API. Per the trellis-2 record, ComfyUI-3D-Pack supports TRELLIS v1, not TRELLIS.2. The GLB comes from the Gaussian and mesh outputs together, so it is a draft mesh with baked color: no deformation topology, no PBR maps documented, hidden surfaces inferred.

- Skip if the character must deform and you have no retopology budget: use the mesh as a sculpt reference or a rigid prop.
- Skip if you want text-to-3D as the main route: the README itself recommends generating an image first and using the image model.

## Craft notes

- Image conditioning is the main path: the README recommends rendering an image with a text-to-image model and then using the image model, because the text models (342M to 2.0B parameters) are less creative and detailed.
- One run yields three representations (Gaussians, radiance field, mesh). The GLB is extracted from the Gaussian and mesh together with simplify=0.95 and texture_size=1024 in the example, so treat its texture as baked color, not authored PBR.
- Multi-image conditioning is a tuning-free algorithm, not a trained model; the README warns it may not give the best result for all inputs.

## Examples

1. **Independent** Run example.py on a front three-quarter concept image of an armored figure with seed 1 and export sample.glb at texture_size 1024 as a modeling reference.
2. **Combined** Proposed handoff: generate the armored character's base with TRELLIS, measure it with trimesh, retopologize it in Blender and give the clean mesh to the rigger; compare the same image against Hunyuan3D-2 and TripoSR first.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs a 16 GB+ NVIDIA GPU, a Linux CUDA build chain and multi-gigabyte weights; not run for documentation.

## Security, privacy and licensing

- setup.sh builds CUDA extensions from several GitHub repositories, installs a pinned utils3d commit from GitHub and runs sudo apt install for libjpeg-dev; its ROCm branch also runs chmod -R 777 on a copied folder under /tmp/extensions.
- The image pipeline downloads DINOv2 through torch.hub from facebookresearch/dinov2 and uses rembg's own model download; TRELLIS weights are safetensors.
- Runs locally after downloads; no telemetry code was found in the README, setup.sh or pipeline files read.
- The Hugging Face Space demo is a hosted option: images sent there leave the machine.

**Software license** MIT (code and models). The submodules diffoctreerast and the modified FlexiCubes carry their own licenses..

**Model license** MIT (HF metadata for TRELLIS-image-large).

**Commercial use** MIT for the code and released models allows commercial use. The README names diffoctreerast and a modified FlexiCubes as submodules under different licenses (texts not inspected). The TRELLIS-500K training set is assembled from Objaverse(XL), ABO, 3D-FUTURE, HSSD and Toys4k, each with its own terms (DATASET.md, not reviewed). The README does not address rights in generated outputs, so check them before shipping a character that must be original.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| hardware | 'An NVIDIA GPU with at least 16GB of memory is necessary.' (README.md) |
| supported_platforms | 'The code is currently tested only on Linux.' (README.md) |
| license | 'licensed under the MIT License' with named submodule exceptions (README.md) |
| model_license | HF API tags 'license:mit', gated False (microsoft/TRELLIS-image-large) |
| text_models | 'always recommended to use the image conditioned version' (README.md) |
| background_removal | 'rembg.new_session('u2net')' (trellis/pipelines/trellis_image_to_3d.py) |

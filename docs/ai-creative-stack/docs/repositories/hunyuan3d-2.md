# Hunyuan3D-2

Use for image-to-shape generation and separate texture synthesis, including texturing a hand-made mesh, as the generator option for the modeler role when the Tencent license fits.

> #110 · AI-assisted 3D asset production · Source M (character studio, V10) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/Tencent-Hunyuan/Hunyuan3D-2)
- Verified 2026-11-30 against default branch `main` at [`f8db63096c82`](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/commit/f8db63096c8282cb27354314d896feba5ba6ff8a).
- GitHub reports archive state **false** and a repository push at `2025-10-28T09:58:12Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/f8db63096c8282cb27354314d896feba5ba6ff8a/README.md)
- [LICENSE](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/f8db63096c8282cb27354314d896feba5ba6ff8a/LICENSE)
- [NOTICE](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/f8db63096c8282cb27354314d896feba5ba6ff8a/NOTICE)
- [requirements.txt](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/f8db63096c8282cb27354314d896feba5ba6ff8a/requirements.txt)
- [api_server.py](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/f8db63096c8282cb27354314d896feba5ba6ff8a/api_server.py)
- [blender_addon.py](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/f8db63096c8282cb27354314d896feba5ba6ff8a/blender_addon.py)
- [Hunyuan3D-2](https://huggingface.co/api/models/tencent/Hunyuan3D-2)

## Runtime, hardware and setup

- **Type** model family and inference code. Primary language Python.
- **Platforms** Linux, Windows, macOS.
- **Runtime** Python with PyTorch installed from pytorch.org, then pip install -r requirements.txt and pip install -e . Texture generation also needs two CUDA extensions built from the repository (hy3dgen/texgen/custom_rasterizer and differentiable_renderer, each with python setup.py install). requirements.txt is unpinned and lists diffusers, transformers, trimesh, pymeshlab, pygltflib and xatlas, with gradio, fastapi, uvicorn, rembg and onnxruntime for the demo.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Hunyuan3DDiTFlowMatchingPipeline.from_pretrained('tencent/Hunyuan3D-2') returns a trimesh mesh; Hunyuan3DPaintPipeline textures it. gradio_app.py takes --model_path, --subfolder, --texgen_model_path, --low_vram_mode and --enable_flashvdm. api_server.py defaults to host 0.0.0.0, port 8081 and model Hunyuan3D-2mini (the README example uses port 8080, which is also the Blender add-on's default URL).
- **Credentials and services** None documented.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU |
| Minimum VRAM | 6 GB |
| Recommended VRAM | 16 GB |
| System RAM | Not documented |
| Storage | tencent/Hunyuan3D-2 holds about 75 GB of files across variants (HF API): dit-v2-0 24.6 GB in several precisions, paint-v2-0 9.2 GB, delight 4.3 GB, VAE 0.9 GB. A pipeline loads only the folders it needs. |
| CPU fallback | not documented |
| Training versus inference | Inference and fine-tuning code are released; the README's open-source plan lists inference code, checkpoints, report, ComfyUI and finetuning as done and TensorRT as open. |
| Weights | Hugging Face tencent/Hunyuan3D-2 (plus Hunyuan3D-2mini and Hunyuan3D-2mv) (public (HF API gated false)) |
| Weights size | dit-v2-0 24.6 GB across precision files, paint-v2-0 9.2 GB, delight 4.3 GB, VAE 0.9 GB (HF API file sizes) |
| Notes | README: 6 GB VRAM for shape generation and 16 GB for shape and texture together. gradio_app.py has --low_vram_mode and --enable_flashvdm (Turbo). Variants: mini (0.6B shape), mv (1.1B, multiview) and turbo or fast distillations. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install -r requirements.txt
pip install -e .
cd hy3dgen/texgen/custom_rasterizer && python3 setup.py install && cd ../../..
cd hy3dgen/texgen/differentiable_renderer && python3 setup.py install && cd ../../..
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | One image, Multiview images (2mv models), Text, through the HunyuanDiT text-to-image step, An existing mesh to texture |
| Output | A trimesh mesh saved as GLB or OBJ, with or without texture, GLB returned by POST /generate on the API server, Texture maps from the Paint model |
| Primary | Image-to-3D, Texturing |
| Supporting | — |

Skip when you or your users are in, or sell into, the EU, UK or South Korea, or expect over 1 million monthly active users: the license excludes that territory and needs a separate Tencent grant at that scale. Consider [hunyuan3d-2-1](hunyuan3d-2-1.md), [trellis](trellis.md), [triposr](triposr.md), [triposg](triposg.md). Complementary tools include [blender](blender.md), [blender-mcp](blender-mcp.md), [three-js](three-js.md), [unirig](unirig.md), [trimesh](trimesh.md), [comfyui-3d-pack](comfyui-3d-pack.md).

Hunyuan3D 2.1 (id hunyuan3d-2-1) is a separate repository with a 3.3B shape model, a 2B Paint model that advertises PBR, 10 GB for shape, 21 GB for texture and 29 GB together, and its own license text. Do not assume 2.0 checkpoints, API or VRAM figures carry over. The pinned 2.0 README also lists 2.1 checkpoints in its model zoo with a 3.0B size, where the 2.1 README says 3.3B; trust the 2.1 repository for 2.1 facts. This 2.0 tree ships a Blender add-on (blender_addon.py), which exports the selection as GLB, posts it to api_server.py and imports the result; the 2.1 tree has an api_server.py but no blender_addon.py.

- Skip if you need PBR maps: 2.0 describes Paint as texture generation, while 2.1 is the release that advertises PBR material.
- Skip if outputs will train, tune or distill another model: the license forbids using outputs to improve other AI models.

## Craft notes

- Two stages: Hunyuan3D-DiT makes a bare mesh and Hunyuan3D-Paint textures it. Paint also works on a handmade mesh, so a modeler who sculpts clean topology can use it for texture only (examples folder).
- The model zoo has turbo, fast, mini and multiview variants; the folder you pass as --subfolder changes speed and VRAM, so record the checkpoint with every output.
- The Blender add-on is a network bridge to api_server.py: it exports the selection as GLB with bpy.ops.export_scene.gltf and posts it, so secure the server before using it.

## Examples

1. **Independent** Run Hunyuan3DDiTFlowMatchingPipeline on a concept image to get a mesh, save it as GLB, then texture it with Hunyuan3DPaintPipeline.
2. **Combined** Proposed handoff: sculpt or retopologize clean armor in Blender, send it through the Paint pipeline for texture only, then bring the textured GLB back for the rigger.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs a 16 GB+ NVIDIA GPU, compiled CUDA extensions, tens of gigabytes of weights and acceptance of the Tencent license; not run for documentation.

## Security, privacy and licensing

- api_server.py defaults to host 0.0.0.0 with CORS allow_origins set to '*' and no authentication; bind it to 127.0.0.1 or firewall it before use.
- Weights include pickle-based .ckpt files (dit folders) and pytorch_model.bin files (paint folders).
- The texture extensions are compiled from the repository with setup.py install.
- Local use keeps images on the machine; the Official Site and Hugging Face Space are hosted alternatives that upload them.
- api_server.py serves /generate to anyone who can reach the port.

**Software license** Tencent Hunyuan 3D 2.0 Community License Agreement (LICENSE, NOTICE). The GitHub label NOASSERTION reflects this custom text. Third-party components in NOTICE keep their own licenses, for example Stable Diffusion under MIT and CreativeML Open RAIL++-M..

**Model license** The same Tencent Hunyuan 3D 2.0 Community License (HF tag license:other).

**Commercial use** Not an open-source license. The grant is for a Territory that excludes the European Union, United Kingdom and South Korea. If the licensee's products had more than 1 million monthly active users in the month before the release date, a separate license from Tencent is required. Outputs and results may not be used to improve any other AI model, and use outside the Territory is unlicensed. Distribution carries notice and disclosure duties. Tencent claims no rights in outputs. Read it against your market and use before choosing this over MIT-licensed generators.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| hardware | '6 GB VRAM for shape generation and 16 GB for shape and texture' (README.md) |
| license | 'DOES NOT APPLY IN THE EUROPEAN UNION, UNITED KINGDOM AND SOUTH KOREA' (LICENSE) |
| outputs_clause | 'must not use ... Output ... to improve any other AI model' (LICENSE, 5.b) |
| api_server | '--host' default '0.0.0.0'; CORS allow_origins ['*'] (api_server.py) |
| model_license | HF API tag 'license:other', gated False (tencent/Hunyuan3D-2) |
| platforms | 'supports Macos, Windows, Linux' (README.md) |

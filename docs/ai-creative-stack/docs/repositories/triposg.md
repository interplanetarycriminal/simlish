# TripoSG

Use for generating an untextured 3D shape from one image, or from a scribble plus a text prompt, as a base for cleanup in Blender.

> #77 · AI-assisted 3D asset production · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/VAST-AI-Research/TripoSG)
- Verified 2026-11-30 against default branch `main` at [`fc5c40990181`](https://github.com/VAST-AI-Research/TripoSG/commit/fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c).
- GitHub reports archive state **false** and a repository push at `2025-04-18T06:58:52Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/VAST-AI-Research/TripoSG/blob/fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c/README.md)
- [LICENSE](https://github.com/VAST-AI-Research/TripoSG/blob/fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c/LICENSE)
- [NOTICE](https://github.com/VAST-AI-Research/TripoSG/blob/fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c/NOTICE)
- [LICENSE](https://github.com/VAST-AI-Research/TripoSG/blob/fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c/triposg/LICENSE)
- [inference_triposg.py](https://github.com/VAST-AI-Research/TripoSG/blob/fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c/scripts/inference_triposg.py)
- [requirements.txt](https://github.com/VAST-AI-Research/TripoSG/blob/fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c/requirements.txt)
- [TripoSG](https://huggingface.co/api/models/VAST-AI/TripoSG)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Python 3.10 (conda suggested), PyTorch with a matching CUDA build, then requirements.txt (diffusers, transformers, trimesh, pymeshlab, diso, peft and others; numpy pinned to 1.22.3). The inference script sets device to cuda and runs in float16.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `python -m scripts.inference_triposg --image-input in.png --output-path out.glb [--faces N --seed 42 --num-inference-steps 50 --guidance-scale 7.0]`; `python -m scripts.inference_triposg_scribble --image-input scribble.png --prompt "..." --scribble-conf 0.3`.
- **Credentials and services** None stated; weights are public on Hugging Face.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU |
| Minimum VRAM | 8 GB |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | About 7.95 GB for the VAST-AI/TripoSG repository (HF API, 2026-11-30), plus RMBG-1.4 and the scribble model if used. |
| CPU fallback | not documented; scripts/inference_triposg.py hard-codes device 'cuda' |
| Training versus inference | Inference only in this repository. The full VAE encoder path needs torch-cluster and a source edit (README tips). |
| Weights | Hugging Face VAST-AI/TripoSG (image), VAST-AI/TripoSG-scribble, briaai/RMBG-1.4 (background removal) (public; downloaded automatically by snapshot_download at first run) |
| Weights size | About 7.95 GB for VAST-AI/TripoSG (transformer 5.76 GB, DINOv2 encoder 1.22 GB, VAE 0.97 GB; HF API) |
| Notes | README states 'CUDA-enabled GPU with at least 8GB VRAM'. The 1.5B-parameter rectified-flow model uses 2048 latent tokens; the scribble model is CFG-distilled with 512 tokens. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/VAST-AI-Research/TripoSG.git
cd TripoSG
pip install torch torchvision --index-url https://download.pytorch.org/whl/{your-cuda-version}
pip install -r requirements.txt
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | One RGB or RGBA image of a single subject, Scribble image plus text prompt (TripoSG-scribble) |
| Output | GLB mesh (geometry only: vertices and faces written through trimesh, no UVs or texture) |
| Primary | Image-to-3D |
| Supporting | — |

Skip if you need a textured or animation-ready character straight from the generator; TripoSG makes shape only. Consider [hunyuan3d-2-1](hunyuan3d-2-1.md), [trellis-2](trellis-2.md), [stable-fast-3d](stable-fast-3d.md), [sam-3d-objects](sam-3d-objects.md), [hunyuan3d-2](hunyuan3d-2.md), [trellis](trellis.md), [triposr](triposr.md). Complementary tools include [flux](flux.md), [unirig](unirig.md), [trimesh](trimesh.md), [blender](blender.md), [comfyui](comfyui.md).

GLB output opens in Blender. The mesh is a triangle surface without UVs or material: plan retopology, unwrapping and texturing in Blender, or paint it with a stage such as Hunyuan3D-Paint.

- Skip if the product must ship in the EU, UK or South Korea without checking the Tencent FlashVDM license territory.
- Skip for dimensional or mechanical parts: a generator cannot hold a tolerance. Model those from numbers.

## Craft notes

- TripoSG makes shape only. The script builds a trimesh from vertices and faces and exports it, so the GLB has no UVs and no material. Texture and UVs are a later stage, which confirms the manual's warning not to assume a textured, animation-ready character.
- The script removes the background with RMBG-1.4 and composites on white before inference, so a clear single subject on a clean background helps. `--faces N` decimates afterward with pymeshlab quadric edge collapse; that is triangle reduction, not deformation topology.
- Defaults are 50 steps, guidance 7.0 and seed 42, so a recorded seed reproduces a mesh on the same stack. The TripoSG-scribble model (April 2025) is a faster 512-token block-out from a scribble and a prompt.

## Examples

1. **Independent** Run `python -m scripts.inference_triposg --image-input assets/example_data/hjswed.png --faces 5000 --output-path output.glb` to get a decimated GLB.
2. **Combined** Proposed handoff: generate a base shape from an approved flux reference view, retopologize and unwrap it in blender, then rig it with unirig.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs a CUDA GPU and about 8 GB of weights; not downloaded for documentation.

## Security, privacy and licensing

- Downloads weights from Hugging Face at first run (snapshot_download) and loads a vendored pipeline; the main weights are safetensors per the HF file list.
- requirements.txt pins numpy==1.22.3 and needs compiled extensions such as diso; use a dedicated environment.
- Runs locally; input images are processed on your machine. Hosted demos on Hugging Face Spaces are separate services.

**Software license** MIT (LICENSE) for the repository, with third-party code listed in NOTICE: RMBG (bria-rmbg-1.4), diffusers (Apache-2.0), and Tencent HunyuanDiT and FlashVDM derived code under Tencent community licenses (triposg/LICENSE is the FlashVDM license)..

**Model license** MIT (HF API tag 'license:mit' on VAST-AI/TripoSG).

**Commercial use** The top-level license is MIT, but NOTICE says the code contains FlashVDM-derived and HunyuanDiT-derived parts. triposg/LICENSE is the Tencent Hunyuan FlashVDM Community License: its territory excludes the EU, UK and South Korea, and a license from Tencent is needed above 1 million monthly active users. The background-removal model RMBG-1.4 has its own license. Review all three before shipping a product or a service.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| hardware | 'CUDA-enabled GPU with at least 8GB VRAM' (README.md) |
| output | mesh built with trimesh.Trimesh(vertices, faces) and exported (scripts/inference_triposg.py) |
| flashvdm_license | 'DOES NOT APPLY IN THE EUROPEAN UNION, UNITED KINGDOM AND SOUTH KORE' (triposg/LICENSE) |
| rmbg | 'License: bria-rmbg-1.4' (NOTICE) |

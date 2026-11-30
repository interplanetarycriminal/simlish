# Audio2Face-3D

Use for generating facial animation (lip sync and emotion) from approved speech audio through NVIDIA's Audio2Face-3D SDK, plugins or microservice.

> #82 · Character performance and filmmaking · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/NVIDIA/Audio2Face-3D)
- Verified 2026-11-30 against default branch `release` at [`4d61b6b81ad7`](https://github.com/NVIDIA/Audio2Face-3D/commit/4d61b6b81ad7b5108512ea0eab10d8712ea4a236).
- GitHub reports archive state **false** and a repository push at `2025-09-24T23:18:36Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/NVIDIA/Audio2Face-3D/blob/4d61b6b81ad7b5108512ea0eab10d8712ea4a236/README.md)
- [Audio2Face-3D-v3.0](https://huggingface.co/api/models/nvidia/Audio2Face-3D-v3.0)
- [Audio2Emotion-v2.2](https://huggingface.co/api/models/nvidia/Audio2Emotion-v2.2)

## Runtime, hardware and setup

- **Type** hub of SDKs, plugins and models.
- **Platforms** Autodesk Maya (Maya ACE plugin), Unreal Engine 5.4, 5.5 and 5.6 (ACE plugin), Linux containers (NIM), Cross-platform C++ SDK.
- **Runtime** The pinned repository is a README hub with no code. Components live elsewhere: Audio2Face-3D SDK (C++ and Python, NVIDIA GPU acceleration with a CPU fallback), a training framework (Python and Docker), the Maya ACE plugin v2.0, the Unreal plugin v2.5 plus a separate models plugin, and a NIM gRPC container.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Choose a backend per component: the SDK in your own code, the Maya ACE plugin for authoring (exports Maya keyframes or FBX), the Unreal plugin through Blueprint nodes, or the NIM over gRPC. Models load through a JSON model card.
- **Credentials and services** None stated for the open components. The NIM runs from build.nvidia.com under NVIDIA's AI product terms.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA GPU for acceleration (SDK README text); the NIM centralizes GPU work on a server |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Audio2Face-3D v3.0 model repository is about 0.78 GB (HF API, 2026-11-30). |
| CPU fallback | The hub says the SDK has 'a CPU fallback for broader hardware support'. |
| Training versus inference | SDK, plugins and NIM do inference. A training framework (v1.0, Apache) trains custom models on your own lip-synced animation data. |
| Weights | Hugging Face nvidia/Audio2Face-3D-v3.0 (diffusion), v2.3 Mark, v2.3.1 Claire and James (regression), nvidia/Audio2Emotion-v2.2 and v3.0 (public for v3.0; Audio2Emotion v2.2 reports gated: auto (HF API)) |
| Weights size | About 0.78 GB for v3.0 (network.onnx 0.72 GB; HF API) |
| Notes | The hub states no VRAM figures. Hosted-or-local is per component: the Maya and Unreal plugins can run inference locally or against a remote microservice. |

No install command is documented upstream. Follow the pinned documentation.

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Speech audio, pre-recorded files or real-time streams |
| Output | Mesh deformation, joint transforms or blend shape weights, Maya keyframes or FBX (Maya ACE plugin) |
| Primary | Facial animation |
| Supporting | Animation |

Skip if you need a ready Blender add-on; none is listed. Plan a Maya FBX export or an SDK script. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [ffmpeg](ffmpeg.md).

The hub lists Maya, Unreal Engine 5 and a C++ SDK. It lists no Blender add-on, so a Blender path is a proposal: author in Maya and export FBX, or drive blend shape weights from the SDK into shape keys with your own script.

- Skip when the target character has no facial rig: shape keys, blendshapes or facial joints must exist first, and body rigging does not provide them.
- Skip remote inference for unreleased or private voice recordings unless you control the server; audio leaves the machine.

## Craft notes

- Treat it as a hub, not a tool. The NVIDIA collection spans an SDK, a training framework, Maya and Unreal plugins, a NIM and models on Hugging Face, with different licenses. Choose the component first, then the model.
- Two model families are listed: regression models (v2.3: Mark, Claire, James) and a diffusion model (v3.0), plus Audio2Emotion models that infer emotional state from audio. Audio2Emotion may be used with Audio2Face only.
- Outputs can be mesh deformation, joint transforms or blend shape weights, so the contract you map into a character is the facial channel map, not the model. Check visemes, blinks, gaze and amplitude on your rig before a full dialogue.

## Examples

1. **Independent** Use the Maya ACE plugin to generate a facial performance from a recorded line and export it as Maya keyframes or FBX.
2. **Combined** Proposed handoff: export the facial animation as FBX from Maya ACE, import it in blender, and map its blend shape weights to shape keys on the character before shot assembly.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs Maya, Unreal or an NVIDIA GPU stack and separately licensed models; the pinned repository contains only a README.

## Security, privacy and licensing

- Plugin archives download from developer.nvidia.com; the NIM is a gRPC network service in a container. Expose it only on trusted networks.
- Open models ship as ONNX and TensorRT files, not pickles (README format column).
- Voice recordings are inputs. Local inference keeps them on the machine; remote inference through the NIM or a remote Maya or Unreal setup sends audio to that server. Record consent for the voice in the performance manifest.

**Software license** No LICENSE file in the pinned tree. The README states per-component licenses: SDK MIT, training framework Apache, Maya ACE MIT, Unreal plugin MIT, NIM NVIDIA Software License Agreement and Product Specific Terms for AI Products, models NVIDIA Open Model License..

**Model license** NVIDIA Open Model License (face models, HF API tag 'other'); Audio2Emotion custom, use allowed with Audio2Face only; sample dataset evaluation only..

**Commercial use** The SDK and plugins are MIT, but each component has its own license and the NIM and Audio2Emotion models differ. The sample dataset is evaluation only. Read the license of the exact component and model you ship; the hub page itself grants nothing.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| scope | 'central hub for all official Audio2Face-3D technologies and tools' (README.md) |
| emotion_license | 'Custom (use allowed with Audio2Face only)' (README.md, Audio2Emotion row) |
| dataset_license | 'Custom (evaluation only)' (README.md, sample data row) |
| outputs | 'direct mesh deformations, joint transformations, or blend shape weights' (README.md) |

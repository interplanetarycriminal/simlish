# Hardware and execution

Most of this catalogue runs on any laptop. A few models need a large NVIDIA GPU, and one training job needs more. Plan from the numbers below, which come from each tool's pinned documentation, and never from assumptions about a particular machine.

![Hardware and execution architecture](docs/diagrams/hardware-execution.svg)

## Four tiers

| Tier | What runs there | Typical needs |
| --- | --- | --- |
| **Light** | Skills, curated lists, Spec Kit, Graphify, Claude Mem, design tools, Rough.js, Three.js, React Three Fiber, Motion, GSAP, Theatre.js, pixelfx, Phaser, Babylon.js, Matter.js, Rapier (WASM), howler.js, jsfxr, inkjs, Colyseus, Remotion, HyperFrames, FFmpeg, tldraw, Tweakpane, the DESIGN.md CLI, cinetic (plus FFmpeg 6+ and Chromium), trimesh, kit/meshgate | Node 22+ or Python 3.11+ (trimesh needs 3.10+), a browser. No GPU. |
| **Desktop editors and engines** | Godot, Bevy builds, Pixelorama, Blockbench, LDtk, inklecate (.NET 6+), Nakama (with CockroachDB or Postgres) | A desktop OS; a GPU helps editors and 3D games. Upstream states no GPU or RAM figures for these, except Nakama's instance sizes. |
| **Blender** | Authoring, validation, Cycles or EEVEE renders, Blender MCP, Blender Skills, Dream Textures, kit/meshgate's `blender-check` and `contact-sheet` | Blender (5.2 for Blender Skills; Dream Textures 3.1+). GPU helps renders and Dream Textures. meshgate renders its contact sheets on CPU, because headless GPU access depends on the build and the machine. |
| **Model inference** | Stable Fast 3D, MeshAnything V2, UniRig, TRELLIS.2, SAM 3D Objects, ComfyUI-3D-Pack, Real-ESRGAN | NVIDIA CUDA GPU, from 6 GB to 32 GB VRAM. Mostly Linux. |
| **Reconstruction training** | Gaussian Splatting | 24 GB VRAM for paper-quality training. Viewing needs far less. |
| **GPU renderer** | vork | Vulkan with hardware ray tracing (a recent NVIDIA GPU on Windows or Linux), or Metal on Apple Silicon with macOS 15+. VRAM not documented. |
| **Capture device** | 3D Model Anything's capture app | A LiDAR iPhone or iPad and Xcode to build the app; the viewer needs Node 22.12+. |

## Model requirements

Figures are what the pinned documentation states. "Not documented" means the tool's docs give no number. None of these models was run for this catalogue, and no weights were downloaded.

| Model | OS | GPU and VRAM | Python / PyTorch / CUDA | Weights | Weights access |
| --- | --- | --- | --- | --- | --- |
| [Stable Fast 3D](docs/repositories/stable-fast-3d.md) | Linux; Windows and macOS (MPS) experimental | About 6 GB per image; CPU fallback documented | Python 3.8+, PyTorch matched to CUDA | About 4.0 GB | Gated, automatic approval |
| [MeshAnything V2](docs/repositories/meshanything-v2.md) | Linux (tested Ubuntu 22) | About 8 GB, 45 s per mesh on an A6000 | Python 3.10, torch 2.1.1, CUDA 11.8, flash-attn | About 4.0 GB | Public |
| [UniRig](docs/repositories/unirig.md) | Not stated (bash launch scripts) | At least 8 GB for inference; skin training at least 60 GB | Python 3.11, PyTorch 2.3.1+, spconv, bpy 4.2 | Skeleton 1.4 GB + skin 4.4 GB | Public |
| [TRELLIS.2](docs/repositories/trellis-2.md) | Linux | At least 24 GB; tested on A100 and H100 | Python 3.10 (setup.sh), torch 2.6.0, CUDA 12.4, flash-attn 2.7.3 | About 16.2 GB, plus DINOv3 and RMBG-2.0 | Public model; dependencies gated |
| [SAM 3D Objects](docs/repositories/sam-3d-objects.md) | Linux | At least 32 GB | Python 3.11.0, PyTorch 2.5.1, CUDA 12.1, pytorch3d, Kaolin | About 13.2 GB | Gated, manual approval |
| [Gaussian Splatting](docs/repositories/gaussian-splatting.md) | Windows, Linux | Training 24 GB for paper quality; compute capability 7.0+; viewer OpenGL 4.5, 4 GB | Python 3.7, PyTorch 1.12.1, CUDA 11.6 in environment.yml (README recommends CUDA 11.8) | No network weights; optional 14 GB pre-trained scenes | Public |
| [ComfyUI-3D-Pack](docs/repositories/comfyui-3d-pack.md) | Windows, Linux | Per model; not documented as a whole (Era3D 16 GB) | README: Python 3.12, CUDA 12.4, torch 2.5.1. build_config.yaml: torch 2.7.0, CUDA 12.8 | Per model | Per model |
| [Dream Textures](docs/repositories/dream-textures.md) | Windows, macOS, Linux | Over 4 GB recommended; CUDA or Apple Silicon tested | Bundled: torch 2.3.1, diffusers 0.27.2 | Stable Diffusion models downloaded by the user | Per model |
| [Real-ESRGAN](docs/repositories/real-esrgan.md) | Python or Vulkan binaries | Not documented; NVIDIA GPU recommended | Python 3.7+ | Release assets | Public |

## Added in V8 to V15

Same rule as above: documented figures only. None of these models was run and no weights were downloaded.

| Model | OS | GPU and VRAM | Python / PyTorch / CUDA | Weights | Weights access |
| --- | --- | --- | --- | --- | --- |
| [TripoSG](docs/repositories/triposg.md) | Not stated | At least 8 GB, CUDA | PyTorch matched to CUDA; numpy pinned to 1.22.3 | About 7.95 GB | Public |
| [Hunyuan3D 2.1](docs/repositories/hunyuan3d-2-1.md) | Per README | 10 GB shape, 21 GB texture, 29 GB both | PyTorch and compiled extensions | About 14.9 GB | Public, Tencent license |
| [MMAudio](docs/repositories/mmaudio.md) | Tested on Ubuntu only | About 6 GB in 16-bit for the default model | PyTorch | 4.12 GB default | Public, CC BY-NC 4.0 |
| [RIFE](docs/repositories/rife.md) | Not stated | No minimum stated; 30+ FPS for 2X 720p on a 2080 Ti | numpy 1.23.5 or lower | Manual download | Not stated |
| [rembg](docs/repositories/rembg.md) | Windows, Linux, macOS | CPU, CUDA or ROCm; no VRAM figure | Python 3.11 to 3.13, ONNX Runtime | About 1.02 GB default | Default model needs a paid agreement for commercial use |
| [FLUX](docs/repositories/flux.md), [MoMask](docs/repositories/momask.md), [4D-Humans](docs/repositories/4d-humans.md), [SMPL-X](docs/repositories/smplx.md) | Per README | No figure stated | Per README | Per model | Gated, registered or Google Drive, per model |
| [TRELLIS](docs/repositories/trellis.md) | Linux (Windows "not fully tested") | At least 16 GB; A100 and A6000 verified | Python 3.8+; default torch 2.4.0 with CUDA 11.8 (11.8 and 12.2 tested); flash-attn or xformers | About 3.3 GB (image-large) plus DINOv2 | Public, MIT |
| [TripoSR](docs/repositories/triposr.md) | Not stated | About 6 GB at defaults; CPU fallback in `run.py` | Python 3.8+; PyTorch matched to CUDA | 1.68 GB | Public, MIT |
| [Hunyuan3D-2](docs/repositories/hunyuan3d-2.md) | Linux, Windows, macOS | 6 GB shape; 16 GB shape plus texture | PyTorch, two CUDA extensions | About 75 GB across variants | Public, Tencent license |

| Tool | Needs, as documented |
| --- | --- |
| GameRig | Blender 4.5.4 LTS or 5.0 (stated), Rigify enabled; CPU only |
| BlenRig | Blender 5.0 or later; CPU only |
| glTF-Blender-IO | Bundled with Blender; CPU only |
| Rokoko Studio Live | Blender 3.3 to 5.2.99, Rokoko Studio 2.4.8+, Rokoko capture hardware, internet at first enable |
| FreeMoCap | 2+ USB cameras, ChArUco board, Python 3.11+; optional NVIDIA GPU (CUDA or TensorRT through ONNX Runtime), CPU build available |
| Effekseer | Editor: Windows 7 SP1+, 64-bit Linux with OpenGL 3.2, macOS 12+. A runtime or plug-in per engine |
| Taichi | CPU, CUDA, Vulkan, OpenGL 4.3+, Metal; Python per wheel availability |
| UVgami | OptCuts and xatlas on CPU; PartUV AI segmentation needs an NVIDIA GPU and CUDA PyTorch 2.3.0 (not on macOS); Blender 4.3 or later |
| Blender add-ons, minimum Blender | Bridge 4.0, ActionPoser 3.1, AnimAide 2.93, Ucupaint 4.2, UVgami 4.3, Camera Shakify 4.4, Tissue 4.5, PSK/PSA 5.0, LightStudio 5.1. See the [compatibility matrix](docs/blender-technical-artistry/addon-compatibility.md) |
| CineCode | Node 22+, Python 3.9+, a Chrome with a usable GPU (software rendering is slow) |
| Every Frame is Code | Node 18+, Chrome, ffmpeg; one to six parallel browsers share one GPU. Use `--workers 1` for stepped simulations |
| Marketing Videos, Cinematic Video Skill, Video Motion Craft, Motion Lab | Node, Chrome, ffmpeg; Motion Lab also builds whisper.cpp and downloads 0.5 to 1 GB per model |
| ESCAPEMENT | Blender 5.2 on Windows; authors used a laptop iGPU for many hours, one Blender process at a time |
| anidoodle | Node 20+, a Chromium, ffmpeg; optional 373 MB sound pack |
| papercraft | Browser, Python 3, Chrome, ffmpeg; GPU optional |
| mg-styles-15 | Node 22.12+, Chrome, ffmpeg, Python 3.11+; the repository is about 570 MB |
| Excalidraw, Lottie Web, unslop, Colour, Auto-Editor | No GPU figure stated |
| Unreal Engine 5.7 | Windows 10 1703 minimum; 32 GB RAM and 8 GB VRAM recommended; Visual Studio 2022 (Epic) |
| CraftBench-UE | About 100 GB of engine, 260 MB of content, 6 GB per run; Unreal 5.8 only |

## Added in V16

Documented figures only, unless the [world-tools fixture](fixtures/world-tools/README.md) ran the tool.

| Tool | Needs, as the pinned files state | Notes |
| --- | --- | --- |
| Pascal Editor | Node 22.23.4+, 24.22.1+ or 26.12.1+; WebGPU browser; macOS first release, Linux arm64 container checked | No VRAM figure; runtime about 126 MiB compressed |
| SuperSplat | WebGPU browser; Node 20.19+ from source | No VRAM figure |
| Meshroom | Python 3.9+, PySide6; AliceVision on PATH; CUDA 11.0+ for depth maps per AliceVision (unpinned) | No sample data; no VRAM figure |
| TouchTerrain | Python 3.8+, GDAL 3.2.1 to 3.9.3; Earth Engine limit about 10 megapixels per request | CPU only |
| Blosm | Blender 4.5+ | Download cap 256 MiB per transport |
| BlenderGIS | Blender 2.83 to major 5 | |
| OpenSCAD | C++17, Qt 5.15+, CMake, CGAL 5.4+ to build; binaries available | CPU only |
| Material Maker | Godot 4.7-based desktop app | GPU shaders; no figures |
| model-viewer, EZ-Tree, Arcada | A browser; AR needs a capable phone | No figures stated |
| Goxel, KayKit packs | None stated | Goxel does not build on MSVC |

## What follows from the numbers

- **One 24 GB card does not run everything.** SAM 3D Objects needs 32 GB, so 24 GB cards are ruled out. TRELLIS.2 and Gaussian Splatting training fit at 24 GB with no headroom, and Hunyuan3D 2.1's combined stages (29 GB) do not.
- **Stable Fast 3D and TripoSR are the image-to-3D models here with a documented CPU fallback** and a modest VRAM need. Start there unless the brief needs scene-aware layout (SAM 3D Objects) or higher detail (TRELLIS.2).
- **The CUDA versions disagree**: 11.6 or 11.8, 12.1, 12.4 and 12.8 across these tools, with PyTorch from 1.12.1 to 2.7.0. No single environment serves them all.
- **ComfyUI-3D-Pack can replace PyTorch.** Its installer pins torch 2.7.0 and force-reinstalls prebuilt wheels. Give it its own ComfyUI install.
- **Training and viewing are different jobs.** A Gaussian scene that needed 24 GB to train can be viewed on a 4 GB GPU, or in a web splat viewer.

## Environments

1. **One environment per model.** Use conda or mamba where upstream does (SAM 3D Objects, Gaussian Splatting, MeshAnything V2) and a venv or container otherwise. Never install a model into Blender's bundled Python or the system Python.
2. **Never replace a working driver** to satisfy one tool. Pick the tool's CUDA build that matches the installed driver, or use a container.
3. **Pin what upstream pins.** Record Python, PyTorch, CUDA and checkpoint hashes in the [toolchain plan](templates/toolchain-plan.md).
4. **Review installers before running them.** See [installation](INSTALLATION.md) and [security](SECURITY.md).
5. **Download weights only for a real job.** Documentation never needs multi-gigabyte checkpoints.

## Remote compute

Rented GPUs are an option when local VRAM is short. Send only data the brief allows to leave the machine: no private photographs, faces, scans, locations or client assets without written authorization. Keep tokens in the provider's secret store, and delete volumes when the job ends.

## What this catalogue ran

Light and Blender tiers only: Chrome 158 headless with SwiftShader WebGL, Node 24, FFmpeg 7.1, Python 3.14, Blender 5.2.2, uv. The game-development and expressive-motion fixtures run on software WebGL in under a minute each. Unreal Engine 5.7.3 was run headless (no GPU) for the door fixture: 253 s to build, 12 to 84 s to start, about 80 s for 66 tests, on a busy machine. No other desktop editor or engine was run. See [smoke tests](docs/examples/smoke-tests.md). Every model-inference and training row above is documented, not tested.

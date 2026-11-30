# vork

Use for having a coding agent write a 3D or VFX shot as scene code (JSON, TypeScript or Python, with optional Slang GPU programs), render stills and video headlessly on the GPU, inspect the result and revise.

> #121 · Visual direction and spatial production · Source G (visual and spatial production) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/voyager-so/vork)
- Verified 2026-11-28 against default branch `main` at [`e4981c2d23bb`](https://github.com/voyager-so/vork/commit/e4981c2d23bb4ed36992747f7a5ea807b3820ec3).
- GitHub reports archive state **false** and a repository push at `2026-11-27T15:31:38Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: Listed in the V11 user-supplied collection (sketch, scan, style, animate, premiere). Author and original post URL not supplied.

- [README.md](https://github.com/voyager-so/vork/blob/e4981c2d23bb4ed36992747f7a5ea807b3820ec3/README.md)
- [LICENSE](https://github.com/voyager-so/vork/blob/e4981c2d23bb4ed36992747f7a5ea807b3820ec3/LICENSE)
- [SKILL.md](https://github.com/voyager-so/vork/blob/e4981c2d23bb4ed36992747f7a5ea807b3820ec3/skills/vork/SKILL.md)
- [NOTICE](https://github.com/voyager-so/vork/blob/e4981c2d23bb4ed36992747f7a5ea807b3820ec3/NOTICE)

## Runtime, hardware and setup

- **Type** headless GPU rendering engine (CLI, TypeScript and Python SDKs, agent skill). Primary language Rust.
- **Platforms** Linux, Windows, macOS.
- **Runtime** Release binary with its bundled Slang, OIDN, SDKs and license texts kept together: Linux x64 with glibc 2.35+ and GLIBCXX_3.4.30 (Ubuntu 22.04+), Windows 10/11 x64, or macOS 15+ on Apple Silicon. Vulkan with hardware ray queries, or Metal. ffmpeg for MP4 on Linux and Windows (Mac uses VideoToolbox). Node 22.18+ for TypeScript scenes and Python 3.11+ for Python scenes; neither is needed for JSON scenes.
- **Execution** local or hosted.
- **Agent paths** Generic coding agent via project files, Agents loading the bundled vork skill (vork skills add). Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Scene content and render quality are separate: profiles std/previs, std/draft (4 samples, OIDN), std/final (8 samples, OIDN, default) and std/path; --set samples=N (1..4096) and --set denoise=false override them. vork setup warms shader caches and should be rerun after upgrades or driver changes. VORK_CACHE_DIR moves the cache; VORK_NO_UPDATE_NOTIFIER disables the daily update check.
- **Credentials and services** None for local rendering. vork cloud (Voyager's hosted GPUs) needs an account whose terms were not reviewed.

| Hardware | Documented value |
| --- | --- |
| GPU | Required for rendering: Apple Silicon (Metal, macOS 15+); a recent NVIDIA GPU with its hardware-ray-tracing Vulkan driver (Linux, Windows); or on Linux an AMD GPU whose Vulkan driver exposes ray queries (Mesa RADV). A100, H100, H200, B200 and B300 lack the required hardware ray tracing; older GPUs and software Vulkan adapters are unsupported; Intel Macs are unsupported. |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented. Shader and pipeline caches persist (VORK_CACHE_DIR; %LOCALAPPDATA%\vork on Windows); large example assets are fetched outside Git. |
| CPU fallback | Opt-in on Linux only through Mesa Vulkan (vork setup --gpu cpu, or VORK_GPU=cpu); slow and never chosen automatically. Scene authoring and vork help work without a GPU, and vork cloud renders on Voyager's GPUs. |
| Training versus inference | Not documented |
| Notes | Benchmarks were measured on a single NVIDIA L4. Fast GPU denoising needs NVIDIA, AMD with ROCm or an Apple GPU; otherwise draft and final use 16 and 32 samples undenoised. First use of new programs can compile for minutes (setup took 250.792 s on B-blocking; rack-focus's first final still took 82.057 s). The million-stars stress scene ran out of GPU memory, and large scenes and dense transparency can fail, including on Mac. Windows hardware NVENC through FFmpeg 9.0.2 needs NVIDIA driver 610+. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
# Linux or Mac (Ubuntu also needs: libvulkan1 libgomp1 ffmpeg)
curl -fL https://github.com/voyager-so/vork/releases/latest/download/install.sh -o /tmp/vork-install.sh
sh /tmp/vork-install.sh
vork --version
# Windows: download install.ps1 from the same release and run it with powershell -NoProfile -ExecutionPolicy Bypass -File <path>
# npm project: npm create vork@latest my-shot, then npx vork setup
# Python SDK only: pip install vork (install the renderer separately)
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Scene JSON (version 2, stable editor schema in packages/ts/scene.schema.json), TypeScript or Python scene source through the SDKs, glTF/GLB assets with their textures and buffers, Slang programs for materials, cameras, light propagation, simulation and compositing, Real footage for VFX composites, Blender scenes through the optional GPL Blender bridge |
| Output | PNG stills, MP4 video (H.264 through NVENC, VideoToolbox or libx264), MOV/ProRes through ffmpeg, Control passes from the same scene |
| Primary | 3D rendering, Visual effects |
| Supporting | Animation, Physics, Video composition |

Skip if you have no supported GPU and cannot use the cloud: rendering needs Apple Silicon or an NVIDIA or AMD GPU with Vulkan ray queries, data-center A100, H100 and B200-class cards lack them, and CPU rendering is a slow Linux-only opt-in. Consider [blender-skills](blender-skills.md), [three-js](three-js.md). Complementary tools include [ffmpeg](ffmpeg.md).

Imports glTF/GLB, and through the optional GPL Blender bridge in integrations/blender, Blender scenes (constant World and mesh volumes become homogeneous fog; textured or varying volumes refuse with a fix). Benchmarks compare against Blender 5.2.1 EEVEE and Cycles. On Linux and Windows ffmpeg muxes or encodes MP4. Links to catalogue peers are proposed handoffs.

- Skip when you need an open-source license or plan to run a rendering service for others; the Preview License forbids hosted services and distributing modified versions, and later versions may be paid.
- Research preview: large scenes and dense transparency can fail, fine facades, hair and defocus degrade at 4 and 8 samples, the water simulation is a uniform-grid experiment with no two-way rigid-body coupling, and path tracing measured 1.99x and 5.81x slower than Cycles.
- Speed claims are timings, not equal-quality speedups; the million-bird Blender figures are projections, not measured movies.

## Craft notes

- Built for an agent loop with no editor: vork init, vork help, render a cheap still, inspect it, fix the largest visible problem, then render at final quality; the skill says to require exit zero and fresh metadata and to inspect actual outputs before claiming quality.
- The core API fits in about 2,500 tokens, and public program hooks let a scene change camera rays, material response, light propagation and film response in Slang without editing the renderer; ordinary shots need only scene data.
- Profiles separate content from quality: std/final approximates indirect light and can darken interiors, and more samples do not restore omitted transport, so heavy interiors may need std/path.
- The README publishes its own qualifications: wall times include startup and encoding, missing Blender results are marked unmeasured, and furnace tests and analytic oracles catch errors without guaranteeing that every scene is physically exact.

## Examples

1. **Independent** Run vork init my-shot, read vork help, render a preview and inspect the image. Refine the camera and lighting before rendering at final quality.
2. **Combined** Proposed handoff: generate a product GLB with trellis-2, place it in a vork scene.json with a rectangle light and camera, render a 24-frame std/final clip, then cut social versions with ffmpeg.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Installers verify SHA256SUMS and run in the user account without root or administrator rights; the Windows command bypasses PowerShell's execution policy for the installer script, so read it first.
- Scene programs are Slang code that runs on the GPU; treat scene files from others as code.
- Mac packages are signed with Apple Developer ID and notarised.
- The npm package named vork is unrelated; the renderer and TypeScript SDK are @voyager-so/vork.
- Local renders make no documented network calls except a daily npm version check that the README says carries no identifiers or telemetry; set VORK_NO_UPDATE_NOTIFIER to disable it.
- vork cloud uploads scenes and assets to Voyager's GPUs; its terms and data handling were not reviewed.

**Software license** vork Preview License (Nullframe, Inc.), source-available, not open source; Blender bridge GPL-3.0-or-later.

**Commercial use** Free during the research preview for any purpose, including commercial work inside a company of any size; your AI agents may operate it; you may modify it for your own use and share unmodified copies with the license and notices intact. Without prior written permission you may not sell, rent, license, relicense or sublicense vork or a modified version, distribute a modified version, or offer it as a hosted or managed service where others submit jobs; rendering for your own organisation and delivering finished media to a client is allowed. Nullframe claims no rights in the scenes, code or media you create, but assets keep their own terms (the examples use CC BY, CC BY-SA, Pexels and Poly Haven CC0 material, and the Cozy Kitchen adaptation is share-alike). Later versions may come under different terms, including paid terms, though a change does not take away your rights to a version you already have; the license does not say when the preview ends. Rights end automatically on breach and return if the breach is fixed within 30 days. Provided as is, without warranty; no governing law is stated.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| what_it_is | "vork is a 3D and VFX engine built for AI agents." (README.md) |
| installation | "sh /tmp/vork-install.sh" (README.md Install, Linux and Mac) |
| hardware | "Rendering requires Apple Silicon or an NVIDIA or AMD GPU with Vulkan ray queries." (README.md) |
| unsupported_gpus | "A100, H100, H200, B200 and B300 lack the required hardware ray tracing" (README.md Linux) |
| cpu_fallback | "CPU rendering is never chosen automatically." (README.md CPU rendering on Linux) |
| license | "vork Preview License"; vork "is source-available" and "is not open source." (LICENSE) |
| later_terms | "Later versions may come under different terms, including paid terms," (LICENSE) |
| output_rights | "We claim no rights in the scenes, code or media you create with vork." (LICENSE) |
| model_license | Not applicable; no generative model. The package bundles the OIDN denoiser (NOTICE). |
| inputs | "Agents write the whole scene as code, including their own shaders, materials, cameras and physics" (README.md) |
| outputs | "Images, video and control passes come from the same scene" (README.md) |
| skill | "Check, render a cheap still, inspect it, fix the largest visible problem." (skills/vork/SKILL.md) |
| limits | "Read `vork help limits` before committing to a shot." (README.md Research-preview limits) |
| update_check | "The check sends only a package-version request to the npm registry, with no identifiers or telemetry." (README.md) |

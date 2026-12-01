# MMAudio

Use for generating candidate sound effects and ambience for a short video clip, or from text, as a draft to review before mixing.

> #84 · Character performance and filmmaking · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/hkchengrex/MMAudio)
- Verified 2026-11-30 against default branch `main` at [`974010a026c7`](https://github.com/hkchengrex/MMAudio/commit/974010a026c731054592d8f777218bd9d85a6c24).
- GitHub reports archive state **false** and a repository push at `2026-02-23T06:09:19Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/README.md)
- [LICENSE](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/LICENSE)
- [pyproject.toml](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/pyproject.toml)
- [MMAudio](https://huggingface.co/api/models/hkchengrex/MMAudio)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Ubuntu (the only tested platform).
- **Runtime** Python 3.9 or later and PyTorch 2.5.1 or later with matching torchvision and torchaudio; `pip install -e .` from the clone. Models download automatically when a demo runs. The README says 'We have only tested this on Ubuntu.'
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `python demo.py --duration=8 --video=<path> --prompt "your prompt"`; omit --video for text-to-audio. `python gradio_demo.py` serves a UI on port 7860.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU |
| Minimum VRAM | 6 GB |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | The Hugging Face repository totals about 54.7 GB, including training checkpoints; the default weights/mmaudio_large_44k_v2.pth is 4.12 GB (HF API, 2026-11-30). |
| CPU fallback | not documented |
| Training versus inference | Training and evaluation scripts exist (docs/TRAINING.md, docs/EVAL.md). |
| Weights | Hugging Face hkchengrex/MMAudio (large_44k_v2 by default) (public; downloaded automatically with MD5 checks in mmaudio/utils/download_utils.py) |
| Weights size | 4.12 GB for the default large_44k_v2 (HF API) |
| Notes | README: 'inference only takes around 6GB of GPU memory (in 16-bit mode)' for the default large_44k_v2 model. Higher-resolution input does not improve results and decoding can take over 95 percent of processing time. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118 --upgrade
git clone https://github.com/hkchengrex/MMAudio.git
cd MMAudio
pip install -e .
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Video clip, Text prompt, Image (experimental, duplicated into a video) |
| Output | Audio as .flac, Video with the audio muxed in as .mp4 (./output) |
| Primary | Audio generation |
| Supporting | — |

Skip when the work is commercial and you have no rights to the checkpoints; they are CC-BY-NC 4.0. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [ffmpeg](ffmpeg.md).

Feed it a rendered shot clip of at most about 8 seconds and mux or mix the .flac in an editor. It writes a single audio file (.flac), not separate stems.

- Skip for dialogue and music: known failures include unintelligible speech-like sounds and unrequested background music.
- Skip for specific or unfamiliar sound sources; the README says it struggles with 'RPG firing' style concepts it did not see.

## Craft notes

- It is trained and run on 8-second clips. The default duration is 8 s and a large deviation lowers quality, so generate per shot or per beat and join the results in the editor.
- Sync is limited by the input handling. CLIP reads frames at 8 fps and Synchformer at 25 fps; clips below 25 fps get duplicated frames. Synchformer resizes the shorter edge to 224 and center-crops, so action outside the central square is not seen for timing. Frame the key action in the center or place hits by hand.
- Known limits from the README: it sometimes produces speech-like noise or background music, and fails on unfamiliar concepts. Treat output as candidate ambience and effects, then check sync and level against the picture lock.

## Examples

1. **Independent** Run `python demo.py --duration=8 --video=shot010.mp4 --prompt "footsteps on wet gravel"` and listen to the .flac.
2. **Combined** Proposed handoff: render a locked shot from blender, generate candidate effects with mmaudio, then mix them with licensed dialogue and ffmpeg.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs a CUDA GPU, a Linux environment and about 4 GB of non-commercial weights; not downloaded for documentation.

## Security, privacy and licensing

- Downloads checkpoints (.pth, pickle-based) from Hugging Face on first run; verify the MD5 values the code carries.
- The Gradio demo listens on port 7860 by default; the README suggests SSH port forwarding for remote use.
- The README warns it has no affiliation with the domain mmaudio.net; use only the repository and its official demo links.
- Local inference keeps video on the machine. The README also links Hugging Face, Colab and Replicate demos, which upload your clip to third-party services.

**Software license** MIT (LICENSE; Copyright 2024 Sony Research Inc.).

**Model license** CC-BY-NC 4.0 for the checkpoints (README).

**Commercial use** Code is MIT but the checkpoints are CC-BY-NC 4.0, which bars commercial use. The README also says the training datasets (AudioSet, Freesound, VGGSound, AudioCaps, WavCaps) have their own licenses and that the authors do not guarantee the models are suitable for commercial use. Use licensed or recorded audio for commercial films.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license | 'The checkpoints are released on Hugging Face under the CC-BY-NC 4.0 license' (README.md) |
| vram | 'inference only takes around 6GB of GPU memory (in 16-bit mode)' (README.md) |
| platform | 'We have only tested this on Ubuntu.' (README.md) |
| sync | 'The CLIP model operates at 8 FPS, while Synchformer works at 25 FPS.' (README.md) |

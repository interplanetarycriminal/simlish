# RIFE

Use for generating in-between frames within a shot to raise frame rate or make slow motion, then reviewing the result frame by frame.

> #86 · Video composition and post-production · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/hzwer/ECCV2022-RIFE)
- Verified 2026-11-30 against default branch `main` at [`5d8adbdd40e1`](https://github.com/hzwer/ECCV2022-RIFE/commit/5d8adbdd40e12c2c8f91930eff838aebe561c086).
- GitHub reports archive state **false** and a repository push at `2025-09-10T06:32:03Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/hzwer/ECCV2022-RIFE/blob/5d8adbdd40e12c2c8f91930eff838aebe561c086/README.md)
- [LICENSE](https://github.com/hzwer/ECCV2022-RIFE/blob/5d8adbdd40e12c2c8f91930eff838aebe561c086/LICENSE)
- [requirements.txt](https://github.com/hzwer/ECCV2022-RIFE/blob/5d8adbdd40e12c2c8f91930eff838aebe561c086/requirements.txt)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Unverified.
- **Runtime** `pip3 install -r requirements.txt` (numpy >=1.16,<=1.23.5, torch >=1.6.0, opencv-python, moviepy, sk-video, torchvision, tqdm). Pretrained HD models are downloaded by hand from Google Drive or Baidu and unzipped to train_log/. A Dockerfile is provided.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `python3 inference_video.py --exp=1 --video=video.mp4` doubles the frame rate, `--exp=2` quadruples it; `--scale=0.5` for 4K, `--scale=2.0` if patterns look disordered; `--img=input/` reads numbered PNGs; `--fps=60` makes slow motion and removes audio; `python3 inference_img.py --img img0.png img1.png --exp=4` interpolates two stills.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU (benchmark card in README) |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Inference: inference_video.py and inference_img.py. Training used 16 CPUs, 4 GPUs and 20 GB of memory on Vimeo90K (README). |
| Weights | Google Drive and Baidu links in the README (HD models, RIFE and RIFE_m paper models); newer models live in the separate Practical-RIFE repository (public Google Drive and Baidu links; manual download) |
| Weights size | Not documented |
| Notes | README: 'our model can run 30+FPS for 2X 720p interpolation on a 2080Ti GPU'. For 4K, use --scale=0.5. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone <repository>
cd ECCV2022-RIFE
pip3 install -r requirements.txt
# download the HD model archive and unzip it into train_log/
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Video file, Folder of PNG frames named by number, Two images |
| Output | Video named like video_2X_XXfps.mp4, PNG frames (--png) |
| Primary | Frame interpolation |
| Supporting | Media processing |

Skip when the span contains a hard cut: it interpolates between adjacent frames and invents a morph at the cut. Run per shot. Consider the existing project toolchain. Complementary tools include [ffmpeg](ffmpeg.md), [blender](blender.md), [real-esrgan](real-esrgan.md).

Runs on an ordered frame sequence or video of one shot. Re-encoding and audio handling are yours: slow-motion output drops audio, so remap sound and captions to the new duration.

- Skip when the synthetic scene can render at the target frame rate natively; real frames beat invented ones.
- Skip the pinned ECCV2022 repository for current models; its README points to Practical-RIFE for newer ones, and pins numpy at 1.23.5 or lower.

## Craft notes

- `--exp=N` multiplies the frame count by 2 to the N, and the README names the output video_2X_xxfps.mp4, which implies the same duration at a higher rate; confirm with ffprobe. Passing `--fps` makes a slow-motion effect and 'the audio will be removed' (README). Any retime changes duration, so rebuild audio and caption offsets after it.
- Quality depends on motion type: occlusions, thin objects, fast rotation and repeating patterns produce ghosting or warping. Review each interpolated shot against the original at full speed and frame by frame, and check hard-cut boundaries.
- The README notes that the 4.22.lite model from Practical-RIFE suits post-processing of some diffusion-generated video and that v4.7 to 4.10 are tuned for anime scenes. Those models are not in this repository.

## Examples

1. **Independent** Run `python3 inference_video.py --exp=1 --video=shot020.mp4` to get a doubled-frame-rate copy.
2. **Combined** Proposed handoff: after picture lock, interpolate one slow-motion shot of a blender render with rife, then re-sync the mmaudio or licensed effects and verify with ffmpeg.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs manually downloaded weights, an old numpy and a shared GPU; not downloaded for documentation.

## Security, privacy and licensing

- Pretrained weights are manual downloads from Google Drive or Baidu, and the Docker note refers to train_log/*.pkl files (pickle-based). Load only archives you fetched from the README link.
- requirements.txt pins numpy <=1.23.5, which forces an old Python and an isolated environment.
- Runs locally on your footage. The Colab notebook in the README is a hosted service.

**Software license** MIT (LICENSE; Copyright Megvii Inc.).

**Model license** Not stated for the downloadable weights.

**Commercial use** Code is MIT. The README states no license for the pretrained weights, which come from third-party file hosts. Check them before commercial use.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| speed | '30+FPS for 2X 720p interpolation on a 2080Ti GPU' (README.md) |
| audio | '(add slomo effect, the audio will be removed)' (README.md) |
| numpy | 'numpy>=1.16, <=1.23.5' (requirements.txt) |
| license | 'MIT License' (LICENSE) |

# 4D-Humans

Use for reconstructing and tracking human bodies as SMPL meshes and tracklets from authorized images or video.

> #80 · Character performance and filmmaking · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/shubham-goel/4D-Humans)
- Verified 2026-11-30 against default branch `main` at [`efe18deff163`](https://github.com/shubham-goel/4D-Humans/commit/efe18deff163b29dff87ddbd575fa29b716a356c).
- GitHub reports archive state **false** and a repository push at `2026-02-07T16:46:00Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/shubham-goel/4D-Humans/blob/efe18deff163b29dff87ddbd575fa29b716a356c/README.md)
- [LICENSE.md](https://github.com/shubham-goel/4D-Humans/blob/efe18deff163b29dff87ddbd575fa29b716a356c/LICENSE.md)
- [environment.yml](https://github.com/shubham-goel/4D-Humans/blob/efe18deff163b29dff87ddbd575fa29b716a356c/environment.yml)
- [demo.py](https://github.com/shubham-goel/4D-Humans/blob/efe18deff163b29dff87ddbd575fa29b716a356c/demo.py)
- [download.py](https://github.com/shubham-goel/4D-Humans/blob/efe18deff163b29dff87ddbd575fa29b716a356c/hmr2/utils/download.py)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Conda environment 4D-humans with Python 3.10, PyTorch with CUDA 11.8 (environment.yml), smplx 0.1.28, and detectron2 and chumpy from git. Tracking needs PHALP from git. The SMPL neutral model must be downloaded after registration.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `python demo.py --img_folder example_data/images --out_folder demo_out --batch_size=48 --side_view --save_mesh --full_frame`; `python track.py video.source="example_data/videos/gymnasts.mp4"` (video file, frame folder or YouTube link).
- **Credentials and services** Free registration at the SMPL site to download the SMPL neutral model.

| Hardware | Documented value |
| --- | --- |
| GPU | NVIDIA CUDA GPU (environment.yml pins pytorch-cuda 11.8) |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Checkpoints and data download to $HOME/.cache/4DHumans on first run; size not stated. |
| CPU fallback | not documented for inference (a CPU trainer config exists) |
| Training versus inference | Inference: demo.py for images, track.py for video. Training: 8 A100 GPUs for 7 days (README). |
| Weights | HMR2.0b checkpoint and ViTDet weights, downloaded automatically to ~/.cache/4DHumans (hmr2/utils/download.py); SMPL neutral model from smplify.is.tue.mpg.de after registration (Checkpoint public; SMPL requires registration) |
| Weights size | Not documented |
| Notes | The pinned README states no inference VRAM figure; its demo command uses --batch_size=48. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
git clone https://github.com/shubham-goel/4D-Humans.git
cd 4D-Humans
conda env create -f environment.yml
conda activate 4D-humans
# place basicModel_neutral_lbs_10_207_0_v1.0.0.pkl in ./data/
pip install git+https://github.com/brjathu/PHALP.git   # for tracking
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Folder of images, Video file, folder of frames or a YouTube link (tracking) |
| Output | Rendered overlays, Per-person meshes as .obj (--save_mesh), Tracklet .pkl with 3D pose and shape, plus a video rendering (track.py, outputs/) |
| Primary | Motion capture |
| Supporting | Spatial reconstruction |

Skip when you need hands, fingers or facial acting: it fits the SMPL body model, which has no articulated hands or expression. Use SMPL-X fitting, capture or a facial model. Consider [freemocap](freemocap.md), [rokoko-studio-live](rokoko-studio-live.md), [momask](momask.md). Complementary tools include [smplx](smplx.md), [blender](blender.md), [ffmpeg](ffmpeg.md).

Outputs are SMPL parameters and meshes, not a character animation file. Converting tracklets to a Blender action needs your own export of SMPL joint rotations and an explicit bone map; none is documented upstream.

- Skip when you need metric, world-space root motion without calibration; camera translation is estimated with an assumed focal length.
- Skip footage you do not have rights and consent for; reconstructing a person's motion is processing personal data.

## Craft notes

- demo.py converts the model's cropped-camera prediction to a full-frame translation with a fixed focal length scaled from the image size (`cam_crop_to_full`, `scaled_focal_length`). Root position and scale are therefore estimated, not measured. Calibrate against a known distance, and expect depth and drift errors to exceed joint-angle errors.
- It fits the SMPL body, so the data is body pose and shape per person per frame. Fingers and face are not captured, and the README documents no export to BVH, FBX or glTF.
- Tracking is a separate dependency (PHALP) that writes pickled tracklets. Use `--save_mesh` meshes for inspection only; rotations for retargeting come from the tracklet pose parameters.

## Examples

1. **Independent** Run `python track.py video.source="example_data/videos/gymnasts.mp4"` and inspect the tracklet .pkl and the rendered video in outputs/.
2. **Combined** Proposed handoff: track an authorized reference clip with 4d-humans, convert joint rotations to a BVH with your own script, and retarget it with a bone map in blender.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs the registered SMPL model, git-built dependencies and a shared GPU; not downloaded for documentation.

## Security, privacy and licensing

- Installs detectron2, chumpy and PHALP from git URLs and downloads checkpoints with urllib to ~/.cache/4DHumans (hmr2/utils/download.py).
- Tracklets and SMPL models are Python pickles. Load them only from sources you trust.
- track.py can fetch a YouTube link; downloading third-party video is subject to that site's terms.
- Runs locally, but the output describes the body shape and motion of identifiable people. Keep raw footage and tracklets out of public repositories and record consent in the performance manifest.

**Software license** MIT (LICENSE.md, Copyright 2023 UC Regents, Shubham Goel).

**Model license** SMPL model: MPI license obtained at registration, not read here. Checkpoint license not stated..

**Commercial use** The repository code is MIT, but it cannot run without the SMPL neutral model, whose license is separate and not read here. The pinned README says nothing about the checkpoint or PHALP licenses. Review all of them before commercial use.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| smpl_model | 'place `basicModel_neutral_lbs_10_207_0_v1.0.0.pkl` in `./data/`' (README.md) |
| tracking | 'pip install git+https://github.com/brjathu/PHALP.git' (README.md) |
| camera | `scaled_focal_length = model_cfg.EXTRA.FOCAL_LENGTH / model_cfg.MODEL.IMAGE_SIZE * img_size.max()` (demo.py) |
| license | 'MIT License' (LICENSE.md) |

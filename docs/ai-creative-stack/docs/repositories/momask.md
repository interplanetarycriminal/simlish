# MoMask

Use for generating a body motion clip for a human skeleton from a text description, as a candidate to retarget onto a character.

> #79 · Character performance and filmmaking · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/EricGuo5513/momask-codes)
- Verified 2026-11-30 against default branch `main` at [`94a6636c9c46`](https://github.com/EricGuo5513/momask-codes/commit/94a6636c9c463b7a9414c3401a6f1b67e6c51824).
- GitHub reports archive state **false** and a repository push at `2024-09-13T19:09:40Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/EricGuo5513/momask-codes/blob/94a6636c9c463b7a9414c3401a6f1b67e6c51824/README.md)
- [LICENSE](https://github.com/EricGuo5513/momask-codes/blob/94a6636c9c463b7a9414c3401a6f1b67e6c51824/LICENSE)
- [requirements.txt](https://github.com/EricGuo5513/momask-codes/blob/94a6636c9c463b7a9414c3401a6f1b67e6c51824/requirements.txt)
- [download_models.sh](https://github.com/EricGuo5513/momask-codes/blob/94a6636c9c463b7a9414c3401a6f1b67e6c51824/prepare/download_models.sh)
- [gen_t2m.py](https://github.com/EricGuo5513/momask-codes/blob/94a6636c9c463b7a9414c3401a6f1b67e6c51824/gen_t2m.py)
- [mapping.json](https://github.com/EricGuo5513/momask-codes/blob/94a6636c9c463b7a9414c3401a6f1b67e6c51824/assets/mapping.json)

## Runtime, hardware and setup

- **Type** model and inference code. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Conda environment with Python 3.7.13 and PyTorch 1.7.1 (tested), or a pip install with Python 3.10 from requirements.txt. Also `pip install git+https://github.com/openai/CLIP.git`. Pretrained models come from Google Drive through gdown (prepare/download_models.sh).
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `python gen_t2m.py --gpu_id 1 --ext exp1 --text_prompt "A person is running on a treadmill."`, or `--text_path assets/text_prompt.txt` with lines of `<text>#<length>`. Options include --repeat_times and --motion_length. `python edit_t2m.py ... -msec 0.4,0.7` regenerates a masked section.
- **Credentials and services** None.

| Hardware | Documented value |
| --- | --- |
| GPU | Unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | README news (2024-08-02): the hosted WebUI demo 'is now running smoothly on a CPU'. Local CPU use is not documented beyond that. |
| Training versus inference | Inference scripts gen_t2m.py and edit_t2m.py; training scripts train_vq.py, train_t2m_transformer.py and train_res_transformer.py need the HumanML3D or KIT-ML data. |
| Weights | Google Drive archives fetched by prepare/download_models.sh: humanml3d_models.zip and kit_models.zip (public Google Drive links; gdown quotas can fail the download (README troubleshooting)) |
| Weights size | Not documented |
| Notes | The pinned README gives no VRAM or disk figures. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
conda env create -f environment.yml
conda activate momask
pip install git+https://github.com/openai/CLIP.git
bash prepare/download_models.sh
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Text description (one prompt, or a prompt file with `<text>#<length in poses>`), For editing: a HumanML3D 263-dimension motion feature vector |
| Output | joints/*.npy with shape (frames, 22, 3), Stick-figure mp4 preview, BVH files, plus a `_ik` variant with naive foot IK |
| Primary | Animation |
| Supporting | — |

Skip when the motion is nonhuman, stylized or fantastical, such as flight; it generates a human skeleton with 22 joints and no hands or face. Consider [4d-humans](4d-humans.md), [freemocap](freemocap.md), [rokoko-studio-live](rokoko-studio-live.md). Complementary tools include [blender](blender.md), [unirig](unirig.md), [smplx](smplx.md).

BVH opens in Blender. The README's own retarget route is the third-party Keemap rig transfer add-on with the bundled assets/mapping.json for Mixamo characters; it was not run here.

- Skip when you need foot-contact-clean locomotion without cleanup: the README says its foot IK 'sometimes works well, but sometimes will fail'.
- Skip when you need long takes: the documented editing limit is max_motion_length 196 poses, about 9.8 s at 20 fps.

## Craft notes

- The output skeleton is HumanML3D's 22 joints at 20 fps. Prompt lengths are counted in poses and rounded to a multiple of 4. Resample to your production frame rate with quaternion interpolation, not frame duplication, and record 20 fps as the source rate.
- The BVH is built from joint positions by an IK pass (visualization/joints2bvh.py, 100 iterations), not exported from native rotations. Twist along limbs is inferred, so expect to correct forearm and shin roll after retargeting.
- The authors report that Rokoko retargeting 'usually leads to large error on foot' and recommend the Keemap add-on with their mapping.json, made for Mixamo T-pose characters. That is author-reported on their own assets; test it on yours.

## Examples

1. **Independent** Run `python gen_t2m.py --ext walk --text_prompt "A person walks forward and waves." --motion_length 80` and open the BVH in Blender.
2. **Combined** Proposed handoff: generate a walk with momask, retarget it onto a validated rig through an explicit bone map, and bake a versioned action in blender.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs weights from Google Drive and a shared GPU; not downloaded for documentation.

## Security, privacy and licensing

- Downloads zip archives from Google Drive with gdown and loads checkpoints with torch.load (pickle-based .tar files, gen_t2m.py).
- Installs CLIP from a git URL and pins old packages (gdown 4.7.1, grpcio 1.54.2, importlib-metadata 5.0.0) in requirements.txt.
- Runs locally; prompts stay on your machine. The Hugging Face and Colab demos in the README are separate hosted services.

**Software license** MIT (LICENSE).

**Commercial use** Code is MIT. The README states no license for the weights and warns that SMPL, SMPL-X, PyTorch3D and the training datasets have their own licenses. Check the HumanML3D and KIT-ML terms before commercial use.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| frame_rate | 'In our work, motion is in 20 fps.' (README.md) |
| foot_ik | 'It sometimes works well, but sometimes will fail.' (README.md) |
| retarget | 'we found rokoko usually leads to large error on foot' (README.md) |
| license | 'This code is distributed under an MIT LICENSE' (README.md) |

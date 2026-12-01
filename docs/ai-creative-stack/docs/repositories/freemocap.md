# FreeMoCap

Use for recording synchronized multi-camera video of a consenting performer and reconstructing 3D keypoint trajectories as reference motion.

> #113 · Character performance and filmmaking · Source M (character studio, V10) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/freemocap/freemocap)
- Verified 2026-11-30 against default branch `main` at [`18901a2f4a10`](https://github.com/freemocap/freemocap/commit/18901a2f4a1007aee25184de8ba37e7c535356b3).
- GitHub reports archive state **false** and a repository push at `2026-11-29T13:34:15Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/README.md)
- [LICENSE](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/LICENSE)
- [pyproject.toml](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/pyproject.toml)
- [blender-export.mdx](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/freemocap-docs/docs/guides/blender-export.mdx)
- [posthoc-mocap.mdx](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/freemocap-docs/docs/guides/posthoc-mocap.mdx)
- [camera-setup.mdx](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/freemocap-docs/docs/guides/camera-setup.mdx)
- [telemetry_config.py](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/freemocap/system/telemetry/telemetry_config.py)
- [server_constants.py](https://github.com/freemocap/freemocap/blob/18901a2f4a1007aee25184de8ba37e7c535356b3/freemocap/api/server_constants.py)

## Runtime, hardware and setup

- **Type** desktop application with Python backend (markerless motion capture). Primary language Python (server) and TypeScript (Electron UI).
- **Platforms** Windows, macOS, Linux.
- **Runtime** Python 3.11 or later (pyproject requires-python >=3.11; the README quickstart still says 3.9 through 3.11); uv for source installs; Node.js for the Electron UI; 2 or more USB cameras and a printed ChArUco board; Blender for export. Pose backends are MediaPipe and RTMPose (rtmlib 0.0.14). The pinned version is 2.0.0-alpha.26.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Calibrate with the ChArUco board, record, then in Post-Hoc choose MediaPipe or RTMPose, a model and a confidence threshold, and tick Export to Blender. Calibration is valid only while the cameras stay put. The code prefers localhost port 53117 (the README says 8005). In this alpha the Point Gate, One Euro Filter and FABRIK settings are not passed into post-hoc processing.
- **Credentials and services** None; the intro says no login or internet is needed after the pose models download.

| Hardware | Documented value |
| --- | --- |
| GPU | Optional NVIDIA GPU through ONNX Runtime CUDA or TensorRT; a CPU variant exists |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | Yes: pip install freemocap[cpu]; macOS uses the CPU build. Speed is not documented. |
| Training versus inference | Inference and processing only; no training. |
| Weights | MediaPipe and RTMPose models, downloaded at first use through skellytracker (intro page) (public) |
| Weights size | Not documented |
| Notes | Camera guide (the page is labeled AI generated): 2 cameras basic, 3 to 4 good, 5 to 6 better, 7 or more best; 720p at 30 FPS minimum, 60 for fast motion; spread cameras over USB controllers; fixed exposure, focus and white balance; software sync, not genlocked; keep sessions under 30 minutes. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install freemocap[cuda]   (NVIDIA GPU) or pip install freemocap[cpu]
# from source:
uv venv
uv sync
uv run python freemocap/__main__.py
cd freemocap-ui && npm install && npm run dev
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Synchronized videos from 2 or more cameras in synchronized_videos/, A camera calibration TOML or ChArUco calibration videos |
| Output | output_data/ with .npy, .csv and .parquet 3D keypoint files, tracker_schema.json, camera_calibration.toml and annotated_videos/, .blend with skeleton, hand and face meshes, center of mass, camera frustums and lighting (MediaPipe only) |
| Primary | Motion capture |
| Supporting | Animation |

Skip when you cannot get consent from every person on camera, or when the motion is flight, hover or anything a human cannot perform; capture records what the performer did. Consider [rokoko-studio-live](rokoko-studio-live.md), [momask](momask.md), [4d-humans](4d-humans.md). Complementary tools include [blender](blender.md), [blenrig](blenrig.md), [ffmpeg](ffmpeg.md).

The Blender export runs blender --background with freemocap_blender_addon injected into sys.path and builds meshes from the keypoint arrays; it does not create an armature or bone rotations, so retargeting positions to a rig is a separate step (see kit/retarget). The docs say export works for MediaPipe output only; RTMPose gives 3D data with no working export at this commit. The data schema is in tracker_schema.json.

- Skip if you need a stable release: the pinned version is 2.0.0-alpha.26 and the post-hoc guide calls the build an alpha with known bugs.
- Skip if you need bone rotations on a rig straight out of the tool; the Blender export draws a keypoint skeleton mesh, not an armature.

## Craft notes

- The output is point trajectories (.npy, .csv, .parquet) plus calibration. The Blender export draws a skeleton mesh from keypoints and creates no bones or rotations, so a retarget step with foot-contact checks is mandatory.
- At this commit Blender export works only for MediaPipe output; RTMPose gives 3D data but no export. The 3D Reconstruction settings in the UI do not reach the post-hoc pipeline yet.
- The README names port 8005 while the code prefers 53117, and the docs site calls itself AI generated ('A robot wrote these docs'), so check the code before relying on a documented detail.

## Examples

1. **Independent** Record a consenting performer walking with three calibrated cameras, run Post-Hoc with MediaPipe and open the exported .blend.
2. **Combined** Proposed handoff: use a FreeMoCap take only as reference for the landing crouch of the armored character; retarget a cleaned copy to the game rig and keep the raw take out of the repository.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs two or more calibrated cameras, a consenting performer and a capture space; not run for documentation.

## Security, privacy and licensing

- Starts a local FastAPI server (preferred port 53117, up to 50 ports tried upward) with CORS allow_origins '*' and credentials allowed; keep it bound to localhost.
- Dependencies come from Git branches (skellytracker, skellycam and the Blender add-on on main, skelly_synchronize on philip/rewrite) rather than pinned releases.
- Guesses Blender's location by searching every lettered drive and the home folder for blender.exe, then runs Blender with --python on its own script.
- Records video of people and reconstructs their skeleton: treat recordings and the .npy and .parquet outputs as biometric data and keep them out of public repositories.
- Telemetry is on by default: read_telemetry_enabled returns True when no config file exists, and an app_opened event with OS, CPU count and RAM goes to the skellypings server. Opt out in Settings or by writing telemetry_config.json.

**Software license** AGPL-3.0 (LICENSE). The README says a different, paid agreement is available if AGPL does not fit..

**Model license** Pose models (MediaPipe, RTMPose) have separate licenses, not inspected here.

**Commercial use** AGPL-3.0: offering a modified version over a network triggers source-offer duties, and the README invites a separate paid license for other needs. Captured performers and their video are a separate rights question (consent), which the license does not answer. Pose model licenses are separate and not inspected.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| runtime_requirements | requires-python '>=3.11' (pyproject.toml); 'Python 3.9 through 3.11' (README.md) |
| blender_export | 'Blender export currently works with MediaPipe mocap output only' (blender-export.mdx) |
| output | 'Skeleton mesh' built from 'mediapipe_body_3d_xyz.npy' (blender-export.mdx) |
| port | PREFERRED_PORT = 53117 (server_constants.py); 'localhost:8005' (README.md) |
| telemetry | 'Defaults to True if no config file exists.' (telemetry_config.py) |
| license | GNU AFFERO GENERAL PUBLIC LICENSE Version 3 (LICENSE) |
| alpha | 'This is an early build.' (posthoc-mocap.mdx) |

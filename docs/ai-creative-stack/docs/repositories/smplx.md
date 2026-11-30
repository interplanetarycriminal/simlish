# SMPL-X

Use for loading the SMPL, SMPL+H and SMPL-X parametric human body models and posing them from parameters.

> #81 · Character performance and filmmaking · Source J (filmmaking, V8) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/vchoutas/smplx)
- Verified 2026-11-30 against default branch `main` at [`1265df7ba545`](https://github.com/vchoutas/smplx/commit/1265df7ba545e8b00f72e7c557c766e15c71632f).
- GitHub reports archive state **false** and a repository push at `2024-08-12T05:09:47Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the filmmaking post (V8): 15 listed, 12 new, three repeated here (UniRig, Blender MCP, Real-ESRGAN). The post URL was not supplied.

- [README.md](https://github.com/vchoutas/smplx/blob/1265df7ba545e8b00f72e7c557c766e15c71632f/README.md)
- [LICENSE](https://github.com/vchoutas/smplx/blob/1265df7ba545e8b00f72e7c557c766e15c71632f/LICENSE)
- [requirements.txt](https://github.com/vchoutas/smplx/blob/1265df7ba545e8b00f72e7c557c766e15c71632f/requirements.txt)

## Runtime, hardware and setup

- **Type** library and model files. Primary language Python.
- **Platforms** Unverified.
- **Runtime** `pip install smplx[all]` or setup.py. Needs PyTorch, numpy and the registered model files (SMPLX_*.npz or .pkl). SMPL and SMPL+H pickles need their Chumpy objects removed with the scripts in tools/ first. examples/demo.py also needs pyrender and trimesh.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** `python examples/demo.py --model-folder $SMPLX_FOLDER --plot-joints=True --gender="neutral"`. Switch between SMPL, SMPL+H, MANO and SMPL-X with model_path or model_type. Conversion between models uses transfer_model with config_files/*.yaml.
- **Credentials and services** Free registration on each model website to download the files.

| Hardware | Documented value |
| --- | --- |
| GPU | Unverified |
| Minimum VRAM | Not documented |
| Recommended VRAM | Not documented |
| System RAM | Not documented |
| Storage | Not documented |
| CPU fallback | not documented |
| Training versus inference | Model evaluation only; fitting (SMPLify-X) is a separate repository. |
| Weights | Registered download at smpl-x.is.tue.mpg.de (SMPL-X), mano.is.tue.mpg.de (SMPL+H), smpl.is.tue.mpg.de and smplify.is.tue.mpg.de (SMPL) (Registration required; no redistribution) |
| Weights size | Not documented |
| Notes | The pinned README states no hardware figures. |

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
pip install smplx[all]
# then download the model files from the registered site and arrange them as models/smplx/SMPLX_NEUTRAL.npz etc.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | Pose parameters (theta), shape parameters (beta) and expression parameters (psi), Registered model files |
| Output | Mesh vertices and joints as tensors, OBJ through transfer_model/write_obj.py |
| Primary | Rigging |
| Supporting | Motion capture, Facial animation |

Skip if the release is commercial and you lack a commercial license from the model owner; the LICENSE allows only non-commercial research, education and artistic use. Consider the existing project toolchain. Complementary tools include [4d-humans](4d-humans.md), [blender](blender.md), [momask](momask.md).

A body model, not a rig for your character. Use it as a fitting target or a reference skeleton, and convert between SMPL and SMPL-X explicitly with transfer_model, since their joints and vertex sets differ.

- Skip if you only need a retarget skeleton for a stylized character; a Blender armature and a bone map are enough.
- Skip as an animation generator: it does not produce acting, only a posable body that other tools fit or drive.

## Craft notes

- SMPL-X has 10,475 vertices and 54 joints, including neck, jaw, eyeballs and fingers, and its function takes pose, shape and facial expression parameters. SMPL (body) and SMPL+H (hands) are separate models, and a pose from one does not load into another. Use transfer_model, not index remapping.
- Model rotation is about the pelvis, so changing the global pose to a new coordinate system needs a pelvis-centered correction (a README section links the derivation). Handle this before putting SMPL motion on a Blender root.
- The license wording is wider than the manual's summary. The pinned LICENSE grants non-commercial scientific research, education and artistic projects, while the README header says 'non-commercial scientific research purposes'. Both bar commercial use.

## Examples

1. **Independent** Run examples/demo.py with a registered SMPLX_NEUTRAL.npz to plot a posed body and its joints.
2. **Combined** Proposed handoff: use smplx joint names as the documented source skeleton when converting 4d-humans pose parameters into a BVH for blender.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs registered model files that cannot be downloaded or redistributed here.

## Security, privacy and licensing

- SMPL and SMPL+H model files are Python pickles that need Chumpy; tools/README says to remove Chumpy objects first. Load pickles only from the registered source.
- Registration downloads are archives from third-party hosts outside GitHub.
- Registration records an account with the model owner. Fitted parameters from real people are personal data.

**Software license** Software Copyright License for non-commercial scientific research purposes (LICENSE). The grant text covers non-commercial scientific research, non-commercial education, or non-commercial artistic projects. GitHub label NOASSERTION..

**Model license** Same Max Planck license. Commercial, pornographic, military and surveillance uses are prohibited, and so is training models for those uses..

**Commercial use** Commercial use is prohibited, including 'production of other artifacts for commercial purposes'. The grant allows non-commercial scientific research, education and artistic projects. No redistribution or sharing with third parties without Max Planck's written permission, and no fake, libelous or misleading content. A commercial film needs a separate commercial license from the model owner.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| license_grant | 'non-commercial scientific research, non-commercial education, or non-commercial artistic projects' (LICENSE) |
| size | 'has N = 10, 475 vertices and K = 54 joints' (README.md) |
| download | 'register to get access to the downloads section' (README.md) |

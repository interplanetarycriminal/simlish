# LeoMoon LightStudio

Use for building, saving and switching studio light setups around a subject, with profiles, light textures, light linking and EXR HDRI export.

> #98 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/leomoon-studios/leomoon-lightstudio)
- Verified 2026-11-30 against default branch `master` at [`fe279acb544f`](https://github.com/leomoon-studios/leomoon-lightstudio/commit/fe279acb544f297ac2c14cbd900db00f45091db7).
- GitHub reports archive state **false** and a repository push at `2026-10-12T05:19:56Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/leomoon-studios/leomoon-lightstudio/blob/fe279acb544f297ac2c14cbd900db00f45091db7/README.md)
- [CHANGELOG.md](https://github.com/leomoon-studios/leomoon-lightstudio/blob/fe279acb544f297ac2c14cbd900db00f45091db7/CHANGELOG.md)
- [pyproject.toml](https://github.com/leomoon-studios/leomoon-lightstudio/blob/fe279acb544f297ac2c14cbd900db00f45091db7/pyproject.toml)
- [blender_manifest.toml](https://github.com/leomoon-studios/leomoon-lightstudio/blob/fe279acb544f297ac2c14cbd900db00f45091db7/lightstudio/blender_manifest.toml)
- [LICENSE](https://github.com/leomoon-studios/leomoon-lightstudio/blob/fe279acb544f297ac2c14cbd900db00f45091db7/LICENSE)

## Runtime, hardware and setup

- **Type** Blender extension. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender 5.1.0 or later (lightstudio/blender_manifest.toml, version 3.2.1). The README says tested with Blender 5.1.1. Earlier releases covered older Blender (2.16.3 added 5.1, 2.16.1 added 4.4). Advanced mesh lights need Cycles; Basic lights are area lights that work in EEVEE.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** N panel LightStudio tab. Profiles, Multi Profile Mode, per-light texture, color, intensity, masks and grid, Light Linking and Shadow Linking rows, Export EXR HDRI.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download leomoon-lightstudio-X.Y.Z_blender-A.B.C.zip from the Releases page, then Preferences > Get Extensions > Install from Disk. Do not use Code > Download ZIP (README).
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A subject in a Blender scene, Light profiles (.lls) and HDR light textures |
| Output | A lit scene with light objects, Exported profiles, Equirectangular EXR HDRIs |
| Primary | Lighting and camera |
| Supporting | 3D rendering |

Skip when you need the same lighting on every asset for material review: a fixed rig you never edit keeps checks comparable. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [camera-shakify](camera-shakify.md).

Use it for the showcase rig and keep a separate neutral material-check rig. Light profiles carry no link targets, because link targets are scene-local.

- Skip on Blender older than 5.1: the extension needs 5.1.0 or later.
- Skip advanced mesh lights if the shot renders in EEVEE: they use Cycles-only light behavior; switch the light to Basic.

## Craft notes

- Advanced lights are Cycles-only mesh lights; Basic lights are Blender area lights that also work in EEVEE (README Limitations). Choose the renderer first, then the light type.
- Light Linking and Shadow Linking targets are scene-local and are not saved in .lls profiles; imported lights start with no targets.
- Lights can be animated and profiles can be keyed in Multi Profile Mode, so a turntable can step through light setups. The Control Panel coordinates match the EXR export (3.0.0 notes).

## Examples

1. **Independent** Add a three-light profile around a character, save it as a profile, and render the same pose with two profiles.
2. **Combined** Proposed handoff: light the validated character with a saved profile, add the Camera Shakify camera for one shot, and render both in Blender.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- The manifest declares a files permission: import and export of profile .blend files, EXR renders and opening the textures folder.
- Importing a profile .blend brings in whatever that file contains; import profiles only from sources you trust.
- The manifest declares no network permission.

**Software license** GPL-3.0-or-later (lightstudio/blender_manifest.toml); LICENSE is the GPL version 3 text.

**Commercial use** The README calls it free and open source and invites funding through a paid Blender Market listing. The 15 bundled HDR light textures have no separate license stated.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| minimum | blender_version_min = "5.1.0" (lightstudio/blender_manifest.toml) |
| tested | 'Tested with Blender 5.1.1' (README.md) |
| limits | 'Advanced mesh lights use Cycles-only Blender light behavior' (README.md) |

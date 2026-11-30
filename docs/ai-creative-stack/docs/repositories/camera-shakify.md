# Camera Shakify

Use for adding captured handheld camera shake to Blender cameras as drivers on a shake action, with influence and scale per shake.

> #99 · Blender technical artistry · Source K (Blender technical artistry, V9) · smoke test: **not run**

## Evidence and maintenance

- [Canonical reference](https://github.com/EatTheFuture/camera_shakify)
- Verified 2026-11-30 against default branch `master` at [`a59d9f91dd89`](https://github.com/EatTheFuture/camera_shakify/commit/a59d9f91dd899dd5e8539dec1e7d5d2c69516920).
- GitHub reports archive state **false** and a repository push at `2026-02-07T11:39:52Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the Blender technical-artistry post (V9): 13 listed, all new. The post URL and author were not supplied.

- [README.md](https://github.com/EatTheFuture/camera_shakify/blob/a59d9f91dd899dd5e8539dec1e7d5d2c69516920/README.md)
- [CHANGELOG.md](https://github.com/EatTheFuture/camera_shakify/blob/a59d9f91dd899dd5e8539dec1e7d5d2c69516920/CHANGELOG.md)
- [blender_manifest.toml](https://github.com/EatTheFuture/camera_shakify/blob/a59d9f91dd899dd5e8539dec1e7d5d2c69516920/blender_manifest.toml)
- [LICENSE_CODE.md](https://github.com/EatTheFuture/camera_shakify/blob/a59d9f91dd899dd5e8539dec1e7d5d2c69516920/LICENSE_CODE.md)
- [LICENSE_DATA.md](https://github.com/EatTheFuture/camera_shakify/blob/a59d9f91dd899dd5e8539dec1e7d5d2c69516920/LICENSE_DATA.md)
- [__init__.py](https://github.com/EatTheFuture/camera_shakify/blob/a59d9f91dd899dd5e8539dec1e7d5d2c69516920/__init__.py)

## Runtime, hardware and setup

- **Type** Blender extension. Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender 4.4.0 or later (blender_manifest.toml, version 0.5.1). The README says 0.5.0 or later needs 4.4; 0.3.x and 0.4.x needed 4.2 or 4.3. Version 0.5.1 (2026-02-07) fixes a Blender 5.0 API change that stopped the location shake from animating. bl_info still reads 0.5.0.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** Add a shake item to a camera, then set Influence, Scale and, optionally, Manual Timing (animate time through the shake yourself). The Prep Blend File For Render Farm button writes a small startup script into the .blend.
- **Credentials and services** None.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Install from the Blender Extensions platform (the changelog links it) or from the release zip; the camera properties get a Camera Shakify panel.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A Blender camera |
| Output | Constraints, drivers and a shake action on the camera setup |
| Primary | Lighting and camera |
| Supporting | Animation |

Skip for inspection, turntable and QA renders: shake hides the surface errors those renders exist to show. Consider the existing project toolchain. Complementary tools include [blender](blender.md), [lightstudio](lightstudio.md).

Keep a steady camera for inspection and make a separate camera for the shaken shot. Shakes need the add-on to play, so bake the camera if the file goes anywhere without it.

- Skip when the file goes to a render farm or another machine without the add-on, unless you bake the camera or use the farm-script button and accept its auto-run script.
- Skip on Blender older than 4.4: 0.5.0 and later need 4.4 or newer.

## Craft notes

- Shakes are captured motion stored in shake_data.py (CC0), applied by constraints with scripted drivers, so they stay editable (influence, scale, manual timing) until you bake.
- Without the add-on, shakes do not function. Either bake the camera to keyframes or use the farm-script button, which registers the minimal types the shakes need (0.4.0).
- 0.5.0 moved to Blender 4.4's slotted and layered Action API, and 0.5.1 repaired a Blender 5.0 driver change. Older copies may fail on current Blender.

## Examples

1. **Independent** Add a Camera Shakify shake to a hero camera, tune Influence and Scale, and render a 3 second shot.
2. **Combined** Proposed handoff: render a steady turntable first, then add Camera Shakify to a separate cinematic camera and light both shots with the same profile.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not run**. No run is recorded.

## Security, privacy and licensing

- Prep Blend File For Render Farm writes a small auto-execute Python script into the .blend (CHANGELOG 0.4.0). It only runs when Blender is allowed to run scripts; treat such files like any file with embedded script.
- The shakes use scripted driver expressions and constraints on the camera (__init__.py).
- No network permission is declared in the manifest; the permissions block is commented out.

**Software license** Code GPL-3.0-or-later (LICENSE_CODE.md, blender_manifest.toml). Motion data CC0 (LICENSE_DATA.md). GitHub shows NOASSERTION because there is no single LICENSE file..

**Commercial use** GPL for the code. The shake data in shake_data.py is CC0, so the captured motion has no use restrictions. Renders are your own output.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| minimum | 'Versions 0.5.0 or later require Blender 4.4 or later.' (README.md) |
| data_license | 'camera shake data ... is dedicated to public domain' via CC0 (LICENSE_DATA.md) |
| farm | 'creating a small auto-execute Python script in the blend file' (CHANGELOG.md) |

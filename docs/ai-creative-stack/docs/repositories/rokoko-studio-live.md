# Rokoko Studio Live

Use for receiving live Rokoko Studio body, finger, face, prop and camera data in Blender, recording it to keyframes, and retargeting existing animation between rigs.

> #114 · Character performance and filmmaking · Source M (character studio, V10) · smoke test: **not feasible here**

## Evidence and maintenance

- [Canonical reference](https://github.com/Rokoko/rokoko-studio-live-blender)
- Verified 2026-11-30 against default branch `master` at [`a0741767d1be`](https://github.com/Rokoko/rokoko-studio-live-blender/commit/a0741767d1be631dec889c7bf4e164e64b3cd9b6).
- GitHub reports archive state **false** and a repository push at `2026-11-12T11:38:14Z`. Push activity is a maintenance signal, not a quality rating.
- Attribution: User-supplied transcript of the character-studio post (V10): 14 listed, 10 new, four already present (Blender MCP, Blender, Godot, Three.js). The post URL was not supplied.

- [README.md](https://github.com/Rokoko/rokoko-studio-live-blender/blob/a0741767d1be631dec889c7bf4e164e64b3cd9b6/README.md)
- [LICENSE.md](https://github.com/Rokoko/rokoko-studio-live-blender/blob/a0741767d1be631dec889c7bf4e164e64b3cd9b6/LICENSE.md)
- [__init__.py](https://github.com/Rokoko/rokoko-studio-live-blender/blob/a0741767d1be631dec889c7bf4e164e64b3cd9b6/__init__.py)
- [version_compatibility.json](https://github.com/Rokoko/rokoko-studio-live-blender/blob/a0741767d1be631dec889c7bf4e164e64b3cd9b6/version_compatibility.json)
- [library_manager.py](https://github.com/Rokoko/rokoko-studio-live-blender/blob/a0741767d1be631dec889c7bf4e164e64b3cd9b6/core/library_manager.py)
- [login_manager.py](https://github.com/Rokoko/rokoko-studio-live-blender/blob/a0741767d1be631dec889c7bf4e164e64b3cd9b6/core/login_manager.py)
- [recorder.py](https://github.com/Rokoko/rokoko-studio-live-blender/blob/a0741767d1be631dec889c7bf4e164e64b3cd9b6/core/recorder.py)

## Runtime, hardware and setup

- **Type** Blender add-on (live data receiver, recorder and retargeter). Primary language Python.
- **Platforms** Unverified.
- **Runtime** Blender 3.3 or later: version_compatibility.json lists add-on 1.4.4 for Blender 3.3.0 to 5.2.99 (the README badge says 2.80+, the code refuses versions below 3.3 and defines a soft minimum of 4.4). Rokoko Studio 2.4.8 or later for streaming. Internet access while the add-on installs its Python libraries with pip into a per-Python-version folder. A character in T-pose.
- **Execution** local.
- **Agent paths** Generic coding agent via project files. Client claims describe documentation and remain untested here unless the smoke test says otherwise.
- **Configuration** In Studio: Streaming > Blender row > wrench > Include Connection (optional forward IP and port), then activate. In Blender: N panel > Rokoko > Start Receiver (default port 14043). Select the armature, pick the Actor, Auto Detect bones, pose it in T-pose and press Set as T-Pose. To retarget: Build Bone List, Auto Scale if sizes differ, same pose on both armatures, Retarget Animation.
- **Credentials and services** The add-on contains a Rokoko account login flow (login_manager.py opens id.rokoko.com); whether streaming itself needs it is not documented.

Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.

```sh
Download the repository ZIP (master). In Blender: Edit > Preferences > Add-ons > Install..., choose the ZIP and enable Rokoko Studio Live. The first enable can take minutes while libraries download.
```

## Contracts and selection

| Boundary | Contract |
| --- | --- |
| Input | A UDP stream from Rokoko Studio (JSON v2 or higher; LZ4 optional), An armature in T-pose, A source armature with animation, for retargeting |
| Output | Live pose on the target armature, plus face and prop objects, Recorded keyframes on the scene timeline at the receiver FPS, A retargeted action on another armature |
| Primary | Motion capture |
| Supporting | Animation, Facial animation |

Skip when you have no Rokoko Studio setup or capture hardware; the add-on only receives and retargets, and captures nothing itself. Consider [freemocap](freemocap.md), [momask](momask.md), [4d-humans](4d-humans.md). Complementary tools include [blender](blender.md), [blenrig](blenrig.md), [gamerig](gamerig.md), [gltf-blender-io](gltf-blender-io.md).

The receiver writes pose data onto an armature through a bone map; the recorder converts timestamps to keyframes and sets the scene frame rate to the receiver FPS. Keep the raw recorded action, then retarget and bake onto the production rig. The MoMask README reports that Rokoko retargeting usually left large foot errors, so check foot contacts after any retarget.

- Skip if you need an offline, no-network install: the first enable downloads Python libraries with pip.
- Skip if an add-on that disables TLS certificate verification in Blender's Python process is unacceptable (see security notes).

## Craft notes

- Setup needs a T-pose character. Auto Detect fills the bone map, but you still fix missing bones by hand and press Set as T-Pose; retargeting needs both armatures in the same pose.
- Recording converts the live timestamps to keyframes and sets the scene frame rate to the receiver FPS (core/recorder.py). Compare it with your project frame rate before baking.
- For performance, close the timeline and action editors while streaming and enable Hide Meshes during Play (README).

## Examples

1. **Independent** Start Studio streaming to Blender, start the receiver, map a T-pose armature and record a short take to keyframes.
2. **Combined** Proposed handoff: record a performer's landing crouch, retarget it onto the studio rig with foot contacts checked, keep the raw take private and bake a cleaned action for export.

For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.

## Smoke test

**not feasible here**. Needs Rokoko Studio, a capture source and a live stream; not run for documentation.

## Security, privacy and licensing

- Installs Python packages with pip --target when enabled and, on non-Windows systems, retries with sudo if that fails (core/library_manager.py).
- core/login_manager.py sets ssl._create_default_https_context to an unverified context at module level, which turns off certificate checks for HTTPS in the same Blender Python process; updater.py does the same inside its download functions.
- login_manager.py embeds an AWS AppSync API key and talks to rmp-gql-public.rokoko.com over GraphQL and a WebSocket. A built-in updater downloads releases from GitHub. A UDP receiver listens on the chosen port (default 14043) while started.
- Streams performer body, face and finger data over UDP, possibly across the local network; keep it on a trusted network and treat recordings as biometric data.
- The account login and library features send requests to Rokoko servers.

**Software license** LGPL-3.0 (LICENSE.md); the README license badge says MIT, which the file does not support..

**Commercial use** LGPL-3.0 for the add-on code. Rokoko Studio, capture hardware and any Rokoko cloud features are separate commercial products with their own terms, not in this repository. The license of the bundled sample character (resources/models/Newton) is not stated.

## Evidence quotes

| Field | Upstream wording and file |
| --- | --- |
| runtime_requirements | '1.4.4': minimum_blender '3.3.0', maximum_blender '5.2.99' (version_compatibility.json) |
| port | 'Default port is 14043' (README.md) |
| license | GNU LESSER GENERAL PUBLIC LICENSE Version 3 (LICENSE.md); badge 'License-MIT' (README.md) |
| tls | ssl._create_default_https_context = ssl._create_unverified_context (core/login_manager.py) |
| pip | 'pip', 'install', '--target=' ... retry with 'sudo' (core/library_manager.py) |
| t_pose | 'Your character in Blender must be in T-pose' (README.md) |

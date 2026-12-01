# Export and effects

The delivery GLB is the contract for geometry, skin, clips and socket nodes. Effects, event times and gameplay state are not in it. Keep the Blender source, export a separate delivery file from it, and ship the effect assets and the event manifest beside the GLB.

![The GLB carries geometry, skin and clips from a copy of the Blender source; effects and event times travel in separate files; the film renders from the same source with Blender cameras](../diagrams/character-export-contract.svg)

[Editable diagram](../diagrams/character-export-contract.mmd) · Back to the [role guide](README.md). Existing formats and axes: [export contracts](../3d-pipeline/export-contracts.md).

## What the glTF export carries

All settings below are from the pinned glTF-Blender-IO source (add-on 5.4.23, written for Blender 5.3). Blender bundles this add-on, so do not install a second copy. Record the bundled add-on's version in the runtime record. The catalogue's fixtures ran Blender 5.2.2.

| Item | Carried? | Detail |
| --- | --- | --- |
| Meshes, metallic-roughness materials | Yes | Bake maps first; check alpha mode, color spaces, normals and sizes in the consumer |
| Skin and joints | Yes | 4 influences by default (`export_influence_nb`); limit and normalize before export |
| Which bones | All, by default | `export_def_bones` is off, so control and IK bones travel too. Turn it on, then check for one root |
| Actions as clips | Yes | `ACTIONS` mode writes one named clip per action; sampling is on by default |
| Shape keys | Yes | Morph targets; keep the count small for the web |
| Objects parented to a bone | Yes | Exported as children of that bone's joint node. This is how an empty becomes a socket |
| Custom properties | Only with `export_extras` | Off by default. Use it to mirror socket names or ids; the manifest stays the authority |
| Timeline markers | No evidence | Not found in the animation files read. Put event times in the manifest |
| Constraints, drivers, simulations, procedural nodes | No | Bake to keys or ship separately |
| Effects | No | Blender's exporter writes none. Effekseer's own editor has a glTF exporter that adds an `Effekseer` extension; only an Effekseer-aware loader reads it |

Pin the export arguments in a script, not in the UI: `export_def_bones` true, `export_animation_mode` `ACTIONS`, `export_extras` true if you carry ids, `export_yup` true, `export_influence_nb` 4, `export_leaf_bone` false. Save the argument dictionary and the output SHA-256 as the export record. Apply modifiers (`export_apply`) only for static parts.

## Sockets

A socket is an empty parented to a bone. It gives an effect a place that follows the animation without touching the skin.

- Names are lowercase with underscores and no `.001` suffixes: `socket_thruster_l_01`. These are example names, not the fixture's. Three.js sanitizes node names (general practice), so avoid spaces and punctuation.
- The rigger owns the list, the parent bone and the local transform in meters (translation, quaternion `xyzw`, scale).
- Record each socket's emission direction as a unit vector in socket-local space and check it in the consumer. Do not rely on "the empty's Z axis": the export converts Blender's +Z up to glTF's +Y up.
- Rigid armor pieces are parented to bones, not skinned. Their parent bone is part of the contract.
- Verify after import: each named node exists, has the expected joint as parent, and its world position follows the bone through each clip.

## Who owns what at runtime

The thrusters are fictional effects, not propulsion engineering.

- **Gameplay owns movement.** Clips are authored motion. The state machine chooses the clip; effects react to state.
- **Root motion has one authority per action:** `gameplay`, `clip` or `none`. If the clip moves the root and gameplay also moves the character, the character travels twice. Default: `gameplay` in the runtime, `clip` in the film. Record it in the manifest.
- **Effects reflect state, they never decide it.** An effect starts at an event, runs while the state holds and stops at an event.
- **One implementation per target.** The runtime can use native particles or an Effekseer runtime; the film can use Blender's own emission or particles. Timing must follow the same manifest times in both.
- **Time is explicit.** Event times are seconds from the start of the action. Record the frame rate as a rational. Seeking must be deterministic: see the [time contract](../contracts/time-contract.md). The film timeline and the game clock stay separate; they share the event ids, not a clock.

## `vfx-event-manifest.json`

Proposed contract. The manual names action name, event time, socket name, local transform, effect id, lifecycle, intensity curve and target runtime, plus explicit time units and root-motion authority.

| Block | Field | Meaning |
| --- | --- | --- |
| top | `schema_version`, `character_id` | |
| top | `source_glb` | `path` and `sha256` of the delivery GLB the manifest was written against |
| `time` | `unit` (`seconds`), `fps` (`num`, `den`), `origin` | Origin is the start of the action's clip |
| `time` | `root_motion_default` | `gameplay`, `clip` or `none` |
| `sockets[]` | `name`, `parent_bone`, `local_transform`, `emit_axis` | Written by the rigger; must exist in the GLB |
| `effects[]` | `id`, `kind`, `implementation`, `budget` | `kind`: `emissive`, `particles` or `mesh`. `implementation`: `runtime`, `asset`, `sha256`. `budget`: `max_particles` |
| `events[]` | `id`, `action`, `time`, `socket`, `effect`, `lifecycle` | `lifecycle`: `start`, `loop`, `stop` or `burst` |
| `events[]` | `intensity_curve`, `root_motion_authority`, `targets` | Curve: `interpolation` and `keys` of `[t, value]`, with `t` relative to the event. `targets`: `three`, `godot`, `film` |

```json
{"schema_version": "0.1", "character_id": "example",
 "source_glb": {"path": "character/runtime/body_v003.glb", "sha256": "..."},
 "time": {"unit": "seconds", "fps": {"num": 24, "den": 1}, "origin": "action start", "root_motion_default": "gameplay"},
 "sockets": [{"name": "socket_thruster_l_01", "parent_bone": "back_l", "emit_axis": [0, -1, 0],
              "local_transform": {"translation_m": [0.1, 0, -0.05], "rotation_xyzw": [0, 0, 0, 1], "scale": [1, 1, 1]}}],
 "effects": [{"id": "thruster_glow", "kind": "emissive", "implementation": {"runtime": "three-native", "asset": "fx/glow.json", "sha256": "..."}, "budget": {"max_particles": 0}}],
 "events": [{"id": "lift_off.glow_start", "action": "lift_off", "time": 0.25, "socket": "socket_thruster_l_01",
             "effect": "thruster_glow", "lifecycle": "start", "intensity_curve": {"interpolation": "linear", "keys": [[0, 0], [0.4, 1]]},
             "root_motion_authority": "gameplay", "targets": ["three", "film"]}]}
```

Example events from the manual: take-off starts the glow, hover maintains a loop, landing ends the loop and plays a dust burst. Actual times depend on the approved animation. Validate: every action exists in the GLB, every socket and effect id resolves, every time lies inside the clip duration the consumer reports, every `loop` has a `stop` or ends with its action, and no `stop` precedes its `start`.

## Choosing the effect implementation

| Need | Pick | Boundary |
| --- | --- | --- |
| A glow and a few sprites | Native runtime particles and emissive materials | No plug-in, no extra format. Default |
| A designer wants an editor, many layered effects | [Effekseer](../repositories/effekseer.md) | Effects are `.efkefc` or `.efkproj`, not in the GLB. Its README links runtimes for Unity, Unreal, Godot (a Godot 3 repository) and Cocos2d-x and lists WebGL, but names no Three.js adapter. Confirm your target first |
| A custom simulation | [Taichi](../repositories/taichi.md) | A language, not an editor. Write per-frame caches (PLY, arrays, images) at a fixed step and bake. Prefer Blender or engine simulation when it suffices |
| A film pass | The same effect, rendered offline | Timing from the same manifest |

## Film reuse

Render from a copy of the same `.blend` with Blender cameras and lights. Compositing consumes image sequences or clips, never the authoring rig. The `shot-render-manifest.json` in the manual lists `shot_id`, frame start and end, rational fps, dimensions, renderer and version, scene revision, assets and hashes, seed, cache policy, color transform, alpha mode, output paths, audio cue ids and render evidence. Its home is the cinema workflows; the studio only needs its asset hashes to match the delivery GLB's.

## Checks before handoff

| Check | How |
| --- | --- |
| One root, normalized weights, at most 4 influences | [kit/meshgate](../../kit/meshgate/README.md) or `scripts/blender/validate_asset.py` on the GLB |
| Budget census: triangles, bones, clips, sockets | [kit/charbudget](../../kit/charbudget/README.md) |
| Clip names and durations survive import | List them in the consumer; compare with the manifest |
| Sockets exist and follow bones | Import, play each clip, compare world positions |
| Hover loop has no seam | [kit/loopgate](../../kit/loopgate/README.md) on frames or video |
| Build, asset and runtime gates tied to hashes | [kit/runtimegate](../../kit/runtimegate/README.md) |

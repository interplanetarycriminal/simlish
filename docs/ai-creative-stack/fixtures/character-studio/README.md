# Character studio fixture

One original armored character, made by five roles with separate write scopes, delivered as a GLB, played in Three.js and filmed as a 19.25 second teaser. It is the executable proof of the [five-role character studio](../../docs/character-studio/README.md) and [its workflow](../../docs/workflows/character-studio.md) (manual V10, section 7).

![Skerry Vane hovering at dusk with her lantern lit, the dark lighthouse behind her](out/hero.jpg)

**Skerry Vane, Keeper of the Ninth Light.** A lighthouse lantern room worn as a helmet: a drum lens with prism rings, a bullseye, two shutters that slide like a signal lamp, a gallery rail, a verdigris roof and a pennant. Ship bells are the boots, shoulders, cuffs and thruster nozzles. Four pods fold behind her back and open into an X. She is original to this fixture. The thrusters are a visual effect for a fictional character.

![Twelve frames of the teaser, from the dark tower to the lit one](out/contact-sheet.jpg)

## The five roles

| Role | Script | Writes only | Handoff |
| --- | --- | --- | --- |
| Modeler | `roles/modeler.py`, `roles/lib/geo.py` | `handoff/modeler/` | 66 closed parts, 11 PBR materials, 7 packed textures, pivots, 9 attachment points, vertex AO |
| Rigger | `roles/rigger.py` | `handoff/rigger/` | 38 export bones, 8 control bones, rigid parenting, one skinned pennant, bone map, bind pose |
| Animator | `roles/animator.py` | `handoff/animator/` | `liftoff` 3 s, `hover` 4 s loop, `landing` 3 s, markers, root-motion contract |
| Integrator | `roles/export_glb.py`, then `roles/integrate.py` | `out/skerry.glb`, `handoff/export/`, `handoff/integrator/` | Delivery GLB, Blender-evaluated reference poses, binding report |
| VFX | `roles/vfx.py` | `vfx-event-manifest.json`, `handoff/vfx/` | 26 events bound to markers, sockets and the GLB hash |

[character-work-packages.json](character-work-packages.json) holds six packages. The integrator owns two, because the event manifest names the GLB it was written against. [kit/workledger](../../kit/workledger/README.md) runs them in order, hashes the project around each one and stops a package that writes outside its scope. Each package has a gate in `roles/gate.py` that refuses a handoff made from an older input.

- The rigger uses only constraints that bake: leg IK with a pole, and Copy Rotation for feet and gimbals. Controls never reach the GLB.
- The animator writes curves in character axes. Blender evaluates the constraints and the result is baked to plain bone transforms. The pennant is simulated against the baked head and closed over the loop.
- The root bone moves only in height. Horizontal position, heading and lean belong to the runtime's actor node.
- An event's time belongs to the animator. What happens at that time belongs to the VFX artist.

## Run it

```sh
node run.mjs            # build (workledger), then every check; writes out/result.json
node run.mjs --film     # also render the teaser (kit/framecap) and the Cycles hero still
```

Requirements: Node 22, Python 3.10 with numpy (jsonschema for the contract checks), Blender 5.x (`BLENDER`, `PATH` or a default location), Chrome, FFmpeg, and jsDelivr for `three@0.187.0`. No GPU: Chrome uses software WebGL and Cycles uses the CPU.

To play, serve this folder over HTTP and open `index.html`. Space lifts off or lands, WASD or arrows fly, dragging looks around. Fly over the three dark beacons and the Ninth Light burns again. `film.html#t=12.2` opens the film at that second.

| File | Role |
| --- | --- |
| `bible.json` | Approved brief, palette, dimensions and budget |
| `web/machine.js` | State machine, event schedule and fixed-step simulation. No Three.js, so Node checks it directly |
| `web/character.js` | Exact posing: a pose depends only on action and time |
| `web/vfx.js` | Plumes, embers, sparks, dust and beam, driven by the manifest. Particles are stateless |
| `web/world.js`, `web/post.js` | Dusk bay, lighthouse and beacons; bloom, grade and grain |
| `web/film.js` | Eight shots. Camera, staging and cues are functions of time ([time contract](../../docs/contracts/time-contract.md)) |
| `film/score.py`, `film/hero.py` | Synthesized sound from the film's cue list; Cycles still from the source character |
| [vfx-event-manifest.json](vfx-event-manifest.json), [shot-render-manifest.json](shot-render-manifest.json) | Section 7 contracts, checked against [registry/contracts](../../registry/contracts) |

## Results

`node run.mjs --film` on 2026-11-30, after the teaser was repaired: **pass, 54 of 54 checks, 18 of them planted defects** ([out/result.json](out/result.json)). Blender 5.2.2 LTS, Chrome 158 with SwiftShader, three r187, FFmpeg 7.1, Windows 11, i9-12900KF under shared load.

| Check | Result |
| --- | --- |
| Packages | Six of six done inside their scope. The rebuilt GLB is byte-identical to the previous build |
| GLB in Blender | Same 38 bones and parents, three actions, durations 3, 4 and 3 s, sockets within 0.003 mm |
| GLB in Three.js | 42 poses: sockets within 0.002 mm, bones within 0.008 mm, thrust direction dot at least 0.999999 |
| Hover loop | Position gap 0, velocity step 0.022 m/s |
| Landing | Soles within 3.0 mm of the ground from touchdown to the end, slide 0.63 mm. Feet are 18 cm up 3 frames before touchdown |
| Lift-off | Soles within 0.7 mm until the heels roll, slide 0.12 mm |
| Armor clearance | 803 pairs in bind, 7 named poses and every fourth frame. Deepest 1.9 mm, tolerance 4 mm |
| State machine | 21-row contract table, a played session through all four states, 9 kinds of invalid input rejected, 60 random sessions with 3,761 inputs |
| Events | Exactly once per action, once per cycle in the loop, under 138 ways of cutting the clock and in a replayed session |
| Film | Byte-identical frames in order, out of order, in a fresh browser and after two reloads that created the materials in different orders; a `#t=` link opens on the same digest |
| Play page | Real key events lift off, light all beacons, get refused over water, return and land |
| Budget (`renderer.info`) | Character 56,088 triangles and 111 draws. Scene peak with shadows 112,158 triangles, 213 draws, 281 particles, 22 textures. GLB 1.68 MB, textures 135 KB |
| Teaser | 462 frames, 1280x720, 24 fps, 2.03 MB, BT.709 and tagged. AAC sound at -14.3 LUFS with a true peak of -2.7 dBTP after encoding. Six sound cues start within 40 ms of their film time |

| Planted defect | Caught by |
| --- | --- |
| Animator edits the modeler's handoff | workledger: scope deviation, dependents blocked |
| One byte of `model.blend` changes; unknown lifecycle in the manifest | Package gate; schema |
| Renamed clip and bone | Blender re-import |
| Shoulder bell 3 cm into the chest | Clearance |
| Land during lift-off; landing over water; double fire on a boundary; forgotten loop cycles | Logic checks |
| Socket moved 4 mm; loop ends 1 cm high; landing floats 12 mm; feet drift 3 cm | Three.js measures on patched GLB copies |
| The same meshes drawn in reverse order | Pixels change in all 8 probes, the digest does not |
| Unseeded jitter; half the budget; one draw over budget; sound half a second late | Digest; budget; sound onset |

**Code-only against offline 3D.** The same character and event levels cost 0.87 s per 1280x720 frame through software WebGL and framecap (seek, at least two captures, PNG) and 16.3 s for one 128-sample Cycles frame when first measured. The repaired teaser was rendered on a PC at full shared load: 2.5 s per frame, 1,151 s for 462 frames, and 50 s for the Cycles frame. A Cycles film was not rendered.

## What the run taught

1. **A film can pass every seek test in one browser and still not repeat.** Frames matched in order and out of order, but two edge pixels differed after a fresh page load. An `AnimationMixer` interpolant remembers its last key. At a time exactly on a key it may use either neighbor, and the last bit differs. `character.js` resets that index before every pose.
2. **Vertex depth understates thin plates.** Clearance uses the shortest separating move over 26 directions, calibrated on boxes that overlap by a known 10 mm. The first animation pass looked fine and had 19 pairs over tolerance, up to 25 mm: thigh into shin at a 90 degree knee, hands through the lower pods, yokes through the pack. A single inside-test ray also called one clear pair "contained"; three agreeing rays are now required.
3. **Merged meshes took their bones' names.** GLTFLoader renames duplicates silently and the film still looked right. The binding step, which parses the GLB itself, refused it.
4. **Auto-smooth at 38 degrees splits five-sided trims on every edge.** Raising it to 75, merging parts per bone and reducing segments cut the GLB from 2.60 MB to 2.09 MB. Byte normals (`KHR_mesh_quantization`) and byte colors cut it to 1.68 MB, and Blender 5.2 re-imports it.
5. **Only flying found the stick bug.** The table and random sessions passed while the stick was clamped per axis, which bent diagonal headings. The keyboard flight to a beacon showed it.
6. **Cut on the action.** The first edit cut to the low shot after the crouch, so the hold read as a freeze. Starting it 0.2 s earlier shows the weight go down before the launch.
7. **An unshadowed rim light leaks.** It flashed the gallery deck white under the head at touchdown. Turning lights off one at a time on the paused frame found it.
8. **Draw order followed load order.** Three.js sorts opaque objects by material id, and ids follow the order in which the GLB's textures happen to decode. Where surfaces share a depth the last one drawn wins, so 1 to 201 edge pixels per frame changed with a reload while the digest stayed the same. `main.js` now sorts by name.
9. **[filmgate](../../kit/filmgate/README.md) failed the first teaser.** A still actor under a moving camera reads as a freeze, so `film.js` now acts the two grounded shots over the pose: she lifts her head and starts at her own lens, then turns to the tower as it lights. Feet and legs stay with the clip. It also found words that left too soon, a pennant cut by the frame, untagged color and a mix 4 LU under its target.

## Limits

- The acting layer in shots 1 and 8 is not in the GLB and was not run through the armor clearance check. It was judged by eye on close crops.

- One machine. Byte equality is claimed for this host, browser build and software backend only.
- Soles dip up to 3 mm between 24 fps keys because joint rotations interpolate linearly. Frames on keys are exact.
- Clearance covers rigid parts on different bones, plus hands. Undersuit joints and the pennant are not checked, and gaps between sampled frames are not proven.
- Gameplay movement is horizontal only. It integrates at 1/120 s and seeks by replay from checkpoints. The film is closed form.
- Chrome with software WebGL measures draw calls and triangles, not device frame rate. No phone or GPU was timed.
- The Cycles still uses its own emission and glare, matched to the manifest by level, not by pixels.
- `.blend` files are removed after a run. `node run.mjs` rebuilds them.

# springbake

A deterministic secondary-motion solver for cloaks, tails, hair and antennas. It follows a driver clip, simulates bone chains, and bakes rotations into a new glTF clip. A separate `verify` measures the written file and says what is wrong with it.

**Stands in for:** [Spring Bones](../../docs/repositories/springbones.md). It needs no Blender, works on any GLB, and bakes to a clip that three.js, Godot or an engine can play. What Spring Bones has and this does not: an interactive preview in the viewport while you pose, a panel, and settings stored on the bones. Like it, this is an authoring tool. A baked clip does not react to a player. For that, use an engine-side system.

![Six moments of a run that stops dead, driver clip above and baked cloak below](out/strip.png)

[The same run as a film](out/cloak.mp4), driver left, baked right.

## The solver

- **One point mass at each bone tail**, stepped with position Verlet at a fixed rate (480 Hz by default). Output frames sample those steps, so 30, 60 and 120 fps bakes agree where their times meet.
- **Rods stay rigid.** Each chain's length constraints are solved together (a tridiagonal system, gradients from the previous step), so a swinging tip pulls its parent. A last pass from root to tip makes lengths exact. The bake writes rotations only.
- **Joint springs** pull each bone toward its rest place in its parent's frame, with the opposite couple on the parent. `frequency_hz` is the frequency of the chain past that joint, not of one bone, so a long chain does not go limp. If the driver animates a chain bone, the spring follows that pose.
- **Damping** is against the anchor's rigid motion, `drag` against the air (with an optional `wind`). Both are integrated exactly. `bend_damping` resists bones turning against each other.
- **Colliders:** spheres and capsules on bones. Bone capsules are turned out of them around their fixed heads, exactly for one collider. Cloth between two linked chains is tested at three points. Contacts are inelastic, so a deep overlap does not launch anything.
- **Links** are side springs between neighboring chains, for capes.
- **The start:** the chains hang at the first pose before the clip begins. If the clip starts at speed, they hang in the moving frame, so there is no jerk at frame 0. With `"loop": true`, whole cycles run first until the state repeats. Root motion is carried across the seam.

## Use

```sh
python springbake.py bake   hero.glb --config cloak.json --out hero_spring.glb --report r.json --strip strip.png
python springbake.py verify hero_spring.glb --config cloak.json --source hero.glb --rates
python springbake.py pendulum --hz 480
```

[cloak.example.json](cloak.example.json) is the configuration behind the pictures. Exit codes: 0 pass, 1 fail, 2 unknown (for example no `--source` to re-simulate), 3 bad input. It refuses an unstable substep, a bone with two owners, a frame rate that does not divide the substep rate, a looping driver that does not repeat, and overwriting the source. Needs [charbudget](../charbudget/README.md) beside it for `gltfio.py`.

`verify` reads only the GLB and the configuration:

| Check | What it measures |
| --- | --- |
| `channels`, `sampling`, `finite_unit_rotations` | One rotation channel per chain bone and nothing else, uniform keys, unit quaternions |
| `bone_length_drift` | From node positions, at keys and between |
| `anchors_outside_colliders`, `collider_penetration` | Fixed roots inside a collider, and the deepest bone capsule, at keys and between |
| `mesh_penetration` | Skinned vertices inside the bare colliders, against the driver clip |
| `cone_limits`, `seam_spread`, `moves` | Degrees past a limit, the gap between linked chains, and that anything moved |
| `jitter` | RMS of the tip above a cutoff (10 Hz), in the anchor frame |
| `settle_time`, `overshoot` | After the driver stops. Still moving at the end is a FAIL |
| `loop_closure` | First key against last, and the turn rate across the seam |
| `seek_determinism` | The clip sought in random order against a fresh simulation |
| `frame_rate_independence`, `key_rate_is_enough` | With `--rates`: bakes at 30, 60 and 120, and the interpolation error of the 30 fps keys |

## Test

```sh
python test.py
python evidence.py     # the pictures and the film
```

The test compares the solver with closed forms, bakes the lamplighter's cloak (7 chains of 5 bones) and plumes (2 of 3) onto a run that stops dead, measures the written file, plays it in Three.js r187 (headless Chrome, software WebGL) and plants defects. Result on 2026-11-30: **pass, 42 of 42 checks in 702 s** on a busy machine. Windows 11, Python 3.14, numpy 2.5.1, scipy 1.17.1.

| Solver against theory | Measured | Exact |
| --- | --- | --- |
| Damped pendulum, 2 degrees, 6 s | largest error 0.013 percent of the release angle (0.002 percent at 0.2 degrees) | closed form |
| Period of a 90 degree swing | 1.497532 s | 1.497555 s (elliptic integral) |
| Order: period error when the step halves | divides by 4.00 | 4 for second order |
| Three coupled bones with joint springs | 4.087, 9.554, 17.730 rad/s | the same to four figures, from a separate Lagrangian eigenproblem |
| Shaken anchor, steady amplitude | 0.004860 rad | 0.004860 rad |
| Abrupt stop: overshoot, settle time | 0.5911, 2.7271 s | 0.5915, 2.7273 s |
| Resting on a sphere | 40.7206 degrees | 40.7205 degrees |
| Energy over 10 s, three bones, no damping | drifts 0.0002 percent | 0 |

| The baked cloak | Measured | Limit |
| --- | --- | --- |
| Bone length drift | 2e-15 | 1e-5 |
| Deepest bone capsule in a collider | 0.88 mm | 2 mm (189 mm without collisions) |
| Skinned cloak inside the bare colliders | 47 mm, 17 vertices | reported (81 mm in the driver clip) |
| Jitter above 10 Hz | 2.3 mm RMS | 4 mm |
| Settle time, overshoot after the stop | 1.97 s, 0.40 | 2.2 s, 0.75 |
| Gap between chains, over rest | 1.38 | 1.8 |
| Random seeks against a fresh simulation | 2e-5 degrees | 0.05 |
| Bakes at 30, 60 and 120 fps, shared times | 2e-6 degrees apart | 0.02 |
| Walk cycle with root motion, looped | pose 0.04 degrees, after 6 warm-up cycles | 0.5 |
| Three.js bone positions, 15 random seeks | 0.005 mm from this tool's | 0.1 mm |

![Closed form, cloak hem, three key rates, and what happens when the substep follows the frame rate](out/plot.png)

- **Tie the substep to the frame rate and contacts fall apart.** One chain against the body, two substeps per frame: 73 degrees between the 30 and 120 fps bakes (138 degrees at the tip). A free chain hides this: it differs by about a degree.
- **30 fps keys miss the slap.** At the stop they are up to 11.5 degrees wrong between keys (99th percentile 2.0). At 60 fps it is 4.7 (0.5).
- **Contacts are repeatable, not converged.** 480 against 960 Hz differs by 7.9 degrees at worst on that one chain, 0.4 at the median. Pick a rate and keep it.
- **Defects caught:** stretched bone, bone pushed into a leg, jitter, late by three frames, half the keys, non-unit rotations, frozen chain, missing bone, past the cone, chain torn sideways, no collision, no damping, open loop, a config that does not match, an anchor inside a collider, tight settle limits.

Found while building it: joint damping scaled by the whole chain's inertia is unstable at 480 Hz with explicit steps (the cloak exploded, and a looser check had let it through), so damping now acts against the anchor's motion and is integrated exactly. Counting a contact correction as velocity launched any bone that started deep inside a collider. A chain of five bones tuned per bone swings about seven times slower than its setting (its inertia at the root is 55 times one bone's), hence `frequency_hz` on the chain's inertia. The strip showed what no check did: plumes lying flat under their own weight, and a cloak that began the clip with a jerk because it started from rest at running speed.

## What it does not prove

- **It is not cloth.** Chains of rigid bones with side springs. The skin between chains follows its weights, and it can still cut through a body where no chain passes.
- **Colliders are the body.** Penetration is measured against spheres and capsules you place, not against the character's triangles.
- **Two colliders can trap a bone.** Contact is solved one collider at a time, up to eight rounds. What remains is reported, not hidden. Limits give way to collisions.
- **Contact during a hard impact is sampled at the substep.** Friction is a simple velocity loss.
- **No twist.** Bones swing by the shortest arc from their rest direction. A chain does not spin about its own length.
- **No runtime.** A clip repeats the same motion whatever the player does.
- **Uniform scale only** on chain bones and their parents.

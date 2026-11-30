# retarget

Puts body motion on a target rig and measures the result. It takes motion as BVH or as joint positions, a skinned GLB or a rig JSON, and an explicit bone map. It bakes one clip onto the rig as a glTF animation and as BVH. A gate with its own readers and its own forward kinematics then checks the baked files, and a performance manifest records what was done.

**Stands in for:** the retarget and bake step between [MoMask](../../docs/repositories/momask.md), [4D-Humans](../../docs/repositories/4d-humans.md), [FreeMoCap](../../docs/repositories/freemocap.md) or [Rokoko Studio Live](../../docs/repositories/rokoko-studio-live.md) and a rig from [UniRig](../../docs/repositories/unirig.md) or by hand. The rules come from the [retargeting guide](../../docs/character-performance/retargeting.md).

**Compared with those tools:** it makes no motion. There is no text-to-motion, no pose estimation and no live capture. There is no SMPL or SMPL-X decoder, so 4D-Humans tracklets must first become joint positions. There is no automatic bone mapping, no finger or face animation, and no control rig or layered editing as in Blender. What it adds is measured evidence: the retarget step in those workflows has no gate.

![One walk on a stylized rig: source, locked bake, unlocked bake, the legs in world space, and every foot contact drawn to scale](out/sheet_bean_walk.png)

## Use

```sh
python fixtures.py work                                     # synthetic motion, two rigs, ready specs
python retarget.py inspect work/walk.bvh                    # joints, rest pose, extents, frame rate
python retarget.py bake work/walk_bean.spec.json --out baked            # add --no-lock to see the raw transfer
python retarget.py check work/walk_bean.spec.json --glb baked/bean_walk.glb --bvh baked/bean_walk.bvh   # gate any bake
python retarget.py sheet work/walk_bean.spec.json --glb baked/bean_walk.glb --out sheet.png [--compare other.glb]
python retarget.py viewer page.html "Walk on bean :: locked" work/walk_bean.spec.json baked/bean_walk.glb [TITLE SPEC GLB ...]
```

`bake` writes `<rig>_<clip>.glb` (the target file with one clip added, its original bytes untouched), `.bvh`, `.bone-map.json`, `.performance-manifest.json` and `.report.json`. The example set is in `out/bean_walk.*`.

**Exit codes:** 0 PASS, 1 FAIL, 2 NEEDS_REVIEW (a required check is UNKNOWN), 3 bad input. `visual_review` is always `pending`. Open [out/viewer.html](out/viewer.html) and look: it plays every take next to its source, with lock on and off, at any speed.

### The spec

See [spec.example.json](spec.example.json). Nothing here is guessed.

| Field | Meaning |
| --- | --- |
| `source` | `file`, `units` (m, cm, mm, in, ft or meters per unit), `up`, `forward`, `handedness`, `fps`, and `rest`: `"offsets"` or `{"frame": N}` |
| `target` | `file`, `units`, `up`, `forward`, optional `ground` (default: lowest skinned vertex at rest) |
| `map[]` | `role`, `source`, `target`, optional `align`, `rest_offset`, `tilt_gain`. A toe may have `target: null`: it then only gives contact evidence |
| `clip` | `name`, `loop`, `range` in seconds, `version` |
| `output.fps`, `root.scale` | Rate of the bake. `"leg_length"` (default), `"none"` or a number |
| `contacts` | `lock`, detector thresholds in leg lengths, `flatten_toes`, `toe_point` |
| `sheet.window` | Seconds to show on the contact sheet, for motion too fast for a whole-clip sheet |
| `motion_source`, `consent`, `rights`, `performance`, `joint_limits`, `limits` | For the manifest and the gate. `motion_source.kind` is required. Consent that is not stated makes the result NEEDS_REVIEW |

`joint-track/1` JSON has `fps`, `joints`, `parents`, `rest` (positions) and `frames` (frames x joints x 3). That is the shape MoMask documents for its joint output. `rig/1` JSON lists joints with a parent, a translation and an optional rotation.

## How it works

1. **Frames.** Both sides are converted to meters, +Y up, facing +Z, left is +X, by a change of basis that also handles left-handed files. Results are converted back to the target's own frame.
2. **Rest poses.** Limbs get the shortest rotation that takes the target's rest bone to the source's (`direction`). Feet match only their heading (`yaw`), so a flat sole stays flat. The torso keeps its own rest (`none`), and hands and toes follow their parent (`inherit`). A `rest_offset` overrides any of them. Each global rotation away from the source's rest is then applied to the aligned target rest.
3. **Root.** The hip center follows the source's, scaled by the ratio of leg lengths. Its height is measured from the planted ankle, so a thicker sole or shorter shin does not sink or float the feet.
4. **Contact locking (optional).** A foot is in contact when it is near its own planted height and slow, with hysteresis. The active contact point is pinned for the whole stance: the toe if it is down, else the ankle. A foot with no toe joint pivots about the front of its sole. The correction eases through the swing with matched slopes. The pelvis is lowered, smoothly, where a pinned foot would be out of reach, and an analytic two-bone IK moves thigh and shin. A loop is extended by a cycle on each side first, so its seam stays closed.
5. **Resampling** by slerp, quaternion sign continuity, and unwrapped Euler angles in the BVH.

Bones only rotate. No channel scales a bone, and only the root translates.

## The gate

Everything is measured from the written files through [rt/independent.py](rt/independent.py). That is a second BVH and GLB reader, 4x4 matrix kinematics, scipy rotations and its own skinning. It imports nothing from the solver.

| Check | Fails when |
| --- | --- |
| `rights` | Consent denied or withdrawn (UNKNOWN when not stated or incomplete) |
| `source_frame_rate`, `source_stature`, `source_upright`, `facing` | File and spec rates differ or the rate is implausible; a person is not 0.9 to 2.4 m of joints; the head is not above the feet; right-to-left hips do not point left |
| `map_hierarchy`, `laterality`, `rest_alignment`, `rest_is_bind_pose` | Ancestor order differs; an L or R bone is on the wrong side of either rig; a rest correction exceeds 100 degrees; the rig was saved in a pose |
| `keys_valid`, `quaternion_continuity`, `joint_flips`, `jitter`, `joint_limits` | Non-finite or non-unit keys; a sign flip; a bone turns faster than 1800 deg/s or well beyond its source; frame-to-frame noise; bend outside the stated range |
| `timing` | Keys not uniform, wrong length, or the clip matches the source better reversed, shifted or at another speed |
| `pose_error` | Any bone more than 0.5 degrees from the source (legs moved by locking: 25) |
| `root_scale`, `root_drift`, `bone_lengths`, `loop_seam`, `bvh_matches_glb` | Path ratio off the leg ratio by 2 percent; 2 percent of a leg off the scaled path; any stretch; seam over 1 degree; files disagree by 0.1 mm |
| `foot_slide`, `contact_timing`, `ground_penetration`, `contact_float` | A contact moves over 1 percent of leg length; contact overlap by geometric side below 0.75; deeper than 1.5 percent; planted foot over 2.5 percent up |

## Test

```sh
python test.py
```

The test builds its own source motion in closed form (a walk with exact contacts, a wave, a 360 degree turn on the spot) and two unlike rigs: `hero` (other proportions, A-pose, bone-local axes inside a Z-up centimeter armature) and `bean` (big head, short legs, one spine bone, no neck, clavicles or toes). Result on 2026-11-30: **pass, 72 of 72 checks**. The last run took 312 s on a machine busy with other jobs. Windows 11, Python 3.14, numpy 2.5.1, scipy 1.17.1, Blender 5.2.2 LTS, Chrome 158. It needs Blender and Chrome (`BLENDER`, `CHROME`) and jsDelivr for Three.js, and it checks manifests against [the V8 contract](../../registry/contracts/performance-manifest.schema.json).

### Foot slide, with and without contact locking

Largest and mean excursion per contact, over the generator's exact contact times (not the detector's).

| Clip | Leg | Contacts | No lock: max (share of leg), mean | Locked: max, mean | Deepest below floor: no lock, locked | Most a leg bone turned |
| --- | --- | --- | --- | --- | --- | --- |
| hero walk | 941 mm | 13 | 5.14 mm (0.55%), 4.81 | 0.00, 0.00 | 8.80, 0.04 mm | 1.8 deg |
| hero wave | 941 mm | 4 | 3.31 mm (0.35%), 3.29 | 0.00, 0.00 | 0.31, 0.00 mm | 0.2 deg |
| hero turn | 941 mm | 24 | 7.51 mm (0.80%), 6.50 | 0.00, 0.00 | 1.07, 0.00 mm | 2.5 deg |
| bean walk | 241 mm | 13 | 9.87 mm (4.10%), 9.08 | 0.78, 0.36 | 1.24, 0.00 mm | 7.7 deg |
| bean wave | 241 mm | 4 | 7.96 mm (3.30%), 7.96 | 0.00, 0.00 | 1.99, 0.00 mm | 4.1 deg |
| bean turn | 241 mm | 24 | 43.92 mm (18.22%), 33.98 | 0.00, 0.00 | 0.02, 0.00 mm | 12.3 deg |

The hero is close to the source, so its unlocked clips slide under the 1 percent limit and pass. The bean's hips are three times wider for its leg length, so a turning pelvis sweeps its feet, and all three unlocked clips fail. Arms, torso, head and feet never change by more than 0.01 degrees.

### Answers known in closed form

| Case | Largest error |
| --- | --- |
| Source-proportion rig at 1.0, 1.5 and 0.4 scale, T-pose and A-pose, arbitrary bone axes: joints against scale x source | 0.0002 mm GLB, 0.001 mm BVH |
| The same motion in 4 unit, axis, handedness and Euler conventions, baked on the hero | 0.0003 mm between bakes |
| The same motion stored on a T-pose, an A-pose or a reference frame | 0.00003 mm between bakes |
| Hero's A-pose arms against the swing and bend formulas | under 0.0001 deg |
| Resampling 30 to 24 and 60 fps against the exact motion | 2.5 to 5.8 mm (nearest frame: 20 to 70 mm) |
| Blender 5.2.2 imports of the GLB and BVH; Three.js r187 joints and skinned vertices | 0.012 mm; 0.0000 mm |

### Planted failures

All 35 are caught. The 18 clean bakes (two rigs, three motions, 30 to 30 fps, 30 to 24, and a 60 fps Z-up file to 30) are never flagged: no FAIL and no UNKNOWN.

| Planted | Caught by |
| --- | --- |
| Left and right swapped (whole map; arms only; sides named backwards) | `laterality`, with `contact_timing`, `rest_alignment` or `facing` |
| Wrong up axis, facing backwards, wrong handedness | `source_upright`, `facing`, `laterality` |
| Centimeters read as meters | `source_stature` |
| Missing root scale | `root_scale`, `root_drift`, `foot_slide` (84 mm on the hero, 412 mm on the bean) |
| One key's quaternion negated; one joint turned 180 degrees | `quaternion_continuity`; `joint_flips` and `pose_error` |
| Frame Time inverted; 60 fps declared on a 30 fps file; clip time-mirrored; keys written at 24 fps | `source_frame_rate`; `timing` |
| Stretched bone, sunk or floating root, sideways drift, seam pop, BVH edited, 1.5 degree arm error, head jitter, backward knee, non-unit key, rig saved in a pose, thigh and shin swapped, consent withdrawn | The matching check |

## Findings

- **Scaling the root by leg length hides a unit error.** Centimeters read as meters gave a correct-looking bake that passed every output check. Only the stature check caught it.
- **Joint positions carry no toe rotation.** Toes that follow the foot went 41 mm into the floor at heel-off on the hero. The gate failed the bake, and `flatten_toes` (default for joint tracks) brings it to 0.06 mm. Twist is also lost: up to 26 degrees on an upper arm, 9 on a thigh, 3 on a foot. Bone directions and the torso are exact.
- **Big feet need their tilt scaled.** The bean's foot is 0.64 of its leg and the source's is 0.17, so a full heel lift drove the sole 46 mm into the floor. `tilt_gain: 0.3` on the feet brings it to 1.2 mm.
- **A matched leg length is not enough.** The unlocked hero still goes 8.8 mm into the floor, with the right root scale and zero pose error. Its thigh-to-shin ratio, hip width and leg splay differ from the source's.
- **A central-difference speed finds each contact one frame late.** The detector uses the slower of the two steps around a frame. The test also caught our own source walk putting a toe 6 mm under the floor.
- **An impossible root scale can be hidden by the lock.** With root scale 1.5 the pelvis drops 309 mm so the feet still reach, and slide stays at 0. `root_scale` fails it, which is why both are required.
- **Blender 5.2.2's BVH import starts at frame 1** even with `frame_start=0`. Its glTF import starts at 0.

## Limits

- **Tested on synthetic motion only.** No MoMask, 4D-Humans, FreeMoCap or Rokoko output was run. Real takes bring noise, varying bone lengths and foot skate in the source itself. The gate reports the source's own slide, and locking was not tuned on such data.
- **No clipping check.** Arms can pass through a wide body or a big head. Look at the sheet and the viewer.
- **Contacts are feet only,** on flat level ground. No hands, props, stairs or foot-to-foot contact.
- **The swing foot is not kept above the ground.** Penetration there is measured, not repaired. Locking can change knee angles by more than a subtle performance allows, so read `pose_error`.
- **Fast pivots on a planted foot** are pinned at one point. The foot may still turn about it.
- **Uniform scale only.** Non-uniform or sheared nodes, sparse accessors and external buffers are refused. Root motion stays on the hips; there is no separate game-engine root bone.
- **Consent and licenses are recorded, never verified.** Put no private footage or records in a public repository.
- A sheet is evidence for a person. The figures are mannequins, chosen so left and right read at a glance.

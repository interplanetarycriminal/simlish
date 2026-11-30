# meshgate

A numeric gate for triangle meshes and Blender builds. It runs eleven gates on a mesh file or on a Blender scene's evaluated geometry and writes a JSON evidence report. Each gate reports PASS, FAIL, UNKNOWN or N/A, with its method, threshold and evidence. Visual acceptance stays a separate human gate.

**Stands in for:** the V12 package's starter `verification/mesh_gate.py` and `blender_probe.py`. It also covers the analysis questions of Blender's 3D Print Toolbox (intersections, thickness), with no repair. The starter leaves self-intersection, thickness, clearance, round trip, rig and runtime as UNKNOWN, refuses assemblies and misreads split-vertex files. meshgate measures all of those. `crosscheck.py` shows the difference on fixtures.

## The gates

| # | Gate | What it measures |
| --- | --- | --- |
| 1 | `runtime` | The Blender executable, full version, build hash, embedded Python, render engines (read from the RNA at runtime), enabled add-ons and whether `gpu` works in background mode. Fails on a version mismatch. |
| 2 | `numeric_hygiene` | Finite coordinates, integer indices in range, a nonempty mesh. If this fails, every later gate is UNKNOWN. |
| 3 | `dimensions` | World AABB and minimum-volume oriented extents, per part and for the assembly, against the spec in a named frame (`world_aabb` or `oriented`), with absolute and relative tolerance and residuals. |
| 4 | `edge_incidence` | Boundary and over-connected edges after welding vertices at the weld tolerance. Both raw and welded counts are reported. Closed profile: none of either. Open and character: no over-connected edges. |
| 5 | `winding` | Directed edge pairing on manifold edges. For closed solids it also needs positive signed volume, and each shell must face outward. A shell's volume sign must match its nesting depth, so a cavity counts as correct. |
| 6 | `degeneracy` | Faces below a scale-aware area threshold (`face_area_relative` x bbox diagonal squared, overridable), faces collapsed by the weld, duplicate faces and loose vertices. |
| 7 | `connectivity` | Face-connected shells against `expected_components`, plus a census of part names. |
| 8 | `self_intersection` | Broad phase: triangle bounding spheres in a scipy cKDTree, with large triangles split off, then an AABB filter. Narrow phase: an exact interval test after Moller with a 2D coplanar test. Pairs that share an edge or vertex are tested beyond the shared feature, so a folded neighbor is still caught. Crossings and contacts are counted apart, with sample face pairs and locations. |
| 9 | `thickness_clearance` | Wall thickness: rays from area-weighted surface samples, cast inward along the negative normal to the next hit (min, 1st percentile, median, five worst locations). Clearance: an exact intersection test between every pair of parts, then the exact minimum distance (point-triangle and edge-edge). Ray parity checks for nesting. `allowed_contacts` and `allowed_intersections` exempt named pairs. |
| 10 | `solid` | Watertight after weld, consistent winding, positive volume, optional expected volume, Euler characteristic and genus. |
| 11 | `delivery` | Units and axes (glTF is metres and +Y up). A GLB round trip: export to a temp folder, reload, compare counts, bounds and vertices. For the `character` profile: JOINTS_0/WEIGHTS_0 present, weight sums within tolerance, no zero-influence vertex, joint indices in range, joint count. Target-engine playback is UNKNOWN unless evidence is supplied. It counts only when the spec names a `target_engine` or requires playback. |

**Overall status.** FAIL if a required gate fails. NEEDS_REVIEW if a required gate is UNKNOWN. PASS only when every required gate is PASS or N/A. Missing evidence never becomes a pass. With no expected bounds, `dimensions` is UNKNOWN. With no `expected_components`, `connectivity` is UNKNOWN. Surfaces that touch inside one part make `self_intersection` UNKNOWN until a human decides. Every report says `"visual_review": "pending"`.

**Exit codes:** 0 PASS, 1 FAIL, 2 NEEDS_REVIEW, 3 input or usage error. A `nonmesh` profile, a point cloud or an STL without `metres_per_unit` exits 3 and points to representation-specific checks.

## Use

```sh
python meshgate.py check part.glb --spec spec.json --out report.json [--runtime runtime.json] [--contact-sheet sheet.png]
python meshgate.py probe --expect-version 5.2.2 --out runtime.json [--gpu-probe]
python meshgate.py blender-check build.py --spec spec.json --out report.json [--work dir]   # or scene.blend
python meshgate.py contact-sheet part.glb --out sheet.png [--spec spec.json] [--res 360] [--samples 16]
```

- **`check`** reads GLB/glTF (each mesh node becomes a part, with its transform applied), PLY, OBJ and STL. It loads with trimesh `process=False`. It never repairs the input or writes beside it, and the round-trip GLB goes to a temp folder.
- **`blender-check`** runs Blender with `--background --factory-startup --disable-autoexec --python-exit-code 1`. It runs the build script or opens the `.blend`, then reads each named object from the dependency graph (`evaluated_get`, `to_mesh`, `to_mesh_clear` in `finally`) in world space. It exports a GLB with explicit settings, recorded in the report. Then it checks both stages (`evaluated`, `exported`) in one frame and compares them in the round-trip gate.
- **`contact-sheet`** renders front, rear, left, right, top and three-quarter views. It uses Cycles on the CPU (`compute_device_type` NONE, 16 samples, no denoise), one orthographic scale for every view, a grey world and one key light fixed to the camera. A JSON sidecar records the settings. The sheet is evidence for a human review, never a pass.
- **`crosscheck.py [--starter DIR]`** (default: the V12 copy in `augur/data/v12/verification`) runs the unmodified starter and meshgate on the same fixtures and writes `out/crosscheck.json`.

The spec extends the V12 `templates/geometry-spec.json`. The template's own key names still work, and `target_import_and_playback` in its `required_checks` makes playback part of the contract. See [spec.example.json](spec.example.json). Top-level `bounds_m` is the whole file (the assembly). Parts carry their own under `parts.<name>`. The report schema is [meshgate.schema.json](meshgate.schema.json) (draft 2020-12). It covers the check, blender-check, runtime and contact-sheet reports.

## Test

```sh
python test.py
python crosscheck.py
```

The test builds its fixtures in `out/fixtures/`, runs every subcommand and validates each of the 30 reports it writes against the schema. Result on 2026-11-29: **pass, 78 of 78 checks in 81 s**. Windows 11, Python 3.14, numpy 2.5.1, scipy 1.17.1, trimesh 4.12.2, Blender 5.2.2 LTS (build d13f752e3b9c).

| Fixture | Verdict | Measured |
| --- | --- | --- |
| 20 mm cube (GLB) | PASS | 0 crossings, wall 20.0 mm, round-trip residual 0 m |
| Same cube as STL in mm, split vertices | PASS | 36 raw vertices weld to 8; 36 raw boundary edges, 0 after weld |
| Open box, open profile / closed profile | PASS / FAIL | 4 boundary edges |
| Cube with one face reversed | FAIL (winding, solid) | 3 inconsistent edges |
| Two overlapping boxes in one mesh | FAIL (self_intersection) | 12 crossing pairs |
| Top face pushed through the bottom wall | FAIL (self_intersection) | 32 crossing pairs |
| Two cubes touching face to face, one mesh | NEEDS_REVIEW | 0 crossings, 20 contact pairs |
| Sphere (1,280 faces), torus (2,304 faces) | PASS, NEEDS_REVIEW (no bounds in spec) | 0 crossings, 0 contacts |
| Hollow box, 0.4 mm wall vs 1 mm minimum | FAIL (thickness) | min, 1st percentile and median 0.400 mm over 1,500 rays |
| Two parts, 0.2 mm gap vs 0.5 mm clearance | FAIL (clearance) | 0.200 mm |
| Two parts touching, contact allowed / not allowed | PASS / FAIL | 0 mm, 20 contact pairs, 0 crossings |
| 30 x 20 x 10 mm block rotated 30 degrees, oriented / world AABB frame | PASS / FAIL | oriented 10 x 20 x 30 mm; AABB 30.98 x 20 x 23.66 mm |
| Skinned column from Blender, valid / corrupted weights | PASS / FAIL | 2 joints, max sum deviation 3e-8 / 4 bad sums, 1 zero-influence vertex |
| Cube with a target engine, no evidence / evidence file | NEEDS_REVIEW / PASS | playback UNKNOWN without evidence |
| NaN vertex, out-of-range index, empty mesh | FAIL (numeric_hygiene) | |

- **probe** matched 5.2.2 (exit 0) and failed on a wrong version (exit 1). It found the engines BLENDER_EEVEE, BLENDER_WORKBENCH and CYCLES at runtime; the static enum lists only BLENDER_EEVEE. It recorded Python 3.13.13 and 8 add-ons, and `gpu` usable in background: `gpu.init()` and a 4 x 4 OpenGL offscreen. That step is opt-in (`--gpu-probe`) so a leased GPU is left alone; by default the probe records `gpu` as skipped.
- **blender-check** on a build script that bevels a 20 mm cube: 8 base vertices became 96 evaluated (188 triangles). Both stages pass. Evaluated against exported: bounds residual 0 m, triangles and welded vertices equal, area and volume equal (7,773.6 mm³).
- **contact-sheet** of the cube took about 3 s in Blender (Cycles on the CPU) for a 1096 x 818 PNG with six non-blank tiles.

**Crosscheck** against the starter, 15 fixtures:

| | Starter | meshgate |
| --- | --- | --- |
| Defects caught (6 fixtures) | 1 (the reversed face) | 6 |
| Clean fixtures failed (9) | 3: split-vertex STL, a Blender skinned GLB (exporter splits vertices), the rotated block (world AABB only) | 0 |
| Assemblies refused | 2 | 0 |
| Overall PASS possible | No (exit 2 at best) | Yes, 7 fixtures |

The starter reports self-intersection, thin wall and bad weights as UNKNOWN. It refuses the two-part assemblies.

## What it does not prove

- **Manufacturability.** Wall thickness and clearance are geometric measurements against your thresholds. They are not a printer, material or process profile.
- **Thickness is sampled.** Rays come from about 1,500 random surface points, cast along the normal (fewer above 27,000 faces, to bound the cost). A thin spot between samples can be missed. A ray cast near an edge reads the wall edge-on.
- **Self-intersection is tested at one pose**, the file's or the evaluated one. Deformation at other poses is not tested.
- **Artistic quality and visual correctness.** A human judges those from the contact sheet.
- **Target-engine playback.** meshgate never runs the engine. Without supplied evidence it stays UNKNOWN, and supplied evidence is recorded as claimed, not verified.
- **Materials, UVs, textures and animation clips** are not checked. The skin census checks weights and joints, not deformation quality.
- **Welding is a union of pairs closer than the tolerance.** On very dense meshes it can chain. The default tolerance is 1e-6 x the bbox diagonal.
- **Cost.** The checks are pure numpy. An 82,000-face sphere takes 15 s, 1.3 s of it the intersection test.

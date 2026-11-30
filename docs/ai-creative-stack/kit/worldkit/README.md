# worldkit

Builds a small world from one manifest, measures the built file with a reader that shares no code with the writer, and walks it. Rooms are real walls with thickness and cut openings, ground is a metric heightfield, and every placed thing has a source, a license and something to stand on.

**Stands in for:** the semantic-building core of [Pascal Editor](https://github.com/pascalorg/editor) and [Arcada](https://github.com/mehanix/arcada) (rooms, walls, openings, furniture as data), a small part of [EZ-Tree](https://github.com/dgreenheck/ez-tree) and the [KayKit](https://github.com/KayKit-Game-Assets) packs (24 plain generators), and the V16 package's starter `world_gate.py`. It does not have their editors, MCP servers, WebGPU views, asset libraries, realistic trees or CAD kernels. It reads splats only to say what they are; it draws none. For captured rooms matched to photographs use [roomkit](../roomkit/README.md); for raw elevation data use [terrainkit](../terrainkit/README.md).

![The cove cottage, Cycles on the CPU](out/cove_cycles.png)

The same GLB in headless Three.js is in [out/cove_three.png](out/cove_three.png), and the walk of it in [out/cove_walk.png](out/cove_walk.png).

## Use

```sh
python worldkit.py validate world.json                 # schema, then meaning
python worldkit.py upgrade package.json --out world.json   # the V16 package's format
python worldkit.py build world.json --out dir          # world.glb, colliders.glb, viewer.html, build.json
python worldkit.py measure world.json --build dir      # measure.json
python worldkit.py walk world.json --build dir [--radius 0.25 --height 1.75 --step 0.2 --slope 35 --cell 0.05]   # walk.json, walk.png
python worldkit.py check world.json --out dir          # all four, one report.json
node render.mjs dir --out shots --cameras hero,plan --frames 0,30
python render_blender.py dir --camera hero --out hero.png
```

Exit codes: 0 pass, 1 fail, 2 needs review (a required fact is unknown), 3 bad input. Every check is PASS, FAIL, UNKNOWN or N/A with numbers. Whether it looks right is a person's job: reports say `"visual_review": "pending"`.

Another runtime's export can be measured and walked too. Put it in a folder as `world.glb` (Y-up, meters) with `extras.worldkit = {"kind", "id"}` on its nodes: `building` (with `rooms`) holding `shell` nodes, `terrain_tile`, `placement`, `door`, `window`.

## The manifest

Schema: [`registry/contracts/world-manifest.schema.json`](../../registry/contracts/world-manifest.schema.json). Small example: [`templates/manifests/world-manifest.json`](../../templates/manifests/world-manifest.json). Full example: [`examples/cove`](examples/cove/make.py). Unknown keys are rejected, so typos do not pass; put your own data under `extras`.

| Field | Meaning |
| --- | --- |
| `schema_version`, `world_id`, `title`, `seed` | `"1.0"`, a stable id, a name, one integer seed for anything generated. |
| `units`, `axes` | Always `"m"` and `"ENU"`: x east, y north, z up, right-handed. |
| `target` | `runtime`, `axes: "Y-up"`, `transform: "(x,y,z)->(east,up,-north)"`. So runtime X = x, Y = z, Z = -y. |
| `origin` | `kind: "fictional"`, or `"geographic"` with `crs`, `lat`, `lon`, `height`, `horizontal_datum`, `vertical_datum`, `local_crs` (`enu_tangent`, or `utm` with `zone`, `hemisphere`, `false_origin`). |
| `palette`, `materials` | Named `#rrggbb` colors, and materials (`color`, `roughness`, `metallic`, `emissive`, `opacity`, `channels` with file, sha256 and color space). The palette keys `door`, `trim`, `glass` and `sky` color door leaves, window frames, panes and the viewer background. |
| `agent` | Who walks: `radius_m`, `height_m`, `max_step_m`, `max_slope_deg`. |
| `levels` | `id`, `elevation`. |
| `rooms` | `id`, `level`, `origin` [x, y], `polygon` (inside wall faces, room frame, counter-clockwise), `wall_thickness` (number or one per edge, grows outward, default 0.12), `height`, `floor_z` (default: level elevation), `floor_thickness` (0.1), `foundation_depth`, `ceiling` (default false), `materials`, `openings`. Sugar: `width` and `depth` instead of `polygon`. Two rooms whose inside faces are one thickness apart share that wall. |
| `openings` | `id`, `kind` door, window or opening; `edge` i (polygon point i to i+1), `offset` from that edge's start to the near jamb, `width`, `height`, `sill` (a window must give it). Doors: `hinge` start or end (by edge direction), `swing` in, out, slide or none, `swing_deg` (90), `open_deg` (as built, default `swing_deg`). Optional `min_clear_width`, `min_clear_height`. Sugar for rectangles: `wall` north, south, east or west, with `offset` from the west or south end. |
| `connections` | `from` room, `to` room or `"outside"`, `via` opening id (or the placement id of a stairs asset); optional `min_width`, `min_height`, `max_step`. List a room-to-room door once, in one room; it is cut through to the other. |
| `voids` | World-space prisms cut out of floors, ceilings and walls (a stairwell). |
| `terrain` | `representation: "heightfield"`, `tiles`, `seams`, `nodata` {policy fail, hole or fill}, `vertical_exaggeration`, `z_reference`, `pads` (declared grading), `materials` {ground, steep, path}, `skirt_m`, `source`. Built z = (sample - z_reference) x vertical_exaggeration, then pads. |
| terrain `tiles` | `id`, `origin` (southwest post), `spacing` [east, north], `size` [columns, rows], then inline `heights` or `samples` {file, sha256, format npy, csv, asc or tif}, with `row_order` south_first or north_first. Neighbors share their edge posts, and every shared edge needs a seam. |
| terrain `seams` | `a`, `b`, `a_edge` (east), `b_edge` (west), `tolerance_m`. |
| `assets` | `representation` mesh, voxel, splat, solid or procedural; `source` {kind, name, license, attribution, redistribution, ...}; `file` and `sha256`, or `procedural` {generator, params, seed}, or `voxel` {spacing_m, palette, cells}; `units` and `up` of the file; `bounds_m`, `pivot`, `collider`, `lod`, `materials`, `role`. |
| `placements` | `asset`, `parent` (`"world"`, a room id, or another placement id), `position` in the parent frame (in a room: meters from the room origin, z from its floor), `rotation_deg` (one number is yaw, counter-clockwise from above), `scale`, `support` floor, wall, terrain, ceiling, surface or none, `snap`, `embed_m`, `clearance_m`, `allowed_contacts`, `collides`. |
| `paths` | `from`, `to` (room id, placement id, or a world point), `width`, `max_slope_deg`, `max_step`, optional `points` (drawn on the terrain and walked as drawn) and `through` (connection ids). |
| `cameras`, `lights`, `budgets`, `rights` | Cameras in world ENU with an optional `orbit`; sun, sky, point, spot and area lights in Three.js intensities; integer ceilings for triangles, draw calls, materials, nodes and bytes; the world's own license, attribution and redistribution. |

Ids: rooms, openings, connections, placements, paths, voids and terrain parts share one namespace. Levels, assets, cameras and lights each have their own.

Generators (asset frame: x east, y north, z up, origin at the center of the base): `bed`, `bench`, `books`, `box`, `bush`, `chair`, `conifer`, `crate`, `cylinder`, `fence`, `gable_roof`, `lamp`, `lantern`, `picture` (back on y = 0), `plant`, `ramp` and `stairs` (start at the origin, climb toward +y), `rock`, `rug`, `shelf`, `sofa`, `sphere`, `table`, `tree`. A generator name worldkit does not know is UNKNOWN, so another runtime may own it.

## What is checked

| Stage | Checks |
| --- | --- |
| validate | Schema. Outlines, thickness, openings, room overlaps, what each door really leads to. Terrain sizes, hashes, row order, nodata, seams (heights, plan position, holes, undeclared ones), degrees in a metric file. Representation rules: a splat or point cloud offered as a mesh or a collider (found in the file too), a mesh, voxel, solid or splat offered as the semantic building, voxels without spacing, solids without units, unknown proxies. Placements, supports, contacts, paths, cameras, colors, color spaces. Rights: no unknown license, no placement without one, attribution for geographic data that is also shown, OSM credit and ODbL, captures with permission, private data never marked for redistribution, no real elevation under an invented origin and no invented ground at a real address. |
| build | One closed solid per building: the plan is cut by every wall face and jamb line, heights into slabs, and the boundary between solid and air becomes the shell. Door leaves hang at their hinge, windows get frames and panes. Terrain with seam-shared normals and a baked ground texture (slope, paths). Repeated assets share one mesh. Same manifest, same bytes. |
| measure | From the GLB alone: scale, axes and handedness; a closed shell; floor area, clear height, wall faces and thickness by rays, wall lengths and areas, each cut opening by sections, the free width and height of each passage with leaf, props and ground in it, the leaf's real angle; every terrain post, pads, nodata, seams and cracks; house on the ground, no ground through the floor; each placement's transform after the axis change; what each prop stands on (floating, sinking, hanging, tipping by its center of mass, off the wall); intersections by exact triangle tests plus containment; exact clearances; asset bounds; budgets. |
| walk | Columns through all collision triangles, head room, exact clearance to everything in the agent's height band. Each connection, each path, the path as drawn, each door swing against real geometry, all rooms reachable. Reports route length, the tightest point (measured again on the triangles) and what it lies between, steps, slope and head room. A width the grid cannot decide is refined once, then UNKNOWN. |

## Test

```sh
python test.py
python crosscheck.py --starter path/to/examples/v16-world-contract
```

Result on 2026-11-30: **pass, 53 of 53 checks** in about 6.5 minutes on a busy machine. Windows 11, Python 3.14, numpy 2.5.1, scipy 1.17.1, trimesh 4.12.2, Node 24, Chrome headless with software WebGL. The test builds its own worlds in `out/`, plants each defect with its own GLB editor and deletes its work folder.

| What | Result |
| --- | --- |
| Manifest defects, each refused for its own reason | 74 of 74; 11 clean variations not flagged |
| Schema checker against the jsonschema package | 31 edited manifests, no disagreement |
| Shells of 12 plans (door, window, ceiling, foundation, L, 27 degrees, per-wall thickness, shared wall, T-junction, split floors, stairwell) | closed, clean under meshgate, volume equal to the closed form within 1e-8 m³ |
| Geometry defects, each failed by the check that owns it: 25 scenes and 23 edits of the built file (mirrored, centimeters, Z-up, jamb 3 cm in, wall 2 cm thicker, face 5 mm in, missing triangle, post 2 cm high, seam crack, leaf turned, ...) | 48 of 48; 9 scenes that boxes would flag pass |
| Walking defects | 23 of 23; 10 close calls pass (0.51 m doorway for a 0.50 m agent, 1.76 m head room for 1.75 m, 0.19 m step of 0.20 m, 18 of 20 degrees) |
| Known numbers | gap between two crates 0.630 m for 0.630 m; riser 0.1667 m for 0.1667 m; free doorway 0.855 m for 0.9 - 0.04 - 0.005; 30.0 mm of air; 50.0 mm of overlap |
| The cove through Three.js, a third reader | 45 placements, all where the manifest says |
| The cove | 89 measure checks and 9 walk checks PASS; 22,176 triangles, 120 draw calls, 528 kB; tightest point on the shore path 0.953 m at the front door |

### Against the package's own gate

`crosscheck.py` runs the unmodified `world_gate.py` and worldkit on lists fixed beforehand.

| | Starter | worldkit |
| --- | --- | --- |
| 30 defects the package format can hold | 24 caught, 4 missed, 2 crashed with KeyError | 30 caught |
| Clean fixture | not flagged | not flagged |
| 28 defects V16 asks for that the format has no field for | cannot see them | 28 caught |

The starter misses overlapping openings, an opening with no wall left at the corner, an unknown representation and a mistyped key. In the first run worldkit caught 27 of 30: `upgrade` crashed on two missing keys and dropped the mistyped one. It now refuses all three.

## What building it taught

- Boxes lie both ways. A chair under a table and two turned crates 4 mm apart overlap as boxes and are fine; a crate corner 3.4 mm into a wall, a shelf half past a wall's end and a tree hanging 188 mm over a slope all sat in a picture that looked right. Measure found them in the example itself.
- A leaf open at 90 degrees takes its own thickness out of the doorway: a 0.95 m opening passes 0.905 m. The free width is the number to require.
- "Outside" must mean the main ground. With any outdoor spot accepted, stairs with 0.33 m risers passed, because their top landing counted as out.
- Clearance on sampled surface points took 83 s; outlines of the triangles cut to the agent's height band give the same numbers in 0.6 s.
- A ray-parity test calls a leg that rests on the floor "inside" the floor. Containment needs a depth.

## Limits

- Walls are vertical, floors flat, one height per room. Roofs, dormers and curved walls are placements, not rooms.
- Support, intersection and walk use the poses in the manifest. Nothing moves except the door sweep. Sliding doors are drawn, but their travel is not swept.
- A support counts as level contact; friction and weight are not modeled. Penetration depth is a lower bound.
- The agent is an upright cylinder on a 5 cm grid. Jumps, ladders, crawling and crowds are not checked. Corridors narrower than the grid's slack come back UNKNOWN.
- Asset LOD, texture channels of materials and light units are recorded and validated, not baked or proven in an engine. Splats are never measured. Terrain LOD lives in terrainkit.
- Passing here is not a building code, accessibility or structural approval, and not a legal review of licenses.
- The Three.js page loads three 0.187.0 from jsDelivr, so `render.mjs` needs the network.

# roomkit

Turns a measured room spec (JSON, metres) into an editable Three.js scene, measures it back from the generated geometry, and checks it against reference images from named, matched cameras.

It stands in for **[3D Model Anything](../../docs/repositories/3d-model-anything.md)** (wesbos/3d-model-anything and its `scan-to-threejs` skill). This is original code written from the idea of an iterative, evidence-checked room reconstruction. No upstream code or assets were copied; only the upstream README, the skill and its format reference were read.

Upstream starts from an iPhone LiDAR capture. We have no LiDAR device, so roomkit starts from a spec that a person or agent writes from tape measurements, a scan or plans. It then makes the matched-camera loop rigorous: it scores each view, draws a heatmap, and names the model elements where the model and the evidence disagree.

## What it does

| Step | What happens |
| --- | --- |
| Validate | Checks the spec and returns errors with a code, a path and a plain fix. It catches a self-intersecting floor, openings past a wall end, above the ceiling or overlapping each other, objects through a wall or the ceiling, and objects floating with nothing under them. It also checks unknown materials, bad cameras and walls too short for their thickness. Warnings cover sharp corners, overlapping objects, door sills and cameras outside the room. |
| Build | Generates geometry in plain JS. Walls run along the floor edges with thickness outward and mitred corners. Each wall has inner and outer faces with real cut-outs for openings, a top cap, and reveals (jambs, head, sill) for each opening. The floor and ceiling come from our own ear-clipping triangulation of the polygon. Objects are prisms. Our own glTF 2.0 writer exports a GLB with named nodes, PBR materials and the named cameras as glTF cameras. It also writes a self-contained `viewer.html`. |
| Measure | Reads the GLB back and recomputes everything from triangles: floor area (sum of triangles), perimeter (edges used once), wall lengths, thickness and height (inner face extents), openings (grid cells of the inner face that no triangle covers, giving offset, width, height and sill), and object footprints (top-face area and centroid, bottom, height). It reports each value against the spec with its difference. |
| Render | Renders each named camera in headless Chrome with software WebGL (SwiftShader) through [fixtures/lib/cdp.mjs](../../fixtures/lib/cdp.mjs). An optional ID pass gives each mesh a flat color. |
| Compare | Scores a model render against a reference image of the same camera. See the table below. Writes a heatmap PNG and a report naming the hottest regions and the model elements under them. |
| Import | Maps a `house-capture/5` session (RoomPlan-style `rooms/room-N.json` or `structure.json`, plus `photos/photos.json`) into a spec. See the limits below. |

### The comparison

| Measure | How |
| --- | --- |
| Edges | Grey image, 3x3 blur, Sobel, threshold at the larger of 30 or 0.2 x the 99.5th percentile of gradient magnitude, then non-maximum suppression to thin lines. |
| Chamfer (px) | Exact Euclidean distance transform (Felzenszwalb and Huttenlocher) of each edge map. Mean distance from each image's edge pixels to the other's nearest edge, truncated at `tau` (20 px), averaged both ways. 0 means every edge lines up. |
| Edge precision, recall and F1 | Share of model edges within 2 px of a reference edge, and the reverse. |
| SSIM | Structural similarity with a 7x7 box window on gray values. |
| Agreement | (edge F1 + mean SSIM) / 2. 1 means identical. |
| Region heat | Image split into 40 px cells. Cell score = 0.5 x min(1, summed edge mismatch / cell width) + 0.5 x min(1, 2 x mean (1 - SSIM) / 2). Edge mismatch per edge pixel = min(distance to the other image's nearest edge, tau) / tau. Cells at or above half the hottest score (and at least 0.05) join into regions, ranked by total heat. |
| Elements | With the ID pass, each region lists the model elements under it (`wall 1`, `opening win-north`, `object table`, `outside` for the view through a window). Every element also gets a mean discrepancy score, so the report can say which element is most wrong. |

The heatmap PNG is twice the camera width. The left half shows edges: reference only in cyan, model only in magenta, both in white. The right half shows cell heat (colors scaled to the hottest cell) with the top three regions outlined.

## The spec

```json
{
  "format": "roomkit/1",
  "name": "my-room",
  "floor": [[0, 0], [6, 0], [6, 3], [3.5, 3], [3.5, 5], [0, 5]],
  "ceilingHeight": 2.6,
  "wallThickness": 0.12,
  "openings": [
    { "id": "door", "type": "door", "wall": 5, "offset": 2.6, "width": 0.9, "height": 2.1 },
    { "id": "win-south", "type": "window", "wall": 0, "offset": 1.5, "width": 1.6, "height": 1.2, "sill": 0.9 }
  ],
  "objects": [
    { "id": "table", "kind": "box", "size": [1.6, 0.75, 0.9], "position": [3.4, 0, 1.4], "rotation": 15, "material": "oak" },
    { "id": "lamp", "kind": "cylinder", "radius": 0.18, "height": 1.5, "position": [5.5, 0, 2.5], "segments": 32 },
    { "id": "sofa", "kind": "extrude", "footprint": [[0, 0], [1.8, 0], [1.8, 0.8], [0, 0.8]], "height": 0.8, "position": [1, 0, 3.2] }
  ],
  "materials": { "oak": { "color": "#b5875a", "roughness": 0.6 } },
  "surfaces": { "floor": "floor", "walls": "wall", "ceiling": "ceiling" },
  "cameras": { "east": { "position": [0.6, 1.5, 1.6], "target": [6, 1.2, 1.4], "fov": 60, "size": [480, 320] } }
}
```

| Field | Meaning |
| --- | --- |
| Units and axes | Metres. +Y is up and the floor is at y = 0. Plan points are `[x, z]` in world X and Z, the glTF and Three.js convention. |
| `floor` | Any simple polygon, in either winding; roomkit normalizes the orientation. It is the inside face of the walls. |
| `ceilingHeight` | One flat ceiling height. |
| `wallThickness` | One number, or one per wall. Thickness goes outward from the floor outline. Default 0.12. |
| Walls | Wall `i` runs from floor point `i` to point `i + 1` as written in the spec, even if the outline is clockwise. |
| `openings[]` | `type` is `door`, `window` or `opening`. `wall` is the wall index. `offset` is measured along the wall from its start point to the opening's near edge. Also `width`, `height` and `sill` (the height of the bottom edge). Doors default to sill 0; windows must give a sill. An opening must fit where both wall faces exist: inside the inner length and inside the outer face at reflex corners. |
| `objects[]` | `box` (`size` = width along local x, height, depth along local z), `cylinder` (`radius`, `height`, `segments`) or `extrude` (`footprint` relative to `position`, `height`). `position` is `[x, bottom y, z]`, the footprint center for box and cylinder. `rotation` is degrees about +Y, counter-clockwise seen from above (Three's `rotation.y`). An object must stand on the floor or on another object's top, or set `mount` to `"wall"` (within 2 cm of a wall) or `"ceiling"` (top at the ceiling). |
| `materials` | `color` as `#rrggbb` (sRGB; written to glTF as linear) and `roughness` from 0 to 1. Built-in names: `wall`, `floor`, `ceiling`, `object`. |
| `surfaces` | Which material the floor, walls and ceiling use. |
| `cameras` | Named poses: `position`, `target`, vertical `fov` in degrees, and `size` `[width, height]` in pixels. The camera keeps world up, so there is no roll. |

## Usage

```sh
node kit/roomkit/roomkit.mjs validate room.json
node kit/roomkit/roomkit.mjs build room.json --out out/room            # room.glb, viewer.html, measure.json, measure.md
node kit/roomkit/roomkit.mjs measure out/room/room.glb --spec room.json
node kit/roomkit/roomkit.mjs render room.json --out out/room [--cameras east,north] [--ids]
node kit/roomkit/roomkit.mjs compare room.json --refs photos/ --out out/cmp [--cell 40] [--tau 20]
node kit/roomkit/roomkit.mjs import path/to/session --out room.json
```

`compare` expects `photos/<camera>.png` for each named camera, at the camera's size; other sizes are resized bilinearly and flagged. The agent loop is: run `compare`, read `compare.md`, fix the element named in the hottest region, rebuild, and repeat until agreement stops improving. Then confirm with `measure`.

The viewer (`viewer.html`, Three.js 0.187 from the CDN import map, with the GLB embedded) has four modes:

- **Dollhouse** (default): orbit view with the ceiling and the walls facing the camera hidden.
- **Plan** (`?mode=plan`): overhead orthographic view with wall-length and opening labels taken from the measured geometry, window spans and door swings.
- **Walk** (`?mode=walk`): WASD or the arrow keys move at 1.6 m eye height, drag to look, and the walls stop you.
- **Named camera** (`?camera=<name>`): renders exactly that pose at its size and hides the interface. Add `&ids=1` for the ID pass.

It is also a module: `validateSpec`, `buildRoom`, `writeGLB`, `readGLB`, `measureGLB`, `triangulate`, `compareImages`, `decodePNG`, `encodePNG`, `renderViews`, `compareToDir`, `importHouseCapture`.

## Outputs

- `room.glb`: nodes `floor`, `ceiling`, and `wall_i` groups holding `wall_i_inner`, `wall_i_outer`, `wall_i_cap` and `opening_<id>` reveals. Also `object_<id>` and `camera_<name>`. Node `extras.roomkit` carries the kind, the wall normal and the center for the viewer.
- `viewer.html`: self-contained apart from the Three.js CDN.
- `measure.json` and `measure.md`: every measured value with the spec value, the difference and a pass flag (tolerance 1 mm, or 0.001 m² for areas).
- `renders/<camera>.png`, and with the ID pass `<camera>.ids.png` and `<camera>.ids.json`.
- `compare.json` and `compare.md`: scores, cells, regions with elements, and elements ranked by discrepancy, for each camera. Heatmaps are in `heatmaps/<camera>.png`.

## What it does not do, compared with 3D Model Anything

- No capture. There is no LiDAR app, no photos, depth or mesh. The evidence is the spec plus whatever reference images you supply.
- No automatic fitting. roomkit tells you where the model disagrees; it does not move walls itself. Upstream's loop also leaves fixes to the agent, but it has richer evidence (depth, mesh, many photos).
- Geometry is limited to one flat ceiling, straight walls, rectangular openings, and box, cylinder or extruded-prism objects. There are no sloped or stepped ceilings, arches, curved walls, multiple rooms, stories, textures, trims or detailed furniture. Upstream models those by hand from photos.
- Comparison assumes the reference image is taken from the camera pose in the spec, with the same size and no lens distortion. It does not estimate the pose of a photo, and camera roll is not modeled. Lighting in the render is a fixed, flat studio setup. Against real photos, SSIM will be lower overall, so read the regions and element ranks rather than the absolute scores.
- The importer was written from the upstream format description only. **It was tested on a synthetic file we built from that description; no real capture was tested.** The `photos.json` key names are not listed upstream, so the importer tries `transform`, `pose` or `cameraTransform`, plus `intrinsics` and `width` and `height`. It treats RoomPlan walls as zero-thickness inner planes, uses the median wall height as the ceiling, keeps objects as bounding boxes, and drops camera roll. It does not read the mesh, depth frames, `house-project` exports or alignment matrices across sessions.

## Test

```sh
node kit/roomkit/test.mjs
```

The test builds a ground-truth L-shaped room: 25 m² floor, 22 m perimeter, walls 6, 3, 2.5, 2, 3.5 and 5 m, a 2.6 m ceiling, one door, two windows, a table, a shelf, a lamp (cylinder) and an L-shaped sofa (extrusion). It has three named cameras at 480x320. The test checks:

- validation, with six planted errors;
- the GLB, with a GLB parser written separately inside the test (header, chunks, accessor counts, min and max, normals, bounds within the room);
- that Three's GLTFLoader loads the GLB in Chrome, and the dollhouse, plan and walk views;
- measurements from the geometry, plus a clockwise copy of the floor;
- rendering the three reference images.

It then compares three models against those references:

- the identical model;
- a **1 mm control**: wall 1 moved 1 mm and the north window shifted 1 mm, to measure the noise floor;
- a **perturbed** copy: wall 1 moved 20 cm outward and the north window shifted 30 cm.

The ground truth of where the perturbation is comes from the ID passes: the pixels whose element differs between the ground-truth model and the perturbed model. Finally the test imports a synthetic `house-capture/5` session (the same room, rotated 25 degrees, floor 1.35 m below the session origin, two walls with flipped directions, one photo pose).

Result on 2026-11-28 (Chrome 158 headless with SwiftShader, Node 24, Windows 11): **pass, 49/49 checks**, 17 s, `out/` 1.1 MB.

- Validation caught all six planted errors with the right code and nothing else: self-intersecting floor, opening past the wall end, object through a wall (0.689 m past wall 1), overlapping openings, floating object, and window above the ceiling.
- GLB: 37,564 bytes, 27 meshes, 266 triangles, 81 accessors, all consistent. GLTFLoader loaded the same 27 meshes, 266 triangles and 3 cameras. The plan view showed 9 labels.
- Measured from the geometry: floor 25 m² (the test's own triangle sum: 25.000000), perimeter 22 m, every wall length, opening offset, width, height and sill, and every object footprint and center. 48 of 48 values were within 1 mm. The largest difference was under 0.5 µm (float32 rounding). The clockwise copy gave the same area and opening positions, with inward wall normals.
- Identical model: chamfer 0 px, edge F1 1, SSIM 1 at all three cameras.
- Scores for the 1 mm control and the perturbed copy:

| Camera | 1 mm control: agreement / chamfer | Perturbed: agreement / chamfer / edge F1 / SSIM | Hottest region: share of perturbed pixels (image-wide share) | Worst element |
| --- | --- | --- | --- | --- |
| east | 1.000 / 0.009 px | 0.966 / 0.353 px / 0.941 / 0.990 | 7.9 % (0.7 %), 10.8x | wall 1 |
| north | 1.000 / 0 px | 0.960 / 0.497 px / 0.927 / 0.994 | 17.5 % (0.5 %), 36.5x | opening win-north |
| overview | 1.000 / 0 px | 0.981 / 0.217 px / 0.968 / 0.995 | 17.2 % (0.4 %), 47.6x | opening win-north |

- "Clearly worse" means every score moved at least 5 times as far as the 1 mm control moved it, and by at least 0.01 agreement, 0.02 edge F1, 0.002 SSIM and 0.1 px chamfer. Mean agreement fell from 1.000 to 0.969. At each camera, the hottest region and its peak cell sat on perturbed pixels. The region's element list named the moved wall (east: wall 1 at 65 % of the region) or the window's wall and the window itself (north, overview).
- Importer: the synthetic session became a valid spec. Area was 24.9999 m², wall lengths and opening sizes matched within 1 mm, the table stood at y = 0, and the photo became a 480x640 camera at 1.5 m with a 68.88 degree vertical fov. No real capture was tested.

Found by looking, then fixed:

- A bow-tie floor also reported a misleading "degenerate area" error, because its two lobes cancel. A crossed outline now reports only the crossing.
- The first heatmaps were too dark to read when scores were low. Heat colors now scale to the hottest cell.
- The first "clearly worse" thresholds in the test were picked by hand. They were replaced by the 1 mm control above, so the margin is measured against the noise floor, not guessed.

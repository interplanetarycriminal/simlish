# Miniature world fixture

One furnished room on a small hill, built by code from one manifest, walked in, played and filmed. It is the executable proof of the V16 code-first miniature strategy and of V16.1's world-to-film pattern: the same manifest and the same asset ids drive the game and a twelve second film, and the film never changes the game.

![The last frame: Tilly Skein flies the mended kite from her doorstep, the hawthorn bows, the red patch is in the sun](film/stills/S5-357.jpg)

**Lull Hill.** Tilly Skein mends kites. The wind has stopped. She patches a torn kite with a piece cut from her own red scarf, and the wind comes back to carry it. Red belongs to the scarf and the patch; nothing else in the world may use it, and a check enforces that. Place, people, kite and story are original to this fixture.

![Twenty frames of the film, from the hush before sunrise to the same view full of wind](out/a-good-wind-sheet.jpg)

## Run it

```sh
node run.mjs            # every check on what is committed, writes out/result.json
node run.mjs --film     # render the film first (film/render.mjs)
node run.mjs --serve    # print the two page addresses: play, and the film live
```

Node 22, Python 3.10 with numpy, scipy, Pillow, opencv, trimesh and jsonschema, Chrome, FFmpeg, and jsDelivr for `three@0.187.0`. No GPU: Chrome uses software WebGL. The pages load modules from `kit/treeforge`, so serve the catalogue root, not this folder.

To play, you are the visitor whose kite it is. WASD or arrows walk, E uses, drag looks, O orbits, R opens the house like a dollhouse. The Walk to buttons do the same from the keyboard or a phone. Open the door, light the lamp, ring the chime to call a gust, take the kite and let it fly from the reel post; Tilly comes out to watch. `film.html#t=8.9` opens the film at that second.

| File | Role |
| --- | --- |
| [world/manifest.json](world/manifest.json) | The one world: room, openings, terrain posts, 24 assets, 29 placements, paths, lights, rights. Valid against [world-manifest.schema.json](../../registry/contracts/world-manifest.schema.json); what worldkit does not read is under `extras` |
| `world/terrain.mjs`, `world/heights.mjs` | The hill as a pure function of the manifest's recipe, and the tool that writes its posts |
| `world/assets/` | Every asset as GLB, exported from the page, with hashes and bounds in the manifest. worldkit measures and walks these |
| `web/plan.mjs`, `web/game.mjs` | The manifest as geometry, and the rules of play. No Three.js, so Node and the page run the same code |
| `web/house.js`, `props.js`, `figure.js`, `kite.js`, `land.js`, `sky.js` | Constructors. Trees come from [kit/treeforge](../../kit/treeforge/README.md) |
| `web/world.js` | `apply(state)` poses the whole world from plain numbers |
| `web/film.js`, `film/direction.json` | Five shots as functions of time; cameras, reasons and deviations as data |
| `film/events.json`, `timing.mjs`, `score.py` | One event list in exact beats (90 BPM, a waltz), compiled to frames and samples; picture and synthesized sound read the same file |
| `film/contract.mjs`, [filmgate.json](film/filmgate.json) | The contract [kit/filmgate](../../kit/filmgate/README.md) holds the film to |
| [director-contract.json](director-contract.json), `film/approvals.json` | The film in the catalogue's director contract form, three approved stills, revisions and what was seen |

## Results

`out/result.json`, 30 November 2026: 50 checks, **50 pass, 0 fail, 0 UNKNOWN**. Its `pass` field is `true`.

| Group | Pass | Fail | UNKNOWN |
| --- | --- | --- | --- |
| World | 13 | 0 | 0 |
| Play | 16 | 0 | 0 |
| Film | 11 | 0 | 0 |
| Planted | 10 | 0 | 0 |

The planted group is nine defects and one control. Caught: blocked doorway, floating chair, tree through the wall, seam crack, path too steep, frozen inhabitant, tiny subject, a hand that reads the last frame, late sound. The clean clip passes. The groups ran separately with `--only`, not in one command; world and play ran before the last S4 camera change, which touches neither. Human playback is pending and no check stands in for it.

| Measured | Value |
| --- | --- |
| Doorway | 0.956 m clear (0.85 needed), 2.05 m head room |
| Walks by worldkit | Garden path 15.9 m, narrowest 1.077 m, steepest 21.0 degrees. Garden route steepest 24.1 degrees, 4.45 m climb. Mender's route 6.05 m, narrowest 0.853 m |
| Page against worldkit | Every placement within 1 mm; terrain seams 0 m |
| Play | Real key events, shut door blocks, 80 random walks, three screen sizes, reduced motion; the film leaves game, manifest and picture identical |
| Draw calls | 325 instanced against 7,495 not, for the same 512,511 triangles |
| Film | 1920x1080, 30 fps, 360 frames, 2.57 MB; peak 285 draw calls and 653,134 triangles with shadows; captured in 1,196 s by six processes on a busy PC, then S4 again in 124 s |
| filmgate | 26 pass, 0 fail, 4 not applicable, 3 human checks pending |
| Seek, page against film | loopgate, 12 times spread over the film: 12 frames byte-identical in shuffled order and after a fresh load (window.seek); 10 frames drawn by the page match the film within 2.59 gray levels (worst 2.92), best at no time shift in 8 of 8 moving samples |
| Subject width, median (smallest) | S2 498 (460) px, S3 672 (604) px, S4 232 (190) px, S5 198 (172) px; 170 needed |
| Events | 6 picture events seen at their frames; 11 sounds start at their events, worst 3.2 ms |
| Sound | -15.0 LUFS after encode (target -15 within 1), range 2.8 LU; -3.10 dBTP after encode (limit -2; ffmpeg -3.1, ours -3.13) |
| Door in S4 | Leaf clears her by 275 mm and the kite by 12 mm; the jambs are cleared by 160 mm |
| Hands, worst gap | S2 17.5 mm, S4 0 mm, S5 0 mm |
| Boots, by rays onto the real triangles (the first version of this check used a formula) | -6.3 to 2.0 mm from the ground (2,240 rays); a standing boot slides 0.8 mm |
| Director contract | Valid as `in_review`; human playback pending |

## What the run taught

1. **The seek test found a hand that lived in the past.** The sewing hand asked the patch where it was and got the answer from the frame drawn before. Frames in order were one step late, frames out of order were wrong. It looked fine. loopgate, called by filmgate, differed in 3 of 12 frames; the bug is now a planted defect.
2. **Only looking found the door that swept through her.** It opened inward into the spot where she was waiting, for five frames. The leaf, both jambs, her body and nine points of the kite are now measured at 60 steps a second. The first measurement found the kite 25 mm inside the leaf and 103 mm inside the jamb; she now comes from deeper in the room and turns it outside.
3. **worldkit measured what renders hid:** a basket 10 mm off the floor, a chest 10 mm into it, a kite standing in the bench because its pose lived in code and not in the manifest, and a path at 28 degrees whose first drawing had 35. Moving the pose into the manifest fixed the third; an even grade and a longer curve fixed the fourth.
4. **Shadows cross faces.** Window bars, a curtain and five chime tubes each striped her cheek from a light nobody was looking at. Moving the chime to the shaded side also swung it into the frame on the smile.
5. **A plane seen exactly edge-on can draw through everything.** A wall plane that passed through the camera left a dashed line over the stones and the roof in software WebGL. Twenty centimetres of camera fixed it.
6. **Tag the color or be read wrong.** FFmpeg 7 took primaries and transfer from the frames and dropped the encoder options. `setparams` in the filter graph tags them.
7. **Pixels disagreed with the plan three times.** The lamp was lit on frame 40 and seen on 43, the look up started inside a camera move and could not be told from it, and the hand jumped between stitches. The scene changed, the tolerances did not.
8. **Feet belong to the ground, not to the body.** Boots that followed the hips slid and cut the step. Footfalls are now planted on the beat grid, and the same beats make her steps audible.

## Room first or terrain first

Measured on this world, not in general, by `checks/order.mjs`. The natural hill is an assumption: this hill with a rounded top 0.45 m higher, its bumps left in and no graded path.

| | Terrain first, then the room | Room first, then the terrain |
| --- | --- | --- |
| Terrain posts rewritten | 702 of 4,745 (14.8%): 162 raised, 540 lowered, by up to 1.215 m | 0 |
| Placements that move | 5 of 9 outdoors: doorstep -0.21 m, barrel -0.245, woodpile -0.185, gates +0.046 and +0.044 | 0 of 14 indoors |
| Relief under the room | 0.408 m if the posts are left alone | 0.024 m |
| Step at the door | -0.109 m if left alone | 0.102 m |
| Steepest path | 34.8 degrees if left alone (limit 25) | 19.4 degrees |

Here room first wins, because the room's demands on the ground are few and exact. A world whose point is its terrain would count the other way.

## Limits

- Nobody has watched or listened to the film. Human playback is pending; meters and stills are not a substitute.
- One machine. Byte equality is claimed for this host, browser build and software backend.
- Play is checked with real key events, headless sessions and three screen sizes. No phone or GPU was timed, and frame times under software WebGL are recorded, not judged.
- Collision in play uses boxes from the manifest. worldkit walks the real triangles. The visitor cannot jump, sit or carry anything but the kite.
- Room light is baked openness plus a warm bounce term, not global illumination. The lamp does not cast shadows.
- Tilly's feet are locked in the film. In play she walks by a formula and her boots slide.
- The committed film is two-pass 1.5 Mbit/s to fit the folder's size limit. Grass in wind shows it when paused.
- The doll house cut slices the house by clipping planes; it is a view, not a model.

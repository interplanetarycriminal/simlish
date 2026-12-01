# popup

Pop-up paper worlds from real fold kinematics. A JSON spec describes a two-page spread and the mechanisms glued into it. The tool solves every panel as a rigid sheet at any opening angle, checks the result, and exports a seekable Three.js scene, a GLB with the fold baked in and a printable cut-and-fold pattern.

It stands in for **papercraft** in the V13 package. It is our own code, from plane and spherical four-bar geometry. The example, *Lantern Rock*, is original: a lighthouse island at dusk that stands up as the book opens and then lights its lamp, while the boat sails home and the whale waves its tail.

![Lantern Rock, open, rendered by headless Chrome with software WebGL](out/lantern-rock.jpg)

Film: [out/lantern-rock.mp4](out/lantern-rock.mp4) (6.5 s, 24 fps, 1200 x 800, tagged BT.709, through [framecap](../framecap/README.md)). Live scene: `out/lantern-rock.html`.

## Usage

```sh
node popup.mjs make  scenes/lantern-rock.mjs                 # scene module to scenes/lantern-rock.json
node popup.mjs check scenes/lantern-rock.json --json report.json
node popup.mjs html  scenes/lantern-rock.json --out out/lantern-rock.html
node popup.mjs glb   scenes/lantern-rock.json --out out/lantern-rock.glb
node popup.mjs svg   scenes/lantern-rock.json --out out/lantern-rock.pattern.svg
node popup.mjs film  scenes/lantern-rock.json --out out/lantern-rock.mp4
node popup.mjs still scenes/lantern-rock.json --out still.png --time 6.3
node popup.mjs poses scenes/lantern-rock.json --angles 0,45,90 --out poses.json
node popup.mjs poses scenes/lantern-rock.json --times 4,5,6.5 --out poses.json   # at film times, with the hand-pulled tabs
node popup.mjs check scenes/lantern-rock.json --poses poses.json   # audit animation baked by another tool
```

Exit 0 pass, 1 a check failed, 2 a required check is unknown, 3 bad input. Node 22+. Chrome is needed for `glb` (texture), `still` and `film`; FFmpeg for `film`.

## Mechanisms

Every mechanism sits on a **crease**: two panels meeting on a line. Solving it creates new creases, so mechanisms nest to any depth. `spine` is the first crease; the others are named after the mechanism that made them, such as `tower.outerB` or `island.top`.

| Type | Motion | Main numbers |
| --- | --- | --- |
| `parallel` | Planar four-bar: box, tent or uneven layer | glue distances `a`, `b`, panel widths `wA`, `wB`, extent `s0`, `s1` |
| `vfold` | Spherical four-bar around a point on the crease | position `at`, `dir`, glue angles `phi`, ridge angles `beta` (each side may differ) |
| `floating` | A tent plus a parallelogram on each side: a deck that stays parallel to both pages | feet `e`, height `h`, `span` |
| `arm` | A rigid extra sheet on one panel, swinging with it. With a `tab` it hangs on a pin that a hand can slide and turn in the panel's plane | `panel`, `outline`, `layer`, `tab: { pin, from }` |
| `rotor` | A disc turned by a pull strip: opening the crease changes the straight distance from anchor to guide, so the strip slides and its pin turns the disc | `anchor`, `slot`, `length`, `pivot`, `x` |

The scene uses all five and nests three deep: pages, floating island, lighthouse on the island's own crease, porch on the crease between island and lighthouse. The moon rides on the sky's rear crease as a rotor and turns 105.5 degrees. The boat and the whale are arms with tabs: `film.tabs` gives the pin's slide and the turn as tracks, and the boat slides 16.7 mm towards the light from 4.05 s on.

Panel shapes are point lists in mm, x along the hinge and y away from it. Art is a module that returns SVG for each panel, so the same drawing feeds the live textures, the GLB atlas and the print pattern. Without art, panels get plain tints.

## Checks

| Check | Passes when |
| --- | --- |
| `solvable` | A real solution exists at every angle from closed to open |
| `rigid`, `hinges` | Panel edge lengths never change and hinged or glued lines coincide (limit 0.00001 mm) |
| `flatWhenClosed`, `insidePage` | At 0 degrees everything lies in the page plane and inside the page rectangle |
| `foldDirection` | No crease reverses, and declared mountain or valley matches the printed face |
| `intersections` | No two panels pass through each other deeper than the paper thickness |
| `clearance` | From 30 degrees on, unhinged panels keep one paper thickness apart, declared contacts and shared corners excepted |
| `smooth`, `lifts` | Nothing snaps through a singular pose; every mechanism rises |
| `straps` | Strip length is conserved and the pin stays on its carrier and in its slot |
| `cameraSafe` | The whole book until half open, then the declared subject, stays inside the safe area |
| `tabs` | In every film frame a pulled sheet waits until the book stands open, its pin stays on its panel, and it keeps a paper thickness from every other panel and both pages |
| `closedStack`, `outlines` | Closed layers fit the limit; outlines are simple and reach their hinges and glue lines |

## The scene

`window.seek(t)`, `window.duration`, `window.frames` and `window.__scene` follow the [time contract](../../docs/contracts/time-contract.md). Each frame averages 44 passes; each pass has one jittered light with its own shadow map, a sub-pixel shift and a small lens shift, so soft shadows, contact shading, antialiasing and depth of field come from the same average and a frame depends only on `t`. Panels are extruded to the real sheet thickness with a lighter cut edge, and a paper shader adds fibers, uneven ink and light through the sheet. Outside the film size the page shows a play button and a fold slider, can be orbited by dragging, and holds a still under reduced motion. The scene needs network access for Three.js 0.187.0 from jsDelivr.

## What it does not do, compared with papercraft

- No sound, no page turning beyond one spread, no Canvas 2D template, no curved or bent paper.
- No general 3D modeling: only the five mechanisms above.
- The example art is one scene, not a style library.

## Test

```sh
python test.py
```

Result on 2026-11-30: **42 of 42 checks pass** on a busy PC (Windows 11, Python 3.14, Node 24, Chrome 158 headless with software WebGL, FFmpeg 7.1).

| What is tested | Against | Result |
| --- | --- | --- |
| Motion of V-folds, floating layer, nested V-fold, nested box, strip and rotor at 14 angles | A second implementation in numpy: three-sphere trilateration and circle intersection from flat distances | worst difference 5.5e-12 mm |
| Box ridge and V-fold ridge at 5 angles | Closed forms by hand | 1.2e-8 mm |
| Lantern Rock and the 90 degree card | The tool's own gate must be fully clear | rigidity 5.7e-14 mm, hinges 6.9e-7 mm, flat 5.5e-7 mm, tightest gap 0.463 mm (paper 0.45 mm) |
| Hand-pulled tabs at 60 film times | Rigidity, layer, pin and turn read back from the poses, tracks worked out in Python | worst 2.8e-14 mm, 1.3e-12 mm, 9.7e-13 mm and 8.0e-13 degrees |
| GLB animation | A separate GLB reader: hinge gaps, unit rotations, no scale channel, open pose, 306 x 206 mm size | 5.9e-6 mm at keys, 0.026 mm between keys |
| Printed pattern | Read back as geometry: edge lengths, shared creases, opposite sides, no cut along a fold | 35 panels within file precision, 43 fold lines, 0 cuts along a ridge |
| 16 planted defects: not flat-foldable, locks early, too tall, glue off the page, crossing layers, wrong fold, torn ridge, cropping camera, short strip, V that never rises, stack too thick, sheets too close, self-crossing outline, tab pulled early, pin off its panel, boat swung into the page | The named check must FAIL with exit 1 | 16 of 16; five controls pass |
| Onset of a planted collision | Solving the two closed forms for the angle: 92.87 degrees | first reported at 96 (2 degree sampling) |
| Baked poses from outside: naive vertex blending, a 0.4 mm slipping hinge, a wall 3 mm off the closed page | Planted sizes | blending stretches panels by 43.9 mm and fails; 0.4000 mm and 3.0000 mm measured; true poses pass |
| The page | Seeks out of order and after a fresh load | 8 frames byte-identical, contract members present |
| The film | ffprobe and decoded frames | 1200 x 800, 156 frames at 24 fps, all four BT.709 tags, every step of the opening moves |

Found by looking at renders rather than by the gate: the first print pattern drew the sky's ridge as a solid cut line, which would have cut the piece in half (now a regression check); fold strips drew past the deck's edge as stray hairlines; the clear color was added once per pass and showed as a blue horizon. The test found a blind spot in the first collision measure: a wall poking through another mechanism's *crease* was reported 21 degrees late, because distance was measured to the crease as if the sheet ended there. A crease is now only an edge for the panel it belongs to.

## Honest limits

- **The printable pattern is not verified for fabrication**, and says so on every sheet. Paper weight, grain, glue, fold order, slots for strips and safety are untested.
- Sheets are ideal: zero-width hinges and no bending. Below 30 degrees the checks fold mid-planes and ignore layer offsets, because the stack then touches by design.
- Clearance is sampled every 3 mm along outlines and every 2 degrees. `intersections` uses exact plane-plane segments but the same angles.
- Panels that share a corner converge on it, so gaps under one thickness within ten thicknesses of that corner are excused.
- Strips are drawn straight from anchor to guide and are not exported to the GLB.
- Tabs are pulled by a hand that is not shown. The strip behind the panel is not modeled, the print pattern marks the pin's path and cuts no slot, and the GLB keeps boat and whale at rest.
- Rendering with software WebGL is slow: the committed film took 34 minutes on a busy machine. The kept file is packed once more with x264 `veryslow`, CRF 27, to fit the folder limit.
- Pixels repeat on one machine and browser build; across machines compare `digest()`.

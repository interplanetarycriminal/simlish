# Workflow 47: Procedural shader

Take a surface or optical behavior from the included shader library to a still, a shot, a live page or a baked plate, with the checks and the notices that go with it. Use it for close-ups, backgrounds, title plates and material studies that need no model.

![A behavior becomes a pinned study with its notices and a host; it must compile, draw and repeat before it becomes frames by index or a measured plate, delivered with credits](../diagrams/procedural-shader.svg)

## Objectives

- One study chosen by what the surface does, with the reason written down, at the pinned commit.
- The notices that apply to that file are attached to everything made from it.
- The assembled shader compiles, draws something, has no non-finite pixels and repeats byte for byte on the working machine.
- Motion comes from one clock: the frame index for film, one pausable clock for a page.
- A plate that claims to tile has a measured seam. A still or film is rendered at delivery size.

## Prerequisites

- **The library.** [library/glsl-studies](../../library/glsl-studies/README.md), already included. No download.
- **The tool.** [kit/shaderkit](../../kit/shaderkit/README.md): Node 22, Chrome. Software WebGL is enough for stills and offline frames.
- **A delivery target.** Size, frame rate, still or film or page, and the weakest device for a page.
- **A `DESIGN.md`** for palette and type when the picture carries text or sits beside an interface.
- Before setup, prove the existing toolchain cannot meet the acceptance criteria. Use the pinned guides from the [index](../../REPOSITORIES.md), [installation guidance](../../INSTALLATION.md) and [security review](../../SECURITY.md).

## Tool selection

| Need | Pick | Why |
| --- | --- | --- |
| Find a study | The shaderkit index or gallery | Search by behavior and collection; shows kind, controls and notices |
| Run it | shaderkit, or your own WebGL2 host | Assembles modules and scenes in the documented order |
| Prove it | shaderkit's checks | Compile, draw, finite, repeat, seek, aspect, comparison with the upstream preview |
| Film it | [kit/framecap](../../kit/framecap/README.md) | Time from the frame index |
| Put it in a 3D scene | [Three.js](../repositories/three-js.md) through shaderkit's wrapper | A full-screen pass or a texture on a mesh |
| Move it to another tool | Baked plates | [Blender](../repositories/blender.md) and engines read images, not GLSL ES |
| Judge the film | [kit/filmgate](../../kit/filmgate/README.md), [kit/loopgate](../../kit/loopgate/README.md) | Same gates as any other film |

## Rejected alternatives

- **Image-to-image generation for a material close-up.** It cannot be scrubbed, re-lit by a uniform or rendered at another size from the same source.
- **Running a heavy study live behind a page.** Measure first; ship frames or a still if the target device cannot hold its frame rate.
- **Porting GLSL by hand to an engine shader** when a plate answers the brief. Port only when the surface must react to the engine's lights.
- **Copying a function without its header.** The license and notices are part of the copy.
- **Calling a cropped render a texture.** Without a seam measurement it will show.

## Execution

1. **Brief.** One sentence on what the surface does and what the viewer should notice. Target, size, duration.
2. **Choose.** Search the index. Read the study's header, its collection README and its credits. Record id, commit and why this one.
3. **Notices.** List what applies: the project's MIT license and each helper's notice. shaderkit writes them into the assembled header.
4. **Host.** Assemble. Set every uniform. Start from the documented hero settings, then change one control at a time.
5. **Check.** Compile, draw, finite, repeat after a fresh load, seek out of order, two aspect ratios. Fix the host, never the pinned file. If you must change the study, copy it out, keep the header and say it is modified.
6. **Look.** Render a still at delivery size. Judge subject, focus, palette and aliasing as a picture.
7. **Film, page or plate.** Film: frames by index, then the encode. Page: pause off screen, honor reduced motion, give a still fallback. Plate: bake, measure the seam, record units of height.
8. **Combine.** Titles and sound in one compositor. A study is a layer with its own light; match palette, not shadows.
9. **Gates.** loopgate for a loop, filmgate for a directed film, designlint for a page.
10. **Deliver with credits.**

## What is proven and what is proposed

- **Tested by this catalogue:** the included files match the pinned commit; kit/shaderkit's checks over the studies. [Its README](../../kit/shaderkit/README.md) holds the counts and the exceptions.
- **Author-reported:** upstream's benchmarks and visual checks on an Apple M4.
- **Proposed:** the choosing method and the starting values below.

## Handoff contracts

| Producer | Consumer | Format | What to check |
| --- | --- | --- | --- |
| Library | shaderkit | Pinned `.glsl` files | Hash equals PIN.json |
| shaderkit | Browser or Three.js | One GLSL ES 3.00 fragment shader, or a pass list | Header with author, commit, license, notices; every uniform set |
| shaderkit page | framecap | `window.seek(t)`, `window.duration`, `window.ready` | Same frame in any order |
| framecap | Compositor | PNG sequence or tagged video | Size, rate, color tags |
| bake | Blender, engines, Three.js | Color PNG, 16-bit height, normal map | Units of height, normal convention, measured seam |

## Quality gates

Apply the [quality gates](../../QUALITY_GATES.md): **Visual design** for a still, **Code-driven film** and **Motion and video** for a film, **Interactive 3D** and **Accessibility** for a page, and the **Procedural shader** row.

- **Floor.** Hash matches the pin; compiles and links; not black, not flat, no NaN or infinity; same bytes on a second render and after a fresh load; notices attached.
- **Reflex.** Seek order independent; subject inside the frame at two aspect ratios; page pauses off screen and honors reduced motion; frame time measured on the target device, not on the workstation.
- **Finish.** Aliasing checked at delivery size on a moving frame; palette from `DESIGN.md`; a credit line where the picture is shown.

## Deliverables

The chosen study ids with commit and reason, the assembled shader or page with its header, the check report, stills or frames or plates with their settings, the seam measurement where one is claimed, gate reports, and the credit line.

[Editable diagram](../diagrams/procedural-shader.mmd)

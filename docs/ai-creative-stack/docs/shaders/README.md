# Procedural shaders

Pictures and materials drawn entirely in a fragment shader: cloth that frays, glaze that crazes, smoke that shadows itself, a hose that kinks. The catalogue includes one library of them, [GLSL Studies](../repositories/glsl-studies.md) by Gökay Aydoğan (MIT, 327 studies), kept byte for byte in [library/glsl-studies](../../library/glsl-studies/README.md), and one tool of our own to use it safely, [kit/shaderkit](../../kit/shaderkit/README.md). The working path is [workflow 47](../workflows/procedural-shader.md).

![A standalone study or a hosted module goes through shaderkit to a live page, a three.js pass, film frames or baked plates](../diagrams/shader-routes.svg)

[Editable diagram](../diagrams/shader-routes.mmd)

## What is whose

| Part | Author | Status here |
| --- | --- | --- |
| The 327 studies, their documentation and previews | Gökay Aydoğan and contributors, MIT, with third-party helpers under their own notices | Included at a pinned commit, unmodified. Every file is checked against its hash by the documentation validator |
| Index, hosts, checks, films, plates, gallery | This catalogue | Original code in kit/shaderkit. What it measured is in [its README](../../kit/shaderkit/README.md) |
| Preview images | Upstream, MIT | Not included (about 40 MB). Our thumbnails are our own renders |

## When a shader is the right answer

| You need | Use | Not |
| --- | --- | --- |
| A close-up subject with no model, as a still or a shot | A standalone study | A generated mesh you will only see from one side |
| Smoke, light shafts, glass and liquid with real path-length color | Volumes and interfaces | A flat overlay with a blur |
| A background plate under titles | A study rendered to frames | A heavy study running live behind text on phones |
| A surface other objects light and shadow | A material in your renderer, with a baked plate or height map | A full-frame study: it draws its own closed world |
| A map set for an engine | [kit/materialforge](../../kit/materialforge/README.md) or [Material Maker](../repositories/material-maker.md) | A study, unless you measured its seam |
| Geometry, collision, a print | [Blender](../repositories/blender.md), [OpenSCAD](../repositories/openscad.md) | A distance field in a fragment shader |
| To learn how something is done | The source, read with its credits | Copying constants without the idea |

## Four kinds of file

| Kind | Collections | What a host must do |
| --- | --- | --- |
| Complete picture, one uniform | Mechanical, construction, textiles, wear, liquids, ice, plants, animal, minerals, print, optics, deformation, skin, ceramics | Draw a full-screen triangle and set `uResolution`. `uTime` (seconds) and `uOpen` (0 or 1) where declared |
| Complete picture with controls | Leaves, fibres, fur, terrain | Also set a camera or leave it at zero for the built-in one (terrain), and light controls. Fibres need `uLightMask = 7` |
| Scene module | Volumes, interfaces | Assemble common code, one scene and a renderer, in order. Interfaces can add a light pass into a floating-point texture |
| Function module | Sculpt, materials | Write a host that calls the function and shades the result |

## Rules

- **One clock.** A study is a function of `uTime`. For film, time comes from the frame index; for a live page, from one clock that can pause. Never both. See the [time contract](../contracts/time-contract.md).
- **A compiled shader is not a checked shader.** It can be black, flat, full of NaN, or different on the next load. Check all four before using it.
- **Set every uniform you declare.** An unset `uResolution` divides by zero; an unset light mask turns off every light.
- **Resolution is part of the picture.** Detail is antialiased against pixel size, so render at the delivery size or supersample. Do not upscale a small render.
- **Run unknown shaders with a timeout, in software WebGL first.** A loop that never ends can hang a tab or reset a driver.
- **Drivers differ.** Identical bytes hold on one machine, browser and backend. Compare with a tolerance elsewhere.
- **Bake what moves between tools.** GLSL does not cross into Blender, Unreal or Godot as it is. Frames, plates, height and normal maps do. Never call a plate tileable without measuring the seam.

## Notices travel with the code

MIT asks for the license and copyright to stay with copies. Some helpers inside the studies carry their own notices: the Hoskins hash, Quilez distance functions, blends and Voronoi edges, the Hill and Narkowicz tone curves, the Appleby integer mixer. Upstream lists them per file. `kit/shaderkit` works out which apply to a file you take and writes them into the header. Linked articles, photographs and drawings in the credits are sources, not part of the license.

## Wind

`common/wind.glsl` is a small, uniform-free library: a gust field in world space, a bend and twist around one anchored axis, the same map for mesh vertices and for distance fields, and the inverse map a ray marcher needs. The attachment stays fixed. Sample the field at each object's own anchor so a whole scene shares one gust front.

## Making shaders faster

Upstream's working notes report what helped on its own machine (an Apple M4 with ANGLE Metal; author-reported, not repeated here). The transferable ideas:

- Keep distance queries separate from shading. A march asks for distance hundreds of times per pixel and for a tangent frame once.
- Avoid large local arrays. Keep the best few candidates in registers and recompute the rest.
- Skip work only behind an exact lower bound, including the blend radius of a smooth union.
- Visit the nearest cell first so later cells are rejected sooner.
- A squared threshold changes meaning when the threshold can be zero or negative. Guard it.
- Compare before and after at several views, and look at non-finite values, not only at speed.

## Where this meets the existing guides

- [Expressive motion](../expressive-motion/README.md) owns effects over an interface; a study is usually too heavy there.
- [Code-driven cinema](../code-driven-cinema/README.md) and [directing](../directing/README.md) own shots and evidence. A shader shot still needs a subject, a change and a measured size.
- [UVs and materials](../3d-pipeline/uv-and-materials.md) owns maps on a mesh.
- [Interactive learning](../interactive-learning/README.md) owns pictures that claim a quantity: a study looks plausible and proves nothing about physics.

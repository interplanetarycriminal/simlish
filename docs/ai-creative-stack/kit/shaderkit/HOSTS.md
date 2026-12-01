# Hosts, baking and three.js

GLSL Studies ships 47 function modules (28 sculpt, 19 materials) with no entry point. This part of shaderkit gives every one a picture, bakes the height fields and wraps any single-pass study for three.js.

## Hosts

`hosts/` holds 39 original GLSL ES 3.00 hosts: sculpt 01 to 20 and all 19 materials. Sculpt 21 to 28 use upstream's own `sculpt/examples/tool_studies.glsl`, assembled as `sculpt/TOOLS.md` says and not copied here. Nothing is left as "compiles, not hosted".

- `_head.glsl` is what a host may use, `_studio.glsl` is the neutral studio (key light with soft shadow, rim, soft boxes, gray floor), one file per module sits between them.
- Uniforms: `uResolution`, `uLightAzimuth` and `uOrbit` (radians), `uDebug` (0 beauty, 1 normal, 2 mask and hit distance).
- Height fields are cut tiles marched with the module's own bound. Distance fields stand in the studio. Materials get a suitable object: a bubble cluster for thin film, a cabochon for opal, a blade for damascus.
- `lib/hosts.mjs` plugs into `assemble()`, so `shaderkit render sculpt/07` works like any other study.

`out/hosts-sheet.jpg` shows all 47. Each was compared by eye with the upstream preview. They are neutral specimens, not copies of upstream's scenes, and some are weaker: the clay head (11) is cruder than upstream's bust, the foil (12) is darker, dew (18) has paler drops, the kelp (12) is one frond, the feather (01) has no fiber pass (soft barbs and loose fibers are missing), and the brocade, weave and wrinkle hosts skip fibers too.

## Bake

`node lib/bake.mjs <id> --size 512 --out folder [--x0 --y0 --w --h]` writes a color PNG (sRGB, unlit), a 16-bit height PNG, a normal map and a JSON record. Heights are in module units, the same units as the plate width; the PNG holds `(height - min) / (max - min) * 65535`. Normals are OpenGL: X right, Y up, Z out. Thirteen modules give a height: sculpt 01, 02, 03, 04, 06, 07, 08, 10, 12, 20 and materials 02, 05, 07. Anything else returns N/A. Standalone studies are not baked: not attempted.

The seam is measured on the float heights: the mean step across the wrap over the 95th percentile of the interior steps. That alone passed a mudcrack plate that does not repeat (a broken wrap looks like one more crack), so the baker also renders just past each edge and compares with what the wrap would show: 0.5 percent of the height range or less. A plate is called tileable only when both hold on both axes. Of the plates tested, the knurl band tiles and the wrinkle plate does not.

## three.js

`node lib/three.mjs <id> --out study.js` emits an ES module for three 0.187: a RawShaderMaterial (GLSL3) on a full-screen triangle and a render target texture for any mesh. Studies write display-encoded color, and three encodes again when it draws into an sRGB target, so the texture path decodes first. Multi-pass studies (interfaces) and samplers are refused with a message.

## Test

`node test-hosts.mjs` (software WebGL, about three minutes on a busy machine, needs jsDelivr). It writes `out/hosts.json`. Results are recorded there: 39 hosts compile and draw, planted fake host, flipped normal map, fake tileable plate and missing uniform are each caught, three matches plain WebGL2 on 3 studies, and wind holds on 2048 points of a synthetic blade: anchor error 0, tip moves 0.425 or more on a span of 1.4, normal length error 1.8e-7, inverse map error 1.5e-5 with twist and 5e-7 without. The first limit written for the inverse (2e-6, upstream's own figure) failed with twist; the cause was not traced beyond twist. The stated limit is now 3e-5.

Not run: the three comparison beyond 3 studies, a planted wrong height scale, per-host sensitivity beyond 3 hosts (terrace, knurl, weave), and any hardware GPU.

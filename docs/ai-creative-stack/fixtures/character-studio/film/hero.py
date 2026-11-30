"""Offline hero still: the same source character, Blender camera and lights, Cycles on the CPU.

  python roles/blender.py film/hero.py -- OUT_JPG [--samples 96] [--size 1280x720] [--clip hover] [--frame 21]

Effect strengths come from vfx-event-manifest.json at the chosen clip time, so the still and the runtime agree.
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "roles"))
sys.dont_write_bytecode = True
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib import geo as G  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
OUT = Path(argv[0]).resolve()
SAMPLES, CLIP, FRAME = int(opt("--samples", "96")), opt("--clip", "hover"), int(opt("--frame", "21"))
W, H = (int(x) for x in opt("--size", "1280x720").split("x"))

bpy.ops.wm.open_mainfile(filepath=str(ROOT / "handoff/animator/anim.blend"))
scene = bpy.context.scene
arm = next(o for o in scene.objects if o.type == "ARMATURE")
act = bpy.data.actions[CLIP]
arm.animation_data.action, arm.animation_data.action_slot = act, act.slots[0]
scene.frame_set(FRAME)
man = json.loads((ROOT / "vfx-event-manifest.json").read_text(encoding="utf-8"))
fps = man["time"]["fps"]["num"] / man["time"]["fps"]["den"]


def level(effect):
    t, best = FRAME / fps, None
    for e in man["events"]:
        if e["action"] == CLIP and e["effect"] == effect and e["time"] <= t and e["lifecycle"] != "oneshot":
            if best is None or e["time"] >= best["time"]:
                best = e
    if best is None:
        return 0.0
    k, q = best["intensity_curve"]["keys"], t - best["time"]
    for (a, va), (b, vb) in zip(k, k[1:]):
        if q <= b:
            return va + (vb - va) * max(0, q - a) / (b - a)
    return k[-1][1]


LV = {k: level(k) for k in ("plume", "ember_seam", "lens")}


def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


for n, s in (("lens", 2.4), ("lens_prism", 0.75), ("ember", 14.0)):
    principled(bpy.data.materials[n]).inputs["Emission Strength"].default_value = s * (LV["lens"] if n != "ember" else LV["ember_seam"])
for n in ("lens", "lens_prism"):  # prisms read darker at grazing angles, as in the runtime
    nt = bpy.data.materials[n].node_tree
    lw, rmp = nt.nodes.new("ShaderNodeLayerWeight"), nt.nodes.new("ShaderNodeMapRange")
    b = principled(bpy.data.materials[n])
    lw.inputs["Blend"].default_value = 0.35
    rmp.inputs["From Min"].default_value, rmp.inputs["From Max"].default_value = 0.0, 0.8
    rmp.inputs["To Min"].default_value = b.inputs["Emission Strength"].default_value * 1.15
    rmp.inputs["To Max"].default_value = b.inputs["Emission Strength"].default_value * 0.06
    nt.links.new(lw.outputs["Facing"], rmp.inputs["Value"])
    nt.links.new(rmp.outputs["Result"], b.inputs["Emission Strength"])

coll = scene.collection


def add(name, mesh, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, mesh)
    o.location = loc
    coll.objects.link(o)
    return o


def mat(name, color, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    return m


def glow(name, color, strength, axis_len, power, fall):
    """Emission that fades along local -Z and toward the silhouette; a stand-in for the runtime's additive shader."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = lambda t: nt.nodes.new(t)
    out, mix, tr, em, lw, tc, sep, mr = N("ShaderNodeOutputMaterial"), N("ShaderNodeAddShader"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeEmission"), N("ShaderNodeLayerWeight"), N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeMapRange")
    inv, pw, pf, m1, m2 = N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeMath")
    lw.inputs["Blend"].default_value = 0.5
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    pw.operation = pf.operation = "POWER"
    pw.inputs[1].default_value, pf.inputs[1].default_value = power, fall
    m1.operation = m2.operation = "MULTIPLY"
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = -axis_len, 0.0
    L = nt.links.new
    L(lw.outputs["Facing"], inv.inputs[1]); L(inv.outputs[0], pw.inputs[0])
    L(tc.outputs["Object"], sep.inputs[0]); L(sep.outputs["Z"], mr.inputs["Value"]); L(mr.outputs["Result"], pf.inputs[0])
    L(pw.outputs[0], m1.inputs[0]); L(pf.outputs[0], m1.inputs[1]); L(m1.outputs[0], m2.inputs[0])
    m2.inputs[1].default_value = strength
    em.inputs["Color"].default_value = (*color, 1)
    L(m2.outputs[0], em.inputs["Strength"]); L(em.outputs[0], mix.inputs[0]); L(tr.outputs[0], mix.inputs[1]); L(mix.outputs[0], out.inputs["Surface"])
    return m


# Plumes and their lights.
def cone(name, prof, material):
    me = bpy.data.meshes.new(name)
    seg, v, f = 28, [], []
    for rr, z in prof:
        v += [(rr * math.cos(G.TAU * j / seg), rr * math.sin(G.TAU * j / seg), z) for j in range(seg)]
    for i in range(len(prof) - 1):
        f += [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for j in range(seg)]
    me.from_pydata(v, [], f)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(material)
    return me


Lp = LV["plume"]
ln = 0.25 + 1.0 * Lp
prof = lambda k, l: [(k * (0.094 + 0.03 * math.sin(min(1, u * 2.2) * math.pi)) * (1 - u ** 3.0) + 0.002, -l * u) for u in (q / 14 for q in range(15))]
outer = cone("plume_outer", prof(0.95, ln), glow("plume_o", (1.0, 0.26, 0.05), 4.2 * Lp, ln, 2.0, 1.4))
inner = cone("plume_inner", prof(0.55, ln * 0.62), glow("plume_i", (1.0, 0.50, 0.15), 11.0 * Lp, ln * 0.62, 1.3, 1.0))
for s in ("UL", "UR", "LL", "LR"):
    e = scene.objects[f"socket_thruster_{s}"]
    M = e.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
    for me in (outer, inner):
        o = add(f"fx_{s}", me)
        o.matrix_world = M
        o.visible_shadow = False
    li = bpy.data.lights.new(f"thr_{s}", "POINT")
    li.energy, li.color, li.shadow_soft_size = 42 * Lp, (1.0, 0.52, 0.2), 0.12
    lo = bpy.data.objects.new(f"thr_{s}", li)
    coll.objects.link(lo)
    lo.location = M @ Vector((0, 0, -0.34))

# Lantern light and beam.
lens = scene.objects["socket_lens"].evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
fwd = (lens.to_3x3() @ Vector((0, -1, 0))).normalized()
bl = 30.0
beam = cone("beam", [(0.07 + 3.1 * u, -bl * u) for u in (k / 10 for k in range(11))], glow("beam_m", (1.0, 0.74, 0.42), 0.22 * LV["lens"], bl, 2.2, 2.4))
bo = add("beam", beam)
bo.matrix_world = Matrix.Translation(lens.translation + fwd * 0.02) @ Vector((0, 0, -1)).rotation_difference(fwd).to_matrix().to_4x4()
bo.visible_shadow = False
sp = bpy.data.lights.new("lantern", "POINT")
sp.energy, sp.color, sp.shadow_soft_size = 16 * LV["lens"], (1, 0.7, 0.38), 0.07
so = bpy.data.objects.new("lantern", sp)
coll.objects.link(so)
so.location = lens.translation + fwd * 0.22

# Sea, the dark tower and one lit beacon.
sea = bpy.data.meshes.new("sea")
sea.from_pydata([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [], [(0, 1, 2, 3)])
sm = mat("sea", (0.004, 0.016, 0.022), 0.10)
nt = sm.node_tree
tc, mp, n1, n2, ad, bp = (nt.nodes.new(x) for x in ("ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeTexNoise", "ShaderNodeMath", "ShaderNodeBump"))
mp.inputs["Scale"].default_value = (0.45, 1.25, 1)
n1.inputs["Scale"].default_value, n1.inputs["Detail"].default_value = 0.35, 6
n2.inputs["Scale"].default_value, n2.inputs["Detail"].default_value = 1.6, 4
bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 1.0, 1.1
nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
for n in (n1, n2):
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
nt.links.new(n1.outputs[0], ad.inputs[0]); nt.links.new(n2.outputs[0], ad.inputs[1])
nt.links.new(ad.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], principled(sm).inputs["Normal"])
sea.materials.append(sm)
add("sea", sea, (0, 0, -1.35))
for n, c, rg, me in (("t_ivory", (0.62, 0.57, 0.47), 0.6, 0), ("t_red", (0.42, 0.05, 0.03), 0.6, 0), ("t_iron", (0.012, 0.014, 0.016), 0.5, 0.6), ("t_roof", (0.06, 0.20, 0.17), 0.5, 0.3), ("t_rock", (0.035, 0.032, 0.030), 0.9, 0)):
    mat(n, c, rg, me)
MT = ["t_ivory", "t_red", "t_iron", "t_roof", "t_rock"]
G.QUALITY = G.QUALITY_LARGE = 1.0
body = G.lathe([(2.05 - 0.72 * (u ** 0.85), 13 * u) for u in (k / 40 for k in range(41))], 64, shear=0.33, exact=True, mats=lambda i, j, f, z: "t_red" if (j % 32) < 12 else "t_ivory")
body.merge(G.lathe([(0, 12.7), (1.3, 12.7), (1.95, 13.05), (1.95, 13.25), (0, 13.25)], 40, "t_iron"), G.lathe([(0, 13.2), (1.0, 13.2), (1.0, 15.2), (0, 15.2)], 24, "t_iron"),
           G.lathe([(0, 15.1), (1.36, 15.1), (1.36, 15.24), (1.0, 15.5), (0.55, 16.0), (0.30, 16.4), (0.36, 16.55), (0.2, 16.8), (0, 16.85)], 32, "t_roof"), G.torus(1.9, 0.04, 40, 6, "t_iron", z=13.95))
for k in range(20):
    a = G.TAU * k / 20
    body.merge(G.tube([(1.88 * math.cos(a), 1.88 * math.sin(a), 13.2), (1.88 * math.cos(a), 1.88 * math.sin(a), 13.95)], 0.03, 6, "t_iron"))
body.merge(G.lathe([(0, -2.0), (5.6, -2.0), (4.6, -0.8), (3.5, 0.1), (2.6, 0.25), (0, 0.25)], 40, "t_rock"))
add("tower", G.to_mesh(body, "tower", MT), (-27.0, 35.0, 0.0))

# Sky: a dusk gradient with a warm side.
wd = bpy.data.worlds.new("dusk")
wd.use_nodes = True
scene.world = wd
nt = wd.node_tree
nt.nodes.clear()
N = lambda t: nt.nodes.new(t)
out, bg, tc, sep, rz, dp, rs, mx, gl, ad2 = N("ShaderNodeOutputWorld"), N("ShaderNodeBackground"), N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeValToRGB"), N("ShaderNodeVectorMath"), N("ShaderNodeValToRGB"), N("ShaderNodeMix"), N("ShaderNodeMath"), N("ShaderNodeMix")
dp.operation = "DOT_PRODUCT"
dp.inputs[1].default_value = Vector((-0.80, 0.58, 0.02)).normalized()


def ramp(node, stops):
    el = node.color_ramp.elements
    while len(el) < len(stops):
        el.new(0.5)
    for e, (p, c) in zip(el, stops):
        e.position, e.color = p, (*c, 1)


ramp(rz, [(0.0, (0.040, 0.072, 0.120)), (0.10, (0.024, 0.048, 0.100)), (0.40, (0.008, 0.018, 0.050)), (1.0, (0.004, 0.009, 0.028))])
ramp(rs, [(0.0, (0.80, 0.24, 0.06)), (0.035, (0.36, 0.105, 0.065)), (0.13, (0.075, 0.046, 0.085)), (0.42, (0.008, 0.014, 0.042))])
L = nt.links.new
L(tc.outputs["Generated"], sep.inputs[0]); L(tc.outputs["Generated"], dp.inputs[0])
L(sep.outputs["Z"], rz.inputs[0]); L(sep.outputs["Z"], rs.inputs[0])
gl.operation = "POWER"
gl.use_clamp = True
gl.inputs[1].default_value = 3.2
L(dp.outputs["Value"], gl.inputs[0])
mx.data_type = "RGBA"
fac = next(s for s in mx.inputs if s.name == "Factor" and s.type == "VALUE")
a_, b_ = (next(s for s in mx.inputs if s.name == k and s.type == "RGBA") for k in ("A", "B"))
L(gl.outputs[0], fac); L(rz.outputs[0], a_); L(rs.outputs[0], b_)
L(next(s for s in mx.outputs if s.type == "RGBA"), bg.inputs[0])
bg.inputs[1].default_value = 1.0
L(bg.outputs[0], out.inputs[0])


def area(loc, tgt, e, size, col):
    li = bpy.data.lights.new("area", "AREA")
    li.energy, li.size, li.color = e, size, col
    o = bpy.data.objects.new("area", li)
    coll.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


root_z = arm.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones["root"].matrix.translation.z
mid = Vector((0, 0, root_z + 1.1))
area(mid + Vector((-3.6, -2.2, 2.4)), mid, 420, 1.3, (1.0, 0.62, 0.34))
area(mid + Vector((3.2, 2.6, 2.4)), mid, 300, 1.0, (0.42, 0.64, 1.0))
area(mid + Vector((2.6, -4.0, 0.8)), mid, 30, 2.5, (0.50, 0.68, 1.0))

cam = bpy.data.cameras.new("hero")
co = bpy.data.objects.new("hero", cam)
coll.objects.link(co)
scene.camera = co
co.location = mid + Vector((1.95, -4.15, -0.62))
tgt = mid + Vector((0.12, 0, -0.10))
co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
cam.lens = 38
cam.dof.use_dof = True
cam.dof.focus_distance = (lens.translation - co.location).length
cam.dof.aperture_fstop = 2.8

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.02
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.max_bounces, scene.cycles.transparent_max_bounces = 6, 24
scene.cycles.seed = 9
scene.cycles.sample_clamp_indirect = 6.0
scene.render.resolution_x, scene.render.resolution_y = W, H
for name in [n for n in dir(scene.render) if n.startswith("use_stamp")]:  # no file path in the picture's metadata
    setattr(scene.render, name, False)
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 88
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - High Contrast"
scene.view_settings.exposure = 0.35

# Glare in the compositor, the offline cousin of the runtime bloom.
glare = False
try:
    ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl, gn, go = ng.nodes.new("CompositorNodeRLayers"), ng.nodes.new("CompositorNodeGlare"), ng.nodes.new("NodeGroupOutput")
    for k, v in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 1.6), ("Strength", 0.16), ("Size", 0.5), ("Saturation", 1.0)):
        if k in gn.inputs:
            gn.inputs[k].default_value = v
    ng.links.new(rl.outputs["Image"], gn.inputs["Image"])
    ng.links.new(gn.outputs["Image"], go.inputs[0])
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    glare = True
except Exception as e:  # noqa: BLE001
    print("glare unavailable", e)

OUT.parent.mkdir(parents=True, exist_ok=True)
scene.render.filepath = str(OUT)
t0 = time.time()
bpy.ops.render.render(write_still=True)
res = {"seconds": round(time.time() - t0, 2), "samples": SAMPLES, "size": [W, H], "clip": CLIP, "frame": FRAME, "engine": "CYCLES", "device": "CPU", "denoiser": "OpenImageDenoise",
       "blender": bpy.app.version_string, "build": bpy.app.build_hash.decode(), "levels": {k: round(v, 4) for k, v in LV.items()}, "glare": glare, "seed": 9, "view": "AgX - High Contrast"}
OUT.with_suffix(".json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
print("HERO", json.dumps(res))

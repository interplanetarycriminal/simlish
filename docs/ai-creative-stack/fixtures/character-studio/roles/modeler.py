"""Modeler: geometry, materials, pivots and named attachment points for Skerry Vane.

  blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python roles/modeler.py

Writes only handoff/modeler/. Everything is built through the data API from profiles in this file.
Handoff: model.blend (parts at the bind pose, one object per part, origin at its pivot) and handoff.json
(parts, groups, pivots, attachment points, dimensions, triangle and texture counts).
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from lib import geo as G  # noqa: E402
from lib.common import HANDOFF, bible, r, rel, sha256, srgb_to_linear, write_json  # noqa: E402
from lib.geo import TAU, Geo, ball, fillet, lathe, place, ring, rounded_box, shell, to_mesh, torus, tube  # noqa: E402

OUT = HANDOFF / "modeler"
BIBLE = bible()
PAL = {k: srgb_to_linear(v) for k, v in BIBLE["palette_srgb"].items()}
RNG = np.random.default_rng(9)
D = math.radians

# ------------------------------------------------------------------ pivots (bind pose, meters)
DZ = -0.08  # the upper body sits this much lower than the design drawings, for a stouter toy proportion
HK = 1.13   # lantern head scale about the head pivot
PIV = {
    "root": (0, 0, 0), "hips": (0, 0, 0.80 + DZ), "spine": (0, 0.0, 0.90 + DZ), "chest": (0, 0.0, 1.00 + DZ),
    "neck": (0, 0.01, 1.355 + DZ), "head": (0, 0.01, 1.415 + DZ), "shutter": (0, 0.01, 1.65 + DZ), "vane": (0, 0.01, 2.02 + DZ),
    "clavicle_L": (0.12, 0.02, 1.24 + DZ), "shoulder_L": (0.335, 0.02, 1.235 + DZ), "elbow_L": (0.468, 0.03, 1.047 + DZ),
    "wrist_L": (0.584, -0.008, 0.871 + DZ), "knuckle_L": (0.634, -0.024, 0.793 + DZ), "hand_end_L": (0.678, -0.037, 0.723 + DZ),
    "hip_L": (0.135, 0.0, 0.70), "knee_L": (0.172, -0.02, 0.445), "ankle_L": (0.192, 0.015, 0.235), "toe_L": (0.192, -0.18, 0.05),
    "yoke_UL": (0.12, 0.31, 1.27 + DZ), "pod_UL": (0.56, 0.415, 1.44 + DZ), "yoke_LL": (0.12, 0.31, 1.05 + DZ), "pod_LL": (0.51, 0.425, 0.85 + DZ),
}
for k, v in list(PIV.items()):
    if k.endswith("L"):
        PIV[k[:-1] + "R"] = (-v[0], v[1], v[2])

MATS = ["ivory", "petrol", "vermilion", "brass", "verdigris", "rubber", "rope", "lens", "lens_prism", "ember", "soot"]


# ------------------------------------------------------------------ textures: periodic noise, so they tile
def noise(n, scale, seed):
    """Tileable band-limited noise in [0, 1]: white noise shaped in the frequency domain."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None, :] ** 2
    h = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * np.exp(-f * (scale ** 2) * 20)))
    h = (h - h.mean()) / h.std()
    return np.clip(0.5 + h * 0.18, 0, 1)


def normal_from(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return (n / np.linalg.norm(n, axis=-1, keepdims=True)) * 0.5 + 0.5


def image(name, rgb, data=False):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    px = np.ones((n, n, 4), np.float32)
    px[..., :3] = rgb
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()
    return img


def textures():
    n = 512
    mottle = noise(n, 26, 1) * 0.6 + noise(n, 7, 2) * 0.4
    alb = 1.0 - 0.075 * (1 - mottle)
    yy, xx = np.mgrid[0:n, 0:n]
    for _ in range(260):  # glaze pinholes
        cx, cy, rad = RNG.uniform(0, n), RNG.uniform(0, n), RNG.uniform(0.6, 1.5)
        d = np.hypot((xx - cx + n / 2) % n - n / 2, (yy - cy + n / 2) % n - n / 2)
        alb = np.where(d < rad, alb * RNG.uniform(0.72, 0.9), alb)
    en_a = np.repeat(alb[..., None], 3, -1)
    smudge = noise(n, 40, 3)
    en_orm = np.stack([np.ones((n, n)), np.clip(0.22 + 0.22 * smudge + 0.05 * noise(n, 3, 4), 0, 1), np.zeros((n, n))], -1)
    streak = np.real(np.fft.ifft2(np.fft.fft2(np.random.default_rng(5).standard_normal((n, n)))
                                  * np.exp(-((np.fft.fftfreq(n)[None, :] * 60) ** 2 + (np.fft.fftfreq(n)[:, None] * 3) ** 2))))
    streak = np.clip(0.5 + 0.18 * (streak - streak.mean()) / streak.std(), 0, 1)
    br_orm = np.stack([np.ones((n, n)), np.clip(0.20 + 0.16 * streak + 0.22 * noise(n, 22, 6), 0, 1), np.ones((n, n))], -1)
    pat = np.clip((noise(n, 18, 7) - 0.44) * 4.2, 0, 1)
    fine = noise(n, 4, 8)
    verd, dark = np.array([0.37, 0.66, 0.59]), np.array([0.29, 0.54, 0.50])
    cu_a = dark + (verd - dark) * np.clip(pat * 0.75 + fine * 0.4, 0, 1)[..., None]
    cu_orm = np.stack([np.ones((n, n)), np.clip(0.42 + 0.28 * pat, 0, 1), np.clip(0.75 - 0.6 * pat, 0, 1)], -1)
    m = 256
    yy, xx = np.mgrid[0:m, 0:m] / m * TAU
    weave = np.sin(xx * 24) * np.sin(yy * 24) * 0.5 + 0.5
    ham = noise(m, 9, 9)
    return {
        "enamel_albedo": image("enamel_albedo", en_a), "enamel_orm": image("enamel_orm", en_orm, True),
        "brass_orm": image("brass_orm", br_orm, True), "hammer_normal": image("hammer_normal", normal_from(ham, 2.2), True),
        "verdigris_albedo": image("verdigris_albedo", cu_a), "verdigris_orm": image("verdigris_orm", cu_orm, True),
        "weave_normal": image("weave_normal", normal_from(weave, 1.1), True),
    }


# ------------------------------------------------------------------ materials
def material(name, base, rough=0.5, metal=0.0, tex=None, orm=None, normal=None, nstr=1.0, coat=0.0, emis=None, estr=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.12
    if emis:
        b.inputs["Emission Color"].default_value = (*emis, 1)
        b.inputs["Emission Strength"].default_value = estr

    def img(i):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = i
        return t
    if tex:
        t = img(tex)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["A"].default_value = (*base, 1)
        a = next(s for s in mix.inputs if s.name == "A" and s.type == "RGBA")
        bb = next(s for s in mix.inputs if s.name == "B" and s.type == "RGBA")
        a.default_value = (*base, 1)
        nt.links.new(t.outputs["Color"], bb)
        nt.links.new(next(s for s in mix.outputs if s.type == "RGBA"), b.inputs["Base Color"])
    if orm:
        t = img(orm)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
    if normal:
        t = img(normal)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstr
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def materials(T):
    en = dict(tex=T["enamel_albedo"], orm=T["enamel_orm"], coat=0.6)
    material("ivory", PAL["ivory"], **en)
    material("petrol", PAL["petrol"], **en)
    material("vermilion", PAL["vermilion"], **en)
    material("brass", PAL["brass"], orm=T["brass_orm"], normal=T["hammer_normal"], nstr=0.35)
    material("verdigris", (1, 1, 1), tex=T["verdigris_albedo"], orm=T["verdigris_orm"], normal=T["hammer_normal"], nstr=0.6)
    material("rubber", PAL["rubber"], rough=0.62, normal=T["weave_normal"], nstr=0.6)
    material("rope", PAL["rope"], rough=0.85, normal=T["weave_normal"], nstr=1.0)
    material("lens", (0.9, 0.5, 0.15), rough=0.08, coat=1.0, emis=PAL["lens"], estr=6.0)
    material("lens_prism", (0.55, 0.28, 0.07), rough=0.12, coat=1.0, emis=PAL["lens"], estr=1.6)
    material("ember", (0.10, 0.03, 0.01), rough=0.5, emis=PAL["ember"], estr=4.0)
    material("soot", (0.018, 0.016, 0.016), rough=0.55, metal=0.6)


# ------------------------------------------------------------------ parts
PARTS = []


def part(name, g, group, cls, pivot=None, mesh=None):
    """cls: armor (checked for clearance), undersuit, mechanism, lens, cloth."""
    piv = Vector(PIV[pivot or group])
    if mesh is None:
        g = g.copy().move(*(-piv))
        mesh = to_mesh(g, name, MATS)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = piv
    ob["group"], ob["part_class"] = group, cls
    PARTS.append(ob)
    return ob


def mirror(g):
    return g.copy().xform(Matrix.Scale(-1, 4, (1, 0, 0)))


def both(name, g, group, cls, pivot=None):
    part(f"{name}_L", g, f"{group}_L", cls, (pivot or group) + "_L")
    part(f"{name}_R", mirror(g), f"{group}_R", cls, (pivot or group) + "_R")


def along(g, a, b):
    """Place a part built on local Z so that z = 0 is at a and +Z points to b."""
    return place(g, Vector(b) - Vector(a), a)


def facing(g, at, pitch=0.0):
    """Local x -> +X, local y -> up, local z -> out of the front (-Y); pitch tilts the face up."""
    M = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()
    return g.xform(Matrix.Translation(at) @ Matrix.Rotation(pitch, 4, "X") @ M)


def studs(positions, normals, rad, mat="brass"):
    g = Geo()
    for p, n in zip(positions, normals):
        g.merge(place(lathe([(0, -rad * 0.4), (rad, -rad * 0.4), (rad, 0), (rad * 0.72, rad * 0.5), (0, rad * 0.72)], 8, mat), n, p))
    return g


def head():
    hx, hy = 0.0, 0.01
    P0 = Vector((0, 0.01, 1.42))
    M = Matrix.Translation((0, 0, DZ)) @ Matrix.Translation(P0) @ Matrix.Scale(HK, 4) @ Matrix.Translation(-P0)
    # Lantern base: an ivory dish with a brass waist band.
    dish = lathe(fillet([(0, 1.435), (0.085, 1.435), (0.112, 1.452), (0.196, 1.492), (0.202, 1.520), (0.186, 1.532), (0, 1.532)],
                        [0, .004, .02, .012, .006, .004, 0], 3), 40, mats=lambda i, j, f, z: "vermilion" if 1.489 < z < 1.5205 else "ivory")
    dish.merge(torus(0.1985, 0.0068, 40, 6, "brass", z=1.4895), torus(0.1965, 0.0055, 40, 6, "brass", z=1.5265))
    dish.merge(studs([(0.163 * math.cos(a), 0.163 * math.sin(a), 1.4715) for a in (TAU * k / 10 for k in range(10))],
                     [(0.45 * math.cos(a), 0.45 * math.sin(a), -0.9) for a in (TAU * k / 10 for k in range(10))], 0.0085))
    part("helm_dish", dish.move(hx, hy, 0).xform(M), "head", "armor")
    # Drum lens: stacked prism rings, brighter central belt.
    prof, z0, z1 = [(0, 1.528)], 1.530, 1.728
    rings = 9
    for k in range(rings):
        a, b = z0 + (z1 - z0) * k / rings, z0 + (z1 - z0) * (k + 1) / rings
        out = 0.131 - 0.010 * abs((k - (rings - 1) / 2) / ((rings - 1) / 2)) ** 2
        up = k >= rings / 2
        prof += [(out - (0.011 if up else 0.0), a + 0.001), (out - (0.0 if up else 0.011), b - 0.001)]
    prof.append((0, 1.730))
    lensg = lathe(prof, 40, mats=lambda i, j, f, z: "lens" if 1.586 < z < 1.672 else "lens_prism")
    part("helm_lens", lensg.move(hx, hy, 0).xform(M), "head", "lens")
    # Bullseye: concentric domed prisms on the front, in a brass ring.
    be, rr = [(0, 0.0)], 0.074
    for k, (ra, rb, h) in enumerate(((0.072, 0.060, 0.010), (0.059, 0.047, 0.016), (0.046, 0.034, 0.021))):
        be += [(ra, h * 0.45), (rb, h)]
    be += [(0.033, 0.018), (0.027, 0.027), (0.016, 0.033), (0, 0.035)]
    bull = lathe([(0, -0.02), (rr, -0.02)] + be[1:], 28, mats=lambda i, j, f, z: "lens" if z > 0.004 else "lens_prism")
    bring = ring([(0.0775, -0.022), (0.0775, 0.012)], 0.009, 32, "brass")
    eye_at = (hx, hy - 0.124, 1.629)
    part("helm_bullseye", facing(bull, eye_at).xform(M), "head", "lens")
    part("helm_bullseye_ring", facing(bring, eye_at).xform(M), "head", "armor")
    # Back housing: ivory, with rivets on its edges.
    hs = shell([(0.150, 1.534), (0.153, 1.63), (0.150, 1.722)], 0.014, D(22), D(158), 18, "ivory")
    for a in (D(27), D(153)):
        hs.merge(studs([(0.160 * math.cos(a), 0.160 * math.sin(a), z) for z in (1.555, 1.60, 1.645, 1.69)], [(math.cos(a), math.sin(a), 0)] * 4, 0.0062))
    part("helm_housing", hs.move(hx, hy, 0).xform(M), "head", "armor")
    # Astragals: the diagonal glazing bars of a lantern room, crossing at each side of the bullseye.
    bars = Geo()
    for sgn in (1, -1):
        c = D(-90) + sgn * D(58)
        for s in (1, -1):
            pts = [(0.1425 * math.cos(c + s * D(17) * (2 * u - 1)), 0.1425 * math.sin(c + s * D(17) * (2 * u - 1)), 1.534 + 0.19 * u) for u in (k / 8 for k in range(9))]
            bars.merge(tube(pts, 0.0062, 6, "brass"))
    part("helm_astragals", bars.move(hx, hy, 0).xform(M), "head", "armor")
    # Roof: verdigris ogee cone with eight standing seams, brass gutter, vent ball.
    line = [(0.0, 1.735), (0.150, 1.732), (0.206, 1.722), (0.216, 1.733), (0.205, 1.747), (0.165, 1.764), (0.128, 1.790), (0.098, 1.826), (0.074, 1.862), (0.060, 1.884), (0.046, 1.892), (0, 1.892)]
    roof = lathe(fillet(line, [0, 0, .004, .006, .01, .03, .03, .03, .03, .008, .004, 0], 2), 40, "verdigris")
    seam_line = [(0.207, 1.749), (0.165, 1.766), (0.128, 1.792), (0.098, 1.828), (0.074, 1.864), (0.061, 1.886)]
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        roof.merge(tube([(q * math.cos(a), q * math.sin(a), z + 0.001) for q, z in seam_line], 0.0056, 5, "verdigris"))
    roof.merge(torus(0.214, 0.0072, 40, 6, "brass", z=1.7315))
    roof.merge(lathe(fillet([(0, 1.886), (0.052, 1.886), (0.052, 1.898), (0.030, 1.904), (0.028, 1.916), (0.040, 1.926), (0.044, 1.942), (0.036, 1.958), (0.016, 1.968), (0.0085, 1.975), (0.0075, 2.066), (0, 2.072)],
                            [0, .003, .003, .004, .004, .006, .01, .01, .006, .003, .001, 0], 2), 20, "brass"))
    part("helm_roof", roof.move(hx, hy, 0).xform(M), "head", "armor")
    # Shutters: two curved plates that slide around the drum like a signal lamp. Bind pose: open.
    sh = shell([(0.178, 1.5425), (0.1805, 1.63), (0.178, 1.716)], 0.0085, D(-6), D(66), 12, "petrol")
    sh.merge(shell([(0.178, 1.5425), (0.1805, 1.63), (0.178, 1.716)], 0.0125, D(-8), D(-3), 2, "brass"))
    for k in range(3):
        z = 1.585 + 0.045 * k
        sh.merge(shell([(0.1845, z), (0.1845, z + 0.010)], 0.005, D(8), D(56), 8, "vermilion" if k == 1 else "brass"))
    g = sh.move(hx, hy, 0).xform(M)
    part("shutter_L", g, "shutter_L", "armor", "shutter")
    part("shutter_R", mirror(g), "shutter_R", "armor", "shutter")
    # Neck bellows.
    nb = lathe(fillet([(0, 1.335), (0.085, 1.335), (0.078, 1.352), (0.088, 1.366), (0.076, 1.382), (0.086, 1.398), (0.074, 1.414), (0.082, 1.428), (0.07, 1.442), (0, 1.442)], 0.006, 2), 20, "rubber")
    part("neck_bellows", nb.move(hx, hy, DZ), "neck", "undersuit")


def vane():
    """Swallow-tailed pennant: a closed thin sheet streaming back (+Y) from the roof rod."""
    x, y0, z = PIV["vane"]
    L, nx, t = 0.66, 22, 0.0022
    g = Geo()
    verts, faces, mats, uvs = [], [], [], []
    rows = []
    for k in range(nx + 1):
        u = k / nx
        half = 0.066 * (1 - 0.42 * u)
        notch = max(0.0, (u - 0.72) / 0.28)
        zs = [half, half * 0.36, notch * half * 0.36 if notch else half * 0.0, -(notch * half * 0.36) if notch else -half * 0.0, -half * 0.36, -half]
        rows.append((y0 + 0.006 + L * u, zs))
    zc = z + 0.062
    for sgn in (1, -1):
        for yy, zs in rows:
            for q in zs:
                verts.append((sgn * t / 2, yy, zc + q))
    W = 6
    off = (nx + 1) * W

    def idx(s, k, j):
        return (0 if s > 0 else off) + k * W + j
    for k in range(nx):
        for j in (0, 1, 3, 4):
            for s in (1, -1):
                q = (idx(s, k, j), idx(s, k + 1, j), idx(s, k + 1, j + 1), idx(s, k, j + 1))
                faces.append(q if s < 0 else q[::-1])
                mats.append("ivory" if j in (1, 3) else "vermilion")
                uvs.append([(0, 0), (1, 0), (1, 1), (0, 1)])
        for j, flip in ((0, False), (2, True), (3, False), (5, True)):
            if j in (2, 3) and k < int(nx * 0.72):
                continue
            q = (idx(1, k, j), idx(-1, k, j), idx(-1, k + 1, j), idx(1, k + 1, j))
            faces.append(q[::-1] if flip else q)
            mats.append("vermilion")
            uvs.append([(0, 0), (1, 0), (1, 1), (0, 1)])
    for k, flip in ((0, True), (nx, False)):
        for j in ((0, 1, 3, 4)):
            q = (idx(1, k, j), idx(-1, k, j), idx(-1, k, j + 1), idx(1, k, j + 1))
            faces.append(q[::-1] if flip else q)
            mats.append("vermilion")
            uvs.append([(0, 0), (1, 0), (1, 1), (0, 1)])
    g.add(verts, faces, mats, uvs)
    part("vane_pennant", g, "vane", "cloth")


def torso():
    # Chest: a lighthouse tower with one painted spiral band.
    prof = fillet([(0, 0.968), (0.118, 0.968), (0.152, 0.985), (0.170, 1.05), (0.196, 1.16), (0.202, 1.225), (0.190, 1.30), (0.150, 1.338), (0.100, 1.350), (0, 1.350)],
                  [0, .012, .03, .05, .06, .06, .05, .03, .02, 0], 3)
    seg = 40
    chest = lathe(prof, seg, sx=1.10, sy=0.99, n=2.35, shear=4.6, phase=D(148), exact=True,
                  mats=lambda i, j, f, z: "petrol" if z < 1.003 else ("vermilion" if (j % 20) < 5 and 1.003 < z < 1.31 else "ivory"))
    chest.merge(torus(0.1585, 0.0075, 40, 6, "brass", sx=1.115, sy=1.005, z=1.0025))
    part("chest_tower", chest.move(0, 0, DZ), "chest", "armor")
    # Emblem: the numeral IX on a petrol boss.
    em = lathe(fillet([(0, -0.030), (0.060, -0.030), (0.060, 0.004), (0.054, 0.010), (0, 0.010)], [0, 0, .003, .003, 0], 2), 32, "petrol")
    em.merge(torus(0.0615, 0.0065, 32, 6, "brass", z=0.004))
    em.merge(rounded_box(0.0105, 0.058, 0.010, 0.003, "ivory").move(-0.026, 0, 0.013))
    for a in (D(27), D(-27)):
        em.merge(rounded_box(0.0105, 0.066, 0.010, 0.003, "ivory").xform(Matrix.Rotation(a, 4, "Z")).move(0.013, 0, 0.013 + (0.0006 if a > 0 else 0)))
    part("chest_emblem", facing(em.xform(Matrix.Scale(1.18, 4)), (0.0, -0.196, 1.196 + DZ), D(-5)), "chest", "armor")
    # Gallery: deck, posts and rail around the neck.
    gal = lathe(fillet([(0, 1.340), (0.10, 1.340), (0.150, 1.350), (0.226, 1.352), (0.234, 1.361), (0.228, 1.371), (0.12, 1.373), (0, 1.373)], [0, .01, .02, .004, .004, .004, .01, 0], 2), 40,
                mats=lambda i, j, f, z: "ivory")
    gal.merge(torus(0.2335, 0.0062, 40, 6, "brass", z=1.361))
    for k in range(16):
        a = TAU * (k + 0.5) / 16
        gal.merge(tube([(0.222 * math.cos(a), 0.222 * math.sin(a), 1.368), (0.222 * math.cos(a), 0.222 * math.sin(a), 1.428)], 0.0046, 5, "brass"))
    gal.merge(torus(0.222, 0.0068, 40, 6, "brass", z=1.431), torus(0.222, 0.0036, 40, 5, "brass", z=1.400))
    part("gallery", gal.xform(Matrix.Diagonal((1.12, 1.12, 1, 1))).move(0, 0.01, DZ), "chest", "armor")
    # Shoulder stubs (undersuit).
    for s in (1, -1):
        part(f"shoulder_stub_{'L' if s > 0 else 'R'}", tube([(s * 0.14, 0.02, 1.215 + DZ), (s * 0.25, 0.02, 1.232 + DZ), (s * 0.325, 0.02, 1.24 + DZ)], 0.056, 12, "rubber", radii=[0.066, 0.060, 0.056]), "chest", "undersuit")
    # Waist bellows.
    wb = lathe(fillet([(0, 0.868), (0.140, 0.868), (0.128, 0.885), (0.146, 0.902), (0.129, 0.918), (0.147, 0.936), (0.130, 0.952), (0.142, 0.968), (0.12, 0.984), (0, 0.984)], 0.008, 2), 28, "rubber", sx=1.1, sy=0.95)
    part("waist_bellows", wb.move(0, 0, DZ), "spine", "undersuit")
    # Pelvis: narrow keel between the legs, flaring into a belt.
    pel = lathe(fillet([(0, 0.742), (0.030, 0.742), (0.044, 0.758), (0.052, 0.800), (0.066, 0.832), (0.150, 0.852), (0.182, 0.872), (0.182, 0.898), (0.160, 0.906), (0, 0.906)], [0, .01, .014, .02, .02, .02, .010, .006, .006, 0], 3), 40,
                sx=1.14, sy=0.98, n=2.2, mats=lambda i, j, f, z: "vermilion" if 0.872 < z < 0.8985 else "petrol")
    pel.merge(torus(0.184, 0.0075, 40, 6, "brass", 1.14, 0.98, z=0.8705), torus(0.182, 0.0062, 40, 6, "brass", 1.14, 0.98, z=0.900))
    part("pelvis", pel.move(0, 0, DZ), "hips", "armor")
    plates = Geo()
    for c, half, rr in ((D(-90), D(9), 0.0), (D(90), D(9), 0.0)):
        plates.merge(shell([(0.186 + rr, 0.752), (0.189, 0.80), (0.186, 0.868)], 0.012, c - half, c + half, 5, "ivory", 1.0, 1.0))
        plates.merge(shell([(0.1875 + rr, 0.746), (0.1875 + rr, 0.760)], 0.016, c - half * 1.06, c + half * 1.06, 5, "brass", 1.0, 1.0))
    part("tasset_center", plates.move(0, 0, DZ), "hips", "armor")
    side = Geo()
    for c in (0, math.pi):
        side.merge(shell([(0.292, 0.722), (0.282, 0.79), (0.240, 0.850), (0.207, 0.872)], 0.012, c - D(24), c + D(24), 8, "ivory", 1.0, 0.95,
                         mats=lambda i, k, f, z: "petrol" if z > 0.81 else "ivory"))
        side.merge(shell([(0.294, 0.714), (0.2935, 0.730)], 0.016, c - D(25), c + D(25), 8, "brass", 1.0, 0.95))
    part("tasset_side", side.move(0, 0, DZ), "hips", "armor")


def legs():
    hip, knee, ank = (Vector(PIV[k]) for k in ("hip_L", "knee_L", "ankle_L"))
    both("hip_ball", ball(0.072, "rubber", 16, 8).move(*hip), "thigh", "undersuit", "hip")
    Lt = (hip - knee).length
    th = tube([hip, hip.lerp(knee, 0.5), knee], 0.07, 14, "rubber", radii=[0.070, 0.068, 0.060])
    both("thigh_core", th, "thigh", "undersuit", "hip")
    # Local z from the knee up to the hip.
    cu = ring([(0.082, 0.106), (0.092, 0.150), (0.097, 0.204)], 0.015, 28, mats=lambda i, k, f, z: "petrol" if z > 0.155 else "ivory")
    cu.merge(torus(0.0825, 0.0088, 28, 6, "brass", z=0.104), torus(0.098, 0.0080, 28, 6, "brass", z=0.206), torus(0.0995, 0.0045, 28, 5, "brass", z=0.150))
    both("cuisse", along(cu, knee, hip), "thigh", "armor", "hip")
    both("knee_ball", ball(0.062, "rubber", 16, 8).move(*knee), "shin", "undersuit", "knee")
    both("shin_core", tube([knee, knee.lerp(ank, 0.5), ank], 0.056, 14, "rubber", radii=[0.058, 0.056, 0.056]), "shin", "undersuit", "knee")
    cap = lathe(fillet([(0, -0.028), (0.052, -0.028), (0.056, -0.018), (0.045, 0.014), (0.020, 0.030), (0, 0.031)], [0, .003, .004, .012, .01, 0], 3), 24, mats=lambda i, j, f, z: "brass" if z > 0.0155 else "petrol")
    both("knee_cap", place(cap, (0, -1, 0.10), knee + Vector((0, -0.058, 0.0))), "shin", "armor", "knee")
    gr = ring([(0.070, 0.060), (0.076, 0.092), (0.082, 0.124)], 0.015, 28, mats=lambda i, k, f, z: "petrol" if z > 0.088 else "vermilion")
    gr.merge(torus(0.083, 0.0086, 28, 6, "brass", z=0.126), torus(0.0705, 0.0070, 28, 6, "brass", z=0.058), torus(0.0835, 0.0040, 28, 5, "brass", z=0.092))
    both("greave", along(gr, ank, knee), "shin", "armor", "knee")
    # Bell boots.
    bt = lathe(fillet([(0, 0.024), (0.152, 0.024), (0.164, 0.035), (0.161, 0.052), (0.140, 0.090), (0.121, 0.138), (0.112, 0.182), (0.115, 0.206), (0.107, 0.216), (0.090, 0.210), (0.088, 0.185), (0, 0.180)],
                      [0, .006, .008, .012, .04, .05, .04, .006, .006, .006, .004, 0], 3), 36,
               mats=lambda i, j, f, z: "petrol" if 0.160 < z < 0.2075 else "ivory")
    bt.merge(torus(0.163, 0.0098, 36, 6, "brass", z=0.037), torus(0.1150, 0.0078, 28, 6, "brass", z=0.210), torus(0.1315, 0.0064, 32, 5, "brass", z=0.1095))
    bt.merge(lathe(fillet([(0, 0.0), (0.137, 0.0), (0.149, 0.010), (0.149, 0.027), (0, 0.027)], [0, .006, .004, .001, 0], 2), 36, "rubber"))

    def boot_shape(p):
        k = min(1.0, max(0.0, 1 - p.z / 0.25))
        fwd = 0.5 - 0.5 * math.tanh(p.y * 14)
        return Vector((p.x + ank.x, p.y * (1.10 + 0.22 * k * fwd + 0.02 * k) + ank.y - 0.040 * k, p.z))
    both("boot", bt.apply(boot_shape), "foot", "armor", "ankle")
    cuff = lathe(fillet([(0, 0.172), (0.070, 0.172), (0.074, 0.205), (0.064, 0.220), (0.076, 0.236), (0.064, 0.252), (0.073, 0.268), (0.062, 0.284), (0.066, 0.298), (0, 0.300)], 0.006, 2), 18, "rubber")
    both("ankle_bellows", cuff.move(ank.x, ank.y, 0), "shin", "undersuit", "knee")


def arms():
    sh, el, wr, kn, he = (Vector(PIV[k]) for k in ("shoulder_L", "elbow_L", "wrist_L", "knuckle_L", "hand_end_L"))
    both("upper_core", tube([sh, sh.lerp(el, 0.5), el], 0.045, 14, "rubber", radii=[0.058, 0.054, 0.050]), "upper_arm", "undersuit", "shoulder")
    both("elbow_ball", ball(0.053, "rubber", 14, 8).move(*el), "forearm", "undersuit", "elbow")
    rb = ring([(0.060, 0.066), (0.063, 0.090)], 0.010, 22, "ivory")
    rb.merge(torus(0.0605, 0.0066, 22, 6, "brass", z=0.064))
    both("rerebrace", along(rb, el, sh), "upper_arm", "armor", "shoulder")
    # Shoulder bells: lathe along the arm, crown up. Left is larger and carries nine tally studs.
    axis = (sh - el).normalized()

    def bell(k, band):
        g = ring([(0.137 * k, -0.098 * k), (0.126 * k, -0.074 * k), (0.112 * k, -0.026 * k), (0.104 * k, 0.018 * k), (0.086 * k, 0.056 * k), (0.052 * k, 0.078 * k), (0.016 * k, 0.083 * k)], 0.013, 36,
                 mats=lambda i, kk, f, z: band if -0.046 * k < z < 0.004 * k else "ivory")
        g.merge(torus(0.1375 * k, 0.0085, 36, 6, "brass", z=-0.098 * k), torus(0.1175 * k, 0.0052, 36, 5, "brass", z=-0.050 * k), torus(0.1085 * k, 0.0052, 36, 5, "brass", z=0.006 * k))
        g.merge(lathe(fillet([(0, 0.070 * k), (0.034, 0.072 * k), (0.030, 0.092 * k), (0.016, 0.104 * k), (0, 0.106 * k)], [0, .004, .008, .008, 0], 2), 16, "brass"))
        return g
    L = bell(1.03, "vermilion")
    for k in range(9):
        a = D(-62) + D(15.5) * k
        rr = 0.1245
        L.merge(studs([(rr * math.cos(a), rr * math.sin(a), -0.022)], [(math.cos(a), math.sin(a), 0.2)], 0.0082, "ivory"))
    part("shoulder_bell_L", place(L, axis, sh), "clavicle_L", "armor", "clavicle_L")
    R = mirror(place(bell(0.95, "petrol"), axis, sh))
    part("shoulder_bell_R", R, "clavicle_R", "armor", "clavicle_R")
    # Forearms: bell cuff on the left, rope-wrapped on the right.
    ax = (el - wr)
    Lf = ax.length
    both("fore_core", tube([el, el.lerp(wr, 0.5), wr], 0.04, 14, "rubber", radii=[0.050, 0.047, 0.043]), "forearm", "undersuit", "elbow")
    cuff = ring([(0.058, 0.010), (0.065, 0.045), (0.073, 0.085), (0.087, 0.124), (0.094, 0.140)], 0.013, 28, mats=lambda i, k, f, z: "vermilion" if 0.074 < z < 0.100 else "petrol")
    cuff.merge(torus(0.0945, 0.0090, 28, 6, "brass", z=0.142), torus(0.058, 0.0076, 24, 6, "brass", z=0.008))
    part("forearm_bell_L", along(cuff, wr, el), "forearm_L", "armor", "elbow_L")
    rg = ring([(0.058, 0.006), (0.062, 0.05), (0.066, 0.128)], 0.012, 24, "ivory")
    rg.merge(torus(0.0665, 0.0095, 24, 6, "brass", z=0.131), torus(0.058, 0.0074, 24, 6, "brass", z=0.006))
    for k in range(6):
        t = torus(0.0690 + 0.0012 * k, 0.0098, 24, 6, "rope").xform(Matrix.Rotation(D(4), 4, "X")).move(0, 0, 0.026 + 0.0162 * k)
        rg.merge(t)
    part("forearm_rope_R", mirror(along(rg, wr, el)), "forearm_R", "armor", "elbow_R")
    # Hands: palm, back plate, three fingers and a thumb. Local frame: z from wrist to fingertips.
    hand = rounded_box(0.044, 0.084, 0.086, 0.018, "rubber").move(0, 0, 0.046)
    hand.merge(rounded_box(0.016, 0.070, 0.062, 0.007, "ivory").move(0.024, 0, 0.044))
    hand.merge(rounded_box(0.009, 0.058, 0.014, 0.004, "brass").move(0.031, 0, 0.062))
    hand.merge(tube([(0.002, -0.034, 0.018), (-0.010, -0.062, 0.044), (-0.020, -0.068, 0.076)], 0.0155, 8, "rubber", radii=[0.019, 0.017, 0.0135]))
    hand.merge(ball(0.042, "rubber", 12, 6).move(0, 0, 0.002))
    hand.xform(Matrix.Scale(1.12, 4))
    both("hand", along(hand, wr, kn), "hand", "undersuit", "wrist")
    fingers = Geo()
    for yy, ll in ((-0.0275, 0.94), (0.0, 1.0), (0.0275, 0.92)):
        fingers.merge(tube([(0.004, yy, -0.004), (-0.004, yy, 0.030 * ll), (-0.020, yy * 0.98, 0.058 * ll), (-0.040, yy * 0.95, 0.074 * ll)], 0.0142, 8, "rubber", radii=[0.0155, 0.0150, 0.0142, 0.0122]))
    fingers.xform(Matrix.Scale(1.14, 4))
    both("fingers", along(fingers, kn, he), "fingers", "undersuit", "knuckle")


def pack():
    g = rounded_box(0.275, 0.130, 0.330, 0.050, "petrol", 3).move(0, 0.262, 1.16)
    for z in (1.055, 1.265):
        g.merge(rounded_box(0.283, 0.138, 0.016, 0.0078, "brass", 1).move(0, 0.262, z))
    g.merge(lathe(fillet([(0, 1.318), (0.075, 1.318), (0.080, 1.330), (0.050, 1.348), (0.028, 1.362), (0, 1.366)], [0, .003, .004, .01, .01, 0], 2), 20, "verdigris").move(0, 0.262, 0))
    part("pack_body", g.move(0, 0, DZ), "chest", "armor")
    # Ember seam: three glow slots on the back of the pack.
    sl = Geo()
    for k in range(3):
        sl.merge(rounded_box(0.100 - 0.018 * k, 0.010, 0.014, 0.004, "ember", 1).move(0, 0.3115, 1.215 - 0.045 * k))
    part("pack_embers", sl.move(0, 0.016, DZ), "chest", "lens")
    cv = rounded_box(0.160, 0.016, 0.170, 0.007, "soot", 2).move(0, 0.306, 1.17)
    part("pack_grille", cv.move(0, 0.016, DZ), "chest", "mechanism")
    # Yoke knuckles on the pack.
    kn = Geo()
    for k in ("yoke_UL", "yoke_UR", "yoke_LL", "yoke_LR"):
        p = Vector(PIV[k])
        kn.merge(place(lathe(fillet([(0, -0.055), (0.034, -0.055), (0.034, 0.030), (0.028, 0.036), (0, 0.036)], [0, 0, .003, .003, 0], 2), 18, "brass"), (0, 1, 0), p))
    part("yoke_knuckles", kn, "chest", "mechanism")
    for side in ("UL", "LL"):
        a, b = Vector(PIV[f"yoke_{side}"]), Vector(PIV[f"pod_{side}"])
        off = Vector((0, 0.058, 0))
        a2 = a + off
        mid = a2.lerp(b, 0.5) + Vector((0, 0.012, 0.018 if side == "UL" else -0.018))
        pts = [a2, a2.lerp(mid, 0.5) + Vector((0, 0.003, 0.006 if side == "UL" else -0.006)), mid, mid.lerp(b, 0.55), b]
        y = tube(pts, 0.02, 10, "petrol", radii=[0.029, 0.026, 0.024, 0.023, 0.021])
        y.merge(place(lathe(fillet([(0, 0.038), (0.034, 0.038), (0.034, 0.072), (0.024, 0.084), (0, 0.085)], [0, .003, .005, .005, 0], 2), 18, "brass"), (0, 1, 0), a))
        dirv = (b - a2).normalized()
        y.merge(place(torus(0.0275, 0.007, 16, 6, "brass"), dirv, a2.lerp(b, 0.36) + Vector((0, 0.010, 0.013 if side == "UL" else -0.013))))
        y.merge(place(torus(0.0250, 0.006, 16, 6, "brass"), dirv, a2.lerp(b, 0.62) + Vector((0, 0.008, 0.012 if side == "UL" else -0.012))))
        part(f"yoke_{side}", y, f"yoke_{side}", "mechanism")
        part(f"yoke_{side[0]}R", mirror(y), f"yoke_{side[0]}R", "mechanism")
    # Pods: one mesh, four instances.
    pod = lathe(fillet([(0, 0.152), (0.010, 0.150), (0.016, 0.134), (0.034, 0.120), (0.062, 0.094), (0.068, 0.084), (0.066, 0.076), (0.064, 0.074), (0.066, -0.018), (0.058, -0.034), (0.050, -0.042), (0.050, -0.054),
                        (0.056, -0.080), (0.070, -0.116), (0.089, -0.146), (0.091, -0.154), (0.084, -0.157), (0.066, -0.124), (0.052, -0.088), (0.044, -0.062), (0, -0.060)],
                       [0, .003, .006, .012, .006, .003, .002, .002, .006, .005, .004, .004, .02, .03, .004, .003, .003, .03, .03, .004, 0], 2), 28,
                mats=lambda i, j, f, z: None)
    fixed = []
    for f in pod.f:
        c = sum((Vector(pod.v[q]) for q in f), Vector()) / len(f)
        rad, z = math.hypot(c.x, c.y), c.z
        if z > 0.0765:
            m = "verdigris" if rad > 0.015 or z < 0.13 else "brass"
        elif z > -0.030:
            m = "ivory"
        elif rad < 0.0445 and z < -0.055:
            m = "ember"
        else:
            m = "brass"
        fixed.append(m)
    pod.m = fixed
    inner = []  # inner wall of the nozzle is soot
    for q, f in enumerate(pod.f):
        c = sum((Vector(pod.v[w]) for w in f), Vector()) / len(f)
        rad, z = math.hypot(c.x, c.y), c.z
        outer_r = np.interp(-z, [0.054, 0.080, 0.116, 0.146, 0.154], [0.050, 0.056, 0.070, 0.089, 0.091])
        if z < -0.062 and rad < outer_r - 0.0045 and pod.m[q] == "brass":
            pod.m[q] = "soot"
    pod.merge(torus(0.0905, 0.0062, 28, 6, "brass", z=-0.154))
    pod.merge(ring([(0.0665, 0.012), (0.0665, 0.052)], 0.006, 28, "vermilion"))
    pod.merge(ball(0.030, "brass", 12, 6).move(0, -0.058, 0.0))
    pod.xform(Matrix.Scale(1.2, 4))
    mesh = to_mesh(pod, "pod", MATS)
    for s in ("UL", "UR", "LL", "LR"):
        part(f"pod_{s}", None, f"pod_{s}", "armor", f"pod_{s}", mesh=mesh)


# ------------------------------------------------------------------ vertex AO
def bake_ao(rays=40):
    """Ray-cast ambient occlusion in the bind pose, stored as a color attribute that glTF carries as COLOR_0."""
    allv, allf = [], []
    for ob in PARTS:
        if ob["part_class"] == "cloth":
            continue
        o = len(allv)
        allv += [ob.location + v.co for v in ob.data.vertices]
        allf += [tuple(o + i for i in p.vertices) for p in ob.data.polygons]
    tree = BVHTree.FromPolygons(allv, allf)
    k = np.arange(rays) + 0.5
    phi, rad = k * math.pi * (3 - math.sqrt(5)), np.sqrt(k / rays)
    local = np.stack([rad * np.cos(phi), rad * np.sin(phi), np.sqrt(1 - rad ** 2)], -1)
    dirs = [Vector(d) for d in local]
    shade_lo, shade_hi = np.array([0.20, 0.17, 0.22]), np.ones(3)
    seen = set()
    for ob in PARTS:
        me = ob.data
        if me.name in seen:
            continue
        seen.add(me.name)
        attr = me.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = attr
        out = np.ones((len(me.vertices), 4), np.float32)
        if ob["part_class"] not in ("lens", "cloth"):
            vis = np.zeros(len(me.vertices))
            for q, v in enumerate(me.vertices):
                n = v.normal
                p = ob.location + v.co + n * 0.0025
                rot = Vector((0, 0, 1)).rotation_difference(n)
                hit = 0.0
                for d in dirs:
                    h = tree.ray_cast(p, rot @ d, 0.30)
                    if h[0] is not None:
                        hit += 1.0 - 0.55 * (h[3] / 0.30)
                vis[q] = 1 - hit / rays
            # One smoothing pass along edges removes ray noise.
            acc, cnt = vis.copy(), np.ones(len(vis))
            for e in me.edges:
                a, b = e.vertices
                acc[a] += vis[b]; acc[b] += vis[a]; cnt[a] += 1; cnt[b] += 1
            vis = acc / cnt
            out[:, :3] = shade_lo + (shade_hi - shade_lo) * np.clip(vis, 0, 1)[:, None] ** 0.9
        attr.data.foreach_set("color", out.ravel())


# ------------------------------------------------------------------ main
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    materials(textures())
    head(); vane(); torso(); legs(); arms(); pack()
    bake_ao()

    # Attachment points: empties with identity rotation; thrust leaves a thruster socket along its local -Z.
    ATT = {f"socket_thruster_{s}": (f"pod_{s}", tuple(Vector(PIV[f"pod_{s}"]) + Vector((0, 0, -0.180)))) for s in ("UL", "UR", "LL", "LR")}
    ATT["socket_lens"] = ("head", (0, -0.18, 1.656 + DZ))
    for s in ("L", "R"):
        a = PIV[f"ankle_{s}"]
        ATT[f"socket_contact_{s}"] = (f"foot_{s}", (a[0], a[1] - 0.045, 0.0))
    ATT["socket_ground"] = ("root", (0, 0, 0))
    ATT["socket_embers"] = ("chest", (0, 0.335, 1.17 + DZ))
    for n, (grp, at) in ATT.items():
        e = bpy.data.objects.new(n, None)
        e.empty_display_size = 0.06
        e.location = at
        e["group"], e["attachment"] = grp, True
        scene.collection.objects.link(e)

    OUT.mkdir(parents=True, exist_ok=True)
    blend = OUT / "model.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True, check_existing=False)
    for extra in OUT.glob("model.blend1"):
        extra.unlink()

    def tris(me):
        return sum(len(p.vertices) - 2 for p in me.polygons)

    parts, lo, hi, total = {}, np.full(3, 1e9), np.full(3, -1e9), 0
    for ob in PARTS:
        co = np.array([ob.location + v.co for v in ob.data.vertices])
        lo, hi = np.minimum(lo, co.min(0)), np.maximum(hi, co.max(0))
        t = tris(ob.data)
        total += t
        edge_faces = {}
        for p in ob.data.polygons:
            for ek in p.edge_keys:
                edge_faces[ek] = edge_faces.get(ek, 0) + 1
        parts[ob.name] = {"group": ob["group"], "class": ob["part_class"], "pivot": r(ob.location, 5), "triangles": t,
                          "open_edges": sum(1 for c in edge_faces.values() if c != 2),
                          "materials": [m.name for m in ob.data.materials], "mesh": ob.data.name}
    imgs = {i.name: {"size": list(i.size), "colorspace": i.colorspace_settings.name} for i in bpy.data.images if i.packed_file}
    write_json(OUT / "handoff.json", {
        "schema_version": "1.0", "role": "modeler", "character": BIBLE["id"], "units": "meters", "axes": BIBLE["axes"],
        "blend": rel(blend), "blend_sha256": sha256(blend), "blender": bpy.app.version_string,
        "bounds_m": {"min": r(lo, 5), "max": r(hi, 5)}, "height_m": round(float(hi[2] - lo[2]), 5),
        "triangles": total, "unique_mesh_triangles": sum(tris(m) for m in {ob.data.name: ob.data for ob in PARTS}.values()),
        "materials": sorted(m.name for m in bpy.data.materials if m.users), "textures": imgs,
        "pivots": {k: r(v, 5) for k, v in PIV.items()}, "attachment_points": {k: {"group": g, "location": r(a, 5), "thrust_axis": "-Z" if "thruster" in k else None} for k, (g, a) in ATT.items()},
        "parts": parts,
    })
    print("MODELER", len(PARTS), "parts", total, "triangles", r(hi - lo, 3))


main()

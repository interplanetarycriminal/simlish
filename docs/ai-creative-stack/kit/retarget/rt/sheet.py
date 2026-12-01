"""Contact sheet: source and baked poses at matched times, a world-space strobe, and every foot contact drawn to scale.

A small software renderer (numpy z-buffer), so the sheet needs no browser, no Blender and no GPU. It draws the baked
GLB as read back by independent.py, not the solver's state.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import independent as I
from . import measure as M

BG, FG, MUTED, LINE = (242, 244, 241), (23, 32, 30), (93, 107, 104), (205, 211, 206)
LEFT, RIGHT, BODY, PIN, FREE = (22, 134, 124), (196, 106, 28), (93, 111, 138), (25, 128, 71), (191, 49, 92)


def font(px):
    return ImageFont.load_default(px)


class View:
    """Orthographic camera. yaw 0 looks at the character's front (+Z), yaw 90 at its left side (+X)."""

    def __init__(self, yaw, pitch, scale):
        y, p = np.radians(yaw), np.radians(pitch)
        self.right = np.array([np.cos(y), 0, -np.sin(y)])
        back = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
        self.back, self.up, self.scale = back, np.cross(back, self.right), scale

    def to(self, p):
        p = np.asarray(p, float)
        return np.stack([p @ self.right * self.scale, -(p @ self.up) * self.scale, p @ self.back], -1)


def shade(n, c, view):
    key = view.back * 0.75 + view.up * 0.9 + view.right * 0.55
    key = key / np.linalg.norm(key)
    d = np.clip(n @ key, 0, 1)[:, None]
    h = (0.5 + 0.5 * n[:, 1:2])
    rim = np.clip(1 - np.abs(n @ view.back), 0, 1)[:, None] ** 3
    lin = c * (0.26 + 0.28 * h + 0.62 * d) + 0.10 * rim
    return np.clip(lin, 0, 1)


def raster(size, v, faces, colors, view, origin, ss=2):
    """RGBA image of a mesh. origin is the pixel where the view's world origin lands."""
    W, H = size[0] * ss, size[1] * ss
    p = view.to(v) * [ss, ss, 1] + [origin[0] * ss, origin[1] * ss, 0]
    fn = np.cross(v[faces[:, 1]] - v[faces[:, 0]], v[faces[:, 2]] - v[faces[:, 0]])
    nrm = np.zeros_like(v)
    for k in range(3):
        np.add.at(nrm, faces[:, k], fn)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    tri = p[faces]
    facing = (fn @ view.back) > 0
    edge = np.max([np.hypot(*(tri[:, a, :2] - tri[:, b, :2]).T) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    n_of = np.clip(np.ceil(edge * 1.2).astype(int) + 1, 2, 240)
    idx, zz, cols = [], [], []
    for n in np.unique(n_of[facing]):
        sel = np.flatnonzero(facing & (n_of == n))
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
        keep = i + j <= n
        bc = np.stack([i[keep], j[keep], n - i[keep] - j[keep]], 1) / n
        pos = np.einsum("bk,tkd->tbd", bc, tri[sel]).reshape(-1, 3)
        x, y = np.floor(pos[:, 0]).astype(int), np.floor(pos[:, 1]).astype(int)
        ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        nn = np.einsum("bk,tkd->tbd", bc, nrm[faces[sel]]).reshape(-1, 3)[ok]
        cc = np.einsum("bk,tkd->tbd", bc, colors[faces[sel]]).reshape(-1, 3)[ok]
        nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
        idx.append(y[ok] * W + x[ok])
        zz.append(pos[ok, 2])
        cols.append(shade(nn, cc, view))
    img = np.zeros((H * W, 4))
    if idx:
        idx, zz, cols = np.concatenate(idx), np.concatenate(zz), np.concatenate(cols)
        order = np.lexsort((zz, idx))
        last = np.flatnonzero(np.append(idx[order][1:] != idx[order][:-1], True))
        pick = order[last]
        img[idx[pick], :3], img[idx[pick], 3] = np.clip(cols[pick], 0, 1) ** (1 / 2.2), 1
    im = img.reshape(H, W, 4).reshape(H // ss, ss, W // ss, ss, 4)
    a = im[..., 3:].sum((1, 3))
    rgb = (im[..., :3] * im[..., 3:]).sum((1, 3)) / np.maximum(a, 1e-9)
    return Image.fromarray((np.concatenate([rgb, a / ss ** 2], -1) * 255).round().astype("u1"), "RGBA")


def shadow(size, v, faces, view, origin, ground, light=(0.35, 1.0, 0.25)):
    L = np.array(light)
    q = v - ((v[:, 1:2] - ground) / L[1]) * L
    p = view.to(q)[:, :2] + origin
    im = Image.new("L", size, 0)
    d = ImageDraw.Draw(im)
    for t in p[faces]:
        d.polygon([tuple(x) for x in t], fill=70)
    return im.filter(ImageFilter.GaussianBlur(3))


class Actor:
    """The baked GLB as triangles per key time, in canonical space."""

    def __init__(self, sc):
        self.sc, self.faces, self.colors = sc, [], []
        base = 0
        for n in sc.g.g.get("nodes", []):
            if "mesh" not in n or "skin" not in n:
                continue
            for p in sc.g.g["meshes"][n["mesh"]]["primitives"]:
                V = sc.g.g["accessors"][p["attributes"]["POSITION"]]["count"]
                idx = sc.g.array(p["indices"])[:, 0].astype(int) if "indices" in p else np.arange(V)
                self.faces.append(idx.reshape(-1, 3) + base)
                if "COLOR_0" in p["attributes"]:
                    self.colors.append(sc.g.array(p["attributes"]["COLOR_0"])[:, :3].astype(float))
                else:
                    self.colors.append(np.full((V, 3), 0.35))
                base += V
        self.faces = np.concatenate(self.faces) if self.faces else np.zeros((0, 3), int)
        self.colors = np.concatenate(self.colors) if self.colors else np.zeros((0, 3))
        if np.linalg.det(sc.Ct) < 0:
            self.faces = self.faces[:, ::-1]

    def at(self, k):
        return self.sc.verts[k]


def bones(sc, which):
    """[(joint a, joint b, color, width)] for a stick figure over mapped joints (which 0 source, 1 target)."""
    out = []
    for role, v in sc.roles.items():
        j = v[which]
        if j is None:
            continue
        parents = sc.src_parents if which == 0 else sc.g.parents
        up = next((a for a in M.ancestors(parents, j) if any(x[which] == a for x in sc.roles.values())), None)
        s = M.base_side(role)[1]
        if up is not None:
            out.append((up, j, LEFT if s == "L" else RIGHT if s == "R" else BODY))
    return out


def stick(d, W, sc, which, view, origin, width=5):
    segs = []
    for a, b, c in bones(sc, which):
        pa, pb = view.to(W[a, :3, 3]), view.to(W[b, :3, 3])
        segs.append(((pa[2] + pb[2]) / 2, pa[:2] + origin, pb[:2] + origin, c))
    for _, a, b, c in sorted(segs, key=lambda s: s[0]):
        d.line([tuple(a), tuple(b)], fill=c, width=width, joint="curve")
        for p in (a, b):
            r = width * 0.62
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=c)
    for role in ("head",):
        if role in sc.roles and sc.roles[role][which] is not None:
            j = sc.roles[role][which]
            h = view.to(W[j, :3, 3] + W[j, :3, 1] * 0.09 * (view_size(sc, which)))[:2] + origin
            r = 0.105 * view_size(sc, which) * view.scale
            d.ellipse([h[0] - r, h[1] - r, h[0] + r, h[1] + r], fill=BG, outline=BODY, width=max(2, width - 1))


def view_size(sc, which):
    rest = sc.src_rest if which == 0 else sc.rest
    return float(np.ptp(rest[[v[which] for v in sc.roles.values() if v[which] is not None], 1, 3])) / 1.55


def write(path, spec, base, glb, compare=None, n=8, title=None):
    """Write the sheet and return numbers printed on it."""
    name = spec.get("clip", {}).get("name")
    sc = M.Scene(spec, base, glb, name)
    other = M.Scene(spec, base, compare, name) if compare else None
    leg_s, leg_t = sc.leg("s"), sc.leg("t")
    act, act2 = Actor(sc), Actor(other) if other else None
    K = len(sc.times)
    loop = bool(spec.get("clip", {}).get("loop"))
    span = (K - 1) * ((n - 1) / n if loop and n > 1 else 1)
    window = spec.get("sheet", {}).get("window", [0, sc.times[-1] * span / (K - 1)])
    frames_of = lambda a, b, m: np.round(np.linspace(a, b, m) * (K - 1) / sc.times[-1]).astype(int)
    ks = frames_of(*window, n)
    tw, th, pad, lab = 168, 250, 14, 132
    hips_s, hips_t = sc.roles["hips"][0], sc.roles["hips"][1]
    size_t = float(np.ptp(sc.rest_v[:, 1])) if len(sc.rest_v) else float(np.ptp(sc.rest[:, 1, 3]))
    size_s = float(np.ptp(sc.src_rest[:, 1, 3])) * 1.12
    vs, vt = View(38, 10, (th - 52) / size_s), View(38, 10, (th - 52) / size_t)
    strobe_h, slide_h = 300, 214
    rows = 2 + bool(other)
    Wd = lab + n * tw + pad
    Ht = 70 + rows * (th + 8) + strobe_h + slide_h + 2 * pad
    im = Image.new("RGB", (Wd, Ht), BG)
    d = ImageDraw.Draw(im)
    d.text((pad, 14), title or f"{sc.spec['source']['file']}  to  {sc.spec['target']['file']}", fill=FG, font=font(24))
    d.text((pad, 44), "Left limbs teal, right limbs amber. A green dot marks a foot that is in contact on the source at that time.", fill=MUTED, font=font(14))
    y = 70
    flags = {s: np.any([p[2] for p in M.contact_points(sc, s).values()], axis=0) for s in "LR"}

    def floor(x0, y0, w):
        d.line([(x0, y0), (x0 + w, y0)], fill=LINE, width=1)

    def label(y0, a, b):
        d.text((pad, y0 + 14), a, fill=FG, font=font(16))
        for i, line in enumerate(b.split("\n")):
            d.text((pad, y0 + 38 + 17 * i), line, fill=MUTED, font=font(13))

    label(y, "Source", f"{'BVH' if sc.rot_known else 'joint track'}\n{sc.src_fps:g} fps, {sc.src_dur:.2f} s\nleg {leg_s * 100:.0f} cm" if leg_s else "")
    for i, k in enumerate(ks):
        x0 = lab + i * tw
        W = sc.src[k]
        c = W[hips_s, :3, 3] * [1, 0, 1]
        org = np.array([x0 + tw / 2, y + th - 34]) - vs.to(c)[:2]
        mark_feet(d, sc, W, 0, flags, k, vs, org)
        stick(d, W, sc, 0, vs, org)
        d.text((x0 + tw / 2 - 18, y + th - 18), f"{sc.times[k]:.2f} s", fill=MUTED, font=font(13))
    y += th + 8
    for who, A, tag in ([(sc, act, "Target, locked" if spec.get("contacts", {}).get("lock") else "Target")] + ([(other, act2, "Target, no lock")] if other else [])):
        num = M.measure(spec if who is sc else {**spec, "contacts": {"lock": False}}, base, glb if who is sc else compare, None, name)["numbers"]
        sl = num.get("slide", {})
        label(y, tag, f"leg {leg_t * 100:.0f} cm\nworst slide\n{sl.get('max_excursion_mm', 0):g} mm\n{sl.get('max_excursion_legs', 0) * 100:.2f}% of leg\ndeepest {num.get('penetration_mm', 0):g} mm")
        for i, k in enumerate(ks):
            x0 = lab + i * tw
            W = who.world[k]
            c = W[hips_t, :3, 3] * [1, 0, 1]
            org = np.array([tw / 2, th - 34]) - vt.to(c)[:2]
            if len(A.faces):
                v = A.at(k)
                sh = shadow((tw, th), v, A.faces, vt, org, who.ground)
                im.paste(tuple(int(b * 0.80) for b in BG), (x0, y), sh)
                mark_feet(d, who, W, 1, flags, k, vt, org + [x0, y])
                fig = raster((tw, th), v, A.faces, A.colors, vt, org)
                im.paste(fig, (x0, y), fig)
            else:
                mark_feet(d, who, W, 1, flags, k, vt, org + [x0, y])
                stick(d, W, who, 1, vt, org + [x0, y])
        y += th + 8
    # strobe, side view in world space
    travels = float(np.ptp(sc.world[:, hips_t, 2, 3])) >= 0.3 * size_t
    label(y, "World space" if travels else "In place", "legs at every key,\nfrom the side. A\nplanted foot is\none point" if travels else "poses spread\nby time")
    strobe(im, d, sc, act, lab, y, n * tw, strobe_h, frames_of(*spec.get("sheet", {}).get("window", [0, sc.times[-1]]), 9))
    y += strobe_h
    slides(d, sc, other, pad, y, Wd - 2 * pad, slide_h, leg_t)
    im.save(path, optimize=True)
    return {"file": str(path), "size": im.size}


def mark_feet(d, sc, W, which, flags, k, view, org):
    for s in "LR":
        if flags[s][k] and f"foot.{s}" in sc.roles:
            j = sc.roles[f"foot.{s}"][which]
            q = W[j, :3, 3].copy()
            q[1] = sc.ground if which == 1 else 0.0
            p = view.to(q)[:2] + org
            d.ellipse([p[0] - 6, p[1] + 1, p[0] + 6, p[1] + 7], fill=PIN)


def strobe(im, d, sc, act, x0, y0, w, h, ks):
    """Traveling clips: a gait diagram, the legs at every key in world space. In place: whole figures spread by time."""
    hips = sc.roles["hips"][1]
    Z = sc.world[:, hips, 2, 3]
    travel = float(np.ptp(Z))
    size_t = float(np.ptp(sc.rest_v[:, 1])) if len(sc.rest_v) else float(np.ptp(sc.rest[:, 1, 3]))
    base = y0 + h - 34
    d.line([(x0, base), (x0 + w, base)], fill=LINE, width=2)
    if travel < 0.3 * size_t:
        n = len(ks)
        view = View(20, 6, min((h - 60) / (size_t * 1.06), w / n / (size_t * 0.6)))
        for i, k in enumerate(ks):
            org = np.array([w / n * (i + 0.5), base - y0 + view.to([0, sc.ground, 0])[1] * -1])
            org[0] -= view.to(sc.world[k, hips, :3, 3] * [1, 0, 1])[0]
            if len(act.faces):
                fig = raster((w, h), act.at(k), act.faces, act.colors, view, org)
                im.paste(fig, (x0, y0), fig)
            else:
                stick(d, sc.world[k], sc, 1, view, org + [x0, y0])
            d.text((x0 + w / n * (i + 0.5) - 16, base + 10), f"{sc.times[k]:.2f} s", fill=MUTED, font=font(13))
        return
    leg = sc.leg("t")
    top = leg * 1.22
    room = leg * 0.9
    scale = min((h - 62) / top, w / (travel + room))
    view = View(-90, 0, scale)  # the character's right side, so it walks left to right
    org = np.array([x0 + w / 2 - view.to([0, 0, (Z.min() + Z.max()) / 2])[0], base + sc.ground * scale])
    tick = next(q for q in (0.05, 0.1, 0.25, 0.5, 1.0) if q * scale > 36)
    for q in np.arange(np.floor(Z.min() / tick) * tick - tick, Z.max() + 2 * tick, tick):
        X = org[0] + view.to([0, 0, q])[0]
        if x0 <= X <= x0 + w:
            d.line([(X, base), (X, base + 6)], fill=MUTED, width=1)
    big = Image.new("RGBA", (w * 3, h * 3), (0, 0, 0, 0))
    bd = ImageDraw.Draw(big)
    for side, c in (("L", LEFT), ("R", RIGHT)):
        chain = [sc.roles[f"{b}.{side}"][1] for b in ("thigh", "shin", "foot") if f"{b}.{side}" in sc.roles]
        toe = M.contact_points(sc, side).get("toe")
        for k in range(len(sc.times)):
            pts = [sc.world[k, j, :3, 3] for j in chain] + ([toe[1][k]] if toe else [])
            q = [tuple(((view.to(p)[:2] + org) - [x0, y0]) * 3) for p in pts]
            bd.line(q, fill=c + (215 if k % 3 == 0 else 95,), width=4 if k % 3 == 0 else 3, joint="curve")
        hip = [tuple(((view.to(sc.world[k, chain[0], :3, 3])[:2] + org) - [x0, y0]) * 3) for k in range(len(sc.times))]
        bd.line(hip, fill=c + (255,), width=6)
    big = big.resize((w, h), Image.LANCZOS)
    im.paste(big, (x0, y0), big)
    d.text((x0 + w - 150, base + 10), f"ticks every {tick:g} m", fill=MUTED, font=font(13))


def slides(d, sc, other, x0, y0, w, h, leg):
    """Every contact as a top-down path about its own mean, all at one scale."""
    d.text((x0, y0 + 4), "Every foot contact from above, drawn about its own mean. A planted foot is a dot; a sliding foot is a streak.", fill=FG, font=font(15))
    sets = [(other, "no lock", FREE), (sc, "locked" if other else "baked", PIN)]
    sets = [s for s in sets if s[0] is not None]
    allc = []
    for S, _, _ in sets:
        row = []
        for side in "LR":
            for nm, (_, pt, fl) in M.contact_points(S, side).items():
                for a, b in M.spans(fl):
                    a, b = a + (a > 0), b - (b < len(fl) - 1)
                    if b - a >= 1:
                        q = pt[a:b + 1][:, [0, 2]]
                        row.append((f"{side} {nm}", q - q.mean(0)))
        allc.append(row)
    big = max((np.abs(q).max() for row in allc for _, q in row), default=0.001)
    cols = max(max((len(r) for r in allc), default=1), 1)
    cell = min((w - 118) / cols, 64)
    rad = cell / 2 - 5
    k = rad / max(big, 1e-4)
    for r, ((_, tag, c), row) in enumerate(zip(sets, allc)):
        cy = y0 + 62 + r * 74
        d.text((x0, cy - 9), tag, fill=c, font=font(16))
        for i, (nm, q) in enumerate(row):
            cx = x0 + 118 + (i + 0.5) * cell
            d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=LINE)
            pts = [(cx + a * k, cy - b * k) for a, b in q]
            if len(pts) > 1:
                d.line(pts, fill=c, width=3)
            for p in (pts[0], pts[-1]):
                d.ellipse([p[0] - 2.5, p[1] - 2.5, p[0] + 2.5, p[1] + 2.5], fill=c)
    mm = next(m for m in (50, 20, 10, 5, 2, 1, 0.5, 0.2, 0.1, 0.05) if m / 1000 * k <= max(cell * 1.5, 40))
    yb = y0 + h - 18
    d.line([(x0 + 118, yb), (x0 + 118 + mm / 1000 * k, yb)], fill=FG, width=3)
    d.text((x0 + 126 + mm / 1000 * k, yb - 9), f"{mm:g} mm ({mm / 10 / leg / 1:.2f}% of leg)", fill=MUTED, font=font(14))

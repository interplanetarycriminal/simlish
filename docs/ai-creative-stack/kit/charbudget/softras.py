"""A simple software rasterizer for evidence images: numpy, no GPU, deterministic.

Perspective-correct attributes, top-left fill rule, depth buffer, MASK and BLEND, trilinear mipmapped sampling with
glTF wrap modes, sRGB decode before filtering, normal maps, GGX shading with three directional lights, supersampling.

  img = render(draws_from(gltf), camera(...), 480, 640)

It exists to compare two versions of an asset under identical conditions, not to look like a game engine.
"""
from __future__ import annotations

import numpy as np

import gltfio as gl

REPEAT, CLAMP, MIRROR = 10497, 33071, 33648


def srgb_to_linear(x):
    x = np.asarray(x, float)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x):
    x = np.clip(np.asarray(x, float), 0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


SRGB_LUT = srgb_to_linear(np.arange(256) / 255.0)


def decode(img8, srgb):
    """uint8 RGBA to float RGBA: RGB through the sRGB curve when asked, alpha always linear."""
    out = img8.astype(np.float64) / 255
    if srgb:
        out[..., :3] = SRGB_LUT[img8[..., :3]]
    return out


def mip_chain(img):
    """Box-filtered mips down to 1x1. Odd sizes drop the last row or column, as GPU floor sizing does."""
    out = [img]
    while img.shape[0] > 1 or img.shape[1] > 1:
        h, w = img.shape[:2]
        a = img[: max(h // 2 * 2, 1), : max(w // 2 * 2, 1)]
        if h > 1:
            a = (a[0::2] + a[1::2]) / 2
        if w > 1:
            a = (a[:, 0::2] + a[:, 1::2]) / 2
        img = a
        out.append(img)
    return out


def wrap_index(i, n, mode):
    if mode == CLAMP:
        return np.clip(i, 0, n - 1)
    if mode == MIRROR:
        m = np.mod(i, 2 * n)
        return np.where(m < n, m, 2 * n - 1 - m)
    return np.mod(i, n)


def bilinear(img, u, v, wrap=(REPEAT, REPEAT)):
    """glTF convention: (0, 0) is the corner of the first texel, texel centers at (i + 0.5) / n."""
    h, w = img.shape[:2]
    x, y = u * w - 0.5, v * h - 0.5
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    xa, xb = wrap_index(x0, w, wrap[0]), wrap_index(x0 + 1, w, wrap[0])
    ya, yb = wrap_index(y0, h, wrap[1]), wrap_index(y0 + 1, h, wrap[1])
    return ((img[ya, xa] * (1 - fx) + img[ya, xb] * fx) * (1 - fy) + (img[yb, xa] * (1 - fx) + img[yb, xb] * fx) * fy)


class Texture:
    def __init__(self, img8, srgb, wrap=(REPEAT, REPEAT)):
        self.base, self.wrap, self.mips = decode(img8, srgb), wrap, None
        self.size = np.array([img8.shape[1], img8.shape[0]], float)

    def sample(self, uv, lod=None):
        if lod is None:
            return bilinear(self.base, uv[:, 0], uv[:, 1], self.wrap)
        if self.mips is None:
            self.mips = mip_chain(self.base)
        lod = np.clip(lod, 0, len(self.mips) - 1)
        lo = np.floor(lod).astype(int)
        out = np.zeros((len(uv), 4))
        for k in np.unique(np.concatenate([lo, np.minimum(lo + 1, len(self.mips) - 1)])):
            for which, wgt in ((lo, 1 - (lod - lo)), (np.minimum(lo + 1, len(self.mips) - 1), lod - lo)):
                sel = (which == k) & (wgt > 0)
                if sel.any():
                    out[sel] += wgt[sel, None] * bilinear(self.mips[k], uv[sel, 0], uv[sel, 1], self.wrap)
        return out


def texture_for(doc, info, srgb, cache):
    if info is None:
        return None
    t = doc.get("textures")[info["index"]]
    img = doc.texture_image(info["index"])
    s = doc.get("samplers")[t["sampler"]] if "sampler" in t else {}
    wrap = (s.get("wrapS", REPEAT), s.get("wrapT", REPEAT))
    key = (img, srgb, wrap)
    if key not in cache:
        cache[key] = Texture(doc.image_array(img), srgb, wrap)
    return cache[key]


def uv_for(uvs, info):
    """UVs for a textureInfo: its texCoord set, with KHR_texture_transform applied."""
    ext = info.get("extensions", {}).get("KHR_texture_transform", {})
    uv = uvs[ext.get("texCoord", info.get("texCoord", 0))]
    if ext:
        s, o, r = np.array(ext.get("scale", (1, 1))), np.array(ext.get("offset", (0, 0))), ext.get("rotation", 0.0)
        c, n = np.cos(r), np.sin(r)
        x, y = uv[:, 0] * s[0], uv[:, 1] * s[1]
        uv = np.stack([c * x + n * y + o[0], -n * x + c * y + o[1]], 1)
    return uv


def load_material(doc, index, cache):
    m = doc.get("materials")[index] if index is not None else {}
    p = m.get("pbrMetallicRoughness", {})
    strength = m.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.0)
    tex = {role: info for role, info in doc.material_textures(m) if role in [r[2] for r in gl.ROLES]}
    return {"name": m.get("name"), "index": index, "alpha": m.get("alphaMode", "OPAQUE"), "cutoff": m.get("alphaCutoff", 0.5),
            "double": m.get("doubleSided", False), "base": np.array(p.get("baseColorFactor", (1, 1, 1, 1)), float),
            "metal": p.get("metallicFactor", 1.0), "rough": p.get("roughnessFactor", 1.0),
            "emissive": np.array(m.get("emissiveFactor", (0, 0, 0)), float) * strength,
            "normal_scale": tex.get("normal", {}).get("scale", 1.0), "occ_strength": tex.get("occlusion", {}).get("strength", 1.0),
            "unlit": "KHR_materials_unlit" in m.get("extensions", {}),
            "info": tex, "tex": {r: texture_for(doc, i, r in gl.SRGB_ROLES, cache) for r, i in tex.items()}}


def tangents(P, N, uv, F):
    """Per-vertex tangents from UVs (area-weighted, Gram-Schmidt). Used when the file has none."""
    e1, e2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]
    d1, d2 = uv[F[:, 1]] - uv[F[:, 0]], uv[F[:, 2]] - uv[F[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    sgn = np.where(det < 0, -1.0, 1.0)
    t = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) * sgn[:, None]
    b = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) * sgn[:, None]
    T, B = np.zeros_like(P), np.zeros_like(P)
    for k in range(3):
        np.add.at(T, F[:, k], t)
        np.add.at(B, F[:, k], b)
    T = T - N * (T * N).sum(1, keepdims=True)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-20)
    w = np.where((np.cross(N, T) * B).sum(1) < 0, -1.0, 1.0)
    # glTF: bitangent = cross(normal, tangent) * w points along decreasing image row (OpenGL green up), so +V down the
    # image means the geometric dP/dv has the opposite sign.
    return np.concatenate([T, -w[:, None]], 1)


def draws_from(doc, clip=None, time=0.0, worlds=None, cache=None):
    """One draw per rendered primitive, in world space at the given pose."""
    cache = {} if cache is None else cache
    W = worlds if worlds is not None else doc.world(clip, [time])
    out = []
    scene_nodes = range(len(doc.get("nodes")))
    for ni in scene_nodes:
        nd = doc.get("nodes")[ni]
        if "mesh" not in nd:
            continue
        for pi, pr in enumerate(doc.get("meshes")[nd["mesh"]]["primitives"]):
            try:
                F = doc.primitive_indices(pr)
            except gl.Unreadable:      # compressed: nothing to draw
                continue
            if F is None or not len(F):
                continue
            pos, nrm, tan = doc.deformed(ni, pr, W, normals=True)
            P = pos[0]
            if nrm is None:
                fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
                N = np.zeros_like(P)
                for k in range(3):
                    np.add.at(N, F[:, k], fn)
                N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-20)
            else:
                N = nrm[0]
            uvs, k = [], 0
            while f"TEXCOORD_{k}" in pr["attributes"]:
                uvs.append(doc.accessor(pr["attributes"][f"TEXCOORD_{k}"]).astype(float))
                k += 1
            mat = load_material(doc, pr.get("material"), cache)
            T = tan[0] if tan is not None else None
            if T is None and "normal" in mat["info"] and uvs:
                T = tangents(P, N, uv_for(uvs, mat["info"]["normal"]), F)
            col = None
            if "COLOR_0" in pr["attributes"]:
                col = doc.accessor(pr["attributes"]["COLOR_0"]).astype(float)
                if col.shape[1] == 3:
                    col = np.concatenate([col, np.ones((len(col), 1))], 1)
            out.append({"node": ni, "prim": pi, "P": P, "N": N, "T": T, "uvs": uvs, "F": F, "mat": mat, "color": col})
    return out


def camera(eye, target, fov=28.0, up=(0, 1, 0)):
    eye, target, up = (np.asarray(a, float) for a in (eye, target, up))
    f = target - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    return {"eye": eye, "R": np.stack([s, np.cross(s, f), -f]), "f": 1 / np.tan(np.radians(fov) / 2)}


def orbit(draws, yaw, pitch=8.0, fov=28.0, fill=1.08, aspect=1.0):
    """A camera that frames every vertex, from a yaw around +Y measured from +Z."""
    P = np.concatenate([d["P"] for d in draws])
    c = (P.min(0) + P.max(0)) / 2
    y, p = np.radians(yaw), np.radians(pitch)
    d = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    r = np.linalg.norm(P - c, axis=1).max()
    half = np.radians(fov) / 2 if aspect >= 1 else np.arctan(np.tan(np.radians(fov) / 2) * aspect)
    ext = P - c
    cam = camera(c + d, c, fov)
    v = ext @ cam["R"].T
    need = max((np.abs(v[:, 0]) / np.tan(half)).max(), (np.abs(v[:, 1]) / np.tan(np.radians(fov) / 2)).max())
    return camera(c + d * max(need * fill + r * 0.5, r * 1.2), c, fov)


def raster(xy, zinv, F, w, h, cull_sign=None, chunk=400_000):
    """Fragments of triangles in pixel space. Yields (pixel, face, b1, b2, 1/z) with the top-left rule.

    Each edge is evaluated from its endpoints in a fixed order, so two triangles that share an edge get exactly
    opposite values and no pixel is hit twice or missed along it."""
    A, B, C = xy[F[:, 0]], xy[F[:, 1]], xy[F[:, 2]]
    area = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
    ok = np.abs(area) > 1e-12
    if cull_sign is not None:
        ok &= np.sign(area) == cull_sign
    x0 = np.clip(np.ceil(np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0]) - 0.5), 0, w).astype(np.int64)
    x1 = np.clip(np.floor(np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0]) - 0.5), -1, w - 1).astype(np.int64)
    y0 = np.clip(np.ceil(np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1]) - 0.5), 0, h).astype(np.int64)
    y1 = np.clip(np.floor(np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1]) - 0.5), -1, h - 1).astype(np.int64)
    nx, ny = np.maximum(x1 - x0 + 1, 0), np.maximum(y1 - y0 + 1, 0)
    ids = np.nonzero(ok & (nx * ny > 0))[0]
    sg = np.sign(area)
    coef = []
    for P, Q in ((B, C), (C, A), (A, B)):
        swap = (P[:, 0] > Q[:, 0]) | ((P[:, 0] == Q[:, 0]) & (P[:, 1] > Q[:, 1]))
        lo, hi = np.where(swap[:, None], Q, P), np.where(swap[:, None], P, Q)
        dx, dy = hi[:, 0] - lo[:, 0], hi[:, 1] - lo[:, 1]
        s = np.where(swap, -sg, sg)
        top_left = (s * dy < 0) | ((dy == 0) & (s * dx > 0))
        coef.append((dx, dy, lo[:, 0], lo[:, 1], s, top_left))
    start = 0
    total = np.cumsum(nx[ids] * ny[ids])
    while start < len(ids):
        base = total[start - 1] if start else 0
        stop = max(start + 1, int(np.searchsorted(total, base + chunk, side="right")))
        f = ids[start:stop]
        start = stop
        cnt = nx[f] * ny[f]
        g = np.repeat(f, cnt)
        local = np.arange(len(g)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        row = local // nx[g]
        px, py = x0[g] + local - row * nx[g], y0[g] + row
        pix = (py * w + px).astype(np.int64)
        X, Y = px + 0.5, py + 0.5
        es = []
        for dx, dy, ex, ey, s, tl in coef:          # drop pixels outside one edge before testing the next
            e = (dx[g] * (Y - ey[g]) - dy[g] * (X - ex[g])) * s[g]
            keep = np.nonzero((e > 0) | ((e == 0) & tl[g]))[0]
            g, X, Y, pix, es = g[keep], X[keep], Y[keep], pix[keep], [v[keep] for v in es] + [e[keep]]
        if not len(g):
            continue
        ar = np.abs(area[g])
        b1, b2 = es[1] / ar, es[2] / ar
        zi = None
        if zinv is not None:
            zi = zinv[F[g, 0]] * (1 - b1 - b2) + zinv[F[g, 1]] * b1 + zinv[F[g, 2]] * b2
        yield pix, g, b1, b2, zi


def project(P, cam, w, h):
    v = (P - cam["eye"]) @ cam["R"].T
    z = -v[:, 2]
    zi = 1 / np.where(z > 1e-4, z, np.nan)
    asp = w / h
    return np.stack([(v[:, 0] * cam["f"] / asp * zi + 1) * 0.5 * w, (1 - v[:, 1] * cam["f"] * zi) * 0.5 * h], 1), zi


LIGHTS = (((0.45, 0.75, 0.65), (1.0, 0.94, 0.86), 2.6), ((-0.8, 0.25, 0.35), (0.62, 0.75, 1.0), 1.0), ((0.1, 0.35, -0.95), (0.9, 0.95, 1.0), 1.6))


def ggx(N, V, L, base, metal, rough):
    H = L + V
    H /= np.maximum(np.linalg.norm(H, axis=1, keepdims=True), 1e-9)
    nl, nv = np.clip((N * L).sum(1), 0, 1), np.clip((N * V).sum(1), 1e-3, 1)
    nh, vh = np.clip((N * H).sum(1), 0, 1), np.clip((V * H).sum(1), 0, 1)
    a2 = np.maximum(rough, 0.05) ** 4
    D = a2 / (np.pi * (nh**2 * (a2 - 1) + 1) ** 2)
    k = (rough + 1) ** 2 / 8
    G = 1 / ((nl * (1 - k) + k) * (nv * (1 - k) + k) * 4 + 1e-6)
    f0 = 0.04 * (1 - metal[:, None]) + base * metal[:, None]
    Fr = f0 + (1 - f0) * (1 - vh[:, None]) ** 5
    diff = base * (1 - metal[:, None]) * (1 - Fr) / np.pi
    return (diff + Fr * (D * G)[:, None]) * nl[:, None]


def material_at(mat, uvs, lods=None, vcol=None):
    """Evaluate the material channels at points. uvs: {role: (n, 2)}; lods: {role: (n,)} or None for mip 0."""
    n = len(next(iter(uvs.values()))) if uvs else (len(vcol) if vcol is not None else 1)

    def tex(role):
        t = mat["tex"].get(role)
        return None if t is None else t.sample(uvs[role], None if lods is None else lods[role])
    base = np.broadcast_to(mat["base"], (n, 4)).copy()
    t = tex("base_color")
    if t is not None:
        base = base * t
    if vcol is not None:
        base = base * vcol
    rough, metal = np.full(n, float(mat["rough"])), np.full(n, float(mat["metal"]))
    t = tex("metallic_roughness")
    if t is not None:
        rough, metal = rough * t[:, 1], metal * t[:, 2]
    occ = np.ones(n)
    t = tex("occlusion")
    if t is not None:
        occ = 1 + mat["occ_strength"] * (t[:, 0] - 1)
    em = np.broadcast_to(mat["emissive"], (n, 3)).copy()
    t = tex("emissive")
    if t is not None:
        em = em * t[:, :3]
    nt = np.broadcast_to(np.array([0.0, 0.0, 1.0]), (n, 3)).copy()
    t = tex("normal")
    if t is not None:
        nt = t[:, :3] * 2 - 1
        nt[:, :2] *= mat["normal_scale"]
        nt /= np.maximum(np.linalg.norm(nt, axis=1, keepdims=True), 1e-9)
    return {"base": base, "rough": rough, "metal": metal, "occ": occ, "emissive": em, "normal": nt}


def _interp(a, F, g, b1, b2):
    b0 = 1 - b1 - b2
    if a.ndim == 1:
        return a[F[g, 0]] * b0 + a[F[g, 1]] * b1 + a[F[g, 2]] * b2
    return a[F[g, 0]] * b0[:, None] + a[F[g, 1]] * b1[:, None] + a[F[g, 2]] * b2[:, None]


def render(draws, cam, w, h, ss=2, background=(0.62, 0.65, 0.68), mode="lit", mip=True):
    """Returns uint8 RGB (h, w, 3). mode: lit, base, normal, or a key of draw['heat'] (per-vertex RGB)."""
    W, H = w * ss, h * ss
    depth = np.zeros(W * H)  # 1/z, larger is nearer
    yy = np.linspace(0, 1, H)[:, None]
    bg = np.array(background)[None, :] * (1.12 - 0.35 * yy)
    color = np.repeat(bg[:, None, :], W, 1).reshape(-1, 3)
    owner = np.full(W * H, -1, np.int64)
    frag = {}
    blends = []
    prepared = []
    for di, d in enumerate(draws):
        xy, zi = project(d["P"], cam, W, H)
        F = d["F"][np.isfinite(zi[d["F"]]).all(1)]
        prepared.append((xy, zi, F))
        mat = d["mat"]
        for pix, g, b1, b2, z in raster(xy, zi, F, W, H, None if mat["double"] else -1):
            keep = z > depth[pix]
            if mat["alpha"] == "MASK":
                keep &= shade_alpha(d, F, g, b1, b2, zi, z) >= mat["cutoff"]
            pix, g, b1, b2, z = pix[keep], g[keep], b1[keep], b2[keep], z[keep]
            if mat["alpha"] == "BLEND":
                blends.append((di, pix, g, b1, b2, z))
                continue
            o = np.argsort(z, kind="stable")  # nearest written last
            pix, g, b1, b2, z = pix[o], g[o], b1[o], b2[o], z[o]
            # keep only the nearest fragment per pixel in this batch
            rev = pix[::-1]
            _, idx = np.unique(rev, return_index=True)
            sel = len(pix) - 1 - idx
            pix, g, b1, b2, z = pix[sel], g[sel], b1[sel], b2[sel], z[sel]
            depth[pix] = z
            owner[pix] = di
            frag.setdefault(di, []).append((pix, g, b1, b2, z))
    for di, parts in frag.items():
        pix, g, b1, b2, z = (np.concatenate([p[k] for p in parts]) for k in range(5))
        live = (owner[pix] == di) & (depth[pix] == z)
        pix, g, b1, b2, z = pix[live], g[live], b1[live], b2[live], z[live]
        if len(pix):
            rgb, _ = shade(draws[di], prepared[di], cam, W, H, pix, g, b1, b2, z, mode, mip)
            color[pix] = rgb
    if blends:
        rgba = []
        for di, pix, g, b1, b2, z in blends:
            live = z > depth[pix]
            pix, g, b1, b2, z = pix[live], g[live], b1[live], b2[live], z[live]
            if len(pix):
                rgb, a = shade(draws[di], prepared[di], cam, W, H, pix, g, b1, b2, z, mode, mip)
                rgba.append((pix, z, rgb, a))
        if rgba:
            pix, z = np.concatenate([r[0] for r in rgba]), np.concatenate([r[1] for r in rgba])
            rgb, a = np.concatenate([r[2] for r in rgba]), np.concatenate([r[3] for r in rgba])
            o = np.lexsort((z, pix))  # per pixel, far to near
            pix, rgb, a = pix[o], rgb[o], a[o]
            first = np.concatenate([[True], pix[1:] != pix[:-1]])
            layer = np.arange(len(pix)) - np.maximum.accumulate(np.where(first, np.arange(len(pix)), 0))
            for k in range(layer.max() + 1):
                s = layer == k
                color[pix[s]] = color[pix[s]] * (1 - a[s, None]) + rgb[s] * a[s, None]
    img = color.reshape(H, W, 3)
    if ss > 1:
        img = img.reshape(h, ss, w, ss, 3).mean((1, 3))
    if mode == "lit":
        img = img / (1 + img * 0.22)
    return (np.clip(linear_to_srgb(img), 0, 1) * 255 + 0.5).astype(np.uint8)


def _persp(F, g, b1, b2, zi, z):
    """Screen barycentrics to perspective-correct barycentrics."""
    return b1 * zi[F[g, 1]] / z, b2 * zi[F[g, 2]] / z


def shade_alpha(d, F, g, b1, b2, zi, z):
    p1, p2 = _persp(F, g, b1, b2, zi, z)
    a = np.full(len(g), d["mat"]["base"][3])
    t = d["mat"]["tex"].get("base_color")
    if t is not None:
        a = a * t.sample(_interp(uv_for(d["uvs"], d["mat"]["info"]["base_color"]), F, g, p1, p2))[:, 3]
    if d["color"] is not None:
        a = a * _interp(d["color"][:, 3], F, g, p1, p2)
    return a


def shade(d, prep, cam, W, H, pix, g, b1, b2, z, mode, mip):
    xy, zi, F = prep
    p1, p2 = _persp(F, g, b1, b2, zi, z)
    mat = d["mat"]
    if mode not in ("lit", "base", "normal"):
        heat = _interp(d["heat"][mode], F, g, p1, p2)
        N = _interp(d["N"], F, g, p1, p2)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        lam = 0.55 + 0.45 * np.abs(N @ (np.array([0.35, 0.6, 0.72]) / np.linalg.norm([0.35, 0.6, 0.72])))
        return srgb_to_linear(np.clip(heat, 0, 1)) * lam[:, None], np.ones(len(g))
    uvs, lods = {}, {}
    if mat["tex"]:
        A, B, C = xy[F[g, 0]], xy[F[g, 1]], xy[F[g, 2]]
        ar = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
        # change of screen barycentrics per pixel step
        db1 = np.stack([(C[:, 1] - A[:, 1]), -(C[:, 0] - A[:, 0])], 1) / ar[:, None]
        db2 = np.stack([-(B[:, 1] - A[:, 1]), (B[:, 0] - A[:, 0])], 1) / ar[:, None]
        z0, z1, z2 = zi[F[g, 0]], zi[F[g, 1]], zi[F[g, 2]]
        dz = db1 * (z1 - z0)[:, None] + db2 * (z2 - z0)[:, None]
    for role in mat["tex"]:
        src = uv_for(d["uvs"], mat["info"][role])
        uvs[role] = _interp(src, F, g, p1, p2)
        if mip:
            u0, u1, u2 = src[F[g, 0]] * z0[:, None], src[F[g, 1]] * z1[:, None], src[F[g, 2]] * z2[:, None]
            grad = []
            for ax in (0, 1):
                du = (u1 - u0) * db1[:, ax:ax + 1] + (u2 - u0) * db2[:, ax:ax + 1]  # d(uv/z)
                grad.append((du - uvs[role] * dz[:, ax:ax + 1]) / z[:, None])
            sz = mat["tex"][role].size
            rho = np.sqrt(np.maximum(((grad[0] * sz) ** 2).sum(1), ((grad[1] * sz) ** 2).sum(1)))
            lods[role] = np.log2(np.maximum(rho, 1e-6))
    vcol = None if d["color"] is None else _interp(d["color"], F, g, p1, p2)
    if not uvs and vcol is None:
        vcol = np.ones((len(g), 4))
    m = material_at(mat, uvs, lods if mip else None, vcol)
    if mode == "base":
        return m["base"][:, :3], m["base"][:, 3]
    N = _interp(d["N"], F, g, p1, p2)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    if d["T"] is not None and "normal" in mat["tex"]:
        T4 = _interp(d["T"], F, g, p1, p2)
        T = T4[:, :3] - N * (T4[:, :3] * N).sum(1, keepdims=True)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        Bt = np.cross(N, T) * np.sign(T4[:, 3:4])
        n = m["normal"]
        N = T * n[:, 0:1] + Bt * n[:, 1:2] + N * n[:, 2:3]
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    P = _interp(d["P"], F, g, p1, p2)
    V = cam["eye"] - P
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    A, B, C = xy[F[g, 0]], xy[F[g, 1]], xy[F[g, 2]]
    back = ((B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])) > 0
    N = np.where(back[:, None], -N, N)
    if mode == "normal":
        return srgb_to_linear(N * 0.5 + 0.5), np.ones(len(g))
    if mat["unlit"]:
        return m["base"][:, :3], m["base"][:, 3]
    base = m["base"][:, :3]
    out = m["emissive"].copy()
    R = np.array([cam["R"][0], cam["R"][1], cam["R"][2]])
    for dirv, colr, inten in LIGHTS:
        L = np.array(dirv) / np.linalg.norm(dirv) @ R  # lights follow the camera
        out += ggx(N, V, np.broadcast_to(L, N.shape), base, m["metal"], m["rough"]) * np.array(colr) * inten
    up = N[:, 1:2] * 0.5 + 0.5
    amb = np.array([0.30, 0.34, 0.42]) * up + np.array([0.20, 0.17, 0.15]) * (1 - up)
    f0 = 0.04 * (1 - m["metal"][:, None]) + base * m["metal"][:, None]
    out += (base * (1 - m["metal"][:, None]) * amb + f0 * amb * (1.2 - 0.7 * m["rough"][:, None])) * m["occ"][:, None]
    return out, m["base"][:, 3]


def coverage(uv, F, res, resy=None):
    """How many triangles cover each texel center of a grid (UVs in [0, 1], v down), and their summed winding.

    Scanline spans with half-open intervals: a center on a shared edge belongs to exactly one side."""
    w, h = res, resy or res
    xy = uv * np.array([w, h], float)
    P = xy[F]
    area = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])
    y0 = np.clip(np.ceil(P[:, :, 1].min(1) - 0.5), 0, h).astype(np.int64)
    y1 = np.clip(np.ceil(P[:, :, 1].max(1) - 0.5), 0, h).astype(np.int64)
    cnt = np.where(area != 0, np.maximum(y1 - y0, 0), 0)
    g = np.repeat(np.arange(len(F)), cnt)
    row = np.arange(len(g)) - np.repeat(np.cumsum(cnt) - cnt, cnt) + y0[g]
    Y = row + 0.5
    lo, hi = np.full(len(g), np.inf), np.full(len(g), -np.inf)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        A, B = P[g, a], P[g, b]
        swap = (A[:, 1] > B[:, 1]) | ((A[:, 1] == B[:, 1]) & (A[:, 0] > B[:, 0]))
        A, B = np.where(swap[:, None], B, A), np.where(swap[:, None], A, B)
        on = (A[:, 1] <= Y) & (Y < B[:, 1])
        x = A[:, 0] + (Y - A[:, 1]) * ((B[:, 0] - A[:, 0]) / np.where(on, B[:, 1] - A[:, 1], 1))
        lo, hi = np.where(on, np.minimum(lo, x), lo), np.where(on, np.maximum(hi, x), hi)
    ok = np.isfinite(lo) & np.isfinite(hi)
    xs = np.clip(np.ceil(np.where(ok, lo, 0) - 0.5), 0, w).astype(np.int64)
    xe = np.clip(np.ceil(np.where(ok, hi, 0) - 0.5), 0, w).astype(np.int64)
    out = []
    for weight in (np.ones(len(g)), np.sign(area)[g]):
        d = np.bincount(row * (w + 1) + xs, weights=weight, minlength=h * (w + 1)) - np.bincount(row * (w + 1) + xe, weights=weight, minlength=h * (w + 1))
        out.append(np.round(np.cumsum(d.reshape(h, w + 1), 1)[:, :w]).astype(np.int32))
    return out[0], out[1]

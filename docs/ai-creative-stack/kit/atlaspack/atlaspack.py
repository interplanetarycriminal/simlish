#!/usr/bin/env python3
"""atlaspack: pack the textures of several materials into one shared layout, remap the UVs, and prove the result.

  python atlaspack.py pack   IN.glb --out OUT.glb [--tiling refuse|bake] [--max-repeats 8] [--mips 4] [--padding PX]
                             [--max-size 4096] [--pot] [--exclude mat,mat] [--report r.json]
  python atlaspack.py verify IN.glb OUT.glb [--mips 4] [--views 6] [--no-render] [--sheet sheet.png] [--report r.json]

pack writes base color, normal, occlusion-roughness-metallic and emissive atlases with the same layout, one set per
alpha group (mode, cutoff, sidedness). Normal maps stay linear. Tiling UVs are refused (left alone) or their repeats
are baked, and the report says which. verify matches every triangle of OUT to IN by position and compares sampled
materials, mips and renders. It does not read the packer's layout.
Exit codes: 0 pass, 1 fail, 2 needs review, 3 bad input. Needs kit/charbudget beside it.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "charbudget"))
import charbudget as cb  # noqa: E402
import gltfio as gl  # noqa: E402
import softras as sr  # noqa: E402

VERSION = "1.0.0"
ATLAS_ROLES = ("base_color", "normal", "orm", "emissive")
CHANNELS = ("base_color", "alpha", "roughness", "metallic", "occlusion", "emissive", "normal")
TOL = {"base_color": 3.0, "alpha": 3.0, "roughness": 3.0, "metallic": 3.0, "occlusion": 3.0, "emissive": 3.0, "normal": 2.0,   # 8-bit steps, degrees for normal
       "mip": 8.0, "image_mean": 0.6, "image_p999": 16.0, "image_ssim": 0.99, "density_ratio_min": 0.98}
EPS = 1e-4


class BadInput(Exception):
    pass


# ---------------------------------------------------------------------------- reading materials

class Mat:
    """One source material: its textures, factors, UV region and the reason it cannot be packed, if any."""

    def __init__(self, doc, index, cache):
        self.doc, self.i = doc, index
        m = self.m = doc.get("materials")[index]
        self.name = m.get("name") or f"material_{index}"
        p = m.get("pbrMetallicRoughness", {})
        self.base = np.array(p.get("baseColorFactor", (1, 1, 1, 1)), float)
        self.metal, self.rough = p.get("metallicFactor", 1.0), p.get("roughnessFactor", 1.0)
        self.emissive = np.array(m.get("emissiveFactor", (0, 0, 0)), float)
        ext = m.get("extensions", {})
        self.strength = ext.get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.0)
        self.unlit = "KHR_materials_unlit" in ext
        self.info = {r: i for r, i in doc.material_textures(m) if r in [x[2] for x in gl.ROLES]}
        self.normal_scale = self.info.get("normal", {}).get("scale", 1.0)
        self.occ_strength = self.info.get("occlusion", {}).get("strength", 1.0)
        self.alpha = m.get("alphaMode", "OPAQUE")
        self.cutoff = m.get("alphaCutoff", 0.5) if self.alpha == "MASK" else None
        self.double = m.get("doubleSided", False)
        self.key = (self.alpha, self.cutoff, self.double, self.unlit, self.strength)
        self.reason = None
        other = sorted(set(ext) - {"KHR_materials_emissive_strength", "KHR_materials_unlit"})
        if other:
            self.reason = f"uses {', '.join(other)}"
        sets = {i.get("extensions", {}).get("KHR_texture_transform", {}).get("texCoord", i.get("texCoord", 0)) for i in self.info.values()}
        if len(sets) > 1:
            self.reason = "its textures use different UV sets"
        self.uvset = next(iter(sets)) if sets else 0
        tr = {json.dumps(i.get("extensions", {}).get("KHR_texture_transform", {}), sort_keys=True) for i in self.info.values()}
        if len(tr) > 1:
            self.reason = "its textures use different UV transforms"
        self.img, self.wrap = {}, None
        wraps = set()
        for r, i in self.info.items():
            t = doc.get("textures")[i["index"]]
            s = doc.get("samplers")[t["sampler"]] if "sampler" in t else {}
            wraps.add((s.get("wrapS", sr.REPEAT), s.get("wrapT", sr.REPEAT)))
            src = doc.texture_image(i["index"])
            try:
                if src not in cache:
                    cache[src] = doc.image_array(src)
                self.img[r] = cache[src]
            except Exception as e:  # Pillow raises several types
                self.reason = f"its {r} image does not decode ({type(e).__name__})"
        if len(wraps) > 1:
            self.reason = "its textures use different wrap modes"
        self.wrap = next(iter(wraps)) if wraps else (sr.REPEAT, sr.REPEAT)
        self.uses = []              # (mesh, primitive, uv after transform and integer shifts, faces)
        self.region = None
        self.repeats, self.shifted, self.tiling = (1.0, 1.0), 0, "in range"
        if self.img:
            self.tw, self.th = max(a.shape[1] for a in self.img.values()), max(a.shape[0] for a in self.img.values())
            self.mw, self.mh = min(a.shape[1] for a in self.img.values()), min(a.shape[0] for a in self.img.values())
        else:
            self.tw = self.th = self.mw = self.mh = 4

    def uv(self, pr):
        """UVs of a primitive in this material's texture space."""
        a = pr["attributes"].get(f"TEXCOORD_{self.uvset}")
        if a is None:
            return None
        uv = self.doc.accessor(a).astype(float)
        info = next(iter(self.info.values()), {})
        if "KHR_texture_transform" in info.get("extensions", {}):
            uv = sr.uv_for({self.uvset: uv}, {**info, "texCoord": self.uvset})
        return uv

    def scan(self, policy, max_repeats, trim=True):
        """Work out the UV region this material needs. Sets reason when the tiling policy refuses it."""
        if self.reason:
            return
        lo, hi = np.full(2, np.inf), np.full(2, -np.inf)
        for u in self.uses:
            uv, F = u["uv"], u["F"]
            if uv is None:
                if self.img:
                    self.reason = "a primitive has no UVs"
                    return
                u["uv"] = np.full((u["n"], 2), 0.5)
                lo, hi = np.minimum(lo, 0.25), np.maximum(hi, 0.75)
                continue
            if not np.isfinite(uv).all():
                self.reason = "UVs are not finite"
                return
            # an island that sits whole tiles away is the same island: shift it home
            n = len(uv)
            g = coo_matrix((np.ones(len(F) * 3), (F.ravel(), np.roll(F, 1, 1).ravel())), shape=(n, n))
            k, lab = connected_components(g, directed=False)
            uv = uv.copy()
            for ax in (0, 1):
                if self.wrap[ax] == sr.CLAMP:
                    continue
                step = 2 if self.wrap[ax] == sr.MIRROR else 1
                mn, mx = np.full(k, np.inf), np.full(k, -np.inf)
                np.minimum.at(mn, lab, uv[:, ax])
                np.maximum.at(mx, lab, uv[:, ax])
                s = np.floor((mn + EPS) / step) * step
                s = np.where(np.isfinite(s) & ((mn < -EPS) | (mx > 1 + EPS)), s, 0)
                self.shifted += int((s != 0).sum())
                uv[:, ax] -= s[lab]
            u["uv"] = uv
            used = np.unique(F)
            lo, hi = np.minimum(lo, uv[used].min(0)), np.maximum(hi, uv[used].max(0))
        # snap tiny overshoots, then align to the coarsest texel grid of the material so copies stay exact
        size = np.array([self.mw, self.mh], float)
        a, b = np.floor(lo * size + 1e-3) / size, np.ceil(hi * size - 1e-3) / size
        if not trim and (a >= -EPS).all() and (b <= 1 + EPS).all():
            a, b = np.minimum(a, 0), np.maximum(b, 1)
        b = np.maximum(b, a + 1 / size)
        self.region = (a, b)
        self.repeats = tuple(float(x) for x in np.maximum(hi, 1) - np.minimum(lo, 0))
        out = bool((lo < -EPS).any() or (hi > 1 + EPS).any())
        if out and self.img:
            if policy == "refuse":
                self.reason, self.tiling = f"tiling UVs ({self.repeats[0]:.2f} x {self.repeats[1]:.2f} tiles), policy is refuse", "refused"
            elif max(self.repeats) > max_repeats:
                self.reason, self.tiling = f"tiling UVs ({self.repeats[0]:.2f} x {self.repeats[1]:.2f} tiles) exceed --max-repeats {max_repeats}", "refused"
            else:
                self.tiling = f"baked {self.repeats[0]:.2f} x {self.repeats[1]:.2f} tiles"
        elif self.shifted:
            self.tiling = f"in range after shifting {self.shifted} island axes by whole tiles"

    def size_px(self):
        a, b = self.region
        return max(1, int(round((b[0] - a[0]) * self.tw))), max(1, int(round((b[1] - a[1]) * self.th)))


# ---------------------------------------------------------------------------- baking cells

def sample_region(img, mat, w, h, pad, gx, gy, srgb):
    """Sample a texture over the region plus gutters. Byte copy when texels line up, else filtered in linear light.

    Returns float (H, W, 4) with RGB decoded for sRGB textures, and whether the copy was exact."""
    a, b = mat.region
    th, tw = img.shape[:2]
    X = np.arange(-pad, gx - pad) + 0.5
    Y = np.arange(-pad, gy - pad) + 0.5
    u = a[0] + X * (b[0] - a[0]) / w
    v = a[1] + Y * (b[1] - a[1]) / h
    tx, ty = u * tw - 0.5, v * th - 0.5
    exact = bool(np.abs(tx - np.round(tx)).max() < 1e-4 and np.abs(ty - np.round(ty)).max() < 1e-4)
    if exact:
        ix = sr.wrap_index(np.round(tx).astype(np.int64), tw, mat.wrap[0])
        iy = sr.wrap_index(np.round(ty).astype(np.int64), th, mat.wrap[1])
        return sr.decode(img[np.ix_(iy, ix)], srgb), True
    # box prefilter when shrinking: average several bilinear taps per texel
    f = max(1, int(math.ceil(max(tw * (b[0] - a[0]) / w, th * (b[1] - a[1]) / h) - 1e-6)))
    dec = sr.decode(img, srgb)
    acc = 0
    for j in range(f):
        for i in range(f):
            U, V = np.meshgrid(u + ((i + 0.5) / f - 0.5) * (b[0] - a[0]) / w, v + ((j + 0.5) / f - 0.5) * (b[1] - a[1]) / h)
            acc = acc + sr.bilinear(dec, U, V, mat.wrap)
    return acc / (f * f), False


def footprint(mat, w, h, pad, gx, gy):
    """Texels of the cell that the material's triangles touch (strict) and those bilinear sampling may read (support)."""
    a, b = mat.region
    strict = np.zeros((gy, gx), bool)
    for u in mat.uses:
        px = (u["uv"] - a) / (b - a) * [w, h] + pad
        uvn = px / [gx, gy]
        c = sr.coverage(uvn, u["F"], gx * 2, gy * 2)[0] > 0
        strict |= c[0::2, 0::2] | c[1::2, 0::2] | c[0::2, 1::2] | c[1::2, 1::2]
        tri = px[u["F"]]
        for pts in (tri.reshape(-1, 2), tri.mean(1), (tri[:, 0] + tri[:, 1]) / 2, (tri[:, 1] + tri[:, 2]) / 2, (tri[:, 2] + tri[:, 0]) / 2):
            ix, iy = np.clip(np.floor(pts[:, 0] - 1e-7), 0, gx - 1).astype(int), np.clip(np.floor(pts[:, 1] - 1e-7), 0, gy - 1).astype(int)
            strict[iy, ix] = True
    return strict, binary_dilation(strict, np.ones((3, 3), bool))


def encode8(x):
    return np.clip(np.floor(x * 255 + 0.5), 0, 255).astype(np.uint8)


def bake_cell(mat, w, h, pad, gx, gy, roles):
    """{role: uint8 array (gy, gx, 4)} for one material, gutters dilated from the nearest used texel."""
    out, exact = {}, {}
    ones = np.ones((gy, gx, 4))

    def tex(role, srgb):
        if role in mat.img:
            x, e = sample_region(mat.img[role], mat, w, h, pad, gx, gy, srgb)
            exact[role] = e
            return x
        return None
    for role in roles:
        if role == "base_color":
            t = tex("base_color", True)
            x = (ones if t is None else t) * mat.base
            x = np.concatenate([sr.linear_to_srgb(np.clip(x[..., :3], 0, 1)), np.clip(x[..., 3:], 0, 1)], -1)
        elif role == "normal":
            t = tex("normal", False)
            if t is None:
                x = np.broadcast_to(np.array([128 / 255, 128 / 255, 1.0, 1.0]), (gy, gx, 4))
            elif exact["normal"] and mat.normal_scale == 1.0:
                x = t                                            # the stored vector, untouched
            else:
                n = t[..., :3] * 2 - 1
                n[..., :2] *= mat.normal_scale
                n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
                x = np.concatenate([n * 0.5 + 0.5, np.ones((gy, gx, 1))], -1)
        elif role == "orm":
            x = np.ones((gy, gx, 4))
            t = tex("occlusion", False)
            if t is not None:
                x[..., 0] = 1 + mat.occ_strength * (t[..., 0] - 1)
            t = tex("metallic_roughness", False)
            x[..., 1] = mat.rough * (1 if t is None else t[..., 1])
            x[..., 2] = mat.metal * (1 if t is None else t[..., 2])
        else:
            t = tex("emissive", True)
            x = np.ones((gy, gx, 4))
            x[..., :3] = sr.linear_to_srgb(np.clip((1 if t is None else t[..., :3]) * mat.emissive, 0, 1))
        out[role] = encode8(x)
    strict, support = footprint(mat, w, h, pad, gx, gy)
    if strict.any() and not support.all():
        idx = distance_transform_edt(~strict, return_distances=False, return_indices=True)
        for role in out:
            out[role] = np.where(support[..., None], out[role], out[role][idx[0], idx[1]])
    return out, exact


# ---------------------------------------------------------------------------- layout

def skyline(items, width):
    """Bottom-left skyline packing of (w, h) blocks into a fixed width. Returns positions and height, tallest first."""
    sky = [(0, 0, width)]      # x, y, w
    pos = {}
    for k in sorted(range(len(items)), key=lambda k: (-items[k][1], -items[k][0], k)):
        w, h = items[k]
        best = None
        for s in range(len(sky)):
            x = sky[s][0]
            if x + w > width:
                break
            y, left, j = 0, w, s
            while left > 0:
                y = max(y, sky[j][1])
                left -= sky[j][2]
                j += 1
            if best is None or (y + h, x) < (best[0], best[1]):
                best = (y + h, x, y)
        if best is None:
            return None, None
        top, x, y = best
        pos[k] = (x, y)
        new = []
        for sx, sy, sw in sky:
            e = sx + sw
            if e <= x or sx >= x + w:
                new.append((sx, sy, sw))
            else:
                if sx < x:
                    new.append((sx, sy, x - sx))
                if e > x + w:
                    new.append((x + w, sy, e - x - w))
        new.append((x, top, w))
        new.sort()
        sky = []
        for seg in new:
            if sky and sky[-1][1] == seg[1] and sky[-1][0] + sky[-1][2] == seg[0]:
                sky[-1] = (sky[-1][0], seg[1], sky[-1][2] + seg[2])
            else:
                sky.append(seg)
    return [pos[k] for k in range(len(items))], max(y for _, y, _ in sky)


def layout(sizes, block, max_size, pot):
    """Pack padded cells (already multiples of block). Returns (positions, width, height) in pixels with the least area."""
    it = [(w // block, h // block) for w, h in sizes]
    lim = max_size // block
    best = None
    widths = range(max(w for w, _ in it), min(lim, sum(w for w, _ in it)) + 1)
    if pot:
        widths = [2**k // block for k in range(1, 16) if 2**k % block == 0 and 2**k // block >= max(w for w, _ in it) and 2**k <= max_size]
    for W in widths:
        pos, H = skyline(it, W)
        if pos is None:
            continue
        hp = H * block
        if pot:
            hp = 2 ** math.ceil(math.log2(hp))
        if hp > max_size:
            continue
        key = (W * block * hp, max(W * block, hp))
        if best is None or key < best[0]:
            best = (key, [(x * block, y * block) for x, y in pos], W * block, hp)
    return None if best is None else best[1:]


# ---------------------------------------------------------------------------- pack

def pack(src, out, tiling="refuse", max_repeats=8, mips=4, padding=None, max_size=4096, pot=False, exclude=(), trim=True):
    doc = gl.Gltf.load(src)
    if any(e in doc.js.get("extensionsUsed", []) for e in gl.COMPRESSED):
        raise BadInput("compressed geometry is not supported")
    cache = {}
    mats = {}
    for mi, m in enumerate(doc.get("meshes")):
        for pi, pr in enumerate(m["primitives"]):
            i = pr.get("material")
            if i is None:
                continue
            if i not in mats:
                mats[i] = Mat(doc, i, cache)
            F = doc.primitive_indices(pr)
            mt = mats[i]
            if F is None:
                mt.reason = "drawn as points or lines"
                continue
            if "KHR_materials_variants" in pr.get("extensions", {}):
                mt.reason = "uses material variants"
            if any(k.startswith("TEXCOORD") for t in pr.get("targets", []) for k in t):
                mt.reason = "morphs its UVs"
            mt.uses.append({"mesh": mi, "prim": pi, "F": F, "uv": mt.uv(pr), "n": doc.get("accessors")[pr["attributes"]["POSITION"]]["count"]})
    if not mats:
        raise BadInput("the file has no materials in use")
    for mt in mats.values():
        if mt.name in exclude:
            mt.reason = "excluded on the command line"
        mt.scan(tiling, max_repeats, trim)
    groups = {}
    for mt in mats.values():
        if mt.reason is None:
            groups.setdefault(mt.key, []).append(mt)
    for k, g in list(groups.items()):
        if len(g) < 2:
            g[0].reason = f"alone in its group ({k[0]}{'' if k[1] is None else f' {k[1]}'}{', double-sided' if k[2] else ''}), nothing to combine"
            del groups[k]
    block = 2**mips
    pad = block if padding is None else padding
    rep = {"tool": "atlaspack pack", "version": VERSION, "source": Path(src).name, "settings": {"tiling": tiling, "max_repeats": max_repeats, "mips": mips, "padding_px": pad, "block_px": block, "max_size": max_size, "pot": pot, "trim": trim},
           "groups": [], "left_alone": [{"material": m.name, "reason": m.reason} for m in mats.values() if m.reason]}
    cell_of = {}
    js = doc.js
    doc.single_buffer()
    samp = doc.push("samplers", {"magFilter": 9729, "minFilter": 9987, "wrapS": sr.CLAMP, "wrapT": sr.CLAMP})
    for gi, (key, g) in enumerate(sorted(groups.items(), key=lambda kv: str(kv[0]))):
        g.sort(key=lambda m: m.i)
        scale = 1.0
        while True:
            dims, sizes = [], []
            for m in g:
                w, h = m.size_px()
                w, h = max(1, round(w * scale)), max(1, round(h * scale))
                dims.append((w, h))
                sizes.append((math.ceil((w + 2 * pad) / block) * block, math.ceil((h + 2 * pad) / block) * block))
            lay = layout(sizes, block, max_size, pot)
            if lay is not None:
                break
            scale /= 2
            if scale < 1 / 64:
                raise BadInput(f"the {key[0]} group does not fit in {max_size} px")
        pos, AW, AH = lay
        roles = ["base_color"]
        if any("normal" in m.img for m in g):
            roles.append("normal")
        if any(r in m.img for m in g for r in ("metallic_roughness", "occlusion")) or len({(m.rough, m.metal) for m in g}) > 1:
            roles.append("orm")
        if any(m.emissive.any() for m in g):
            roles.append("emissive")
        atl = {r: np.zeros((AH, AW, 4), np.uint8) for r in roles}
        atl["base_color"][..., 3] = 255
        if "normal" in atl:
            atl["normal"][:] = (128, 128, 255, 255)
        rows = []
        for m, (w, h), (gx, gy), (x, y) in zip(g, dims, sizes, pos):
            cells, exact = bake_cell(m, w, h, pad, gx, gy, roles)
            for r in roles:
                atl[r][y:y + gy, x:x + gx] = cells[r]
            cell_of[m.i] = (np.array([x + pad, y + pad], float), np.array([w, h], float), np.array([AW, AH], float), m.region, gi)
            rows.append({"material": m.name, "cell_px": [x, y, gx, gy], "content_px": [x + pad, y + pad, w, h], "uv_region": [r_.tolist() for r_ in m.region], "tiling": m.tiling,
                         "texel_scale": scale, "byte_exact_copy": exact})
        name = f"atlas_{gi}_{key[0].lower()}"
        tid = {}
        for r in roles:
            arr = atl[r] if (r == "base_color" and key[0] != "OPAQUE") else atl[r][..., :3]
            b = io.BytesIO()
            Image.fromarray(arr).save(b, "PNG", optimize=True)
            tid[r] = doc.push("textures", {"source": doc.add_image(b.getvalue(), f"{name}_{r}"), "sampler": samp, "name": f"{name}_{r}"})
        m0 = g[0]
        mat = {"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": tid["base_color"]}}}
        if "orm" in tid:
            mat["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": tid["orm"]}
            if any("occlusion" in m.img for m in g):
                mat["occlusionTexture"] = {"index": tid["orm"]}
        else:
            mat["pbrMetallicRoughness"].update(metallicFactor=m0.metal, roughnessFactor=m0.rough)
        if "normal" in tid:
            mat["normalTexture"] = {"index": tid["normal"]}
        if "emissive" in tid:
            mat["emissiveTexture"], mat["emissiveFactor"] = {"index": tid["emissive"]}, [1, 1, 1]
        if key[0] != "OPAQUE":
            mat["alphaMode"] = key[0]
        if key[1] is not None:
            mat["alphaCutoff"] = key[1]
        if key[2]:
            mat["doubleSided"] = True
        ext = {}
        if key[3]:
            ext["KHR_materials_unlit"] = {}
        if key[4] != 1.0:
            ext["KHR_materials_emissive_strength"] = {"emissiveStrength": key[4]}
        if ext:
            mat["extensions"] = ext
        new_index = doc.push("materials", mat)
        area = sum(w * h for w, h in dims)
        rep["groups"].append({"atlas": name, "alpha_mode": key[0], "alpha_cutoff": key[1], "double_sided": key[2], "size_px": [AW, AH], "roles": roles, "materials": [m.name for m in g],
                              "occupancy": area / (AW * AH), "texel_scale": scale, "cells": rows, "material_index": new_index})
    # rewrite primitives: remap UVs, merge inside each mesh
    by_prim = {(u["mesh"], u["prim"]): (mats[i], u) for i in cell_of for u in mats[i].uses}
    for mi, m in enumerate(js["meshes"]):
        keep, merge = [], {}
        for pi, pr in enumerate(m["primitives"]):
            if (mi, pi) not in by_prim:
                keep.append(pr)
                continue
            mt, u = by_prim[(mi, pi)]
            gi = cell_of[mt.i][4]
            sig = (gi, tuple(sorted(k for k in pr["attributes"] if k != f"TEXCOORD_{mt.uvset}")), id(pr) if pr.get("targets") else None)
            merge.setdefault(sig, []).append((pr, mt, u))
        for (gi, names, morph), items in merge.items():
            attr, faces, off = {k: [] for k in names if k != "TEXCOORD_0"}, [], 0     # further UV sets (lightmaps) travel along
            uvs = []
            for pr, mt, u in items:
                used = np.unique(u["F"])
                back = np.full(u["n"], -1)
                back[used] = np.arange(len(used))
                if morph is not None:
                    used, back = np.arange(u["n"]), np.arange(u["n"])
                o, size, A, (a, b), _ = cell_of[mt.i]
                uvs.append(((o + (u["uv"] - a) / (b - a) * size) / A)[used])
                for k in attr:
                    attr[k].append(doc.accessor(pr["attributes"][k])[used])
                faces.append(back[u["F"]] + off)
                off += len(used)
            at = {}
            for k, v in attr.items():
                x = np.concatenate(v)
                if k == "POSITION":
                    at[k] = doc.add_accessor(x, "VEC3", target=34962, minmax=True)
                elif k.startswith("JOINTS"):
                    at[k] = doc.add_accessor(x, "VEC4", 5121 if x.max() < 256 else 5123, target=34962)
                else:
                    at[k] = doc.add_accessor(x, f"VEC{x.shape[1]}", target=34962)
            at["TEXCOORD_0"] = doc.add_accessor(np.concatenate(uvs), "VEC2", target=34962)
            F = np.concatenate(faces)
            new = {"attributes": at, "indices": doc.add_accessor(F.ravel(), "SCALAR", 5123 if off < 65535 else 5125, target=34963), "material": rep["groups"][gi]["material_index"]}
            if morph is not None:
                new["targets"] = items[0][0]["targets"]
            keep.append(new)
        m["primitives"] = keep
    used_ext = {e for mt in js["materials"] for e in mt.get("extensions", {})} | {e for mt in js["materials"] for _, i in doc.material_textures(mt) for e in i.get("extensions", {})}
    doc.compact()
    used_ext = {e for mt in doc.get("materials") for e in mt.get("extensions", {})} | {e for mt in doc.get("materials") for _, i in doc.material_textures(mt) for e in i.get("extensions", {})}
    for key_ in ("extensionsUsed", "extensionsRequired"):
        if key_ in js:
            js[key_] = [e for e in js[key_] if e in used_ext or not e.startswith(("KHR_materials", "KHR_texture_transform"))]
            if not js[key_]:
                del js[key_]
    need = sorted(used_ext - set(js.get("extensionsUsed", [])))
    if need:
        js["extensionsUsed"] = js.get("extensionsUsed", []) + need
    for g in rep["groups"]:
        g.pop("material_index")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    rep["before"], rep["after"] = summary(src), summary(out)
    rep["note"] = "draw calls are estimates from primitives; texture memory is an estimate from dimensions with full mips"
    return rep


def summary(path):
    c = cb.census(path)[2]
    t = c["textures"]["gpu_bytes_with_mips"]
    return {"materials": c["materials"]["used"], "primitives": c["geometry"]["primitives_rendered"], "draws_main_estimate": c["draw_estimate"]["main_total"], "measured_draw_calls": None, "images": c["textures"]["images_used"],
            "texture_bytes_RGBA8_mips": t["RGBA8"], "texture_bytes_BC7_mips": t["BC7"], "file_bytes": c["file"]["bytes"], "triangles": c["geometry"]["triangles_rendered"], "vertices": c["geometry"]["vertices_rendered"]}


# ---------------------------------------------------------------------------- verify

def collect(doc):
    """Every triangle with its node, material, local positions and UVs."""
    out = []
    for ni, n in enumerate(doc.get("nodes")):
        if "mesh" not in n:
            continue
        for pi, pr in enumerate(doc.get("meshes")[n["mesh"]]["primitives"]):
            F = doc.primitive_indices(pr)
            if F is None or not len(F):
                continue
            P = doc.accessor(pr["attributes"]["POSITION"]).astype(float)
            uvs, k = {}, 0
            while f"TEXCOORD_{k}" in pr["attributes"]:
                uvs[k] = doc.accessor(pr["attributes"][f"TEXCOORD_{k}"]).astype(float)
                k += 1
            col = doc.accessor(pr["attributes"]["COLOR_0"]).astype(float) if "COLOR_0" in pr["attributes"] else None
            inf = doc.influences(pr)
            out.append({"node": ni, "prim": pi, "P": P, "F": F, "uvs": uvs, "col": col, "inf": inf, "material": pr.get("material")})
    return out


def keys(prims):
    """{key bytes: [(prim list index, face)]}"""
    d = {}
    for k, p in enumerate(prims):
        q = np.round(p["P"][p["F"]].reshape(len(p["F"]), 9) * 1e5).astype(np.int64)
        for f in range(len(q)):
            d.setdefault((p["node"], q[f].tobytes()), []).append((k, f))
    return d


def evaluate(doc, p, mats, faces, bary):
    """Material channels at barycentric points of given faces of one primitive."""
    mi = p["material"]
    mat = mats[mi] if mi is not None else None
    if mat is None:
        mat = {"info": {}, "tex": {}, "base": np.ones(4), "metal": 1.0, "rough": 1.0, "emissive": np.zeros(3), "normal_scale": 1.0, "occ_strength": 1.0}
    F = p["F"][faces]

    def interp(a):
        return np.einsum("nk,nkd->nd", bary, a[F])
    uvs = {r: interp(sr.uv_for(p["uvs"], i)) for r, i in mat["info"].items()}
    return sr.material_at(mat, uvs, None, np.ones((len(faces), 4)))


def flat_lists(doc):
    cache = {}
    return [sr.load_material(doc, i, cache) for i in range(len(doc.get("materials")))]


def steps(a, b, srgb=False):
    if srgb:
        a, b = sr.linear_to_srgb(np.clip(a, 0, 1)), sr.linear_to_srgb(np.clip(b, 0, 1))
    d = np.abs(a - b) * 255
    return d.max(-1) if d.ndim > 1 else d


def verify(before, after, mips=4, views=6, render=True, sheet=None, tol=None, seed=11, samples=8):
    tol = {**TOL, **(tol or {})}
    A, B = gl.Gltf.load(before), gl.Gltf.load(after)
    rows, meas = [], {}

    def add(check, verdict, measured=None, target=None, note=None):
        rows.append({"check": check, "verdict": verdict, "measured": measured, "target": target, **({"note": note} if note else {})})
    pa, pb = collect(A), collect(B)
    ka = keys(pa)
    kb = keys(pb)
    na, nb = sum(len(p["F"]) for p in pa), sum(len(p["F"]) for p in pb)
    miss = sum(len(v) for k, v in kb.items() if k not in ka) + sum(len(v) for k, v in ka.items() if k not in kb)
    amb = sum(len(v) for k, v in kb.items() if len(v) > 1 or len(ka.get(k, ())) > 1)
    add("triangles_kept", "PASS" if na == nb and miss == 0 else "FAIL", {"before": na, "after": nb, "unmatched": miss}, 0, "matched by node and local positions, not by the packer's records")
    pairs = [(ka[k][0], v[0]) for k, v in kb.items() if k in ka and len(v) == 1 and len(ka[k]) == 1]
    add("triangles_unambiguous", "PASS" if amb <= 0.05 * nb else "UNKNOWN", amb, int(0.05 * nb), "coincident triangles cannot be paired and are not sampled")
    if not pairs:
        add("sampling", "UNKNOWN", None, None, "no triangle could be matched")
        return done(rows, meas, before, after)
    ia = np.array([[x[0][0], x[0][1], x[1][0], x[1][1]] for x in pairs])
    ma, mb = flat_lists(A), flat_lists(B)
    # alpha groups
    bad, checked = {}, set()
    for a, b in {(int(a), int(b)) for a, b in ia[:, [0, 2]]}:
        x = A.get("materials")[pa[a]["material"]] if pa[a]["material"] is not None else {}
        y = B.get("materials")[pb[b]["material"]] if pb[b]["material"] is not None else {}
        sa = (x.get("alphaMode", "OPAQUE"), x.get("alphaCutoff", 0.5) if x.get("alphaMode") == "MASK" else None, x.get("doubleSided", False), "KHR_materials_unlit" in x.get("extensions", {}))
        sbb = (y.get("alphaMode", "OPAQUE"), y.get("alphaCutoff", 0.5) if y.get("alphaMode") == "MASK" else None, y.get("doubleSided", False), "KHR_materials_unlit" in y.get("extensions", {}))
        checked.add(x.get("name"))
        if sa != sbb:
            bad[str(x.get("name"))] = [str(sa), str(sbb)]
    add("alpha_groups", "FAIL" if bad else "PASS", bad, {}, "alpha mode, cutoff, sidedness and unlit kept per triangle")
    # skin data
    sk = 0
    for a, b in {(int(a), int(b)) for a, b in ia[:, [0, 2]]}:
        sel = (ia[:, 0] == a) & (ia[:, 2] == b)
        if (pa[a]["inf"] is None) != (pb[b]["inf"] is None):
            sk += int(sel.sum())
        elif pa[a]["inf"] is not None:
            fa, fb = pa[a]["F"][ia[sel, 1]].ravel(), pb[b]["F"][ia[sel, 3]].ravel()
            wa, wb = pa[a]["inf"][1][fa], pb[b]["inf"][1][fb]
            ja, jb = np.where(wa > 0, pa[a]["inf"][0][fa], 0), np.where(wb > 0, pb[b]["inf"][0][fb], 0)
            sk += int((np.abs(wa - wb).max(1) > 1e-5).sum() + (ja != jb).any(1).sum())
    names = lambda d: ([a.get("name") for a in d.get("animations")], [len(s["joints"]) for s in d.get("skins")])
    add("skin_and_clips_kept", "PASS" if sk == 0 and names(A) == names(B) else "FAIL", {"vertices_changed": sk, "clips": names(B)[0]}, 0)
    # per-texel sampling
    rng = np.random.default_rng(seed)
    errs = {c: [] for c in CHANNELS}
    owner = {}
    by_mat = {}
    for (a, b) in sorted({(int(a), int(b)) for a, b in ia[:, [0, 2]]}):
        sel = np.nonzero((ia[:, 0] == a) & (ia[:, 2] == b))[0]
        r = rng.random((len(sel) * samples, 2))
        fl = r.sum(1) > 1
        r[fl] = 1 - r[fl]
        bary = np.stack([1 - r.sum(1), r[:, 0], r[:, 1]], 1)
        # corners and edge midpoints too: that is where a wrong offset or a missing gutter shows
        fix = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [0.5, 0.5, 0], [0, 0.5, 0.5], [0.5, 0, 0.5]]) * 0.998 + 0.002 / 3
        bary = np.concatenate([bary, np.tile(fix, (len(sel), 1))])
        fa = np.concatenate([np.repeat(ia[sel, 1], samples), np.repeat(ia[sel, 1], 6)])
        fb = np.concatenate([np.repeat(ia[sel, 3], samples), np.repeat(ia[sel, 3], 6)])
        x, y = evaluate(A, pa[a], ma, fa, bary), evaluate(B, pb[b], mb, fb, bary)
        mode = ma[pa[a]["material"]]["alpha"] if pa[a]["material"] is not None else "OPAQUE"
        e = {"base_color": steps(x["base"][:, :3], y["base"][:, :3], True), "alpha": steps(x["base"][:, 3], y["base"][:, 3]) if mode != "OPAQUE" else np.zeros(len(fa)),
             "roughness": steps(x["rough"], y["rough"]), "metallic": steps(x["metal"], y["metal"]), "occlusion": steps(x["occ"], y["occ"]), "emissive": steps(x["emissive"], y["emissive"], True),
             "normal": np.degrees(np.arccos(np.clip((x["normal"] * y["normal"]).sum(1), -1, 1)))}
        nm = A.get("materials")[pa[a]["material"]].get("name") if pa[a]["material"] is not None else "(none)"
        owner.setdefault(b, []).append((a, nm, ia[sel, 3]))
        for c in CHANNELS:
            errs[c].append(e[c])
            by_mat.setdefault(nm, {}).setdefault(c, []).append(e[c])
    n_s = sum(len(v) for v in errs["base_color"])
    for c in CHANNELS:
        v = np.concatenate(errs[c])
        p = float(np.quantile(v, 0.999))
        w = max(((n, float(np.quantile(np.concatenate(d[c]), 0.999))) for n, d in by_mat.items()), key=lambda t: t[1])
        meas.setdefault("sampling", {})[c] = {"mean": float(v.mean()), "p99.9": p, "max": float(v.max()), "worst_material": w[0] if w[1] > 0 else None}
        add(f"sampling_{c}", "PASS" if p <= tol[c] else "FAIL", p, tol[c], f"99.9th percentile over {n_s} points, {'degrees' if c == 'normal' else '8-bit steps'}; worst: {w[0]} {w[1]:.2f}")
    # texel density per source material
    dens = {}
    for (b, items) in owner.items():
        for a, nm, fb in items:
            sel = (ia[:, 0] == a) & (ia[:, 2] == b)
            for doc, pp, mm, idx, key in ((A, pa[a], ma, ia[sel, 1], "before"), (B, pb[b], mb, ia[sel, 3], "after")):
                mi = pp["material"]
                info = mm[mi]["info"].get("base_color") if mi is not None else None
                if info is None:
                    continue
                uv = sr.uv_for(pp["uvs"], info)[pp["F"][idx]]
                P = pp["P"][pp["F"][idx]]
                wa = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
                s = mm[mi]["tex"]["base_color"].size
                ua = np.abs((uv[:, 1, 0] - uv[:, 0, 0]) * (uv[:, 2, 1] - uv[:, 0, 1]) - (uv[:, 1, 1] - uv[:, 0, 1]) * (uv[:, 2, 0] - uv[:, 0, 0]))
                ok_ = (wa > 1e-14) & (ua > 1e-14)
                if ok_.any():
                    dens.setdefault(nm, {}).setdefault(key, []).append(np.sqrt(ua[ok_] * s[0] * s[1] / wa[ok_]))
    td = {}
    for nm, d in dens.items():
        if "before" in d and "after" in d:
            x, y = float(np.median(np.concatenate(d["before"]))), float(np.median(np.concatenate(d["after"])))
            td[nm] = {"before": x, "after": y, "ratio": y / x}
    meas["texel_density"] = td
    worst = min((v["ratio"] for v in td.values()), default=None)
    add("texel_density", "UNKNOWN" if worst is None else "PASS" if worst >= tol["density_ratio_min"] else "FAIL", worst, tol["density_ratio_min"], "smallest after/before ratio of median texels per unit length, per source material")
    # atlases: disjoint footprints and mip bleed. An atlas is a material of AFTER that carries triangles of 2 or more source materials.
    per_mat = {}
    for b, items in owner.items():
        for a, nm, fb in items:
            per_mat.setdefault(pb[b]["material"], {}).setdefault(nm, []).append((b, fb))
    atlases = {m: d for m, d in per_mat.items() if m is not None and len(d) > 1}
    meas["atlases"] = []
    over_total, bleed_worst, first = 0, {}, None
    for m, d in atlases.items():
        info = mb[m]["info"]
        r0 = "base_color" if "base_color" in info else next(iter(info))
        H, Wd = mb[m]["tex"][r0].base.shape[:2]
        foot, pts = {}, {}
        rec = {"material": mb[m]["name"], "size": [Wd, H], "sources": sorted(str(x) for x in d), "bleed_8bit_steps": {}}
        for nm, lst in d.items():
            f = np.zeros((H, Wd), bool)
            ps = []
            for b, fb in lst:
                uv = sr.uv_for(pb[b]["uvs"], info[r0])
                if uv.min() < -1e-4 or uv.max() > 1 + 1e-4:
                    rec["uv_outside"] = True
                c = sr.coverage(uv, pb[b]["F"][fb], Wd * 2, H * 2)[0] > 0
                f |= c[0::2, 0::2] | c[1::2, 0::2] | c[0::2, 1::2] | c[1::2, 1::2]
                t3 = uv[pb[b]["F"][fb]] * [Wd, H]
                for q in (t3.reshape(-1, 2), t3.mean(1), (t3[:, 0] + t3[:, 1]) / 2, (t3[:, 1] + t3[:, 2]) / 2, (t3[:, 2] + t3[:, 0]) / 2):
                    q = np.ceil(q - 1e-3).astype(int) - 1      # a point on a texel boundary belongs to the texel it closes
                    f[np.clip(q[:, 1], 0, H - 1), np.clip(q[:, 0], 0, Wd - 1)] = True
                r = rng.random((len(fb) * 4, 2))
                fl = r.sum(1) > 1
                r[fl] = 1 - r[fl]
                q = np.einsum("nk,nkd->nd", np.concatenate([np.stack([1 - r.sum(1), r[:, 0], r[:, 1]], 1), np.tile(np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1.0]]), (len(fb), 1))]),
                              np.concatenate([uv[pb[b]["F"][np.repeat(fb, 4)]], uv[pb[b]["F"][np.repeat(fb, 3)]]]))
                ps.append(q)
            foot[nm] = f
            pts[nm] = np.concatenate(ps)
        total = sum(f.astype(int) for f in foot.values())
        over = int((total > 1).sum())
        over_total += over
        rec["texels_claimed_by_two_materials"] = over
        # every material alone, spread over the whole sheet from its own texels: what its mips would be with infinite padding
        for role in info:
            full = mb[m]["tex"][role].base
            real = sr.mip_chain(full)
            res = {}
            for nm, f in foot.items():
                if not f.any():
                    continue
                own = binary_dilation(f, np.ones((3, 3), bool))
                # two fair ways to fill the space around an island: from its used texels, or from those plus the ring
                # that bilinear filtering reads. A sample is clean if it agrees with either.
                alone = []
                for seed_ in (f, own):
                    idx = distance_transform_edt(~seed_, return_distances=False, return_indices=True)
                    alone.append(sr.mip_chain(np.where(own[..., None], full, full[idx[0], idx[1]])))
                for k in range(0, min(len(real), mips + 4)):
                    x = sr.bilinear(real[k], pts[nm][:, 0], pts[nm][:, 1], (sr.CLAMP, sr.CLAMP))
                    e = np.min([steps(x[:, :3], sr.bilinear(y[k], pts[nm][:, 0], pts[nm][:, 1], (sr.CLAMP, sr.CLAMP))[:, :3], role in gl.SRGB_ROLES) for y in alone], 0)
                    res[k] = max(res.get(k, 0.0), float(np.quantile(e, 0.999)))
            rec["bleed_8bit_steps"][role] = {str(k): v for k, v in res.items()}
            for k, v in res.items():
                bleed_worst[k] = max(bleed_worst.get(k, 0.0), v)
        meas["atlases"].append(rec)
    if atlases:
        add("cells_disjoint", "PASS" if over_total == 0 else "FAIL", over_total, 0, "texels used by two source materials")
        worst_k = max((v for k, v in bleed_worst.items() if k <= mips), default=0.0)
        first = next((k for k in sorted(bleed_worst) if bleed_worst[k] > tol["mip"]), None)
        meas["mip_bleed"] = {"worst_per_level": {str(k): v for k, v in sorted(bleed_worst.items())}, "first_level_over_tolerance": first}
        add("mip_bleed", "PASS" if worst_k <= tol["mip"] else "FAIL", worst_k, tol["mip"], f"mips 0 to {mips} against each material alone, 8-bit steps at the 99.9th percentile; first level over tolerance: {first}")
        add("atlas_uvs_in_range", "FAIL" if any(r.get("uv_outside") for r in meas["atlases"]) else "PASS")
    else:
        add("cells_disjoint", "N/A", None, 0, "no atlas in the file")
        add("mip_bleed", "N/A", None, tol["mip"], "no atlas in the file")
    meas["before"], meas["after"] = summary(before), summary(after)
    add("fewer_materials", "PASS" if meas["after"]["materials"] < meas["before"]["materials"] else "FAIL", [meas["before"]["materials"], meas["after"]["materials"]], None, "before, after")
    if render:
        compare_images(A, B, views, tol, add, meas, sheet)
    else:
        add("images", "UNKNOWN", None, None, "not rendered (--no-render)")
    return done(rows, meas, before, after)


def compare_images(A, B, views, tol, add, meas, sheet):
    from skimage.metrics import structural_similarity
    da, db = sr.draws_from(A), sr.draws_from(B)
    w, h = 280, 400
    shots, stats = [], []
    cams = [(f"yaw {int(y)}", sr.orbit(da, y, aspect=w / h), w, h) for y in np.arange(views) * 360 / views + 20]
    near = sr.orbit(da, 20, aspect=w / h)
    for d, label in ((4.0, "far"), (11.0, "very far")):      # small on screen, so the lower mips are used
        P = np.concatenate([x["P"] for x in da])
        c = (P.min(0) + P.max(0)) / 2
        cams.append((label, sr.camera(c + (near["eye"] - c) * d, c, 28), w, h))
    for label, cam, ww, hh in cams:
        x, y = sr.render(da, cam, ww, hh), sr.render(db, cam, ww, hh)
        diff = np.abs(x.astype(int) - y.astype(int)).max(-1)
        fg = diff[(x != sr.render([], cam, ww, hh)).any(-1) | (diff > 0)]
        stats.append({"view": label, "mean_abs": float(np.abs(x.astype(int) - y.astype(int)).mean()), "subject_mean_abs": float(fg.mean()) if len(fg) else 0.0, "p99.9": float(np.quantile(diff, 0.999)), "max": int(diff.max()),
                      "ssim": float(structural_similarity(x, y, channel_axis=2))})
        shots.append((x, y, diff))
    meas["images"] = stats
    bad = [s["view"] for s in stats if s["mean_abs"] > tol["image_mean"] or s["p99.9"] > tol["image_p999"] or s["ssim"] < tol["image_ssim"]]
    add("images", "FAIL" if bad else "PASS", {"mean_abs_max": max(s["mean_abs"] for s in stats), "p99.9_max": max(s["p99.9"] for s in stats), "ssim_min": min(s["ssim"] for s in stats)},
        {"mean_abs": tol["image_mean"], "p99.9": tol["image_p999"], "ssim": tol["image_ssim"]}, f"{len(stats)} views rendered from both files" + (f"; over tolerance: {', '.join(bad)}" if bad else ""))
    if sheet:
        draw_sheet(A, B, shots, stats, meas, sheet)


def draw_sheet(A, B, shots, stats, meas, dst):
    from PIL import ImageDraw
    from sheet import BG, DIM, INK, font
    pick = [0, 2, 4, len(shots) - 2] if len(shots) >= 6 else list(range(min(4, len(shots))))
    h, w = shots[0][0].shape[:2]
    cols = len(pick)
    atl = []
    for m in meas["atlases"]:
        mat = next(x for x in B.get("materials") if x.get("name") == m["material"])
        for role, info in B.material_textures(mat):
            img = B.image_array(B.texture_image(info["index"]))[..., :3]
            if role == "occlusion":
                continue
            atl.append((f"{'orm' if role == 'metallic_roughness' else role.replace('_', ' ')}  {img.shape[1]} x {img.shape[0]}", img))
    th = 300
    W = 40 + cols * (w + 10) + 10
    tiles, x, y, rows_h = [], 30, 0, th + 46
    for lab, img in atl:
        tw = int(img.shape[1] * th / img.shape[0])
        if x + tw > W - 20:
            x, y = 30, y + rows_h
        tiles.append((lab, img, x, y, tw))
        x += max(tw, 170) + 14
    H = 96 + 3 * (h + 8) + 70 + y + rows_h
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    b, a = meas["before"], meas["after"]
    d.text((30, 20), "Atlas proof: before, after, difference x 16", font=font(26, True), fill=INK)
    d.text((30, 58), f"materials {b['materials']} to {a['materials']}    primitives {b['primitives']} to {a['primitives']}    images {b['images']} to {a['images']}    textures {b['texture_bytes_RGBA8_mips'] / 2**20:.1f} to {a['texture_bytes_RGBA8_mips'] / 2**20:.1f} MiB (RGBA8, mips, estimate)", font=font(15), fill=DIM)
    for c, k in enumerate(pick):
        for r, pic in enumerate((shots[k][0], shots[k][1], np.clip(shots[k][2] * 16, 0, 255).astype(np.uint8)[..., None].repeat(3, 2))):
            im.paste(Image.fromarray(pic), (30 + c * (w + 10), 92 + r * (h + 8)))
        s = stats[k]
        d.text((36 + c * (w + 10), 92 + 2 * (h + 8) + 6), f"{s['view']}: mean {s['mean_abs']:.3f}, p99.9 {s['p99.9']:.0f}, SSIM {s['ssim']:.4f}", font=font(13), fill=INK)
    y0 = 92 + 3 * (h + 8) + 14
    for lab, img, x, y, tw in tiles:
        im.paste(Image.fromarray(img).resize((tw, th), Image.LANCZOS), (x, y0 + y))
        d.text((x, y0 + y + th + 4), lab, font=font(13), fill=DIM)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, optimize=True)


def done(rows, meas, before, after):
    v = [r["verdict"] for r in rows]
    return {"tool": "atlaspack verify", "version": VERSION, "before": Path(before).name, "after": Path(after).name, "checks": rows, "measured": meas,
            "verdict": "FAIL" if "FAIL" in v else "NEEDS_REVIEW" if "UNKNOWN" in v else "PASS"}


EXIT = {"PASS": 0, "FAIL": 1, "NEEDS_REVIEW": 2}


def show(rep):
    print(f"{rep['before']} -> {rep['after']}: {rep['verdict']}")
    for r in rep["checks"]:
        m = r["measured"]
        print(f"  {r['verdict']:7} {r['check']:22} {cb.short(cb.r6(m)):66} {r.get('note', '')[:120]}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("src")
    p.add_argument("--out", required=True)
    p.add_argument("--tiling", choices=("refuse", "bake"), default="refuse")
    p.add_argument("--max-repeats", type=float, default=8)
    p.add_argument("--mips", type=int, default=4)
    p.add_argument("--padding", type=int)
    p.add_argument("--max-size", type=int, default=4096)
    p.add_argument("--pot", action="store_true")
    p.add_argument("--exclude", default="")
    p.add_argument("--report")
    v = sub.add_parser("verify")
    v.add_argument("before")
    v.add_argument("after")
    v.add_argument("--mips", type=int, default=4)
    v.add_argument("--views", type=int, default=6)
    v.add_argument("--no-render", action="store_true")
    v.add_argument("--sheet")
    v.add_argument("--report")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        if a.cmd == "pack":
            if Path(a.out).resolve() == Path(a.src).resolve():
                raise BadInput("the output would overwrite the source")
            if not 0 <= a.mips <= 8 or (a.padding is not None and a.padding < 0):
                raise BadInput("--mips must be 0 to 8 and --padding not negative")
            rep = pack(a.src, a.out, a.tiling, a.max_repeats, a.mips, a.padding, a.max_size, a.pot, [x for x in a.exclude.split(",") if x])
            for g in rep["groups"]:
                print(f"{g['atlas']}: {g['size_px'][0]} x {g['size_px'][1]}, {g['occupancy'] * 100:.0f} percent used, roles {', '.join(g['roles'])}")
                for c in g["cells"]:
                    print(f"   {c['material']:16} {c['content_px'][2]} x {c['content_px'][3]} px   {c['tiling']}")
            for x in rep["left_alone"]:
                print(f"left alone: {x['material']}: {x['reason']}")
            b, c = rep["before"], rep["after"]
            print(f"materials {b['materials']} -> {c['materials']}, primitives {b['primitives']} -> {c['primitives']}, textures {b['texture_bytes_RGBA8_mips'] / 2**20:.2f} -> {c['texture_bytes_RGBA8_mips'] / 2**20:.2f} MiB (RGBA8 with mips, estimate)")
            code = 0 if rep["groups"] else 2
            if not rep["groups"]:
                print("nothing was packed")
        else:
            rep = verify(a.before, a.after, a.mips, a.views, not a.no_render, a.sheet)
            show(rep)
            code = EXIT[rep["verdict"]]
        if a.report:
            Path(a.report).parent.mkdir(parents=True, exist_ok=True)
            Path(a.report).write_text(json.dumps(cb.r6(rep), indent=1, allow_nan=False) + "\n", encoding="utf-8")
        return code
    except (BadInput, gl.GltfError, KeyError, TypeError) as e:
        print(f"bad input: {e if isinstance(e, (BadInput, gl.GltfError)) else type(e).__name__ + ' ' + str(e)}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())

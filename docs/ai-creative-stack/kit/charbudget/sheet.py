"""The charbudget evidence sheet: the character lit, by texel density and by skin influences, its UV layouts, and the checks."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import softras as sr

BG, INK, DIM, RULE = (24, 27, 33), (232, 234, 238), (150, 157, 168), (52, 57, 66)
COL = {"PASS": (98, 196, 142), "FAIL": (236, 100, 92), "UNKNOWN": (236, 184, 84), "N/A": (112, 119, 130)}
# a perceptual ramp, dark blue to yellow
RAMP = np.array([(38, 40, 92), (40, 96, 150), (38, 148, 148), (112, 190, 112), (244, 222, 92)], float) / 255


def font(size, bold=False):
    for name in (("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def ramp(x):
    x = np.clip(np.asarray(x, float), 0, 1) * (len(RAMP) - 1)
    i = np.minimum(x.astype(int), len(RAMP) - 2)
    return RAMP[i] * (1 - (x - i)[..., None]) + RAMP[i + 1] * (x - i)[..., None]


def uv_tile(items, size, texture=None):
    """UV wireframe over the base color, overlaps in red."""
    res = size * 2
    if texture is not None:
        img = np.asarray(Image.fromarray(texture[..., :3]).resize((res, res), Image.BILINEAR), float) * 0.45 + 14
    else:
        img = np.full((res, res, 3), 34.0)
    cnt = np.zeros((res, res), np.int32)
    for uv, F in items:
        cnt += sr.coverage(uv, F, res)[0]
    img[cnt == 1] += 26
    img[cnt > 1] = img[cnt > 1] * 0.35 + np.array([236, 70, 60]) * 0.65
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for uv, F in items:
        e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
        for a, b in e:
            d.line([tuple(uv[a] * res), tuple(uv[b] * res)], fill=(196, 206, 220), width=1)
    return im.resize((size, size), Image.LANCZOS)


def draw_sheet(art, rep, dst):
    doc, W, cen, prims, deformed = art
    draws = sr.draws_from(doc, worlds=W)
    # per-vertex heat: texel density (log scale around the median) and influences
    med = cen["texel_density"]["median"]
    for d in draws:
        n = len(d["P"])
        pr = next((p for p in prims if p["mesh"] == doc.get("nodes")[d["node"]]["mesh"] and p["primitive"] == d["prim"]), {})
        dv = np.full(n, np.nan)
        if pr.get("_dens") is not None and med:
            acc, cnt = np.zeros(n), np.zeros(n)
            for k in range(3):
                np.add.at(acc, d["F"][:, k], pr["_dens"])
                np.add.at(cnt, d["F"][:, k], 1)
            dv = np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan)
        rgb = ramp(np.nan_to_num(np.log2(np.maximum(dv, 1e-6) / med) / 4 + 0.5 if med else dv, nan=0.5))
        rgb[~np.isfinite(dv)] = 0.4
        inf = next((r["_inf"] for r in cen["skinning"]["primitives"] if r.get("_inf") is not None and len(r["_inf"]) == n and r["primitive"] == d["prim"] and r["node"] == doc.get("nodes")[d["node"]].get("name")), None)
        ir = np.full((n, 3), 0.4) if inf is None else ramp((inf - 1) / 3)
        if inf is not None:
            ir[inf > 4] = (0.95, 0.2, 0.2)
        d["heat"] = {"density": rgb, "influences": ir}
    W_, H_ = 1680, 1080
    im = Image.new("RGB", (W_, H_), BG)
    dr = ImageDraw.Draw(im)
    dr.text((36, 26), rep["file"]["name"], font=font(30, True), fill=INK)
    dr.text((36, 66), f"{rep['verdict'].replace('_', ' ')}:  " + "   ".join(f"{v} {k}" for k, v in rep["counts"].items()), font=font(17), fill=COL.get({"NEEDS_REVIEW": "UNKNOWN"}.get(rep["verdict"], rep["verdict"])))
    vw, vh = 300, 540
    views = [("lit, rest pose", "lit", 28), ("back", "lit", 205), ("texel density", "density", 28), ("influences per vertex", "influences", 205)]
    for k, (label, mode, yaw) in enumerate(views):
        cam = sr.orbit(draws, yaw, aspect=vw / vh)
        pic = sr.render(draws, cam, vw, vh, ss=2, background=(0.028, 0.032, 0.042), mode=mode)
        x = 36 + k * (vw + 10)
        im.paste(Image.fromarray(pic), (x, 112))
        dr.text((x + 10, 118), label, font=font(15), fill=DIM)
    yb = 112 + vh + 4

    def legend(x, texts):
        n = 130
        bar = (ramp(np.linspace(0, 1, n))[None].repeat(8, 0) * 255).astype(np.uint8)
        im.paste(Image.fromarray(bar), (x + 10, yb - 42))
        dr.text((x + 10, yb - 32), texts[0], font=font(13), fill=DIM)
        dr.text((x + 10 + n, yb - 32), texts[1], font=font(13), fill=DIM, anchor="ra")
    if med:
        legend(36 + 2 * (vw + 10), (f"{med / 4:.0f}", f"{med * 4:.0f} px/m"))
    legend(36 + 3 * (vw + 10), ("1", "4"))
    # UV tiles
    mats = doc.get("materials")
    groups = {}
    for d in draws:
        if d["uvs"] and d["mat"]["index"] is not None:
            groups.setdefault(d["mat"]["index"], []).append((d["uvs"][0], d["F"]))
    size, x0, y0 = 168, 36, yb + 34
    dr.text((x0, yb + 6), "UV layouts (overlap in red)", font=font(17, True), fill=INK)
    for k, (mi, items) in enumerate(sorted(groups.items())[:14]):
        x, y = x0 + (k % 7) * (size + 10), y0 + (k // 7) * (size + 30)
        bc = next((d["mat"]["tex"].get("base_color") for d in draws if d["mat"]["index"] == mi), None)
        tex = None
        if bc is not None:
            tex = (np.clip(sr.linear_to_srgb(bc.base[..., :3]), 0, 1) * 255).astype(np.uint8)
        outside = any(u.min() < -1e-3 or u.max() > 1.001 for u, _ in items)
        if outside:  # show the repeats the UVs span
            m = max(float(np.ceil(max(u.max() for u, _ in items))), 1.0)
            tile = uv_tile([(u / m, F) for u, F in items], size, None if tex is None else np.tile(np.asarray(Image.fromarray(tex).resize((64, 64))), (int(m), int(m), 1)))
            lab = f"{mats[mi].get('name')} (tiles {m:.0f}x)"
        else:
            tile = uv_tile(items, size, tex)
            lab = str(mats[mi].get("name"))
        im.paste(tile, (x, y))
        ov = next((o for o in cen["uv"]["overlap_by_material"] if o["material"] == mats[mi].get("name")), {})
        extra = f"  {ov['overlap_fraction'] * 100:.0f}% overlap" if ov.get("overlap_fraction") and ov["overlap_fraction"] > 0.005 else ""
        dr.text((x, y + size + 4), lab + extra, font=font(13), fill=COL["FAIL"] if extra else DIM)
    # facts
    g, t = cen["geometry"], cen["textures"]
    facts = [("triangles", f"{g['triangles_rendered']:,}" if g["triangles_rendered"] is not None else "unknown"), ("vertices", f"{g['vertices_rendered']:,}" if g["vertices_rendered"] is not None else "unknown"),
             ("primitives", g["primitives_rendered"]), ("draws, estimate", cen["draw_estimate"]["main_total"]), ("materials", cen["materials"]["used"]), ("images", t["images_used"]),
             ("textures RGBA8", f"{t['gpu_bytes_with_mips']['RGBA8'] / 2**20:.1f} MiB" if t["gpu_bytes_with_mips"]["RGBA8"] is not None else "unknown"),
             ("textures BC7", f"{t['gpu_bytes_with_mips']['BC7'] / 2**20:.1f} MiB" if t["gpu_bytes_with_mips"]["BC7"] is not None else "unknown"),
             ("joints", " / ".join(f"{s['joints_total']} ({s['joints_deform']} deform)" for s in cen["skinning"]["skins"]) or "none"), ("clips", len(cen["clips"])),
             ("frame time", "not measured")]
    xf, yf = 36, y0 + (size + 30) * ((min(len(groups), 14) - 1) // 7 + 1) + 14
    for k, (a, b) in enumerate(facts):
        x, y = xf + (k % 4) * 312, yf + (k // 4) * 44
        dr.text((x, y), a, font=font(13), fill=DIM)
        dr.text((x, y + 15), str(b), font=font(19, True), fill=INK)
    # checks column
    xc = 1300
    dr.line([(xc - 18, 30), (xc - 18, H_ - 30)], fill=RULE)
    y, step = 30, min(23, (H_ - 56) / max(len(rep["checks"]), 1))
    for r in rep["checks"]:
        c = COL[r["verdict"]]
        dr.rounded_rectangle([xc, y + 4, xc + 60, y + 19], 3, outline=c)
        dr.text((xc + 30, y + 11), r["verdict"], font=font(11, True), fill=c, anchor="mm")
        dr.text((xc + 70, y + 1), r["check"].replace("_", " "), font=font(14), fill=INK if r["verdict"] != "N/A" else DIM)
        m = r["measured"]
        if isinstance(m, (int, float)) and not isinstance(m, bool):
            txt = f"{m:,.4g}" if isinstance(m, float) else f"{m:,}"
            if isinstance(r["target"], (int, float)):
                txt += f" / {r['target']:,.4g}" if isinstance(r["target"], float) else f" / {r['target']:,}"
            dr.text((W_ - 24, y + 1), txt, font=font(13), fill=DIM, anchor="ra")
        y += step
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, optimize=True)

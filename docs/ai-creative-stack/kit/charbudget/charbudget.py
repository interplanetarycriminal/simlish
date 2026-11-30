#!/usr/bin/env python3
"""charbudget: a census of a game character (GLB or glTF) against a target budget.

  python charbudget.py check   ASSET --budget budget.json [--events events.json] [--source highres.glb]
                               [--measurements engine.json] [--out report.json] [--sheet sheet.png]
  python charbudget.py census  ASSET [--out census.json]
  python charbudget.py compare BEFORE AFTER --budget budget.json [--events e.json] [--allow joints,clips] [--out cmp.json]
  python charbudget.py sheet   ASSET --out sheet.png

Every check reports PASS, FAIL, UNKNOWN or N/A with the measured value and the target. A limit the budget does not
set is N/A. Anything the file cannot answer (frame time, real draw calls, compressed geometry) is null and UNKNOWN.
Exit codes: 0 pass, 1 fail, 2 needs review (a required check is UNKNOWN), 3 bad input.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

import gltfio as gl

VERSION = "1.0.0"
# bytes per 4x4-style block: (block width, block height, bytes)
FORMATS = {"RGBA8": (1, 1, 4), "BC1": (4, 4, 8), "BC3": (4, 4, 16), "BC4": (4, 4, 8), "BC5": (4, 4, 16), "BC7": (4, 4, 16),
           "ETC2_RGB": (4, 4, 8), "ETC2_RGBA": (4, 4, 16), "ASTC_4x4": (4, 4, 16), "ASTC_6x6": (6, 6, 16), "ASTC_8x8": (8, 8, 16)}
DEFAULT_MIX = {"base_color": "BC7", "normal": "BC5", "metallic_roughness": "BC7", "occlusion": "BC4", "emissive": "BC1"}
UV_RES = 1024
EPS = {"translation": 1e-5, "rotation": 0.01, "scale": 1e-4, "weights": 1e-4}  # meters, degrees, ratio, weight


class BadInput(Exception):
    pass


def r6(x):
    """Round for the report; NaN and infinities become None."""
    if isinstance(x, (np.floating, float)):
        return round(float(x), 6) if math.isfinite(x) else None
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.ndarray):
        return [r6(v) for v in x.tolist()]
    if isinstance(x, dict):
        return {str(k): r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [r6(v) for v in (sorted(x) if isinstance(x, set) else x)]
    return x


def texture_bytes(w, h, fmt, mips=True):
    """GPU bytes of one texture, full mip chain with floor sizing down to 1x1."""
    bw, bh, size = FORMATS[fmt]
    total = 0
    while True:
        total += math.ceil(w / bw) * math.ceil(h / bh) * size
        if not mips or (w == 1 and h == 1):
            return total
        w, h = max(1, w // 2), max(1, h // 2)


# ---------------------------------------------------------------------------- census

def census(path, events=None):
    doc = gl.Gltf.load(path)
    js = doc.js
    raw = Path(path).read_bytes()
    problems, unreadable = [], []

    def attempt(what, f):
        try:
            return f()
        except gl.Unreadable as e:
            unreadable.append(f"{what}: {e}")
        except (gl.GltfError, KeyError, IndexError, TypeError, ValueError) as e:
            problems.append(f"{what}: {type(e).__name__} {e}" if not isinstance(e, gl.GltfError) else f"{what}: {e}")
        return None

    nodes = doc.get("nodes")
    order_ok = attempt("node graph", doc.order) is not None
    W = attempt("rest pose", lambda: doc.world()) if order_ok else None
    used_meshes = [n["mesh"] for n in nodes if "mesh" in n]
    joint_nodes = {j for s in doc.get("skins") for j in s.get("joints", [])}

    # ---------------------------------------------- geometry, per unique primitive
    prims = []
    seen_acc, used_by = {}, {}   # used_by: POSITION accessor to the vertices any primitive references
    vbytes = ibytes = 0
    for mi, m in enumerate(doc.get("meshes")):
        uses = used_meshes.count(mi)
        for pi, pr in enumerate(m["primitives"]):
            tag = f"mesh {mi} ({m.get('name')}) primitive {pi}"
            at = pr["attributes"]
            compressed = any(e in pr.get("extensions", {}) for e in gl.COMPRESSED)
            accs = doc.get("accessors")
            nverts = accs[at["POSITION"]]["count"] if isinstance(at.get("POSITION"), int) and at["POSITION"] < len(accs) else None
            rec = {"mesh": mi, "mesh_name": m.get("name"), "primitive": pi, "uses": uses, "mode": pr.get("mode", 4), "material": pr.get("material"),
                   "vertices": nverts, "triangles": None, "attributes": sorted(at), "indexed": "indices" in pr, "compressed": compressed,
                   "morph_targets": len(pr.get("targets", []))}
            F = attempt(tag + " indices", lambda: doc.primitive_indices(pr)) if not compressed else None
            if compressed:
                unreadable.append(f"{tag}: Draco geometry is not decoded")
                if "indices" in pr and pr.get("mode", 4) == 4:
                    rec["triangles"] = accs[pr["indices"]]["count"] // 3
                    rec["triangles_source"] = "declared by the accessor, geometry not decoded"
            elif F is not None:
                rec["triangles"] = len(F)
                if len(F) and nverts is not None:
                    rec["index_out_of_range"] = int((F >= nverts).sum() + (F < 0).sum())
                    used_by.setdefault(at.get("POSITION"), np.zeros(nverts, bool))[F[(F >= 0) & (F < nverts)]] = True
            elif rec["mode"] not in (4, 5, 6):
                rec["triangles"] = 0
            P = attempt(tag + " POSITION", lambda: doc.accessor(at["POSITION"]).astype(float)) if not compressed and "POSITION" in at else None
            if P is not None:
                rec["non_finite"] = int((~np.isfinite(P)).any(1).sum())
                if F is not None and len(F) and not rec.get("index_out_of_range"):
                    e = P[F]
                    ar = np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1) / 2
                    diag = np.linalg.norm(np.nanmax(P, 0) - np.nanmin(P, 0))
                    rec["degenerate"] = int((ar <= 1e-12 * diag * diag).sum())
                    rec["unique_positions"] = int(len(np.unique(P, axis=0)))
            for name, ai in {**at, **({"indices": pr["indices"]} if "indices" in pr else {})}.items():
                if ai not in seen_acc and isinstance(ai, int) and ai < len(accs):
                    a = accs[ai]
                    size = gl.element_layout(a["componentType"], a["type"])[0] * a["count"]
                    seen_acc[ai] = size
                    if name == "indices":
                        ibytes += size
                    else:
                        vbytes += size
            rec["_F"], rec["_P"] = F, P
            prims.append(rec)

    def total(key, uses=False):
        vals = [p[key] for p in prims]
        return None if any(v is None for v in vals) else int(sum(v * (p["uses"] if uses else 1) for v, p in zip(vals, prims)))
    # vertices: an accessor shared by several primitives is stored once
    stored = {}
    for p, (mi, pi) in ((p, (p["mesh"], p["primitive"])) for p in prims):
        ai = js["meshes"][mi]["primitives"][pi]["attributes"].get("POSITION")
        if p["vertices"] is not None:
            stored[ai] = p["vertices"]
    rendered = [p for p in prims if p["uses"] and p["mode"] in (4, 5, 6)]
    geometry = {"meshes": len(doc.get("meshes")), "mesh_nodes": len(used_meshes), "primitives": len(prims),
                "primitives_rendered": sum(p["uses"] for p in prims), "primitives_not_indexed": sum(not p["indexed"] for p in prims),
                "points_or_lines": sum(p["mode"] not in (4, 5, 6) for p in prims),
                "triangles": total("triangles"), "triangles_rendered": total("triangles", True), "vertices_stored": sum(stored.values()),
                "vertices_rendered": total("vertices", True), "unique_positions": sum(p.get("unique_positions", 0) for p in prims),
                "degenerate_triangles": sum(p.get("degenerate", 0) for p in prims), "unreferenced_vertices": int(sum((~u).sum() for u in used_by.values())),
                "index_out_of_range": sum(p.get("index_out_of_range", 0) for p in prims), "non_finite_vertices": sum(p.get("non_finite", 0) for p in prims),
                "morph_targets": sum(p["morph_targets"] for p in prims), "vertex_buffer_bytes": vbytes, "index_buffer_bytes": ibytes}

    # ---------------------------------------------- world-space rest pose
    lo, hi, deformed = [], [], {}
    for ni, n in enumerate(nodes):
        if "mesh" not in n or W is None:
            continue
        for p in prims:
            if p["mesh"] != n["mesh"] or p["_P"] is None:
                continue
            pr = js["meshes"][p["mesh"]]["primitives"][p["primitive"]]
            D = attempt(f"rest pose of node {ni}", lambda: doc.deformed(ni, pr, W)[0])
            if D is not None and np.isfinite(D).all() and len(D):
                lo.append(D.min(0)), hi.append(D.max(0))
                deformed.setdefault((p["mesh"], p["primitive"]), D)
    dims = {"min": None, "max": None, "size": None, "method": "axis-aligned bounds of the rest pose in world space, skins applied"}
    if lo:
        a, b = np.min(lo, 0), np.max(hi, 0)
        dims.update(min=a, max=b, size=b - a)

    # ---------------------------------------------- materials and draw estimate
    mats = doc.get("materials")
    used_mats = sorted({p["material"] for p in rendered if p["material"] is not None})
    alpha = lambda i: (mats[i].get("alphaMode", "OPAQUE") if i is not None and i < len(mats) else "OPAQUE")
    sig = {}
    for i in used_mats:
        m = {k: v for k, v in mats[i].items() if k != "name"}
        sig.setdefault(json.dumps(m, sort_keys=True), []).append(i)
    by_alpha = {"OPAQUE": 0, "MASK": 0, "BLEND": 0}
    blend_double = 0
    for p in rendered:
        by_alpha[alpha(p["material"])] = by_alpha.get(alpha(p["material"]), 0) + p["uses"]
        if alpha(p["material"]) == "BLEND" and p["material"] is not None and mats[p["material"]].get("doubleSided"):
            blend_double += p["uses"]
    main = sum(by_alpha.values())
    materials = {"total": len(mats), "used": len(used_mats), "unused": [mats[i].get("name", i) for i in range(len(mats)) if i not in used_mats],
                 "slots_per_mesh": {m.get("name") or str(i): len({p.get("material") for p in m["primitives"]}) for i, m in enumerate(doc.get("meshes"))},
                 "identical_groups": [[mats[i].get("name", i) for i in g] for g in sig.values() if len(g) > 1],
                 "alpha_modes": {k: sorted(mats[i].get("name") or str(i) for i in used_mats if alpha(i) == k) for k in ("OPAQUE", "MASK", "BLEND")},
                 "double_sided": [mats[i].get("name", i) for i in used_mats if mats[i].get("doubleSided")],
                 "extensions": sorted({e for i in used_mats for e in mats[i].get("extensions", {})})}
    draws = {"kind": "estimate", "basis": "one draw per rendered primitive per pass, no batching, instancing or culling; a blended double-sided primitive counts twice in the transparent pass",
             "depth_prepass": by_alpha["OPAQUE"] + by_alpha["MASK"], "shadow_per_light_or_cascade": by_alpha["OPAQUE"] + by_alpha["MASK"],
             "main_opaque": by_alpha["OPAQUE"], "main_mask": by_alpha["MASK"], "main_transparent": by_alpha["BLEND"] + blend_double,
             "main_total": main + blend_double, "measured_draw_calls": None}

    # ---------------------------------------------- textures
    roles = {}
    for i in used_mats:
        for role, info in doc.material_textures(mats[i]):
            img = doc.texture_image(info["index"]) if info["index"] < len(doc.get("textures")) else None
            if img is None or img >= len(doc.get("images")):
                problems.append(f"material {mats[i].get('name', i)} {role}: texture has no readable image index")
                continue
            roles.setdefault(img, {}).setdefault(role, []).append(mats[i].get("name", i))
    images = []
    for i in sorted(roles):
        rec = doc.image_info(i)
        rec["roles"] = sorted(roles[i])
        rec["materials"] = sorted({str(m) for v in roles[i].values() for m in v})
        srgb = [r for r in roles[i] if r in gl.SRGB_ROLES]
        data = [r for r in roles[i] if r in ("normal", "metallic_roughness", "occlusion")]
        rec["color_space"] = "conflict" if srgb and data else "sRGB" if srgb else "linear" if data else "by extension"
        if rec["width"]:
            rec["power_of_two"] = all(v & (v - 1) == 0 for v in (rec["width"], rec["height"]))
            rec["gpu_bytes"] = {f: texture_bytes(rec["width"], rec["height"], f) for f in FORMATS}
        images.append(rec)
    dim_ok = all(r["width"] for r in images)
    mem = {f: (sum(r["gpu_bytes"][f] for r in images) if dim_ok else None) for f in FORMATS}
    mix = None
    if dim_ok:
        mix = sum(r["gpu_bytes"][max((DEFAULT_MIX.get(x, "BC7") for x in r["roles"]), key=lambda f: FORMATS[f][2])] for r in images)
    textures = {"textures_used": len({info["index"] for i in used_mats for _, info in doc.material_textures(mats[i])}), "images_used": len(images),
                "images_in_file": len(doc.get("images")), "max_dimension": max([max(r["width"], r["height"]) for r in images if r["width"]], default=None),
                "gpu_bytes_with_mips": mem, "mixed_bc_bytes": mix, "mixed_bc_formats": DEFAULT_MIX,
                "note": "estimate from dimensions: one full mip chain per image, floor sizing, block rounding; a real engine may stream or resize", "images": images}

    # ---------------------------------------------- UVs and texel density
    uv_prims, by_mat, dens = [], {}, []
    for p in prims:
        pr = js["meshes"][p["mesh"]]["primitives"][p["primitive"]]
        sets = sorted(a for a in pr["attributes"] if a.startswith("TEXCOORD_"))
        m = mats[p["material"]] if p["material"] is not None and p["material"] < len(mats) else {}
        need = sorted({info.get("extensions", {}).get("KHR_texture_transform", {}).get("texCoord", info.get("texCoord", 0)) for _, info in doc.material_textures(m)})
        rec = {"mesh": p["mesh_name"], "primitive": p["primitive"], "material": m.get("name"), "sets": sets, "needed": need, "missing": [k for k in need if f"TEXCOORD_{k}" not in sets]}
        F = p["_F"]
        if sets and F is not None and len(F) and not p.get("index_out_of_range"):
            k = need[0] if need and f"TEXCOORD_{need[0]}" in sets else 0
            uv = attempt(f"UVs of mesh {p['mesh']}", lambda: doc.accessor(pr["attributes"][f"TEXCOORD_{k}"]).astype(float)) if f"TEXCOORD_{k}" in sets else None
            if uv is not None and np.isfinite(uv).all():
                uvf = uv[F]
                outside = ((uvf < -1e-4) | (uvf > 1 + 1e-4)).any((1, 2))
                rec.update(u_range=[uv[:, 0].min(), uv[:, 0].max()], v_range=[uv[:, 1].min(), uv[:, 1].max()], triangles_outside_unit=int(outside.sum()))
                by_mat.setdefault(p["material"], []).append((uv, F, bool(outside.any()), p))
                D = deformed.get((p["mesh"], p["primitive"]))
                bc = next((info for role, info in doc.material_textures(m) if role == "base_color"), None) or next((info for _, info in doc.material_textures(m)), None)
                if D is not None and bc is not None:
                    ii = next((r for r in images if r["image"] == doc.texture_image(bc["index"])), None)
                    if ii and ii["width"]:
                        tt = bc.get("extensions", {}).get("KHR_texture_transform", {}).get("scale", (1, 1))
                        e = D[F]
                        wa = np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1) / 2
                        ua = np.abs((uvf[:, 1, 0] - uvf[:, 0, 0]) * (uvf[:, 2, 1] - uvf[:, 0, 1]) - (uvf[:, 1, 1] - uvf[:, 0, 1]) * (uvf[:, 2, 0] - uvf[:, 0, 0])) / 2 * abs(tt[0] * tt[1])
                        ok = wa > 1e-12
                        d = np.sqrt(ua[ok] * ii["width"] * ii["height"] / wa[ok])
                        dens.append((m.get("name") or str(p["material"]), d, wa[ok]))
                        p["_dens"] = np.where(ok, np.sqrt(ua * ii["width"] * ii["height"] / np.maximum(wa, 1e-12)), 0)
            elif uv is not None:
                problems.append(f"mesh {p['mesh_name']} primitive {p['primitive']}: UVs are not finite")
        uv_prims.append(rec)
    overlaps = []
    from softras import coverage
    for mi, items in by_mat.items():
        name = (mats[mi].get("name") or str(mi)) if mi is not None else "(no material)"
        if any(o for _, _, o, _ in items):
            overlaps.append({"material": name, "out_of_range": True, "overlap_fraction": None, "note": "UVs leave the unit square, so overlap in one tile is not defined"})
            continue
        cnt, sgn = np.zeros((UV_RES, UV_RES), np.int32), np.zeros((UV_RES, UV_RES), np.int32)
        for uv, F, _, _ in items:
            c, s = coverage(uv, F, UV_RES)
            cnt += c
            sgn += s
        cov, ov = int((cnt > 0).sum()), int((cnt > 1).sum())
        overlaps.append({"material": name, "out_of_range": False, "covered_fraction": cov / UV_RES**2, "overlap_fraction": ov / cov if cov else 0.0,
                         "mirrored_overlap_fraction": int(((cnt > 1) & (np.abs(sgn) < cnt)).sum()) / cov if cov else 0.0})
    td = {"unit": "texels per meter of rest-pose surface, from the base color texture size", "p5": None, "median": None, "p95": None, "spread_p95_over_p5": None, "by_material": {}}
    if dens:
        d, w = np.concatenate([x[1] for x in dens]), np.concatenate([x[2] for x in dens])

        def q(d, w, ps):
            o = np.argsort(d)
            c = (np.cumsum(w[o]) - w[o] / 2) / w.sum()
            return np.interp(ps, c, d[o])
        p5, p50, p95 = q(d, w, (0.05, 0.5, 0.95))
        td.update(p5=p5, median=p50, p95=p95, spread_p95_over_p5=p95 / p5 if p5 > 0 else None, textured_area_m2=w.sum())
        for name in sorted({x[0] for x in dens}):
            dd, ww = np.concatenate([x[1] for x in dens if x[0] == name]), np.concatenate([x[2] for x in dens if x[0] == name])
            td["by_material"][name] = {"median": q(dd, ww, [0.5])[0], "p5": q(dd, ww, [0.05])[0], "p95": q(dd, ww, [0.95])[0], "area_m2": ww.sum()}

    # anything measured over the whole character is unknown when part of it cannot be read
    if any(p["compressed"] or p["_P"] is None for p in prims) or unreadable:
        dims.update(min=None, max=None, size=None, note="part of the geometry could not be read")
        td.update(p5=None, median=None, p95=None, spread_p95_over_p5=None, note="part of the geometry could not be read")
        for key in ("degenerate_triangles", "unreferenced_vertices", "unique_positions"):
            geometry[key] = None
        for p in prims:
            if p["_F"] is None and p["mode"] in (4, 5, 6):
                name = (mats[p["material"]].get("name") or str(p["material"])) if p["material"] is not None and p["material"] < len(mats) else "(no material)"
                overlaps[:] = [o for o in overlaps if o["material"] != name] + [{"material": name, "out_of_range": None, "overlap_fraction": None, "note": "part of this material could not be read"}]

    # ---------------------------------------------- skins
    skins = []
    par = doc.parents() if order_ok else {}
    skin_prims = []
    for ni, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        for p in prims:
            if p["mesh"] != n["mesh"]:
                continue
            pr = js["meshes"][p["mesh"]]["primitives"][p["primitive"]]
            has = "JOINTS_0" in pr["attributes"] and "WEIGHTS_0" in pr["attributes"]
            if "skin" not in n:
                if has:
                    problems.append(f"node {n.get('name', ni)}: primitive {p['primitive']} has joints and weights but the node has no skin")
                continue
            rec = {"node": n.get("name", ni), "skin": n["skin"], "primitive": p["primitive"], "mesh": p["mesh_name"], "has_weights": has, "readable": None}
            skin_prims.append(rec)
            if not has or p["compressed"]:
                rec["readable"] = False if p["compressed"] else None
                continue
            inf = attempt(f"weights of {rec['node']} primitive {p['primitive']}", lambda: doc.influences(pr))
            if inf is None:
                rec["readable"] = False
                continue
            J, Wt = inf
            nj = len(doc.get("skins")[n["skin"]]["joints"]) if n["skin"] < len(doc.get("skins")) else 0
            finite = np.isfinite(Wt).all()
            active = (Wt > 1e-6) if finite else np.zeros_like(Wt, bool)
            s = Wt.sum(1)
            sets = [k for k in pr["attributes"] if k.startswith("JOINTS_")]
            bad_j = active & ((J >= nj) | (J < 0))
            jo = np.where(active, J, -1)
            so = np.sort(jo, 1)
            rec.update(readable=True, vertices=len(J), influence_sets=len(sets), influences_max=int(active.sum(1).max()) if len(J) else 0,
                       influences_histogram={int(k): int(v) for k, v in zip(*np.unique(active.sum(1), return_counts=True))},
                       weight_sum_max_error=float(np.abs(s[active.any(1)] - 1).max()) if finite and active.any() else None,
                       unweighted_vertices=int((~active.any(1)).sum()), negative_weights=int((Wt < 0).sum()), non_finite_weights=int((~np.isfinite(Wt)).sum()),
                       joint_out_of_range=int(bad_j.sum()), duplicate_influences=int(((so[:, 1:] == so[:, :-1]) & (so[:, 1:] >= 0)).any(1).sum()),
                       joints_used=sorted({int(x) for x in np.unique(J[active & ~bad_j])}), weight_component=doc.get("accessors")[pr["attributes"]["WEIGHTS_0"]]["componentType"])
            rec["_inf"] = active.sum(1)
    for si, sk in enumerate(doc.get("skins")):
        jn = sk.get("joints", [])
        names = [nodes[j].get("name") for j in jn if j < len(nodes)]
        used = sorted({j for r in skin_prims if r["skin"] == si and r.get("joints_used") is not None for j in r["joints_used"]})
        readable = all(r.get("readable") for r in skin_prims if r["skin"] == si and r["has_weights"])
        rec = {"skin": si, "name": sk.get("name"), "joints_total": len(jn), "joints_deform": len(used) if readable else None,
               "joints_not_deforming": [names[j] for j in range(len(jn)) if j not in used] if readable else None,
               "duplicate_joint_names": sorted({n for n in names if n is not None and names.count(n) > 1}), "roots": [], "ibm": None}
        rec["roots"] = [nodes[j].get("name", j) for j in jn if par.get(j) not in jn]
        anc = []
        for j in jn:
            x, chain = j, []
            while x is not None:
                chain.append(x)
                x = par.get(x)
            anc.append(set(chain))
        rec["common_ancestor"] = bool(anc and set.intersection(*anc))
        if "inverseBindMatrices" in sk:
            M = attempt(f"skin {si} inverse bind matrices", lambda: doc.matrices(sk["inverseBindMatrices"]))
            if M is not None and W is not None:
                ib = {"count": len(M), "joints": len(jn)}
                if len(M) < len(jn):
                    ib["error"] = "fewer matrices than joints"
                else:
                    M = M[: len(jn)]
                    ib["affine_rows_ok"] = bool(np.allclose(M[:, 3], [0, 0, 0, 1], atol=1e-6))
                    det = np.linalg.det(M[:, :3, :3])
                    ib["singular"] = [names[k] for k in np.nonzero(~(np.abs(det) > 1e-9))[0]]
                    ib["finite"] = bool(np.isfinite(M).all())
                    if ib["finite"] and not ib["singular"]:
                        B = W[0][jn] @ M                       # the matrix each joint applies at rest
                        ref = np.median(B, 0)
                        heads = np.linalg.inv(M)[:, :3, 3]
                        ext = float(np.linalg.norm(np.ptp(heads, axis=0))) or 1.0
                        pts = np.concatenate([heads[:, None], heads[:, None] + 0.1 * ext * np.eye(3)[None]], 1)  # head and three points around it
                        dsp = np.linalg.norm(np.einsum("jab,jpb->jpa", B[:, :3, :3], pts) + B[:, None, :3, 3] - np.einsum("ab,jpb->jpa", ref[:3, :3], pts) - ref[None, None, :3, 3], axis=2).max(1)
                        ib.update(skeleton_extent_m=ext, rest_vs_bind_max_residual_m=float(dsp.max()), rest_vs_bind_relative=float(dsp.max() / ext),
                                  worst_joints=[[names[k], float(dsp[k])] for k in np.argsort(-dsp)[:3] if dsp[k] > 1e-6 * ext],
                                  bind_is_identity=bool(np.allclose(ref, np.eye(4), atol=1e-4)))
                rec["ibm"] = ib
        elif W is not None:
            rec["ibm"] = {"count": 0, "joints": len(jn), "note": "no inverse bind matrices: the identity is used, as glTF says"}
        skins.append(rec)

    # ---------------------------------------------- clips
    affects = set()           # nodes whose motion can be seen: joints with a skinned mesh, mesh nodes, and all their ancestors
    visible = {j for si, sk in enumerate(doc.get("skins")) if any(n.get("skin") == si for n in nodes) for j in
               ([sk["joints"][k] for k in {x for r in skin_prims if r["skin"] == si and r.get("joints_used") for x in r["joints_used"]}] or sk["joints"])}
    visible |= {i for i, n in enumerate(nodes) if "mesh" in n and "skin" not in n}
    for v in visible:
        x = v
        while x is not None and x not in affects:
            affects.add(x)
            x = par.get(x)
    clips = []
    for ci, an in enumerate(doc.get("animations")):
        rec = {"name": an.get("name"), "index": ci, "channels": len(an.get("channels", [])), "problems": [], "paths": {}, "interpolation": {}}
        tmin, tmax, keys, times, moving, constant, static_off, targets = math.inf, 0.0, 0, [], [], [], [], []
        seen = set()
        for c in an.get("channels", []):
            ni, pth = c["target"].get("node"), c["target"].get("path")
            nm = nodes[ni].get("name", str(ni)) if isinstance(ni, int) and ni < len(nodes) else None
            label = f"{nm}.{pth}"
            if nm is None:
                rec["problems"].append(f"channel targets a missing node ({ni})")
                continue
            if (ni, pth) in seen:
                rec["problems"].append(f"{label} is driven twice")
            seen.add((ni, pth))
            if not 0 <= c["sampler"] < len(an["samplers"]):
                rec["problems"].append(f"{label}: sampler {c['sampler']} does not exist")
                continue
            s = an["samplers"][c["sampler"]]
            t = attempt(f"clip {rec['name']} {label} times", lambda: np.atleast_1d(doc.accessor(s["input"])).astype(float))
            v = attempt(f"clip {rec['name']} {label} values", lambda: doc.accessor(s["output"]).astype(float))
            if t is None or v is None:
                rec["problems"].append(f"{label} cannot be read")
                continue
            mode = s.get("interpolation", "LINEAR")
            rec["interpolation"][mode] = rec["interpolation"].get(mode, 0) + 1
            rec["paths"][pth] = rec["paths"].get(pth, 0) + 1
            if v.ndim == 1:
                v = v[:, None]
            mult = 3 if mode == "CUBICSPLINE" else 1
            if pth != "weights" and len(v) != len(t) * mult:
                rec["problems"].append(f"{label}: {len(t)} times, {len(v)} values")
                continue
            if not np.isfinite(v).all() or not np.isfinite(t).all():
                rec["problems"].append(f"{label}: non-finite keys")
                continue
            if (np.diff(t) <= 0).any():
                rec["problems"].append(f"{label}: key times do not increase")
            if len(t) and t[0] < 0:
                rec["problems"].append(f"{label}: negative key time")
            vals = v.reshape(len(t), mult, -1)[:, 1] if mult == 3 else v.reshape(len(t), -1)
            if pth == "rotation":
                nrm = np.linalg.norm(vals, axis=1)
                if np.abs(nrm - 1).max() > 1e-2:
                    rec["problems"].append(f"{label}: rotation keys are not unit quaternions (norm {nrm.min():.3f} to {nrm.max():.3f})")
                rng = float(gl.quat_angle(vals / nrm[:, None], vals[0] / nrm[0]).max()) if nrm.min() > 0 else 0.0
                rest = float(gl.quat_angle(vals[0] / max(nrm[0], 1e-12), doc.trs(ni)[1]))
                if len(vals) > 1 and mode == "LINEAR":
                    step = gl.quat_angle(vals[1:] / nrm[1:, None], vals[:-1] / nrm[:-1, None]).max()
                    rec["max_rotation_step_deg"] = max(rec.get("max_rotation_step_deg", 0.0), float(step))
            else:
                rng = float(np.ptp(vals, axis=0).max()) if len(vals) else 0.0
                base = {"translation": 0, "scale": 2}.get(pth)
                rest = float(np.abs(vals[0] - doc.trs(ni)[base]).max()) if base is not None else float(np.abs(vals[0]).max())
            if mult == 3 and rng <= EPS[pth] and len(t) > 1:
                tan = np.abs(v.reshape(len(t), 3, -1)[:, [0, 2]]).max()
                rng = max(rng, float(tan))     # flat keys with live tangents still move
            (moving if rng > EPS.get(pth, 1e-4) else constant).append(label)
            if rng <= EPS.get(pth, 1e-4) and rest > EPS.get(pth, 1e-4):
                static_off.append(label)
            if rng > EPS.get(pth, 1e-4):
                targets.append(ni)
            tmin, tmax, keys = min(tmin, t[0]), max(tmax, t[-1]), keys + len(t)
            times.append(t)
        ut = np.unique(np.round(np.concatenate(times), 6)) if times else np.zeros(0)
        dt = np.diff(ut)
        rec.update(start_s=float(tmin) if times else None, duration_s=float(tmax) if times else 0.0, keyframes=int(keys), unique_times=int(len(ut)),
                   fps_estimate=fps_of(ut), uniform_sampling=uniform(dt),
                   moving_channels=len(moving), constant_channels=constant, constant_but_not_rest=static_off,
                   joints_moved=sorted({nodes[i].get("name", str(i)) for i in targets if i in joint_nodes}),
                   moving_targets_without_effect=sorted({nodes[i].get("name", str(i)) for i in targets if i not in affects and "weights" not in nodes[i]}))
        rec["animates"] = bool(moving)
        rec["visible_effect"] = any(i in affects for i in targets) or rec["paths"].get("weights", 0) > 0 and bool(moving)
        rec["_times"] = ut
        clips.append(rec)

    out = {"tool": "charbudget", "version": VERSION, "file": {"name": Path(path).name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                                                            "generator": js.get("asset", {}).get("generator"), "extensions_used": js.get("extensionsUsed", []), "extensions_required": js.get("extensionsRequired", [])},
           "geometry": geometry, "dimensions_m": dims, "draw_estimate": draws, "materials": materials, "textures": textures,
           "uv": {"primitives": uv_prims, "overlap_by_material": overlaps, "overlap_resolution": UV_RES}, "texel_density": td,
           "skinning": {"skins": skins, "primitives": skin_prims, "joint_matrix_bytes": 64 * sum(s["joints_total"] for s in skins)}, "clips": clips,
           "unmeasured": {"frame_time_ms": None, "gpu_time_ms": None, "draw_calls": None, "skinning_ms": None, "resident_texture_memory_bytes": None,
                          "note": "this tool reads a file; it does not run an engine, so these stay null unless --measurements supplies them"},
           "problems": problems, "unreadable": sorted(set(unreadable))}
    return doc, W, out, prims, deformed


# ---------------------------------------------------------------------------- sockets, events, root motion

def socket_rows(doc, spec):
    """[{name, verdict, reason, parent, translation, ...}] for the sockets a budget asks for."""
    par, rows = doc.parents(), []
    for s in spec:
        hits = doc.node_by_name(s["name"])
        row = {"socket": s["name"], "verdict": "PASS", "reasons": []}
        if len(hits) != 1:
            row.update(verdict="FAIL", reasons=["no node with this name" if not hits else f"{len(hits)} nodes share this name"])
            rows.append(row)
            continue
        i = hits[0]
        t, q, sc = doc.trs(i)
        p = par.get(i)
        row.update(parent=doc.get("nodes")[p].get("name") if p is not None else None, translation=t, rotation=q, scale=sc)
        if "parent" in s and row["parent"] != s["parent"]:
            row["reasons"].append(f"parent is {row['parent']}, expected {s['parent']}")
        if "translation" in s:
            d = float(np.linalg.norm(t - np.array(s["translation"], float)))
            row["translation_error_m"] = d
            if d > s.get("tolerance_m", 0.005):
                row["reasons"].append(f"{d * 1000:.1f} mm from its place (tolerance {s.get('tolerance_m', 0.005) * 1000:.1f} mm)")
        if "rotation" in s:
            a = float(gl.quat_angle(q, np.array(s["rotation"], float)))
            row["rotation_error_deg"] = a
            if a > s.get("tolerance_deg", 2.0):
                row["reasons"].append(f"turned {a:.1f} degrees from its orientation")
        if np.abs(sc - 1).max() > 1e-3:
            row["reasons"].append(f"scale is {np.round(sc, 4).tolist()}, so attached effects would be scaled")
        row["verdict"] = "FAIL" if row["reasons"] else "PASS"
        rows.append(row)
    return rows


def event_rows(doc, clips, manifest, required):
    rows, dur = [], {c["name"]: c["duration_s"] for c in clips}
    names = {n.get("name") for n in doc.get("nodes")}
    units = manifest.get("time_units")
    scale = {"seconds": 1.0, "s": 1.0, "milliseconds": 1e-3, "ms": 1e-3}.get(units)
    if units == "frames" and manifest.get("fps"):
        scale = 1 / float(manifest["fps"])
    ids = [e.get("id") for e in manifest.get("events", [])]
    for e in manifest.get("events", []):
        row = {"event": e.get("id"), "action": e.get("action"), "time": e.get("time"), "socket": e.get("socket"), "verdict": "PASS", "reasons": []}
        if not e.get("id"):
            row["reasons"].append("no id")
        elif ids.count(e["id"]) > 1:
            row["reasons"].append("id is not unique")
        if e.get("action") not in dur:
            row["reasons"].append(f"no clip named {e.get('action')}")
        if not isinstance(e.get("time"), (int, float)):
            row["reasons"].append("no numeric time")
        elif scale is None:
            row["verdict"] = "UNKNOWN"
            row["unknown"] = "the manifest has no usable time_units, so the time cannot be checked"
        elif e.get("action") in dur:
            t = e["time"] * scale
            row["time_s"], row["clip_duration_s"] = t, dur[e["action"]]
            if not -1e-9 <= t <= dur[e["action"]] + 1e-6:
                row["reasons"].append(f"{t:.3f} s is outside the clip (0 to {dur[e['action']]:.3f} s)")
        if e.get("socket") is not None and e["socket"] not in names:
            row["reasons"].append(f"no node named {e['socket']}")
        if row["reasons"]:
            row["verdict"] = "FAIL"
        rows.append(row)
    open_effects = {}
    for e in sorted(manifest.get("events", []), key=lambda e: (str(e.get("action")), e.get("time") if isinstance(e.get("time"), (int, float)) else 0)):
        k = (e.get("action"), e.get("socket"), e.get("effect"))
        if e.get("lifecycle") == "start":
            open_effects[k] = e.get("id")
        elif e.get("lifecycle") == "stop" and open_effects.pop(k, None) is None:
            rows.append({"event": e.get("id"), "verdict": "FAIL", "reasons": ["stops an effect that this clip never started"]})
    for k, i in open_effects.items():
        rows.append({"event": i, "verdict": "FAIL", "reasons": [f"effect {k[2]} starts in {k[0]} and is never stopped there"]})
    for n in required:
        if n not in ids:
            rows.append({"event": n, "verdict": "FAIL", "reasons": ["required event is missing from the manifest"]})
    return rows


def root_motion(doc, cen, root_name=None):
    """Per clip: how the root joint and the first deforming joint travel. Trajectories are evaluated, not read from keys."""
    skins, nodes = cen["skinning"]["skins"], doc.get("nodes")
    root = None
    if root_name is not None:
        hits = doc.node_by_name(root_name)
        root = hits[0] if len(hits) == 1 else None
    elif doc.get("skins"):
        sk = doc.get("skins")[0]
        root = sk.get("skeleton", doc.get("skins")[0]["joints"][0])
    if root is None:
        return {"root": root_name, "clips": None, "note": "no root joint found"}
    used = set()
    for r in cen["skinning"]["primitives"]:
        if r.get("joints_used") is not None:
            used |= {doc.get("skins")[r["skin"]]["joints"][k] for k in r["joints_used"]}
    first = next((i for i in doc.order() if i in used), None)
    out = {"root": nodes[root].get("name"), "first_deforming_joint": nodes[first].get("name") if first is not None else None, "clips": {}}
    for c in cen["clips"]:
        if not len(c["_times"]):
            out["clips"][c["name"]] = None
            continue
        try:
            W = doc.world(c["index"], c["_times"])
        except (gl.GltfError, ValueError, IndexError):
            out["clips"][c["name"]] = None
            continue
        rec = {}
        for key, i in (("root", root), ("first_deforming", first)):
            if i is None:
                continue
            p = W[:, i, :3, 3]
            R = W[-1, i, :3, :3] @ np.linalg.inv(W[0, i, :3, :3])
            yaw = float(np.degrees(np.arctan2(R[0, 2], R[2, 2])))
            rec[key] = {"net_horizontal_m": float(np.hypot(*(p[-1] - p[0])[[0, 2]])), "net_vertical_m": float((p[-1] - p[0])[1]), "net_yaw_deg": yaw,
                        "path_m": float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()), "max_vertical_m": float(np.abs(p[:, 1] - p[0, 1]).max())}
        out["clips"][c["name"]] = rec
    return out


def travels(r, tol_m, tol_deg):
    return r["net_horizontal_m"] > tol_m or abs(r["net_vertical_m"]) > tol_m or abs(r["net_yaw_deg"]) > tol_deg


# ---------------------------------------------------------------------------- checks

def run_checks(doc, cen, budget, events=None, source=None, measurements=None):
    rows = []
    unread = bool(cen["unreadable"])

    def add(name, verdict, measured=None, target=None, note=None, detail=None):
        r = {"check": name, "verdict": verdict, "measured": r6(measured), "target": r6(target)}
        if note:
            r["note"] = note
        if detail:
            r["detail"] = r6(detail)
        rows.append(r)

    def limit(name, value, target, note=None, detail=None):
        if target is None:
            add(name, "N/A", value, None, note or "the budget sets no limit", detail)
        elif value is None:
            add(name, "UNKNOWN", None, target, note or "could not be measured", detail)
        else:
            add(name, "PASS" if value <= target else "FAIL", value, target, note, detail)
    lim = budget.get("limits", {})
    g, t = cen["geometry"], cen["textures"]

    add("file_readable", "FAIL" if cen["problems"] else "UNKNOWN" if unread else "PASS", len(cen["problems"]), 0, None, (cen["problems"] + cen["unreadable"])[:8] or None)
    limit("file_size_mb", cen["file"]["bytes"] / 1e6, lim.get("file_mb"))
    limit("triangles", g["triangles_rendered"], lim.get("triangles"), "rendered, meshes drawn twice count twice")
    limit("vertices", g["vertices_rendered"], lim.get("vertices"), "as split for the GPU")
    if source is not None:
        sg = source["geometry"]
        st, dt = sg["triangles_rendered"], g["triangles_rendered"]
        red = 1 - dt / st if st and dt is not None else None
        lo_red = lim.get("source_reduction_min")
        d = {"source_triangles": st, "delivered_triangles": dt, "reduction": red, "ratio": st / dt if st and dt else None,
             "source_vertices": sg["vertices_rendered"], "delivered_vertices": g["vertices_rendered"], "source_file": source["file"]["name"]}
        add("source_vs_delivered", "N/A" if lo_red is None else "UNKNOWN" if red is None else "PASS" if red >= lo_red else "FAIL", red, lo_red, "fraction of source triangles removed", d)
    else:
        add("source_vs_delivered", "UNKNOWN" if lim.get("source_reduction_min") is not None else "N/A", None, lim.get("source_reduction_min"), "no source asset was given")
    bad = g["non_finite_vertices"] + g["index_out_of_range"]
    add("geometry_numeric", "FAIL" if bad else "UNKNOWN" if unread else "PASS", bad, 0, "non-finite vertices plus indices out of range")
    limit("degenerate_triangles", g["degenerate_triangles"], lim.get("degenerate_triangles"))
    limit("unreferenced_vertices", g["unreferenced_vertices"], lim.get("unreferenced_vertices"))
    limit("primitives", g["primitives_rendered"], lim.get("primitives"))
    limit("draw_calls_main_estimate", cen["draw_estimate"]["main_total"], lim.get("draw_calls_main_estimate"), "estimate from primitives, not a measurement")
    size, dm = cen["dimensions_m"]["size"], budget.get("dimensions_m")
    if dm is None:
        add("dimensions", "N/A", size, None, "the budget sets no size")
    elif size is None:
        add("dimensions", "UNKNOWN", None, dm["size"])
    else:
        tol = dm.get("tolerance", 0.01)
        err = [abs(a - b) if b is not None else 0.0 for a, b in zip(size, dm["size"])]
        add("dimensions", "PASS" if max(err) <= tol else "FAIL", size, {"size": dm["size"], "tolerance": tol})

    limit("material_slots", cen["materials"]["used"], lim.get("material_slots"))
    allowed = budget.get("alpha_modes_allowed")
    modes = [k for k, v in cen["materials"]["alpha_modes"].items() if v]
    add("alpha_modes", "N/A" if allowed is None else "PASS" if set(modes) <= set(allowed) else "FAIL", modes, allowed, None, cen["materials"]["alpha_modes"])
    limit("textures", t["images_used"], lim.get("textures"))
    limit("texture_dimension", t["max_dimension"], lim.get("texture_max_size"))
    bad_img = [r for r in t["images"] if r.get("error")]
    add("textures_decode", "PASS" if not bad_img else "FAIL", len(bad_img), 0, None, [[r["image"], r["error"]] for r in bad_img] or None)
    tm = budget.get("texture_memory")
    if tm is None:
        add("texture_memory", "N/A", {k: v for k, v in t["gpu_bytes_with_mips"].items() if k in ("RGBA8", "BC7", "ASTC_6x6")}, None, "the budget sets no limit; estimates in bytes")
    else:
        fmt = tm.get("format", "RGBA8")
        if fmt != "mixed_bc" and fmt not in FORMATS:
            raise BadInput(f"texture_memory.format {fmt} is not one of {', '.join(FORMATS)}, mixed_bc")
        val = t["mixed_bc_bytes"] if fmt == "mixed_bc" else t["gpu_bytes_with_mips"][fmt]
        limit("texture_memory", None if val is None else val / 2**20, tm["max_mib"], f"estimate in MiB as {fmt} with mips")
    conf = [r["name"] or r["image"] for r in t["images"] if r["color_space"] == "conflict"]
    add("texture_color_space", "FAIL" if conf else "PASS", conf, [], "one image used as both color (sRGB) and data (linear)")

    uv = budget.get("uv", {})
    miss = [f"{r['mesh']}/{r['primitive']} needs TEXCOORD_{r['missing']}" for r in cen["uv"]["primitives"] if r["missing"]]
    add("uv_sets", "FAIL" if miss else "PASS", miss, [], "every UV set the textures reference exists")
    out = {r["material"]: r["triangles_outside_unit"] for r in cen["uv"]["primitives"] if r.get("triangles_outside_unit")}
    if "allow_out_of_range" in uv:
        bad_r = {k: v for k, v in out.items() if k not in uv["allow_out_of_range"]}
        add("uv_range", "FAIL" if bad_r else "PASS", out, {"allowed": uv["allow_out_of_range"]}, "triangles with UVs outside the unit square, per material")
    else:
        add("uv_range", "N/A", out, None, "the budget sets no UV policy")
    ov = {o["material"]: o["overlap_fraction"] for o in cen["uv"]["overlap_by_material"]}
    if "overlap_max_fraction" in uv:
        lim_o, exempt = uv["overlap_max_fraction"], uv.get("allow_overlap", []) + uv.get("allow_out_of_range", [])
        bad_o = {k: v for k, v in ov.items() if v is not None and v > lim_o and k not in exempt}
        unk = [k for k, v in ov.items() if v is None and k not in exempt]
        add("uv_overlap", "FAIL" if bad_o else "UNKNOWN" if unk else "PASS", ov, {"max_fraction": lim_o, "exempt": exempt}, f"covered texels hit by more than one triangle, at {UV_RES} px", bad_o or unk or None)
    else:
        add("uv_overlap", "N/A", ov, None, "the budget sets no overlap policy")
    td, tb = cen["texel_density"], budget.get("texel_density", {})
    if "min" in tb or "max" in tb:
        m = td["median"]
        add("texel_density", "UNKNOWN" if m is None else "PASS" if tb.get("min", 0) <= m <= tb.get("max", math.inf) else "FAIL", m, {k: tb[k] for k in ("min", "max") if k in tb}, "area-weighted median, texels per meter")
    else:
        add("texel_density", "N/A", td["median"], None, "the budget sets no density")
    limit("texel_density_spread", td["spread_p95_over_p5"], tb.get("spread_max"), "95th over 5th percentile")

    # skinning
    sk, sp = cen["skinning"]["skins"], cen["skinning"]["primitives"]
    need_skin = bool(budget.get("skinned", bool(sk)))
    if need_skin and not sk:
        add("skin_present", "FAIL", 0, 1)
    else:
        add("skin_present", "PASS" if sk else "N/A", len(sk))
    readable = [r for r in sp if r["has_weights"]]
    blocked = any(r.get("readable") is False for r in sp)
    nj = max([s["joints_total"] for s in sk], default=None)
    nd = None if any(s["joints_deform"] is None for s in sk) else sum(s["joints_deform"] for s in sk) if sk else None
    limit("joints_total", nj, lim.get("joints_total"))
    limit("joints_deform", nd, lim.get("joints_deform"), "joints with any weight", {"not_deforming": sk[0]["joints_not_deforming"]} if sk else None)
    jpp = None if blocked else max([len(r["joints_used"]) for r in readable if r.get("joints_used") is not None], default=None)
    limit("joints_per_primitive", jpp, lim.get("joints_per_primitive"))
    if sk:
        inf = None if blocked else max([r["influences_max"] for r in readable if "influences_max" in r], default=None)
        limit("influences_per_vertex", inf, lim.get("influences_per_vertex"), None, {f"{r['node']}/{r['primitive']}": r.get("influences_histogram") for r in readable})

        def agg(name, key, note=None, extra=0):
            if blocked:
                return add(name, "UNKNOWN", None, 0, "weights could not be read")
            n = sum(r.get(key) or 0 for r in readable) + extra
            add(name, "FAIL" if n else "PASS", n, 0, note)
        nw = [f"{r['node']}/{r['primitive']}" for r in sp if not r["has_weights"]]
        add("skinned_primitives_have_weights", "FAIL" if nw else "PASS", nw, [])
        agg("unweighted_vertices", "unweighted_vertices")
        agg("joint_indices", "joint_out_of_range", "weighted joint indices outside the skin")
        bad_w = sum((r.get("negative_weights") or 0) + (r.get("non_finite_weights") or 0) for r in readable)
        add("weights_finite", "UNKNOWN" if blocked else "FAIL" if bad_w else "PASS", bad_w, 0, "negative or non-finite weights")
        tol = budget.get("weights", {}).get("sum_tolerance", 1e-3)
        errs = [r["weight_sum_max_error"] for r in readable if r.get("weight_sum_max_error") is not None]
        add("weight_normalization", "UNKNOWN" if blocked or not errs else "PASS" if max(errs) <= tol else "FAIL", max(errs, default=None), tol, "largest |sum - 1| over weighted vertices")
        dup = sum(r.get("duplicate_influences") or 0 for r in readable)
        add("duplicate_influences", "UNKNOWN" if blocked else "FAIL" if dup else "PASS", dup, 0, "vertices listing one joint twice")
        tol = budget.get("ibm", {}).get("relative_tolerance", 1e-3)
        allow = budget.get("ibm", {}).get("allow_rest_pose_differs", False)
        bad_i, unk_i, worst = [], [], None
        for s in sk:
            ib = s["ibm"]
            if ib is None:
                unk_i.append(s["skin"])
            elif ib.get("count") == 0:
                continue
            elif ib.get("error") or not ib["affine_rows_ok"] or ib["singular"] or not ib["finite"]:
                bad_i.append({"skin": s["skin"], **{k: ib.get(k) for k in ("error", "affine_rows_ok", "singular", "finite")}})
            else:
                worst = max(worst or 0, ib["rest_vs_bind_relative"])
                if ib["rest_vs_bind_relative"] > tol and not allow:
                    bad_i.append({"skin": s["skin"], "worst_joints": ib["worst_joints"]})
        add("inverse_bind_matrices", "FAIL" if bad_i else "UNKNOWN" if unk_i else "PASS", worst, tol, "rest pose against bind pose, worst displacement over skeleton extent" + ("; a differing rest pose is allowed by the budget" if allow else ""), bad_i or None)
        tree = [s["skin"] for s in sk if not s["common_ancestor"] or s["duplicate_joint_names"]]
        add("skeleton_tree", "FAIL" if tree else "PASS", [{"skin": s["skin"], "roots": s["roots"], "duplicate_names": s["duplicate_joint_names"]} for s in sk], None, "joints share an ancestor and names are unique")

    # clips
    clips, cb = cen["clips"], budget.get("clips", {})
    by = {c["name"]: c for c in clips}
    req = cb.get("required")
    if req is None:
        add("clips_required", "N/A", sorted(str(c) for c in by), None, "the budget names no clips")
    else:
        missing = [r["name"] for r in req if r["name"] not in by]
        add("clips_required", "FAIL" if missing else "PASS", sorted(str(c) for c in by), [r["name"] for r in req], None, {"missing": missing} if missing else None)
        off = []
        timed = [r for r in req if r["name"] in by and ("min_s" in r or "max_s" in r)]
        for r in timed:
            d = by[r["name"]]["duration_s"]
            if not r.get("min_s", 0) - 1e-6 <= d <= r.get("max_s", math.inf) + 1e-6:
                off.append(f"{r['name']} lasts {d:.3f} s, expected {r.get('min_s', 0)} to {r.get('max_s', 'any')}")
        add("clip_durations", "N/A" if not timed else "FAIL" if off else "PASS", {r["name"]: by[r["name"]]["duration_s"] for r in timed}, None, None, off or None)
    probs = {str(c["name"]): c["problems"] for c in clips if c["problems"]}
    add("clip_integrity", "N/A" if not clips else "FAIL" if probs else "PASS", sum(map(len, probs.values())), 0, "targets, key counts, increasing times, unit rotations, no channel driven twice", probs or None)
    poses = cb.get("allow_pose_clips", [])
    dead = {str(c["name"]): ("no channel moves" if not c["animates"] else "moves only nodes nothing visible depends on") for c in clips if not c["visible_effect"] and c["name"] not in poses}
    add("clips_animate", "N/A" if not clips else "FAIL" if dead else "PASS", sorted(dead), [], "clips that animate nothing visible", dead or None)
    if cb.get("fps"):
        fps, off = cb["fps"], {}
        for c in clips:
            x = c["_times"] * fps
            if len(x) and np.abs(x - np.round(x)).max() > 0.02:
                off[str(c["name"])] = c["fps_estimate"]
        add("clip_sampling", "N/A" if not clips else "FAIL" if off else "PASS", {str(c["name"]): c["fps_estimate"] for c in clips}, fps, "every key sits on the target frame grid", off or None)
    else:
        add("clip_sampling", "N/A", {str(c["name"]): c["fps_estimate"] for c in clips}, None, "the budget sets no frame rate")
    limit("keyframes", sum(c["keyframes"] for c in clips) if clips else None if lim.get("keyframes") is not None else 0, lim.get("keyframes"))
    loops = [r["name"] for r in (req or []) if r.get("loop") and r["name"] in by]
    if loops:
        bad_l, meas = {}, {}
        for n in loops:
            try:
                e = loop_error(doc, by[n])
            except (gl.GltfError, ValueError, IndexError):
                e = None
            meas[n] = e
            if e is not None and (e["rotation_deg"] > cb.get("loop_tolerance_deg", 0.5) or e["translation_m"] > cb.get("loop_tolerance_m", 0.002)):
                bad_l[n] = e
        add("clip_loops", "FAIL" if bad_l else "UNKNOWN" if any(v is None for v in meas.values()) else "PASS", meas, {"deg": cb.get("loop_tolerance_deg", 0.5), "m": cb.get("loop_tolerance_m", 0.002)}, "first pose against last, root travel excluded", bad_l or None)

    # root motion
    try:
        rm = root_motion(doc, cen, budget.get("root_joint")) if clips else None
    except gl.GltfError:
        rm = None
    tol_m, tol_d = budget.get("root_motion_tolerance_m", 0.01), budget.get("root_motion_tolerance_deg", 1.0)
    want = [r for r in (req or []) if "root_motion" in r]
    if not want:
        add("root_motion", "N/A", {k: v["root"] if v else None for k, v in rm["clips"].items()} if rm and rm["clips"] else None, None, "the budget sets no root motion policy")
    else:
        bad_m, unk_m, meas = {}, [], {}
        for r in want:
            rec = (rm or {}).get("clips") and rm["clips"].get(r["name"])
            if not rec:
                unk_m.append(r["name"])
                continue
            meas[r["name"]] = rec
            root_moves = travels(rec["root"], tol_m, tol_d)
            hips = rec.get("first_deforming")
            hips_moves = travels(hips, tol_m, tol_d) if hips else False
            if r["root_motion"] == "present" and not root_moves:
                bad_m[r["name"]] = f"the root joint stays put, the motion is on {rm['first_deforming_joint']}" if hips_moves else "no net root travel"
            if r["root_motion"] == "none" and (root_moves or hips_moves):
                bad_m[r["name"]] = f"{'the root' if root_moves else rm['first_deforming_joint']} travels in a clip that must stay in place"
        add("root_motion", "FAIL" if bad_m else "UNKNOWN" if unk_m else "PASS", meas, {r["name"]: r["root_motion"] for r in want}, f"net travel above {tol_m} m or {tol_d} degrees counts", bad_m or unk_m or None)

    # sockets and events
    ss = budget.get("sockets")
    if ss is None:
        add("sockets", "N/A", None, None, "the budget names no sockets")
    else:
        srows = socket_rows(doc, ss)
        add("sockets", "FAIL" if any(r["verdict"] == "FAIL" for r in srows) else "PASS", sum(r["verdict"] == "PASS" for r in srows), len(ss), None, srows)
    er = budget.get("events", {}).get("required", [])
    if events is None:
        add("event_markers", "UNKNOWN" if er else "N/A", None, er or None, "no event manifest was given")
    else:
        rows_e = event_rows(doc, clips, events, er)
        v = [r["verdict"] for r in rows_e]
        add("event_markers", "FAIL" if "FAIL" in v else "UNKNOWN" if "UNKNOWN" in v else "PASS" if v else "N/A", v.count("PASS"), len(v), None, rows_e)

    # runtime: never invented
    rb = budget.get("runtime", {})
    meas = (measurements or {}).get("metrics", {})
    ok_src = measurements is not None and measurements.get("device") and measurements.get("tool")
    for key in ("frame_time_ms", "draw_calls", "gpu_time_ms", "skinning_ms", "resident_texture_memory_mib"):
        if key not in rb and key not in meas:
            continue
        val = meas.get(key) if ok_src else None
        if key not in rb:
            add(f"runtime_{key}", "N/A", val, None, "supplied, not measured here")
        elif val is None:
            add(f"runtime_{key}", "UNKNOWN", None, rb[key], "not measured: run the asset in the target engine and pass --measurements with device and tool" if meas.get(key) is None else "the measurements file names no device or tool")
        else:
            add(f"runtime_{key}", "PASS" if val <= rb[key] else "FAIL", val, rb[key], f"supplied ({measurements['device']}, {measurements['tool']}), not measured here")
    return rows, rm


def loop_error(doc, clip):
    """Largest difference between the first and last pose, relative to the first root joint."""
    W = doc.world(clip["index"], [clip["_times"][0], clip["_times"][-1]])
    joints = doc.get("skins")[0]["joints"] if doc.get("skins") else list(range(len(doc.get("nodes"))))
    root = joints[0]
    inv = np.linalg.inv(W[:, root])
    L = inv[:, None] @ W[:, joints]
    t = float(np.linalg.norm(L[1, :, :3, 3] - L[0, :, :3, 3], axis=1).max())
    R = L[1, :, :3, :3] @ np.linalg.inv(L[0, :, :3, :3])
    ang = float(np.degrees(np.arccos(np.clip((np.trace(R, axis1=1, axis2=2) - 1) / 2, -1, 1))).max())
    return {"translation_m": t, "rotation_deg": ang}


def overall(rows, budget):
    required = budget.get("required_checks")
    rows_r = [r for r in rows if required is None or r["check"] in required]
    v = [r["verdict"] for r in rows_r]
    if required is not None:
        names = {r["check"] for r in rows}
        v += ["UNKNOWN" for n in required if n not in names]
    return "FAIL" if "FAIL" in v else "NEEDS_REVIEW" if "UNKNOWN" in v else "PASS"


EXIT = {"PASS": 0, "FAIL": 1, "NEEDS_REVIEW": 2}


def uniform(dt):
    return bool(len(dt) and np.abs(dt - np.median(dt)).max() < 0.02 * np.median(dt))


def fps_of(ut):
    """Keys per second: exact over the whole clip when sampling is uniform, otherwise from the median gap."""
    if len(ut) < 2:
        return None
    return float(np.round((len(ut) - 1) / (ut[-1] - ut[0]), 4)) if uniform(np.diff(ut)) else float(1 / np.median(np.diff(ut)))


def strip(cen):
    """The census without arrays."""
    def walk(o):
        if isinstance(o, dict):
            return {k: walk(v) for k, v in o.items() if not str(k).startswith("_")}
        return [walk(v) for v in o] if isinstance(o, (list, tuple)) else o
    return r6(walk(cen))


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BadInput(f"{what} not found: {Path(path).name}") from None
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise BadInput(f"{what} is not valid JSON: {e}") from None


def check(asset, budget, events=None, source=None, measurements=None):
    doc, W, cen, prims, deformed = census(asset)
    src = census(source)[2] if source else None
    rows, rm = run_checks(doc, cen, budget, events, src, measurements)
    rep = strip(cen)
    rep["root_motion"] = r6(rm)
    rep["checks"] = rows
    rep["verdict"] = overall(rows, budget)
    rep["counts"] = {k: sum(r["verdict"] == k for r in rows) for k in ("PASS", "FAIL", "UNKNOWN", "N/A")}
    return rep, (doc, W, cen, prims, deformed)


# ---------------------------------------------------------------------------- compare

METRICS = [("triangles", lambda c: c["geometry"]["triangles_rendered"]), ("vertices", lambda c: c["geometry"]["vertices_rendered"]),
           ("primitives", lambda c: c["geometry"]["primitives_rendered"]), ("draw_calls_main_estimate", lambda c: c["draw_estimate"]["main_total"]),
           ("materials", lambda c: c["materials"]["used"]), ("images", lambda c: c["textures"]["images_used"]),
           ("texture_bytes_RGBA8_mips", lambda c: c["textures"]["gpu_bytes_with_mips"]["RGBA8"]), ("texture_bytes_BC7_mips", lambda c: c["textures"]["gpu_bytes_with_mips"]["BC7"]),
           ("vertex_buffer_bytes", lambda c: c["geometry"]["vertex_buffer_bytes"]), ("joints", lambda c: max([s["joints_total"] for s in c["skinning"]["skins"]], default=0)),
           ("joints_deform", lambda c: sum(s["joints_deform"] or 0 for s in c["skinning"]["skins"])), ("clips", lambda c: len(c["clips"])),
           ("keyframes", lambda c: sum(x["keyframes"] for x in c["clips"])), ("texel_density_median", lambda c: c["texel_density"]["median"]),
           ("file_bytes", lambda c: c["file"]["bytes"]), ("frame_time_ms", lambda c: None), ("measured_draw_calls", lambda c: None)]


def compare(before, after, budget, events=None, allow=()):
    (ra, (da, _, ca, _, _)), (rb, (db, _, cb, _, _)) = check(before, budget, events), check(after, budget, events)
    table = []
    for name, f in METRICS:
        a, b = f(ca), f(cb)
        table.append({"metric": name, "before": r6(a), "after": r6(b), "delta": r6(b - a) if a is not None and b is not None else None,
                      "ratio": r6(b / a) if a and b is not None else None, **({"note": "not measurable from a file"} if a is None and b is None else {})})
    rows = []

    def kept(name, lost, detail=None):
        rows.append({"check": name, "verdict": "PASS" if not lost else "N/A" if name[5:] in allow else "FAIL", "lost": r6(lost), **({"note": "loss allowed on the command line"} if lost and name[5:] in allow else {})})
    jn = lambda d: {d.get("nodes")[j].get("name") for s in d.get("skins") for j in s["joints"]}
    kept("kept_joints", sorted(str(x) for x in jn(da) - jn(db)))
    dur = lambda c: {str(x["name"]): x["duration_s"] for x in c["clips"]}
    A, B = dur(ca), dur(cb)
    kept("kept_clips", sorted(set(A) - set(B)) + [f"{k}: {A[k]:.3f} s became {B[k]:.3f} s" for k in A if k in B and abs(A[k] - B[k]) > 1e-3])
    leaf = lambda d: {n.get("name") for i, n in enumerate(d.get("nodes")) if "mesh" not in n and i not in {j for s in d.get("skins") for j in s["joints"]} and n.get("name")}
    kept("kept_named_nodes", sorted(leaf(da) - leaf(db)))
    sa, sb = ca["dimensions_m"]["size"], cb["dimensions_m"]["size"]
    err = float(np.abs(np.array(sa) - np.array(sb)).max()) if sa is not None and sb is not None else None
    tol = budget.get("compare", {}).get("dimension_tolerance_m", 0.01)
    rows.append({"check": "kept_dimensions", "verdict": "UNKNOWN" if err is None else "PASS" if err <= tol else "FAIL", "max_difference_m": r6(err), "tolerance_m": tol})
    va, vb = {r["check"]: r["verdict"] for r in ra["checks"]}, {r["check"]: r["verdict"] for r in rb["checks"]}
    changed = [{"check": k, "before": va.get(k), "after": vb[k]} for k in vb if va.get(k) != vb[k]]
    rows.append({"check": "no_regressions", "verdict": "FAIL" if any(c["after"] == "FAIL" for c in changed) else "PASS", "changed": changed})
    rows.append({"check": "after_meets_budget", "verdict": {"PASS": "PASS", "FAIL": "FAIL", "NEEDS_REVIEW": "UNKNOWN"}[rb["verdict"]]})
    v = [r["verdict"] for r in rows]
    return {"tool": "charbudget compare", "version": VERSION, "before": ra["file"], "after": rb["file"], "before_verdict": ra["verdict"], "after_verdict": rb["verdict"],
            "metrics": table, "checks": rows, "verdict": "FAIL" if "FAIL" in v else "NEEDS_REVIEW" if "UNKNOWN" in v else "PASS"}


# ---------------------------------------------------------------------------- output

def short(v):
    if isinstance(v, float):
        return f"{v:.4g}"
    s = json.dumps(v) if isinstance(v, (dict, list)) else str(v)
    return s if len(s) <= 64 else s[:61] + "..."


def print_table(rep):
    print(f"{rep['file']['name']}: {rep['verdict']}  " + "  ".join(f"{k} {v}" for k, v in rep["counts"].items()))
    for r in rep["checks"]:
        print(f"  {r['verdict']:7} {r['check']:32} {short(r['measured']):28} target {short(r['target'])}" + (f"  ({r['detail'] if not isinstance(r.get('detail'), (dict, list)) else short(r['detail'])})" if r["verdict"] in ("FAIL", "UNKNOWN") and r.get("detail") else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "census", "sheet"):
        p = sub.add_parser(name)
        p.add_argument("asset")
        p.add_argument("--out")
        p.add_argument("--budget", required=name == "check")
        p.add_argument("--events")
        p.add_argument("--source")
        p.add_argument("--measurements")
        p.add_argument("--sheet")
    p = sub.add_parser("compare")
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--budget", required=True)
    p.add_argument("--events")
    p.add_argument("--allow", default="")
    p.add_argument("--out")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        if a.cmd == "compare":
            rep = compare(a.before, a.after, load_json(a.budget, "budget"), load_json(a.events, "events") if a.events else None, [x for x in a.allow.split(",") if x])
            for m in rep["metrics"]:
                print(f"  {m['metric']:28} {short(m['before']):>14} -> {short(m['after']):>14}   {'x' + format(m['ratio'], '.3f') if m['ratio'] is not None else ''}")
            for r in rep["checks"]:
                print(f"  {r['verdict']:7} {r['check']} {short(r.get('lost') or r.get('changed') or r.get('max_difference_m') or '')}")
            print(rep["verdict"])
        else:
            budget = load_json(a.budget, "budget") if a.budget else {}
            if not isinstance(budget, dict):
                raise BadInput("the budget must be a JSON object")
            rep, art = check(a.asset, budget, load_json(a.events, "events") if a.events else None, a.source, load_json(a.measurements, "measurements") if a.measurements else None)
            if a.cmd == "census":
                for k in ("checks", "verdict", "counts"):
                    rep.pop(k)
                print(json.dumps({k: rep[k] for k in ("geometry", "draw_estimate", "dimensions_m")}, indent=1))
            else:
                print_table(rep)
            dst = a.out if a.cmd == "sheet" else a.sheet
            if dst:
                from sheet import draw_sheet
                draw_sheet(art, rep, dst)
                if a.cmd == "sheet":
                    return 0
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(json.dumps(r6(rep), indent=1, allow_nan=False) + "\n", encoding="utf-8")
        return 0 if a.cmd == "census" else EXIT[rep["verdict"]]
    except (BadInput, gl.GltfError) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 3
    except (KeyError, TypeError, IndexError, ValueError, AttributeError, RecursionError, MemoryError, OverflowError) as e:
        print(f"bad input: the document or budget has an unexpected shape ({type(e).__name__}: {e})", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())

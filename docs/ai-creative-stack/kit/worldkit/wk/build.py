"""Compile a validated world to GLB (Y-up, meters), collider GLB, viewer and a build record."""
import io
import json
import sys
from pathlib import Path

import numpy as np

from . import gen, glbw, shell
from .manifest import ROOT, UNIT_M, color, sha256, tkterrain

HERE = Path(__file__).resolve().parents[1]
LEAF_T, LEAF_GAP = 0.04, 0.005
DEFAULTS = {"wall": "#e8e1d4", "floor": "#b79a78", "ceiling": "#f0ece4", "exterior": "#cfc4b2", "ground": "#8fa86a", "steep": "#9a9284", "path": "#d9c39a"}


class BuildError(Exception):
    pass


def rot(deg):
    """Rotation matrix from one yaw or [rx, ry, rz] about fixed axes, degrees."""
    rx, ry, rz = (0, 0, deg) if np.isscalar(deg) else deg
    c, s = np.cos(np.radians([rx, ry, rz])), np.sin(np.radians([rx, ry, rz]))
    X = np.array([[1, 0, 0], [0, c[0], -s[0]], [0, s[0], c[0]]])
    Y = np.array([[c[1], 0, s[1]], [0, 1, 0], [-s[1], 0, c[1]]])
    Z = np.array([[c[2], -s[2], 0], [s[2], c[2], 0], [0, 0, 1]])
    return Z @ Y @ X


def trs(pos, R, s):
    M = np.eye(4)
    M[:3, :3] = R * np.asarray(s, float)
    M[:3, 3] = pos
    return M


# ----------------------------------------------------------------------------- assets to parts

def asset_parts(w, a):
    """List of {V, F, mat} in the asset frame (ENU, meters, pivot at the origin), or None when there is nothing to build."""
    m, rp = w.m, a["representation"]
    if rp == "procedural":
        p = a["procedural"]
        if p["generator"] not in gen.GENERATORS:
            return None
        return [{"V": V, "F": F, "mat": ("m", n) if n else ("d", "#c8c2b8")} for V, F, n in gen.make(p["generator"], p.get("params", {}), p.get("seed", m["seed"]))]
    if rp == "voxel":
        v = a["voxel"]
        if "cells" not in v:
            return None
        parts = [{"V": V, "F": F, "mat": ("d", color(m, v["palette"][c]))} for V, F, c in gen.voxel_mesh(v["cells"], v["spacing_m"], v["palette"])]
    elif rp == "splat" or "file" not in a:
        return None
    else:
        f = w.base / a["file"]
        parts = _gltf_parts(f) if f.suffix.lower() in (".glb", ".gltf") else _trimesh_parts(f, a)
    return _pivot(parts, a.get("pivot", "file"))


def _pivot(parts, kind):
    P = np.concatenate([p["V"] for p in parts])
    lo, hi = P.min(0), P.max(0)
    c = (lo + hi) / 2
    o = {"file": np.zeros(3), "base_center": np.array([c[0], c[1], lo[2]]), "center": c, "top_center": np.array([c[0], c[1], hi[2]]), "wall_back": np.array([c[0], hi[1], c[2]])}[kind]
    for p in parts:
        p["V"] = p["V"] - o
    return parts


def _gltf_parts(f):
    sys.path.insert(0, str(ROOT / "kit/charbudget"))
    import gltfio
    g = gltfio.Gltf.load(f)
    out, worlds = [], {}
    par = g.parents()
    for i in g.order():
        n = g.get("nodes")[i]
        M = np.array(n["matrix"], float).reshape(4, 4).T if "matrix" in n else gltfio.compose(np.array(n.get("translation", [0, 0, 0]), float), np.array(n.get("rotation", [0, 0, 0, 1]), float), np.array(n.get("scale", [1, 1, 1]), float))
        worlds[i] = worlds[par[i]] @ M if i in par else M
        if "mesh" not in n:
            continue
        for p in g.get("meshes")[n["mesh"]]["primitives"]:
            if p.get("mode", 4) != 4:
                continue
            V = np.asarray(g.accessor(p["attributes"]["POSITION"]), float)
            F = np.asarray(g.accessor(p["indices"]), int).reshape(-1, 3) if "indices" in p else np.arange(len(V)).reshape(-1, 3)
            V = V @ worlds[i][:3, :3].T + worlds[i][:3, 3]
            if np.linalg.det(worlds[i][:3, :3]) < 0:
                F = F[:, ::-1]
            rec = {"V": V @ glbw.A, "F": F, "mat": ("d", "#c8c2b8")}        # Y-up back to ENU
            if "material" in p:
                mt = g.get("materials")[p["material"]]
                pbr = mt.get("pbrMetallicRoughness", {})
                c = np.array(pbr.get("baseColorFactor", [1, 1, 1, 1])[:3], float)
                c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - 0.055)
                hexc = "#" + "".join(f"{int(round(v * 255)):02x}" for v in np.clip(c, 0, 1))
                rec["mat"] = ("d", hexc, float(pbr.get("roughnessFactor", 1.0)), float(pbr.get("metallicFactor", 1.0)))
                info = pbr.get("baseColorTexture")
                if info and info.get("texCoord", 0) == 0 and "TEXCOORD_0" in p["attributes"]:
                    im = g.texture_image(info["index"])
                    rec["uv"] = np.asarray(g.accessor(p["attributes"]["TEXCOORD_0"]), float)
                    rec["image"] = (f"{f.name}:{im}", g.image_bytes(im)[0], g.get("images")[im].get("mimeType", "image/png"))
            out.append(rec)
    if not out:
        raise BuildError(f"{f.name} holds no triangles")
    return out


def _trimesh_parts(f, a):
    import trimesh
    s = trimesh.load(f, process=False, force="mesh")
    V = np.asarray(s.vertices, float) * UNIT_M[a.get("units", "m")]
    if a.get("up", "Z") == "Y":
        V = V @ glbw.A
    return [{"V": V, "F": np.asarray(s.faces, int), "mat": ("d", "#c8c2b8")}]


# ----------------------------------------------------------------------------- build

def build(w, out, inline=True):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m, g = w.m, glbw.Glb()
    rec = {"tool": "worldkit", "world_id": m["world_id"], "units": "m", "manifest_axes": "ENU", "file_axes": "Y-up", "transform": m["target"]["transform"],
           "origin": m["origin"], "seed": m["seed"], "unbuilt": [], "placements": {}, "buildings": [], "terrain": {}}
    mats = m.get("materials", {})

    def mat(name, default):
        if name and name in mats:
            x = mats[name]
            return g.material(name, color(m, x["color"]), x.get("roughness", 0.9), x.get("metallic", 0.0), color(m, x["emissive"]) if "emissive" in x else None, x.get("opacity", 1.0), x.get("double_sided", False), name=name)
        return g.material(f"default:{default}", default, name=f"default {default}")
    g.mat_of = mat
    root = g.node(f"world:{m['world_id']}", extras={"kind": "world", "id": m["world_id"], "transform": m["target"]["transform"]})
    # rooms and shells
    room_node = {}
    for r in w.rooms:
        room_node[r["id"]] = g.node(f"room:{r['id']}", root, position=[*r["origin"], r["z0"]], extras={"kind": "room", "id": r["id"]})
    for k, group in enumerate(shell.clusters(w.rooms)):
        faces, info = shell.build(group, [v for v in m.get("voids", [])])
        b = g.node(f"building:{k}", root, extras={"kind": "building", "rooms": [r["id"] for r in group]})
        by = {r["id"]: r["src"].get("materials", {}) for r in group}
        home = {o["id"]: r["id"] for r in group for o in r["openings"]}
        nodes, tris = {}, 0
        for (kind, i), (P, F) in sorted(faces.items()):
            rid = home[i] if kind == "reveal" else i
            V, F = shell.compact(P, F)
            key = {"reveal": "wall", "top": "wall", "under": "exterior"}.get(kind, kind)
            nodes.setdefault((rid if kind in ("floor", "wall", "ceiling", "reveal") else f"{rid}", "in" if kind in ("floor", "wall", "ceiling", "reveal") else "out"), []).append((kind, {"V": V, "F": F, "material": mat(by[rid].get(key), DEFAULTS[key])}))
            tris += len(F)
        for (rid, side), parts in sorted(nodes.items()):
            name = f"shell:{rid}" if side == "in" else f"exterior:{rid}"
            g.node(name, b, g.mesh(name, [p for _, p in parts], smooth=1.0), extras={"kind": "shell", "id": rid, "surfaces": sorted({kk for kk, _ in parts})})
        rec["buildings"].append({"rooms": [r["id"] for r in group], "triangles": tris, "solid_volume_m3": info["volume_m3"], "faces_before_merge": info["faces_before_merge"]})
        for r in group:
            for o in r["openings"]:
                _fittings(g, b, r, o, m)
    # terrain
    if w.tiles:
        _terrain(w, g, root, rec)
    # assets and placements
    mesh_of, parts_of = {}, {}
    for a in m["assets"]:
        parts = asset_parts(w, a)
        if parts is None:
            rec["unbuilt"].append({"asset": a["id"], "representation": a["representation"], "why": "a splat is drawn by its own renderer" if a["representation"] == "splat" else "worldkit has no such generator" if a["representation"] == "procedural" else "the manifest has no geometry for it"})
            continue
        parts_of[a["id"]] = parts
        pr = []
        for p in parts:
            q = {"V": p["V"], "F": p["F"]}
            if p["mat"][0] == "m":
                q["material"] = mat(p["mat"][1], "#c8c2b8")
            elif "image" in p:
                key, data, mime = p["image"]
                if ("tex", key) not in g.mats:
                    g.mats[("tex", key)] = g.texture(data, mime)
                q["uv"] = p["uv"]
                q["material"] = g.material(("img", key, *p["mat"][1:]), *p["mat"][1:], texture=g.mats[("tex", key)], name=key)
            else:
                q["material"] = g.material(p["mat"], *p["mat"][1:], name=f"{a['id']} {p['mat'][1]}")
            pr.append(q)
        merged = {}
        for q in pr:                      # one primitive per material
            if "uv" in q:
                merged[len(merged), "uv"] = q
                continue
            e = merged.setdefault(q["material"], {"V": [], "F": [], "n": 0, "material": q["material"]})
            e["V"].append(q["V"])
            e["F"].append(q["F"] + e["n"])
            e["n"] += len(q["V"])
        final = [q if "uv" in q else {"V": np.concatenate(q["V"]), "F": np.concatenate(q["F"]), "material": q["material"]} for q in merged.values()]
        mesh_of[a["id"]] = g.mesh(f"asset:{a['id']}", final)
    world_M, node_of = _place(w, g, root, room_node, mesh_of, parts_of, rec)
    rec["cameras"], rec["lights"] = m.get("cameras", []), m.get("lights", [])
    size = g.save(out / "world.glb")
    rec["glb"] = {"file": "world.glb", "bytes": size, "sha256": sha256(out / "world.glb")}
    rec["colliders"] = _colliders(w, out, world_M, parts_of)
    (out / "build.json").write_text(json.dumps(tkterrain.jsonable(rec), indent=1) + "\n", encoding="utf-8", newline="\n")
    _viewer(w, out, inline)
    return rec


def _fittings(g, parent, r, o, m):
    """Door leaf (hinged at its built angle) or window pane and frame."""
    p, d, n = shell.edge_frame(r, o["edge"])
    z = r["z0"] + o["sill"]
    pal = m.get("palette", {})
    if o["kind"] == "window":
        t = 0.04
        mid = o["depth"] / 2
        R = np.column_stack([[*d, 0], [*n, 0], [0, 0, 1]])
        R = R if np.linalg.det(R) > 0 else R @ np.diag([1, -1, 1])
        W, H = o["width"], o["height"]
        fr = [gen.box((0, mid - t / 2, 0), (W, mid + t / 2, t)), gen.box((0, mid - t / 2, H - t), (W, mid + t / 2, H)), gen.box((0, mid - t / 2, t), (t, mid + t / 2, H - t)), gen.box((W - t, mid - t / 2, t), (W, mid + t / 2, H - t)),
              gen.box((W / 2 - t / 2, mid - t / 2, t), (W / 2 + t / 2, mid + t / 2, H - t))]
        B = np.column_stack([[*d, 0], [*n, 0], [0, 0, 1]])
        base = np.array([*(p + d * o["offset"]), z])
        parts = []
        fm = g.material("window frame", pal.get("trim", "#f4f1ea"), 0.6, name="window frame")
        gm = g.material("glass", pal.get("glass", "#bcd3dc"), 0.15, 0.0, None, 0.28, True, name="glass")
        flip = np.linalg.det(B) < 0
        for V, F in fr:
            parts.append({"V": V @ B.T + base, "F": F[:, ::-1] if flip else F, "material": fm})
        for x0, x1 in ((t, W / 2 - t / 2), (W / 2 + t / 2, W - t)):
            V, F = gen.box((x0, mid - 0.004, t), (x1, mid + 0.004, H - t))
            parts.append({"V": V @ B.T + base, "F": F[:, ::-1] if flip else F, "material": gm})
        g.node(f"window:{o['id']}", parent, g.mesh(f"window:{o['id']}", parts), extras={"kind": "window", "id": o["id"], "room": r["id"]})
        return
    if o["kind"] != "door" or o["swing"] == "none":
        return
    lw, lh = o["width"] - 2 * LEAF_GAP, o["height"] - 2 * LEAF_GAP
    dm = g.material("door", pal.get("door", pal.get("oak", "#9c6b43")), 0.65, name="door")
    if o["swing"] == "slide":
        V, F = gen.box((0, 0, 0), (lw, LEAF_T, lh))
        shift = o["width"] * (o["open_deg"] / 90 if o["open_deg"] else 1.0)
        base = np.array([*(p + d * (o["offset"] + LEAF_GAP + (shift if o["hinge"] == "end" else -shift)) - n * (LEAF_T + 0.01)), z + LEAF_GAP])
        B = np.column_stack([[*d, 0], [*(-n), 0], [0, 0, 1]])
        node_extras = {"kind": "door", "id": o["id"], "room": r["id"], "swing": "slide"}
        mesh = g.mesh(f"door:{o['id']}", [{"V": V @ B.T, "F": F, "material": dm}])
        g.node(f"door:{o['id']}", parent, mesh, position=base, extras=node_extras)
        return
    face = p if o["swing"] == "in" else p + n * o["depth"]
    inward = -n if o["swing"] == "in" else n            # the side the leaf opens to
    hs = o["offset"] + LEAF_GAP if o["hinge"] == "start" else o["offset"] + o["width"] - LEAF_GAP
    along = d if o["hinge"] == "start" else -d
    # leaf frame: x from the hinge along the closed leaf, y into the wall, so the closed leaf is flush with the face
    X, Y = np.array([*along, 0]), np.array([*(-inward), 0])
    V, F = gen.box((0, 0, 0), (lw, LEAF_T, lh))
    B = np.column_stack([X, Y, [0, 0, 1]])
    if np.linalg.det(B) < 0:
        F = F[:, ::-1]
    turn = 1.0 if along[0] * inward[1] - along[1] * inward[0] > 0 else -1.0     # yaw that carries x toward the opening side
    knob = gen.box((lw - 0.1, -0.05, 0.98), (lw - 0.06, 0.0, 1.06)) if lh > 1.2 else None
    parts = [{"V": V @ B.T, "F": F, "material": dm}]
    mesh = g.mesh(f"door:{o['id']}", parts)
    g.node(f"door:{o['id']}", parent, mesh, position=np.array([*(face + d * hs), z + LEAF_GAP]), R=rot(turn * o["open_deg"]),
           extras={"kind": "door", "id": o["id"], "room": r["id"], "swing": o["swing"], "open_deg": o["open_deg"], "swing_deg": o["swing_deg"]})
    del knob


# ----------------------------------------------------------------------------- terrain

def _mix(a, b, k):
    return a + (b - a) * k[..., None]


def ground_texture(w, hf, px):
    """sRGB albedo: ground, steep rock by slope, paths by distance, with a faint seeded mottle."""
    from PIL import Image
    m = w.m
    ms = w.terrain.get("materials", {})
    col = lambda k: np.array([int(color(m, m["materials"][ms[k]]["color"])[i:i + 2], 16) if k in ms else int(DEFAULTS[k][i:i + 2], 16) for i in (1, 3, 5)], float)
    x0, y0, x1, y1 = hf.extent()
    nx = max(16, min(1024, int(round((x1 - x0) * px))))
    ny = max(16, min(1024, int(round((y1 - y0) * px))))
    X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) / nx * (x1 - x0), y1 - (np.arange(ny) + 0.5) / ny * (y1 - y0))
    e = 0.5 * min(hf.spacing)
    z = lambda dx, dy: hf.at(np.clip(X + dx, x0, x1), np.clip(Y + dy, y0, y1))
    slope = np.degrees(np.arctan(np.hypot((z(e, 0) - z(-e, 0)) / (2 * e), (z(0, e) - z(0, -e)) / (2 * e))))
    slope = np.nan_to_num(slope)
    n = tkterrain.gradient_noise(X * 0.55, Y * 0.55, m["seed"] + 5) + 0.5 * tkterrain.gradient_noise(X * 1.7, Y * 1.7, m["seed"] + 6)
    img = np.broadcast_to(col("ground"), (ny, nx, 3)).astype(float)
    img = img * (1 + 0.055 * n[..., None])
    k = np.clip((slope - 24 + 5 * n) / 10, 0, 1)
    img = _mix(img, np.broadcast_to(col("steep"), img.shape) * (1 + 0.06 * n[..., None]), k * k * (3 - 2 * k))
    for p in m.get("paths", []):
        if not p.get("points"):
            continue
        pts = smooth_line(p["points"])
        d = np.full(X.shape, np.inf)
        for a, b in zip(pts, pts[1:]):
            v = b - a
            t = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / max(v @ v, 1e-12), 0, 1)
            d = np.minimum(d, np.hypot(X - a[0] - t * v[0], Y - a[1] - t * v[1]))
        edge = p["width"] / 2 + 0.06 * n
        k = np.clip((edge + 0.05 - d) / 0.1, 0, 1)
        img = _mix(img, np.broadcast_to(col("path"), img.shape) * (1 + 0.05 * n[..., None]), k)
    buf = io.BytesIO()
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(buf, "PNG", optimize=True)
    return buf.getvalue()


def smooth_line(pts, per=12):
    """Catmull-Rom through the points, so a drawn path bends instead of kinking."""
    p = np.array(pts, float)
    if len(p) < 3:
        return p
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, per, endpoint=False)[:, None]
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack([*out, p[-1:]])


def _terrain(w, g, root, rec):
    t = w.terrain
    node = g.node(f"terrain:{t['id']}", root, extras={"kind": "terrain", "id": t["id"], "vertical_exaggeration": t["vertical_exaggeration"]})
    # shared normals: average over every tile that owns the post
    acc = {}
    for hf in w.tiles.values():
        z = hf.z
        gx, gy = np.zeros_like(z), np.zeros_like(z)
        with np.errstate(invalid="ignore"):
            gx[:, 1:-1], gx[:, 0], gx[:, -1] = (z[:, 2:] - z[:, :-2]) / (2 * hf.spacing[0]), (z[:, 1] - z[:, 0]) / hf.spacing[0], (z[:, -1] - z[:, -2]) / hf.spacing[0]
            gy[1:-1], gy[0], gy[-1] = (z[2:] - z[:-2]) / (2 * hf.spacing[1]), (z[1] - z[0]) / hf.spacing[1], (z[-1] - z[-2]) / hf.spacing[1]
        X, Y = np.meshgrid(hf.xs(), hf.ys())
        hf._n = np.stack([-np.nan_to_num(gx), -np.nan_to_num(gy), np.ones_like(z)], -1)
        for j, i in [(j, i) for j in range(z.shape[0]) for i in (0, z.shape[1] - 1)] + [(j, i) for j in (0, z.shape[0] - 1) for i in range(1, z.shape[1] - 1)]:
            k = (round(X[j, i], 5), round(Y[j, i], 5))
            acc[k] = acc.get(k, 0) + hf._n[j, i]
    seam_edges = {}
    for s in t.get("seams", []):
        seam_edges.setdefault(s["a"], set()).add(s.get("a_edge", "east"))
        seam_edges.setdefault(s["b"], set()).add(s.get("b_edge", "west"))
    zmin = min(float(np.nanmin(hf.z)) for hf in w.tiles.values())
    base_z = zmin - t.get("skirt_m", 0.0)
    for tid, hf in w.tiles.items():
        ny, nx = hf.shape
        for j in range(ny):
            for i in range(nx):
                if j in (0, ny - 1) or i in (0, nx - 1):
                    k = (round(hf.xs()[i], 5), round(hf.ys()[j], 5))
                    hf._n[j, i] = acc[k] / np.linalg.norm(acc[k])
        N = hf._n / np.linalg.norm(hf._n, axis=2, keepdims=True)
        X, Y = np.meshgrid(hf.xs(), hf.ys())
        ok = np.isfinite(hf.z)
        V = np.stack([X, Y, np.where(ok, hf.z, 0)], -1).reshape(-1, 3)
        ix = np.arange(nx * ny).reshape(ny, nx)
        a, b, c, d = ix[:-1, :-1].ravel(), ix[:-1, 1:].ravel(), ix[1:, 1:].ravel(), ix[1:, :-1].ravel()
        F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        F = F[ok.ravel()[F].all(1)]
        uv = np.stack([(X - hf.xs()[0]) / (hf.xs()[-1] - hf.xs()[0]), 1 - (Y - hf.ys()[0]) / (hf.ys()[-1] - hf.ys()[0])], -1).reshape(-1, 2)
        ext = max(hf.xs()[-1] - hf.xs()[0], hf.ys()[-1] - hf.ys()[0])
        tex = g.texture(ground_texture(w, hf, min(32.0, 512 / ext)))
        gm = g.material(f"ground:{tid}", "#ffffff", 1.0, texture=tex, name=f"ground {tid}")
        used = np.unique(F)
        back = np.zeros(len(V), int)
        back[used] = np.arange(len(used))
        g.node(f"terrain:{tid}", node, g.mesh(f"terrain:{tid}", [{"V": V[used], "F": back[F], "N": N.reshape(-1, 3)[used], "uv": uv[used], "material": gm}]), extras={"kind": "terrain_tile", "id": tid})
        if t.get("skirt_m", 0) > 0:
            sm = g.mat_of(t.get("materials", {}).get("steep"), DEFAULTS["steep"])
            P, G = [], []
            for edge, line in (("south", ix[0]), ("east", ix[:, -1]), ("north", ix[-1][::-1]), ("west", ix[:, 0][::-1])):
                if edge in seam_edges.get(tid, ()) or not ok.ravel()[line].all():
                    continue
                o = len(P)
                P += [*V[line], *(V[line] * [1, 1, 0] + [0, 0, base_z])]
                n = len(line)
                for q in range(n - 1):
                    G += [(o + q, o + n + q, o + n + q + 1), (o + q, o + n + q + 1, o + q + 1)]
            if G:
                o = len(P)
                x0, y0, x1, y1 = hf.extent()
                P += [np.array(v) for v in ((x0, y0, base_z), (x1, y0, base_z), (x1, y1, base_z), (x0, y1, base_z))]
                G += [(o, o + 2, o + 1), (o, o + 3, o + 2)]
                g.node(f"skirt:{tid}", node, g.mesh(f"skirt:{tid}", [{"V": np.array(P), "F": np.array(G), "material": sm}], smooth=15.0), extras={"kind": "skirt", "id": tid})
        rec["terrain"][tid] = {"posts": [nx, ny], "triangles": int(len(F)), "extent": hf.extent(), "z_min": float(np.nanmin(hf.z)), "z_max": float(np.nanmax(hf.z)), "nodata": w.terrain_record.get(tid)}
    rec["terrain_settings"] = {k: t.get(k) for k in ("vertical_exaggeration", "z_reference", "pads", "skirt_m")}
    rec["terrain_base_z"] = base_z


def terrain_at(w, x, y):
    """Height of the built ground at points, NaN where there is none."""
    z = np.full(np.broadcast(x, y).shape, np.nan)
    for hf in w.tiles.values():
        h = hf.at(x, y)
        z = np.where(np.isfinite(z), z, h)
    return z


# ----------------------------------------------------------------------------- placements

def drop_height(V, at):
    """How far down the object can go before its underside touches: min over underside points of z - support(x, y)."""
    lo = V[:, 2].min()
    feet = V[V[:, 2] <= lo + 0.02]
    s = at(feet[:, 0], feet[:, 1])
    d = feet[:, 2] - s
    return float(np.nanmin(d)) if np.isfinite(d).any() else None


def surface_at(T, x, y):
    """Highest surface of triangles T under each point."""
    x, y = np.atleast_1d(x), np.atleast_1d(y)
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    k = np.abs(det) > 1e-14
    a, b, c, det = a[k], b[k], c[k], det[k]
    px, py = x[:, None] - a[:, 0], y[:, None] - a[:, 1]
    u = (px * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * py) / det
    v = ((b[:, 0] - a[:, 0]) * py - px * (b[:, 1] - a[:, 1])) / det
    hit = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
    z = np.where(hit, a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2]), -np.inf)
    z = z.max(1) if z.shape[1] else np.full(len(x), -np.inf)
    return np.where(np.isfinite(z), z, np.nan)


def tri_of(parts, M):
    out = []
    for p in parts:
        V = p["V"] @ M[:3, :3].T + M[:3, 3]
        out.append(V[p["F"]])
    return np.concatenate(out)


def _place(w, g, root, room_node, mesh_of, parts_of, rec):
    world_M, node_of, todo = {}, {}, list(w.m["placements"])
    while todo:
        rest = []
        for p in todo:
            par = p["parent"]
            if par in w.placements and par not in world_M:
                rest.append(p)
                continue
            base = np.eye(4) if par == "world" else trs([*w.by_room[par]["origin"], w.by_room[par]["z0"]], np.eye(3), 1) if par in w.by_room else world_M[par]
            R = rot(p.get("rotation_deg", 0.0))
            s = p.get("scale", 1.0)
            s = np.array([s] * 3 if np.isscalar(s) else s, float)
            pos = np.array(p["position"], float)
            M = base @ trs(pos, R, s)
            parts = parts_of.get(p["asset"])
            if p.get("snap") and parts:
                dz = _snap(w, p, M, parts, world_M, parts_of)
                if dz is None:
                    raise BuildError(f"{p['id']}: nothing under it to snap to")
                # the drop is a world vertical, the node position is in the parent frame
                pos = pos + np.linalg.solve(base[:3, :3], np.array([0, 0, dz]))
                M = base @ trs(pos, R, s)
            world_M[p["id"]] = M
            parent = root if par == "world" else room_node.get(par, node_of.get(par))
            a = w.assets[p["asset"]]
            node_of[p["id"]] = g.node(f"placement:{p['id']}", parent, mesh_of.get(p["asset"]), pos, R, tuple(map(float, s)),
                                      extras={"kind": "placement", "id": p["id"], "asset": p["asset"], "representation": a["representation"], "support": p["support"], "source": a["source"]["name"], "license": a["source"]["license"]})
            rec["placements"][p["id"]] = {"asset": p["asset"], "matrix_enu": M.tolist(), "snapped": bool(p.get("snap")), "support": p["support"]}
        if len(rest) == len(todo):
            raise BuildError("placement parents form a loop")
        todo = rest
    return world_M, node_of


def _snap(w, p, M, parts, world_M, parts_of):
    V = np.concatenate([q["V"] for q in parts]) @ M[:3, :3].T + M[:3, 3]
    s, off = p["support"], float(p["position"][2])
    room = p["parent"] if p["parent"] in w.by_room else None
    if s == "terrain":
        d = drop_height(V, lambda x, y: terrain_at(w, x, y))
    elif s == "floor":
        cur = p
        while cur["parent"] in w.placements:
            cur = w.placements[cur["parent"]]
        z0 = w.by_room[cur["parent"]]["z0"]
        d = float(V[:, 2].min() - z0)
    elif s == "ceiling" and room:
        return float(w.by_room[room]["z1"] - V[:, 2].max())
    elif s == "surface":
        T = tri_of(parts_of[w.placements[p["parent"]]["asset"]], world_M[p["parent"]])
        d = drop_height(V, lambda x, y: surface_at(T, x, y))
    else:
        return 0.0
    return None if d is None else -d - float(p.get("embed_m", 0.0)) + (off if s != "surface" or off else 0.0) * 1.0


# ----------------------------------------------------------------------------- colliders

def _colliders(w, out, world_M, parts_of):
    """colliders.glb: one node per placement whose collider is not its own mesh (box, convex, proxy)."""
    from scipy.spatial import ConvexHull
    g, made = glbw.Glb("ai-creative-stack kit/worldkit colliders"), []
    mt = g.material("collider", "#ff00ff", 1.0, name="collider")
    for p in w.m["placements"]:
        a = w.assets[p["asset"]]
        k = a.get("collider", {"kind": "mesh"})["kind"]
        if k in ("mesh", "none") or p.get("collides") is False:
            continue
        src = parts_of.get(a["collider"]["asset"] if k == "proxy" else a["id"])
        if src is None and k == "box" and "bounds_m" in a:
            b = a["bounds_m"]
            src = [dict(zip(("V", "F"), gen.box(b["min"], b["max"])))]
        if src is None:
            continue
        V = np.concatenate([q["V"] for q in src])
        if k == "box":
            V, F = gen.box(V.min(0), V.max(0))
        elif k == "convex":
            h = ConvexHull(V)
            F = h.simplices.copy()
            c = V[h.vertices].mean(0)
            n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
            flip = (n * (V[F[:, 0]] - c)).sum(1) < 0
            F[flip] = F[flip][:, ::-1]
        else:
            F = np.concatenate([q["F"] + o for q, o in zip(src, np.cumsum([0] + [len(q["V"]) for q in src[:-1]]))])
        M = world_M[p["id"]]
        V = V @ M[:3, :3].T + M[:3, 3]
        g.node(f"collider:{p['id']}", None, g.mesh(f"collider:{p['id']}", [{"V": V, "F": F, "material": mt}], smooth=1.0), extras={"kind": "collider", "id": p["id"], "collider": k})
        made.append(p["id"])
    if not made:
        if (out / "colliders.glb").exists():
            (out / "colliders.glb").unlink()
        return None
    g.save(out / "colliders.glb")
    return {"file": "colliders.glb", "sha256": sha256(out / "colliders.glb"), "placements": made}


# ----------------------------------------------------------------------------- viewer

def _viewer(w, out, inline):
    import base64
    m = w.m
    t = (HERE / "viewer.html").read_text(encoding="utf-8")
    cfg = {"title": m.get("title", m["world_id"]), "cameras": m.get("cameras", []), "lights": [{**x, "color": color(m, x["color"]), **({"ground_color": color(m, x["ground_color"])} if "ground_color" in x else {})} for x in m.get("lights", [])],
           "credit": m["rights"].get("attribution", []), "exaggeration": (w.terrain or {}).get("vertical_exaggeration", 1), "background": m.get("palette", {}).get("sky", "#dfe7ea")}
    data = base64.b64encode((out / "world.glb").read_bytes()).decode() if inline else ""
    t = t.replace("__CONFIG__", json.dumps(cfg).replace("</", "<\\/")).replace("__GLB__", data)
    (out / "viewer.html").write_text(t, encoding="utf-8", newline="\n")

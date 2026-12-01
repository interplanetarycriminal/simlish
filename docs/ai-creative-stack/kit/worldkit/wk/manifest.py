"""Load, upgrade, validate and normalize a world manifest."""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from . import gen, jschema, poly, shell

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = ROOT / "registry/contracts/world-manifest.schema.json"
sys.path.insert(0, str(ROOT / "kit/terrainkit"))
from tk import grids as tkgrids  # noqa: E402
from tk import terrain as tkterrain  # noqa: E402

RESERVED = {"world", "outside", "walls"}
WALL_EDGE = {"south": 0, "east": 1, "north": 2, "west": 3}
NO_LICENSE = {"", "unknown", "tbd", "todo", "none", "n/a", "na", "?", "unlicensed", "unspecified"}
UNIT_M = {"m": 1.0, "cm": 0.01, "mm": 0.001, "in": 0.0254}


class BadInput(Exception):
    """Exit code 3: the file cannot be read as a manifest at all."""


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    path = Path(path)
    if not path.is_file():
        raise BadInput(f"no such manifest: {path.name}")

    def no(x):
        raise BadInput(f"{path.name} holds {x}, which is not JSON")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=no)
    except json.JSONDecodeError as e:
        raise BadInput(f"{path.name} is not valid JSON: {e}") from None


def is_package(m):
    """The starter package's manifest: no schema_version, terrain_tiles at the top."""
    return isinstance(m, dict) and "schema_version" not in m and "terrain_tiles" in m


# ----------------------------------------------------------------------------- upgrade

def upgrade(m, world_id="upgraded-world"):
    """Package manifest to schema 1.0. Nothing is invented: what the package does not say is listed in the notes."""
    if not is_package(m):
        raise BadInput("not a package manifest (it needs terrain_tiles and no schema_version)")
    _package_keys(m)
    notes = ["wall thickness is not in the package format: worldkit's default of 0.12 m applies",
             "offsets on north and south walls were read from the west end, on east and west walls from the south end",
             "room positions were read from the room's southwest inside corner",
             "licenses are not in the package format: every source says 'unknown' and validate will fail until they are filled in"]
    rooms, assets, places = [], [], []
    x = 0.0
    for r in m.get("rooms", []):
        rooms.append({"id": r["id"], "origin": [x, 0.0], "width": r["width"], "depth": r["depth"], "height": r["height"],
                      "openings": [{"id": o["id"], "kind": "door" if str(o["id"]).startswith("door") else "opening", "wall": o["wall"], "offset": o["offset"], "width": o["width"], "height": o["height"], "swing": "none"} for o in r["openings"]]})
        x += r["width"] + 1.0
    if len(rooms) > 1:
        notes.append("the package gives rooms no position: they were set side by side, 1 m apart")
    for a in m.get("assets", []):
        assets.append({"id": f"asset.{a['id']}", "representation": a["representation"], "source": {"kind": "other", "name": a["source"], "license": "unknown"}, "collider": {"kind": "none"}})
        places.append({"id": a["id"], "asset": f"asset.{a['id']}", "parent": a["room"], "position": list(a["position"]), "support": "floor"})
    if assets:
        notes.append("package assets name no file, so they can be validated but not built")
    out = {"schema_version": "1.0", "world_id": world_id, "units": m["units"], "axes": m["axes"],
           "target": {"runtime": "other", "axes": "Y-up", "transform": "(x,y,z)->(east,up,-north)"}, "origin": {"kind": "fictional", "note": "assumed by upgrade; the package has no origin"}, "seed": 0,
           "rooms": rooms, "connections": [], "assets": assets, "placements": places, "rights": {"license": "unknown", "redistribution": False}, "extras": {"upgrade_notes": notes}}
    if m.get("terrain_tiles"):
        out["terrain"] = {"id": "terrain", "representation": "heightfield", "tiles": [{"id": t["id"], "edges": {"east": t["east"], "west": t["west"]}} for t in m["terrain_tiles"]],
                          "seams": [{"a": s["a"], "b": s["b"], "a_edge": "east", "b_edge": "west", "tolerance_m": s["tolerance_m"]} for s in m.get("seams", [])],
                          "vertical_exaggeration": 1.0, "nodata": {"policy": "fail"}, "source": {"kind": "other", "name": "package edge samples", "license": "unknown"}}
        notes.append("package tiles hold edge samples only: their seams are checked, the ground between them is not in the file and is never made up")
    return out


PACKAGE_KEYS = {"$": ("units", "axes", "rooms", "assets", "terrain_tiles", "seams"), "rooms": ("id", "width", "depth", "height", "openings"), "openings": ("id", "wall", "offset", "width", "height"),
                "assets": ("id", "room", "position", "source", "representation"), "terrain_tiles": ("id", "east", "west"), "seams": ("a", "b", "tolerance_m")}


def _package_keys(m):
    """The package format has no optional keys, so a missing or unknown one is a mistake."""
    def chk(x, kind, path):
        if not isinstance(x, dict):
            raise BadInput(f"{path} is not an object")
        miss, extra = [k for k in PACKAGE_KEYS[kind] if k not in x], [k for k in x if k not in PACKAGE_KEYS[kind]]
        if miss or extra:
            raise BadInput(f"{path}: " + "; ".join([f"missing {miss}"] * bool(miss) + [f"unknown {extra}"] * bool(extra)))
    chk(m, "$", "$")
    for kind in ("rooms", "assets", "terrain_tiles", "seams"):
        for i, x in enumerate(m[kind]):
            chk(x, kind, f"$.{kind}[{i}]")
            for j, o in enumerate(x["openings"] if kind == "rooms" else []):
                chk(o, "openings", f"$.rooms[{i}].openings[{j}]")


# ----------------------------------------------------------------------------- findings

class Report:
    def __init__(self):
        self.items = []

    def add(self, level, code, path, message):
        self.items.append({"level": level, "code": code, "path": path, "message": message})

    def fail(self, code, path, message):
        self.add("FAIL", code, path, message)

    def unknown(self, code, path, message):
        self.add("UNKNOWN", code, path, message)

    def warn(self, code, path, message):
        self.add("WARN", code, path, message)

    @property
    def status(self):
        lv = {i["level"] for i in self.items}
        return "FAIL" if "FAIL" in lv else "UNKNOWN" if "UNKNOWN" in lv else "PASS"

    def codes(self, level="FAIL"):
        return {i["code"] for i in self.items if i["level"] == level}


class World:
    """A normalized world. Every position is in world ENU meters."""


def color(m, c):
    c = m.get("palette", {}).get(c, c)
    return c if isinstance(c, str) and c.startswith("#") else None


def validate(m, base):
    """Schema, then meaning. Returns (Report, World or None)."""
    rep, base = Report(), Path(base)
    if is_package(m):
        rep.fail("PACKAGE", "$", "this is a package manifest; run `worldkit upgrade` first")
        return rep, None
    if not isinstance(m, dict):
        raise BadInput("the manifest is not a JSON object")
    for p, msg in jschema.errors(m, json.loads(SCHEMA.read_text(encoding="utf-8"))):
        rep.fail("SCHEMA", p, msg)
    if rep.items:
        return rep, None
    w = World()
    w.m, w.base = m, base
    _ids(m, rep)
    _palette(m, rep)
    w.levels = {lv["id"]: lv for lv in m.get("levels", [])}
    w.rooms = _rooms(m, w, rep)
    w.by_room = {r["id"]: r for r in w.rooms}
    w.openings = {o["id"]: (r, o) for r in w.rooms for o in r["openings"]}
    w.agent = m.get("agent") or {"radius_m": 0.25, "height_m": 1.75, "max_step_m": 0.2, "max_slope_deg": 40}
    _connections(m, w, rep)
    _terrain(m, w, rep)
    _assets(m, w, rep)
    _placements(m, w, rep)
    _paths(m, w, rep)
    _views(m, rep)
    _rights(m, w, rep)
    if w.terrain and not w.rooms and not m["placements"]:
        rep.warn("EMPTY", "$", "terrain only: nothing stands on it")
    return rep, w


def _ids(m, rep):
    """Ids that can be named in the same field share a namespace: rooms, openings, connections, placements, paths, voids and
    everything in the terrain. Levels, assets, cameras and lights each have their own."""
    spaces = {}

    def see(space, i, path):
        seen = spaces.setdefault(space, {})
        if space == "world" and i in RESERVED:
            rep.fail("ID_RESERVED", path, f"{i!r} is reserved")
        if i in seen:
            rep.fail("ID_DUPLICATE", path, f"{i!r} is already used at {seen[i]}")
        seen.setdefault(i, path)
    for key in ("levels", "rooms", "voids", "connections", "assets", "placements", "paths", "cameras", "lights"):
        for k, x in enumerate(m.get(key) or []):
            space = key if key in ("levels", "assets", "cameras", "lights") else "world"
            see(space, x["id"], f"$.{key}[{k}]")
            for q, o in enumerate(x.get("openings", []) if key == "rooms" else []):
                see(space, o["id"], f"$.rooms[{k}].openings[{q}]")
    t = m.get("terrain")
    if t:
        see("world", t["id"], "$.terrain")
        for k, x in enumerate(t["tiles"]):
            see("world", x["id"], f"$.terrain.tiles[{k}]")
        for k, x in enumerate(t.get("pads", [])):
            see("world", x["id"], f"$.terrain.pads[{k}]")


def _palette(m, rep):
    pal = m.get("palette", {})

    def chk(c, path):
        if c is not None and not c.startswith("#") and c not in pal:
            rep.fail("COLOR", path, f"{c!r} is not a palette key")
    for k, x in m.get("materials", {}).items():
        chk(x["color"], f"$.materials.{k}.color")
        chk(x.get("emissive"), f"$.materials.{k}.emissive")
        for ch, c in x.get("channels", {}).items():
            if ch in ("normal", "roughness", "metallic", "occlusion", "height") and c["color_space"] != "linear":
                rep.fail("COLOR_SPACE", f"$.materials.{k}.channels.{ch}", f"{ch} data must be linear, not {c['color_space']}")
            if ch in ("base_color", "emissive") and c["color_space"] != "srgb":
                rep.fail("COLOR_SPACE", f"$.materials.{k}.channels.{ch}", f"{ch} is color and must be srgb")
    for i, x in enumerate(m.get("lights", [])):
        chk(x["color"], f"$.lights[{i}].color")
        chk(x.get("ground_color"), f"$.lights[{i}].ground_color")
    mats = set(m.get("materials", {}))

    def mat(i, path):
        if i is not None and i not in mats:
            rep.fail("MATERIAL", path, f"no material {i!r}")
    for i, r in enumerate(m["rooms"]):
        for k, v in r.get("materials", {}).items():
            mat(v, f"$.rooms[{i}].materials.{k}")
    for k, v in ((m.get("terrain") or {}).get("materials") or {}).items():
        mat(v, f"$.terrain.materials.{k}")
    for i, a in enumerate(m["assets"]):
        for v in a.get("materials", []):
            mat(v, f"$.assets[{i}].materials")


# ----------------------------------------------------------------------------- rooms

def _rooms(m, w, rep):
    rooms = []
    for i, r in enumerate(m["rooms"]):
        path = f"$.rooms[{i}]"
        lv = r.get("level")
        if lv is not None and lv not in w.levels:
            rep.fail("LEVEL", f"{path}.level", f"no level {lv!r}")
            continue
        rect = "polygon" not in r
        p = np.array([[0, 0], [r["width"], 0], [r["width"], r["depth"]], [0, r["depth"]]] if rect else r["polygon"], float)
        prob = poly.polygon_problem(p)
        if prob:
            rep.fail("POLYGON", f"{path}.polygon", prob)
            continue
        n = len(p)
        t = r.get("wall_thickness", 0.12)
        if isinstance(t, list) and len(t) != n:
            rep.fail("THICKNESS", f"{path}.wall_thickness", f"{len(t)} thicknesses for {n} edges")
            continue
        t = np.broadcast_to(np.asarray(t, float), (n,)).copy()
        d = np.roll(p, -1, 0) - p
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        bad = None
        for k in range(n):
            cr = d[k - 1][0] * d[k][1] - d[k - 1][1] * d[k][0]
            if abs(cr) < 1e-9 and abs(t[k - 1] - t[k]) > 1e-9:
                bad = f"edges {(k - 1) % n} and {k} are in line but have different thicknesses"
            if d[k - 1] @ d[k] < -math.cos(math.radians(20)):
                bad = f"the corner at point {k} is sharper than 20 degrees"
        o = np.array(r.get("origin", [0, 0]), float)
        outer = poly.offset_out(p, t)
        if bad is None and poly.polygon_problem(outer):
            bad = "the walls are too thick for this outline"
        if bad:
            rep.fail("WALLS", path, bad)
            continue
        z0 = float(r.get("floor_z", w.levels[lv]["elevation"] if lv else 0.0))
        ft = float(r.get("floor_thickness", 0.1))
        room = {"id": r["id"], "src": r, "origin": o, "inner": p + o, "outer": outer + o, "t": t, "z0": z0, "z1": z0 + float(r["height"]), "depth": max(ft, float(r.get("foundation_depth", 0.0))),
                "ceiling": bool(r.get("ceiling", False)), "ceiling_thickness": float(r.get("ceiling_thickness", 0.1)), "openings": [], "path": path, "rect": rect}
        for q, op in enumerate(r["openings"]):
            e = _opening(room, op, q, rep)
            if e:
                room["openings"].append(e)
        rooms.append(room)
    for i, a in enumerate(rooms):
        for b in rooms[:i]:
            if shell.overlap_z(a, b) and _overlap(a["inner"], b["inner"]):
                rep.fail("ROOM_OVERLAP", a["path"], f"{a['id']} and {b['id']} overlap")
    for r in rooms:
        kept = []
        for op in r["openings"]:
            try:
                op["depth"], op["beyond"] = shell.opening_depth(r, op, rooms)
                kept.append(op)
            except ValueError as e:
                rep.fail("OPENING_DEPTH", op["path"], f"{op['id']}: {e}")
        r["openings"] = kept
    _shared_walls(rooms, rep)
    return rooms


def _shared_walls(rooms, rep):
    """Two rooms closer than a declared thickness share a thinner wall than either says. Two farther apart leave a slot of air."""
    for i, a in enumerate(rooms):
        for b in rooms[:i]:
            if not shell.overlap_z(a, b):
                continue
            for ka in range(len(a["inner"])):
                p, d, n = shell.edge_frame(a, ka)
                L = np.linalg.norm(a["inner"][(ka + 1) % len(a["inner"])] - p)
                for kb in range(len(b["inner"])):
                    q, e, _ = shell.edge_frame(b, kb)
                    if d @ e > -1 + 1e-9:
                        continue
                    M = np.linalg.norm(b["inner"][(kb + 1) % len(b["inner"])] - q)
                    gap = float((q - p) @ n)
                    s = sorted(((q - p) @ d, (q + e * M - p) @ d))
                    if min(s[1], L) - max(s[0], 0) < 0.05 or gap <= 1e-6:
                        continue
                    if gap < min(a["t"][ka], b["t"][kb]) - 1e-6:
                        rep.warn("SHARED_WALL", a["path"], f"{a['id']} edge {ka} and {b['id']} edge {kb} are {gap:.3f} m apart, so their shared wall is thinner than the {min(a['t'][ka], b['t'][kb]):.3f} m declared")
                    elif a["t"][ka] + b["t"][kb] + 1e-6 < gap < a["t"][ka] + b["t"][kb] + 0.3:
                        rep.warn("WALL_SLOT", a["path"], f"{a['id']} edge {ka} and {b['id']} edge {kb} leave a {gap - a['t'][ka] - b['t'][kb]:.3f} m slot of air between their walls")


def _overlap(a, b):
    for i in range(len(a)):
        for j in range(len(b)):
            p, q, r, s = a[i], a[(i + 1) % len(a)], b[j], b[(j + 1) % len(b)]
            o = lambda u, v, x: (v[0] - u[0]) * (x[1] - u[1]) - (v[1] - u[1]) * (x[0] - u[0])
            if o(p, q, r) * o(p, q, s) < -1e-12 and o(r, s, p) * o(r, s, q) < -1e-12:
                return True
    def core(p):
        c = [np.mean(p[list(t)], axis=0) for t in poly.triangulate_simple(p)]
        return np.array(c)
    return bool(poly.inside(core(a), b).any() or poly.inside(core(b), a).any())


def _opening(room, op, q, rep):
    path = f"{room['path']}.openings[{q}]"
    n = len(room["inner"])
    if "wall" in op:
        if not room["rect"]:
            rep.fail("OPENING_EDGE", path, f"{op['id']}: wall names work for width and depth rooms only; use edge")
            return None
        edge = WALL_EDGE[op["wall"]]
    else:
        edge = op["edge"]
        if edge >= n:
            rep.fail("OPENING_EDGE", path, f"{op['id']}: edge {edge} does not exist; the room has {n}")
            return None
    a, b = room["inner"][edge], room["inner"][(edge + 1) % n]
    L = float(np.linalg.norm(b - a))
    off = float(op["offset"])
    if "wall" in op and op["wall"] in ("north", "west"):
        off = L - off - op["width"]
    if off < -1e-9 or off + op["width"] > L + 1e-9:
        rep.fail("OPENING_OUTSIDE", path, f"{op['id']}: {off:.3f} to {off + op['width']:.3f} m does not fit a {L:.3f} m wall")
        return None
    if off < 1e-6 or off + op["width"] > L - 1e-6:
        rep.fail("OPENING_CORNER", path, f"{op['id']}: an opening must leave some wall at both ends")
        return None
    if op["kind"] == "window" and "sill" not in op:
        rep.fail("SILL", path, f"{op['id']}: a window must state its sill height")
        return None
    sill = float(op.get("sill", 0.0))
    h = room["z1"] - room["z0"]
    if sill + op["height"] > h + 1e-9:
        rep.fail("OPENING_OUTSIDE", path, f"{op['id']}: top at {sill + op['height']:.3f} m is above the {h:.3f} m wall")
        return None
    for o in room["openings"]:
        if o["edge"] == edge and off < o["offset"] + o["width"] + 1e-6 and o["offset"] < off + op["width"] + 1e-6 and sill < o["sill"] + o["height"] + 1e-6 and o["sill"] < sill + op["height"] + 1e-6:
            rep.fail("OPENING_OVERLAP", path, f"{op['id']} overlaps {o['id']}")
            return None
    swing = op.get("swing", "none")
    if op["kind"] != "door" and swing != "none":
        rep.fail("SWING", path, f"{op['id']}: only doors swing")
    if op["kind"] == "door" and swing in ("in", "out") and "hinge" not in op:
        rep.fail("HINGE", path, f"{op['id']}: a door that swings needs hinge start or end")
        return None
    sd = float(op.get("swing_deg", 90.0))
    od = float(op.get("open_deg", sd if swing in ("in", "out") else 0.0))
    if od > sd + 1e-9:
        rep.fail("SWING", path, f"{op['id']}: built open at {od} degrees but swings only {sd}")
    return {"id": op["id"], "kind": op["kind"], "edge": edge, "offset": off, "width": float(op["width"]), "height": float(op["height"]), "sill": sill, "swing": swing, "hinge": op.get("hinge"), "swing_deg": sd, "open_deg": od,
            "min_clear_width": op.get("min_clear_width"), "min_clear_height": op.get("min_clear_height"), "path": path}


def _connections(m, w, rep):
    w.connections = []
    used = set()
    placed = {p["id"]: p for p in m["placements"]}
    roles = {a["id"]: a.get("role", "prop") for a in m["assets"]}
    for i, c in enumerate(m.get("connections", [])):
        path = f"$.connections[{i}]"
        ok = True
        for k in ("from", "to"):
            if not (c[k] in w.by_room or k == "to" and c[k] == "outside"):
                rep.fail("CONNECTION_ROOM", path, f"{c['id']}: no room {c[k]!r}")
                ok = False
        if ok and c["from"] == c["to"]:
            rep.fail("CONNECTION_ROOM", path, f"{c['id']} connects a room to itself")
            ok = False
        if c["via"] in w.openings:
            room, op = w.openings[c["via"]]
            used.add(op["id"])
            if op["kind"] == "window":
                rep.fail("CONNECTION_WINDOW", path, f"{c['id']}: {op['id']} is a window")
                ok = False
            elif ok:
                ends = {room["id"], op["beyond"]}
                if ends != {c["from"], c["to"]}:
                    rep.fail("CONNECTION_MISMATCH", path, f"{c['id']}: {op['id']} joins {sorted(ends)}, not {sorted({c['from'], c['to']})}")
                    ok = False
        elif c["via"] in placed and roles.get(placed[c["via"]]["asset"]) == "stairs":
            pass
        else:
            rep.fail("CONNECTION_VIA", path, f"{c['id']}: {c['via']!r} is neither an opening nor a placement of a stairs asset")
            ok = False
        if ok:
            w.connections.append(c)
    for oid, (r, o) in w.openings.items():
        if o["kind"] == "door" and oid not in used:
            rep.warn("DOOR_UNUSED", o["path"], f"door {oid} is in no connection, so nothing checks that it can be walked")


# ----------------------------------------------------------------------------- terrain

def _terrain(m, w, rep):
    w.terrain, w.tiles, w.terrain_record = None, {}, {}
    t = m.get("terrain")
    if not t:
        return
    w.terrain = t
    ex = t["vertical_exaggeration"]
    zref = t.get("z_reference", m["origin"].get("height", 0.0))
    geographic = m["origin"]["kind"] == "geographic"
    pol = t["nodata"]
    if pol["policy"] == "fill" and (not pol.get("fill_method") or not pol.get("record")):
        rep.fail("NODATA_FILL", "$.terrain.nodata", "fill needs a fill_method and a record of why")
    raw = {}
    for i, tile in enumerate(t["tiles"]):
        path = f"$.terrain.tiles[{i}]"
        if "edges" in tile and "heights" not in tile and "samples" not in tile:
            if not all(np.isfinite(v).all() for v in map(np.array, tile["edges"].values())):
                rep.fail("TERRAIN_VALUES", path, f"{tile['id']}: edge samples must be finite")
            rep.unknown("TERRAIN_EDGES_ONLY", path, f"{tile['id']} holds edge samples only; its ground is not in the file")
            raw[tile["id"]] = {"edges": tile["edges"]}
            continue
        if ("heights" in tile) == ("samples" in tile):
            rep.fail("TERRAIN_SOURCE", path, f"{tile['id']} needs heights or samples, one of them")
            continue
        miss = [k for k in ("origin", "spacing", "size") if k not in tile]
        if miss:
            rep.fail("TERRAIN_SOURCE", path, f"{tile['id']} is missing {miss}")
            continue
        fmt = tile.get("samples", {}).get("format")
        if fmt not in ("asc", "tif") and "row_order" not in tile:
            rep.fail("TERRAIN_ROW_ORDER", path, f"{tile['id']}: state row_order south_first or north_first")
            continue
        try:
            z = _tile_heights(w, tile, pol, rep, path)
        except tkgrids.GridError as e:
            rep.fail("TERRAIN_FILE", path, f"{tile['id']}: {e}")
            continue
        if z is None:
            continue
        if z.shape != (tile["size"][1], tile["size"][0]):
            rep.fail("TERRAIN_SIZE", path, f"{tile['id']}: {z.shape[1]} x {z.shape[0]} posts, the manifest says {tile['size'][0]} x {tile['size'][1]}")
            continue
        if geographic and max(tile["spacing"]) < 0.01:
            rep.fail("TERRAIN_DEGREES", path, f"{tile['id']}: spacing {tile['spacing']} looks like degrees; manifest terrain is in local meters")
            continue
        if pol.get("value") is not None:
            z = np.where(z == pol["value"], np.nan, z)
        try:
            z, rec = tkterrain.apply_nodata(z, pol["policy"], pol.get("fill_method"), pol.get("fill_value"), tile["spacing"])
        except tkgrids.GridError as e:
            rep.fail("NODATA", path, f"{tile['id']}: {e}")
            continue
        w.terrain_record[tile["id"]] = rec
        raw[tile["id"]] = {"z": z, "origin": tile["origin"], "spacing": tile["spacing"]}
    for i, s in enumerate(t.get("seams", [])):
        _seam(s, f"$.terrain.seams[{i}]", raw, {x["id"] for x in t["tiles"]}, rep)
    _undeclared_seams(t, raw, rep)
    pads = t.get("pads", [])
    for i, p in enumerate(pads):
        prob = poly.polygon_problem(np.array(p["polygon"], float))
        if prob and "clockwise" not in prob:
            rep.fail("PAD", f"$.terrain.pads[{i}]", prob)
    for tid, x in raw.items():
        if "z" not in x:
            continue
        hf = tkterrain.Heightfield((x["z"] - zref) * ex, x["origin"], x["spacing"], {"vertical_exaggeration": ex})
        for p in pads:
            hf.z = grade(hf, p)
        w.tiles[tid] = hf
    if ex != 1:
        rep.warn("EXAGGERATION", "$.terrain.vertical_exaggeration", f"heights are stretched {ex} times; say so wherever this world is shown")


def grade(hf, pad):
    """Posts inside the pad go to its z; outside they blend back over blend_m (smoothstep)."""
    X, Y = np.meshgrid(hf.xs(), hf.ys())
    P = np.stack([X.ravel(), Y.ravel()], 1)
    pg = np.array(pad["polygon"], float)
    ins = poly.inside(P, pg) | (poly.edge_distance(P, pg) < 1e-9)
    d = np.where(ins, 0.0, poly.edge_distance(P, pg))
    b = float(pad.get("blend_m", 0.0))
    k = np.where(ins, 1.0, 0.0) if b <= 0 else 1 - np.clip(d / b, 0, 1)
    k = (k * k * (3 - 2 * k)).reshape(hf.shape)
    return hf.z + (pad["z"] - hf.z) * k


def _tile_heights(w, tile, pol, rep, path):
    if "heights" in tile:
        rows = tile["heights"]
        if len({len(r) for r in rows}) != 1:
            rep.fail("TERRAIN_SIZE", path, f"{tile['id']}: rows have different lengths")
            return None
        z = np.array([[np.nan if v is None else v for v in r] for r in rows], float)
        return z if tile["row_order"] == "south_first" else z[::-1]
    s = tile["samples"]
    f = w.base / s["file"]
    if not f.is_file():
        rep.fail("FILE_MISSING", path, f"{tile['id']}: no file {s['file']}")
        return None
    if sha256(f) != s["sha256"]:
        rep.fail("FILE_HASH", path, f"{tile['id']}: {s['file']} does not match its sha256")
        return None
    g = tkgrids.read(f, s["format"], spacing=tile["spacing"], origin=tile["origin"], row_order=tile.get("row_order"))
    if s["format"] in ("asc", "tif"):
        if g.crs["kind"] == "geographic" or (g.looks_like_degrees() and max(tile["spacing"]) > 1):
            rep.fail("TERRAIN_DEGREES", path, f"{tile['id']}: {s['file']} is in degrees; convert it to local meters with terrainkit first")
            return None
        if abs(g.dx - tile["spacing"][0]) > 1e-6 or abs(g.dy - tile["spacing"][1]) > 1e-6:
            rep.fail("TERRAIN_SPACING", path, f"{tile['id']}: the file's spacing is {g.dx} x {g.dy}, the manifest says {tile['spacing']}")
            return None
        if g.vertical["to_m"] not in (None, 1.0):
            rep.fail("TERRAIN_UNITS", path, f"{tile['id']}: the file's heights are in {g.vertical['unit']}, manifest heights are meters")
            return None
    return g.data[::-1]


def _edge(x, edge):
    """(posts (n, 2) or None, heights) of one tile edge, south to north or west to east."""
    if "edges" in x:
        return (None, np.array(x["edges"][edge], float)) if edge in x["edges"] else None
    z, (ox, oy), (dx, dy) = x["z"], x["origin"], x["spacing"]
    ny, nx = z.shape
    X, Y = ox + np.arange(nx) * dx, oy + np.arange(ny) * dy
    return {"west": (np.stack([np.full(ny, X[0]), Y], 1), z[:, 0]), "east": (np.stack([np.full(ny, X[-1]), Y], 1), z[:, -1]),
            "south": (np.stack([X, np.full(nx, Y[0])], 1), z[0]), "north": (np.stack([X, np.full(nx, Y[-1])], 1), z[-1])}[edge]


def _seam(s, path, raw, known, rep):
    if s["a"] not in known or s["b"] not in known or s["a"] == s["b"]:
        rep.fail("SEAM_TILE", path, f"seam {s['a']} to {s['b']} does not join two tiles")
        return
    if s["a"] not in raw or s["b"] not in raw:
        return
    a, b = _edge(raw[s["a"]], s.get("a_edge", "east")), _edge(raw[s["b"]], s.get("b_edge", "west"))
    if a is None or b is None:
        rep.fail("SEAM_TILE", path, f"seam {s['a']} to {s['b']}: an edge has no samples")
        return
    if len(a[1]) != len(b[1]):
        rep.fail("SEAM_SAMPLES", path, f"seam {s['a']} to {s['b']}: {len(a[1])} samples against {len(b[1])}")
        return
    if a[0] is not None and b[0] is not None:
        gap = float(np.linalg.norm(a[0] - b[0], axis=1).max())
        if gap > max(s["tolerance_m"], 1e-6):
            rep.fail("SEAM_POSITION", path, f"seam {s['a']} to {s['b']}: the edge posts are up to {gap:.3f} m apart in plan")
            return
    na, nb = np.isfinite(a[1]), np.isfinite(b[1])
    if (na != nb).any():
        rep.fail("SEAM_HOLE", path, f"seam {s['a']} to {s['b']}: a hole on one side only")
        return
    d = np.abs(a[1] - b[1])[na]
    if len(d) and d.max() > s["tolerance_m"]:
        rep.fail("SEAM_HEIGHT", path, f"seam {s['a']} to {s['b']}: heights differ by up to {d.max():.4f} m, tolerance {s['tolerance_m']} m")


def _undeclared_seams(t, raw, rep):
    declared = {frozenset((s["a"], s["b"])) for s in t.get("seams", [])}
    ids = [i for i, x in raw.items() if "z" in x]
    for i, a in enumerate(ids):
        for b in ids[:i]:
            if frozenset((a, b)) in declared:
                continue
            for ea, eb in (("east", "west"), ("west", "east"), ("north", "south"), ("south", "north")):
                p, q = _edge(raw[a], ea), _edge(raw[b], eb)
                if p[0].shape == q[0].shape and np.abs(p[0] - q[0]).max() < 1e-6:
                    rep.fail("SEAM_UNDECLARED", "$.terrain.seams", f"{a} and {b} share an edge but no seam is declared, so nothing states its tolerance")


# ----------------------------------------------------------------------------- assets, placements, paths

def ply_header(path):
    """Elements and properties of a PLY, or None."""
    with open(path, "rb") as fh:
        if fh.readline().strip() != b"ply":
            return None
        el, cur = {}, None
        for line in fh:
            t = line.split()
            if not t:
                continue
            if t[0] == b"element":
                cur = t[1].decode()
                el[cur] = {"count": int(t[2]), "props": []}
            elif t[0] == b"property" and cur:
                el[cur]["props"].append(t[-1].decode())
            elif t[0] == b"end_header":
                return el
    return None


SPLAT_PROPS = {"f_dc_0", "opacity", "scale_0", "rot_0"}


def _assets(m, w, rep):
    w.assets = {}
    for i, a in enumerate(m["assets"]):
        path, rp, ok = f"$.assets[{i}]", a["representation"], True
        w.assets[a["id"]] = a
        col = a.get("collider", {"kind": "none"})
        role = a.get("role", "prop")
        f = None
        if rp != "procedural" and rp != "voxel" and "file" in a:
            f = w.base / a["file"]
            if not f.is_file():
                rep.fail("FILE_MISSING", path, f"{a['id']}: no file {a['file']}")
                f = None
            elif "sha256" not in a:
                rep.fail("FILE_HASH", path, f"{a['id']}: a file needs its sha256")
            elif sha256(f) != a["sha256"]:
                rep.fail("FILE_HASH", path, f"{a['id']}: {a['file']} does not match its sha256")
        ply = ply_header(f) if f and f.suffix.lower() == ".ply" else None
        is_splat = bool(ply and SPLAT_PROPS <= set(ply.get("vertex", {}).get("props", [])))
        no_faces = bool(ply is not None and ply.get("face", {}).get("count", 0) == 0)
        # representation rules: what a thing is decides what it may be used for
        if rp == "mesh" and is_splat:
            rep.fail("REP_SPLAT_AS_MESH", path, f"{a['id']}: {a['file']} holds Gaussian splat attributes and no faces; it is a splat, not a mesh")
        elif rp in ("mesh", "solid") and no_faces:
            rep.fail("REP_POINTS_AS_MESH", path, f"{a['id']}: {a['file']} has no faces; a point cloud is not a mesh")
        if rp == "splat":
            if ply is not None and not is_splat:
                rep.fail("REP_NOT_A_SPLAT", path, f"{a['id']}: {a['file']} lacks splat attributes")
            if col["kind"] in ("mesh", "convex") or role == "collision":
                rep.fail("REP_SPLAT_COLLISION", path, f"{a['id']}: a splat is not a collision mesh; give a proxy asset")
            if col["kind"] == "box" and "bounds_m" not in a:
                rep.fail("REP_SPLAT_COLLISION", path, f"{a['id']}: a box collider on a splat needs declared bounds_m")
            if role == "building":
                rep.fail("REP_SPLAT_AS_BUILDING", path, f"{a['id']}: a splat is a picture of a building, not a semantic building")
            if f is None and "file" not in a:
                rep.unknown("ASSET_NO_FILE", path, f"{a['id']}: no file")
        elif role == "building":
            rep.fail("REP_MESH_AS_BUILDING", path, f"{a['id']}: a {rp} has no rooms, walls or openings; declare rooms, or call it a prop or backdrop")
        if rp == "voxel":
            v = a.get("voxel")
            if not v or not v.get("spacing_m"):
                rep.fail("REP_VOXEL_SPACING", path, f"{a['id']}: a voxel model without grid spacing has no size")
            elif "cells" not in v or "palette" not in v:
                rep.unknown("ASSET_NO_FILE", path, f"{a['id']}: no cells and palette, so it cannot be built")
            else:
                for c in v["palette"]:
                    if color(m, c) is None:
                        rep.fail("COLOR", path, f"{a['id']}: {c!r} is not a palette key")
                idx = [c[3] for c in v["cells"]]
                if min(idx) < 0 or max(idx) >= len(v["palette"]):
                    rep.fail("VOXEL_PALETTE", path, f"{a['id']}: a cell points outside the palette")
                if len({tuple(c[:3]) for c in v["cells"]}) != len(v["cells"]):
                    rep.fail("VOXEL_CELLS", path, f"{a['id']}: a cell is listed twice")
        if rp == "solid":
            if "units" not in a:
                rep.fail("REP_SOLID_UNITS", path, f"{a['id']}: a solid must state its units; STL stores none")
            if f is None and "file" not in a:
                rep.unknown("ASSET_NO_FILE", path, f"{a['id']}: no file, so it cannot be built")
        if rp == "mesh":
            if f is None and "file" not in a:
                rep.unknown("ASSET_NO_FILE", path, f"{a['id']}: no file, so it cannot be built")
            elif f and f.suffix.lower() not in (".glb", ".gltf") and "units" not in a:
                rep.fail("MESH_UNITS", path, f"{a['id']}: {f.suffix} stores no units; state units and up")
        if rp == "procedural":
            p = a.get("procedural")
            if not p:
                rep.fail("PROCEDURAL", path, f"{a['id']}: a procedural asset needs a generator")
            else:
                try:
                    gen.make(p["generator"], p.get("params", {}), p.get("seed", m["seed"]), check_only=True)
                except gen.UnknownGenerator as e:
                    rep.unknown("PROCEDURAL_EXTERNAL", path, f"{a['id']}: {e}, so worldkit cannot build it")
                except gen.GenError as e:
                    rep.fail("PROCEDURAL", path, f"{a['id']}: {e}")
                for k, v in p.get("params", {}).items():
                    if k in gen.MATERIAL_PARAMS and v not in m.get("materials", {}):
                        rep.fail("MATERIAL", path, f"{a['id']}: no material {v!r}")
        if col["kind"] == "proxy":
            q = next((x for x in m["assets"] if x["id"] == col.get("asset")), None)
            if q is None or q["representation"] == "splat" or q["id"] == a["id"]:
                rep.fail("COLLIDER_PROXY", path, f"{a['id']}: a proxy collider must name another mesh, voxel, solid or procedural asset")


def _placements(m, w, rep):
    w.placements = {p["id"]: p for p in m["placements"]}
    ids = set(w.placements) | set(w.by_room) | {"walls"} | ({w.terrain["id"]} if w.terrain else set())
    for i, p in enumerate(m["placements"]):
        path = f"$.placements[{i}]"
        if p["asset"] not in w.assets:
            rep.fail("PLACEMENT_ASSET", path, f"{p['id']}: no asset {p['asset']!r}")
        par = p["parent"]
        if par != "world" and par not in w.by_room and par not in w.placements:
            rep.fail("PLACEMENT_PARENT", path, f"{p['id']}: no parent {par!r}")
            continue
        chain, cur = set(), p
        while cur["parent"] in w.placements:
            if cur["id"] in chain:
                rep.fail("PLACEMENT_CYCLE", path, f"{p['id']}: its parents form a loop")
                break
            chain.add(cur["id"])
            cur = w.placements[cur["parent"]]
        root = cur["parent"]
        s = p["support"]
        if s in ("floor", "wall", "ceiling") and root not in w.by_room:
            rep.fail("SUPPORT", path, f"{p['id']}: support {s} needs a room as its parent")
        if s == "ceiling" and root in w.by_room and not w.by_room[root]["ceiling"]:
            rep.fail("SUPPORT", path, f"{p['id']}: {root} has no ceiling")
        if s == "terrain" and not w.terrain:
            rep.fail("SUPPORT", path, f"{p['id']}: there is no terrain")
        if s == "surface" and par not in w.placements:
            rep.fail("SUPPORT", path, f"{p['id']}: support surface needs a placement as its parent")
        if s == "none" and not p.get("reason"):
            rep.fail("SUPPORT", path, f"{p['id']}: support none needs a reason (why is it in the air?)")
        for a in p.get("allowed_contacts", []):
            if a not in ids:
                rep.fail("CONTACT", path, f"{p['id']}: allowed contact {a!r} does not exist")
        if par in w.by_room:
            r = w.by_room[par]
            x, y, z = p["position"]
            q = np.array([x, y]) + r["origin"]
            if not poly.inside(q, r["inner"])[0] and poly.edge_distance(q, r["inner"])[0] > 1e-6:
                rep.fail("PLACEMENT_OUTSIDE", path, f"{p['id']}: its pivot is outside {par} in plan")
            elif not -1e-6 <= z <= r["z1"] - r["z0"] + 1e-6:
                rep.fail("PLACEMENT_OUTSIDE", path, f"{p['id']}: its pivot is at height {z}, outside {par}")


def _paths(m, w, rep):
    conns = {c["id"] for c in m.get("connections", [])}
    for i, p in enumerate(m.get("paths", [])):
        for k in ("from", "to"):
            e = p[k]
            if isinstance(e, str) and e not in w.by_room and e not in w.placements:
                rep.fail("PATH_END", f"$.paths[{i}].{k}", f"{p['id']}: no room or placement {e!r}")
        for t in p.get("through", []):
            if t not in conns:
                rep.fail("PATH_THROUGH", f"$.paths[{i}]", f"{p['id']}: no connection {t!r}")


def _views(m, rep):
    for i, c in enumerate(m.get("cameras", [])):
        if np.linalg.norm(np.subtract(c["position"], c["target"])) < 1e-6:
            rep.fail("CAMERA", f"$.cameras[{i}]", f"{c['id']}: position and target coincide")
        if c["kind"] == "perspective" and "fov_deg" not in c:
            rep.fail("CAMERA", f"$.cameras[{i}]", f"{c['id']}: a perspective camera needs fov_deg")
        if c["kind"] == "orthographic" and "height_m" not in c:
            rep.fail("CAMERA", f"$.cameras[{i}]", f"{c['id']}: an orthographic camera needs height_m")
    for i, x in enumerate(m.get("lights", [])):
        if x["kind"] in ("sun", "spot") and "direction" not in x:
            rep.fail("LIGHT", f"$.lights[{i}]", f"{x['id']}: a {x['kind']} needs a direction")
        if x["kind"] in ("point", "spot", "area") and "position" not in x:
            rep.fail("LIGHT", f"$.lights[{i}]", f"{x['id']}: a {x['kind']} light needs a position")


# ----------------------------------------------------------------------------- rights

def _bad_license(t):
    return t.strip().lower() in NO_LICENSE


def _rights(m, w, rep):
    r = m["rights"]
    if _bad_license(r["license"]):
        rep.fail("RIGHTS_LICENSE", "$.rights.license", f"the world's own license is {r['license']!r}")
    if r.get("private_data") and r["redistribution"]:
        rep.fail("RIGHTS_PRIVATE", "$.rights", "a world with private captures or addresses cannot be marked for redistribution")
    credit = " | ".join(r.get("attribution", []))

    def src(s, path, who, used):
        if _bad_license(s["license"]):
            rep.fail("RIGHTS_LICENSE", path, f"{who}: license is {s['license']!r}" + (", and it is placed in the world" if used else ""))
        if r["redistribution"] and s.get("redistribution") is False and used:
            rep.fail("RIGHTS_REDISTRIBUTION", path, f"{who}: its source may not be passed on, but the world is marked for redistribution")
        if s["kind"] == "capture" and not s.get("capture_permission"):
            rep.fail("RIGHTS_CAPTURE", path, f"{who}: a capture needs capture_permission")
        real = s["kind"] in ("dem", "osm") or s["kind"] == "other" and m["origin"]["kind"] == "geographic" and path == "$.terrain.source"
        if real:
            if not s.get("attribution"):
                rep.fail("RIGHTS_ATTRIBUTION", path, f"{who}: geographic data needs attribution")
            elif s["attribution"] not in credit:
                rep.fail("RIGHTS_ATTRIBUTION", path, f"{who}: its attribution is missing from rights.attribution, so nobody will see it")
            if s["kind"] == "osm" and "openstreetmap" not in s.get("attribution", "").lower():
                rep.fail("RIGHTS_ATTRIBUTION", path, f"{who}: OpenStreetMap data must credit OpenStreetMap")
            if s["kind"] == "osm" and "odbl" not in s["license"].lower():
                rep.fail("RIGHTS_LICENSE", path, f"{who}: OpenStreetMap data is under ODbL, the manifest says {s['license']!r}")
        if s["kind"] == "asset_pack" and "by" in s["license"].lower().replace("-", " ").split() and (not s.get("attribution") or s["attribution"] not in credit):
            rep.fail("RIGHTS_ATTRIBUTION", path, f"{who}: an attribution license needs its credit in rights.attribution")
    used = {p["asset"] for p in m["placements"]}
    for i, a in enumerate(m["assets"]):
        src(a["source"], f"$.assets[{i}].source", a["id"], a["id"] in used)
    t = m.get("terrain")
    if t:
        src(t["source"], "$.terrain.source", t["id"], True)
        if m["origin"]["kind"] == "geographic" and t["source"]["kind"] in ("original", "procedural", "generated"):
            rep.fail("RIGHTS_ORIGIN", "$.terrain.source", "invented ground at a real address: mark the origin fictional, or use a real elevation source")
        if m["origin"]["kind"] == "fictional" and t["source"]["kind"] in ("dem", "osm"):
            rep.fail("RIGHTS_ORIGIN", "$.origin", "real elevation data under a fictional origin: keep its CRS, datums and origin")

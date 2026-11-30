"""Elevation grid readers: ESRI ASCII, CSV, npy and GeoTIFF (none, deflate), with the CRS question answered or refused.

Every reader returns a Grid: posts in rows north first, NaN for nodata, the coordinate of the northwest post, positive
spacings, and what the file says about its CRS and units. Nothing is guessed: what a file does not say is "unknown".
"""
import re
import struct
import zlib
from pathlib import Path

import numpy as np

from . import geodesy as geo

LINEAR = {9001: ("meter", 1.0), 9002: ("foot", 0.3048), 9003: ("US survey foot", 1200 / 3937)}
UNIT_M = {"m": 1.0, "meter": 1.0, "ft": 0.3048, "foot": 0.3048, "usft": 1200 / 3937, "US survey foot": 1200 / 3937}


class GridError(Exception):
    """The file cannot be read, or the request cannot be honored without guessing."""


class Unknown(GridError):
    """A fact needed to go on is not in the file and was not declared."""


class Grid:
    def __init__(self, data, x0, y0, dx, dy, crs=None, vertical=None, source=None, notes=None):
        self.data = np.asarray(data, float)
        self.x0, self.y0, self.dx, self.dy = float(x0), float(y0), float(dx), float(dy)
        self.crs = {"kind": "unknown", "epsg": None, "datum": None, "unit": "unknown", "source": None, **(crs or {})}
        self.vertical = {"unit": "unknown", "to_m": None, "datum": None, **(vertical or {})}
        self.source, self.notes = source or {}, notes or []
        if self.data.ndim != 2 or min(self.data.shape) < 2:
            raise GridError(f"an elevation grid needs at least 2 x 2 posts, got {self.data.shape}")
        if not (self.dx > 0 and self.dy > 0 and np.isfinite([self.x0, self.y0, self.dx, self.dy]).all()):
            raise GridError("grid spacing must be positive and finite")
        if np.isinf(self.data).any():
            raise GridError("grid holds infinite values")

    @property
    def shape(self):
        return self.data.shape

    def extent(self):
        ny, nx = self.shape
        return [self.x0, self.y0 - (ny - 1) * self.dy, self.x0 + (nx - 1) * self.dx, self.y0]   # west, south, east, north (posts)

    def looks_like_degrees(self):
        w, s, e, n = self.extent()
        return -360 <= w and e <= 360 and -90.001 <= s and n <= 90.001 and max(self.dx, self.dy) < 1.0

    def sample(self, x, y):
        """Bilinear between posts. NaN outside the grid or where any contributing post is nodata."""
        ny, nx = self.shape
        c, r = (np.asarray(x, float) - self.x0) / self.dx, (self.y0 - np.asarray(y, float)) / self.dy
        eps = 1e-9 * max(nx, ny)
        inside = (c >= -eps) & (c <= nx - 1 + eps) & (r >= -eps) & (r <= ny - 1 + eps)
        c, r = np.clip(c, 0, nx - 1), np.clip(r, 0, ny - 1)
        j, i = np.minimum(c.astype(int), nx - 2), np.minimum(r.astype(int), ny - 2)
        u, v = c - j, r - i
        out = np.zeros(np.broadcast(c, r).shape)
        for di, dj, w in ((0, 0, (1 - u) * (1 - v)), (0, 1, u * (1 - v)), (1, 0, (1 - u) * v), (1, 1, u * v)):
            z = self.data[i + di, j + dj]
            out = out + np.where(w > 1e-12, w * np.where(w > 1e-12, z, 0.0), 0.0)   # a post with no weight cannot poison the sample
        return np.where(inside, out, np.nan)


# ----------------------------------------------------------------------------- the CRS question

def declare_crs(grid, crs=None, vertical_unit=None, vertical_datum=None):
    """Combine what the file says with what the caller declares. Contradictions raise, silence stays unknown.
    crs: 'EPSG:4326', 'EPSG:326xx', 'EPSG:327xx', 'local-m' (metric, no CRS) or None."""
    said = grid.crs["kind"]
    if crs:
        want = parse_crs(crs)
        if said != "unknown" and (said != want["kind"] or (grid.crs["epsg"] and want["epsg"] and grid.crs["epsg"] != want["epsg"])):
            raise GridError(f"the file says {said} {grid.crs['epsg'] or ''} but {crs} was declared; degrees and meters are never mixed")
        if said == "unknown":
            grid.crs = {**grid.crs, **want, "source": "declared"}
    if vertical_unit:
        if vertical_unit not in UNIT_M:
            raise GridError(f"unknown vertical unit {vertical_unit!r}; use m, ft or usft")
        if grid.vertical["to_m"] and abs(grid.vertical["to_m"] - UNIT_M[vertical_unit]) > 1e-9:
            raise GridError(f"the file says heights are in {grid.vertical['unit']}, {vertical_unit} was declared")
        grid.vertical.update(unit=vertical_unit, to_m=UNIT_M[vertical_unit])
    if vertical_datum:
        if grid.vertical["datum"] and grid.vertical["datum"] != vertical_datum:
            raise GridError(f"the file says vertical datum {grid.vertical['datum']}, {vertical_datum} was declared")
        grid.vertical["datum"] = vertical_datum
    k = grid.crs["kind"]
    if k == "unknown":
        hint = "its numbers look like degrees" if grid.looks_like_degrees() else "its numbers do not look like degrees"
        raise Unknown(f"the file does not say whether its coordinates are degrees or meters ({hint}); declare --crs EPSG:4326, EPSG:326xx, EPSG:327xx or local-m")
    if k in ("projected", "local") and grid.looks_like_degrees():
        z = grid.data[np.isfinite(grid.data)]
        w, s, e, n = grid.extent()
        if k == "projected" or (len(z) and float(np.ptp(z)) > 5 * max(e - w, n - s)):
            raise GridError(f"declared {k} meters, but the extent and spacing are those of degrees" + (f" ({np.ptp(z):.0f} m of relief across {max(e - w, n - s):.3f} units)" if len(z) else ""))
    if k == "geographic":
        w, s, e, n = grid.extent()
        if not (-360 <= w and e <= 360 and -90.001 <= s and n <= 90.001):
            raise GridError(f"declared geographic, but the extent {[round(v, 3) for v in grid.extent()]} is not longitude and latitude")
    return grid


def parse_crs(text):
    t = str(text).strip()
    if t == "local-m":
        return {"kind": "local", "epsg": None, "datum": None, "unit": "meter", "unit_m": 1.0}
    m = re.fullmatch(r"(?i)EPSG:(\d+)", t)
    if not m:
        raise GridError(f"cannot read CRS {text!r}; use EPSG:4326, EPSG:326xx, EPSG:327xx or local-m")
    code = int(m.group(1))
    if code == 4326:
        return {"kind": "geographic", "epsg": 4326, "datum": "WGS84", "unit": "degree"}
    if geo.utm_of_epsg(code):
        return {"kind": "projected", "epsg": code, "datum": "WGS84", "unit": "meter", "unit_m": 1.0}
    raise GridError(f"EPSG:{code} is not supported; terrainkit knows WGS84 (4326) and WGS84 UTM (326xx, 327xx). Reproject it first")


# ----------------------------------------------------------------------------- readers

def read(path, fmt=None, **kw):
    path = Path(path)
    if not path.is_file():
        raise GridError(f"no such file: {path.name}")
    fmt = fmt or {".asc": "asc", ".csv": "csv", ".txt": "csv", ".npy": "npy", ".tif": "tif", ".tiff": "tif"}.get(path.suffix.lower())
    if fmt not in READERS:
        raise GridError(f"unknown grid format for {path.name}; use asc, csv, npy or tif")
    g = READERS[fmt](path, **kw)
    g.source = {"file": path.name, "format": fmt, **g.source}
    return g


def read_asc(path, **_):
    head, rows = {}, []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            t = line.split()
            if not t:
                continue
            if not rows and re.fullmatch(r"[A-Za-z_]+", t[0]) and t[0].lower() not in ("nan", "inf"):
                if len(t) != 2:
                    raise GridError(f"bad header line in {path.name}: {line.strip()[:60]!r}")
                try:
                    head[t[0].lower()] = float(t[1])
                except ValueError:
                    raise GridError(f"bad header value in {path.name}: {line.strip()[:60]!r}") from None
            else:
                try:
                    rows.extend(float(v) for v in t)
                except ValueError:
                    raise GridError(f"non-numeric sample in {path.name}: {line.strip()[:40]!r}") from None
    if "ncols" not in head or "nrows" not in head:
        raise GridError(f"{path.name} has no ncols and nrows header")
    nx, ny = int(head["ncols"]), int(head["nrows"])
    if len(rows) != nx * ny:
        raise GridError(f"{path.name} promises {nx} x {ny} = {nx * ny} samples and has {len(rows)}")
    dx = head.get("dx", head.get("cellsize"))
    dy = head.get("dy", head.get("cellsize"))
    if not dx or not dy:
        raise GridError(f"{path.name} has no cellsize")
    if "xllcenter" in head and "yllcenter" in head:
        x0, ys, reg = head["xllcenter"], head["yllcenter"], "point"
    elif "xllcorner" in head and "yllcorner" in head:
        x0, ys, reg = head["xllcorner"] + dx / 2, head["yllcorner"] + dy / 2, "area"
    else:
        raise GridError(f"{path.name} has no xllcorner or xllcenter pair")
    d = np.array(rows).reshape(ny, nx)
    nod = head.get("nodata_value")
    if nod is not None:
        d = np.where(d == nod, np.nan, d)
    return Grid(d, x0, ys + (ny - 1) * dy, dx, dy, source={"registration": reg, "nodata": nod})


def read_csv(path, spacing=None, origin=None, row_order=None, nodata=None, **_):
    rows = []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cells = [c.strip() for c in re.split(r"[,;\t]", line)]
        try:
            rows.append([np.nan if c == "" or c.lower() == "nan" else float(c) for c in cells])
        except ValueError:
            raise GridError(f"non-numeric cell in {Path(path).name}: {line[:40]!r}") from None
    if not rows or len({len(r) for r in rows}) != 1:
        raise GridError(f"{Path(path).name} is not a rectangular table")
    return _plain(np.array(rows), path, spacing, origin, row_order, nodata)


def read_npy(path, spacing=None, origin=None, row_order=None, nodata=None, **_):
    try:
        a = np.load(path, allow_pickle=False)
    except Exception as e:
        raise GridError(f"{Path(path).name} is not a plain npy array: {type(e).__name__}") from None
    if a.ndim != 2 or a.dtype.kind not in "fiu":
        raise GridError(f"{Path(path).name} must be a 2-D numeric array, got {a.dtype} {a.shape}")
    return _plain(a.astype(float), path, spacing, origin, row_order, nodata)


def _plain(a, path, spacing, origin, row_order, nodata):
    if spacing is None:
        raise Unknown(f"{Path(path).name} carries no spacing; declare it")
    if row_order not in ("south_first", "north_first"):
        raise Unknown(f"{Path(path).name} carries no row order; declare south_first or north_first")
    dx, dy = (spacing, spacing) if np.isscalar(spacing) else spacing
    x, y = origin if origin is not None else (0.0, 0.0)   # southwest post
    if nodata is not None:
        a = np.where(a == nodata, np.nan, a)
    if row_order == "south_first":
        a = a[::-1]
    return Grid(a, x, y + (a.shape[0] - 1) * dy, dx, dy, source={"registration": "point", "nodata": nodata, "row_order": row_order})


# ----------------------------------------------------------------------------- GeoTIFF

TYPES = {1: ("B", 1), 2: ("s", 1), 3: ("H", 2), 4: ("I", 4), 5: ("II", 8), 6: ("b", 1), 8: ("h", 2), 9: ("i", 4), 11: ("f", 4), 12: ("d", 8), 16: ("Q", 8)}


def _tiff_tags(raw, name):
    if raw[:2] == b"II":
        en = "<"
    elif raw[:2] == b"MM":
        en = ">"
    else:
        raise GridError(f"{name} is not a TIFF")
    magic = struct.unpack_from(en + "H", raw, 2)[0]
    if magic == 43:
        big, off = True, struct.unpack_from(en + "Q", raw, 8)[0]
    elif magic == 42:
        big, off = False, struct.unpack_from(en + "I", raw, 4)[0]
    else:
        raise GridError(f"{name} has TIFF magic {magic}")
    try:
        n = struct.unpack_from(en + ("Q" if big else "H"), raw, off)[0]
        pos, tags = off + (8 if big else 2), {}
        for _ in range(n):
            tag, typ = struct.unpack_from(en + "HH", raw, pos)
            cnt = struct.unpack_from(en + ("Q" if big else "I"), raw, pos + 4)[0]
            at, inline = pos + (12 if big else 8), 8 if big else 4
            if typ in TYPES:
                ch, sz = TYPES[typ]
                if sz * cnt > inline:
                    at = struct.unpack_from(en + ("Q" if big else "I"), raw, at)[0]
                if typ == 2:
                    tags[tag] = raw[at:at + cnt].split(b"\0")[0].decode("latin-1")
                elif typ == 5:
                    tags[tag] = [a / b if b else float("nan") for a, b in struct.iter_unpack(en + "II", raw[at:at + 8 * cnt])]
                else:
                    tags[tag] = list(struct.unpack_from(f"{en}{cnt}{ch}", raw, at))
            pos += 20 if big else 12
    except struct.error:
        raise GridError(f"{name} is truncated") from None
    return en, tags


def read_tiff(path, **_):
    path = Path(path)
    raw = path.read_bytes()
    en, t = _tiff_tags(raw, path.name)
    one = lambda k, d=None: t[k][0] if k in t and t[k] else d
    w, h = one(256), one(257)
    if not w or not h:
        raise GridError(f"{path.name} has no image size")
    if one(277, 1) != 1:
        raise GridError(f"{path.name} has {one(277)} bands; an elevation grid has one")
    bits, kind, comp, pred = one(258, 1), one(339, 1), one(259, 1), one(317, 1)
    dt = {(1, 8): "u1", (1, 16): "u2", (1, 32): "u4", (2, 8): "i1", (2, 16): "i2", (2, 32): "i4", (3, 32): "f4", (3, 64): "f8"}.get((kind, bits))
    if not dt:
        raise GridError(f"{path.name}: sample format {kind} with {bits} bits is not supported")
    if comp not in (1, 8, 32946):
        raise GridError(f"{path.name}: compression {comp} is not supported (only none and deflate)")
    dt = np.dtype(dt).newbyteorder(en)

    def block(off, cnt, bw, bh):
        data = raw[off:off + cnt]
        if len(data) < cnt:
            raise GridError(f"{path.name} is truncated")
        if comp != 1:
            try:
                data = zlib.decompress(data)
            except zlib.error as e:
                raise GridError(f"{path.name}: deflate block does not decompress ({e})") from None
        need = bw * bh * dt.itemsize
        if len(data) < need:
            raise GridError(f"{path.name}: a block has {len(data)} bytes, {need} expected")
        if pred == 3:
            b = np.frombuffer(data[:need], np.uint8).reshape(bh, bw * dt.itemsize)
            b = np.cumsum(b, axis=1, dtype=np.uint8).reshape(bh, dt.itemsize, bw)   # byte planes, most significant first
            return np.moveaxis(b, 1, 2).copy().view(dt.newbyteorder(">")).reshape(bh, bw)
        a = np.frombuffer(data[:need], dt).reshape(bh, bw)
        if pred == 2:
            a = np.cumsum(a.astype(a.dtype.newbyteorder("=")), axis=1, dtype=a.dtype.newbyteorder("="))
        elif pred != 1:
            raise GridError(f"{path.name}: predictor {pred} is not supported")
        return a

    img = np.zeros((h, w))
    if 322 in t:   # tiles
        tw, th = one(322), one(323)
        across = (w + tw - 1) // tw
        for k, (o, c) in enumerate(zip(t[324], t[325])):
            r, q = (k // across) * th, (k % across) * tw
            if r < h:
                img[r:r + th, q:q + tw] = block(o, c, tw, th)[:h - r, :w - q]
    else:
        rps = min(one(278, h), h)
        offs, cnts = t.get(273), t.get(279)
        if not offs or not cnts or len(offs) < (h + rps - 1) // rps:
            raise GridError(f"{path.name} has no strip table")
        for k, (o, c) in enumerate(zip(offs, cnts)):
            r = k * rps
            if r < h:
                n = min(rps, h - r)
                img[r:r + n] = block(o, c, w, n)
    nod = None
    if 42113 in t:
        try:
            nod = float(str(t[42113]).strip())
        except ValueError:
            raise GridError(f"{path.name}: GDAL_NODATA {t[42113]!r} is not a number") from None
        img = np.where(np.isclose(img, nod, rtol=1e-7, atol=0) if np.isfinite(nod) else np.isnan(img), np.nan, img)
    if not any(k in t for k in (33550, 34264)):
        raise Unknown(f"{path.name} is a plain TIFF without GeoTIFF placement tags")
    keys = {}
    d = t.get(34735, [])
    for q in range(4, len(d) - 3, 4):
        kid, loc, cnt, val = d[q:q + 4]
        if loc == 0:
            keys[kid] = val
        elif loc == 34736:
            keys[kid] = t.get(34736, [])[val:val + cnt]
        elif loc == 34737:
            keys[kid] = t.get(34737, "")[val:val + cnt].rstrip("|")
    reg = {1: "area", 2: "point"}.get(keys.get(1025))
    notes = []
    if reg is None:
        reg = "area"
        notes.append("GTRasterTypeGeoKey is missing: the GeoTIFF default, pixel is area, was used")
    if 34264 in t:
        m = np.array(t[34264]).reshape(4, 4)
        if abs(m[0, 1]) > 1e-12 * abs(m[0, 0]) or abs(m[1, 0]) > 1e-12 * abs(m[1, 1]) or m[0, 0] <= 0 or m[1, 1] >= 0:
            raise GridError(f"{path.name} is rotated or not north up; reproject it first")
        sx, sy, x, y = m[0, 0], -m[1, 1], m[0, 3], m[1, 3]
    else:
        sx, sy = t[33550][0], t[33550][1]
        tp = t.get(33922)
        if not tp or len(tp) != 6:
            raise GridError(f"{path.name} has no single tiepoint")
        x, y = tp[3] - tp[0] * sx, tp[4] + tp[1] * sy
    if reg == "area":
        x, y = x + sx / 2, y - sy / 2
    crs = {"source": "GeoKeys"}
    model = keys.get(1024)
    if model == 2:
        ang = keys.get(2054, 9102)
        if ang != 9102:
            raise GridError(f"{path.name}: angular unit {ang} is not degrees")
        g = keys.get(2048)
        crs.update(kind="geographic", epsg=g if g and g != 32767 else None, datum="WGS84" if g == 4326 else f"geographic CRS {g}" if g else None, unit="degree")
        if g and g != 4326:
            notes.append(f"geographic CRS EPSG:{g} is not WGS84; terrainkit has no datum shift")
    elif model == 1:
        p, u = keys.get(3072), keys.get(3076, 9001)
        if u not in LINEAR:
            raise GridError(f"{path.name}: linear unit {u} is not supported")
        crs.update(kind="projected", epsg=p if p and p != 32767 else None, unit=LINEAR[u][0], unit_m=LINEAR[u][1], datum="WGS84" if p and geo.utm_of_epsg(p) else None)
    vert = {}
    vu = keys.get(4099)
    if vu in LINEAR:
        vert.update(unit=LINEAR[vu][0], to_m=LINEAR[vu][1])
    vd = keys.get(4096)
    if vd and vd != 32767:
        vert["datum"] = {5773: "EGM96", 3855: "EGM2008", 5703: "NAVD88", 4979: "WGS84 ellipsoid"}.get(vd, f"EPSG:{vd}")
    return Grid(img, x, y, sx, sy, crs, vert, {"registration": reg, "nodata": nod, "compression": comp, "predictor": pred, "geokeys": {str(k): v for k, v in keys.items()}}, notes)


READERS = {"asc": read_asc, "csv": read_csv, "npy": read_npy, "tif": read_tiff}

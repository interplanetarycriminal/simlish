#!/usr/bin/env python3
"""Tests for terrainkit. Expected values come from a second method: numeric integration, closed forms, another writer."""
import json
import math
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, TiffImagePlugin

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from tk import geodesy as geo, grids, solid, terrain  # noqa: E402
from tk.grids import Grid, GridError, Unknown  # noqa: E402
from tk.terrain import Heightfield  # noqa: E402

OUT = HERE / "out"
TMP = OUT / "work"
checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "pass": bool(ok), "detail": str(detail)})
    print(("PASS  " if ok else "FAIL  ") + name + (f"  {detail}" if detail != "" else ""))


def raises(kind, fn, *a, **k):
    try:
        fn(*a, **k)
    except kind as e:
        return str(e)
    return None


def cli(*a):
    r = subprocess.run([sys.executable, str(HERE / "terrainkit.py"), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


# ----------------------------------------------------------------------------- geodesy by a second method

GX, GW = np.polynomial.legendre.leggauss(48)


def quad(f, a, b, parts=12):
    tot = 0
    for k in range(parts):
        u, v = a + (b - a) * k / parts, a + (b - a) * (k + 1) / parts
        tot += ((v - u) / 2 * GW * f((u + v) / 2 + (v - u) / 2 * GX)).sum()
    return tot


def meridian_arc(phi):
    """Arc length from the equator by Gauss-Legendre, real or complex latitude in radians."""
    return quad(lambda t: geo.A * (1 - geo.E2) / (1 - geo.E2 * np.sin(t) ** 2) ** 1.5, 0, phi)


def tm_numeric(lat, dlon):
    """Transverse Mercator as the analytic continuation of the meridian arc: walk the complex latitude along the imaginary
    isometric axis with RK4, then integrate the arc along a complex path. No series, no shared code."""
    f = lambda p: (1 - geo.E2 * np.sin(p) ** 2) * np.cos(p) / (1 - geo.E2)
    p, n = complex(math.radians(lat)), 3000
    h = 1j * math.radians(dlon) / n
    for _ in range(n):
        a = f(p)
        b = f(p + h / 2 * a)
        c = f(p + h / 2 * b)
        d = f(p + h * c)
        p += h / 6 * (a + 2 * b + 2 * c + d)
    z = meridian_arc(p) * geo.K0
    return z.real, z.imag


def test_geodesy():
    a, b = geo.A, geo.B
    E = geo.geodetic_to_ecef(np.array([0, 0, 90, -90, 0]), np.array([0, 90, 0, 0, 180]), np.array([0, 0, 0, 100.0, 0]))
    want = np.array([[a, 0, 0], [0, a, 0], [0, 0, b], [0, 0, -b - 100], [-a, 0, 0]])
    check("ECEF at the equator and poles", np.abs(E - want).max() < 1e-8, f"max {np.abs(E - want).max():.1e} m")
    rng = np.random.default_rng(1)
    lat, lon, h = rng.uniform(-89.9, 89.9, 4000), rng.uniform(-180, 180, 4000), rng.uniform(-5000, 9000, 4000)
    X = geo.geodetic_to_ecef(lat, lon, h)
    S = geo.geodetic_to_ecef(lat, lon, 0.0)
    ell = (S[:, 0] ** 2 + S[:, 1] ** 2) / a ** 2 + S[:, 2] ** 2 / b ** 2
    nrm = S / np.array([a * a, a * a, b * b])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    check("h = 0 lies on the ellipsoid and h runs along its gradient", np.abs(ell - 1).max() < 1e-14 * 10 and np.abs((X - S) - nrm * h[:, None]).max() < 1e-7, f"{np.abs((X - S) - nrm * h[:, None]).max():.1e} m")
    la, lo, hh = geo.ecef_to_geodetic(X)
    check("ECEF to geodetic inverts 4,000 random points", max(np.abs(la - lat).max(), np.abs(lo - lon).max()) < 1e-11 * 10 and np.abs(hh - h).max() < 1e-7, f"{np.abs(la - lat).max():.1e} deg, {np.abs(hh - h).max():.1e} m")
    # ENU axes against finite differences of the surface
    worst = 0
    for p, l in ((0.0, 0.0), (47.3, 8.5), (-33.9, 151.2), (71.0, -156.8)):
        d = 1e-5
        n = geo.geodetic_to_ecef(p + d, l, 0.0) - geo.geodetic_to_ecef(p - d, l, 0.0)
        e = geo.geodetic_to_ecef(p, l + d, 0.0) - geo.geodetic_to_ecef(p, l - d, 0.0)
        R = np.array([e / np.linalg.norm(e), n / np.linalg.norm(n), np.cross(e / np.linalg.norm(e), n / np.linalg.norm(n))])
        worst = max(worst, np.abs(R - geo.enu_rotation(p, l)).max())
    check("ENU axes match finite differences of the surface", worst < 1e-8, f"{worst:.1e}")
    R = geo.enu_rotation(47.3, 8.5)
    check("ENU is right-handed and orthonormal", abs(np.linalg.det(R) - 1) < 1e-14 and np.abs(R @ R.T - np.eye(3)).max() < 1e-14)
    # tangent-plane drop against a closed form: at distance s along the meridian circle of curvature, drop is close to s^2 / 2R
    la2, lo2, up = geo.enu_ground(np.array([0.0]), np.array([20000.0]), 45.0, 7.0)
    drop = 20000.0 ** 2 / (2 * geo.meridian_radius(45.0))
    check("curvature drop at 20 km", abs(-up[0] - drop) < 0.1, f"{-up[0]:.2f} m against {drop:.2f} m")
    # meridian arc and full transverse Mercator
    worst = max(abs(float(geo.tm_forward(p, 0.0, 0.0)[0]) / geo.K0 - meridian_arc(math.radians(p))) for p in (0.1, 12.5, 45, 63.7, 83.9, -40))
    check("UTM northing on the central meridian is the meridian arc", worst < 2e-8, f"{worst:.1e} m against Gauss-Legendre")
    pts = [(0.5, 2.9), (45, 3), (47.376, -0.4), (-33.8688, 2.2093), (60, 3.4), (78.2, 5.6), (83.5, -3), (10, -3)]
    worst = 0
    for p, d in pts:
        n, e, _, _ = geo.tm_forward(p, d, 0.0)
        n2, e2 = tm_numeric(p, d)
        worst = max(worst, abs(n - n2), abs(e - e2))
    check("UTM forward against complex numeric integration", worst < 1e-6, f"{worst:.1e} m at {len(pts)} points")
    # negative control: the same comparison must notice a truncated series
    keep = geo.ALPHA
    geo.ALPHA = keep[:2]
    n, e, _, _ = geo.tm_forward(45, 3, 0.0)
    geo.ALPHA = keep
    n2, e2 = tm_numeric(45, 3)
    check("control: a series cut after two terms is noticed", max(abs(n - n2), abs(e - e2)) > 1e-5, f"{max(abs(n - n2), abs(e - e2)):.1e} m")
    P, L = rng.uniform(-79, 83, 3000), rng.uniform(-3.5, 3.5, 3000)
    n, e, _, _ = geo.tm_forward(P, L, 0.0)
    p2, l2 = geo.tm_inverse(n, e, 0.0)
    check("UTM inverse returns 3,000 points", max(np.abs(p2 - P).max(), np.abs(l2 - L).max()) < 1e-11 * 5, f"{max(np.abs(p2 - P).max(), np.abs(l2 - L).max()):.1e} deg")
    # scale and convergence by finite differences of the map, against the ellipsoid's own metric
    ws, wc = 0, 0
    for p, d in pts:
        q = 1e-5
        n1, e1, k, g = geo.tm_forward(p, d, 0.0)
        na, ea, _, _ = geo.tm_forward(p + q, d, 0.0)
        nb, eb, _, _ = geo.tm_forward(p - q, d, 0.0)
        ds = 2 * math.radians(q) * geo.meridian_radius(p)
        ws = max(ws, abs(math.hypot(na - nb, ea - eb) / ds - k))
        wc = max(wc, abs(math.degrees(math.atan2(-(ea - eb), na - nb)) - g))      # grid north lies east of true north by -bearing
    check("UTM scale and convergence match finite differences", ws < 1e-8 and wc < 1e-5, f"scale {ws:.1e}, convergence {wc:.1e} deg")
    z = [geo.utm_zone(*q) for q in ((47.4, 8.5), (60.4, 5.3), (78.2, 15.6), (-33.9, 151.2), (0, -180), (0, 180), (10, 179.9))]
    check("UTM zones with the Norway and Svalbard rules", z == [32, 32, 33, 56, 1, 1, 60], z)
    s = geo.utm_forward(-33.9, 151.2)
    check("southern false northing", s["hemisphere"] == "S" and s["epsg"] == 32756 and abs(float(s["northing"]) - 1e7 - float(geo.tm_forward(-33.9, 151.2, 153)[0])) < 1e-9)


# ----------------------------------------------------------------------------- readers

def tag(code, typ, vals, en):
    ch = {2: "s", 3: "H", 4: "I", 12: "d"}[typ]
    if typ == 2:
        data = vals.encode() + b"\0"
        return code, typ, len(data), data
    return code, typ, len(vals), struct.pack(f"{en}{len(vals)}{ch}", *vals)


def write_tiff(path, a, scale, tie, keys, comp=1, pred=1, tiled=False, big_endian=False, nodata=None, rows=7):
    """Independent little TIFF writer: strips or tiles, none or deflate, predictors 1 to 3, either byte order."""
    en = ">" if big_endian else "<"
    a = np.asarray(a)
    dt = a.dtype.newbyteorder(en)
    h, w = a.shape

    def enc(b):
        if pred == 2:
            d = b.copy()
            d[:, 1:] = b[:, 1:] - b[:, :-1]
            raw = d.astype(dt).tobytes()
        elif pred == 3:
            by = b.astype(a.dtype.newbyteorder(">")).view(np.uint8).reshape(b.shape[0], b.shape[1], b.dtype.itemsize)
            fl = np.moveaxis(by, 2, 1).reshape(b.shape[0], -1)
            d = fl.copy()
            d[:, 1:] = fl[:, 1:] - fl[:, :-1]
            raw = d.tobytes()
        else:
            raw = b.astype(dt).tobytes()
        return zlib.compress(raw) if comp != 1 else raw
    if tiled:
        blocks = []
        for r in range(0, h, 16):
            for c in range(0, w, 16):
                b = np.zeros((16, 16), a.dtype)
                s = a[r:r + 16, c:c + 16]
                b[:s.shape[0], :s.shape[1]] = s
                blocks.append(enc(b))
    else:
        blocks = [enc(a[r:r + rows]) for r in range(0, h, rows)]
    kd = [1, 1, 0, len(keys)]
    for k, v in sorted(keys.items()):
        kd += [k, 0, 1, v]
    kind = {"f": 3, "i": 2, "u": 1}[a.dtype.kind]
    tags = [tag(256, 4, [w], en), tag(257, 4, [h], en), tag(258, 3, [a.dtype.itemsize * 8], en), tag(259, 3, [comp], en), tag(262, 3, [1], en), tag(277, 3, [1], en), tag(317, 3, [pred], en), tag(339, 3, [kind], en),
            tag(33550, 12, [*scale, 0.0], en), tag(33922, 12, [*tie], en), tag(34735, 3, kd, en)]
    if nodata is not None:
        tags.append(tag(42113, 2, str(nodata), en))
    tags += [tag(322, 4, [16], en), tag(323, 4, [16], en), tag(324, 4, [0] * len(blocks), en), tag(325, 4, [len(b) for b in blocks], en)] if tiled else \
            [tag(273, 4, [0] * len(blocks), en), tag(278, 4, [rows], en), tag(279, 4, [len(b) for b in blocks], en)]
    tags.sort()
    body, off, pos = b"", [], 8
    for b in blocks:
        off.append(pos)
        body += b + b"\0" * (len(b) % 2)
        pos = 8 + len(body)
    ifd = pos
    ext, ent = b"", b""
    base = ifd + 2 + 12 * len(tags) + 4
    for code, typ, n, data in tags:
        if code in (273, 324):
            data = struct.pack(f"{en}{len(off)}I", *off)
        if len(data) > 4:
            ent += struct.pack(en + "HHI", code, typ, n) + struct.pack(en + "I", base + len(ext))
            ext += data + b"\0" * (len(data) % 2)
        else:
            ent += struct.pack(en + "HHI", code, typ, n) + data.ljust(4, b"\0")
    Path(path).write_bytes((b"MM" if big_endian else b"II") + struct.pack(en + "HI", 42, ifd) + body + struct.pack(en + "H", len(tags)) + ent + struct.pack(en + "I", 0) + ext)


def test_readers():
    rng = np.random.default_rng(2)
    z = np.round(rng.uniform(100, 900, (23, 31)), 2)
    utm = {1024: 1, 1025: 1, 3072: 32632, 3076: 9001, 4099: 9001, 4096: 5773}
    cases = [("plain", "f4", {}), ("deflate", "f4", dict(comp=8)), ("deflate predictor 2", "i2", dict(comp=8, pred=2)), ("deflate predictor 3", "f4", dict(comp=8, pred=3)), ("predictor 3 doubles", "f8", dict(comp=8, pred=3)),
             ("tiled deflate", "f4", dict(comp=8, tiled=True)), ("tiled predictor 3", "f4", dict(comp=8, pred=3, tiled=True)), ("big endian", "f4", dict(big_endian=True)), ("big endian predictor 2", "i4", dict(comp=32946, pred=2, big_endian=True)), ("unsigned 16", "u2", {})]
    bad = []
    for name, dt, kw in cases:
        a = z.astype(dt)
        write_tiff(TMP / "t.tif", a, (30.0, 30.0), (0, 0, 0, 500000.0, 5200000.0, 0), utm, **kw)
        g = grids.read(TMP / "t.tif")
        if not np.array_equal(g.data, a.astype(float)):
            bad.append(name)
    check("GeoTIFF samples survive every layout", not bad, f"{len(cases)} layouts" if not bad else bad)
    check("pixel-is-area puts the first post half a pixel in", (g.x0, g.y0) == (500015.0, 5199985.0), (g.x0, g.y0))
    write_tiff(TMP / "p.tif", z.astype("f4"), (30.0, 30.0), (0, 0, 0, 500000.0, 5200000.0, 0), {**utm, 1025: 2})
    g = grids.read(TMP / "p.tif")
    check("pixel-is-point does not", (g.x0, g.y0) == (500000.0, 5200000.0) and g.crs["epsg"] == 32632 and g.vertical["datum"] == "EGM96" and g.vertical["to_m"] == 1.0)
    # a second writer: Pillow
    info = TiffImagePlugin.ImageFileDirectory_v2()
    for code, typ, v in ((33550, 12, (0.001, 0.001, 0.0)), (33922, 12, (0.0, 0.0, 0.0, 8.0, 47.0, 0.0)), (34735, 3, (1, 1, 0, 2, 1024, 0, 1, 2, 2048, 0, 1, 4326)), (42113, 2, "-9999")):
        info[code] = v
        info.tagtype[code] = typ
    a = z.astype("f4")
    a[3, 4] = -9999
    Image.fromarray(a).save(TMP / "pil.tif", tiffinfo=info, compression="tiff_adobe_deflate")
    g = grids.read(TMP / "pil.tif")
    check("a Pillow-written geographic GeoTIFF reads the same, nodata becomes a hole", g.crs["kind"] == "geographic" and np.isnan(g.data[3, 4]) and np.nanmax(np.abs(g.data - np.where(a == -9999, np.nan, a))) == 0)
    (TMP / "a.asc").write_text("ncols 3\nnrows 2\nxllcorner 100\nyllcorner 200\ncellsize 10\nNODATA_value -9999\n1 2 3\n4 -9999 6\n", encoding="utf-8")
    g = grids.read(TMP / "a.asc")
    check("ESRI ASCII corner registration and nodata", g.extent() == [105, 205, 125, 215] and np.isnan(g.data[1, 1]) and g.data[0, 2] == 3)
    (TMP / "b.asc").write_text("ncols 3\nnrows 2\nxllcenter 100\nyllcenter 200\ncellsize 10\n1 2 3\n4 5 6\n", encoding="utf-8")
    check("ESRI ASCII center registration", grids.read(TMP / "b.asc").extent() == [100, 200, 120, 210])
    (TMP / "bad.asc").write_text("ncols 3\nnrows 2\nxllcorner 0\nyllcorner 0\ncellsize 10\n1 2 3 4 5\n", encoding="utf-8")
    raw = (TMP / "t.tif").read_bytes()
    (TMP / "cut.tif").write_bytes(raw[: len(raw) // 2])
    write_tiff(TMP / "lzw.tif", z.astype("f4"), (30.0, 30.0), (0, 0, 0, 0, 0, 0), utm, comp=1)
    lz = bytearray((TMP / "lzw.tif").read_bytes())
    i = lz.find(struct.pack("<HHI", 259, 3, 1))
    lz[i + 8:i + 10] = struct.pack("<H", 5)
    (TMP / "lzw.tif").write_bytes(bytes(lz))
    Image.fromarray(z.astype("f4")).save(TMP / "plain.tif")
    errs = {n: raises(k, grids.read, TMP / n) for n, k in (("bad.asc", GridError), ("cut.tif", GridError), ("lzw.tif", GridError), ("plain.tif", Unknown))}
    check("short grid, truncated TIFF, LZW and a TIFF without placement are refused", all(errs.values()), errs)
    np.save(TMP / "n.npy", z)
    np.savetxt(TMP / "c.csv", z, delimiter=",", fmt="%.2f")
    e1, e2 = raises(Unknown, grids.read, TMP / "n.npy"), raises(Unknown, grids.read, TMP / "c.csv", spacing=5)
    g1, g2 = (grids.read(TMP / f, spacing=5, row_order=o) for f, o in (("n.npy", "south_first"), ("c.csv", "north_first")))
    check("npy and CSV need spacing and row order, then agree", e1 and e2 and np.array_equal(g1.data[::-1], z) and np.array_equal(g2.data, z))


def test_crs():
    d = 1 / 1200
    lon, lat = 8.0 + np.arange(121) * d, 47.1 - np.arange(121) * d
    f = lambda la, lo: 800 + 4000 * (la - 47.05) + 3000 * (lo - 8.05) + 25 * np.sin((lo - 8) * 90) * np.cos((la - 47) * 80)
    G = f(*np.meshgrid(lat, lon, indexing="ij"))
    keys = {1024: 2, 1025: 2, 2048: 4326, 4099: 9001, 4096: 5773}
    write_tiff(TMP / "geo.tif", G.astype("f8"), (d, d), (0, 0, 0, 8.0, 47.1, 0), keys, comp=8, pred=3)
    g = grids.read(TMP / "geo.tif")
    check("degrees declared as UTM meters are refused", raises(GridError, grids.declare_crs, g, "EPSG:32632"))
    np.savetxt(TMP / "deg.asc", G, header=f"ncols 121\nnrows 121\nxllcenter 8.0\nyllcenter 47.0\ncellsize {d!r}", comments="", fmt="%.3f")
    h = grids.read(TMP / "deg.asc")
    check("an ASCII grid with no CRS is unknown, and said to look like degrees", "look like degrees" in (raises(Unknown, grids.declare_crs, h) or ""))
    check("that grid declared local meters is refused", raises(GridError, grids.declare_crs, grids.read(TMP / "deg.asc"), "local-m"))
    m = Grid(G, 500000, 5200000, 30, 30)
    check("a metric grid declared geographic is refused", raises(GridError, grids.declare_crs, m, "EPSG:4326"))
    ok = Grid(G * 0.001, 0, 60, 0.5, 0.5)
    check("control: a small local metric grid is accepted as local", grids.declare_crs(ok, "local-m", "m").crs["kind"] == "local")
    check("a grid without a vertical unit is refused", raises(Unknown, terrain.to_local, grids.declare_crs(Grid(G, 8.0, 47.1, d, d), "EPSG:4326")))
    check("a grid without a vertical datum is refused", raises(Unknown, terrain.to_local, grids.declare_crs(Grid(G, 8.0, 47.1, d, d), "EPSG:4326", "m")))
    # geographic to local ENU: positions by an independent Newton solve on ECEF
    o = {"lat": 47.05, "lon": 8.05, "height": 800.0}
    hf = terrain.to_local(grids.read(TMP / "geo.tif"), origin=o, spacing=60.0)

    def solve(x, y):
        p = np.array([47.05, 8.05])
        for _ in range(20):
            r = geo.ecef_to_enu(geo.geodetic_to_ecef(p[0], p[1], 800.0), 47.05, 8.05, 800.0)[:2] - (x, y)
            J = np.column_stack([(geo.ecef_to_enu(geo.geodetic_to_ecef(p[0] + a, p[1] + b, 800.0), 47.05, 8.05, 800.0)[:2] - geo.ecef_to_enu(geo.geodetic_to_ecef(p[0] - a, p[1] - b, 800.0), 47.05, 8.05, 800.0)[:2]) / 2e-6 for a, b in ((1e-6, 0), (0, 1e-6))])
            p = p - np.linalg.solve(J, r)
        return p
    rng = np.random.default_rng(3)
    ny, nx = hf.shape
    worst = 0
    for j, i in zip(rng.integers(0, ny, 60), rng.integers(0, nx, 60)):
        la, lo = solve(hf.xs()[i], hf.ys()[j])
        worst = max(worst, abs(hf.z[j, i] + 800 - f(la, lo)))
    check("geographic posts land where an independent solve says", worst < 0.05, f"worst height difference {worst:.4f} m over 60 posts (bilinear error of a 90 m grid included)")
    ex = hf.extent()
    R = geo.prime_vertical(47.05) * math.cos(math.radians(47.05)) * math.radians(120 * d)
    check("extent is meters, narrower east-west than north-south", abs((ex[2] - ex[0]) - R) < 130 and (ex[2] - ex[0]) < 0.75 * (ex[3] - ex[1]), [round(v, 1) for v in ex])
    check("origin, datums, source extent and spacing are kept", hf.meta["origin"]["lat"] == 47.05 and hf.meta["origin"]["vertical_datum"] == "EGM96" and abs(hf.meta["source_spacing"][0] - d) < 1e-15 and hf.meta["local_crs"]["kind"] == "enu_tangent")
    u = terrain.to_local(grids.read(TMP / "geo.tif"), origin=o, spacing=60.0, frame="utm")
    c = math.radians(u.meta["local_crs"]["convergence_deg"])
    k = u.meta["local_crs"]["scale"]
    x, y = 2000.0, -1500.0
    la, lo = solve(x, y)
    q = geo.utm_forward(la, lo, u.meta["local_crs"]["zone"], "N")
    xu, yu = float(q["easting"]) - u.meta["local_crs"]["false_origin"][0], float(q["northing"]) - u.meta["local_crs"]["false_origin"][1]
    za, zb = float(hf.at(x, y)), float(u.at(xu, yu))
    check("ENU and UTM frames give the same ground at the same place", abs(za - zb) < 0.1 and abs(math.hypot(xu, yu) / math.hypot(x, y) / (k / (1 + 800 / geo.A)) - 1) < 1e-5, f"{za:.2f} and {zb:.2f} m; grid distance is ENU distance x scale / (1 + h/R) within 1e-5; {math.hypot(xu - x, yu - y):.1f} m apart in grid coordinates")
    ft = grids.declare_crs(Grid(G / 0.3048, 8.0, 47.1, d, d), "EPSG:4326", "ft", "EGM96")
    hf2 = terrain.to_local(ft, origin=o, spacing=60.0)
    check("feet become meters", np.nanmax(np.abs(hf2.z - hf.z)) < 1e-6)
    cv = terrain.to_local(grids.read(TMP / "geo.tif"), origin=o, spacing=60.0, curvature="include")
    dd = hf.z - cv.z
    r2 = (hf.xs()[0] ** 2 + hf.ys()[0] ** 2) / 2 / geo.meridian_radius(47)
    check("curvature is included only when asked for", abs(dd[0, 0] - r2) < 0.02 * r2 and abs(hf.meta["max_curvature_drop_m"] - dd.max()) < 1e-6, f"corner drop {dd[0, 0]:.3f} m, sphere estimate {r2:.3f} m")


# ----------------------------------------------------------------------------- terrain

def test_terrain():
    y, x = np.mgrid[0:33, 0:33] * 2.0
    plane = Heightfield(10 + 0.3 * x - 0.2 * y, (0, 0), (2, 2))
    s, gx, gy = terrain.slope_aspect(plane)
    want = math.degrees(math.atan(math.hypot(0.3, 0.2)))
    check("slope of a plane, borders included", np.abs(s - want).max() < 1e-9, f"{want:.4f} deg")
    for az, al in ((315, 45), (90, 30), (200, 70)):
        sun = np.array([math.sin(math.radians(az)) * math.cos(math.radians(al)), math.cos(math.radians(az)) * math.cos(math.radians(al)), math.sin(math.radians(al))])
        n = np.array([-0.3, 0.2, 1])
        e = np.abs(terrain.hillshade(plane, az, al) - max(0, n @ sun / np.linalg.norm(n))).max()
        if e > 1e-12:
            break
    check("hillshade is the cosine to the sun", e < 1e-12)
    ridge = Heightfield(np.where(x < 32, x, 64 - x), (0, 0), (2, 2))
    w = terrain.hillshade(ridge, 270, 45)
    check("a west sun lights the west side", w[16, 4] > w[16, 28] + 0.5, f"{w[16, 4]:.2f} and {w[16, 28]:.2f}")
    r = terrain.resample(plane, 1.3)
    X, Y = np.meshgrid(r.xs(), r.ys())
    check("resampling keeps a plane exactly", np.abs(r.z - (10 + 0.3 * X - 0.2 * Y)).max() < 1e-9)
    check("heights on the triangles are exact for a plane", abs(float(plane.at(13.37, 41.1)) - (10 + 0.3 * 13.37 - 0.2 * 41.1)) < 1e-12 and np.isnan(plane.at(-1.0, 5.0)))
    z = plane.z.copy()
    z[5, 6] = np.nan
    z[20:23, 10:14] = np.nan
    check("nodata policy fail refuses", raises(GridError, terrain.apply_nodata, z, "fail"))
    h, rec = terrain.apply_nodata(z, "hole")
    V, F = terrain.grid_mesh(Heightfield(h, (0, 0), (2, 2)))
    check("policy hole leaves holes, not spikes", rec["nodata_posts"] == 13 and np.isfinite(V).all() and len(F) == 2 * 32 * 32 - 6 - 38, f"{len(F)} triangles; one post takes 6, a 3 x 4 block takes 38")
    f, rec = terrain.apply_nodata(z, "fill", "linear", spacing=(2, 2))
    check("policy fill interpolates and records what it invented", np.abs(f - plane.z).max() < 1e-9 and rec["fabricated"] and rec["filled_posts"] == 13 and rec["farthest_source_m"] == 4.0, {k: rec[k] for k in ("filled_posts", "farthest_source_m", "method")})
    check("fill without a method is refused", raises(GridError, terrain.apply_nodata, z, "fill") and raises(GridError, terrain.apply_nodata, z, "fill", "constant"))
    p = Grid(z, 0, 64, 2, 2)
    check("a hole is not smeared by sampling", np.isnan(p.sample(12.5, 54.5)) and np.isfinite(p.sample(40.5, 54.5)))
    # seeded terrain
    a = terrain.generate("hills", (65, 65), 2.0, 11)
    b = terrain.generate("hills", (65, 65), 2.0, 11)
    c = terrain.generate("hills", (65, 65), 2.0, 12)
    code = "import sys,hashlib;sys.path.insert(0,sys.argv[1]);from tk import terrain;print(hashlib.sha256(terrain.generate('hills',(65,65),2.0,11).z.tobytes()).hexdigest())"
    import hashlib
    other = subprocess.run([sys.executable, "-c", code, str(HERE)], capture_output=True, text=True).stdout.strip()
    check("same seed, same bytes, another process too; another seed differs", np.array_equal(a.z, b.z) and other == hashlib.sha256(a.z.tobytes()).hexdigest() and not np.allclose(a.z, c.z))
    w = terrain.generate("hills", (33, 65), 2.0, 11, origin=(-64, -64))
    e = terrain.generate("hills", (33, 65), 2.0, 11, origin=(0, -64))
    check("tiles generated apart meet exactly", np.array_equal(w.z[:, -1], e.z[:, 0]) and np.array_equal(np.hstack([w.z, e.z[:, 1:]]), a.z))
    ex = terrain.exaggerate(terrain.exaggerate(a, 2.0), 1.5)
    ex.save(TMP / "ex.npy")
    back = Heightfield.load(TMP / "ex.npy")
    check("vertical exaggeration multiplies and travels in the sidecar", np.allclose(back.z, a.z * 3) and back.meta["vertical_exaggeration"] == 3.0 and json.loads((TMP / "ex.json").read_text())["vertical_exaggeration"] == 3.0)
    (TMP / "ex.npy").write_bytes((TMP / "ex.npy").read_bytes()[:-8] + b"\0" * 8)
    check("a heightfield that no longer matches its hash is refused", raises(GridError, Heightfield.load, TMP / "ex.npy"))


def test_tiles():
    hf = terrain.generate("ridge", (65, 65), 1.0, 5, scale=20, amplitude=9)
    ts = terrain.split_tiles(hf, 32)
    check("tiles share their edge posts", len(ts) == 4 and np.array_equal(ts[0]["hf"].z[:, -1], ts[1]["hf"].z[:, 0]) and np.array_equal(ts[0]["hf"].z[-1], ts[2]["hf"].z[0]))
    A, B = ts[0]["hf"], ts[1]["hf"]
    edge = A.z[:, -1]
    m0 = terrain.measure_seam(terrain.grid_mesh(A, 1), terrain.grid_mesh(B, 1), 0, A.extent()[2])
    check("control: equal LOD has no crack", m0["gap_m"] == 0 and m0["t_junctions"] == 0)
    for step in (2, 4):
        coarse = np.interp(np.arange(33), np.arange(0, 33, step), edge[::step])
        want = np.abs(edge - coarse).max()
        m = terrain.measure_seam(terrain.grid_mesh(A, 1), terrain.grid_mesh(B, step), 0, A.extent()[2])
        check(f"crack between LOD 1 and {step} is measured", abs(m["gap_m"] - want) < 1e-9 and m["open_m"] == m["gap_m"] and m["t_junctions"] == 33 - len(edge[::step]), f"{m['gap_m']:.4f} m, {m['t_junctions']} T-junctions")
        Va, Fa = terrain.grid_mesh(A, 1, {"east": step})
        m = terrain.measure_seam((Va, Fa), terrain.grid_mesh(B, step), 0, A.extent()[2])
        T = Va[Fa]
        u, v = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        ar = (u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) / 2
        check(f"stitched edge, LOD 1 to {step}", m["gap_m"] == 0 and m["t_junctions"] == 0 and ar.min() > 0 and abs(ar.sum() - 32 * 32) < 1e-9, f"gap {m['gap_m']} m, smallest plan triangle {ar.min():.3f} m2, total plan area {ar.sum():.6f} m2")
    deep = terrain.measure_seam(terrain.grid_mesh(A, 1, skirt=5.0), terrain.grid_mesh(B, 4, skirt=5.0), 0, A.extent()[2])
    thin = terrain.measure_seam(terrain.grid_mesh(A, 1, skirt=0.01), terrain.grid_mesh(B, 4, skirt=0.01), 0, A.extent()[2])
    check("a deep skirt hides the crack, a shallow one does not", deep["gap_m"] > 0 and deep["open_m"] == 0 and abs(thin["open_m"] - (thin["gap_m"] - 0.01)) < 1e-9, f"open {deep['open_m']} and {thin['open_m']:.4f} m")
    bent = B.z.copy()
    bent[10, 0] += 0.02
    m = terrain.measure_seam(terrain.grid_mesh(A), terrain.grid_mesh(Heightfield(bent, B.origin, B.spacing)), 0, A.extent()[2])
    check("a 2 cm seam step is measured", abs(m["gap_m"] - 0.02) < 1e-9, f"{m['gap_m']:.4f} m at {m['worst_at']}")
    c = terrain.Heightfield(hf.z[::4, ::4], hf.origin, (4, 4))
    X, Y = np.meshgrid(hf.xs(), hf.ys())
    check("LOD error is the largest vertical distance", abs(terrain.lod_error(hf, 4) - np.abs(c.at(X, Y) - hf.z).max()) < 1e-9 and terrain.lod_error(hf, 1) < 1e-9, f"{terrain.lod_error(hf, 4):.3f} m")
    hf.save(TMP / "r.npy")
    r = [cli("tiles", TMP / "r.npy", "--cells", 16, "--lod", "1,2,4", "--join", j, "--skirt", 6, "--out", TMP / f"tiles_{j}")[0] for j in ("none", "stitch", "skirt")]
    check("tiles command: none fails, stitch and skirt pass", r == [1, 0, 0], r)


# ----------------------------------------------------------------------------- printable solids

def test_print():
    y, x = np.mgrid[0:41, 0:61] * 10.0
    hf = Heightfield(50 + 0.1 * x + 0.2 * y, (0, 0), (10, 10), {"crs": {"kind": "projected", "epsg": 32632}, "origin": {"lat": 47.0, "lon": 8.0}})
    asm = solid.print_tiles(hf, TMP / "plane", "plane", 5000, (200, 200), base_mm=3.0, exaggeration=2.0, rights={"license": "test", "attribution": "nobody"})
    rec = asm["records"][0]
    L, W = 600 / 5, 400 / 5
    vol = L * W * 3 + (0.1 * 600 / 2 + 0.2 * 400 / 2) / 5 * 2 * L * W
    V, F = solid.read_stl(TMP / "plane" / rec["file"])
    T = V[F]
    got = (T[:, 0] * np.cross(T[:, 1], T[:, 2])).sum() / 6
    check("tilted plane prints at the right size and volume", np.abs(np.ptp(V, axis=0) - [L, W, 3 + (60 + 80) / 5 * 2]).max() < 1e-4 and abs(got / vol - 1) < 1e-6, f"{np.ptp(V, axis=0).round(3).tolist()} mm, {got:.1f} mm3, closed form {vol:.1f}")
    rep = solid.check_tiles(TMP / "plane", "plane")
    check("its check passes", rep["status"] == "PASS", [c for c in rep["checks"] if c["status"] != "PASS"])
    check("the sidecar carries units, scale, both exaggerations, georeference and rights", rec["units"] == "mm" and rec["scale_denominator"] == 5000 and rec["vertical_exaggeration_print"] == 2.0 and rec["vertical_exaggeration_source"] == 1.0 and rec["georeference"]["crs"]["epsg"] == 32632 and rec["rights"]["license"] == "test")
    hills = terrain.generate("hills", (45, 41), 10.0, 7, scale=150, amplitude=60)
    asm = solid.print_tiles(hills, TMP / "hills", "hills", 4000, (60, 60), base_mm=4.0)
    rep = solid.check_tiles(TMP / "hills", "hills")
    (OUT / "print_check.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
    gates = [c for c in rep["checks"] if "meshgate" in c["name"]]
    check("a hill on a 60 mm bed: 2 x 2 tiles, slots, every check passes", (asm["columns"], asm["rows"]) == (2, 2) and rep["status"] == "PASS" and len(gates) == 4, f"{len(rep['checks'])} checks, {[c for c in rep['checks'] if c['status'] != 'PASS'][:2]}")
    k = asm["key"]
    check("the joining key fits both slots with its clearance", abs(k["size_mm"][0] - (2 * k["slot_mm"]["depth"] - 0.4)) < 1e-9 and abs(k["size_mm"][1] - (k["slot_mm"]["width"] - 0.4)) < 1e-9 and abs(k["size_mm"][2] - 1.8) < 1e-9 and k["count"] == 4, k["size_mm"])
    flat = Heightfield(np.zeros((45, 41)), spacing=(10, 10))
    solid.print_tiles(flat, TMP / "flat", "flat", 4000, (60, 60), base_mm=4.0)
    fr = solid.check_tiles(TMP / "flat", "flat")
    th = [c["measured_mm"] for c in fr["checks"] if "thickness" in c["name"]]
    vol = [c["measured_mm3"] for c in fr["checks"] if c["name"].endswith("volume")]
    sl = [json.loads(p.read_text()) for p in sorted((TMP / "flat").glob("flat_c*_r*.json"))]
    want = [s["size_mm"][0] * s["size_mm"][1] * 4 for s in sl]
    cut = [w - v for w, v in zip(want, vol)]
    k = asm["key"]["slot_mm"]
    check("a flat block is 4 mm thick, 2 mm at the slots, and each slot removes its own volume", np.abs(np.array(th) - 2.0).max() < 1e-5 and np.abs(np.array(cut) - 2 * 7.5 * 5.0 * 2.0).max() < 1e-2, f"thickness {sorted(set(np.round(th, 4).tolist()))}, removed {np.round(cut, 2).tolist()} mm3 (two slots of {k['width']} x {k['depth']} x {k['height']} mm)")
    # planted defects in the written files
    base = TMP / "hills"

    def broken(fn):
        d = TMP / "broken"
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(base, d)
        fn(d)
        r = solid.check_tiles(d, "hills")
        return r["status"], [c["name"] for c in r["checks"] if c["status"] != "PASS"]

    def edit(d, f, resign=True):
        p = d / "hills_c0_r0.stl"
        raw = bytearray(p.read_bytes())
        raw = f(raw)
        p.write_bytes(bytes(raw))
        if resign:
            s = json.loads(p.with_suffix(".json").read_text())
            s["sha256"] = terrain.sha256(p)
            p.with_suffix(".json").write_text(json.dumps(s))

    def drop_face(raw):
        n = struct.unpack_from("<I", raw, 80)[0]
        raw = raw[:84 + 50 * (n - 1)]
        raw[80:84] = struct.pack("<I", n - 1)
        return raw

    def flip(raw):
        o = 84 + 50 * 10 + 12
        raw[o:o + 12], raw[o + 12:o + 24] = raw[o + 12:o + 24], raw[o:o + 12]
        return raw

    def move(sel, dz, dx=0.0):
        def f(raw):
            n = struct.unpack_from("<I", raw, 80)[0]
            a = np.frombuffer(bytes(raw[84:]), np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), n).copy()
            V = a["v"].reshape(-1, 3)
            k = sel(V)
            V[k, 2] += dz
            V[k, 0] += dx
            a["v"] = V.reshape(-1, 3, 3)
            return bytearray(bytes(raw[:84]) + a.tobytes())
        return f
    east = lambda V: (np.abs(V[:, 0] - V[:, 0].max()) < 1e-3) & (V[:, 2] > 4) & (np.abs(V[:, 1] - 10) < 1e-3)
    mid = lambda V: (np.abs(V[:, 0] - 25) < 1e-3) & (np.abs(V[:, 1] - 25) < 1e-3) & (V[:, 2] > 4)

    def units(d):
        p = d / "hills_c0_r0.json"
        s = json.loads(p.read_text())
        s["units"] = "m"
        p.write_text(json.dumps(s))
    plan = {"missing triangle": (lambda d: edit(d, drop_face), "watertight"), "flipped triangle": (lambda d: edit(d, flip), "watertight"), "no sidecar": (lambda d: (d / "hills_c0_r0.json").unlink(), "sidecar"),
            "sidecar with the wrong unit": (units, "sidecar"), "edited file, old hash": (lambda d: edit(d, move(mid, 0.5), False), "sidecar"), "joint face 0.3 mm off": (lambda d: edit(d, move(east, 0.3)), "joint"),
            "top pushed through the base": (lambda d: edit(d, move(mid, -30.0)), "thickness"), "shifted joint wall": (lambda d: edit(d, move(east, 0.0, 0.4)), "joint"), "missing tile file": (lambda d: (d / "hills_c1_r1.stl").unlink(), "file")}
    for name, (fn, where) in plan.items():
        st, bad = broken(fn)
        check(f"defect: {name}", st == "FAIL" and any(where in b for b in bad), bad[:3])
    check("a base under the minimum is refused", raises(GridError, solid.print_tiles, hills, TMP / "x", "x", 4000, base_mm=1.0))
    check("a slot that leaves too little is refused", raises(GridError, solid.print_tiles, hills, TMP / "x", "x", 4000, (80, 80), base_mm=3.0, slot_mm=(8, 6, 2)))
    z = hills.z.copy()
    z[3, 3] = np.nan
    check("nodata in a solid is refused", raises(GridError, solid.print_tiles, Heightfield(z, spacing=(10, 10)), TMP / "x", "x", 4000))
    check("a cell larger than the bed is refused", raises(GridError, solid.print_tiles, hills, TMP / "x", "x", 50))


def test_cli():
    rc = {"unknown CRS": cli("convert", TMP / "deg.asc", "--out", TMP / "o.npy")[0], "wrong CRS": cli("convert", TMP / "geo.tif", "--crs", "EPSG:32632", "--out", TMP / "o.npy")[0], "missing file": cli("info", TMP / "none.tif")[0],
          "bad flag": cli("convert", "--nope")[0], "no attribution": cli("convert", TMP / "geo.tif", "--spacing", 60, "--out", TMP / "o.npy")[0],
          "complete": cli("convert", TMP / "geo.tif", "--spacing", 60, "--license", "test data", "--attribution", "terrainkit test", "--out", TMP / "o.npy")[0]}
    check("exit codes", rc == {"unknown CRS": 2, "wrong CRS": 3, "missing file": 3, "bad flag": 3, "no attribution": 2, "complete": 0}, rc)


def picture():
    """Hillshade tinted by height, with the slope map beside it."""
    hf = terrain.generate("island", (385, 385), 1.0, 21, scale=90, amplitude=34, octaves=6)
    sh = terrain.hillshade(hf, 315, 42)[::-1]
    z = hf.z[::-1]
    stops = np.array([-9, 0.0, 1.2, 9, 22, 40])
    cols = np.array([[110, 150, 158], [196, 205, 178], [222, 208, 160], [142, 164, 104], [150, 134, 108], [238, 234, 226]], float)
    tint = np.stack([np.interp(z, stops, cols[:, k]) for k in range(3)], -1)
    img = tint * (0.38 + 0.78 * sh[..., None])
    sl = terrain.slope_aspect(hf)[0][::-1]
    g = np.stack([np.interp(sl, [0, 15, 30, 45, 60], c) for c in ([246, 226, 206, 150, 70], [240, 205, 140, 78, 40], [226, 160, 96, 60, 44])], -1)
    out = np.full((385, 385 * 2 + 12, 3), 250.0)
    out[:, :385], out[:, 397:] = img, g
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(OUT / "island.png", optimize=True)


def main():
    OUT.mkdir(exist_ok=True)
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    for t in (test_geodesy, test_readers, test_crs, test_terrain, test_tiles, test_print, test_cli):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(f"{t.__name__} ran to the end", False, f"{type(e).__name__}: {e}")
    picture()
    shutil.rmtree(TMP, ignore_errors=True)
    ok = all(c["pass"] for c in checks)
    (OUT / "result.json").write_text(json.dumps({"pass": ok, "checks": checks}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(c['pass'] for c in checks)}/{len(checks)} checks passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

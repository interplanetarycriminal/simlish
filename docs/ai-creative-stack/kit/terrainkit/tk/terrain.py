"""Metric heightfields: from grids, nodata policy, resampling, tiles, LOD, cracks, slope, hillshade and a seeded generator.

A Heightfield holds posts south first, the local x, y of its southwest post and its spacing in meters. The diagonal of
every cell runs southwest to northeast, and height queries use the same two triangles the mesh uses.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

from . import geodesy as geo
from .grids import Grid, GridError, Unknown


class Heightfield:
    def __init__(self, z, origin=(0.0, 0.0), spacing=(1.0, 1.0), meta=None):
        self.z = np.asarray(z, float)
        self.origin, self.spacing = (float(origin[0]), float(origin[1])), (float(spacing[0]), float(spacing[1]))
        self.meta = {"vertical_exaggeration": 1.0, **(meta or {})}
        if self.z.ndim != 2 or min(self.z.shape) < 2:
            raise GridError("a heightfield needs at least 2 x 2 posts")

    @property
    def shape(self):
        return self.z.shape

    def xs(self):
        return self.origin[0] + np.arange(self.shape[1]) * self.spacing[0]

    def ys(self):
        return self.origin[1] + np.arange(self.shape[0]) * self.spacing[1]

    def extent(self):
        return [self.xs()[0], self.ys()[0], self.xs()[-1], self.ys()[-1]]

    def at(self, x, y):
        """Height on the built triangles (diagonal southwest to northeast). NaN outside or over a hole."""
        ny, nx = self.shape
        u, v = (np.asarray(x, float) - self.origin[0]) / self.spacing[0], (np.asarray(y, float) - self.origin[1]) / self.spacing[1]
        eps = 1e-9 * max(nx, ny)
        ok = (u >= -eps) & (u <= nx - 1 + eps) & (v >= -eps) & (v <= ny - 1 + eps)
        u, v = np.clip(u, 0, nx - 1), np.clip(v, 0, ny - 1)
        i, j = np.minimum(u.astype(int), nx - 2), np.minimum(v.astype(int), ny - 2)
        a, b = u - i, v - j
        z00, z10, z01, z11 = self.z[j, i], self.z[j, i + 1], self.z[j + 1, i], self.z[j + 1, i + 1]
        lower = z00 + a * (z10 - z00) + b * (z11 - z10)     # below the diagonal: posts 00, 10, 11
        upper = z00 + b * (z01 - z00) + a * (z11 - z01)
        return np.where(ok, np.where(a >= b, lower, upper), np.nan)

    def save(self, path):
        path = Path(path)
        np.save(path, self.z.astype(np.float64))
        rec = {"tool": "terrainkit", "file": path.name, "sha256": sha256(path), "units": "m", "axes": "ENU", "row_order": "south_first",
               "southwest_post": list(self.origin), "spacing": list(self.spacing), "size": [self.shape[1], self.shape[0]], "format": "npy", **self.meta}
        path.with_suffix(".json").write_text(json.dumps(jsonable(rec), indent=2) + "\n", encoding="utf-8", newline="\n")
        return rec

    @classmethod
    def load(cls, path):
        path = Path(path)
        rec = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if sha256(path) != rec["sha256"]:
            raise GridError(f"{path.name} does not match the sha256 in its sidecar")
        keep = {k: v for k, v in rec.items() if k not in ("tool", "file", "sha256", "units", "axes", "row_order", "southwest_post", "spacing", "size", "format")}
        return cls(np.load(path, allow_pickle=False), rec["southwest_post"], rec["spacing"], keep)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return jsonable(x.tolist())
    if isinstance(x, (np.floating, float)):
        return float(x) if np.isfinite(x) else None
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


# ----------------------------------------------------------------------------- nodata

def apply_nodata(z, policy, method=None, value=None, spacing=(1.0, 1.0)):
    """Returns (z, record). fail raises, hole keeps NaN, fill replaces and records what it invented."""
    bad = ~np.isfinite(z)
    rec = {"policy": policy, "nodata_posts": int(bad.sum()), "total_posts": int(z.size)}
    if policy not in ("fail", "hole", "fill"):
        raise GridError(f"unknown nodata policy {policy!r}")
    if not bad.any():
        return z, rec
    if policy == "fail":
        j, i = np.argwhere(bad)[0]
        raise GridError(f"{int(bad.sum())} nodata posts (first at row {j}, column {i}) and the policy is fail")
    if policy == "hole":
        return z, rec
    if bad.all():
        raise GridError("every post is nodata; nothing to fill from")
    jj, ii = np.indices(z.shape)
    P = np.stack([ii * spacing[0], jj * spacing[1]], -1)
    out = z.copy()
    d, k = cKDTree(P[~bad]).query(P[bad])
    if method == "constant":
        if value is None or not np.isfinite(value):
            raise GridError("fill_method constant needs a fill_value")
        out[bad] = value
    elif method == "nearest":
        out[bad] = z[~bad][k]
    elif method == "linear":
        f = LinearNDInterpolator(P[~bad], z[~bad])(P[bad])
        out[bad] = np.where(np.isfinite(f), f, z[~bad][k])
        rec["outside_hull_used_nearest"] = int((~np.isfinite(f)).sum())
    else:
        raise GridError("policy fill needs fill_method nearest, linear or constant")
    rec.update(method=method, fill_value=value if method == "constant" else None, filled_posts=int(bad.sum()), farthest_source_m=float(d.max()),
               filled_rows_cols=[[int(a), int(b)] for a, b in np.argwhere(bad)[:200]], fabricated=True)
    return out, rec


# ----------------------------------------------------------------------------- grid to local metric heightfield

def to_local(grid, spacing=None, origin=None, frame=None, vertical_datum_required=True, curvature="omit", extent=None):
    """Grid to a Heightfield in local meters.

    geographic -> frame 'enu' (tangent at origin, default) or 'utm'. projected -> subtracts a false origin. local -> as is.
    origin: {'lat','lon','height'}; default the center post and a height of 0.
    curvature: omit keeps z = height - origin height; include adds the drop of the surface below the tangent plane.
    """
    if grid.vertical["to_m"] is None:
        raise Unknown("the vertical unit is not stated in the file and was not declared (--vertical-unit m, ft or usft)")
    vscale = grid.vertical["to_m"]
    w, s, e, n = grid.extent()
    kind = grid.crs["kind"]
    meta = {"crs": dict(grid.crs), "vertical": dict(grid.vertical), "source_extent": [w, s, e, n], "source_spacing": [grid.dx, grid.dy],
            "source_size": [grid.shape[1], grid.shape[0]], "source": dict(grid.source), "curvature": curvature if kind == "geographic" else "not applicable"}
    if kind == "geographic":
        if grid.crs.get("datum") != "WGS84":
            raise Unknown(f"the datum is {grid.crs.get('datum')}; terrainkit has WGS84 only and will not assume they agree")
        lat0 = origin["lat"] if origin else (s + n) / 2
        lon0 = origin["lon"] if origin else (w + e) / 2
        h0 = float(origin.get("height", 0.0)) if origin else 0.0
        frame = frame or "enu"
        m_lat, m_lon = geo.meters_per_degree(lat0)
        if frame == "enu":
            fwd = lambda la, lo: geo.geodetic_to_enu(la, lo, np.full(np.broadcast(la, lo).shape, h0), lat0, lon0, h0)[..., :2]
            inv = lambda x, y: geo.enu_ground(x, y, lat0, lon0, h0)[:2]
            meta["local_crs"] = {"kind": "enu_tangent"}
        elif frame == "utm":
            u0 = geo.utm_forward(lat0, lon0)
            zone, hemi = u0["zone"], u0["hemisphere"]
            fo = [float(u0["easting"]), float(u0["northing"])]

            def fwd(la, lo):
                u = geo.utm_forward(la, lo, zone, hemi)
                return np.stack([u["easting"] - fo[0], u["northing"] - fo[1]], -1)
            inv = lambda x, y: geo.utm_inverse(x + fo[0], y + fo[1], zone, hemi)
            meta["local_crs"] = {"kind": "utm", "zone": zone, "hemisphere": hemi, "false_origin": fo, "epsg": u0["epsg"],
                                 "convergence_deg": float(u0["convergence_deg"]), "scale": float(u0["scale"])}
        else:
            raise GridError(f"unknown frame {frame!r}")
        meta["origin"] = {"kind": "geographic", "crs": "EPSG:4326", "lat": lat0, "lon": lon0, "height": h0, "horizontal_datum": "WGS84", "vertical_datum": grid.vertical["datum"]}
        sp = spacing or (grid.dx * m_lon, grid.dy * m_lat)
        sp = (float(sp), float(sp)) if np.isscalar(sp) else (float(sp[0]), float(sp[1]))
        if extent is None:   # the largest local rectangle whose corners and edges stay inside the source
            t = np.linspace(0, 1, 65)
            ee, ne = fwd(s + t * (n - s), np.full(65, e)), fwd(np.full(65, n), w + t * (e - w))
            we, se = fwd(s + t * (n - s), np.full(65, w)), fwd(np.full(65, s), w + t * (e - w))
            extent = [we[:, 0].max(), se[:, 1].max(), ee[:, 0].min(), ne[:, 1].min()]
        x0, y0, x1, y1 = extent
        nx, ny = int(np.floor((x1 - x0) / sp[0] + 1e-9)) + 1, int(np.floor((y1 - y0) / sp[1] + 1e-9)) + 1
        X, Y = np.meshgrid(x0 + np.arange(nx) * sp[0], y0 + np.arange(ny) * sp[1])
        la, lo = inv(X, Y)
        z = grid.sample(lo, la) * vscale - h0
        if frame == "enu":
            drop = geo.enu_ground(X, Y, lat0, lon0, h0)[2]
            meta["max_curvature_drop_m"] = float(-np.nanmin(drop))
            if curvature == "include":
                z = z + drop
        meta["meters_per_degree_at_origin"] = {"lat": float(m_lat), "lon": float(m_lon)}
        if grid.vertical["datum"] is None:
            if vertical_datum_required:
                raise Unknown("the vertical datum is not stated; declare it (--vertical-datum), for example EGM96")
        return Heightfield(z, (x0, y0), sp, meta)
    if kind not in ("projected", "local"):
        raise Unknown("coordinates are neither declared geographic nor metric")
    u = grid.crs.get("unit_m")
    if not u:
        raise Unknown("the horizontal unit is unknown")
    data = grid.data[::-1] * vscale
    h0 = float(origin.get("height", 0.0)) if origin else 0.0
    if kind == "projected":
        fo = origin.get("false_origin") if origin and origin.get("false_origin") else [(w + e) / 2 * u, (s + n) / 2 * u]
        zh = geo.utm_of_epsg(grid.crs["epsg"]) if grid.crs.get("epsg") else None
        if zh:
            la, lo = geo.utm_inverse(fo[0], fo[1], *zh)
            meta["origin"] = {"kind": "geographic", "crs": "EPSG:4326", "lat": float(la), "lon": float(lo), "height": h0, "horizontal_datum": "WGS84", "vertical_datum": grid.vertical["datum"]}
            meta["local_crs"] = {"kind": "utm", "zone": zh[0], "hemisphere": zh[1], "false_origin": [float(v) for v in fo], "epsg": grid.crs["epsg"]}
        if grid.vertical["datum"] is None and vertical_datum_required:
            raise Unknown("the vertical datum is not stated; declare it (--vertical-datum), for example EGM96")
    else:
        fo = [0.0, 0.0]
    hf = Heightfield(data - h0, (w * u - fo[0], s * u - fo[1]), (grid.dx * u, grid.dy * u), meta)
    return resample(hf, spacing) if spacing else hf


def resample(hf, spacing, method="bilinear"):
    """New post spacing over the same extent (cut to whole cells). average takes the mean of the posts a cell covers."""
    sp = (float(spacing),) * 2 if np.isscalar(spacing) else tuple(map(float, spacing))
    x0, y0, x1, y1 = hf.extent()
    nx, ny = int(np.floor((x1 - x0) / sp[0] + 1e-9)) + 1, int(np.floor((y1 - y0) / sp[1] + 1e-9)) + 1
    if nx < 2 or ny < 2:
        raise GridError(f"spacing {sp} is larger than the terrain")
    meta = {**hf.meta, "resampled": {"from": list(hf.spacing), "to": list(sp), "method": method}}
    X, Y = np.meshgrid(x0 + np.arange(nx) * sp[0], y0 + np.arange(ny) * sp[1])
    if method == "bilinear":
        g = Grid(hf.z[::-1], x0, y1, *hf.spacing)
        return Heightfield(g.sample(X, Y), (x0, y0), sp, meta)
    if method != "average":
        raise GridError(f"unknown resampling {method!r}")
    ci = np.clip(np.round((hf.xs() - x0) / sp[0]).astype(int), 0, nx - 1)
    cj = np.clip(np.round((hf.ys() - y0) / sp[1]).astype(int), 0, ny - 1)
    J, I = np.meshgrid(cj, ci, indexing="ij")
    ok = np.isfinite(hf.z)
    tot, cnt = np.zeros((ny, nx)), np.zeros((ny, nx))
    np.add.at(tot, (J[ok], I[ok]), hf.z[ok])
    np.add.at(cnt, (J[ok], I[ok]), 1)
    return Heightfield(np.where(cnt > 0, tot / np.maximum(cnt, 1), np.nan), (x0, y0), sp, meta)


def exaggerate(hf, factor):
    if not (np.isfinite(factor) and factor > 0):
        raise GridError("vertical exaggeration must be positive")
    return Heightfield(hf.z * factor, hf.origin, hf.spacing, {**hf.meta, "vertical_exaggeration": hf.meta.get("vertical_exaggeration", 1.0) * factor})


# ----------------------------------------------------------------------------- shading

def slope_aspect(hf):
    """Horn (1981) on the 3 x 3 neighborhood with metric spacing. Slope in degrees, gradient per axis."""
    p = np.pad(hf.z, 1, mode="reflect", reflect_type="odd")
    dx, dy = hf.spacing
    gx = ((p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])) / (8 * dx)
    gy = ((p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])) / (8 * dy)
    return np.degrees(np.arctan(np.hypot(gx, gy))), gx, gy


def hillshade(hf, azimuth=315.0, altitude=45.0):
    """Cosine of the angle between the surface normal and the sun. Azimuth clockwise from north."""
    _, gx, gy = slope_aspect(hf)
    az, al = np.radians(azimuth), np.radians(altitude)
    sun = np.array([np.sin(az) * np.cos(al), np.cos(az) * np.cos(al), np.sin(al)])
    return np.clip((-gx * sun[0] - gy * sun[1] + sun[2]) / np.sqrt(1 + gx * gx + gy * gy), 0, 1)


# ----------------------------------------------------------------------------- tiles, LOD and cracks

def split_tiles(hf, cells):
    """Tiles of cells x cells that share their edge posts. The last row and column may be smaller."""
    ny, nx = hf.shape
    out = []
    for tj, j in enumerate(range(0, ny - 1, cells)):
        for ti, i in enumerate(range(0, nx - 1, cells)):
            z = hf.z[j:min(j + cells, ny - 1) + 1, i:min(i + cells, nx - 1) + 1]
            o = (hf.origin[0] + i * hf.spacing[0], hf.origin[1] + j * hf.spacing[1])
            out.append({"id": f"t{ti}_{tj}", "col": ti, "row": tj, "hf": Heightfield(z.copy(), o, hf.spacing, hf.meta)})
    return out


def grid_mesh(hf, step=1, stitch=None, skirt=0.0):
    """Triangles of a tile at a LOD step. stitch: {'east': step, ...} snaps that edge to a neighbor's coarser posts.
    skirt: depth of a vertical wall hung from the border. Cells touching a nodata post are left out."""
    ny, nx = hf.shape
    if (nx - 1) % step or (ny - 1) % step:
        raise GridError(f"LOD step {step} does not divide a tile of {nx - 1} x {ny - 1} cells")
    I, J = np.arange(0, nx, step), np.arange(0, ny, step)
    X, Y = np.meshgrid(hf.xs()[I], hf.ys()[J])
    V = np.stack([X, Y, hf.z[np.ix_(J, I)]], -1).reshape(-1, 3)
    w, h = len(I), len(J)
    remap = np.arange(w * h)
    idx = remap.reshape(h, w)
    for edge, coarse in (stitch or {}).items():
        if coarse <= step:
            continue
        if coarse % step:
            raise GridError("stitching needs the coarse step to be a multiple of the fine step")
        k = coarse // step
        line = {"west": idx[:, 0], "east": idx[:, -1], "south": idx[0], "north": idx[-1]}[edge]
        n = len(line)
        # collapse each in-between post onto the nearer coarse post, so the border is exactly the coarse polyline
        to = np.minimum(np.round(np.arange(n) / k).astype(int) * k, (n - 1) // k * k)
        remap[line] = line[to]
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    ok = np.isfinite(V[:, 2])
    F = F[ok[F].all(1)]
    F = remap[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    if skirt > 0:
        E, n = [], len(V)
        for line in (idx[0], idx[:, -1], idx[-1][::-1], idx[:, 0][::-1]):   # counter-clockwise around the tile
            ring = remap[line]
            keep = np.concatenate([[True], ring[1:] != ring[:-1]])
            ring = ring[keep]
            ok2 = ok[ring[:-1]] & ok[ring[1:]]
            E.append(np.stack([ring[:-1], ring[1:]], 1)[ok2])
        E = np.concatenate(E)
        low = np.where(ok[:, None], V - np.array([0, 0, skirt]), 0.0)
        V = np.concatenate([np.where(ok[:, None], V, 0.0), low])
        F = np.concatenate([F, np.stack([E[:, 0], E[:, 0] + n, E[:, 1] + n], 1), np.stack([E[:, 0], E[:, 1] + n, E[:, 1]], 1)])
    used = np.unique(F)
    back = np.full(len(V), -1)
    back[used] = np.arange(len(used))
    return V[used], back[F]


def lod_error(hf, step):
    """Largest vertical distance between the full posts and the LOD surface."""
    ny, nx = hf.shape
    I, J = np.arange(0, nx, step), np.arange(0, ny, step)
    c = Heightfield(hf.z[np.ix_(J, I)], hf.origin, (hf.spacing[0] * step, hf.spacing[1] * step))
    X, Y = np.meshgrid(hf.xs(), hf.ys())
    d = np.abs(c.at(X, Y) - hf.z)
    return float(np.nanmax(d)) if np.isfinite(d).any() else None


def border_profile(V, F, axis, value, tol=1e-6):
    """Upper polyline of a mesh on the vertical plane axis = value: sorted (s, z), from triangle edges lying on the plane."""
    on = np.abs(V[:, axis] - value) < tol
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.unique(np.sort(E[on[E].all(1)], 1), axis=0)
    s = V[:, 1 - axis]
    E = E[np.abs(s[E[:, 0]] - s[E[:, 1]]) > tol]        # horizontal pieces only, not skirt verticals
    return np.stack([s[E], V[E, 2]], -1)                 # (edges, 2, (s, z))


def _envelope(seg, at, top):
    """Highest (or lowest) segment value at each s. NaN where no segment covers s."""
    out = np.full(len(at), -np.inf if top else np.inf)
    for (s0, z0), (s1, z1) in seg:
        if s0 > s1:
            s0, z0, s1, z1 = s1, z1, s0, z0
        m = (at >= s0 - 1e-9) & (at <= s1 + 1e-9)
        z = z0 + (z1 - z0) * np.clip((at[m] - s0) / (s1 - s0), 0, 1)
        out[m] = np.maximum(out[m], z) if top else np.minimum(out[m], z)
    return np.where(np.isfinite(out), out, np.nan)


def measure_seam(A, B, axis, value):
    """Crack between two tile meshes on a shared border plane. Piecewise linear, so checking every break point is exact.

    gap_m: largest height difference of the two top polylines. t_junctions: top posts of one side that the other lacks.
    open_m: largest part of that gap no skirt covers (0 when skirts hide it)."""
    pa, pb = border_profile(*A, axis, value), border_profile(*B, axis, value)
    if not len(pa) or not len(pb):
        return {"gap_m": None, "open_m": None, "t_junctions": None, "reason": "no border edge on that plane"}
    at = np.unique(np.round(np.concatenate([pa[..., 0].ravel(), pb[..., 0].ravel()]), 9))
    ta, tb = _envelope(pa, at, True), _envelope(pb, at, True)
    la, lb = _envelope(pa, at, False), _envelope(pb, at, False)
    if np.isnan(ta).any() or np.isnan(tb).any():
        return {"gap_m": None, "open_m": None, "t_junctions": None, "reason": "one side does not cover the whole border"}
    gap = np.abs(ta - tb)
    # the higher side leaves an opening between the two tops unless its own skirt reaches below the lower top
    open_ = np.where(ta > tb, np.maximum(np.where(la < ta - 1e-12, la, ta) - tb, 0), np.maximum(np.where(lb < tb - 1e-12, lb, tb) - ta, 0))
    post = lambda p, top: {round(float(s), 6) for s, z in p.reshape(-1, 2) if z >= _envelope(p, np.array([s]), True)[0] - 1e-9}
    tj = post(pa, ta) ^ post(pb, tb)
    k = int(gap.argmax())
    return {"gap_m": float(gap.max()), "open_m": float(open_.max()), "t_junctions": len(tj), "worst_at": float(at[k]), "posts_checked": int(len(at))}


# ----------------------------------------------------------------------------- seeded generator

def _hash(ix, iy, seed):
    """64-bit integer mix (splitmix style). Integer arithmetic only, so every machine agrees."""
    with np.errstate(over="ignore"):
        h = (ix.astype(np.int64).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)) ^ (iy.astype(np.int64).astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F)) ^ np.uint64(seed & 0xFFFFFFFFFFFFFFFF)
        for m, s in ((0xBF58476D1CE4E5B9, 30), (0x94D049BB133111EB, 27)):
            h = (h ^ (h >> np.uint64(s))) * np.uint64(m)
        return h ^ (h >> np.uint64(31))


GRADS = np.array([[1, 0], [-1, 0], [0, 1], [0, -1], [0.75, 0.75], [-0.75, 0.75], [0.75, -0.75], [-0.75, -0.75]])


def gradient_noise(x, y, seed):
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    u, v = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)

    def corner(cx, cy):
        g = GRADS[(_hash(ix + cx, iy + cy, seed) % np.uint64(8)).astype(int)]
        return g[..., 0] * (fx - cx) + g[..., 1] * (fy - cy)
    lo = corner(0, 0) + u * (corner(1, 0) - corner(0, 0))
    hi = corner(0, 1) + u * (corner(1, 1) - corner(0, 1))
    return lo + v * (hi - lo)


def smooth(a, b, x):
    """Smoothstep from 0 at a to 1 at b."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def procedural(kind, x, y, seed, scale=40.0, amplitude=8.0, octaves=5):
    """Height at world x, y. A pure function of position and seed, so tiles evaluated apart meet exactly."""
    if kind not in ("hills", "ridge", "island"):
        raise GridError(f"unknown terrain kind {kind!r}; use hills, ridge or island")
    x, y = np.asarray(x, float), np.asarray(y, float)
    wx = x / scale + 0.35 * gradient_noise(x / scale * 0.7 + 11.5, y / scale * 0.7, seed + 101)
    wy = y / scale + 0.35 * gradient_noise(x / scale * 0.7, y / scale * 0.7 + 7.25, seed + 102)
    z, amp, f = np.zeros(np.broadcast(x, y).shape), 1.0, 1.0
    for o in range(octaves):
        n = gradient_noise(wx * f, wy * f, seed + o)
        z = z + amp * ((1 - np.abs(n) * 2) - 0.5 if kind == "ridge" else n)
        amp, f = amp * 0.5, f * 2
    z = z * amplitude
    if kind == "island":
        r2 = (x * x + y * y) / (4 * scale * scale)
        z = (z + amplitude) * np.maximum(1 - r2, 0) ** 2 - 0.25 * amplitude * np.minimum(r2, 1.0)
    return z


def generate(kind, size, spacing, seed, origin=None, **kw):
    nx, ny = size
    sp = (float(spacing),) * 2 if np.isscalar(spacing) else tuple(spacing)
    o = origin or (-(nx - 1) * sp[0] / 2, -(ny - 1) * sp[1] / 2)
    X, Y = np.meshgrid(o[0] + np.arange(nx) * sp[0], o[1] + np.arange(ny) * sp[1])
    return Heightfield(procedural(kind, X, Y, seed, **kw), o, sp, {"procedural": {"kind": kind, "seed": seed, **kw}, "origin": {"kind": "fictional"}})

#!/usr/bin/env python3
"""meshgate: a numeric gate for triangle meshes and Blender builds, with a JSON evidence report.

  python meshgate.py check MESH --spec spec.json --out report.json [--runtime runtime.json] [--contact-sheet sheet.png]
  python meshgate.py probe --expect-version 5.2.2 --out runtime.json [--gpu-probe]
  python meshgate.py blender-check BUILD.py|SCENE.blend --spec spec.json --out report.json [--work DIR]
  python meshgate.py contact-sheet MESH --out sheet.png [--spec spec.json] [--res 360] [--samples 16]

Eleven gates, each PASS, FAIL, UNKNOWN or N/A with method, threshold and evidence:
runtime, numeric_hygiene, dimensions, edge_incidence, winding, degeneracy, connectivity,
self_intersection, thickness_clearance, solid, delivery.

Overall: FAIL if a required gate fails, NEEDS_REVIEW if a required gate is UNKNOWN, PASS only when every
required gate is PASS or N/A. Visual acceptance is a separate human gate and is always "pending" here.
Exit codes: 0 PASS, 1 FAIL, 2 NEEDS_REVIEW, 3 input or usage error.

Inputs are read with trimesh (process=False) and never repaired, modified or written beside.
"""
from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import itertools
import json
import math
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import scipy
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

TOOL_VERSION = "1.0.0"
HERE = Path(__file__).resolve().parent
DRIVER = HERE / "meshgate_blender.py"
DEFAULT_BLENDER = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"

GATES = ("runtime", "numeric_hygiene", "dimensions", "edge_incidence", "winding", "degeneracy", "connectivity",
         "self_intersection", "thickness_clearance", "solid", "delivery")
PART_GATES = ("numeric_hygiene", "dimensions", "edge_incidence", "winding", "degeneracy", "connectivity",
              "self_intersection", "thickness_clearance", "solid")
ASSEMBLY_GATES = ("runtime", "dimensions", "connectivity", "thickness_clearance", "delivery")
DEFAULT_REQUIRED = [g for g in GATES if g != "runtime"]
PROFILES = ("closed", "open", "character")
FRAMES = ("world_aabb", "oriented")
FORMATS = {".glb": "glb", ".gltf": "gltf", ".ply": "ply", ".obj": "obj", ".stl": "stl"}
LEGACY_CHECKS = {"bounds": "dimensions", "closed_volume": "solid", "wall_thickness_and_clearance": "thickness_clearance",
                 "rig_and_deformation": "delivery", "target_import_and_playback": "delivery"}
NONMESH = ("profile 'nonmesh' is not a triangle mesh. Route Gaussian splats and point clouds to representation-specific "
           "checks (kit/splatview for splats, a point-cloud density and coverage check for scans); meshgate measures "
           "triangle meshes only.")
UP_TO_Y = {"+Y": np.eye(3), "+Z": np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])}  # (x,y,z) -> (x,z,-y)
STATUS_ORDER = {"FAIL": 3, "UNKNOWN": 2, "PASS": 1, "N/A": 0}
EXIT = {"PASS": 0, "FAIL": 1, "NEEDS_REVIEW": 2}
EXIT_USAGE = 3


class UsageError(Exception):
    """Bad input, bad spec or bad arguments: exit code 3."""


# ----------------------------------------------------------------------------- small helpers

def blender_path():
    return os.environ.get("BLENDER", DEFAULT_BLENDER)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def versions():
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "trimesh": trimesh.__version__}


def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return jsonable(x.tolist())
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        x = float(x)
        if not math.isfinite(x):
            return None
        return float(f"{x:.10g}")
    if isinstance(x, Path):
        return x.as_posix()
    return x


def _portable(x, base):
    """Paths inside the working directory are written relative to it, so reports carry no machine path."""
    if isinstance(x, dict):
        return {k: _portable(v, base) for k, v in x.items()}
    if isinstance(x, list):
        return [_portable(v, base) for v in x]
    if isinstance(x, str) and len(x) > 3 and x[1] == ":" and x[2] in "/\\":
        try:
            return Path(x).resolve().relative_to(base).as_posix()
        except (ValueError, OSError):
            return x
    return x


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = _portable(jsonable(obj), Path.cwd().resolve())
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def G(status, method, threshold=None, evidence=None):
    assert status in STATUS_ORDER, status
    return {"status": status, "method": method, "threshold": threshold or {}, "evidence": evidence or {}}


def worst(statuses):
    statuses = list(statuses)
    if not statuses:
        return "N/A"
    return max(statuses, key=lambda s: STATUS_ORDER[s])


def mm(x):
    return None if x is None else round(float(x) * 1000.0, 6)


def _unit(v):
    n = np.linalg.norm(v, axis=-1)
    return v / np.where(n == 0, 1.0, n)[..., None], n


def _dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def _div(a, b):
    b = np.asarray(b, float)
    return np.divide(a, b, out=np.zeros(np.broadcast(a, b).shape), where=b != 0)


# ----------------------------------------------------------------------------- spec

SPEC_DEFAULTS = {
    "asset_id": None, "metres_per_unit": None, "up_axis": None, "profile": "closed", "frame": "world_aabb",
    "bounds_m": None, "tolerance_abs_m": 1e-5, "tolerance_rel": 0.0,
    "weld_tolerance_m": None, "weld_tolerance_rel": 1e-6,
    "face_area_threshold_m2": None, "face_area_relative": 1e-10,
    "contact_tolerance_m": None, "contact_tolerance_rel": 1e-6,
    "expected_components": None, "allow_self_contact": False,
    "min_wall_m": None, "thickness_samples": 1500,
    "min_clearance_m": None, "allowed_contacts": [], "allowed_intersections": [],
    "expected_volume_m3": None, "volume_tolerance_rel": 0.01,
    "round_trip_tolerance_m": 1e-6, "round_trip_rel": 1e-5,
    "character": {}, "target_engine": None, "target_evidence": None, "target_playback_required": False,
    "required_checks": None, "parts": {}, "assembly": {}, "blender": {},
}
PART_KEYS = ("profile", "frame", "bounds_m", "tolerance_abs_m", "tolerance_rel", "weld_tolerance_m", "face_area_threshold_m2",
             "expected_components", "allow_self_contact", "min_wall_m", "thickness_samples", "expected_volume_m3",
             "volume_tolerance_rel")


def load_spec(spec):
    """Read and normalise a spec (path, dict or None). Accepts the V12 template's key names too."""
    path, raw = None, {}
    if isinstance(spec, (str, Path)):
        path = Path(spec)
        if not path.is_file():
            raise UsageError(f"spec not found: {path}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise UsageError(f"spec is not valid JSON: {e}")
    elif isinstance(spec, dict):
        raw = copy.deepcopy(spec)
    elif spec is not None:
        raise UsageError("spec must be a path or a dict")
    if not isinstance(raw, dict):
        raise UsageError("spec must be a JSON object")
    s = copy.deepcopy(SPEC_DEFAULTS)
    legacy = {"metres_per_export_unit": "metres_per_unit", "dimension_absolute_tolerance_m": "tolerance_abs_m",
              "expected_face_connected_components": "expected_components"}
    for k, v in raw.items():
        s[legacy.get(k, k)] = v
    if "expected_world_axis_aligned_bounds_m" in raw and not s.get("bounds_m"):
        s["bounds_m"] = raw["expected_world_axis_aligned_bounds_m"]
        s["frame"] = "world_aabb"
    if s["profile"] == "nonmesh" or any(isinstance(p, dict) and p.get("profile") == "nonmesh" for p in (s["parts"] or {}).values()):
        raise UsageError(NONMESH)
    if s["profile"] not in PROFILES:
        raise UsageError(f"unknown profile {s['profile']!r}; use one of {PROFILES} (or 'nonmesh', which is refused)")
    if s["frame"] not in FRAMES:
        raise UsageError(f"unknown frame {s['frame']!r}; use one of {FRAMES}")
    if s["metres_per_unit"] is not None:
        m = s["metres_per_unit"]
        if not isinstance(m, (int, float)) or not math.isfinite(m) or m <= 0:
            raise UsageError("metres_per_unit must be a positive finite number")
    if s["up_axis"] is not None and s["up_axis"] not in UP_TO_Y:
        raise UsageError(f"up_axis must be one of {list(UP_TO_Y)}")
    if not isinstance(s["parts"], dict):
        raise UsageError("parts must be an object keyed by part name")
    for name, p in s["parts"].items():
        if not isinstance(p, dict):
            raise UsageError(f"parts.{name} must be an object")
        if p.get("profile", s["profile"]) not in PROFILES:
            raise UsageError(f"parts.{name}.profile must be one of {PROFILES}")
        if p.get("frame", s["frame"]) not in FRAMES:
            raise UsageError(f"parts.{name}.frame must be one of {FRAMES}")
    for key in ("bounds_m",):
        _check_bounds(s.get(key), key)
    for name, p in s["parts"].items():
        _check_bounds(p.get("bounds_m"), f"parts.{name}.bounds_m")
    _check_bounds((s["assembly"] or {}).get("bounds_m"), "assembly.bounds_m")
    for key in ("allowed_contacts", "allowed_intersections"):
        pairs = s[key] or []
        if not all(isinstance(p, (list, tuple)) and len(p) == 2 for p in pairs):
            raise UsageError(f"{key} must be a list of [part, part] pairs")
    req = s["required_checks"]
    explicit = req is not None
    s["_playback_required"] = bool(s.get("target_engine")) or bool(s.get("target_playback_required")) or (
        "target_import_and_playback" in (req or []))
    if req is None:
        req = list(DEFAULT_REQUIRED)
    req = list(dict.fromkeys(LEGACY_CHECKS.get(r, r) for r in req))
    bad = [r for r in req if r not in GATES]
    if bad:
        raise UsageError(f"unknown required_checks {bad}; gates are {list(GATES)}")
    s["required_checks"] = req
    s["_required_explicit"] = explicit
    s["_path"] = path
    s["_sha256"] = sha256_bytes(json.dumps(raw, sort_keys=True).encode()) if raw else None
    s["_raw_sha256"] = sha256_file(path) if path else None
    return s


def _check_bounds(b, label):
    if b is None:
        return
    a = np.asarray(b, dtype=float)
    if a.shape != (3,) or not np.isfinite(a).all() or (a < 0).any():
        raise UsageError(f"{label} must be three finite non-negative metre values")


def part_spec(spec, name, n_file_parts):
    parts = spec["parts"] or {}
    p = parts.get(name)
    if p is None and len(parts) == 1 and n_file_parts == 1:
        p = next(iter(parts.values()))
    merged = {k: spec.get(k) for k in PART_KEYS}
    merged["bounds_m"] = None  # top-level bounds_m always means the assembly (the whole file); parts carry their own
    merged.update({k: v for k, v in (p or {}).items() if k in PART_KEYS})
    merged["_in_spec"] = p is not None
    return merged


# ----------------------------------------------------------------------------- loading

def load_parts(path, spec):
    """Load every mesh instance as a part, in world space and metres. Returns (parts, frame info)."""
    path = Path(path)
    if not path.is_file():
        raise UsageError(f"input not found: {path}")
    fmt = FORMATS.get(path.suffix.lower())
    if fmt is None:
        raise UsageError(f"unsupported input {path.suffix!r}; use GLB, glTF, PLY, OBJ or STL")
    gltf = fmt in ("glb", "gltf")
    mpu, mpu_src = spec["metres_per_unit"], "spec"
    if mpu is None:
        if not gltf:
            raise UsageError(f"{fmt.upper()} carries no unit; set metres_per_unit in the spec")
        mpu, mpu_src = 1.0, "glTF definition (metres)"
    up, up_src = spec["up_axis"], "spec"
    if up is None:
        up, up_src = ("+Y", "glTF definition") if gltf else ("+Z", "default for STL/OBJ/PLY, not declared in spec")
    try:
        obj = trimesh.load(str(path), process=False)
    except Exception as e:  # noqa: BLE001
        raise UsageError(f"could not read {path.name}: {type(e).__name__}: {e}")
    parts = []
    if isinstance(obj, trimesh.Scene):
        for node in obj.graph.nodes_geometry:
            T, gname = obj.graph[node]
            geom = obj.geometry[gname]
            if not isinstance(geom, trimesh.Trimesh):
                raise UsageError(f"node {node!r} holds {type(geom).__name__}, not triangles. " + NONMESH)
            parts.append(_part(str(node), geom, T, mpu))
    elif isinstance(obj, trimesh.Trimesh):
        names = list((spec["parts"] or {}).keys())
        parts.append(_part(names[0] if len(names) == 1 else path.stem, obj, np.eye(4), mpu))
    else:
        raise UsageError(f"{path.name} holds {type(obj).__name__}, not a triangle mesh. " + NONMESH)
    if not parts:
        raise UsageError(f"{path.name} holds no triangle mesh. " + NONMESH)
    frame = {"metres_per_unit": mpu, "metres_per_unit_source": mpu_src, "up_axis": up, "up_axis_source": up_src,
             "space": "file world space (node transforms applied), metres"}
    return parts, frame, fmt


def _part(name, geom, T, mpu):
    V = np.array(geom.vertices, dtype=np.float64)
    F = np.array(geom.faces)
    if F.size == 0:
        F = F.reshape(0, 3)
    T = np.asarray(T, float)
    mirrored = bool(np.linalg.det(T[:3, :3]) < 0)
    if V.ndim == 2 and V.shape[1] == 3:
        V = V @ T[:3, :3].T + T[:3, 3]
    if mirrored and F.ndim == 2 and F.shape[1] == 3:
        F = F[:, ::-1].copy()  # a mirroring transform flips winding; glTF viewers flip it back
    return {"name": name, "V": V * mpu, "F": F, "mirrored": mirrored}


# ----------------------------------------------------------------------------- topology helpers

def weld(V, tol):
    """Cluster vertices closer than tol (union of pairs). Returns labels per raw vertex and welded positions."""
    n = len(V)
    if n == 0:
        return np.zeros(0, int), np.zeros((0, 3))
    if tol <= 0:
        return np.arange(n), V.copy()
    pairs = cKDTree(V).query_pairs(tol, output_type="ndarray")
    if len(pairs) == 0:
        return np.arange(n), V.copy()
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    k, labels = connected_components(g, directed=False)
    W = np.zeros((k, 3))
    W[labels] = V
    return labels, W


def edge_stats(F):
    n = len(F)
    if n == 0:
        z = np.zeros(0, int)
        return {"edges": np.zeros((0, 2), int), "inv": z, "count": z, "fid": z, "signsum": np.zeros(0)}
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    fid = np.tile(np.arange(n), 3)
    key = np.sort(e, axis=1)
    uniq, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    sign = np.where(e[:, 0] < e[:, 1], 1.0, -1.0)
    return {"edges": uniq, "inv": inv, "count": cnt, "fid": fid,
            "signsum": np.bincount(inv, weights=sign, minlength=len(uniq))}


def face_components(n_faces, es):
    if n_faces == 0:
        return 0, np.zeros(0, int)
    order = np.argsort(es["inv"], kind="stable")
    g, f = es["inv"][order], es["fid"][order]
    same = g[1:] == g[:-1]
    a, b = f[:-1][same], f[1:][same]
    adj = coo_matrix((np.ones(len(a)), (a, b)), shape=(n_faces, n_faces))
    return connected_components(adj, directed=False)


def mesh_area(V, F):
    T = V[F]
    return float(np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2)


def signed_volume(V, F):
    if len(F) == 0:
        return 0.0
    c = V.mean(0)
    a, b, d = V[F[:, 0]] - c, V[F[:, 1]] - c, V[F[:, 2]] - c
    return float(_dot(a, np.cross(b, d)).sum() / 6.0)


# ----------------------------------------------------------------------------- geometry kernels

def candidate_pairs(TA, TB=None, pad=0.0):
    """Broad phase: bounding spheres in a cKDTree (large triangles handled separately), then an AABB filter."""
    self_mode = TB is None
    if self_mode:
        TB = TA
    nA, nB = len(TA), len(TB)
    if nA == 0 or nB == 0:
        return np.zeros(0, int), np.zeros(0, int)
    cA = TA.mean(1)
    rA = np.linalg.norm(TA - cA[:, None], axis=2).max(1)
    cB = TB.mean(1)
    rB = np.linalg.norm(TB - cB[:, None], axis=2).max(1)
    cut = max(float(np.percentile(rB, 90)) * 3.0, 1e-300)
    big = rB > cut
    small_idx, big_idx = np.nonzero(~big)[0], np.nonzero(big)[0]
    Is, Js = [], []
    if small_idx.size:
        tree = cKDTree(cB[small_idx])
        res = tree.query_ball_point(cA, rA + rB[small_idx].max() + pad, workers=-1)
        lens = np.fromiter((len(r) for r in res), dtype=np.int64, count=nA)
        if lens.sum():
            Is.append(np.repeat(np.arange(nA), lens))
            Js.append(small_idx[np.fromiter(itertools.chain.from_iterable(res), dtype=np.int64, count=int(lens.sum()))])
    if big_idx.size:
        loA, hiA = TA.min(1), TA.max(1)
        loB, hiB = TB.min(1), TB.max(1)
        for j in big_idx:
            m = np.nonzero((loA <= hiB[j] + pad).all(1) & (hiA >= loB[j] - pad).all(1))[0]
            Is.append(m)
            Js.append(np.full(len(m), j))
    if not Is:
        return np.zeros(0, int), np.zeros(0, int)
    I, J = np.concatenate(Is), np.concatenate(Js)
    if self_mode:
        keep = I != J
        I, J = np.minimum(I[keep], J[keep]), np.maximum(I[keep], J[keep])
        if len(I):
            pairs = np.unique(np.stack([I, J], 1), axis=0)
            I, J = pairs[:, 0], pairs[:, 1]
    else:
        if len(I):
            pairs = np.unique(np.stack([I, J], 1), axis=0)
            I, J = pairs[:, 0], pairs[:, 1]
    keep = np.linalg.norm(cA[I] - cB[J], axis=1) <= rA[I] + rB[J] + pad
    I, J = I[keep], J[keep]
    loA, hiA, loB, hiB = TA.min(1), TA.max(1), TB.min(1), TB.max(1)
    keep = (loA[I] <= hiB[J] + pad).all(1) & (hiA[I] >= loB[J] - pad).all(1)
    return I[keep], J[keep]


# Subtypes of a triangle pair verdict. Kind: 0 none, 1 contact, 2 crossing.
SUB = {0: "none", 1: "touch", 2: "crossing", 3: "coplanar_overlap", 4: "coplanar_touch", 5: "edge_fold",
       6: "vertex_crossing", 7: "vertex_touch", 8: "vertex_fold"}
SUB_KIND = {0: 0, 1: 1, 2: 2, 3: 1, 4: 1, 5: 2, 6: 2, 7: 1, 8: 2}


def _snap(d, eps):
    d = d.copy()
    d[np.abs(d) < eps] = 0.0
    return d


def _line_interval(X, dX, D):
    """Interval of triangle X on the planes' intersection line, as t = P.D, plus the 3D point at the low end."""
    n = len(X)
    ts = np.full((n, 6), np.inf)
    tmax = np.full((n, 6), -np.inf)
    pts = np.zeros((n, 6, 3))
    for k in range(3):
        on = dX[:, k] == 0
        t = _dot(X[:, k], D)
        ts[on, k], tmax[on, k], pts[on, k] = t[on], t[on], X[on, k]
    for k, (i, j) in enumerate(((0, 1), (1, 2), (2, 0))):
        cr = dX[:, i] * dX[:, j] < 0
        s = _div(dX[:, i], dX[:, i] - dX[:, j])
        P = X[:, i] + (X[:, j] - X[:, i]) * s[:, None]
        t = _dot(P, D)
        ts[cr, 3 + k], tmax[cr, 3 + k], pts[cr, 3 + k] = t[cr], t[cr], P[cr]
    lo_i = ts.argmin(1)
    return ts.min(1), tmax.max(1), pts[np.arange(n), lo_i]


def classify_general(A, B, eps):
    """Exact triangle-triangle test (interval method after Moller, 1997) for pairs that share no vertex.
    Crossing: both triangles strictly straddle the other's plane and the overlap on the common line has length > eps.
    Contact: they meet but do not cross (a touch along an edge or point, or coplanar coincident area)."""
    n = len(A)
    sub = np.zeros(n, np.int8)
    loc = (A.mean(1) + B.mean(1)) / 2
    if n == 0:
        return sub, loc
    nA, _ = _unit(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]))
    nB, _ = _unit(np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0]))
    dA = _snap(_dot(A - B[:, :1], nB[:, None]), eps)
    dB = _snap(_dot(B - A[:, :1], nA[:, None]), eps)
    sepA = (dA > 0).all(1) | (dA < 0).all(1)
    sepB = (dB > 0).all(1) | (dB < 0).all(1)
    live = ~sepA & ~sepB
    D = np.cross(nA, nB)
    Dn = np.linalg.norm(D, axis=1)
    cop = live & ((dA == 0).all(1) | (dB == 0).all(1) | (Dn < 1e-12))
    gen = np.nonzero(live & ~cop)[0]
    if gen.size:
        Dg = D[gen]
        a0, a1, Pa0 = _line_interval(A[gen], dA[gen], Dg)
        b0, b1, _ = _line_interval(B[gen], dB[gen], Dg)
        lo, hi = np.maximum(a0, b0), np.minimum(a1, b1)
        length = (hi - lo) / Dn[gen]
        strA = (dA[gen] > 0).any(1) & (dA[gen] < 0).any(1)
        strB = (dB[gen] > 0).any(1) & (dB[gen] < 0).any(1)
        cross = (length > eps) & strA & strB
        touch = (length >= -eps) & ~cross
        sub[gen[cross]] = 2
        sub[gen[touch]] = 1
        mid = np.where(np.isfinite(lo + hi), (lo + hi) / 2, a0)
        loc[gen] = Pa0 + Dg * ((mid - a0) / (Dn[gen] ** 2))[:, None]
    ci = np.nonzero(cop)[0]
    if ci.size:
        area, touch = _coplanar(A[ci], B[ci], nA[ci], eps)
        sub[ci[area]] = 3
        sub[ci[touch & ~area]] = 4
    return sub, loc


def _proj2(X, n):
    ax = np.argmax(np.abs(n), axis=1)
    keep = np.array([[1, 2], [0, 2], [0, 1]])[ax]
    return np.take_along_axis(X, np.repeat(keep[:, None, :], X.shape[1], axis=1), axis=2)


def _cross2(p, q):
    return p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]


def _coplanar(A, B, n, eps):
    """2D test for coplanar triangles: (positive-area overlap, any contact)."""
    a, b = _proj2(A, n), _proj2(B, n)
    m = len(A)
    area = np.zeros(m, bool)
    touch = np.zeros(m, bool)

    def sdist(p, q, r):  # signed distance of r from line pq
        e = q - p
        return _div(_cross2(e, r - p), np.linalg.norm(e, axis=-1))

    for i in range(3):
        p, q = a[:, i], a[:, (i + 1) % 3]
        for j in range(3):
            r, s = b[:, j], b[:, (j + 1) % 3]
            d1, d2 = _snap(sdist(p, q, r), eps), _snap(sdist(p, q, s), eps)
            d3, d4 = _snap(sdist(r, s, p), eps), _snap(sdist(r, s, q), eps)
            proper = (d1 * d2 < 0) & (d3 * d4 < 0)
            area |= proper
            improper = (d1 * d2 <= 0) & (d3 * d4 <= 0) & ~proper
            col = (d1 == 0) & (d2 == 0)
            e = q - p
            L2 = _dot(e, e)
            tr, tsv = _div(_dot(r - p, e), L2), _div(_dot(s - p, e), L2)
            tol = _div(eps, np.sqrt(L2))
            ov = (np.maximum(np.minimum(tr, tsv), 0) <= np.minimum(np.maximum(tr, tsv), 1) + tol)
            touch |= improper & (~col | ov)
    for X, Y in ((a, b), (b, a)):
        sY = np.sign(_cross2(Y[:, 1] - Y[:, 0], Y[:, 2] - Y[:, 0]))
        for pt in (X[:, 0], X[:, 1], X[:, 2], X.mean(1)):
            ds = np.stack([sdist(Y[:, k], Y[:, (k + 1) % 3], pt) * sY for k in range(3)], 1)
            area |= (ds > eps).all(1)
            touch |= (ds >= -eps).all(1)
    return area, touch | area


def classify_shared_edge(s0, s1, a, b, eps):
    """Triangles (s0,s1,a) and (s0,s1,b) meet beyond their shared edge only when coplanar and folded onto one side."""
    e = s1 - s0
    nA, _ = _unit(np.cross(e, a - s0))
    db = _dot(b - s0, nA)
    side_b = _div(_dot(np.cross(e, b - s0), nA), np.linalg.norm(e, axis=1))
    fold = (np.abs(db) < eps) & (side_b > eps)
    sub = np.where(fold, 5, 0).astype(np.int8)
    return sub, (a + b + s0 + s1) / 4


def classify_shared_vertex(v, a1, a2, b1, b2, eps):
    """Triangles (v,a1,a2) and (v,b1,b2) share only v. Non-coplanar: each meets the other's plane along a segment
    from v; they cross when both segments run strictly through the interiors in the same direction. Coplanar:
    they overlap when their angular sectors at v overlap."""
    nA, _ = _unit(np.cross(a1 - v, a2 - v))
    nB, _ = _unit(np.cross(b1 - v, b2 - v))
    dA1, dA2 = _snap(_dot(a1 - v, nB), eps), _snap(_dot(a2 - v, nB), eps)
    dB1, dB2 = _snap(_dot(b1 - v, nA), eps), _snap(_dot(b2 - v, nA), eps)
    cop = ((dB1 == 0) & (dB2 == 0)) | ((dA1 == 0) & (dA2 == 0))

    def exit_point(x1, x2, d1, d2):
        strict = d1 * d2 < 0
        s = _div(d1, d1 - d2)
        p = x1 + (x2 - x1) * s[:, None]
        e1, e2 = (d1 == 0) & (d2 != 0), (d2 == 0) & (d1 != 0)
        p = np.where(e1[:, None], x1, np.where(e2[:, None], x2, p))
        return p, strict | e1 | e2, strict

    pA, hA, sA = exit_point(a1, a2, dA1, dA2)
    pB, hB, sB = exit_point(b1, b2, dB1, dB2)
    ua, ub = pA - v, pB - v
    la, lb = np.linalg.norm(ua, axis=1), np.linalg.norm(ub, axis=1)
    over = hA & hB & (_dot(ua, ub) > 0) & (np.minimum(la, lb) > eps) & ~cop
    sub = np.zeros(len(v), np.int8)
    sub[over & sA & sB] = 6
    sub[over & ~(sA & sB)] = 7
    loc = v + np.where((la < lb)[:, None], ua, ub) / 2
    ci = np.nonzero(cop)[0]
    if ci.size:
        nn = nA[ci]
        P = _proj2(np.stack([a1[ci] - v[ci], a2[ci] - v[ci], b1[ci] - v[ci], b2[ci] - v[ci]], 1), nn)
        U = P / np.where(np.linalg.norm(P, axis=2) == 0, 1, np.linalg.norm(P, axis=2))[..., None]
        u1, u2, w1, w2 = U[:, 0], U[:, 1], U[:, 2], U[:, 3]
        tol = 1e-9
        sa, sb = np.sign(_cross2(u1, u2)), np.sign(_cross2(w1, w2))

        def inside(x, p, q, s):
            return (_cross2(p, x) * s > tol) & (_cross2(x, q) * s > tol)

        def same(p, q):
            return (np.abs(_cross2(p, q)) < tol) & (_dot(p, q) > 0)

        ov = inside(w1, u1, u2, sa) | inside(w2, u1, u2, sa) | inside(u1, w1, w2, sb) | inside(u2, w1, w2, sb)
        ident = (same(u1, w1) & same(u2, w2)) | (same(u1, w2) & same(u2, w1))
        sub[ci[ov | ident]] = 8
        loc[ci] = (a1[ci] + a2[ci] + b1[ci] + b2[ci] + 4 * v[ci]) / 8
    return sub, loc


def intersect_self(Vw, Fv, fids, eps, chunk=200_000):
    """All intersecting face pairs of one mesh (welded indices). Returns per-pair face ids, subtypes and locations."""
    T = Vw[Fv]
    I, J = candidate_pairs(T, None, eps)
    out_I, out_J, out_sub, out_loc = [], [], [], []
    dup = 0
    for s in range(0, len(I), chunk):
        i, j = I[s:s + chunk], J[s:s + chunk]
        FI, FJ = Fv[i], Fv[j]
        eq = FI[:, :, None] == FJ[:, None, :]
        inA, inB = eq.any(2), eq.any(1)
        ns = inA.sum(1)
        sub = np.zeros(len(i), np.int8)
        loc = np.zeros((len(i), 3))
        m = ns == 0
        if m.any():
            sub[m], loc[m] = classify_general(T[i[m]], T[j[m]], eps)
        m = np.nonzero(ns == 1)[0]
        if m.size:
            ia, ib = inA[m].argmax(1), inB[m].argmax(1)
            TA, TB = T[i[m]], T[j[m]]
            r = np.arange(len(m))
            sub[m], loc[m] = classify_shared_vertex(TA[r, ia], TA[r, (ia + 1) % 3], TA[r, (ia + 2) % 3],
                                                    TB[r, (ib + 1) % 3], TB[r, (ib + 2) % 3], eps)
        m = np.nonzero(ns == 2)[0]
        if m.size:
            oa, ob = (~inA[m]).argmax(1), (~inB[m]).argmax(1)
            TA, TB = T[i[m]], T[j[m]]
            r = np.arange(len(m))
            sub[m], loc[m] = classify_shared_edge(TA[r, (oa + 1) % 3], TA[r, (oa + 2) % 3], TA[r, oa], TB[r, ob], eps)
        dup += int((ns == 3).sum())
        hit = sub > 0
        out_I.append(fids[i[hit]])
        out_J.append(fids[j[hit]])
        out_sub.append(sub[hit])
        out_loc.append(loc[hit])
    cat = (lambda xs, shape: np.concatenate(xs) if xs else np.zeros(shape))
    return {"candidates": int(len(I)), "duplicates_skipped": dup, "I": cat(out_I, (0,)).astype(int),
            "J": cat(out_J, (0,)).astype(int), "sub": cat(out_sub, (0,)).astype(int), "loc": cat(out_loc, (0, 3))}


def ray_cast(O, D, T, tmin, mode="first", bary_tol=1e-9):
    """Moller-Trumbore rays against every triangle (chunked brute force). mode 'first': nearest t and face; 'count'."""
    v0 = T[:, 0]
    e1, e2 = T[:, 1] - v0, T[:, 2] - v0
    ee = np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1)
    nF = max(len(T), 1)
    chunk = max(1, int(3_000_000 // nF))
    best = np.full(len(O), np.inf)
    bestf = np.full(len(O), -1)
    counts = np.zeros(len(O), int)
    for s in range(0, len(O), chunk):
        o, d = O[s:s + chunk, None, :], D[s:s + chunk, None, :]
        p = np.cross(d, e2[None])
        det = _dot(e1[None], p)
        ok = np.abs(det) > 1e-12 * ee[None]
        inv = 1.0 / np.where(ok, det, 1.0)
        tv = o - v0[None]
        u = _dot(tv, p) * inv
        q = np.cross(tv, e1[None])
        v = _dot(d, q) * inv
        t = _dot(e2[None], q) * inv
        if mode == "count":
            hit = ok & (u > bary_tol) & (v > bary_tol) & (u + v < 1 - bary_tol) & (t > tmin)
            counts[s:s + chunk] = hit.sum(1)
        else:
            hit = ok & (u >= -bary_tol) & (v >= -bary_tol) & (u + v <= 1 + bary_tol) & (t > tmin)
            tt = np.where(hit, t, np.inf)
            j = tt.argmin(1)
            bt = tt[np.arange(len(tt)), j]
            best[s:s + chunk] = bt
            bestf[s:s + chunk] = np.where(np.isfinite(bt), j, -1)
    return counts if mode == "count" else (best, bestf)


PARITY_DIRS = _unit(np.array([[0.5773, 0.5774, 0.5770], [-0.4851, 0.7276, 0.4851], [0.2673, -0.5345, 0.8018]]))[0]


def inside_solid(P, T, tmin):
    """Ray-parity point-in-solid, majority of three skew directions."""
    votes = np.zeros(len(P), int)
    for d in PARITY_DIRS:
        c = ray_cast(P, np.repeat(d[None], len(P), 0), T, tmin, mode="count")
        votes += c % 2
    return votes >= 2


def closest_point_triangle(p, a, b, c):
    """Closest point on triangles abc to points p, by Voronoi region (Ericson, Real-Time Collision Detection 5.1.5)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    bp = p - b
    d3, d4 = _dot(ab, bp), _dot(ac, bp)
    cp = p - c
    d5, d6 = _dot(ab, cp), _dot(ac, cp)
    vc, vb, va = d1 * d4 - d3 * d2, d5 * d2 - d1 * d6, d3 * d6 - d5 * d4
    den = va + vb + vc
    interior = a + ab * _div(vb, den)[:, None] + ac * _div(vc, den)[:, None]
    conds = [(d1 <= 0) & (d2 <= 0), (d3 >= 0) & (d4 <= d3), (vc <= 0) & (d1 >= 0) & (d3 <= 0),
             (d6 >= 0) & (d5 <= d6), (vb <= 0) & (d2 >= 0) & (d6 <= 0), (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)]
    choices = [a, b, a + ab * _div(d1, d1 - d3)[:, None], c, a + ac * _div(d2, d2 - d6)[:, None],
               b + (c - b) * _div(d4 - d3, (d4 - d3) + (d5 - d6))[:, None]]
    return np.select([m[:, None] for m in conds], choices, default=interior)


def closest_segment_segment(p1, q1, p2, q2):
    """Closest points between segments (Ericson 5.1.9), vectorised. Segments must have positive length."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = _dot(d1, d1), _dot(d2, d2), _dot(d2, r)
    c, b = _dot(d1, r), _dot(d1, d2)
    den = a * e - b * b
    s = np.where(den > 1e-14 * a * e, np.clip(_div(b * f - c * e, den), 0, 1), 0.0)
    t = _div(b * s + f, e)
    s = np.where(t < 0, np.clip(_div(-c, a), 0, 1), np.where(t > 1, np.clip(_div(b - c, a), 0, 1), s))
    t = np.clip(t, 0, 1)
    return p1 + d1 * s[:, None], p2 + d2 * t[:, None]


def triangle_distance(A, B, chunk=100_000):
    """Exact distance between non-intersecting triangle pairs: 6 point-triangle and 9 edge-edge candidates."""
    n = len(A)
    best = np.full(n, np.inf)
    pa = np.zeros((n, 3))
    pb = np.zeros((n, 3))
    for s in range(0, n, chunk):
        a, b = A[s:s + chunk], B[s:s + chunk]
        cands = []
        for k in range(3):
            q = closest_point_triangle(a[:, k], b[:, 0], b[:, 1], b[:, 2])
            cands.append((a[:, k], q))
            q = closest_point_triangle(b[:, k], a[:, 0], a[:, 1], a[:, 2])
            cands.append((q, b[:, k]))
        for i in range(3):
            for j in range(3):
                x, y = closest_segment_segment(a[:, i], a[:, (i + 1) % 3], b[:, j], b[:, (j + 1) % 3])
                cands.append((x, y))
        X = np.stack([c[0] for c in cands], 1)
        Y = np.stack([c[1] for c in cands], 1)
        d = np.linalg.norm(X - Y, axis=2)
        k = d.argmin(1)
        r = np.arange(len(a))
        best[s:s + chunk], pa[s:s + chunk], pb[s:s + chunk] = d[r, k], X[r, k], Y[r, k]
    return best, pa, pb


def oriented_extents(P):
    """Minimum-volume oriented box (trimesh, via the convex hull); PCA box if the hull is degenerate."""
    P = np.asarray(P, float)
    try:
        _, ext = trimesh.bounds.oriented_bounds(P)
        return np.sort(np.asarray(ext, float)), "minimum-volume oriented box (trimesh.bounds.oriented_bounds)"
    except Exception:  # noqa: BLE001
        c = P - P.mean(0)
        _, _, vt = np.linalg.svd(c, full_matrices=False)
        return np.sort(np.ptp(c @ vt.T, axis=0)), "PCA box (hull degenerate)"


# ----------------------------------------------------------------------------- per-part analysis

def analyse_part(p, ps, spec, n_parts):
    """Gates for one part. Returns (gates, geometry cache for assembly checks or None)."""
    gates = {}
    V, F = p["V"], p["F"]
    nV = len(V) if V.ndim == 2 else 0
    hyg = {"vertices": nV, "faces": int(len(F)) if F.ndim >= 1 else 0}
    problems = []
    if V.ndim != 2 or V.shape[1:] != (3,):
        problems.append("vertex array is not N x 3")
    if F.ndim != 2 or F.shape[1:] != (3,):
        problems.append("face array is not M x 3 triangles")
    if not problems:
        hyg["nonfinite_vertices"] = int((~np.isfinite(V)).any(1).sum())
        bad_idx = (F < 0) | (F >= nV) if np.issubdtype(F.dtype, np.integer) else np.ones(F.shape, bool)
        hyg["out_of_range_indices"] = int(bad_idx.sum())
        if nV == 0 or len(F) == 0:
            problems.append("empty mesh")
        if hyg["nonfinite_vertices"]:
            problems.append("non-finite vertex coordinates")
        if hyg["out_of_range_indices"]:
            problems.append("face indices out of range")
    hyg["problems"] = problems
    gates["numeric_hygiene"] = G("FAIL" if problems else "PASS", "finite coordinates, integer indices in [0, V), nonempty",
                                 {"nonfinite": 0, "out_of_range": 0, "min_faces": 1}, hyg)
    if problems:
        for g in PART_GATES[1:]:
            gates[g] = G("UNKNOWN", "skipped", evidence={"reason": "numeric hygiene failed; nothing downstream is measured"})
        return gates, None

    F = F.astype(np.int64)
    profile = ps["profile"]
    ext = np.ptp(V, axis=0)
    diag = float(np.linalg.norm(ext)) or 1.0
    weld_tol = ps["weld_tolerance_m"] if ps["weld_tolerance_m"] is not None else spec["weld_tolerance_rel"] * diag
    eps = spec["contact_tolerance_m"] if spec["contact_tolerance_m"] is not None else spec["contact_tolerance_rel"] * diag
    area_thr = ps["face_area_threshold_m2"] if ps["face_area_threshold_m2"] is not None else spec["face_area_relative"] * diag ** 2

    # dimensions
    gates["dimensions"] = dimension_gate(V, ps.get("bounds_m"), ps["frame"], ps["tolerance_abs_m"], ps["tolerance_rel"],
                                         spec, part_level=True)

    # weld
    labels, Vw = weld(V, weld_tol)
    Fw = labels[F]
    collapsed = (Fw[:, 0] == Fw[:, 1]) | (Fw[:, 1] == Fw[:, 2]) | (Fw[:, 0] == Fw[:, 2])
    keep = np.nonzero(~collapsed)[0]
    Fv = Fw[keep]
    raw = edge_stats(F)
    wel = edge_stats(Fv)
    rb, ro = int((raw["count"] == 1).sum()), int((raw["count"] > 2).sum())
    wb, wo = int((wel["count"] == 1).sum()), int((wel["count"] > 2).sum())
    used = np.unique(Fv)
    weld_ev = {"tolerance_m": weld_tol, "raw_vertices": nV, "welded_vertices": int(len(np.unique(labels))),
               "welded_vertices_used": int(len(used)), "faces_collapsed_by_weld": int(collapsed.sum())}
    edge_ev = {"raw": {"edges": int(len(raw["count"])), "boundary": rb, "overconnected": ro},
               "welded": {"edges": int(len(wel["count"])), "boundary": wb, "overconnected": wo}, "weld": weld_ev,
               "profile": profile}
    if profile == "closed":
        ok = wb == 0 and wo == 0
        rule = "closed: 0 boundary and 0 over-connected edges after weld"
    else:
        ok = wo == 0
        rule = f"{profile}: boundary edges allowed, 0 over-connected edges after weld"
    gates["edge_incidence"] = G("PASS" if ok else "FAIL", "undirected edge incidence counts on welded faces",
                                {"rule": rule, "weld_tolerance_m": weld_tol}, edge_ev)

    # winding and orientation
    man = wel["count"] == 2
    inconsistent = int((man & (np.abs(wel["signsum"]) == 2)).sum())
    ncomp, comp = face_components(len(Fv), wel)
    svol = signed_volume(Vw, Fv)
    T = Vw[Fv]
    nrm, a2 = _unit(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
    area = a2 / 2
    win_ev = {"manifold_edges": int(man.sum()), "inconsistent_edges": inconsistent, "signed_volume_m3": svol}
    if profile == "closed":
        outward, depth_l, vols = shell_orientation(T, comp, ncomp, diag)
        win_ev.update({"shell_signed_volumes_m3": vols[:20], "shell_nesting_depth": depth_l[:20],
                       "shells_outward": [bool(x) for x in outward][:20]})
        ok = inconsistent == 0 and svol > 0 and all(outward)
        gates["winding"] = G("PASS" if ok else "FAIL",
                             "directed edge pairing on manifold edges; signed volume; per shell, the sign of its own volume "
                             "must match its nesting depth (even: positive, odd: a cavity, negative); nesting by ray parity",
                             {"inconsistent_edges": 0, "signed_volume_m3": "> 0", "every_shell_outward": True}, win_ev)
    else:
        gates["winding"] = G("PASS" if inconsistent == 0 else "FAIL", "directed edge pairing on manifold edges",
                             {"inconsistent_edges": 0, "outward": "not applicable to open surfaces"}, win_ev)

    # degeneracy (on raw positions, so split-vertex files are judged on their real triangles)
    Tr = V[F]
    area_raw = np.linalg.norm(np.cross(Tr[:, 1] - Tr[:, 0], Tr[:, 2] - Tr[:, 0]), axis=1) / 2
    tiny = (~np.isfinite(area_raw)) | (area_raw <= area_thr)
    srt = np.sort(Fv, axis=1)
    _, uidx, ucnt = np.unique(srt, axis=0, return_index=True, return_counts=True)
    dup = int(len(srt) - len(uidx))
    raw_dup = int(len(F) - len(np.unique(np.sort(F, axis=1), axis=0)))
    loose = int(nV - len(np.unique(F)))
    deg_ev = {"tiny_or_zero_area_faces": int(tiny.sum()), "faces_collapsed_by_weld": int(collapsed.sum()),
              "duplicate_faces_welded": dup, "duplicate_faces_raw": raw_dup, "loose_vertices": loose,
              "min_face_area_m2": float(area_raw.min()) if len(area_raw) else None,
              "bbox_diagonal_m": diag}
    ok = not tiny.any() and dup == 0 and loose == 0 and not collapsed.any()
    gates["degeneracy"] = G("PASS" if ok else "FAIL", "face areas against a scale-aware threshold; duplicate vertex sets after weld; unreferenced vertices",
                            {"face_area_m2": area_thr, "rule": "area <= threshold is degenerate",
                             "default": "face_area_relative x bbox_diagonal^2" if ps["face_area_threshold_m2"] is None else "spec override"},
                            deg_ev)

    # connectivity
    exp = ps["expected_components"]
    con_ev = {"face_connected_components": int(ncomp), "expected": exp,
              "component_face_counts": np.bincount(comp).tolist()[:20] if ncomp else []}
    if exp is None:
        gates["connectivity"] = G("UNKNOWN", "face components through shared welded edges", {"expected": None},
                                  dict(con_ev, reason="no expected_components in spec"))
    else:
        gates["connectivity"] = G("PASS" if ncomp == exp else "FAIL", "face components through shared welded edges",
                                  {"expected": exp}, con_ev)

    # self-intersection
    good = area > area_thr
    t0 = time.time()
    si = intersect_self(Vw, Fv[good], keep[good], eps)
    kinds = np.array([SUB_KIND[s] for s in si["sub"]], int) if len(si["sub"]) else np.zeros(0, int)
    n_cross, n_contact = int((kinds == 2).sum()), int((kinds == 1).sum())
    by = {SUB[s]: int((si["sub"] == s).sum()) for s in np.unique(si["sub"])}
    samples = []
    for kind_want in (2, 1):
        for k in np.nonzero(kinds == kind_want)[0][:6]:
            samples.append({"faces": [int(si["I"][k]), int(si["J"][k])], "type": SUB[int(si["sub"][k])],
                            "location_m": si["loc"][k].tolist()})
    si_ev = {"faces_tested": int(good.sum()), "degenerate_faces_skipped": int((~good).sum()),
             "candidate_pairs": si["candidates"], "duplicate_pairs_skipped": si["duplicates_skipped"],
             "crossing_pairs": n_cross, "contact_pairs": n_contact, "by_type": by, "samples": samples,
             "seconds": round(time.time() - t0, 3)}
    method = ("broad phase: bounding spheres in a cKDTree plus AABB filter; narrow phase: exact interval test after Moller "
              "with a 2D coplanar test; pairs sharing a vertex or edge are tested beyond the shared feature")
    thr = {"crossing_pairs": 0, "contact_tolerance_m": eps, "self_contact_allowed": bool(ps["allow_self_contact"])}
    if n_cross:
        st = "FAIL"
    elif n_contact and not ps["allow_self_contact"]:
        st = "UNKNOWN"
        si_ev["reason"] = "surfaces touch without crossing; a human must decide whether this contact is intended"
    else:
        st = "PASS"
    gates["self_intersection"] = G(st, method, thr, si_ev)

    # wall thickness
    watertight = wb == 0 and wo == 0
    gates["thickness_clearance"] = thickness_gate(T[good], nrm[good], area[good], ps, spec, profile, watertight, diag)

    # solid semantics
    chi = int(len(used) - len(wel["count"]) + len(Fv))
    solid_ev = {"watertight_after_weld": watertight, "winding_consistent": inconsistent == 0, "volume_m3": svol,
                "euler_characteristic": chi, "shells": int(ncomp)}
    if watertight:
        solid_ev["genus_total"] = (2 * int(ncomp) - chi) / 2
    if profile == "closed":
        ok = watertight and inconsistent == 0 and svol > 0
        ev_vol = ps.get("expected_volume_m3")
        thr = {"watertight": True, "winding_consistent": True, "volume_m3": "> 0"}
        if ev_vol is not None:
            rel = abs(svol - ev_vol) / max(abs(ev_vol), 1e-300)
            solid_ev["volume_relative_error"] = rel
            thr["expected_volume_m3"], thr["volume_tolerance_rel"] = ev_vol, ps["volume_tolerance_rel"]
            ok = ok and rel <= ps["volume_tolerance_rel"]
        gates["solid"] = G("PASS" if ok else "FAIL", "welded edge census, winding, signed volume (divergence theorem), V - E + F",
                           thr, solid_ev)
    else:
        gates["solid"] = G("N/A", "not a solid profile", {}, dict(solid_ev, reason=f"profile {profile} is not a closed solid"))

    cache = {"name": p["name"], "V": V, "Vw": Vw, "T": T[good], "watertight": watertight, "diag": diag, "eps": eps,
             "profile": profile}
    return gates, cache


def shell_orientation(T, comp, ncomp, diag, max_shells=64):
    """A shell faces outward when its own signed volume is positive at even nesting depth, negative at odd depth
    (a cavity). A shell counts as nested in another only when every sampled vertex of it lies inside that shell."""
    c0 = T.reshape(-1, 3).mean(0)
    shells = [np.nonzero(comp == c)[0] for c in range(ncomp)]
    vols = [float(_dot(T[s, 0] - c0, np.cross(T[s, 1] - c0, T[s, 2] - c0)).sum() / 6) for s in shells]
    depth = [0] * ncomp
    if 1 < ncomp <= max_shells:
        tmin = 1e-7 * diag
        for i, si in enumerate(shells):
            pts = np.unique(T[si].reshape(-1, 3), axis=0)
            pts = pts[np.linspace(0, len(pts) - 1, min(16, len(pts))).astype(int)]
            for j, sj in enumerate(shells):
                if i != j and inside_solid(pts, T[sj], tmin).all():
                    depth[i] += 1
    outward = [(v > 0) if d % 2 == 0 else (v < 0) for v, d in zip(vols, depth)]
    return outward, depth, vols


def dimension_gate(P, expected, frame, tol_abs, tol_rel, spec, part_level):
    aabb = np.ptp(P, axis=0)
    obb, obb_method = oriented_extents(P)
    ev = {"world_aabb_m": aabb.tolist(), "world_aabb_min_m": P.min(0).tolist(), "world_aabb_max_m": P.max(0).tolist(),
          "oriented_extents_sorted_m": obb.tolist(), "oriented_method": obb_method, "frame": frame}
    if expected is None:
        others = spec.get("bounds_m") is not None or (spec["assembly"] or {}).get("bounds_m") is not None or any(
            (p or {}).get("bounds_m") is not None for p in (spec["parts"] or {}).values())
        if others:
            return G("N/A", "measured, not asserted", {}, dict(ev, reason="no expectation for this level in spec; another level carries one"))
        return G("UNKNOWN", "measured, not asserted", {}, dict(ev, reason="spec has no expected bounds"))
    exp = np.asarray(expected, float)
    if frame == "oriented":
        meas, exp_cmp = obb, np.sort(exp)
        ev["compared"] = "sorted oriented extents against sorted expected extents"
    else:
        meas, exp_cmp = aabb, exp
        ev["compared"] = "world-axis extents x, y, z"
    allowed = np.maximum(tol_abs, tol_rel * exp_cmp)
    resid = meas - exp_cmp
    ev.update({"expected_m": exp_cmp.tolist(), "measured_m": meas.tolist(), "residual_m": resid.tolist(),
               "allowed_m": allowed.tolist()})
    ok = bool((np.abs(resid) <= allowed).all())
    return G("PASS" if ok else "FAIL", f"{frame} extents of transformed vertices in metres",
             {"tolerance_abs_m": tol_abs, "tolerance_rel": tol_rel}, ev)


def thickness_gate(T, nrm, area, ps, spec, profile, watertight, diag):
    minw = ps["min_wall_m"]
    method = "rays cast inward along the negative face normal from area-weighted surface samples to the next hit (sampled, not exhaustive)"
    if profile != "closed":
        return G("N/A", method, {}, {"reason": f"wall thickness is defined for closed solids; profile is {profile}"})
    if not watertight or len(T) == 0:
        return G("UNKNOWN" if minw is not None else "N/A", method, {"min_wall_m": minw},
                 {"reason": "mesh is not watertight after weld, so inward rays can escape"})
    n = int(ps["thickness_samples"])
    budget = 4e7
    if n * len(T) > budget:
        n = max(200, int(budget // len(T)))
    rng = np.random.default_rng(7)
    fi = rng.choice(len(T), n, p=area / area.sum())
    r1, r2 = rng.random(n), rng.random(n)
    sq = np.sqrt(r1)
    bc = np.stack([1 - sq, sq * (1 - r2), sq * r2], 1)
    pts = (T[fi] * bc[:, :, None]).sum(1)
    t, hf = ray_cast(pts, -nrm[fi], T, 1e-6 * diag, mode="first")
    hit = np.isfinite(t)
    th = t[hit]
    ev = {"samples": n, "hits": int(hit.sum()), "misses": int((~hit).sum())}
    if th.size:
        order = np.argsort(th)[:5]
        hp = pts[hit]
        hd = -nrm[fi][hit]
        ev.update({"min_m": float(th.min()), "p01_m": float(np.percentile(th, 1)), "median_m": float(np.median(th)),
                   "worst": [{"from_m": hp[k].tolist(), "to_m": (hp[k] + hd[k] * th[k]).tolist(), "thickness_m": float(th[k])}
                             for k in order]})
    thr = {"min_wall_m": minw, "statistic": "minimum over samples"}
    if minw is None:
        st = "UNKNOWN" if ("thickness_clearance" in spec["required_checks"] and spec["_required_explicit"]
                           and spec["min_clearance_m"] is None) else "N/A"
        return G(st, method, thr, dict(ev, reason="no min_wall_m in spec: measured, not asserted"))
    if not th.size or ev["misses"] > 0.05 * n:
        return G("UNKNOWN", method, thr, dict(ev, reason="too many rays escaped the solid"))
    return G("PASS" if th.min() >= minw else "FAIL", method, thr, ev)


# ----------------------------------------------------------------------------- assembly

def _pair_in(pair, pairs):
    a, b = pair
    return any((x == a and y == b) or (x == b and y == a) for x, y in (pairs or []))


def clearance_gate(caches, spec):
    method = ("exact triangle-pair intersection test between parts, then exact minimum distance (point-triangle and "
              "edge-edge) on candidate pairs within the vertex-distance bound; ray parity for nesting")
    if len(caches) < 2:
        return G("N/A", method, {}, {"reason": "single part"})
    minc = spec["min_clearance_m"]
    pairs, statuses = [], []
    for A, B in itertools.combinations(caches, 2):
        eps = max(A["eps"], B["eps"])
        I, J = candidate_pairs(A["T"], B["T"], eps)
        sub, loc = classify_general(A["T"][I], B["T"][J], eps)
        kinds = np.array([SUB_KIND[s] for s in sub], int) if len(sub) else np.zeros(0, int)
        n_cross, n_contact = int((kinds == 2).sum()), int((kinds == 1).sum())
        tree = cKDTree(np.unique(B["T"].reshape(-1, 3), axis=0))
        bound = float(tree.query(np.unique(A["T"].reshape(-1, 3), axis=0), k=1)[0].min())
        I2, J2 = candidate_pairs(A["T"], B["T"], bound + eps)
        d, pa, pb = triangle_distance(A["T"][I2], B["T"][J2])
        k = int(d.argmin()) if len(d) else None
        dist = float(d[k]) if k is not None else bound
        if n_cross or n_contact:
            dist = 0.0 if n_cross else min(dist, eps)
        nested = False
        if not n_cross and not n_contact:
            for X, Y in ((A, B), (B, A)):
                if Y["watertight"] and inside_solid(X["T"][:1].mean(1), Y["T"], 1e-7 * Y["diag"])[0]:
                    nested = True
        pair = (A["name"], B["name"])
        allowed_c, allowed_i = _pair_in(pair, spec["allowed_contacts"]), _pair_in(pair, spec["allowed_intersections"])
        rec = {"parts": list(pair), "min_distance_m": dist, "crossing_pairs": n_cross, "contact_pairs": n_contact,
               "nested": nested, "allowed_contact": allowed_c, "allowed_intersection": allowed_i,
               "closest_points_m": [pa[k].tolist(), pb[k].tolist()] if k is not None else None}
        if n_cross:
            rec["crossing_location_m"] = loc[np.nonzero(kinds == 2)[0][0]].tolist()
        if n_cross or nested:
            st = "PASS" if allowed_i else "FAIL"
            rec["verdict"] = "intersection allowed by spec" if allowed_i else "parts intersect"
        elif n_contact or dist <= eps:
            if allowed_c or allowed_i:
                st, rec["verdict"] = "PASS", "contact allowed by spec"
            elif minc is None:
                st, rec["verdict"] = "UNKNOWN", "parts touch; spec gives no min_clearance_m or allowance"
            else:
                st, rec["verdict"] = "FAIL", "parts touch where clearance is required"
        elif minc is None:
            st, rec["verdict"] = "UNKNOWN", "no min_clearance_m in spec"
        else:
            st = "PASS" if dist >= minc else "FAIL"
            rec["verdict"] = "clearance met" if st == "PASS" else "clearance below minimum"
        rec["status"] = st
        pairs.append(rec)
        statuses.append(st)
    return G(worst(statuses), method, {"min_clearance_m": minc, "allowed_contacts": spec["allowed_contacts"],
                                       "allowed_intersections": spec["allowed_intersections"]}, {"pairs": pairs})


def assembly_connectivity(names, spec):
    exp_names = list((spec["parts"] or {}).keys())
    exp_n = (spec["assembly"] or {}).get("expected_parts")
    ev = {"parts_found": names, "count": len(names)}
    if not exp_names and exp_n is None:
        return G("N/A", "part census", {}, dict(ev, reason="spec names no parts and no expected_parts"))
    missing = [n for n in exp_names if n not in names] if not (len(exp_names) == 1 and len(names) == 1) else []
    ev["missing_parts"] = missing
    ev["unexpected_parts"] = [n for n in names if exp_names and n not in exp_names and not (len(exp_names) == 1 and len(names) == 1)]
    ok = not missing and (exp_n is None or exp_n == len(names))
    return G("PASS" if ok else "FAIL", "part census against spec.parts and assembly.expected_parts",
             {"expected_parts": exp_n if exp_n is not None else len(exp_names), "names": exp_names}, ev)


# ----------------------------------------------------------------------------- glTF reading (skins)

COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def read_gltf(path):
    path = Path(path)
    data = path.read_bytes()
    if data[:4] == b"glTF":
        _, _, total = struct.unpack_from("<III", data, 0)
        off, js, bins = 12, None, []
        while off < min(total, len(data)):
            ln, typ = struct.unpack_from("<II", data, off)
            chunk = data[off + 8: off + 8 + ln]
            if typ == 0x4E4F534A:
                js = json.loads(chunk.decode("utf-8"))
            elif typ == 0x004E4942:
                bins.append(chunk)
            off += 8 + ln
        buffers = []
        for i, b in enumerate(js.get("buffers", [])):
            buffers.append(bins[0] if (i == 0 and "uri" not in b and bins) else _load_uri(b.get("uri"), path))
        return js, buffers
    js = json.loads(data.decode("utf-8"))
    return js, [_load_uri(b.get("uri"), path) for b in js.get("buffers", [])]


def _load_uri(uri, path):
    if uri is None:
        return b""
    if uri.startswith("data:"):
        return base64.b64decode(uri.split(",", 1)[1])
    return (path.parent / uri).read_bytes()


def accessor(js, buffers, idx):
    acc = js["accessors"][idx]
    dt = np.dtype(COMP[acc["componentType"]]).newbyteorder("<")
    nc, count = NCOMP[acc["type"]], acc["count"]
    if "sparse" in acc:
        raise UsageError("sparse accessors are not supported for skin checks")
    if "bufferView" not in acc:
        arr = np.zeros((count, nc), dt)
    else:
        bv = js["bufferViews"][acc["bufferView"]]
        buf = buffers[bv.get("buffer", 0)]
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride") or dt.itemsize * nc
        arr = np.ndarray((count, nc), dtype=dt, buffer=buf, offset=off, strides=(stride, dt.itemsize)).copy()
    if acc.get("normalized"):
        info = np.iinfo(dt)
        return arr.astype(np.float64) / info.max, acc
    return arr, acc


def skin_census(path, character_parts, spec, part_names):
    js, buffers = read_gltf(path)
    char = spec.get("character") or {}
    nodes = js.get("nodes", [])
    skinned = {}
    for ni, node in enumerate(nodes):
        if "mesh" not in node:
            continue
        name = node.get("name", f"node_{ni}")
        rec = {"node": name, "skin": "skin" in node, "primitives": []}
        njoints = len(js["skins"][node["skin"]].get("joints", [])) if "skin" in node else 0
        rec["joints"] = njoints
        for pi, prim in enumerate(js["meshes"][node["mesh"]]["primitives"]):
            attrs = prim.get("attributes", {})
            sets = sorted(int(k.split("_")[1]) for k in attrs if k.startswith("JOINTS_"))
            pr = {"primitive": pi, "JOINTS_0": "JOINTS_0" in attrs, "WEIGHTS_0": "WEIGHTS_0" in attrs, "sets": len(sets)}
            if pr["JOINTS_0"] and pr["WEIGHTS_0"]:
                Ws, Js, ctype = [], [], None
                for s in sets:
                    if f"WEIGHTS_{s}" not in attrs:
                        continue
                    w, acc = accessor(js, buffers, attrs[f"WEIGHTS_{s}"])
                    j, _ = accessor(js, buffers, attrs[f"JOINTS_{s}"])
                    ctype = ctype or acc["componentType"]
                    Ws.append(w.astype(np.float64))
                    Js.append(j.astype(np.int64))
                W, Jn = np.concatenate(Ws, 1), np.concatenate(Js, 1)
                tol = char.get("weight_sum_tolerance")
                if tol is None:
                    tol = {5126: 1e-3, 5121: 2.0 / 255, 5123: 2.0 / 65535}.get(ctype, 1e-3)
                sums = W.sum(1)
                dev = np.abs(sums - 1)
                pr.update({"vertices": int(len(W)), "weight_component_type": ctype, "weight_sum_tolerance": tol,
                           "max_weight_sum_deviation": float(dev.max()) if len(dev) else 0.0,
                           "vertices_bad_sum": int((dev > tol).sum()), "vertices_zero_influence": int((W.max(1) <= 0).sum()),
                           "joint_index_out_of_range": int(((Jn >= njoints) & (W > 0)).sum()),
                           "max_influences": int((W > 0).sum(1).max()) if len(W) else 0,
                           "bad_sum_sample_vertices": np.nonzero(dev > tol)[0][:8].tolist()})
            rec["primitives"].append(pr)
        skinned[name] = rec
    results, statuses = {}, []
    for name in character_parts:
        rec = skinned.get(name)
        if rec is None and len(character_parts) == 1:
            cands = [r for r in skinned.values() if r["skin"]]
            rec = cands[0] if len(cands) == 1 else None
        if rec is None:
            results[name] = {"status": "FAIL", "reason": "no glTF mesh node with this name carries a skin"}
            statuses.append("FAIL")
            continue
        problems = []
        if not rec["skin"]:
            problems.append("node has no skin")
        for pr in rec["primitives"]:
            if not (pr["JOINTS_0"] and pr["WEIGHTS_0"]):
                problems.append(f"primitive {pr['primitive']} lacks JOINTS_0/WEIGHTS_0")
                continue
            if pr["vertices_bad_sum"]:
                problems.append(f"primitive {pr['primitive']}: {pr['vertices_bad_sum']} vertices with weight sum off 1 by more than {pr['weight_sum_tolerance']:.3g}")
            if pr["vertices_zero_influence"]:
                problems.append(f"primitive {pr['primitive']}: {pr['vertices_zero_influence']} vertices with zero influence")
            if pr["joint_index_out_of_range"]:
                problems.append(f"primitive {pr['primitive']}: joint indices beyond the skin")
        exp_j = char.get("expected_joints")
        if exp_j is not None and rec["joints"] != exp_j:
            problems.append(f"skeleton has {rec['joints']} joints, spec expects {exp_j}")
        st = "FAIL" if problems else "PASS"
        results[name] = dict(rec, status=st, problems=problems, expected_joints=exp_j)
        statuses.append(st)
    return worst(statuses), results


# ----------------------------------------------------------------------------- delivery

def round_trip(parts, up):
    """Export the parts as GLB (metres, +Y up) to a temp folder, reload, compare per part."""
    M = UP_TO_Y[up]
    scene = trimesh.Scene()
    for p in parts:
        scene.add_geometry(trimesh.Trimesh(p["V"] @ M.T, p["F"], process=False), node_name=p["name"], geom_name=p["name"] + "__geom")
    with tempfile.TemporaryDirectory(prefix="meshgate_rt_") as td:
        f = Path(td) / "roundtrip.glb"
        f.write_bytes(scene.export(file_type="glb"))
        js, _ = read_gltf(f)
        back = trimesh.load(str(f), process=False)
        size = f.stat().st_size
    got = {}
    if isinstance(back, trimesh.Scene):
        for node in back.graph.nodes_geometry:
            T, g = back.graph[node]
            geom = back.geometry[g]
            got[str(node)] = (np.asarray(geom.vertices, float) @ T[:3, :3].T + T[:3, 3], np.asarray(geom.faces))
    else:
        got[parts[0]["name"]] = (np.asarray(back.vertices, float), np.asarray(back.faces))
    per, worst_res = {}, 0.0
    ok = True
    for p in parts:
        Vy = p["V"] @ M.T
        if p["name"] not in got:
            per[p["name"]] = {"status": "FAIL", "reason": "part missing after reload"}
            ok = False
            continue
        Vb, Fb = got[p["name"]]
        rec = {"vertices": [len(Vy), len(Vb)], "faces": [len(p["F"]), len(Fb)]}
        if len(Vb):
            rb = np.abs(np.concatenate([Vb.min(0) - Vy.min(0), Vb.max(0) - Vy.max(0)]))
            rec["bounds_residual_m"] = float(rb.max())
            worst_res = max(worst_res, float(rb.max()))
        if len(Vb) == len(Vy):
            rec["max_vertex_residual_m"] = float(np.abs(Vb - Vy).max())
            worst_res = max(worst_res, rec["max_vertex_residual_m"])
        counts_ok = len(Vb) == len(Vy) and len(Fb) == len(p["F"])
        rec["counts_match"] = counts_ok
        ok = ok and counts_ok
        per[p["name"]] = rec
    allV = np.concatenate([p["V"] for p in parts])
    up_extent = float(np.ptp(allV @ M.T, axis=0)[1])
    return ok, worst_res, {"asset_version": js.get("asset", {}).get("version"), "bytes": size, "parts": per,
                           "y_extent_after_export_m": up_extent, "source_up_axis": up,
                           "axis_conversion": "none" if up == "+Y" else "(x, y, z) -> (x, z, -y)"}


def delivery_gate(parts, fmt, frame, spec, input_path, round_trip_override=None, extra=None):
    ev, statuses = {}, []
    gltf = fmt in ("glb", "gltf")
    if gltf:
        file_up = frame.get("file_up_axis", frame["up_axis"])
        ok = frame["metres_per_unit"] == 1.0 and file_up == "+Y"
        ev["units_axes"] = {"status": "PASS" if ok else "FAIL", "rule": "glTF is metres and +Y up by definition",
                            "metres_per_unit": frame["metres_per_unit"], "file_up_axis": file_up}
    else:
        ev["units_axes"] = {"status": "PASS", "rule": f"{fmt.upper()} carries no unit; the spec value is the contract",
                            "metres_per_unit": frame["metres_per_unit"], "up_axis": frame["up_axis"],
                            "up_axis_source": frame["up_axis_source"]}
    statuses.append(ev["units_axes"]["status"])
    if extra:
        for k, v in extra.items():
            ev[k] = v
            statuses.append(v["status"])
    if round_trip_override is not None:
        ev["round_trip"] = round_trip_override
        statuses.append(round_trip_override["status"])
    else:
        tol = spec["round_trip_tolerance_m"]
        ok, res, rt = round_trip(parts, frame["up_axis"])
        st = "PASS" if ok and res <= tol else "FAIL"
        ev["round_trip"] = dict(rt, status=st, max_residual_m=res, tolerance_m=tol,
                                method="trimesh GLB export to a temp folder, reload with process=False, compare counts, bounds and vertices")
        statuses.append(st)
    chars = [p["name"] for p in parts if p["profile"] == "character"]
    if chars:
        if gltf:
            st, res = skin_census(input_path, chars, spec, [p["name"] for p in parts])
            ev["skin"] = {"status": st, "parts": res, "method": "JOINTS_0/WEIGHTS_0 read from the glTF accessors"}
        else:
            ev["skin"] = {"status": "FAIL", "reason": f"{fmt.upper()} cannot carry skin weights; character profile needs glTF"}
        statuses.append(ev["skin"]["status"])
    else:
        ev["skin"] = {"status": "N/A", "reason": "no character-profile part"}
    eng = spec.get("target_engine")
    evp = spec.get("target_evidence")
    tp = {"engine": eng}
    if evp:
        evf = Path(evp)
        if not evf.is_absolute() and spec["_path"] is not None:
            evf = spec["_path"].parent / evf
        if evf.is_file():
            data = json.loads(evf.read_text(encoding="utf-8"))
            claimed = data.get("status")
            tp.update({"status": claimed if claimed in ("PASS", "FAIL") else "UNKNOWN", "evidence_path": evf.as_posix(),
                       "evidence_sha256": sha256_file(evf), "claimed": data,
                       "note": "supplied evidence; meshgate did not run the target engine"})
        else:
            tp.update({"status": "UNKNOWN", "reason": f"target_evidence not found: {evp}"})
    else:
        tp.update({"status": "UNKNOWN", "reason": "no target-engine playback evidence supplied; meshgate cannot run the target engine"})
    tp["counted"] = bool(spec.get("_playback_required"))
    if not tp["counted"]:
        tp["note"] = ("spec names no target_engine and does not require target playback, so playback is not part of this "
                      "contract and does not set the gate")
    ev["target_playback"] = tp
    if tp["counted"]:
        statuses.append(tp["status"])
    return G(worst(statuses), "units and axes, GLB round trip, skin census (character), target playback evidence",
             {"round_trip_tolerance_m": spec["round_trip_tolerance_m"]}, ev)


# ----------------------------------------------------------------------------- report

def runtime_gate_from(runtime_report, spec):
    if runtime_report is None:
        return G("UNKNOWN", "Blender probe", {}, {"reason": "no runtime evidence supplied (run meshgate probe and pass --runtime)"})
    g = runtime_report.get("gate") if isinstance(runtime_report, dict) else None
    if not g:
        return G("UNKNOWN", "Blender probe", {}, {"reason": "runtime evidence has no gate"})
    return copy.deepcopy(g)


def run_checks(parts, frame, fmt, spec, input_info, stage="file", runtime_report=None, contact_sheet=None,
               round_trip_override=None, delivery_extra=None):
    """Run every gate on loaded parts and build the report."""
    t0 = time.time()
    n = len(parts)
    report_parts, caches = {}, []
    for p in parts:
        ps = part_spec(spec, p["name"], n)
        p["profile"] = ps["profile"]
        gates, cache = analyse_part(p, ps, spec, n)
        report_parts[p["name"]] = {"profile": ps["profile"], "in_spec": ps["_in_spec"], "mirrored_transform": p["mirrored"],
                                   "vertices": int(len(p["V"])), "faces": int(len(p["F"])), "gates": gates}
        if cache:
            caches.append(cache)
    asm = {}
    asm["runtime"] = runtime_gate_from(runtime_report, spec)
    allV = [p["V"] for p in parts if p["V"].ndim == 2 and len(p["V"]) and np.isfinite(p["V"]).all()]
    asm_bounds = (spec["assembly"] or {}).get("bounds_m")
    asm_frame = (spec["assembly"] or {}).get("frame", spec["frame"])
    if asm_bounds is None and spec.get("bounds_m") is not None:
        asm_bounds = spec["bounds_m"]
    if allV and len(allV) == len(parts):
        asm["dimensions"] = dimension_gate(np.concatenate(allV), asm_bounds, asm_frame, spec["tolerance_abs_m"],
                                           spec["tolerance_rel"], spec, part_level=False)
    else:
        asm["dimensions"] = G("UNKNOWN", "skipped", {}, {"reason": "a part failed numeric hygiene"})
    asm["connectivity"] = assembly_connectivity([p["name"] for p in parts], spec)
    asm["thickness_clearance"] = clearance_gate(caches, spec) if len(caches) == len(parts) else G(
        "UNKNOWN", "skipped", {}, {"reason": "a part failed numeric hygiene"})
    if len(caches) == len(parts):
        asm["delivery"] = delivery_gate(parts, fmt, frame, spec, input_info.get("path"), round_trip_override, delivery_extra)
    else:
        asm["delivery"] = G("UNKNOWN", "skipped", {}, {"reason": "a part failed numeric hygiene"})

    required = list(spec["required_checks"])
    if runtime_report is not None and "runtime" not in required:
        required.append("runtime")
    rolled = {}
    for g in GATES:
        sts = [rp["gates"][g]["status"] for rp in report_parts.values() if g in rp["gates"]]
        if g in asm:
            sts.append(asm[g]["status"])
        rolled[g] = {"status": worst(sts), "required": g in required}
    req_st = [rolled[g]["status"] for g in required]
    overall = "FAIL" if "FAIL" in req_st else ("NEEDS_REVIEW" if "UNKNOWN" in req_st else "PASS")
    advisory = [g for g in GATES if g not in required and rolled[g]["status"] == "FAIL"]
    notes = ["Visual acceptance is a separate human gate; numeric gates cannot prove artistic quality.",
             "Wall thickness is sampled by rays, not exhaustive."]
    if advisory:
        notes.append(f"Gates that failed but are not required: {advisory}.")
    sheet = None
    if contact_sheet:
        cs = Path(contact_sheet)
        sheet = {"path": cs.as_posix(), "sha256": sha256_file(cs) if cs.is_file() else None, "exists": cs.is_file()}
    return {
        "kind": "check", "tool": "meshgate", "tool_version": TOOL_VERSION, "versions": versions(), "stage": stage,
        "input": input_info,
        "spec": {"path": spec["_path"].as_posix() if spec["_path"] else None, "sha256": spec["_raw_sha256"],
                 "canonical_sha256": spec["_sha256"], "asset_id": spec.get("asset_id")},
        "frame": dict(frame, name=spec["frame"]),
        "required_checks": required, "parts": report_parts, "assembly": {"parts": [p["name"] for p in parts], "gates": asm},
        "gates": rolled, "overall_status": overall, "exit_code": EXIT[overall],
        "visual_review": "pending", "contact_sheet": sheet, "notes": notes, "seconds": round(time.time() - t0, 3),
    }


def input_info(path, fmt, stage):
    path = Path(path)
    return {"path": path.as_posix(), "format": fmt, "sha256": sha256_file(path), "bytes": path.stat().st_size}


def check_file(mesh, spec, runtime=None, contact_sheet=None):
    spec = load_spec(spec)
    parts, frame, fmt = load_parts(mesh, spec)
    rt = None
    if runtime:
        rp = Path(runtime)
        if not rp.is_file():
            raise UsageError(f"runtime evidence not found: {rp}")
        rt = json.loads(rp.read_text(encoding="utf-8"))
    return run_checks(parts, frame, fmt, spec, input_info(mesh, fmt, "file"), "file", rt, contact_sheet)


def check_arrays(V, F, spec=None, name="part", fmt="ply"):
    """Library entry for in-memory arrays (no file). Units: V already in metres."""
    spec = load_spec(spec if spec is not None else {})
    if spec["metres_per_unit"] is None:
        spec["metres_per_unit"] = 1.0
    part = {"name": name, "V": np.asarray(V, dtype=np.float64), "F": np.asarray(F), "mirrored": False}
    frame = {"metres_per_unit": 1.0, "metres_per_unit_source": "caller (arrays in metres)", "up_axis": spec["up_axis"] or "+Y",
             "up_axis_source": "spec" if spec["up_axis"] else "default for arrays", "space": "caller arrays, metres"}
    info = {"path": None, "format": "arrays", "sha256": sha256_bytes(part["V"].tobytes() + np.asarray(F).tobytes()), "bytes": None}
    return run_checks([part], frame, fmt, spec, info, "arrays")


# ----------------------------------------------------------------------------- Blender

def run_blender(args, blend=None, timeout=900):
    exe = blender_path()
    if not Path(exe).is_file():
        raise UsageError(f"Blender not found at {exe}; set BLENDER")
    argv = [exe, "--background", "--factory-startup", "--disable-autoexec"]
    if blend:
        argv.append(str(blend))
    argv += ["--python-exit-code", "1", "--python", str(DRIVER), "--"] + [str(a) for a in args]
    t0 = time.time()
    r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"Blender exited {r.returncode}: {(r.stdout + r.stderr)[-1500:]}")
    return r, round(time.time() - t0, 2)


def probe(expect_version, out, skip_gpu=True):
    with tempfile.TemporaryDirectory(prefix="meshgate_probe_") as td:
        raw = Path(td) / "probe.json"
        args = ["probe", "--out", raw] + (["--skip-gpu"] if skip_gpu else [])
        r, secs = run_blender(args)
        info = json.loads(raw.read_text(encoding="utf-8"))
    got = ".".join(str(x) for x in info["version"])
    ok = got == expect_version
    gate = G("PASS" if ok else "FAIL", "bpy.app.version from a background Blender run (--factory-startup --python-exit-code 1)",
             {"expected_version": expect_version}, {"version": got, "executable": info.get("executable"),
                                                     "build_hash": info.get("build_hash"), "exit_code": r.returncode})
    status = "PASS" if ok else "FAIL"
    rep = {"kind": "runtime", "tool": "meshgate", "tool_version": TOOL_VERSION, "versions": versions(),
           "expected_version": expect_version, "runtime": info, "seconds": secs, "gate": gate,
           "overall_status": status, "exit_code": EXIT[status]}
    write_json(out, rep)
    return rep


def to_blender_frame(V, up):
    """Map a part from its file frame to Blender's +Z-up world."""
    if up == "+Z":
        return V.copy()
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)  # glTF +Y up -> Blender +Z up


def blender_check(inp, spec_path, out, work=None, objects=None):
    inp, out = Path(inp), Path(out)
    if not inp.is_file():
        raise UsageError(f"input not found: {inp}")
    if inp.suffix.lower() not in (".blend", ".py"):
        raise UsageError("blender-check takes a .blend file or a .py build script")
    spec = load_spec(spec_path)
    bspec = spec.get("blender") or {}
    work = Path(work) if work else out.parent / (out.stem + "_work")
    if work.resolve() == inp.parent.resolve():
        raise UsageError("work folder must not be the input's folder")
    work.mkdir(parents=True, exist_ok=True)
    objs = objects or bspec.get("objects") or []
    args = ["evaluate", "--out-dir", work.resolve(), "--objects", ",".join(objs)]
    if inp.suffix.lower() == ".py":
        args += ["--build", inp.resolve()]
    r, secs = run_blender(args, blend=inp.resolve() if inp.suffix.lower() == ".blend" else None)
    meta = json.loads((work / "evaluated.json").read_text(encoding="utf-8"))
    arrays = np.load(work / "evaluated.npz")
    scale = spec["metres_per_unit"] if spec["metres_per_unit"] is not None else 1.0
    ev_parts = [{"name": o["name"], "V": arrays[f"V{i}"].astype(np.float64) * scale, "F": arrays[f"F{i}"].astype(np.int64),
                 "mirrored": False} for i, o in enumerate(meta["objects"])]
    if not ev_parts:
        raise UsageError("the scene has no mesh objects to check")
    exp_ver = bspec.get("expect_version")
    got_ver = ".".join(str(x) for x in meta["runtime"]["version"])
    rt_gate = G("PASS" if exp_ver == got_ver else ("FAIL" if exp_ver else "UNKNOWN"), "bpy.app.version recorded inside the run",
                {"expected_version": exp_ver}, {"version": got_ver, "executable": meta["runtime"]["executable"],
                                                 "build_hash": meta["runtime"]["build_hash"],
                                                 "reason": None if exp_ver else "spec.blender.expect_version not set"})
    runtime_report = {"gate": rt_gate}
    spec_eval = copy.deepcopy(spec)
    spec_eval["_path"], spec_eval["_raw_sha256"], spec_eval["_sha256"] = spec["_path"], spec["_raw_sha256"], spec["_sha256"]
    frame_ev = {"metres_per_unit": scale, "metres_per_unit_source": "spec" if spec["metres_per_unit"] else "Blender unit = 1 m",
                "up_axis": "+Z", "up_axis_source": "Blender world", "space": "Blender world space (matrix_world applied), evaluated depsgraph",
                "scene_unit_scale_length": meta["scene"]["scale_length"]}
    # exported stage: load the GLB, map +Y up back to Blender +Z up so both stages share one frame
    glb = work / "export.glb"
    ex_parts, ex_frame, fmt = load_parts(glb, dict(spec, metres_per_unit=1.0, up_axis="+Y"))
    for p in ex_parts:
        p["V"] = to_blender_frame(p["V"], "+Y")
    ex_frame = dict(ex_frame, up_axis="+Z", file_up_axis="+Y", up_axis_source="glTF +Y mapped back to Blender +Z for comparison",
                    space="exported GLB, node transforms applied, mapped to Blender world axes")
    # round trip: evaluated vs exported, same frame
    tol, rel = spec["round_trip_tolerance_m"], spec["round_trip_rel"]
    exp_by = {p["name"]: p for p in ex_parts}
    per, sts = {}, []
    for p in ev_parts:
        q = exp_by.get(p["name"])
        if q is None:
            per[p["name"]] = {"status": "FAIL", "reason": "object missing from the export"}
            sts.append("FAIL")
            continue
        rb = float(np.abs(np.concatenate([q["V"].min(0) - p["V"].min(0), q["V"].max(0) - p["V"].max(0)])).max())
        diag = float(np.linalg.norm(np.ptp(p["V"], 0)))
        lp, _ = weld(p["V"], 1e-6 * diag)
        lq, _ = weld(q["V"], 1e-6 * diag)
        wp, wq = len(np.unique(lp[p["F"]])), len(np.unique(lq[q["F"]]))
        va, vb = signed_volume(p["V"], p["F"]), signed_volume(q["V"], q["F"])
        aa, ab = mesh_area(p["V"], p["F"]), mesh_area(q["V"], q["F"])
        rec = {"triangles": [len(p["F"]), len(q["F"])], "welded_vertices": [wp, wq], "raw_vertices": [len(p["V"]), len(q["V"])],
               "bounds_residual_m": rb, "volume_m3": [va, vb], "area_m2": [aa, ab],
               "volume_rel_diff": abs(va - vb) / max(abs(va), 1e-300), "area_rel_diff": abs(aa - ab) / max(aa, 1e-300),
               "y_extent_in_glb_vs_blender_z_m": [float(np.ptp(q["V"][:, 2])), float(np.ptp(p["V"][:, 2]))]}
        ok = (rb <= tol and len(p["F"]) == len(q["F"]) and wp == wq and rec["area_rel_diff"] <= rel
              and (rec["volume_rel_diff"] <= rel or abs(va) < 1e-18))
        rec["status"] = "PASS" if ok else "FAIL"
        per[p["name"]] = rec
        sts.append(rec["status"])
    rt = G(worst(sts), "evaluated depsgraph mesh vs exported GLB reloaded with trimesh, same frame: bounds, triangles, welded vertices, area, volume",
           {"bounds_tolerance_m": tol, "relative_tolerance": rel, "counts": "equal"}, {"objects": per, "stages": ["evaluated", "exported"]})
    rt_override = dict(rt["evidence"], status=rt["status"], method=rt["method"], tolerance_m=tol)
    ev_info = {"path": inp.as_posix(), "format": inp.suffix.lower().lstrip("."), "sha256": sha256_file(inp), "bytes": inp.stat().st_size}
    rep_ev = run_checks(ev_parts, frame_ev, "blend", spec_eval, ev_info, "evaluated", runtime_report, round_trip_override=rt_override)
    axes = {"status": "PASS" if all(abs(v["y_extent_in_glb_vs_blender_z_m"][0] - v["y_extent_in_glb_vs_blender_z_m"][1]) <= tol
                                    for v in per.values() if "y_extent_in_glb_vs_blender_z_m" in v) else "FAIL",
            "rule": "the GLB's +Y extent equals Blender's +Z extent (glTF is +Y up)"}
    rep_ex = run_checks(ex_parts, ex_frame, "glb", spec_eval, input_info(glb, "glb", "exported"), "exported", runtime_report,
                        delivery_extra={"y_up": axes})
    sts = [rep_ev["overall_status"], rep_ex["overall_status"], "FAIL" if rt["status"] == "FAIL" else
           ("NEEDS_REVIEW" if rt["status"] == "UNKNOWN" else "PASS")]
    overall = "FAIL" if "FAIL" in sts else ("NEEDS_REVIEW" if "NEEDS_REVIEW" in sts else "PASS")
    rep = {"kind": "blender-check", "tool": "meshgate", "tool_version": TOOL_VERSION, "versions": versions(),
           "input": ev_info, "spec": rep_ev["spec"], "runtime": meta["runtime"], "export_settings": meta["export_settings"],
           "objects": meta["objects"], "work_dir": work.as_posix(), "blender_seconds": secs,
           "stages": {"evaluated": rep_ev, "exported": rep_ex}, "round_trip": rt,
           "overall_status": overall, "exit_code": EXIT[overall], "visual_review": "pending", "contact_sheet": None}
    write_json(out, rep)
    return rep


VIEWS = ("front", "rear", "left", "right", "top", "three_quarter")


def contact_sheet(mesh, out, spec_path=None, res=360, samples=16, work=None):
    from PIL import Image, ImageDraw, ImageFont
    mesh, out = Path(mesh), Path(out)
    spec = load_spec(spec_path) if spec_path else load_spec({})
    if spec["metres_per_unit"] is None and FORMATS.get(mesh.suffix.lower()) not in ("glb", "gltf"):
        spec["metres_per_unit"] = 1.0  # a picture only; units do not change what it shows
    parts, frame, fmt = load_parts(mesh, spec)
    own_tmp = work is None
    work = Path(tempfile.mkdtemp(prefix="meshgate_sheet_")) if own_tmp else Path(work)
    work.mkdir(parents=True, exist_ok=True)
    try:
        arrs = {}
        for i, p in enumerate(parts):
            arrs[f"V{i}"] = to_blender_frame(p["V"], frame["up_axis"])
            arrs[f"F{i}"] = p["F"].astype(np.int64)
        np.savez(work / "parts.npz", **arrs)
        (work / "parts.json").write_text(json.dumps({"names": [p["name"] for p in parts]}), encoding="utf-8")
        r, secs = run_blender(["sheet", "--parts", (work / "parts.npz").resolve(), "--out-dir", work.resolve(),
                               "--res", res, "--samples", samples])
        meta = json.loads((work / "sheet.json").read_text(encoding="utf-8"))
        label_h, pad = 28, 4
        W = 3 * res + 4 * pad
        H = 2 * (res + label_h) + 3 * pad + 30
        sheet = Image.new("RGB", (W, H), (236, 236, 236))
        draw = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.load_default(size=16)
        except TypeError:
            font = ImageFont.load_default()
        for k, v in enumerate(VIEWS):
            img = Image.open(work / f"view_{v}.png").convert("RGB")
            x = pad + (k % 3) * (res + pad)
            y = pad + (k // 3) * (res + label_h + pad)
            draw.text((x + 4, y + 5), v.replace("_", "-"), fill=(30, 30, 30), font=font)
            sheet.paste(img, (x, y + label_h))
        draw.text((pad + 4, H - 26), f"{mesh.name}  |  orthographic, every view {meta['ortho_scale_m'] * 1000:.1f} mm wide  |  "
                  "Cycles CPU  |  evidence for human review, not a pass", fill=(60, 60, 60), font=font)
        out.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out)
        side = {"kind": "contact-sheet", "tool": "meshgate", "tool_version": TOOL_VERSION, "versions": versions(),
                "input": input_info(mesh, fmt, "file"), "output": {"path": out.as_posix(), "sha256": sha256_file(out),
                                                                   "width": W, "height": H},
                "views": list(VIEWS), "tile_px": res, "label_px": label_h, "pad_px": pad, "render": meta, "blender_seconds": secs,
                "visual_review": "pending", "note": "A contact sheet is evidence for a human visual review, never a pass by itself."}
        write_json(out.with_suffix(".json"), side)
        return side
    finally:
        if own_tmp:
            shutil.rmtree(work, ignore_errors=True)


# ----------------------------------------------------------------------------- CLI

class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        sys.exit(EXIT_USAGE)


def _guard_out(out, *inputs):
    for i in inputs:
        if i and Path(out).resolve() == Path(i).resolve():
            raise UsageError("output must not overwrite an input")


def main(argv=None):
    ap = Parser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", parser_class=Parser)
    c = sub.add_parser("check", help="numeric gates on a mesh file")
    c.add_argument("mesh")
    c.add_argument("--spec", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--runtime", help="runtime.json from meshgate probe")
    c.add_argument("--contact-sheet", help="path of a contact sheet to reference for the visual review")
    p = sub.add_parser("probe", help="record the Blender runtime and compare its version")
    p.add_argument("--expect-version", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--gpu-probe", action="store_true", help="also open a tiny offscreen to test the gpu module in background (touches the GPU; off by default so a leased GPU is left alone)")
    b = sub.add_parser("blender-check", help="evaluate a .blend or build script in Blender, export GLB, check both stages")
    b.add_argument("input")
    b.add_argument("--spec", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--work")
    b.add_argument("--objects", nargs="*")
    s = sub.add_parser("contact-sheet", help="six orthographic views rendered on CPU, tiled into one PNG")
    s.add_argument("mesh")
    s.add_argument("--out", required=True)
    s.add_argument("--spec")
    s.add_argument("--res", type=int, default=360)
    s.add_argument("--samples", type=int, default=16)
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.error("choose a subcommand: check, probe, blender-check or contact-sheet")
    try:
        if a.cmd == "check":
            _guard_out(a.out, a.mesh, a.spec)
            rep = check_file(a.mesh, a.spec, a.runtime, a.contact_sheet)
            write_json(a.out, rep)
            print(json.dumps({"overall_status": rep["overall_status"], "gates": {k: v["status"] for k, v in rep["gates"].items()}}))
            return rep["exit_code"]
        if a.cmd == "probe":
            if not re.fullmatch(r"\d+\.\d+\.\d+", a.expect_version):
                raise UsageError("--expect-version must look like X.Y.Z")
            rep = probe(a.expect_version, a.out, not a.gpu_probe)
            print(json.dumps({"overall_status": rep["overall_status"], "version": rep["gate"]["evidence"]["version"]}))
            return rep["exit_code"]
        if a.cmd == "blender-check":
            _guard_out(a.out, a.input, a.spec)
            rep = blender_check(a.input, a.spec, a.out, a.work, a.objects)
            print(json.dumps({"overall_status": rep["overall_status"], "round_trip": rep["round_trip"]["status"]}))
            return rep["exit_code"]
        if a.cmd == "contact-sheet":
            _guard_out(a.out, a.mesh)
            side = contact_sheet(a.mesh, a.out, a.spec, a.res, a.samples)
            print(json.dumps({"sheet": side["output"]["path"], "visual_review": "pending"}))
            return 0
    except UsageError as e:
        print(f"meshgate: {e}", file=sys.stderr)
        return EXIT_USAGE
    except RuntimeError as e:
        print(f"meshgate: {e}", file=sys.stderr)
        return 1
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())

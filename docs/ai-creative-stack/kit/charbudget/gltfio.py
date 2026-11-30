"""Small glTF 2.0 reader and writer, with animation evaluation and skinning. numpy only (Pillow for images).

Reads .glb and .gltf: every accessor type and component type, MAT2/MAT3 column padding, interleaved views,
sparse accessors, normalized integers, data URIs, external buffers and embedded or external images.
Compressed geometry (Draco, meshopt) is reported as unreadable, never guessed.

charbudget, springbake and atlaspack share this file.
"""
from __future__ import annotations

import base64
import io
import json
import struct
from pathlib import Path
from urllib.parse import unquote

import numpy as np

COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
GLB_MAGIC, CHUNK_JSON, CHUNK_BIN = 0x46546C67, 0x4E4F534A, 0x004E4942
COMPRESSED = ("KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_meshopt_compression")
ROLES = (("pbrMetallicRoughness", "baseColorTexture", "base_color"),
         ("pbrMetallicRoughness", "metallicRoughnessTexture", "metallic_roughness"),
         (None, "normalTexture", "normal"), (None, "occlusionTexture", "occlusion"), (None, "emissiveTexture", "emissive"))
SRGB_ROLES = ("base_color", "emissive")
NORMALIZE = {5120: 127, 5121: 255, 5122: 32767, 5123: 65535, 5125: 4294967295}


class GltfError(Exception):
    """The file cannot be read as glTF 2.0."""


class Unreadable(GltfError):
    """The data exists but this reader cannot decode it (compressed or missing). The result is UNKNOWN."""


def element_layout(ctype, atype):
    """Byte size of one element and the byte offset of each component, with MAT2/MAT3 column alignment."""
    size = COMPONENT[ctype]().itemsize
    if atype in ("MAT2", "MAT3", "MAT4"):
        n = {"MAT2": 2, "MAT3": 3, "MAT4": 4}[atype]
        col = (n * size + 3) // 4 * 4  # columns start on 4-byte boundaries
        return col * n, [c * col + r * size for c in range(n) for r in range(n)]
    n = NCOMP[atype]
    return n * size, [i * size for i in range(n)]


class Gltf:
    def __init__(self, js=None, path=None):
        self.js = js if js is not None else {"asset": {"version": "2.0", "generator": "ai-creative-stack kit gltfio"},
                                             "scene": 0, "scenes": [{"nodes": []}], "nodes": []}
        self.path = Path(path) if path else None
        self.buffers = []   # bytearrays, or an Unreadable

    # ------------------------------------------------------------------ reading
    @classmethod
    def load(cls, path):
        path = Path(path)
        if not path.is_file():
            raise GltfError(f"no such file: {path.name}")
        raw = path.read_bytes()
        bin_chunk = None
        if raw[:4] == b"glTF":
            if len(raw) < 20:
                raise GltfError("GLB header is truncated")
            _, version, total = struct.unpack_from("<III", raw, 0)
            if version != 2:
                raise GltfError(f"GLB version {version} is not 2")
            if total != len(raw):
                raise GltfError(f"GLB header says {total} bytes, the file has {len(raw)}")
            off, js = 12, None
            while off + 8 <= total:
                clen, ctype = struct.unpack_from("<II", raw, off)
                if off + 8 + clen > total:
                    raise GltfError("a GLB chunk runs past the end of the file")
                data = raw[off + 8: off + 8 + clen]
                if ctype == CHUNK_JSON and js is None:
                    js = data
                elif ctype == CHUNK_BIN and bin_chunk is None:
                    bin_chunk = data
                off += 8 + clen
            if js is None:
                raise GltfError("GLB has no JSON chunk")
        else:
            js = raw
        try:
            doc = json.loads(js.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise GltfError(f"JSON does not parse: {e}") from None
        if not isinstance(doc, dict) or not str(doc.get("asset", {}).get("version", "")).startswith("2"):
            raise GltfError("not a glTF 2.x document")
        g = cls(doc, path)
        for i, b in enumerate(doc.get("buffers", [])):
            try:
                data = bin_chunk if (b.get("uri") is None and i == 0 and bin_chunk is not None) else g._uri(b.get("uri"))
                if len(data) < b.get("byteLength", 0):
                    raise Unreadable(f"buffer {i} has {len(data)} bytes, byteLength says {b.get('byteLength')}")
                g.buffers.append(bytearray(data))
            except Unreadable as e:
                g.buffers.append(e)
        return g

    def _uri(self, uri):
        if uri is None:
            raise Unreadable("buffer or image has no data")
        if uri.startswith("data:"):
            head, _, body = uri.partition(",")
            return base64.b64decode(body) if head.endswith(";base64") else unquote(body).encode("latin-1")
        if "://" in uri:
            raise Unreadable("remote URI is not fetched")
        rel = Path(unquote(uri))
        base = self.path.parent.resolve() if self.path else Path(".").resolve()
        p = (base / rel).resolve()
        if rel.is_absolute() or base not in p.parents:
            raise Unreadable(f"URI leaves the asset folder: {uri}")
        if not p.is_file():
            raise Unreadable(f"missing external file: {uri}")
        return p.read_bytes()

    def get(self, key):
        return self.js.get(key, [])

    def view_bytes(self, i):
        views = self.get("bufferViews")
        if not 0 <= i < len(views):
            raise GltfError(f"bufferView {i} does not exist")
        v = views[i]
        if any(e in v.get("extensions", {}) for e in COMPRESSED):
            raise Unreadable("compressed bufferView (meshopt)")
        if not 0 <= v["buffer"] < len(self.buffers):
            raise GltfError(f"buffer {v['buffer']} does not exist")
        buf = self.buffers[v["buffer"]]
        if isinstance(buf, Exception):
            raise buf
        off = v.get("byteOffset", 0)
        if off + v["byteLength"] > len(buf):
            raise GltfError(f"bufferView {i} runs past its buffer")
        return memoryview(buf)[off: off + v["byteLength"]], v.get("byteStride")

    def _read(self, view, offset, ctype, atype, count, what):
        data, stride = self.view_bytes(view)
        esize, offs = element_layout(ctype, atype)
        dt = np.dtype(COMPONENT[ctype]).newbyteorder("<")
        stride = stride or esize
        if count and offset + stride * (count - 1) + esize > len(data):
            raise GltfError(f"{what} reads past its bufferView")
        if count == 0:
            return np.zeros((0, len(offs)), dt)
        raw = np.frombuffer(data, np.uint8)
        # Gather bytes per element through the stride, then reinterpret per component.
        idx = offset + np.arange(count)[:, None, None] * stride + np.array(offs)[None, :, None] + np.arange(dt.itemsize)[None, None, :]
        return raw[idx].reshape(count, -1).copy().view(dt).reshape(count, len(offs))

    def raw_accessor(self, i):
        """The stored values, shape (count, components), in the stored component type."""
        accs = self.get("accessors")
        if not isinstance(i, int) or not 0 <= i < len(accs):
            raise GltfError(f"accessor {i} does not exist")
        a = accs[i]
        if a.get("componentType") not in COMPONENT or a.get("type") not in NCOMP:
            raise GltfError(f"accessor {i} has an unknown type {a.get('componentType')}/{a.get('type')}")
        if "bufferView" in a:
            out = self._read(a["bufferView"], a.get("byteOffset", 0), a["componentType"], a["type"], a["count"], f"accessor {i}")
        else:
            out = np.zeros((a["count"], NCOMP[a["type"]]), COMPONENT[a["componentType"]])
        sp = a.get("sparse")
        if sp:
            n = sp["count"]
            ii = self._read(sp["indices"]["bufferView"], sp["indices"].get("byteOffset", 0), sp["indices"]["componentType"], "SCALAR", n, f"accessor {i} sparse indices")[:, 0].astype(np.int64)
            vv = self._read(sp["values"]["bufferView"], sp["values"].get("byteOffset", 0), a["componentType"], a["type"], n, f"accessor {i} sparse values")
            if len(ii) and (ii.max() >= a["count"] or (np.diff(ii) <= 0).any()):
                raise GltfError(f"accessor {i} has bad sparse indices")
            out[ii] = vv
        return out

    def accessor(self, i):
        """Values as float64 with normalization applied, or int64 for unnormalized integers. SCALAR is 1-D."""
        raw = self.raw_accessor(i)
        a = self.get("accessors")[i]
        ct = a["componentType"]
        if ct == 5126:
            out = raw.astype(np.float64)
        elif a.get("normalized"):
            out = raw.astype(np.float64) / NORMALIZE[ct]
            if ct in (5120, 5122):
                out = np.maximum(out, -1.0)
        else:
            out = raw.astype(np.int64)
        return out[:, 0] if a["type"] == "SCALAR" else out

    def matrices(self, i):
        """MAT4 accessor as (n, 4, 4) row-major matrices (glTF stores columns)."""
        return self.accessor(i).reshape(-1, 4, 4).transpose(0, 2, 1)

    # ------------------------------------------------------------------ images
    def image_bytes(self, i):
        im = self.get("images")[i]
        if "bufferView" in im:
            return bytes(self.view_bytes(im["bufferView"])[0]), "embedded"
        uri = im.get("uri")
        return self._uri(uri), "data URI" if uri and uri.startswith("data:") else "external"

    def image_info(self, i):
        im = self.get("images")[i]
        rec = {"image": i, "name": im.get("name"), "width": None, "height": None, "channels": None, "bits": None,
               "file_bytes": None, "mime": im.get("mimeType"), "storage": None}
        try:
            data, rec["storage"] = self.image_bytes(i)
        except GltfError as e:
            rec["error"] = str(e)
            return rec
        rec["file_bytes"] = len(data)
        if data[:12] == b"\xabKTX 20\xbb\r\n\x1a\n":
            rec["mime"] = "image/ktx2"
            rec["width"], rec["height"] = struct.unpack_from("<II", data, 20)
            rec["ktx2_vk_format"], rec["ktx2_supercompression"] = struct.unpack_from("<I", data, 12)[0], struct.unpack_from("<I", data, 44)[0]
            return rec
        from PIL import Image
        try:
            with Image.open(io.BytesIO(data)) as p:
                rec["width"], rec["height"] = p.size
                rec["channels"] = len(p.getbands())
                rec["bits"] = 16 if p.mode.startswith("I;16") or p.mode == "I" else 8
                rec["mime"] = Image.MIME.get(p.format, rec["mime"])
        except Exception as e:  # Pillow raises several types for a bad file
            rec["error"] = f"image does not decode: {type(e).__name__}"
        return rec

    def image_array(self, i):
        """Pixels as uint8 (h, w, 4)."""
        from PIL import Image
        data, _ = self.image_bytes(i)
        with Image.open(io.BytesIO(data)) as p:
            return np.asarray(p.convert("RGBA"))

    def texture_image(self, ti):
        t = self.get("textures")[ti]
        if "source" in t:
            return t["source"]
        for e in t.get("extensions", {}).values():
            if isinstance(e, dict) and "source" in e:
                return e["source"]
        return None

    def material_textures(self, m):
        """[(role, textureInfo)] for one material dictionary, core slots plus any texture found in extensions."""
        out = []
        for group, key, role in ROLES:
            info = (m.get(group, {}) if group else m).get(key)
            if info:
                out.append((role, info))

        def walk(o, name):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k.lower().endswith("texture") and isinstance(v, dict) and "index" in v:
                        out.append((f"{name}.{k}", v))
                    else:
                        walk(v, name)
        for ename, e in m.get("extensions", {}).items():
            walk(e, ename)
        return out

    # ------------------------------------------------------------------ scene graph
    def parents(self):
        par = {}
        for i, n in enumerate(self.get("nodes")):
            for c in n.get("children", []):
                par[c] = i
        return par

    def order(self):
        """Node indices, parents first. Raises on a cycle."""
        nodes, par = self.get("nodes"), self.parents()
        out, seen = [], set()
        stack = [i for i in range(len(nodes)) if i not in par][::-1]
        while stack:
            i = stack.pop()
            if i in seen:
                raise GltfError("a node has two parents")
            seen.add(i)
            out.append(i)
            stack.extend(nodes[i].get("children", [])[::-1])
        if len(out) != len(nodes):
            raise GltfError("the node graph has a cycle")
        return out

    def trs(self, i):
        n = self.get("nodes")[i]
        if "matrix" in n:
            return decompose(np.array(n["matrix"], float).reshape(4, 4).T)
        return (np.array(n.get("translation", (0, 0, 0)), float), np.array(n.get("rotation", (0, 0, 0, 1)), float),
                np.array(n.get("scale", (1, 1, 1)), float))

    def node_by_name(self, name):
        return [i for i, n in enumerate(self.get("nodes")) if n.get("name") == name]

    def clip_index(self, name):
        return next((i for i, a in enumerate(self.get("animations")) if a.get("name") == name), None)

    def world(self, clip=None, times=None, override=None):
        """World matrices (T, nodes, 4, 4) at rest, or for an animation index sampled at times."""
        times = np.zeros(1) if times is None else np.atleast_1d(np.asarray(times, float))
        T, nodes = len(times), self.get("nodes")
        chan = {}
        if clip is not None:
            an = self.get("animations")[clip]
            for c in an["channels"]:
                ni, p = c["target"].get("node"), c["target"]["path"]
                if ni is not None and p in ("translation", "rotation", "scale"):
                    s = an["samplers"][c["sampler"]]
                    chan[(ni, p)] = sample(self.accessor(s["input"]), self.accessor(s["output"]), s.get("interpolation", "LINEAR"), times, p == "rotation")
        par = self.parents()
        W = np.zeros((T, len(nodes), 4, 4))
        for i in self.order():
            t, r, s = self.trs(i)
            t = chan.get((i, "translation"), np.broadcast_to(t, (T, 3)))
            r = chan.get((i, "rotation"), np.broadcast_to(r, (T, 4)))
            s = chan.get((i, "scale"), np.broadcast_to(s, (T, 3)))
            if override and i in override:
                r = override[i]
            L = compose(t, r, s)
            W[:, i] = W[:, par[i]] @ L if i in par else L
        return W

    def skin_matrices(self, skin, W):
        """(T, joints, 4, 4) joint matrices for skinning."""
        sk = self.get("skins")[skin]
        J = W[:, sk["joints"]]
        if "inverseBindMatrices" in sk:
            J = J @ self.matrices(sk["inverseBindMatrices"])[None, :len(sk["joints"])]
        return J

    def primitive_indices(self, pr):
        """Triangle list (n, 3) for a primitive, strips and fans expanded. None for points and lines."""
        mode = pr.get("mode", 4)
        if mode not in (4, 5, 6):
            return None
        if any(e in pr.get("extensions", {}) for e in COMPRESSED):
            raise Unreadable("Draco-compressed primitive")
        if "indices" in pr:
            ix = self.accessor(pr["indices"]).astype(np.int64)
        else:
            ix = np.arange(self.get("accessors")[pr["attributes"]["POSITION"]]["count"])
        if mode == 4:
            return ix[: len(ix) // 3 * 3].reshape(-1, 3)
        if len(ix) < 3:
            return np.zeros((0, 3), np.int64)
        if mode == 5:
            t = np.stack([ix[:-2], ix[1:-1], ix[2:]], 1)
            t[1::2] = t[1::2][:, [1, 0, 2]]
            return t
        return np.stack([np.full(len(ix) - 2, ix[0]), ix[1:-1], ix[2:]], 1)

    def influences(self, pr):
        """(joints, weights) with every JOINTS_n/WEIGHTS_n set side by side, or None."""
        at, js, ws = pr.get("attributes", {}), [], []
        n = 0
        while f"JOINTS_{n}" in at and f"WEIGHTS_{n}" in at:
            js.append(self.accessor(at[f"JOINTS_{n}"]))
            ws.append(self.accessor(at[f"WEIGHTS_{n}"]).astype(float))
            n += 1
        return (np.concatenate(js, 1).astype(np.int64), np.concatenate(ws, 1)) if js else None

    def deformed(self, node, pr, W, normals=False):
        """World positions (T, n, 3) of a primitive drawn by a node, skinned when the node has a skin.

        With normals=True returns (positions, normals, tangents); normals and tangents are None when absent."""
        at = pr["attributes"]
        P = self.accessor(at["POSITION"]).astype(float)
        nd = self.get("nodes")[node]
        inf = self.influences(pr) if "skin" in nd else None
        if inf is None:
            M = np.broadcast_to(W[:, node, None, :, :], (len(W), len(P), 4, 4))
        else:
            J = self.skin_matrices(nd["skin"], W)
            jj = np.clip(inf[0], 0, J.shape[1] - 1)
            M = np.zeros((len(W), len(P), 4, 4))
            for k in range(jj.shape[1]):
                M += inf[1][None, :, k, None, None] * J[:, jj[:, k]]
        pos = np.einsum("tnij,nj->tni", M[..., :3, :3], P) + M[..., :3, 3]
        if not normals:
            return pos
        nrm = tan = None
        if "NORMAL" in at:
            N = self.accessor(at["NORMAL"]).astype(float)
            nrm = np.einsum("tnij,nj->tni", M[..., :3, :3], N)  # rotations and uniform scale only
            nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-20)
        if "TANGENT" in at:
            A = self.accessor(at["TANGENT"]).astype(float)
            tan = np.einsum("tnij,nj->tni", M[..., :3, :3], A[:, :3])
            tan /= np.maximum(np.linalg.norm(tan, axis=-1, keepdims=True), 1e-20)
            tan = np.concatenate([tan, np.broadcast_to(A[None, :, 3:4], tan.shape[:2] + (1,))], -1)
        return pos, nrm, tan

    # ------------------------------------------------------------------ writing
    def single_buffer(self):
        """Merge every buffer into one and embed every image, so the document can be saved as one GLB."""
        merged, starts = bytearray(), []
        for b in self.buffers:
            if isinstance(b, Exception):
                raise b
            while len(merged) % 16:
                merged.append(0)
            starts.append(len(merged))
            merged += b
        for v in self.get("bufferViews"):
            v["byteOffset"] = v.get("byteOffset", 0) + starts[v["buffer"]]
            v["buffer"] = 0
        self.buffers = [merged]
        for im in self.get("images"):
            if "uri" in im:
                data = self._uri(im.pop("uri"))
                im["mimeType"] = im.get("mimeType") or ("image/png" if data[:4] == b"\x89PNG" else "image/jpeg")
                im["bufferView"] = self.add_view(data)
        return self

    def add_view(self, data, target=None):
        if not self.buffers:
            self.buffers = [bytearray()]
        buf = self.buffers[0]
        while len(buf) % 4:
            buf.append(0)
        v = {"buffer": 0, "byteOffset": len(buf), "byteLength": len(data)}
        if target:
            v["target"] = target
        buf += data
        self.js.setdefault("bufferViews", []).append(v)
        return len(self.js["bufferViews"]) - 1

    def add_accessor(self, arr, atype, ctype=5126, normalized=False, target=None, minmax=False):
        dt = np.dtype(COMPONENT[ctype]).newbyteorder("<")
        arr = np.asarray(arr).astype(dt)
        flat = arr.reshape(-1, NCOMP[atype])
        esize, _ = element_layout(ctype, atype)
        data = flat.tobytes()
        stride = None
        if target == 34962 and esize % 4:  # vertex attributes start on 4-byte boundaries
            pad = 4 - esize % 4
            data = b"".join(row.tobytes() + b"\0" * pad for row in flat)
            stride = esize + pad
        a = {"bufferView": self.add_view(data, target), "componentType": ctype, "count": len(flat), "type": atype}
        if stride:
            self.js["bufferViews"][a["bufferView"]]["byteStride"] = stride
        if normalized:
            a["normalized"] = True
        if minmax and len(flat):
            a["min"], a["max"] = [float(x) for x in flat.min(0)], [float(x) for x in flat.max(0)]
        self.js.setdefault("accessors", []).append(a)
        return len(self.js["accessors"]) - 1

    def add_matrices(self, M):
        return self.add_accessor(np.asarray(M).transpose(0, 2, 1), "MAT4")

    def add_image(self, data, name=None, mime="image/png"):
        im = {"bufferView": self.add_view(data), "mimeType": mime}
        if name:
            im["name"] = name
        return self.push("images", im)

    def push(self, key, obj):
        self.js.setdefault(key, []).append(obj)
        return len(self.js[key]) - 1

    def add_node(self, name, parent=None, **kw):
        i = self.push("nodes", {"name": name, **kw})
        if parent is None:
            self.js["scenes"][self.js.get("scene", 0)].setdefault("nodes", []).append(i)
        else:
            self.js["nodes"][parent].setdefault("children", []).append(i)
        return i

    def glb(self):
        self.single_buffer()
        js = json.loads(json.dumps(self.js))
        buf = bytes(self.buffers[0]) if self.buffers else b""
        buf += b"\0" * (-len(buf) % 4)
        if buf:
            js["buffers"] = [{"byteLength": len(buf)}]
        else:
            js.pop("buffers", None)
        text = json.dumps(js, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        body = struct.pack("<II", len(text), CHUNK_JSON) + text
        if buf:
            body += struct.pack("<II", len(buf), CHUNK_BIN) + buf
        return struct.pack("<III", GLB_MAGIC, 2, 12 + len(body)) + body

    def save(self, path):
        Path(path).write_bytes(self.glb())
        return path

    def compact(self):
        """Drop accessors, views, images, textures, samplers and materials nothing references."""
        self.single_buffer()
        js = self.js
        if any(e in js.get("extensionsUsed", []) for e in COMPRESSED):
            return self  # compressed views hold references this does not follow
        mats = sorted({p["material"] for m in self.get("meshes") for p in m["primitives"] if "material" in p})
        mmap = {o: n for n, o in enumerate(mats)}
        js_mats = [json.loads(json.dumps(self.get("materials")[o])) for o in mats]
        infos = []

        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k.lower().endswith("texture") and isinstance(v, dict) and "index" in v:
                        infos.append(v)
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(js_mats)
        tex = sorted({v["index"] for v in infos})
        tmap = {o: n for n, o in enumerate(tex)}
        for v in infos:
            v["index"] = tmap[v["index"]]
        textures = [json.loads(json.dumps(self.get("textures")[o])) for o in tex]
        imgs = sorted({self.texture_image(o) for o in tex} - {None})
        imap = {o: n for n, o in enumerate(imgs)}
        samp = sorted({t["sampler"] for t in textures if "sampler" in t})
        smap = {o: n for n, o in enumerate(samp)}
        images = [dict(self.get("images")[o]) for o in imgs]
        for t in textures:
            if "source" in t:
                t["source"] = imap[t["source"]]
            for e in t.get("extensions", {}).values():
                if isinstance(e, dict) and "source" in e:
                    e["source"] = imap[e["source"]]
            if "sampler" in t:
                t["sampler"] = smap[t["sampler"]]
        samplers = [self.get("samplers")[o] for o in samp]
        acc = set()
        for m in self.get("meshes"):
            for p in m["primitives"]:
                acc |= set(p["attributes"].values()) | ({p["indices"]} if "indices" in p else set())
                for t in p.get("targets", []):
                    acc |= set(t.values())
                if "material" in p:
                    p["material"] = mmap[p["material"]]
        for s in self.get("skins"):
            if "inverseBindMatrices" in s:
                acc.add(s["inverseBindMatrices"])
        for a in self.get("animations"):
            for s in a["samplers"]:
                acc |= {s["input"], s["output"]}
        acc = sorted(acc)
        amap = {o: n for n, o in enumerate(acc)}
        accessors = [json.loads(json.dumps(self.get("accessors")[o])) for o in acc]
        for m in self.get("meshes"):
            for p in m["primitives"]:
                p["attributes"] = {k: amap[v] for k, v in p["attributes"].items()}
                if "indices" in p:
                    p["indices"] = amap[p["indices"]]
                if "targets" in p:
                    p["targets"] = [{k: amap[v] for k, v in t.items()} for t in p["targets"]]
        for s in self.get("skins"):
            if "inverseBindMatrices" in s:
                s["inverseBindMatrices"] = amap[s["inverseBindMatrices"]]
        for a in self.get("animations"):
            for s in a["samplers"]:
                s["input"], s["output"] = amap[s["input"]], amap[s["output"]]
        views = set()
        for a in accessors:
            if "bufferView" in a:
                views.add(a["bufferView"])
            if "sparse" in a:
                views |= {a["sparse"]["indices"]["bufferView"], a["sparse"]["values"]["bufferView"]}
        views |= {im["bufferView"] for im in images if "bufferView" in im}
        old, buf = self.get("bufferViews"), self.buffers[0]
        new_buf, new_views, vmap = bytearray(), [], {}
        for o in sorted(views):
            v = dict(old[o])
            while len(new_buf) % 4:
                new_buf.append(0)
            data = buf[v.get("byteOffset", 0): v.get("byteOffset", 0) + v["byteLength"]]
            v["byteOffset"] = len(new_buf)
            new_buf += data
            vmap[o] = len(new_views)
            new_views.append(v)
        for a in accessors:
            if "bufferView" in a:
                a["bufferView"] = vmap[a["bufferView"]]
            if "sparse" in a:
                for k in ("indices", "values"):
                    a["sparse"][k]["bufferView"] = vmap[a["sparse"][k]["bufferView"]]
        for im in images:
            if "bufferView" in im:
                im["bufferView"] = vmap[im["bufferView"]]
        for key, val in (("materials", js_mats), ("textures", textures), ("images", images), ("samplers", samplers),
                         ("accessors", accessors), ("bufferViews", new_views)):
            if val:
                js[key] = val
            else:
                js.pop(key, None)
        self.buffers = [new_buf]
        return self


# ---------------------------------------------------------------------- transforms and animation

def quat_matrix(q):
    q = np.asarray(q, float)
    x, y, z, w = np.moveaxis(q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-30), -1, 0)
    m = np.empty(q.shape[:-1] + (3, 3))
    m[..., 0, 0], m[..., 0, 1], m[..., 0, 2] = 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)
    m[..., 1, 0], m[..., 1, 1], m[..., 1, 2] = 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)
    m[..., 2, 0], m[..., 2, 1], m[..., 2, 2] = 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)
    return m


def matrix_quat(m):
    """Unit quaternions (x, y, z, w) from rotation matrices, by the largest-component method."""
    m = np.asarray(m, float)
    a = m.reshape(-1, 3, 3)
    out = np.empty((len(a), 4))
    d0, d1, d2 = a[:, 0, 0], a[:, 1, 1], a[:, 2, 2]
    cand = np.stack([1 + d0 - d1 - d2, 1 - d0 + d1 - d2, 1 - d0 - d1 + d2, 1 + d0 + d1 + d2], 1)
    best = cand.argmax(1)
    s = np.sqrt(np.maximum(cand[np.arange(len(a)), best], 1e-30)) * 2
    forms = (lambda b, q: (q / 4, (b[:, 0, 1] + b[:, 1, 0]) / q, (b[:, 0, 2] + b[:, 2, 0]) / q, (b[:, 2, 1] - b[:, 1, 2]) / q),
             lambda b, q: ((b[:, 0, 1] + b[:, 1, 0]) / q, q / 4, (b[:, 1, 2] + b[:, 2, 1]) / q, (b[:, 0, 2] - b[:, 2, 0]) / q),
             lambda b, q: ((b[:, 0, 2] + b[:, 2, 0]) / q, (b[:, 1, 2] + b[:, 2, 1]) / q, q / 4, (b[:, 1, 0] - b[:, 0, 1]) / q),
             lambda b, q: ((b[:, 2, 1] - b[:, 1, 2]) / q, (b[:, 0, 2] - b[:, 2, 0]) / q, (b[:, 1, 0] - b[:, 0, 1]) / q, q / 4))
    for k, f in enumerate(forms):
        sel = best == k
        if sel.any():
            out[sel] = np.stack(f(a[sel], s[sel]), 1)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    return out.reshape(m.shape[:-2] + (4,))


def quat_mul(a, b):
    ax, ay, az, aw = np.moveaxis(np.asarray(a, float), -1, 0)
    bx, by, bz, bw = np.moveaxis(np.asarray(b, float), -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def axis_quat(axis, deg):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    h = np.radians(np.asarray(deg, float)) / 2
    return np.concatenate([np.sin(h)[..., None] * a, np.cos(h)[..., None]], -1)


def quat_angle(a, b):
    """Angle in degrees between unit quaternions."""
    d = np.abs((np.asarray(a) * np.asarray(b)).sum(-1))
    return np.degrees(2 * np.arccos(np.clip(d, 0, 1)))


def slerp(a, b, u):
    d = (a * b).sum(-1, keepdims=True)
    b = np.where(d < 0, -b, b)
    d = np.clip(np.abs(d), 0, 1)
    th = np.arccos(d)
    small = th < 1e-5
    st = np.where(small, 1, np.sin(th))
    wa = np.where(small, 1 - u, np.sin((1 - u) * th) / st)
    wb = np.where(small, u, np.sin(u * th) / st)
    out = wa * a + wb * b
    return out / np.linalg.norm(out, axis=-1, keepdims=True)


def sample(tk, vk, mode, t, rotation=False):
    """Evaluate one sampler at times t. Values before the first and after the last key are held."""
    tk = np.asarray(tk, float)
    vk = np.asarray(vk, float)
    if vk.ndim == 1:
        vk = vk[:, None]
    t = np.asarray(t, float)
    n = len(tk)
    tri = vk.reshape(n, 3, -1) if mode == "CUBICSPLINE" else None
    vals = tri[:, 1] if tri is not None else vk
    if n == 1:
        return np.broadcast_to(vals[0], (len(t), vals.shape[1])).copy()
    tc = np.clip(t, tk[0], tk[-1])
    k = np.clip(np.searchsorted(tk, tc, side="right") - 1, 0, n - 2)
    dt = np.maximum(tk[k + 1] - tk[k], 1e-12)
    u = ((tc - tk[k]) / dt)[:, None]
    if mode == "STEP":
        return vals[np.where(tc >= tk[-1], n - 1, k)]
    if tri is not None:
        p0, m0, p1, m1 = tri[k, 1], tri[k, 2] * dt[:, None], tri[k + 1, 1], tri[k + 1, 0] * dt[:, None]
        out = (2 * u**3 - 3 * u**2 + 1) * p0 + (u**3 - 2 * u**2 + u) * m0 + (-2 * u**3 + 3 * u**2) * p1 + (u**3 - u**2) * m1
        return out / np.linalg.norm(out, axis=1, keepdims=True) if rotation else out
    return slerp(vals[k], vals[k + 1], u) if rotation else vals[k] * (1 - u) + vals[k + 1] * u


def compose(t, r, s):
    m = np.zeros(np.shape(t)[:-1] + (4, 4))
    m[..., :3, :3] = quat_matrix(r) * np.asarray(s, float)[..., None, :]
    m[..., :3, 3] = t
    m[..., 3, 3] = 1
    return m


def decompose(m):
    s = np.linalg.norm(m[:3, :3], axis=0)
    if np.linalg.det(m[:3, :3]) < 0:
        s[0] = -s[0]
    return m[:3, 3].copy(), matrix_quat(m[:3, :3] / np.where(s == 0, 1, s)), s


def png(arr, optimize=True):
    from PIL import Image
    b = io.BytesIO()
    Image.fromarray(np.asarray(arr, np.uint8)).save(b, "PNG", optimize=optimize)
    return b.getvalue()

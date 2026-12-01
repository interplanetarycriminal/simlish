#!/usr/bin/env python3
"""Test atlaspack: the lamplighter with tiling refused and baked, a stall of edge cases, byte-level copies checked against
the source images, planted defects, and Three.js in headless Chrome as a second renderer. Writes out/result.json."""
import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import atlaspack as ap  # noqa: E402
import charbudget as cb  # noqa: E402
import gltfio as gl  # noqa: E402
import lamplighter as lamp  # noqa: E402
import softras as sr  # noqa: E402

CHECKS, NUM = [], {}


def ok(name, cond, detail=""):
    CHECKS.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail != "" else ""), flush=True)


def fails(rep):
    return {r["check"] for r in rep["checks"] if r["verdict"] == "FAIL"}


def unpass(rep):
    return {r["check"]: r["verdict"] for r in rep["checks"] if r["verdict"] not in ("PASS", "N/A")}


# ------------------------------------------------------------------ a stall of edge cases

def tile(n, seed, hue, h=None):
    """A small detailed texture, different at every texel so that a shift of half a texel shows."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:(h or n), 0:n]
    base = np.array(hue, float)
    f = lamp.noise(n, 4, seed)[: (h or n), :n] if (h or n) <= n else np.tile(lamp.noise(n, 4, seed), (((h or n) + n - 1) // n, 1))[: (h or n)]
    c = base * (0.55 + 0.55 * f[..., None]) + 18 * (((x // 4 + y // 4) % 2)[..., None] - 0.5) + rng.normal(0, 5, (h or n, n, 3))
    return np.clip(c, 0, 255).astype(np.uint8)


def stall():
    """Boxes on a floor, one per material, each a different packing problem. Returns the document and what should happen."""
    d = gl.Gltf()
    want = {}
    tex = {}

    def texture(arr, wrap=(sr.REPEAT, sr.REPEAT)):
        s = d.push("samplers", {"magFilter": 9729, "minFilter": 9987, "wrapS": wrap[0], "wrapT": wrap[1]})
        return d.push("textures", {"source": d.add_image(gl.png(arr)), "sampler": s})

    def nrm(n, seed):
        return lamp.normal_from(lamp.noise(n, 6, seed), 5.0)

    def box(i, material, uv=None, scale=(1, 1), offset=(0, 0), color=False, prims=None, no_uv=False, uv2=False):
        x, z = (i % 5) * 0.75 - 1.5, (i // 5) * -0.8
        P, T, F = [], [], []
        for ax in range(3):
            for sgn in (-1, 1):
                u_, v_ = np.eye(3)[(ax + 1) % 3], np.eye(3)[(ax + 2) % 3]
                o = np.eye(3)[ax] * sgn
                k = len(P)
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    P.append((o + u_ * a + v_ * b) * 0.28 + [x, 0.28, z])
                    T.append(((a + 1) / 2 * 0.98 + 0.01, (1 - b) / 2 * 0.98 + 0.01))
                F += [(k, k + 1, k + 2), (k, k + 2, k + 3)] if sgn > 0 else [(k, k + 2, k + 1), (k, k + 3, k + 2)]
        P, T, F = np.array(P), np.array(T) * scale + offset, np.array(F)
        pr = lamp.add_prim(d, P, F, T, material)
        pr["attributes"]["NORMAL"] = d.add_accessor(np.repeat(np.array([np.eye(3)[a] * s for a in range(3) for s in (-1, 1)]), 4, 0), "VEC3", target=34962)
        if no_uv:
            del pr["attributes"]["TEXCOORD_0"]
        if uv2:
            pr["attributes"]["TEXCOORD_1"] = d.add_accessor(T, "VEC2", target=34962)
        if color:
            c = np.random.default_rng(i).random((len(P), 4))
            c[:, 3] = 1
            pr["attributes"]["COLOR_0"] = d.add_accessor(c, "VEC4", target=34962)
        mesh = d.push("meshes", {"name": f"box{i}", "primitives": [pr]})
        d.add_node(f"box{i}", None, mesh=mesh)
        return pr

    def material(name, expect, **kw):
        m = {"name": name, "pbrMetallicRoughness": {}}
        p = m["pbrMetallicRoughness"]
        for k, v in kw.items():
            if k in ("baseColorTexture", "metallicRoughnessTexture", "baseColorFactor", "metallicFactor", "roughnessFactor"):
                p[k] = v
            else:
                m[k] = v
        want[name] = expect
        return d.push("materials", m)

    T = lambda i, **k: {"index": i, **k}
    i = 0
    m = material("plain_big", "packed", baseColorTexture=T(texture(tile(128, 1, (200, 90, 60)))), normalTexture=T(texture(nrm(128, 2))), metallicRoughnessTexture=T(texture(tile(128, 3, (255, 160, 120)))))
    box(i, m)
    m = material("factors", "packed", baseColorTexture=T(texture(tile(64, 4, (190, 200, 210)))), baseColorFactor=[0.6, 0.8, 0.5, 1], metallicFactor=0.35, roughnessFactor=0.7, normalTexture=T(texture(nrm(64, 5)), scale=0.5))
    box(i + 1, m, uv2=True)
    m = material("occluded", "packed", baseColorTexture=T(texture(tile(64, 6, (90, 160, 90)))), occlusionTexture=T(texture(tile(64, 7, (190, 190, 190))), strength=0.6), metallicFactor=0.0)
    box(i + 2, m, color=True)
    m = material("shifted_island", "packed", baseColorTexture=T(texture(tile(64, 8, (90, 110, 200)))), metallicFactor=0)
    box(i + 3, m, offset=(3, -2))
    m = material("not_square", "packed", baseColorTexture=T(texture(tile(128, 9, (200, 180, 90), 32))), metallicFactor=0, emissiveTexture=T(texture(tile(128, 10, (255, 120, 40), 32))), emissiveFactor=[0.5, 0.4, 0.3])
    box(i + 4, m)
    m = material("solid_with_uv", "packed", baseColorFactor=[0.8, 0.2, 0.3, 1], metallicFactor=0.9, roughnessFactor=0.25)
    box(i + 5, m)
    m = material("solid_no_uv", "packed", baseColorFactor=[0.1, 0.6, 0.7, 1], metallicFactor=0.1, roughnessFactor=0.9)
    box(i + 6, m, no_uv=True)
    m = material("transform", "packed", baseColorTexture=T(texture(tile(64, 11, (150, 90, 170))), extensions={"KHR_texture_transform": {"scale": [0.5, 0.5], "offset": [0.25, 0.375], "rotation": 0.0}}), metallicFactor=0)
    box(i + 7, m)
    m = material("clamped", "packed_clamp", baseColorTexture=T(texture(tile(64, 12, (220, 220, 120)), (sr.CLAMP, sr.CLAMP))), metallicFactor=0)
    box(i + 8, m, scale=(1.2, 1.2), offset=(-0.1, -0.1))
    m = material("tiled_3x", "tiling", baseColorTexture=T(texture(tile(32, 13, (170, 120, 80)))), normalTexture=T(texture(nrm(32, 14))), metallicFactor=0)
    box(i + 9, m, scale=(3, 2))
    m = material("mirrored", "tiling", baseColorTexture=T(texture(tile(32, 15, (80, 170, 170)), (sr.MIRROR, sr.MIRROR))), metallicFactor=0)
    box(i + 10, m, scale=(2, 2))
    rgba = lambda n, seed, hue: np.dstack([tile(n, seed, hue), np.where(lamp.noise(n, 5, seed + 50) > 0.45, 255, 40)]).astype(np.uint8)
    m = material("mask_a", "packed_mask", baseColorTexture=T(texture(rgba(64, 16, (90, 180, 80)))), alphaMode="MASK", alphaCutoff=0.5, doubleSided=True, metallicFactor=0)
    box(i + 11, m)
    m = material("mask_b", "packed_mask", baseColorTexture=T(texture(rgba(64, 17, (190, 80, 120)))), alphaMode="MASK", alphaCutoff=0.5, doubleSided=True, metallicFactor=0)
    box(i + 12, m)
    m = material("mask_other_cutoff", "alone", baseColorTexture=T(texture(rgba(64, 18, (120, 90, 190)))), alphaMode="MASK", alphaCutoff=0.2, doubleSided=True, metallicFactor=0)
    box(i + 13, m)
    m = material("blend_a", "packed_blend", baseColorTexture=T(texture(rgba(32, 19, (90, 140, 220)))), alphaMode="BLEND", metallicFactor=0)
    box(i + 14, m)
    m = material("blend_b", "packed_blend", baseColorTexture=T(texture(rgba(32, 20, (220, 190, 90)))), baseColorFactor=[1, 1, 1, 0.5], alphaMode="BLEND", metallicFactor=0)
    box(i + 15, m)
    m = material("clearcoat", "extension", baseColorTexture=T(texture(tile(32, 21, (200, 60, 60)))), metallicFactor=0, extensions={"KHR_materials_clearcoat": {"clearcoatFactor": 1.0}})
    box(i + 16, m)
    m = material("two_uv_sets", "uv sets", baseColorTexture=T(texture(tile(32, 22, (60, 160, 200)))), occlusionTexture=T(texture(tile(32, 23, (200, 200, 200))), texCoord=1), metallicFactor=0)
    box(i + 17, m, uv2=True)
    m = material("strong_glow", "alone", baseColorTexture=T(texture(tile(32, 24, (255, 200, 120)))), emissiveFactor=[1, 0.6, 0.2], metallicFactor=0, extensions={"KHR_materials_emissive_strength": {"emissiveStrength": 4.0}})
    box(i + 18, m)
    # one mesh, two primitives sharing accessors, two packed materials: must merge into one primitive
    pr = box(i + 19, d.js["materials"].index(next(x for x in d.js["materials"] if x["name"] == "plain_big")))
    mesh = d.js["meshes"][-1]
    I = d.accessor(pr["indices"])
    pr["indices"] = d.add_accessor(I[:18], "SCALAR", 5123, target=34963)
    p2 = copy.deepcopy(pr)
    p2["indices"] = d.add_accessor(I[18:], "SCALAR", 5123, target=34963)
    p2["material"] = next(k for k, x in enumerate(d.js["materials"]) if x["name"] == "occluded")
    mesh["primitives"].append(p2)
    d.js["extensionsUsed"] = ["KHR_materials_clearcoat", "KHR_materials_emissive_strength", "KHR_texture_transform"]
    return d, want


# ------------------------------------------------------------------ defects planted in the packed file

def material_named(doc, prefix):
    return next(m for m in doc.js["materials"] if m["name"].startswith(prefix))


def edit_image(doc, info, f):
    ti = doc.js["textures"][info["index"]]
    arr = doc.image_array(ti["source"])[..., :3].copy()
    ti["source"] = doc.add_image(gl.png(f(arr)))


def edit_uv(doc, f, mesh="body"):
    mi = next(k for k, m in enumerate(doc.js["materials"]) if m["name"].startswith("atlas"))
    for m in doc.js["meshes"]:
        for p in m["primitives"]:
            if p.get("material") == mi and (mesh is None or m["name"] == mesh):
                p["attributes"]["TEXCOORD_0"] = doc.add_accessor(f(doc.accessor(p["attributes"]["TEXCOORD_0"])), "VEC2", target=34962)


def planted(rep):
    g = rep["groups"][0]
    W, H = g["size_px"]
    rect = {c["material"]: c["content_px"] for c in g["cells"]}

    def srgb_normals(d):
        edit_image(d, material_named(d, "atlas")["normalTexture"], lambda a: np.round(sr.linear_to_srgb(a / 255.0) * 255).astype(np.uint8))

    def swap_orm(d):
        edit_image(d, material_named(d, "atlas")["pbrMetallicRoughness"]["metallicRoughnessTexture"], lambda a: a[..., ::-1])

    def unbaked_factor(d):
        x, y, w, h = rect["leather"]
        def f(a):
            a[y:y + h, x:x + w] = np.clip(np.round(a[y:y + h, x:x + w] / np.array([0.976, 0.953, 0.943])), 0, 255)
            return a
        edit_image(d, material_named(d, "atlas")["pbrMetallicRoughness"]["baseColorTexture"], f)

    def black_gutters(d):
        keep = np.zeros((H, W), bool)
        for x, y, w, h in rect.values():
            keep[y:y + h, x:x + w] = True
        edit_image(d, material_named(d, "atlas")["pbrMetallicRoughness"]["baseColorTexture"], lambda a: np.where(keep[..., None], a, 0).astype(np.uint8))

    def half_size(d):
        for info in (i for _, i in d.material_textures(material_named(d, "atlas"))):
            edit_image(d, info, lambda a: np.asarray(Image.fromarray(a).resize((W // 2, H // 2), Image.BOX)))

    def swap_cells(d):
        dx = (rect["ember"][0] - rect["bronze"][0]) / W
        edit_uv(d, lambda t: np.where((t[:, 1:] * H >= rect["bronze"][1]) & (t[:, :1] * W < rect["bronze"][0] + rect["bronze"][2]), t + [dx, 0], t), "lantern")

    def drop(d, key):
        del material_named(d, "atlas")[key]

    def lose_triangles(d):
        p = d.js["meshes"][0]["primitives"][-1]
        p["indices"] = d.add_accessor(d.accessor(p["indices"])[:-30], "SCALAR", 5123, target=34963)

    def weights(d):
        p = d.js["meshes"][0]["primitives"][-1]
        w = d.accessor(p["attributes"]["WEIGHTS_0"])
        w[100:140] = [0.5, 0.5, 0, 0]
        p["attributes"]["WEIGHTS_0"] = d.add_accessor(w, "VEC4", target=34962)

    def cloak_opaque(d):
        m = material_named(d, "cloak")
        del m["alphaMode"], m["alphaCutoff"]
    return {
        "uv_half_a_texel_off": (lambda d: edit_uv(d, lambda t: t + [0.5 / W, 0.5 / H]), {"sampling_base_color"}),
        "uv_flipped": (lambda d: edit_uv(d, lambda t: t * [1, -1] + [0, 1]), {"sampling_base_color"}),
        "normals_treated_as_srgb": (srgb_normals, {"sampling_normal"}),
        "orm_channels_swapped": (swap_orm, {"sampling_occlusion", "sampling_metallic"}),
        "factor_not_baked": (unbaked_factor, {"sampling_base_color"}),
        "gutters_left_black": (black_gutters, {"mip_bleed"}),
        "atlas_at_half_size": (half_size, {"texel_density", "sampling_base_color"}),
        "wrong_cell": (swap_cells, {"sampling_base_color"}),
        "emissive_lost": (lambda d: material_named(d, "atlas").update(emissiveFactor=[0, 0, 0]), {"sampling_emissive"}),
        "occlusion_lost": (lambda d: drop(d, "occlusionTexture"), {"sampling_occlusion"}),
        "normal_map_lost": (lambda d: drop(d, "normalTexture"), {"sampling_normal"}),
        "mask_merged_into_opaque": (cloak_opaque, {"alpha_groups"}),
        "triangles_lost": (lose_triangles, {"triangles_kept"}),
        "weights_changed": (weights, {"skin_and_clips_kept"}),
        "uvs_outside_the_sheet": (lambda d: edit_uv(d, lambda t: t + [1, 0]), {"atlas_uvs_in_range"}),
    }


def main():
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="atlaspack_"))
    src = tmp / "lamplighter.glb"
    doc, exp = lamp.build(1)
    doc.save(src)

    # 1. tiling refused
    ref = tmp / "refused.glb"
    rp = ap.pack(src, ref, "refuse")
    ver = ap.verify(src, ref, sheet=OUT / "proof.png")
    (OUT / "report.json").write_text(json.dumps(cb.r6(ver), indent=1, allow_nan=False) + "\n", encoding="utf-8")
    left = {x["material"]: x["reason"] for x in rp["left_alone"]}
    ok("refuse_passes_every_check", ver["verdict"] == "PASS" and not unpass(ver), {k: ver["measured"]["sampling"][k]["p99.9"] for k in ("base_color", "normal")})
    ok("refuse_says_why", "tiling UVs" in left["tunic"] and "alone in its group (MASK 0.5" in left["cloak"] and "BLEND" in left["glass"] and len(left) == 3, left)
    NUM["refuse"] = {"before": rp["before"], "after": rp["after"], "size": rp["groups"][0]["size_px"], "occupancy": rp["groups"][0]["occupancy"], "images": ver["measured"]["images"], "mip_bleed": ver["measured"]["mip_bleed"], "sampling": ver["measured"]["sampling"],
                     "texel_density": ver["measured"]["texel_density"]}
    ok("materials_and_primitives_fall", (rp["before"]["materials"], rp["after"]["materials"], rp["before"]["primitives"], rp["after"]["primitives"]) == (7, 4, 8, 5), f"7 to 4 materials, 8 to 5 primitives, {rp['before']['images']} to {rp['after']['images']} images")
    ok("draw_calls_not_invented", rp["after"]["measured_draw_calls"] is None)

    # the atlas bytes against the source images, read with Pillow alone
    d2 = gl.Gltf.load(ref)
    am = material_named(d2, "atlas")
    sheets = {"base_color": am["pbrMetallicRoughness"]["baseColorTexture"], "normal": am["normalTexture"], "orm": am["pbrMetallicRoughness"]["metallicRoughnessTexture"], "emissive": am["emissiveTexture"]}
    sheets = {k: d2.image_array(d2.texture_image(v["index"])) for k, v in sheets.items()}
    tx = lamp.textures(1.0)
    same = {}
    for c in rp["groups"][0]["cells"]:
        x, y, w, h = c["content_px"]
        u0, v0 = c["uv_region"][0]
        for role, key in (("base_color", "base_color"), ("normal", "normal"), ("emissive", "emissive")):
            if key in tx[c["material"]] and c["material"] not in ("leather",) and not (role == "emissive" and c["material"] == "mask"):
                im = tx[c["material"]][key]
                n = im.shape[0]
                part = im[round(v0 * n):round(v0 * n) + h, round(u0 * n):round(u0 * n) + w, :3]
                got = sheets[role][y:y + h, x:x + w, :3]
                # outside the used islands the packer may dilate; compare texels that the geometry covers, via the support mask
                eq = (part == got).all(-1)
                same[f"{c['material']}.{role}"] = float(eq.mean())
    nrm_x = [c for c in rp["groups"][0]["cells"] if c["material"] == "mask"][0]["content_px"]
    ok("bytes_copied_exactly", same["mask.base_color"] == 1.0 and same["mask.normal"] == 1.0 and same["ember.base_color"] == 1.0 and same["ember.emissive"] == 1.0, same)
    g = rp["groups"][0]
    boxes = [c["cell_px"] for c in g["cells"]]
    dis = all(a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1] for i, a in enumerate(boxes) for b in boxes[i + 1:])
    ok("cells_apart_aligned_and_padded", dis and all(v % 16 == 0 for b in boxes for v in b) and all(c["content_px"][0] - c["cell_px"][0] >= 16 and c["cell_px"][0] + c["cell_px"][2] - c["content_px"][0] - c["content_px"][2] >= 16 for c in g["cells"]) and all(b[0] + b[2] <= g["size_px"][0] and b[1] + b[3] <= g["size_px"][1] for b in boxes))
    sizes = [Image.open(io.BytesIO(d2.image_bytes(i)[0])).size for i in range(len(d2.js["images"]))]
    want = sum(4 * sum(max(w >> k, 1) * max(h >> k, 1) for k in range(max(w, h).bit_length())) for w, h in sizes)
    ok("texture_memory_independent_sum", rp["after"]["texture_bytes_RGBA8_mips"] == want, f"{rp['before']['texture_bytes_RGBA8_mips'] / 2**20:.2f} to {want / 2**20:.2f} MiB RGBA8, {rp['before']['texture_bytes_BC7_mips'] / 2**20:.2f} to {rp['after']['texture_bytes_BC7_mips'] / 2**20:.2f} BC7")
    ok("density_unchanged", all(abs(v["ratio"] - 1) < 1e-3 for v in ver["measured"]["texel_density"].values()), {k: round(v["after"], 1) for k, v in ver["measured"]["texel_density"].items()})
    mb = ver["measured"]["mip_bleed"]
    ok("padding_protects_the_promised_levels", mb["first_level_over_tolerance"] is not None and mb["first_level_over_tolerance"] > 4, f"first bleeding mip {mb['first_level_over_tolerance']}, worst up to mip 4: {max(v for k, v in mb['worst_per_level'].items() if int(k) <= 4):.2f} steps, at mip 6: {mb['worst_per_level'].get('6', 0):.0f}")
    cmp_ = cb.compare(src, ref, {"compare": {"dimension_tolerance_m": 1e-4}})
    ok("charbudget_sees_nothing_lost", all(r["verdict"] == "PASS" for r in cmp_["checks"]), [r["check"] for r in cmp_["checks"] if r["verdict"] != "PASS"])

    # 2. tiling baked
    bak = tmp / "baked.glb"
    rb = ap.pack(src, bak, "bake")
    vb = ap.verify(src, bak, views=2)
    tunic = next(c for c in rb["groups"][0]["cells"] if c["material"] == "tunic")
    NUM["bake"] = {"after": rb["after"], "size": rb["groups"][0]["size_px"], "occupancy": rb["groups"][0]["occupancy"], "images": vb["measured"]["images"]}
    ok("bake_passes_every_check", vb["verdict"] == "PASS" and not unpass(vb), {"materials": rb["after"]["materials"], "primitives": rb["after"]["primitives"]})
    ok("bake_repeats_the_texture", tunic["content_px"][2:] == [1024, 1024] and tunic["tiling"].startswith("baked 4.00 x 4.00"), tunic["tiling"])
    d3 = gl.Gltf.load(bak)
    sheet = d3.image_array(d3.texture_image(material_named(d3, "atlas")["normalTexture"]["index"]))
    x, y, w, h = tunic["content_px"]
    n0 = tx["tunic"]["normal"].astype(float) / 255 * 2 - 1
    n0[..., :2] *= 0.8
    n0 /= np.linalg.norm(n0, axis=-1, keepdims=True)
    got = sheet[y:y + h, x:x + w, :3].astype(float) / 255 * 2 - 1
    a = np.degrees(np.arccos(np.clip((np.tile(n0, (4, 4, 1)) * got / np.linalg.norm(got, axis=-1, keepdims=True)).sum(-1), -1, 1)))
    ok("baked_normals_stay_linear", a.max() < 0.6, f"largest angle {a.max():.3f} degrees from the linear source with its 0.8 scale")
    ok("bake_costs_memory", rb["after"]["texture_bytes_RGBA8_mips"] > 3 * rp["before"]["texture_bytes_RGBA8_mips"], f"{rp['before']['texture_bytes_RGBA8_mips'] / 2**20:.1f} to {rb['after']['texture_bytes_RGBA8_mips'] / 2**20:.1f} MiB RGBA8 with mips")
    lim = ap.pack(src, tmp / "lim.glb", "bake", max_repeats=3)
    ok("bake_respects_max_repeats", any(x["material"] == "tunic" and "exceed" in x["reason"] for x in lim["left_alone"]))
    sm = ap.pack(src, tmp / "small.glb", "refuse", max_size=416)
    vs = ap.verify(src, tmp / "small.glb", render=False)
    ok("shrinking_to_fit_is_reported", sm["groups"][0]["texel_scale"] == 0.5 and "texel_density" in fails(vs) and abs(vs["measured"]["texel_density"]["mask"]["ratio"] - 0.5) < 0.02, vs["measured"]["texel_density"]["mask"])

    # 3. the stall
    sd, want = stall()
    sp = tmp / "stall.glb"
    sd.save(sp)
    for policy in ("refuse", "bake"):
        r = ap.pack(sp, tmp / f"stall_{policy}.glb", policy)
        v = ap.verify(sp, tmp / f"stall_{policy}.glb", views=2)
        packed = {m: g["alpha_mode"] for g in r["groups"] for m in g["materials"]}
        left = {x["material"]: x["reason"] for x in r["left_alone"]}
        bad = []
        for name, e in want.items():
            good = {"packed": name in packed, "packed_clamp": (name in packed) == (policy == "bake"), "tiling": (name in packed) == (policy == "bake"), "packed_mask": packed.get(name) == "MASK", "packed_blend": packed.get(name) == "BLEND",
                    "alone": "alone in its group" in left.get(name, ""), "extension": "KHR_materials_clearcoat" in left.get(name, ""), "uv sets": "UV sets" in left.get(name, "")}[e]
            if not good:
                bad.append((name, e, left.get(name)))
        ok(f"stall_{policy}_sorts_every_material", not bad, bad or f"{len(packed)} packed, {len(left)} left alone")
        ok(f"stall_{policy}_passes_every_check", v["verdict"] == "PASS" and not unpass(v), unpass(v) or {k: round(x["p99.9"], 3) for k, x in v["measured"]["sampling"].items()})
        NUM[f"stall_{policy}"] = {"before": r["before"], "after": r["after"], "groups": [{k: g[k] for k in ("atlas", "alpha_mode", "alpha_cutoff", "size_px", "occupancy")} for g in r["groups"]], "sampling": v["measured"]["sampling"]}
    d4 = gl.Gltf.load(tmp / "stall_refuse.glb")
    ok("shared_accessors_split_and_merged", len(next(m for m in d4.js["meshes"] if m["name"] == "box19")["primitives"]) == 1)
    p1 = next(m for m in d4.js["meshes"] if m["name"] == "box1")["primitives"][0]
    q1 = next(m for m in sd.js["meshes"] if m["name"] == "box1")["primitives"][0]
    ok("second_uv_set_kept", np.allclose(d4.accessor(p1["attributes"]["TEXCOORD_1"]), sd.accessor(q1["attributes"]["TEXCOORD_1"])) and d4.js["materials"][p1["material"]]["name"].startswith("atlas"))
    cell = next(c for g in r["groups"] for c in g["cells"] if c["material"] == "shifted_island")
    ok("whole_tile_offsets_are_free", "shifting" in cell["tiling"] and cell["content_px"][2] <= 64, cell["tiling"])
    ok("alpha_groups_apart", sorted(f"{g['alpha_mode']} {g['alpha_cutoff']}" for g in r["groups"]) == ["BLEND None", "MASK 0.5", "OPAQUE None"])
    cam = sr.camera((2.3, 2.7, 3.9), (0.0, 0.12, -1.0), 31)
    Image.fromarray(np.hstack([sr.render(sr.draws_from(x), cam, 560, 400, ss=3) for x in (sd, gl.Gltf.load(tmp / "stall_bake.glb"))])).save(tmp / "stall.png")

    # 4. planted defects
    table = {}
    for pad in (0, 2):
        ap.pack(src, tmp / "pad.glb", "refuse", padding=pad)
        v = ap.verify(src, tmp / "pad.glb", render=False)
        table[f"padding_{pad}"] = sorted(fails(v))
        ok(f"defect_padding_{pad}", "mip_bleed" in fails(v), v["measured"]["mip_bleed"])
    # the naive fix for tiling: wrap the UVs into 0..1 without baking
    x = gl.Gltf.load(src)
    x.single_buffer()
    for m in x.js["meshes"]:
        for p in m["primitives"]:
            if p["material"] == 0:
                p["attributes"]["TEXCOORD_0"] = x.add_accessor(x.accessor(p["attributes"]["TEXCOORD_0"]) % 1.0, "VEC2", target=34962)
    x.save(tmp / "wrapped.glb")
    ap.pack(tmp / "wrapped.glb", tmp / "wrapped_pack.glb", "refuse")
    v = ap.verify(src, tmp / "wrapped_pack.glb", render=False)
    table["tiling_wrapped_without_baking"] = sorted(fails(v))
    ok("defect_tiling_wrapped_without_baking", "sampling_base_color" in fails(v) and v["measured"]["sampling"]["base_color"]["worst_material"] == "tunic", f"{v['measured']['sampling']['base_color']['p99.9']:.0f} steps")
    seen = set()
    for name, (f, need) in planted(rp).items():
        x = gl.Gltf.load(ref)
        x.single_buffer()
        f(x)
        x.compact()
        x.save(tmp / "d.glb")
        shot = name in ("uv_flipped", "normals_treated_as_srgb", "emissive_lost")
        v = ap.verify(src, tmp / "d.glb", views=1, render=shot)
        got = fails(v)
        table[name] = sorted(got)
        ok(f"defect_{name}", need <= got and v["verdict"] == "FAIL" and (not shot or "images" in got), sorted(got))
        seen |= got
    ok("identity_is_not_called_an_atlas", "fewer_materials" in fails(ap.verify(src, src, render=False)))

    # 5. exit codes
    def cli(*a):
        return subprocess.run([sys.executable, str(HERE / "atlaspack.py"), *map(str, a)], capture_output=True, text=True).returncode
    (tmp / "bad.glb").write_bytes(src.read_bytes()[:3000])
    codes = {"pack": cli("pack", src, "--out", tmp / "c.glb"), "verify_pass": cli("verify", src, ref, "--views", 1), "verify_fail": cli("verify", src, tmp / "pad.glb", "--no-render"), "verify_not_rendered": cli("verify", src, ref, "--no-render"),
             "nothing_to_pack": cli("pack", src, "--out", tmp / "e.glb", "--exclude", "tunic,leather,bronze,mask,ember"), "truncated": cli("pack", tmp / "bad.glb", "--out", tmp / "e.glb"), "overwrite": cli("pack", src, "--out", src), "no_file": cli("verify", src, tmp / "none.glb")}
    ok("exit_codes", list(codes.values()) == [0, 0, 1, 2, 2, 3, 3, 3], codes)

    # 6. Three.js
    x = gl.Gltf.load(ref)
    x.single_buffer()
    planted(rp)["normals_treated_as_srgb"][0](x)
    x.compact()
    x.save(tmp / "broken.glb")
    three = three_compare(src, ref, bak, tmp / "broken.glb", tmp)
    if three is None:
        ok("three_js_agrees", False, "Chrome or the page failed")
    else:
        NUM["three_js"] = three["stats"]
        ok("three_js_agrees", all(s["mean_abs"] < 0.5 and s["p99.9"] <= 24 for s in three["stats"]["refused"] + three["stats"]["baked"]), [(s["view"], round(s["mean_abs"], 3), s["p99.9"]) for s in three["stats"]["refused"]])
        w = max(s["p99.9"] for s in three["stats"]["broken"])
        ok("three_js_sees_a_planted_defect", w > 60, f"normal map through the sRGB curve: 99.9th percentile {w:.0f}, against {max(s['p99.9'] for s in three['stats']['refused'] + three['stats']['baked']):.0f} for the good files")
        c = three["stats"]["three_render_info"]
        ok("three_js_counts_fewer_draws", c["refused"]["calls"] < c["source"]["calls"] and c["refused"]["triangles"] == c["source"]["triangles"], c)
    res = {"tool": "atlaspack", "pass": all(c["pass"] for c in CHECKS), "checks": CHECKS, "numbers": cb.r6(NUM), "defects": table}
    (OUT / "result.json").write_text(json.dumps(res, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    shutil.copy(tmp / "stall.png", OUT / "stall.png")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{sum(c['pass'] for c in CHECKS)}/{len(CHECKS)}")
    return 0 if res["pass"] else 1


THREE_JS = r"""
import { launch, open, evaluate, screenshot, serve } from '../../fixtures/lib/cdp.mjs';
import { writeFileSync } from 'node:fs';
const [dir, ...names] = process.argv.slice(2);
const server = await serve(process.cwd());
const cdp = await launch(undefined, { width: 320, height: 440, args: ['--disable-threaded-animation'] });
const info = {};
for (const n of names) {
  await open(cdp, `http://127.0.0.1:${server.address().port}/kit/atlaspack/compare.html?file=out/_three_${n}.glb`);
  for (const [k, yaw, dist] of [['front', 20, 4.6], ['back', 200, 4.6], ['close', 35, 2.6], ['far', 60, 18]]) {
    info[n] = await evaluate(cdp, `setView(${yaw}, ${dist})`);
    writeFileSync(`${dir}/${n}_${k}.png`, await screenshot(cdp));
  }
}
console.log(JSON.stringify({ info, version: cdp.version }));
await cdp.close(); server.close();
"""


def three_compare(src, ref, bak, broken, tmp):
    files = {"source": src, "refused": ref, "baked": bak, "broken": broken}
    js = HERE / "_three.mjs"
    js.write_text(THREE_JS, encoding="utf-8")
    for n, p in files.items():
        shutil.copy(p, OUT / f"_three_{n}.glb")
    try:
        r = subprocess.run(["node", "kit/atlaspack/_three.mjs", str(tmp), *files], cwd=ROOT, capture_output=True, text=True, timeout=240)
        if r.returncode != 0:
            print(r.stderr[-400:])
            return None
        info = json.loads(r.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, json.JSONDecodeError, IndexError):
        return None
    finally:
        js.unlink(missing_ok=True)
        for n in files:
            (OUT / f"_three_{n}.glb").unlink(missing_ok=True)
    stats = {"three_render_info": info["info"], "chrome": info["version"]}
    views = ("front", "back", "close", "far")
    load = lambda n, k: np.asarray(Image.open(tmp / f"{n}_{k}.png").convert("RGB")).astype(int)
    for n in ("refused", "baked", "broken"):
        stats[n] = []
        for k in views:
            a = np.abs(load("source", k) - load(n, k))
            stats[n].append({"view": k, "mean_abs": float(a.mean()), "p99.9": float(np.quantile(a.max(-1), 0.999)), "max": int(a.max())})
    Image.fromarray(np.vstack([np.hstack([load(n, k) for k in views]) for n in ("source", "refused")]).astype(np.uint8)).save(OUT / "three.png", optimize=True)
    return {"stats": stats}


if __name__ == "__main__":
    sys.exit(main())

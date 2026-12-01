"""Write a bake: animation appended to the target GLB, BVH of the target skeleton, performance manifest."""
import copy
import hashlib
from pathlib import Path

import numpy as np

from . import TOOL_VERSION, bvh
from . import quat as Q
from .gltf import Glb
from .skeleton import Skeleton


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_glb(path, b, tgt, name):
    glb = Glb(copy.deepcopy(tgt.glb.js), tgt.glb.bin)
    rot = {}
    for j, q in b.local_r.items():
        native = tgt.frame.rot_out(q).astype("<f4")
        rot[tgt.nodes[j]] = native / np.linalg.norm(native, axis=1, keepdims=True)
    glb.add_animation(name, b.times, rot, (tgt.nodes[b.hips], tgt.frame.pos_out(b.root_t).astype("<f4")))
    glb.write(path)


def write_bvh(path, b, tgt, order="ZXY"):
    """The hips subtree as a BVH in the target's own units and axes. Rest rotations become identity, so each joint
    stores its rotation away from the rest pose."""
    sk = tgt.skel
    keep = [j for j in range(len(sk.names)) if j == b.hips or b.hips in sk.ancestors(j)]
    at = {j: k for k, j in enumerate(keep)}
    out_p = lambda v: tgt.frame.pos_out(v)
    off = [out_p(tgt.ref_p[j] - (tgt.ref_p[sk.parents[j]] if j != b.hips else 0 * tgt.ref_p[j])) for j in keep]
    D = [Q.mul(b.gr[:, j], Q.conj(tgt.ref_r[j])) for j in keep]
    parents = [-1 if j == b.hips else at[sk.parents[j]] for j in keep]
    lr = np.stack([D[k] if p < 0 else Q.mul(Q.conj(D[p]), D[k]) for k, p in enumerate(parents)], 1)
    ends = {k: [0.5 * off[k]] for k in range(len(keep)) if k not in parents and k}
    out = Skeleton([sk.names[j] for j in keep], parents, np.array(off), np.tile(Q.IDENTITY, (len(keep), 1)), np.ones(len(keep)), ends)
    bvh.write(path, out, out_p(b.gp[:, b.hips]), tgt.frame.rot_out(lr), b.fps, order=order)


def bone_map(spec, src, tgt, b):
    """The resolved map, saved with the action: the one file that explains every joint."""
    r6 = lambda v: [round(float(x), 6) + 0.0 for x in v]
    return {"format": "bone-map/1", "source": src.path.name, "target": tgt.path.name,
            "frame": "canonical: meters, +Y up, facing +Z, left is +X. rest_offset_quat (x, y, z, w) turns the target's rest bone into the source's rest pose.",
            "bones": [{"role": m["role"], "source": m["source"], "target": m["target"], "align": m["align"] if m["t"] is not None else None,
                       "rest_offset_quat": r6(m["A"]) if m["t"] is not None else None,
                       "rest_offset_deg": round(m["align_deg"], 3) if m["t"] is not None else None, "tilt_gain": m["tilt_gain"]} for m in b.entries]}


def manifest(spec, src, tgt, b, outputs, map_file, checks, overall):
    """The V8 performance manifest (registry/contracts/performance-manifest.schema.json), plus extra keys of our own."""
    perf, prov, consent, rights = (spec.get(k, {}) for k in ("performance", "motion_source", "consent", "rights"))
    name = spec.get("clip", {}).get("name", src.path.stem)
    num = lambda x: int(x) if float(x).is_integer() else round(float(x), 6)
    orders = sorted({o for o in src.info.get("orders", []) if o})
    last = len(b.times) - 1
    contacts = []
    for key, spans in b.contacts.items():
        base, side = key.split(".")
        for t0, t1 in spans:
            contacts.append({"foot": {"L": "left", "R": "right"}[side], "start_frame": int(round(t0 * b.fps)), "end_frame": int(round(t1 * b.fps)),
                             "point": "toe" if base == "toe" else "ankle"})
    contacts.sort(key=lambda c: (c["start_frame"], c["foot"], c["point"]))
    return {
        "schema_version": "1.0.0",
        "performance_id": perf.get("performance_id", f"{tgt.path.stem}.{name}"),
        "character_id": perf.get("character_id", tgt.path.stem),
        "character_version": perf.get("character_version", "unversioned"),
        "motion_source": {"kind": prov["kind"], "tool": prov.get("tool"), "version": prov.get("version"), "prompt": prov.get("prompt"), "seed": prov.get("seed"),
                          "raw_file": src.path.name, "sha256": sha256(src.path), "format": src.kind, "joints": len(src.motion.skel.names),
                          "frames": src.info["frames"], "rest_pose": spec["source"].get("rest", "offsets"),
                          "rotations": "from file" if src.kind == "bvh" else "fitted from joint positions; limb twist not recovered"},
        "consent": {"subject": consent.get("subject") or "unknown", "scope": consent.get("scope") or "unknown", "record": consent.get("record"),
                    "status": consent.get("status", "unknown")},
        "rights": {k: rights.get(k) for k in ("owner", "license", "evidence")},
        "clip_range": {"start": round(src.frames[0] / src.motion.fps, 6), "end": round(src.frames[1] / src.motion.fps, 6), "source_fps": num(src.motion.fps),
                       "target_fps": num(b.fps), "frame_count": len(b.times), "unit": "seconds of the source file", "source_frames": list(src.frames),
                       "source_fps_in_file": num(round(1.0 / src.info["frame_time"], 4)), "loop": b.loop,
                       "resampling": "none" if abs(b.fps - src.motion.fps) < 1e-9 else "slerp rotations, linear positions"},
        "skeleton_map": {"source": f"{src.path.name}: {len(src.motion.skel.names)} joints, root {src.motion.skel.names[0]}",
                         "target": f"{tgt.path.name}: {len(tgt.skel.names)} nodes, root {tgt.skel.names[b.hips]}",
                         "bone_map_file": Path(map_file).name, "bone_map_sha256": sha256(map_file),
                         "rotation_order": "/".join(orders) if orders else "none (positions only)", "output_rotation_order": "quaternion xyzw (GLB), ZXY (BVH)",
                         "units": {"source": spec["source"]["units"], "target": spec["target"]["units"]},
                         "up_axis": {"source": spec["source"]["up"], "target": spec["target"]["up"]},
                         "forward_axis": {"source": spec["source"]["forward"], "target": spec["target"]["forward"]},
                         "handedness": {"source": spec["source"].get("handedness", "right"), "target": spec["target"].get("handedness", "right")},
                         "target_rig_sha256": sha256(tgt.path), "mapped_bones": sum(m["t"] is not None for m in b.entries)},
        "root_transform": {"authority": "source", "scale": round(b.k, 6), "offset": [round(float(x), 6) + 0.0 for x in b.offset], "locked_axes": [],
                           "bone": tgt.skel.names[b.hips], "scale_mode": b.root_mode, "source_leg_m": None if b.leg_s is None else round(b.leg_s, 6),
                           "target_leg_m": None if b.leg_t is None else round(b.leg_t, 6), "target_ground_m": round(tgt.ground, 6), "target_ground_from": tgt.ground_from,
                           "rule": "target hip center = scale x source hip center + offset, canonical meters; contact locking may lower the pelvis"},
        "contacts": contacts, "contact_detector": b.contact_cfg, "contact_lock": b.lock,
        "facial_channel_map": None, "voice_reference": None,
        "tests": [{"name": c["name"], "result": c["status"], "evidence": c["detail"], "required": c["required"]} for c in checks],
        "baked_action": {"name": name, "version": spec.get("clip", {}).get("version", 1), "frame_range": [0, last],
                         "files": [{"file": Path(q).name, "sha256": sha256(q), "bytes": Path(q).stat().st_size} for q in outputs]},
        "overall_status": overall, "visual_review": "pending", "generator": {"tool": "kit/retarget", "version": TOOL_VERSION}}

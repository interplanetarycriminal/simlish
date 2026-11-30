#!/usr/bin/env python3
"""Render a built world in Blender with Cycles on the CPU, from a manifest camera and its lights.

  python render_blender.py <build dir> --camera hero --out hero.png [--size 1600x1000] [--samples 64] [--frame 0]

Reads world.glb and build.json. The same file runs inside Blender. The GPU is never used.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_blender():
    for c in (os.environ.get("BLENDER"), shutil.which("blender"), "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe", "/Applications/Blender.app/Contents/MacOS/Blender", "/usr/bin/blender"):
        if c and Path(c).is_file():
            return c
    raise SystemExit("No Blender found. Set BLENDER to its path.")


def outside():
    p = argparse.ArgumentParser()
    p.add_argument("build")
    p.add_argument("--camera", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--size", default="1600x1000")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--frame", type=int)
    a = p.parse_args()
    out = Path(a.out).resolve()
    raw = out.with_suffix(".raw.png")
    arg = json.dumps({"build": str(Path(a.build).resolve()), "camera": a.camera, "out": str(raw), "size": [int(v) for v in a.size.split("x")], "samples": a.samples, "frame": a.frame})
    r = subprocess.run([find_blender(), "--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1", "--python", str(Path(__file__).resolve()), "--", arg], capture_output=True, text=True)
    if r.returncode or not raw.is_file():
        print((r.stdout + r.stderr)[-1500:])
        return 1
    from PIL import Image
    Image.open(raw).convert("RGB").save(out, optimize=True)      # drops every metadata chunk Blender wrote
    raw.unlink()
    print(out.name)
    return 0


def inside():
    import bpy
    from mathutils import Vector
    a = json.loads(sys.argv[sys.argv.index("--") + 1])
    rec = json.loads((Path(a["build"]) / "build.json").read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(Path(a["build"]) / "world.glb"))          # the importer turns Y-up back into Z-up: x east, y north
    sc = bpy.context.scene
    lin = lambda h: tuple((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    base = min((o.matrix_world @ Vector(c)).z for o in sc.objects if o.type == "MESH" for c in o.bound_box)
    bg = (0.78, 0.78, 0.75)
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, base - 0.002))
    m = bpy.data.materials.new("table")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*bg, 1)
    b.inputs["Roughness"].default_value = 1.0
    bpy.context.object.data.materials.append(m)
    w = bpy.data.worlds.new("sky")
    sc.world = w
    w.use_nodes = True
    sky = next((x for x in rec["lights"] if x["kind"] == "sky"), None)
    n = w.node_tree.nodes["Background"]
    n.inputs[0].default_value = (*(lin(sky["color"]) if sky and sky["color"].startswith("#") else bg), 1)
    n.inputs[1].default_value = 0.32 * (sky["intensity"] if sky else 1.5)
    for x in rec["lights"]:
        if x["kind"] == "sun":
            s = bpy.data.lights.new(x["id"], "SUN")
            s.energy, s.angle = x["intensity"] * 0.95, math.radians(3)
            s.color = lin(x["color"]) if x["color"].startswith("#") else (1, 1, 1)
            o = bpy.data.objects.new(x["id"], s)
            o.rotation_euler = Vector(x["direction"]).to_track_quat("-Z", "Y").to_euler()
            sc.collection.objects.link(o)
    c = next(k for k in rec["cameras"] if k["id"] == a["camera"])
    pos = c["position"]
    if a["frame"] is not None and "orbit" in c:
        q = c["orbit"]
        t = math.radians(q.get("start_deg", -90) + q.get("sweep_deg", 360) * a["frame"] / q["frames"])
        pos = [q["center"][0] + q["radius"] * math.cos(t), q["center"][1] + q["radius"] * math.sin(t), q["center"][2] + q["height"]]
    cam = bpy.data.cameras.new(c["id"])
    cam.clip_end = 2000
    if c["kind"] == "perspective":
        cam.sensor_fit, cam.angle = "VERTICAL", math.radians(c["fov_deg"])
    else:
        cam.type, cam.sensor_fit, cam.ortho_scale = "ORTHO", "VERTICAL", c["height_m"]
    o = bpy.data.objects.new(c["id"], cam)
    o.location = pos
    o.rotation_euler = (Vector(c["target"]) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
    sc.camera = o
    r = sc.render
    r.engine = "CYCLES"
    sc.cycles.device = "CPU"
    bpy.context.preferences.addons["cycles"].preferences.compute_device_type = "NONE"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = a["samples"], True, "OPENIMAGEDENOISE"
    if hasattr(sc.cycles, "denoising_use_gpu"):
        sc.cycles.denoising_use_gpu = False
    sc.cycles.max_bounces = 6
    r.threads_mode, r.threads = "FIXED", 10
    r.resolution_x, r.resolution_y, r.resolution_percentage = *a["size"], 100
    r.use_stamp = False
    for k in dir(r):
        if k.startswith("use_stamp") and isinstance(getattr(r, k), bool):
            setattr(r, k, False)
    try:
        sc.view_settings.view_transform = "Khronos PBR Neutral"
    except TypeError:
        sc.view_settings.view_transform = "Standard"
    r.image_settings.file_format = "PNG"
    r.filepath = a["out"]
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "bpy" in sys.modules or "--background" in sys.argv:
        inside()
    else:
        sys.exit(outside())

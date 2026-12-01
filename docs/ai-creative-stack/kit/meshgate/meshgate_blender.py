"""meshgate's Blender side. Runs inside Blender; meshgate.py calls it, you do not need to.

  blender --background --factory-startup --disable-autoexec [scene.blend] --python-exit-code 1 \
          --python meshgate_blender.py -- MODE [options]

Modes:
  probe    --out raw.json [--skip-gpu]           runtime facts: version, build, Python, engines, addons, gpu in background
  evaluate --out-dir DIR [--objects a,b] [--build build.py]
                                                 evaluated depsgraph meshes in world space -> DIR/evaluated.npz/.json,
                                                 and DIR/export.glb written with explicit exporter settings
  sheet    --parts parts.npz --out-dir DIR [--res 360] [--samples 16]
                                                 six orthographic views rendered with Cycles on the CPU

Rendering never uses the GPU: Cycles device is CPU and compute_device_type is NONE.
"""
import json
import math
import os
import re
import runpy
import sys
import time

import bpy
import numpy as np
from mathutils import Euler, Vector

ARGV = sys.argv[sys.argv.index("--") + 1:]
MODE = ARGV[0]


def opt(name, default=None):
    if name in ARGV:
        return ARGV[ARGV.index(name) + 1]
    return default


def flag(name):
    return name in ARGV


def text(x):
    return x.decode("utf-8", "replace") if isinstance(x, (bytes, bytearray)) else str(x)


def render_engines():
    """The engine enum is dynamic: read the static items, then ask the RNA for the full list via a refused assignment."""
    r = bpy.context.scene.render
    static = [e.identifier for e in r.bl_rna.properties["engine"].enum_items]
    found = []
    current = r.engine
    try:
        r.engine = "__MESHGATE_PROBE__"
    except TypeError as e:
        m = re.search(r"not found in \((.*)\)", str(e))
        if m:
            found = re.findall(r"'([^']+)'", m.group(1))
    r.engine = current
    return sorted(set(static) | set(found)), {"static_enum_items": static, "from_rna_error": found}


def addons():
    import addon_utils
    out = []
    for name in sorted(bpy.context.preferences.addons.keys()):
        mod = sys.modules.get(name)
        ver = None
        if mod is not None:
            try:
                ver = ".".join(str(v) for v in addon_utils.module_bl_info(mod).get("version", ())) or None
            except Exception:  # noqa: BLE001
                ver = None
        out.append({"module": name, "version": ver})
    return out


def runtime_info():
    engines, how = render_engines()
    app = bpy.app
    return {
        "executable": app.binary_path, "version": list(app.version), "version_string": app.version_string,
        "version_cycle": getattr(app, "version_cycle", None), "build_hash": text(app.build_hash),
        "build_branch": text(app.build_branch), "build_date": text(app.build_date), "build_time": text(app.build_time),
        "build_commit_date": text(getattr(app, "build_commit_date", "")), "build_platform": text(app.build_platform),
        "build_type": text(app.build_type), "python_version": sys.version, "background": app.background,
        "factory_startup": bool(getattr(app, "factory_startup", True)), "render_engines": engines, "render_engine_probe": how,
        "default_engine": bpy.context.scene.render.engine, "addons_enabled": addons(),
    }


def gpu_probe():
    info = {"module": False, "init_called": False, "offscreen_ok": False, "backend": None, "error": None}
    try:
        import gpu
        info["module"] = True
        info["has_init"] = hasattr(gpu, "init")
        if hasattr(gpu, "init"):
            gpu.init()
            info["init_called"] = True
        off = gpu.types.GPUOffScreen(4, 4)
        off.free()
        info["offscreen_ok"] = True
        try:
            info["backend"] = str(gpu.platform.backend_type_get())
            info["device"] = gpu.platform.renderer_get()
        except Exception:  # noqa: BLE001
            pass
    except Exception as e:  # noqa: BLE001
        info["error"] = f"{type(e).__name__}: {e}"
    info["usable"] = info["offscreen_ok"]
    return info


def _portable(x, base):
    """Paths inside the working directory are written relative to it, so the JSON carries no machine path."""
    if isinstance(x, dict):
        return {k: _portable(v, base) for k, v in x.items()}
    if isinstance(x, list):
        return [_portable(v, base) for v in x]
    if isinstance(x, str) and len(x) > 3 and x[1] == ":" and x[2] in "/\\":
        try:
            rel = os.path.relpath(os.path.abspath(x), base)
        except ValueError:
            return x
        return x if rel.startswith("..") else rel.replace("\\", "/")
    return x


def write(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(_portable(obj, os.getcwd()), indent=2) + "\n")


# --------------------------------------------------------------------------- probe

def do_probe():
    info = runtime_info()
    if flag("--skip-gpu"):
        info["gpu"] = {"usable": None, "skipped": True}
    else:
        info["gpu"] = gpu_probe()
    write(opt("--out"), info)


# --------------------------------------------------------------------------- evaluate and export

EXPORT_SETTINGS = {
    "export_format": "GLB", "use_selection": True, "export_apply": True, "export_yup": True,
    "export_texcoords": True, "export_normals": True, "export_materials": "EXPORT", "export_attributes": False,
    "export_cameras": False, "export_lights": False, "export_extras": False, "export_skins": True,
    "export_animations": False, "use_mesh_edges": False, "use_mesh_vertices": False,
}


def do_evaluate():
    out_dir = opt("--out-dir")
    os.makedirs(out_dir, exist_ok=True)
    build = opt("--build")
    if build:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        runpy.run_path(build, run_name="__main__")
    names = [n for n in (opt("--objects", "") or "").split(",") if n]
    scene = bpy.context.scene
    if names:
        missing = [n for n in names if n not in bpy.data.objects]
        if missing:
            raise SystemExit(f"objects not found: {missing}")
        objs = [bpy.data.objects[n] for n in names]
    else:
        objs = [o for o in scene.objects if o.type == "MESH" and o.visible_get()]
    bad = [o.name for o in objs if o.type != "MESH"]
    if bad:
        raise SystemExit(f"not mesh objects: {bad}")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    arrays, records = {}, []
    for i, ob in enumerate(objs):
        ob_eval = ob.evaluated_get(depsgraph)
        me = ob_eval.to_mesh()
        try:
            me.calc_loop_triangles()
            nv = len(me.vertices)
            co = np.empty(nv * 3, np.float64)
            me.vertices.foreach_get("co", co)
            co = co.reshape(nv, 3)
            M = np.array(ob_eval.matrix_world, dtype=np.float64)
            world = co @ M[:3, :3].T + M[:3, 3]
            nt = len(me.loop_triangles)
            tri = np.empty(nt * 3, np.int64)
            me.loop_triangles.foreach_get("vertices", tri)
            arrays[f"V{i}"] = world
            arrays[f"F{i}"] = tri.reshape(nt, 3)
            records.append({"name": ob.name, "index": i, "base_vertices": len(ob.data.vertices),
                            "base_polygons": len(ob.data.polygons), "evaluated_vertices": nv, "evaluated_triangles": nt,
                            "modifiers": [{"name": m.name, "type": m.type, "show_render": m.show_render,
                                           "show_viewport": m.show_viewport} for m in ob.modifiers],
                            "matrix_world": [list(r) for r in ob_eval.matrix_world], "stage": "evaluated (viewport depsgraph)"})
        finally:
            ob_eval.to_mesh_clear()
    np.savez(os.path.join(out_dir, "evaluated.npz"), **arrays)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
    rna = bpy.ops.export_scene.gltf.get_rna_type().properties
    applied = {k: v for k, v in EXPORT_SETTINGS.items() if k in rna}
    skipped = sorted(set(EXPORT_SETTINGS) - set(applied))
    glb = os.path.join(out_dir, "export.glb")
    bpy.ops.export_scene.gltf(filepath=glb, **applied)
    write(os.path.join(out_dir, "evaluated.json"), {
        "runtime": runtime_info(), "objects": records,
        "scene": {"name": scene.name, "scale_length": scene.unit_settings.scale_length, "system": scene.unit_settings.system,
                  "build_script": build},
        "export_settings": {"operator": "bpy.ops.export_scene.gltf", "applied": applied, "not_in_this_build": skipped,
                            "path": glb},
    })


# --------------------------------------------------------------------------- contact sheet

VIEWS = {
    "front": (0.0, -1.0, 0.0), "rear": (0.0, 1.0, 0.0), "left": (-1.0, 0.0, 0.0), "right": (1.0, 0.0, 0.0),
    "top": (0.0, 0.0, 1.0), "three_quarter": (1.0, -1.0, 0.8),
}
TINTS = [(0.62, 0.62, 0.60), (0.55, 0.62, 0.70), (0.72, 0.60, 0.50), (0.58, 0.68, 0.55), (0.70, 0.58, 0.66)]


def node_material(name, rgb):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except Exception:  # noqa: BLE001
        pass
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.6
    mat.diffuse_color = (*rgb, 1.0)
    return mat


def world_background(scene, rgb, strength):
    world = bpy.data.worlds.new("meshgate_world")
    scene.world = world
    try:
        world.use_nodes = True
    except Exception:  # noqa: BLE001
        pass
    nt = world.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = nt.nodes.new("ShaderNodeBackground")
        out = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD"), None) or nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[0].default_value = (*rgb, 1.0)
    bg.inputs[1].default_value = strength


def do_sheet():
    out_dir = opt("--out-dir")
    res, samples = int(opt("--res", "360")), int(opt("--samples", "16"))
    data = np.load(opt("--parts"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    n = len([k for k in data.files if k.startswith("V")])
    allv = []
    for i in range(n):
        V, F = data[f"V{i}"], data[f"F{i}"]
        me = bpy.data.meshes.new(f"part{i}")
        me.from_pydata(V.tolist(), [], F.tolist())
        me.update()
        ob = bpy.data.objects.new(f"part{i}", me)
        scene.collection.objects.link(ob)
        ob.data.materials.append(node_material(f"m{i}", TINTS[i % len(TINTS)]))
        allv.append(V)
    allv = np.concatenate(allv)
    lo, hi = allv.min(0), allv.max(0)
    centre = Vector(((lo + hi) / 2).tolist())
    diag = float(np.linalg.norm(hi - lo)) or 1.0

    scene.render.engine = "CYCLES"
    try:
        bpy.context.preferences.addons["cycles"].preferences.compute_device_type = "NONE"
    except Exception:  # noqa: BLE001
        pass
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    world_background(scene, (0.78, 0.78, 0.78), 0.55)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 1.1 * diag
    cam_data.clip_start = 0.001 * diag
    cam_data.clip_end = 10 * diag
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    sun_data = bpy.data.lights.new("key", "SUN")
    sun_data.energy = 2.5
    sun_data.angle = math.radians(10)
    sun = bpy.data.objects.new("key", sun_data)
    scene.collection.objects.link(sun)

    timings = {}
    for name, d in VIEWS.items():
        v = Vector(d).normalized()
        cam.location = centre + v * 3 * diag
        if name == "top":
            q = Euler((0.0, 0.0, 0.0)).to_quaternion()
        else:
            q = (-v).to_track_quat("-Z", "Y")
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = q
        sun.rotation_mode = "QUATERNION"
        sun.rotation_quaternion = q @ Euler((math.radians(-30), math.radians(-35), 0.0)).to_quaternion()
        scene.render.filepath = os.path.join(out_dir, f"view_{name}.png")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        timings[name] = round(time.time() - t0, 2)
    write(os.path.join(out_dir, "sheet.json"), {
        "engine": scene.render.engine, "device": scene.cycles.device, "samples": samples, "denoise": False, "resolution": res,
        "camera": "orthographic, same ortho scale for every view, 3 x diagonal away, aimed at the bounds centre",
        "ortho_scale_m": cam_data.ortho_scale, "bounds_min_m": lo.tolist(), "bounds_max_m": hi.tolist(),
        "views": {k: list(v) for k, v in VIEWS.items()}, "view_axes": "Blender: front looks along +Y from -Y, left from -X, right from +X, top down -Z",
        "lighting": "uniform grey world at 0.55 plus one sun fixed relative to each camera (upper left)",
        "seconds_per_view": timings, "blender_version": bpy.app.version_string,
    })


if MODE == "probe":
    do_probe()
elif MODE == "evaluate":
    do_evaluate()
elif MODE == "sheet":
    do_sheet()
else:
    raise SystemExit(f"unknown mode {MODE}")

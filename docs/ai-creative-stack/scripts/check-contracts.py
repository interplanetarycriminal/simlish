#!/usr/bin/env python3
"""Check every contract schema against its example, against the fixtures that use it, and against planted defects.

  python scripts/check-contracts.py

Needs the jsonschema package. Each defect below must be rejected; each example and fixture manifest must be accepted.
Cross-field rules that a schema cannot state (an event's socket exists, a clip's range is ordered) are checked here too.
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "registry/contracts"
MANIFESTS = ROOT / "templates/manifests"

PAIRS = {  # schema -> example
    **{f"registry/contracts/{n}.schema.json": f"templates/manifests/{n}.json" for n in
       ("character-manifest", "performance-manifest", "shot-manifest", "edit-manifest", "shot-render-manifest", "vfx-event-manifest", "world-manifest")},
    "registry/contracts/work-packages.schema.json": "templates/manifests/character-work-packages.json",
    "templates/illustration-motion-spec.schema.json": "templates/illustration-motion-spec.json",
    "templates/interactive-lesson.schema.json": "templates/interactive-lesson.json",
    "templates/runtime-contract.schema.json": "templates/unreal-runtime-contract.example.json",
    "templates/director-contract.schema.json": "templates/director-contract.json",
}
FIXTURES = {  # schema -> files written by running fixtures
    "registry/contracts/vfx-event-manifest.schema.json": ["fixtures/character-studio/vfx-event-manifest.json"],
    "registry/contracts/work-packages.schema.json": ["fixtures/character-studio/character-work-packages.json"],
    "registry/contracts/shot-render-manifest.schema.json": ["fixtures/character-studio/shot-render-manifest.json"],
    "registry/contracts/performance-manifest.schema.json": ["kit/retarget/out/bean_walk.performance-manifest.json"],
    "registry/contracts/world-manifest.schema.json": ["kit/worldkit/examples/cove/world.json", "fixtures/miniature-world/world/manifest.json"],
}


def change(*path, to):
    def apply(d):
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = to
    return apply


def drop(*path):
    def apply(d):
        for k in path[:-1]:
            d = d[k]
        d.pop(path[-1])
    return apply


DEFECTS = {
    "character-manifest": [("no references", change("approved_references", to=[])), ("short hash", change("approved_references", 0, "sha256", to="abc")),
                           ("two owners of one chain", change("secondary_chains", 0, "authority", to="baked and engine")), ("zero triangles", change("topology", "delivered_triangles", to=0)),
                           ("color space misspelled", change("material_maps", 1, "color_space", to="srgb"))],
    "performance-manifest": [("no tests", change("tests", to=[])), ("free-text result", change("tests", 0, "result", to="passed")), ("no consent", drop("consent")),
                             ("zero frame rate", change("clip_range", "source_fps", to=0)), ("two root authorities", change("root_transform", "authority", to="both"))],
    "shot-manifest": [("decimal frame rate", change("rational_fps", to=23.976)), ("one-number size", change("resolution", to=[1920])), ("no view transform", drop("color", "view_transform")),
                      ("review word", change("outputs", "review", to="ok"))],
    "edit-manifest": [("unknown stem", change("audio", 0, "stem", to="sfx")), ("audio without a license", drop("audio", 0, "license")), ("empty color chain", change("grade", "transform_chain", to=[])),
                      ("lock that is not a hash", change("picture_lock_hash", to="locked"))],
    "shot-render-manifest": [("unknown route", change("route", to="ai")), ("no outputs", change("outputs", to=[])), ("wall clock", change("renderer", "clock", to="wall")),
                             ("no evidence", change("render_evidence", to={}))],
    "vfx-event-manifest": [("frames as the unit", change("time", "unit", to="frames")), ("negative time", change("events", 0, "time", to=-0.1)), ("event without a socket", drop("events", 0, "socket")),
                           ("lifecycle word", change("events", 0, "lifecycle", to="on"))],
    "world-manifest": [("feet as the unit", change("units", to="ft")), ("Y-up source axes", change("axes", to="YUP")), ("a room with two corners", change("rooms", 0, "polygon", to=[[0, 0], [1, 0]])),
                       ("a prop without a license", drop("assets", 0, "source", "license")), ("unknown representation", change("assets", 0, "representation", to="hologram")),
                       ("a placement of nothing", drop("placements", 0, "asset")), ("a mistyped field", change("rooms", 0, "heigth", to=2.4)), ("no rights", drop("rights"))],
    "character-work-packages": [("no edit scope", drop("packages", 0, "edit_scope")), ("no acceptance checks", drop("packages", 0, "acceptance_checks"))],
}


def cross(name, d):
    """Rules between fields. Returns a list of problems."""
    out = []
    if name == "vfx-event-manifest":
        sockets, effects = {s["name"] for s in d["sockets"]}, {e["id"] for e in d["effects"]}
        for e in d["events"]:
            for s in ([e["socket"]] if e.get("socket") else e.get("sockets", [])):
                if s not in sockets:
                    out.append(f"{e['id']}: unknown socket {s}")
            if e["effect"] not in effects:
                out.append(f"{e['id']}: unknown effect {e['effect']}")
        ids = [e["id"] for e in d["events"]]
        if len(ids) != len(set(ids)):
            out.append("duplicate event ids")
    if name in ("shot-manifest", "shot-render-manifest") and "frame_end" in d and d["frame_end"] <= d["frame_start"]:
        out.append("frame_end must be after frame_start")
    if name == "edit-manifest":
        for c in d["clips"]:
            if c["target_range"][1] <= c["target_range"][0]:
                out.append(f"{c['shot_id']}: empty target range")
        spans = sorted(tuple(c["target_range"]) for c in d["clips"])
        out += [f"clips overlap at {b[0]}" for a, b in zip(spans, spans[1:]) if b[0] < a[1]]
    if name == "performance-manifest":
        if d["clip_range"]["end"] <= d["clip_range"]["start"]:
            out.append("empty clip range")
        out += [f"contact {c['foot']} ends before it starts" for c in d["contacts"] if c["end_frame"] < c["start_frame"]]
    return out


CROSS_DEFECTS = [
    ("vfx-event-manifest", "event names a socket that does not exist", change("events", 0, "socket", to="socket_missing")),
    ("vfx-event-manifest", "event names an effect that does not exist", change("events", 0, "effect", to="nothing")),
    ("shot-manifest", "shot ends before it starts", change("frame_end", to=0)),
    ("edit-manifest", "empty clip", change("clips", 0, "target_range", to=[10, 10])),
    ("performance-manifest", "empty clip range", change("clip_range", "end", to=0)),
]


def main():
    try:
        import jsonschema
    except ImportError:
        print("NOT RUN: install jsonschema to check the contracts")
        return 2
    load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
    problems, accepted, rejected, missing = [], 0, 0, []
    validators = {}
    for s in PAIRS:
        schema = load(s)
        jsonschema.Draft202012Validator.check_schema(schema)
        validators[s] = jsonschema.Draft202012Validator(schema)
    for s, ex in PAIRS.items():
        errs = [e.message for e in validators[s].iter_errors(load(ex))] + cross(Path(ex).stem, load(ex))
        if errs:
            problems.append(f"{ex}: {errs[0][:160]}")
        accepted += not errs
    for s, files in FIXTURES.items():
        for f in files:
            if not (ROOT / f).is_file():
                missing.append(f)
                continue
            data = load(f)
            for d in (data if isinstance(data, list) else data.get("shots", [data]) if isinstance(data.get("shots"), list) and "shot_id" not in data else [data]):
                errs = [f"{list(e.path)} {e.message}" for e in validators[s].iter_errors(d)] or cross(Path(s).name.replace(".schema.json", ""), d)
                if errs:
                    problems.append(f"{f}: {errs[0][:200]}")
                accepted += not errs
    for name, defects in DEFECTS.items():
        s = "registry/contracts/work-packages.schema.json" if name == "character-work-packages" else f"registry/contracts/{name}.schema.json"
        for label, fn in defects:
            d = copy.deepcopy(load(f"templates/manifests/{name}.json"))
            fn(d)
            if list(validators[s].iter_errors(d)):
                rejected += 1
            else:
                problems.append(f"{name}: planted defect accepted: {label}")
    for name, label, fn in CROSS_DEFECTS:
        d = copy.deepcopy(load(f"templates/manifests/{name}.json"))
        fn(d)
        if cross(name, d):
            rejected += 1
        else:
            problems.append(f"{name}: planted cross-field defect accepted: {label}")
    spec = importlib.util.spec_from_file_location("check_director_contract", ROOT / "scripts/check-director-contract.py")
    director = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(director)
    problems += director.selftest()  # its own clean contracts and planted defects
    for p in problems:
        print("FAIL", p)
    print(f"{len(validators)} schemas, {accepted} files accepted, {rejected} planted defects rejected, {len(problems)} problems"
          + (f", not present: {', '.join(missing)}" if missing else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

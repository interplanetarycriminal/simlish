#!/usr/bin/env python3
"""Check a director contract: its shape, the rules between its fields, and the hashes of its evidence files.

  python scripts/check-director-contract.py contract.json            # check one contract; files are read next to it
  python scripts/check-director-contract.py contract.json --timing   # print timing.json made from the contract's event list
  python scripts/check-director-contract.py contract.json --finished # also exit 2 unless the status is finished
  python scripts/check-director-contract.py --selftest               # the example, a finished sample and every planted defect

Exit 0 valid for its declared status, 1 a problem, 2 valid but not finished (with --finished) or jsonschema is missing, 3 bad input.
It reads files; it does not open the film. A consistent forgery of the film, the report and the contract passes. Needs jsonschema.
"""
import argparse
import hashlib
import json
import math
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "templates/director-contract.schema.json"
EXAMPLE = ROOT / "templates/director-contract.json"
# What each slot may measure, so a passing number cannot be borrowed from another question.
ONLY_IF = {"loop_seam": lambda d: d["format"]["loop"] != "none", "final_frame": lambda d: d["format"]["loop"] == "none",
           "loudness": lambda d: d["audio"]["mode"] == "mixed", "true_peak": lambda d: d["audio"]["mode"] == "mixed",
           "text_legibility": lambda d: any(s["allowed_text"] for s in d["shots"])}
FROM_SOURCE = {"seek_order", "contacts"}  # measured on the scene, not on the encoded file


def half_up(x):
    """One rounding, in integers. Python's round() sends halves to even and JavaScript's Math.round does not."""
    return (2 * x.numerator + x.denominator) // (2 * x.denominator)


def rate(r):
    return Fraction(r["num"], r["den"])


def sample_of(frame, fps, sr):
    return half_up(Fraction(frame) * sr / fps)


def sounds(d):
    return [(e["id"], e["sound"], e["frame"]) for e in d["events"] if e["sound"]] + [(b["cue"], b, None) for b in d["audio"]["beds"]]


def timing(d):
    fps, sr = rate(d["format"]["rational_fps"]), d["timebase"]["sample_rate"]
    return {"film_id": d["film_id"], "rational_fps": d["format"]["rational_fps"], "frames": d["format"]["frames"], "sample_rate": sr,
            "total_samples": sample_of(d["format"]["frames"], fps, sr), "rounding": d["timebase"]["rounding"],
            "shots": [{"id": s["id"], "start_frame": s["start_frame"], "end_frame": s["end_frame"]} for s in d["shots"]],
            "events": [{"id": e["id"], "shot_id": e["shot_id"], "frame": e["frame"], "sample": e["sound"]["sample"] if e["sound"] else None,
                        "cue": e["sound"]["cue"] if e["sound"] else None} for e in d["events"]],
            "beds": [{"cue": b["cue"], "sample": b["sample"]} for b in d["audio"]["beds"]]}


def partition(parts, lo, hi):
    """None if the intervals cover lo..hi exactly once, else what is wrong."""
    at = lo
    for a, b in sorted(parts):
        if b <= a:
            return f"empty interval {a} to {b}"
        if a != at:
            return f"{'gap' if a > at else 'overlap'} at frame {min(a, at)}"
        at = b
    return None if at == hi else f"ends at {at}, shot ends at {hi}"


def cross(d):
    """Rules between fields. Returns a list of problems."""
    out = []
    n, fps, sr = d["format"]["frames"], rate(d["format"]["rational_fps"]), d["timebase"]["sample_rate"]
    total = sample_of(n, fps, sr)
    shots = {s["id"]: s for s in d["shots"]}
    if len(shots) != len(d["shots"]):
        out.append("shots: duplicate id")
    at = 0
    for s in d["shots"]:  # shots tile the film
        if s["start_frame"] != at or s["end_frame"] <= s["start_frame"]:
            out.append(f"{s['id']}: shots must tile 0 to {n}; expected start {at}, got {s['start_frame']} to {s['end_frame']}")
        at = s["end_frame"]
    if at != n:
        out.append(f"shots end at {at}, film has {n} frames")
    told = [i for part in d["intent"]["story"].values() for i in part["shot_ids"]]
    out += [f"story names unknown shot {i}" for i in told if i not in shots]
    out += [f"{i}: in no part of the story" for i in shots if i not in told]
    if d["shots"] and d["shots"][-1]["id"] not in d["intent"]["story"]["payoff"]["shot_ids"]:
        out.append("the last shot is not part of the payoff")

    # Events: one list, every event in a named shot, every sound on an exact sample.
    ids = [e["id"] for e in d["events"]]
    if len(ids) != len(set(ids)):
        out.append("events: duplicate id")
    if [e["frame"] for e in d["events"]] != sorted(e["frame"] for e in d["events"]):
        out.append("events are not in frame order")
    for e in d["events"]:
        s = shots.get(e["shot_id"])
        if not s:
            out.append(f"{e['id']}: names shot {e['shot_id']}, which does not exist")
        else:
            if not s["start_frame"] <= e["frame"] < s["end_frame"]:
                out.append(f"{e['id']}: frame {e['frame']} is outside {s['id']} ({s['start_frame']} to {s['end_frame']})")
            if e["id"] not in s["event_ids"]:
                out.append(f"{e['id']}: {s['id']} does not list it")
        if e["beat"] is not None:
            if d["timebase"]["bpm"] is None:
                out.append(f"{e['id']}: has a beat but the film has no bpm")
            else:
                want = half_up(d["timebase"]["beat_zero_frame"] + rate(e["beat"]) * 60 * fps / rate(d["timebase"]["bpm"]))
                if want != e["frame"]:
                    out.append(f"{e['id']}: beat {rate(e['beat'])} is frame {want}, not {e['frame']}")
    for s in d["shots"]:
        for i in s["event_ids"]:
            if i not in ids:
                out.append(f"{s['id']}: lists unknown event {i}")
            elif next(e for e in d["events"] if e["id"] == i)["shot_id"] != s["id"]:
                out.append(f"{s['id']}: lists {i}, which belongs to another shot")
        if bool(s["event_ids"]) == bool(s["no_event_reason"]):
            out.append(f"{s['id']}: needs events or a reason for having none, not both")
        out += [f"{s['id']}: light changes at unknown event {i}" for i in s["lighting"]["changes_at"] if i not in ids]
    if d["audio"]["mode"] == "silent":
        out += [f"{e['id']}: has sound in a silent film" for e in d["events"] if e["sound"]]
    elif not sounds(d):
        out.append("audio.mode is mixed but no event and no bed has a sound")
    cues = [c["cue"] for _, c, _ in sounds(d)]
    if len(cues) != len(set(cues)):
        out.append("sounds: duplicate cue id")
    buses = {}
    for who, c, frame in sounds(d):
        if c["sample"] + c["length_samples"] > total:
            out.append(f"{who}: sound ends at sample {c['sample'] + c['length_samples']}, film ends at {total}")
        if frame is not None:
            want = sample_of(frame, fps, sr) + c["offset_samples"]
            if c["sample"] != want:
                out.append(f"{who}: sample {c['sample']} is not frame {frame} plus its declared offset ({want})")
        if c["offset_samples"] and not c["offset_reason"]:
            out.append(f"{who}: offset without a reason")
        if abs(c["offset_samples"]) > d["controls"]["max_sound_offset_frames"] * sr / fps:
            out.append(f"{who}: offset is more than {d['controls']['max_sound_offset_frames']} frames")
        buses.setdefault(c["bus"], []).append((c["sample"], c["sample"] + c["length_samples"], who, c["overlap_reason"]))
    for bus, spans in buses.items():
        spans.sort()
        out += [f"{b[2]}: overlaps {a[2]} on bus {bus} without a reason" for a, b in zip(spans, spans[1:]) if b[0] < a[1] and not b[3]]

    # Shots: size or a bounded exception, lens with its sensor, every frame of every region accounted for.
    wide = sum(s["end_frame"] - s["start_frame"] for s in d["shots"] if s["wide_exception"])
    if all(s["wide_exception"] for s in d["shots"]):
        if not d["controls"]["all_wide_approved_by"]:
            out.append("every shot is a wide exception and no person accepted an all-wide film")
    elif Fraction(wide, n) > Fraction(str(d["controls"]["max_wide_share"])):
        out.append(f"wide exceptions cover {wide} of {n} frames, more than max_wide_share {d['controls']['max_wide_share']}")
    held = 0
    for s in d["shots"]:
        lo, hi = s["start_frame"], s["end_frame"]
        size = s["subject_size"] or s["wide_exception"]
        out += [f"{s['id']}: size frame {f} is outside the shot" for f in size["at_frames"] if not lo <= f < hi]
        if size["min_px"] > d["format"]["width" if size["axis"] == "width" else "height"]:
            out.append(f"{s['id']}: min_px is larger than the frame")
        fov = 2 * math.degrees(math.atan(s["lens"]["sensor_width_mm"] / 2 / s["lens"]["focal_mm"]))
        if abs(fov - s["lens"]["horizontal_fov_deg"]) > 0.1:
            out.append(f"{s['id']}: {s['lens']['focal_mm']} mm on a {s['lens']['sensor_width_mm']} mm sensor is {fov:.2f} degrees, not {s['lens']['horizontal_fov_deg']}")
        if abs(s["lens"]["sensor_width_mm"] / s["lens"]["sensor_height_mm"] - d["format"]["width"] / d["format"]["height"]) > 0.02:
            out.append(f"{s['id']}: sensor shape does not match the frame shape")
        out += [f"{s['id']}: unknown palette color {c}" for c in s["palette"] if c not in d["style"]["palette"]]
        regions = [m["region"] for m in s["motion"]]
        if len(regions) != len(set(regions)):
            out.append(f"{s['id']}: a region is listed twice")
        for m in s["motion"]:
            bad = partition([tuple(i) for i in m["moving"]] + [(h["from"], h["to"]) for h in m["holds"]], lo, hi)
            if bad:
                out.append(f"{s['id']}/{m['region']}: moving and hold intervals do not cover the shot once: {bad}")
            if m["kind"] == "camera" and (s["camera"]["move"] == "locked") == bool(m["moving"]):
                out.append(f"{s['id']}: camera move {s['camera']['move']} disagrees with its motion intervals")
        held += min((sum(h["to"] - h["from"] for h in m["holds"]) for m in s["motion"] if m["kind"] == "subject"), default=0)
        for t in s["allowed_text"]:
            need = len(t["text"].split()) * d["controls"]["reading_seconds_per_word"] + d["controls"]["reading_base_seconds"]
            if not lo <= t["from"] < t["to"] <= hi:
                out.append(f"{s['id']}: text {t['text']!r} is outside the shot")
            elif (t["to"] - t["from"]) / fps < need and not t["short_reason"]:
                out.append(f"{s['id']}: text {t['text']!r} is up for {float((t['to'] - t['from']) / fps):.2f} s and needs {need:.2f} s")
    if Fraction(held, n) > Fraction(str(d["controls"]["max_hold_share"])):
        out.append(f"the subject is held for {held} of {n} frames, more than max_hold_share {d['controls']['max_hold_share']}")

    # Roles and caps.
    makers = {d["roles"][r]["owner"] for r in ("timing", "layout", "animation", "look")}
    rev = d["roles"]["reviewer"]
    if rev["mode"].startswith("independent") and rev["owner"] in makers:
        out.append("reviewer is called independent but also made the film")
    if rev["mode"] == "same_agent_second_pass" and rev["owner"] not in makers:
        out.append("reviewer is called a second pass but made nothing")
    if (rev["mode"] == "independent_person") != (rev["kind"] == "person" and rev["mode"] != "same_agent_second_pass"):
        out.append("reviewer mode disagrees with its kind")
    for i in shots:
        done = sorted(r["number"] for r in d["revisions"] if r["shot_id"] == i)
        cap = max([d["caps"]["revisions_per_shot"]] + [r["to"] for r in d["caps"]["raises"] if r["cap"] == "revisions_per_shot" and r["shot_id"] in (None, i) and isinstance(r["to"], (int, float))])
        if done != list(range(1, len(done) + 1)):
            out.append(f"{i}: revisions are not numbered 1 to N")
        if len(done) > cap and d["status"] != "stopped":
            out.append(f"{i}: {len(done)} revisions, cap {cap}; raise the cap on the record or stop")
    out += [f"revision names unknown shot {r['shot_id']}" for r in d["revisions"] if r["shot_id"] not in shots]

    # Evidence: bound to this film, compared with this contract, recomputed.
    film = d["deliverable"]["sha256"] if d["deliverable"] else None
    of = {"final": film, "source": d["sources"]["sha256"] if d["sources"] else None}
    for name, slot in d["evidence"].items():
        applies = ONLY_IF.get(name, lambda _: True)(d)
        if slot["result"] == "N/A" and applies:
            out.append(f"{name}: N/A, but it applies to this film")
        if slot["result"] in ("PASS", "FAIL"):
            if slot["stage"] in of and slot["of_sha256"] != of[slot["stage"]]:
                out.append(f"{name}: measured on another file than the {'deliverable' if slot['stage'] == 'final' else 'recorded sources'}")
            if d["status"] in ("awaiting_playback", "finished") and slot["stage"] != "final" and not (slot["stage"] == "source" and name in FROM_SOURCE):
                out.append(f"{name}: {slot['stage']} evidence cannot finish a film")
            for m in slot.get("measurements", []):
                ok = judge(m)
                if ok is None:
                    out.append(f"{name}/{m['name']}: op within needs a tolerance")
                elif slot["result"] == "PASS" and not ok:
                    out.append(f"{name}/{m['name']}: {m['value']} {m['op']} {m['target']} is false, so PASS is wrong")
            if slot["result"] == "FAIL" and slot.get("measurements") and all(judge(m) for m in slot["measurements"]):
                out.append(f"{name}: FAIL, but every measurement passes")
            out += [f"{name}: {p}" for p in targets(name, slot, d)]
    hp = d["human_playback"]
    if hp["state"] != "pending" and hp["film_sha256"] != film:
        out.append("human playback is of another file than the deliverable")
    if hp["state"] == "accepted" and d["audio"]["mode"] == "mixed" and hp["sound_heard"] is not True:
        out.append("human playback accepted without sound on a film that has sound")
    if hp["person"] and any(hp["person"] == r["owner"] and r["kind"] == "agent" for r in d["roles"].values()):
        out.append("human playback is signed by an agent")
    return out


def judge(m):
    if not math.isfinite(m["value"]) or not math.isfinite(m["target"]):
        return False
    if m["op"] == "ge":
        return m["value"] >= m["target"]
    if m["op"] == "le":
        return m["value"] <= m["target"]
    if m["op"] == "eq":
        return m["value"] == m["target"]
    return None if m["tolerance"] is None else abs(m["value"] - m["target"]) <= m["tolerance"]


def targets(name, slot, d):
    """The target in a measurement must be the contract's own number."""
    ms, out = slot.get("measurements", []), []
    if name == "subject_size":
        for s in d["shots"]:
            size = s["subject_size"] or s["wide_exception"]
            for f in size["at_frames"]:
                got = [m for m in ms if m["shot_id"] == s["id"] and m["frame"] == f]
                if not got:
                    out.append(f"{s['id']} frame {f} was not measured")
                out += [f"{s['id']} frame {f}: compared with {m['target']} ({m['op']}), contract says at least {size['min_px']}" for m in got if m["op"] != "ge" or m["target"] != size["min_px"]]
    if name == "loudness":
        t = d["audio"]["targets"]
        out += [f"compared with {m['target']} +/- {m['tolerance']}, contract says {t['integrated_lufs']} +/- {t['tolerance_lu']}" for m in ms
                if t and (m["op"] != "within" or m["target"] != t["integrated_lufs"] or m["tolerance"] is None or m["tolerance"] > t["tolerance_lu"])]
    if name == "true_peak":
        t = d["audio"]["targets"]
        out += [f"compared with {m['target']}, contract says at most {t['true_peak_max_dbtp']}" for m in ms if t and (m["op"] != "le" or m["target"] != t["true_peak_max_dbtp"])]
    if name == "stream":
        want = {"frames": d["format"]["frames"], "width": d["format"]["width"], "height": d["format"]["height"]}
        for k, v in want.items():
            got = [m for m in ms if m["name"] == k]
            if not got:
                out.append(f"{k} was not measured")
            out += [f"{k} compared with {m['target']}, contract says {v}" for m in got if m["op"] != "eq" or m["target"] != v]
    if name == "event_sync":
        seen = {m["name"] for m in ms}
        out += [f"{e['id']} was not measured" for e in d["events"] if e["sound"] and e["id"] not in seen]
    if name == "region_motion":
        seen = {(m["shot_id"], m["name"]) for m in ms}
        out += [f"{s['id']}/{m['region']} was not measured" for s in d["shots"] for m in s["motion"] if m["kind"] != "camera" and (s["id"], m["region"]) not in seen]
    return out


def pointer(data, p):
    for k in p.split("/")[1:]:
        k = k.replace("~1", "/").replace("~0", "~")
        data = data[int(k)] if isinstance(data, list) else data[k]
    return data


def files(d, base):
    """Files next to the contract: recorded hashes are still true and recorded values are really in the reports."""
    out = []

    def check(where, ref):
        if not ref or ref["sha256"] is None:
            return None
        p = base / ref["path"]
        if not p.is_file():
            out.append(f"{where}: {ref['path']} is missing")
            return None
        if hashlib.sha256(p.read_bytes()).hexdigest() != ref["sha256"]:
            out.append(f"{where}: {ref['path']} does not have the recorded hash")
            return None
        return p

    check("deliverable", d["deliverable"])
    check("sources", d["sources"])
    for k in ("design_md", "style_frame", "storyboard"):
        check(f"style.{k}", d["style"][k])
    for k, a in d["approvals"].items():
        check(f"approvals.{k}", a["artifact"])
    for who, c, _ in sounds(d):
        check(who, c["file"])
    if d["world"]:
        check("world", d["world"]["manifest"])
    t = check("timebase.generated_timing", d["timebase"]["generated_timing"])
    if t and json.loads(t.read_text(encoding="utf-8")) != timing(d):
        out.append("timebase.generated_timing: not the timing this contract generates")
    for name, slot in d["evidence"].items():
        p = check(name, slot["file"])
        if p and slot.get("measurements"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                out.append(f"{name}: {slot['file']['path']} is not JSON, so its numbers cannot be read back")
                continue
            for m in slot["measurements"]:
                try:
                    found = pointer(data, m["pointer"])
                except (KeyError, IndexError, ValueError, TypeError):
                    out.append(f"{name}/{m['name']}: nothing at {m['pointer']}")
                    continue
                if found != m["value"]:
                    out.append(f"{name}/{m['name']}: contract says {m['value']}, the report says {found}")
            stamp = (data.get("of_sha256") or data.get("film_sha256")) if isinstance(data, dict) else None
            if stamp is not None and stamp != slot["of_sha256"]:
                out.append(f"{name}: the report is about another file")
    return out


def explain(e):
    """The most specific reason inside an anyOf or oneOf, instead of "not valid under any of the given schemas"."""
    import jsonschema
    while e.context:
        e = jsonschema.exceptions.best_match([c for c in e.context if (c.validator, c.validator_value) != ("type", "null")] or e.context)
    return f"{'/'.join(map(str, e.absolute_path)) or 'contract'}: {e.message[:180]}"


def check(d, base=None, schema=None):
    """(problems by layer). Later layers run only when the shape is right."""
    import jsonschema
    v = jsonschema.Draft202012Validator(schema or json.loads(SCHEMA.read_text(encoding="utf-8")))
    shape = [explain(e) for e in v.iter_errors(d)]
    if shape:
        return {"schema": shape, "cross": [], "files": []}
    return {"schema": [], "cross": cross(d), "files": files(d, base) if base else []}


# ---------------------------------------------------------------- self test

def finished_sample(base):
    """A contract that claims to be finished, with real files behind every claim. Built from the example."""
    d = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def put(path, content):
        p = base / path
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content if isinstance(content, bytes) else json.dumps(content).encode()
        p.write_bytes(data)
        return {"path": path, "sha256": hashlib.sha256(data).hexdigest()}

    film, src = put("film.mp4", b"stand-in bytes for a film"), put("sources.json", {"scene": "revision 7"})
    d.update(status="finished", deliverable=film, sources=src)
    for k in ("design_md", "style_frame", "storyboard"):
        d["style"][k] = put(d["style"][k]["path"], k.encode())
    d["world"]["manifest"] = put("world/world.json", {"rooms": 1})
    for _, c, _ in sounds(d):
        c["file"] = put(c["file"]["path"], c["cue"].encode())
    d["timebase"]["generated_timing"] = put("timing.json", timing(d))
    for k in d["approvals"]:
        d["approvals"][k] = {"state": "approved", "by": "the director", "by_kind": "person", "date": "2026-11-30", "artifact": put(f"stills/{k}.png", k.encode())}

    def slot(name, ms):
        stage, of = ("source", src["sha256"]) if name in FROM_SOURCE else ("final", film["sha256"])
        rep = {"of_sha256": of, "v": [m[1] for m in ms]}
        return {"result": "PASS", "reason": None, "tool": "sample tool 1.0", "command": f"measure {name} film.mp4", "stage": stage, "of_sha256": of,
                "file": put(f"evidence/{name}.json", rep),
                "measurements": [{"name": m[0], "shot_id": m[4] if len(m) > 4 else None, "frame": m[5] if len(m) > 5 else None, "pointer": f"/v/{i}", "value": m[1], "unit": "px",
                                  "op": m[2], "target": m[3], "tolerance": m[6] if len(m) > 6 else None} for i, m in enumerate(ms)]}

    sizes = [(f"size-{s['id']}-{f}", 190 + i, "ge", (s["subject_size"] or s["wide_exception"])["min_px"], s["id"], f)
             for i, s in enumerate(d["shots"]) for f in (s["subject_size"] or s["wide_exception"])["at_frames"]]
    ev = d["evidence"]
    ev["stream"] = slot("stream", [("frames", 480, "eq", 480), ("width", 1920, "eq", 1920), ("height", 1080, "eq", 1080)])
    ev["shot_durations"] = slot("shot_durations", [(s["id"], s["end_frame"] - s["start_frame"], "eq", s["end_frame"] - s["start_frame"]) for s in d["shots"]])
    ev["subject_size"] = slot("subject_size", sizes)
    ev["freeze"] = slot("freeze", [("undeclared-still-frames", 0, "le", 0)])
    ev["region_motion"] = slot("region_motion", [(m["region"], 0, "le", 29, s["id"]) for s in d["shots"] for m in s["motion"] if m["kind"] != "camera"])
    ev["seek_order"] = slot("seek_order", [("different-frames", 0, "eq", 0)])
    ev["final_frame"] = slot("final_frame", [("last-frame-duration-ms", 16.667, "within", 16.667, None, None, 0.5)])
    ev["event_sync"] = slot("event_sync", [(e["id"], 0.4, "le", 1) for e in d["events"] if e["sound"]])
    ev["loudness"] = slot("loudness", [("integrated", d["audio"]["targets"]["integrated_lufs"] - 0.3, "within", d["audio"]["targets"]["integrated_lufs"], None, None, 1)])
    ev["true_peak"] = slot("true_peak", [("true-peak", -2.2, "le", -2)])
    ev["contacts"] = slot("contacts", [("deepest-penetration-mm", 0.4, "le", 1)])
    for k in ("contact_sheet", "focus_and_clipping", "text_legibility"):
        ev[k] = {"result": "PASS", "reason": None, "viewed_by": "agent one", "frames": [0, 120, 300, 479], "stage": "final", "of_sha256": film["sha256"], "file": put(f"evidence/{k}.png", k.encode())}
    d["human_playback"] = {"state": "accepted", "basis": "watched", "person": "the director", "date": "2026-11-30", "device": "phone and headphones", "full_speed": True, "sound_heard": True,
                           "phone_size": True, "film_sha256": film["sha256"], "notes": "Watched twice at speed, once on a phone."}
    return d


def setp(*path, to):
    def f(d, base):
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = to
    return f


def many(*fs):
    def f(d, base):
        for g in fs:
            g(d, base)
    return f


def drop(*path):
    def f(d, base):
        for k in path[:-1]:
            d = d[k]
        del d[path[-1]]
    return f


def wide_all(reason):
    def f(d, base):
        for s in d["shots"]:
            s["subject_size"], s["wide_exception"] = None, {"reason": reason, "approved_by": "the director", "landmark": "the ridge line", "axis": "height", "min_px": 95, "at_frames": [s["start_frame"]]}
    return f


def rewrite(path, content):
    def f(d, base):
        (base / path).write_bytes(content)
    return f


def forge_size(value):  # the contract claims a size that the report does not contain
    def f(d, base):
        d["evidence"]["subject_size"]["measurements"][3]["value"] = value
    return f


def small_subject(d, base):  # an honest report of a small subject, still called PASS
    ms = d["evidence"]["subject_size"]["measurements"]
    rep = {"of_sha256": d["deliverable"]["sha256"], "v": [m["value"] for m in ms]}
    rep["v"][3] = ms[3]["value"] = 60
    data = json.dumps(rep).encode()
    (base / "evidence/subject_size.json").write_bytes(data)
    d["evidence"]["subject_size"]["file"]["sha256"] = hashlib.sha256(data).hexdigest()


def lower_target(d, base):
    for m in d["evidence"]["subject_size"]["measurements"]:
        m["target"] = 1


def shift_sound(i, by):
    def f(d, base):
        d["events"][i]["sound"]["sample"] += by
    return f


# (kind, label, layer that must catch it, words that must be in the reason, defect). Kinds 1 to 6 are what the V16.1 package's validate.py accepts.
DEFECTS = [
    ("1 reported numbers", "a size the report does not contain", "files", "the report says 191", forge_size(999)),
    ("1 reported numbers", "an honest report of 60 px, called PASS", "cross", "60 ge 170 is false", small_subject),
    ("1 reported numbers", "the target lowered to 1 px inside the evidence", "cross", "contract says at least 170", lower_target),
    ("1 reported numbers", "projected bounds instead of a visible mask", "schema", "subject_size/measure", setp("shots", 1, "subject_size", "measure", to="projected_bounds")),
    ("1 reported numbers", "PASS with no measurement", "schema", "evidence/subject_size/measurements", setp("evidence", "subject_size", "measurements", to=[])),
    ("1 reported numbers", "one planned size frame never measured", "cross", "S02 frame 210 was not measured", lambda d, b: d["evidence"]["subject_size"]["measurements"].pop(4)),
    ("1 reported numbers", "loudness compared with a wider tolerance than the contract", "cross", "contract says -20 +/- 1", setp("evidence", "loudness", "measurements", 0, "tolerance", to=6)),
    ("1 reported numbers", "true peak compared with another limit", "cross", "contract says at most -2", setp("evidence", "true_peak", "measurements", 0, "target", to=0)),
    ("1 reported numbers", "stream check that never counted frames", "cross", "stream: frames was not measured", lambda d, b: d["evidence"]["stream"]["measurements"].pop(0)),
    ("1 reported numbers", "one sound never checked against its picture", "cross", "e-wind-1 was not measured", lambda d, b: d["evidence"]["event_sync"]["measurements"].pop(1)),
    ("1 reported numbers", "one region never checked for motion", "cross", "S03/hill-lamps was not measured", lambda d, b: d["evidence"]["region_motion"]["measurements"].pop()),
    ("1 reported numbers", "an infinite size", "cross", "inf ge 170 is false", forge_size(float("inf"))),
    ("2 sound", "an event with no sound and no reason", "schema", "events/0/", setp("events", 0, "sound", to=None)),
    ("2 sound", "events removed", "schema", "events: [] should be non-empty", setp("events", to=[])),
    ("2 sound", "sound seven seconds after its picture", "cross", "e-footstep: offset is more than 2 frames", many(shift_sound(0, 336000), setp("events", 0, "sound", "offset_samples", to=336000), setp("events", 0, "sound", "offset_reason", to="late for no good cause"))),
    ("2 sound", "sound one frame early with no declared offset", "cross", "e-wind-2: sample 167200 is not frame 210", shift_sound(3, -800)),
    ("2 sound", "two sounds overlap on one bus", "cross", "e-wind-2: overlaps e-wind-1", setp("events", 2, "sound", "length_samples", to=30000)),
    ("2 sound", "sound runs past the end of the film", "cross", "film ends at 384000", setp("events", 8, "sound", "length_samples", to=96000)),
    ("2 sound", "offset with no reason", "cross", "e-tick: offset without a reason", setp("events", 6, "sound", "offset_reason", to=None)),
    ("2 sound", "mixed film with no loudness target", "schema", "audio/targets", setp("audio", "targets", to=None)),
    ("3 wide everywhere", "every shot wide, nobody accepted it", "cross", "no person accepted an all-wide film", wide_all("The whole film shows the landscape")),
    ("3 wide everywhere", "wide reason is true", "schema", "wide_exception/reason: True is not of type", setp("shots", 0, "wide_exception", "reason", to=True)),
    ("3 wide everywhere", "wide reason is a space", "schema", "wide_exception/reason: ' '", setp("shots", 0, "wide_exception", "reason", to=" ")),
    ("3 wide everywhere", "wide reason is one letter", "schema", "wide_exception/reason: 'x'", setp("shots", 0, "wide_exception", "reason", to="x")),
    ("3 wide everywhere", "wide shot with nothing to measure instead", "schema", "'landmark' is a required property", drop("shots", 0, "wide_exception", "landmark")),
    ("3 wide everywhere", "a size floor and an exception in one shot", "schema", "shots/1", lambda d, b: d["shots"][1].update(wide_exception=d["shots"][0]["wide_exception"])),
    ("3 wide everywhere", "wide shots cover more than the cap", "cross", "more than max_wide_share 0.2", setp("controls", "max_wide_share", to=0.2)),
    ("4 evidence words", "result spelled passed", "schema", "evidence/freeze/result: 'passed'", setp("evidence", "freeze", "result", to="passed")),
    ("4 evidence words", "a free-text evidence_status field", "schema", "'evidence_status' was unexpected", setp("evidence_status", to="all checks passed and watched with sound")),
    ("4 evidence words", "UNKNOWN in a finished film", "schema", "evidence/freeze/result: 'UNKNOWN'", setp("evidence", "freeze", to={"result": "UNKNOWN", "reason": "not run yet", "tool": None, "command": None, "stage": None, "of_sha256": None, "file": None, "measurements": []})),
    ("4 evidence words", "a check that applies marked N/A", "cross", "event_sync: N/A, but it applies", setp("evidence", "event_sync", to={"result": "N/A", "reason": "sounds fine", "tool": None, "command": None, "stage": None, "of_sha256": None, "file": None, "measurements": []})),
    ("4 evidence words", "a missing evidence slot", "schema", "'region_motion' is a required property", drop("evidence", "region_motion")),
    ("4 evidence words", "FAIL though every number passes", "cross", "true_peak: FAIL, but every measurement passes", many(setp("status", to="in_review"), setp("evidence", "true_peak", "result", to="FAIL"))),
    ("5 event and shot", "event names a shot that does not exist", "cross", "names shot S09, which does not exist", setp("events", 0, "shot_id", to="S09")),
    ("5 event and shot", "event lies outside the shot it names", "cross", "frame 30 is outside S02", many(setp("events", 0, "shot_id", to="S02"), lambda d, b: (d["shots"][0]["event_ids"].remove("e-footstep"), d["shots"][1]["event_ids"].append("e-footstep")))),
    ("5 event and shot", "shot does not list its event", "cross", "e-lamps: S03 does not list it", lambda d, b: d["shots"][2]["event_ids"].remove("e-lamps")),
    ("5 event and shot", "event with no shot field", "schema", "'shot_id' is a required property", drop("events", 0, "shot_id")),
    ("5 event and shot", "shot with no event and no reason", "cross", "S01: needs events or a reason", lambda d, b: (d["shots"][0].update(event_ids=[]), d["events"].__delitem__(slice(0, 2)))),
    ("6 file binding", "PASS with no evidence file", "schema", "evidence/freeze/file", setp("evidence", "freeze", "file", to=None)),
    ("6 file binding", "hash that is not a hash", "schema", "file/sha256: 'nope'", setp("evidence", "freeze", "file", "sha256", to="nope")),
    ("6 file binding", "report edited after it was recorded", "files", "evidence/freeze.json does not have the recorded hash", rewrite("evidence/freeze.json", b"{\"v\": [0]}")),
    ("6 file binding", "report deleted", "files", "evidence/loudness.json is missing", lambda d, b: (b / "evidence/loudness.json").unlink()),
    ("6 file binding", "film re-encoded after it was measured", "files", "film.mp4 does not have the recorded hash", rewrite("film.mp4", b"another encode")),
    ("6 file binding", "evidence from an older export", "cross", "true_peak: measured on another file than the deliverable", setp("evidence", "true_peak", "of_sha256", to="a" * 64)),
    ("6 file binding", "draft evidence used to finish", "cross", "draft evidence cannot finish a film", setp("evidence", "freeze", "stage", to="draft")),
    ("6 file binding", "timing.json edited by hand", "files", "not the timing this contract generates", lambda d, b: ((b / "timing.json").write_bytes(b"{}"), d["timebase"]["generated_timing"].update(sha256=hashlib.sha256(b"{}").hexdigest()))),
    ("6 file binding", "seek check from an older scene", "cross", "seek_order: measured on another file than the recorded sources", setp("evidence", "seek_order", "of_sha256", to="c" * 64)),
    ("6 file binding", "no source manifest for a finished film", "schema", "sources: None", setp("sources", to=None)),
    ("7 playback", "accepted because the contact sheet looked right", "schema", "human_playback/basis", setp("human_playback", "basis", to="contact sheet")),
    ("7 playback", "accepted with no person", "schema", "human_playback/person", setp("human_playback", "person", to=None)),
    ("7 playback", "accepted, never heard", "cross", "accepted without sound", setp("human_playback", "sound_heard", to=False)),
    ("7 playback", "accepted, not at full speed", "schema", "human_playback/full_speed", setp("human_playback", "full_speed", to=False)),
    ("7 playback", "accepted on a tool's word", "schema", "'tool' was unexpected", setp("human_playback", "tool", to="loudness meter")),
    ("7 playback", "signed by an agent", "cross", "signed by an agent", setp("human_playback", "person", to="agent one")),
    ("7 playback", "of another export", "cross", "human playback is of another file", setp("human_playback", "film_sha256", to="b" * 64)),
    ("7 playback", "finished while playback is pending", "schema", "human_playback/state: 'accepted' was expected", setp("human_playback", to={"state": "pending", "basis": None, "person": None, "date": None, "device": None, "full_speed": None, "sound_heard": None, "phone_size": None, "film_sha256": None, "notes": None})),
    ("7 playback", "final cut approved by an agent", "schema", "approvals/final/by_kind", setp("approvals", "final", "by_kind", to="agent")),
    ("8 time", "shots overlap", "cross", "expected start 120, got 110", setp("shots", 1, "start_frame", to=110)),
    ("8 time", "gap between shots", "cross", "expected start 120, got 130", setp("shots", 1, "start_frame", to=130)),
    ("8 time", "last shot stops early", "cross", "shots end at 480, film has 481", setp("format", "frames", to=481)),
    ("8 time", "decimal frame rate", "schema", "format/rational_fps: 59.94", setp("format", "rational_fps", to=59.94)),
    ("8 time", "event off its beat by one frame", "cross", "beat 6 is frame 180, not 181", many(setp("events", 2, "frame", to=181), setp("events", 2, "sound", "sample", to=144800))),
    ("8 time", "accumulated rounding allowed", "schema", "'half_up_once' was expected", setp("timebase", "rounding", to="per_beat")),
    ("8 time", "frames of a region unaccounted for", "cross", "S02/keeper: moving and hold intervals do not cover", setp("shots", 1, "motion", 0, "holds", to=[])),
    ("8 time", "a hold with no reason", "schema", "holds/0/reason", setp("shots", 1, "motion", 0, "holds", 0, "reason", to="")),
    ("8 time", "no subject region", "schema", "shots/1/motion", lambda d, b: d["shots"][1]["motion"].__setitem__(0, dict(d["shots"][1]["motion"][0], kind="background"))),
    ("8 time", "locked camera that moves", "cross", "S01: camera move locked disagrees", setp("shots", 0, "motion", 1, to={"region": "camera", "kind": "camera", "moving": [[0, 120]], "holds": []})),
    ("8 time", "text gone before it can be read", "cross", "needs 1.40 s", setp("shots", 2, "allowed_text", 0, "to", to=420)),
    ("9 picture", "lens and field of view disagree", "cross", "sensor is 27.95 degrees, not 39.6", setp("shots", 1, "lens", "sensor_width_mm", to=24.89)),
    ("9 picture", "lens with no sensor", "schema", "'sensor_width_mm' is a required property", drop("shots", 1, "lens", "sensor_width_mm")),
    ("9 picture", "color that is not in the palette", "cross", "unknown palette color neon", setp("shots", 1, "palette", to=["neon"])),
    ("9 picture", "shot with no story change", "schema", "'story_change' is a required property", drop("shots", 1, "story_change")),
    ("9 picture", "shot in no part of the story", "cross", "S02: in no part of the story", setp("intent", "story", "development", "shot_ids", to=["S01"])),
    ("9 picture", "film writes to the world", "schema", "world/authority", setp("world", "authority", to="read_write")),
    ("10 caps and roles", "in review before the first shot was approved", "schema", "approvals/first_shot/state", many(setp("status", to="in_review"), setp("approvals", "first_shot", to={"state": "pending", "by": None, "by_kind": None, "date": None, "artifact": None}))),
    ("10 caps and roles", "reviewer called independent who also made it", "cross", "called independent but also made the film", many(setp("roles", "reviewer", "mode", to="independent_agent"))),
    ("10 caps and roles", "four revisions under a cap of three", "cross", "S02: 4 revisions, cap 3", setp("revisions", to=[{"shot_id": "S02", "number": k, "failed_check": "subject size", "changed": "moved the camera closer"} for k in (1, 2, 3, 4)])),
    ("10 caps and roles", "no parallel render cap", "schema", "'parallel_renders' is a required property", drop("caps", "parallel_renders")),
    ("10 caps and roles", "stopped with no blocker", "schema", "blocker: None", many(setp("status", to="stopped"))),
    ("10 caps and roles", "machine path in a file reference", "schema", "deliverable/path", setp("deliverable", "path", to="C:" + "/film.mp4")),
    ("10 caps and roles", "unknown field", "schema", "'fpss' was unexpected", setp("format", "fpss", to=30)),
]
CLEAN = [
    ("the example, as a plan", None),
    ("a finished film with real files behind it", lambda d, b: None),
    ("the same film waiting for a person", many(setp("status", to="awaiting_playback"), setp("human_playback", to={"state": "pending", "basis": None, "person": None, "date": None, "device": None, "full_speed": None, "sound_heard": None, "phone_size": None, "film_sha256": None, "notes": None}))),
    ("an all-wide terrain film a person accepted", many(wide_all("The whole film shows the landscape"), setp("controls", "all_wide_approved_by", to="the director"),
        lambda d, b: d["evidence"].update(subject_size=dict(d["evidence"]["subject_size"], result="UNKNOWN", reason="not measured yet", measurements=[], file=None)), setp("status", to="in_review"))),
    ("a deliberate overlap with a reason", many(setp("events", 2, "sound", "length_samples", to=30000), setp("events", 3, "sound", "overlap_reason", to="The ratchet rings into the next turn"),
        lambda d, b: d["timebase"].update(generated_timing={"path": "timing.json", "sha256": None}))),
    ("a fourth revision after the cap was raised on the record", many(setp("revisions", to=[{"shot_id": "S02", "number": k, "failed_check": "subject size", "changed": "moved the camera closer"} for k in (1, 2, 3, 4)]),
        setp("caps", "raises", to=[{"cap": "revisions_per_shot", "shot_id": "S02", "to": 4, "raised_by": "the director", "reason": "One more pass on the hands is worth it"}]))),
]


def selftest():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    problems, layers, kinds = [], {"schema": 0, "cross": 0, "files": 0}, {}
    with tempfile.TemporaryDirectory() as td:
        for k, (label, fn) in enumerate(CLEAN):
            base = Path(td) / f"clean{k}"
            base.mkdir()
            d = json.loads(EXAMPLE.read_text(encoding="utf-8")) if fn is None else finished_sample(base)
            if fn:
                fn(d, base)
            found = [p for layer in check(d, base, schema).values() for p in layer]
            if found:
                problems.append(f"clean contract rejected: {label}: {found[0]}")
        for k, (kind, label, layer, why, fn) in enumerate(DEFECTS):
            base = Path(td) / f"d{k}"
            base.mkdir()
            d = finished_sample(base)
            fn(d, base)
            res = check(d, base, schema)
            caught = [x for x in ("schema", "cross", "files") if res[x]]
            if not caught:
                problems.append(f"planted defect accepted: {kind}: {label}")
            elif layer not in caught:
                problems.append(f"{kind}: {label}: expected the {layer} layer, caught by {caught[0]}: {res[caught[0]][0]}")
            elif not any(why in x for x in res[layer]):
                problems.append(f"{kind}: {label}: rejected for another reason: {res[layer][0]}")
            else:
                layers[layer] += 1
                kinds[kind] = kinds.get(kind, 0) + 1
    for p in problems:
        print("FAIL", p)
    print(f"director contract: {len(CLEAN)} clean contracts accepted, {sum(layers.values())} of {len(DEFECTS)} planted defects rejected for the predicted reason "
          f"(schema {layers['schema']}, cross-field {layers['cross']}, files {layers['files']}), {len(problems)} problems")
    print("  by kind: " + ", ".join(f"{k}: {v}" for k, v in kinds.items()))
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("contract", nargs="?")
    ap.add_argument("--timing", action="store_true")
    ap.add_argument("--finished", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    try:
        import jsonschema  # noqa: F401
    except ImportError:
        print("NOT RUN: install jsonschema to check the contract")
        return 2
    if a.selftest:
        return 1 if selftest() else 0
    if not a.contract:
        ap.print_usage()
        return 3
    try:
        p = Path(a.contract)
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"BAD INPUT {e}")
        return 3
    res = check(d, p.parent)
    found = [(layer, x) for layer, xs in res.items() for x in xs]
    if a.timing and not res["schema"] and not res["cross"]:
        print(json.dumps(timing(d), indent=1))
        return 0
    for layer, x in found:
        print(f"FAIL {layer}: {x}")
    if found:
        return 1
    counts = {r: sum(s["result"] == r for s in d["evidence"].values()) for r in ("PASS", "FAIL", "UNKNOWN", "N/A")}
    print(f"VALID as {d['status']}: evidence " + ", ".join(f"{k} {v}" for k, v in counts.items()) + f"; human playback {d['human_playback']['state']}")
    return 2 if a.finished and d["status"] != "finished" else 0


if __name__ == "__main__":
    sys.exit(main())

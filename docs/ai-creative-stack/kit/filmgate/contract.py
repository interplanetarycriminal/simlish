"""The director contract: one JSON file that says what the film must be. Strict keys and exact timing arithmetic."""
import json
import re
from fractions import Fraction
from pathlib import Path


class BadContract(Exception):
    pass


TOP = {"schema", "title", "intent", "notes", "film", "sha256", "page", "media", "timing", "rules", "subjects", "shots", "events", "audio", "text", "loop", "freeze", "human"}
PAGE = {"file", "root", "query", "size", "ready", "inject", "patch", "seekSamples", "maskEvery", "timeout"}
MEDIA = {"fps", "frames", "size", "duration", "codec", "profile", "pixFmt", "color", "faststart", "container", "cadence"}
TIMING = {"bpm", "beat0"}
RULES = {"minSubjectWidth", "safe", "maxExemptShare", "maxHoldShare", "eventToleranceFrames", "soundToleranceMs", "readPerWord", "readBase", "minContrast", "largeContrast", "minCapHeight"}
SUBJECT = {"kind", "mask", "note"}
SHOT = {"id", "start", "end", "enter", "dissolve", "subject", "action", "camera", "lens", "focus", "palette", "wide", "noSubject", "minWidth", "allow", "holds", "note"}
HOLD = {"from", "to", "who", "why"}
ALLOW = {"clip", "outsideSafe", "why"}
EVENT = {"id", "frame", "beat", "picture", "sound", "why"}
PICTURE = {"kind", "subject", "box", "expr", "tolerance", "window"}
SOUND = {"offset", "sample", "tolerance", "band", "burst", "with"}
AUDIO = {"codec", "rate", "channels", "loudness", "truePeak", "maxSilence", "silences", "balance", "bed", "unlisted", "maxOffsetFrames"}
TEXT = {"id", "words", "from", "to", "box", "minContrast", "why"}
FREEZE = {"noiseDb", "seconds", "meanGray"}
KINDS = {"start", "stop", "hit", "peak", "light", "cut", "state"}
EDGES = {"left", "right", "top", "bottom"}
DEFAULT_RULES = {"minSubjectWidth": None, "safe": 0.05, "maxExemptShare": 0.5, "maxHoldShare": 0.5, "eventToleranceFrames": 1, "soundToleranceMs": None,
                 "readPerWord": 0.3, "readBase": 0.5, "minContrast": 4.5, "largeContrast": 3.0, "minCapHeight": 6.0}


def is_int(x):
    return type(x) is int


def rational(x, what):
    """An exact number: an integer, a decimal string or a fraction string. Floats are refused, they are already rounded."""
    if is_int(x):
        return Fraction(x)
    if isinstance(x, str) and re.fullmatch(r"-?\d+(\.\d+)?|-?\d+/[1-9]\d*", x.strip()):
        return Fraction(x.strip())
    raise BadContract(f"{what} must be an integer or a string such as \"30000/1001\" or \"2.5\", got {x!r}")


def round_half_up(f):
    return (2 * f.numerator + f.denominator) // (2 * f.denominator)


def beat_frame(beat, bpm, fps, beat0=Fraction(0)):
    """Frame of a beat: multiplied exactly, rounded once."""
    return round_half_up(beat0 + beat * 60 * fps / bpm)


def sample_at(frame, fps, rate, offset=Fraction(0)):
    return round_half_up((Fraction(frame) + offset) / fps * rate)


def keys(obj, allowed, where):
    if not isinstance(obj, dict):
        raise BadContract(f"{where} must be an object")
    extra = sorted(set(obj) - allowed)
    if extra:
        raise BadContract(f"{where}: unknown key {', '.join(extra)}")


def is_reason(x):
    """A reason is words, not true, not a space and not a dash."""
    return isinstance(x, str) and len(re.sub(r"\W", "", x)) >= 8


def box_of(b, where):
    if not (isinstance(b, list) and len(b) == 4 and all(type(v) in (int, float) for v in b) and b[2] > 0 and b[3] > 0):
        raise BadContract(f"{where} must be [x, y, width, height]")
    return [float(v) for v in b]


def need(cond, msg):
    if not cond:
        raise BadContract(msg)


def load(source):
    """Returns the contract with defaults filled. Raises BadContract on anything malformed or misspelled."""
    if isinstance(source, dict):
        c, base, raw = json.loads(json.dumps(source)), Path("."), json.dumps(source, sort_keys=True).encode()
    else:
        p = Path(source)
        try:
            raw = p.read_bytes()
            c = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError) as e:
            raise BadContract(f"{p.name}: {e}") from None
        base = p.parent
    keys(c, TOP, "contract")
    need(c.get("schema") == "filmgate-contract/1", 'schema must be "filmgate-contract/1"')
    c["base"], c["raw"] = base, raw

    m = c.get("media")
    keys(m, MEDIA, "media")
    c["fps"] = rational(m.get("fps"), "media.fps")
    need(c["fps"] > 0, "media.fps must be positive")
    need(is_int(m.get("frames")) and m["frames"] > 0, "media.frames must be a positive integer")
    c["n"] = m["frames"]
    need(isinstance(m.get("size"), list) and len(m["size"]) == 2 and all(is_int(v) and v > 0 for v in m["size"]), "media.size must be [width, height]")

    rules = c.get("rules") or {}
    keys(rules, RULES, "rules")
    c["rules"] = {**DEFAULT_RULES, **rules}
    if c["rules"]["minSubjectWidth"] is None:  # 170 px on a picture 1920 px wide, scaled
        c["rules"]["minSubjectWidth"] = round(170 * m["size"][0] / 1920, 1)
    for k in ("maxExemptShare", "maxHoldShare"):
        need(0 <= float(c["rules"][k]) < 1, f"rules.{k} must be at least 0 and under 1")

    t = c.get("timing") or {}
    keys(t, TIMING, "timing")
    c["bpm"] = rational(t["bpm"], "timing.bpm") if t.get("bpm") is not None else None
    need(c["bpm"] is None or c["bpm"] > 0, "timing.bpm must be positive")
    c["beat0"] = rational(t.get("beat0", 0), "timing.beat0")

    subs = c["subjects"] = c.get("subjects") or {}
    need(isinstance(subs, dict), "subjects must be an object")
    forms = {"hook", "chroma", "idPass", "boxes", "bounds"}
    for k, s in subs.items():
        keys(s, SUBJECT, f"subject {k}")
        s.setdefault("kind", "character")
        need(s["kind"] in ("character", "rigid"), f"subject {k}: kind must be character or rigid")
        mk = s.get("mask")
        if mk is not None:
            need(isinstance(mk, dict) and len(forms & set(mk)) == 1 and not set(mk) - forms - {"tolerance", "color"}, f"subject {k}: mask needs exactly one of {', '.join(sorted(forms))}")
            if "chroma" in mk:
                need(isinstance(mk["chroma"], list) and len(mk["chroma"]) == 3, f"subject {k}: chroma must be [r, g, b]")
            if "boxes" in mk:
                need(isinstance(mk["boxes"], list) and mk["boxes"], f"subject {k}: boxes must be a list of [frame, [x, y, w, h]]")
                for b in mk["boxes"]:
                    need(isinstance(b, list) and len(b) == 2 and is_int(b[0]), f"subject {k}: each box is [frame, [x, y, w, h]]")
                    box_of(b[1], f"subject {k} box")

    need(isinstance(c.get("shots"), list) and c["shots"], "shots must be a non-empty list")
    for i, s in enumerate(c["shots"]):
        keys(s, SHOT, f"shot {i}")
        need(isinstance(s.get("id"), str) and s["id"], f"shot {i}: id must be a non-empty string")
        w = f"shot {s['id']}"
        for k in ("start", "end"):
            need(is_int(s.get(k)), f"{w}: {k} must be an integer frame")
        s.setdefault("enter", "cut" if i else "start")
        need(s["enter"] in ("start", "cut", "continuous", "dissolve"), f"{w}: enter must be cut, continuous or dissolve")
        if s["enter"] == "dissolve":
            need(is_int(s.get("dissolve")) and s["dissolve"] > 1, f"{w}: dissolve must be its length in frames")
        need(s.get("subject") is None or s["subject"] in subs, f"{w}: subject {s.get('subject')!r} is not declared")
        al = s.setdefault("allow", {})
        keys(al, ALLOW, f"{w} allow")
        need(not set(al.get("clip") or []) - EDGES, f"{w}: allow.clip takes left, right, top, bottom")
        for h in s.setdefault("holds", []):
            keys(h, HOLD, f"{w} hold")
            need(is_int(h.get("from")) and is_int(h.get("to")), f"{w}: hold from and to must be integer frames")
            h.setdefault("who", "frame")
            need(h["who"] == "frame" or h["who"] in subs, f"{w}: hold.who must be frame or a subject")

    evs = c.setdefault("events", [])
    need(isinstance(evs, list), "events must be a list")
    for i, e in enumerate(evs):
        keys(e, EVENT, f"event {i}")
        need(isinstance(e.get("id"), str) and e["id"], f"event {i}: id must be a non-empty string")
        w = f"event {e['id']}"
        if e.get("beat") is not None:
            need(c["bpm"] is not None, f"{w}: beat needs timing.bpm")
            e["beatExact"] = rational(e["beat"], f"{w} beat")
        need(e.get("frame") is None or is_int(e["frame"]), f"{w}: frame must be an integer")
        need(e.get("frame") is not None or e.get("beat") is not None, f"{w}: needs frame or beat")
        pic, snd = e.get("picture"), e.get("sound")
        if pic is not None:
            keys(pic, PICTURE, f"{w} picture")
            need(pic.get("kind") in KINDS, f"{w}: picture.kind must be one of {', '.join(sorted(KINDS))}")
            need(pic.get("subject") is None or pic["subject"] in subs, f"{w}: picture.subject is not declared")
            if pic.get("box") is not None:
                pic["box"] = box_of(pic["box"], f"{w} box")
            need(pic["kind"] != "state" or isinstance(pic.get("expr"), str), f"{w}: state needs expr")
        if snd is not None:
            keys(snd, SOUND, f"{w} sound")
            snd["offsetExact"] = rational(snd.get("offset", 0), f"{w} sound.offset")
            need(snd.get("sample") is None or is_int(snd["sample"]), f"{w}: sound.sample must be an integer sample index")

    a = c.setdefault("audio", None)
    if a is not None:
        keys(a, AUDIO, "audio")
        need(a.get("unlisted", "fail") in ("fail", "allow"), "audio.unlisted must be fail or allow")
        need(a.get("unlisted") != "allow" or is_reason(a.get("bed")), "audio.unlisted allow needs audio.bed, saying what makes the other onsets")

    for i, t in enumerate(c.setdefault("text", [])):
        keys(t, TEXT, f"text {i}")
        need(isinstance(t.get("id"), str) and isinstance(t.get("words"), str) and t["words"].strip(), f"text {i}: id and words are required")
        need(is_int(t.get("from")) and is_int(t.get("to")) and t["from"] < t["to"], f"text {t['id']}: from and to must be integer frames")
        t["box"] = box_of(t.get("box"), f"text {t['id']} box")

    c.setdefault("loop", "none")
    need(c["loop"] in ("none", "seamless", "cut"), "loop must be none, seamless or cut")
    fr = c.get("freeze") or {}
    keys(fr, FREEZE, "freeze")
    c["freeze"] = {"noiseDb": -60, "seconds": 0.5, "meanGray": None, **fr}
    pg = c.get("page")
    if pg is not None:
        keys(pg, PAGE, "page")
        need(isinstance(pg.get("file"), str), "page.file is required")
    c["human"] = c.get("human") or {}
    keys(c["human"], {"signoff"}, "human")
    return c


# ------------------------------------------------------------------ checks on the contract itself
def coverage(c, decoded):
    p, last, seen = [], 0, set()
    for s in c["shots"]:
        a, b = s["start"], s["end"]
        if s["id"] in seen:
            p.append(f"shot id {s['id']} is used twice")
        seen.add(s["id"])
        if b <= a:
            p.append(f"shot {s['id']} has no frames ({a} to {b})")
            continue
        if a > last:
            p.append(f"frames {last} to {a - 1} belong to no shot")
        elif a < last:
            p.append(f"shot {s['id']} starts at {a}, inside the shot before it, which ends at {last}")
        last = max(last, b)
    if last < decoded:
        p.append(f"frames {last} to {decoded - 1} belong to no shot")
    elif last > decoded:
        p.append(f"the last shot ends at {last}, the film has {decoded} frames")
    return p


def event_frames(c):
    for e in c["events"]:
        if e.get("beat") is not None:
            e["beatFrame"] = beat_frame(e["beatExact"], c["bpm"], c["fps"], c["beat0"])
            if e.get("frame") is None:
                e["frame"] = e["beatFrame"]
    return c["events"]


def event_list(c, decoded, rate):
    """Order, bounds, unique ids, exact beats, exact samples, bounded offsets."""
    p, seen, last = [], set(), -1
    event_frames(c)
    limit = rational((c["audio"] or {}).get("maxOffsetFrames", 3), "audio.maxOffsetFrames")
    for e in c["events"]:
        if e["id"] in seen:
            p.append(f"event id {e['id']} is used twice")
        seen.add(e["id"])
        if not 0 <= e["frame"] < decoded:
            p.append(f"event {e['id']} at frame {e['frame']} is outside the film")
        if e["frame"] < last:
            p.append(f"event {e['id']} is out of order")
        last = max(last, e["frame"])
        if e.get("beatFrame") is not None and e["beatFrame"] != e["frame"]:
            p.append(f"event {e['id']}: beat {e['beat']} at {c['bpm']} BPM and {c['fps']} fps is frame {e['beatFrame']}, the contract says {e['frame']}")
        s = e.get("sound")
        if s is not None:
            if c["audio"] is None:
                p.append(f"event {e['id']} has a sound but the contract declares no audio")
                continue
            off = s["offsetExact"]
            if abs(off) > limit:
                p.append(f"event {e['id']}: sound offset {off} frames is more than {limit}")
            e["sampleExact"] = sample_at(e["frame"], c["fps"], rate, off) if rate else None
            if rate and s.get("sample") is not None and s["sample"] != e["sampleExact"]:
                p.append(f"event {e['id']}: sample {s['sample']} is declared, frame {e['frame']} with offset {off} is sample {e['sampleExact']}")
    return p

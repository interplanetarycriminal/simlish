"""Draw the report: a page with one timeline for everything that was measured, the findings, and a contact sheet every 0.25 s."""
import html
import json
import math
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import media as M

TINT = ["#7fb2d9", "#d9a86c", "#8fc0a0", "#c79ac9", "#d98f86", "#9aa5dd", "#c3bd74", "#7fc4c4", "#b8a08c"]
MARK = {"PASS": "#3fa37c", "FAIL": "#e0503c", "UNKNOWN": "#d79b1e", "N/A": "#8b9097"}
HELD = "#4f7ea6"
WORD = {"PASS": "Pass", "FAIL": "Fail", "UNKNOWN": "Unknown", "N/A": "Not applicable"}
NAMES = {
    "evidence": "Bound to the file", "container": "Container and stream", "decode": "Full decode", "faststart": "Index at the front", "colorTags": "Color tags", "cadence": "Frame cadence",
    "coverage": "Shot coverage", "cuts": "Cuts", "freezeFrame": "Whole-frame freeze", "freezeSubject": "Frozen subject", "holdBudget": "Declared holds",
    "subjectSize": "Subject size", "wideExceptions": "Wide exceptions", "framing": "Framing",
    "eventList": "Event list", "eventPicture": "Events in the picture", "eventSound": "Events in the sound", "soundExtra": "Unlisted sounds",
    "audioStream": "Audio stream", "audioLength": "Audio length", "loudness": "Loudness", "truePeak": "True peak", "clipping": "Clipping", "silence": "Silence", "balance": "Channel balance",
    "readingTime": "Reading time", "textContrast": "Text legibility", "pageMatch": "Page made this film", "seek": "Seek order", "loopSeam": "Loop seam",
    "humanWatch": "Watched at full speed", "humanListen": "Listened to", "humanPhone": "Watched at phone size"}
CSS = """
:root{--ink:#16181b;--soft:#5c6269;--line:#d5d8d6;--paper:#f3f4f1;--card:#fff;--reel:#15171a;--reel-ink:#e8e9e6;--reel-soft:#8d949b}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main,header{max-width:1240px;margin:0 auto;padding:0 28px}
h1,h2,h3,.big{font-family:Bahnschrift,"DIN Alternate","Roboto Condensed","Segoe UI",sans-serif;font-weight:600;letter-spacing:-.005em}
header{padding-top:40px;padding-bottom:26px;display:grid;grid-template-columns:1fr auto;gap:24px;align-items:end}
h1{font-size:38px;line-height:1.08;margin:0 0 8px}
header p{margin:0;color:var(--soft)}
.verdict{text-align:right}
.big{font-size:38px;line-height:1.08}
.verdict small{display:block;color:var(--soft);font-size:14px}
.band{background:var(--reel);color:var(--reel-ink);padding:26px 0 30px}
.band .wrap{max-width:1240px;margin:0 auto;padding:0 28px;overflow-x:auto}
.band svg{display:block;width:100%;min-width:860px;height:auto}
.band h2{margin:26px 0 2px}.key{margin:0 0 12px;color:var(--reel-soft);font-size:13.5px}
.band .sheet{display:block;width:100%;min-width:860px;height:auto}
h2{font-size:21px;margin:38px 0 12px}
.finding{background:var(--card);border-left:5px solid var(--c);padding:13px 18px 14px;margin:0 0 8px}
.finding h3{margin:0 0 2px;font-size:17px;display:flex;gap:10px;align-items:baseline}
.finding h3 b{color:var(--c);font-weight:600;font-size:14px}
.finding ul{margin:4px 0 0;padding-left:18px}
.finding p{margin:0}
table{border-collapse:collapse;width:100%;background:var(--card)}
td,th{text-align:left;vertical-align:top;padding:8px 14px;border-bottom:1px solid var(--line)}
tr:last-child td{border-bottom:0}
th{font-weight:600;color:var(--soft);font-size:13px}
td:first-child{white-space:nowrap;font-weight:600}
.s{white-space:nowrap;font-weight:600}
.s::before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--c);margin-right:7px}
.all td:first-child{width:210px}.all td:nth-child(2){width:150px}
.tight td:not(:last-child),.tight th{white-space:nowrap}
.scroll{overflow-x:auto}
.none{margin:0;color:var(--soft)}
.num{text-align:right}
.evidence{color:var(--soft);font-size:13.5px;margin:34px 0 60px;overflow-wrap:anywhere}
.evidence code{font:12.5px/1.6 "Cascadia Mono",Consolas,monospace;color:var(--ink)}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
.two img{width:100%;display:block}
.two figcaption{font-size:13px;color:var(--soft);padding:3px 0 12px}
figure{margin:0}
@media (max-width:700px){header{grid-template-columns:1fr}.verdict{text-align:left}main,header,.band .wrap{padding-left:16px;padding-right:16px}h1,.big{font-size:29px}td:first-child{white-space:normal}td,th{padding:7px 9px}.all td:first-child{width:auto}.all td:nth-child(2){width:auto}.all td:last-child{overflow-wrap:anywhere}}
"""


def e(x):
    return html.escape(str(x))


def path(points):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def in_hold(c, a, b, who=None, slack=3):
    """Is a span covered by a declared hold of the frame or of this subject?"""
    return any(h["from"] - slack <= a and b <= h["to"] + slack + 1 for s in c["shots"] for h in s["holds"] if h["who"] in ("frame", who))


# ------------------------------------------------------------------ timeline
def timeline(rep, c):
    W, L, R = 1240, 112, 12
    n, fps, s = rep["film"]["frames"], rep["film"]["frames"] / rep["film"]["seconds"], rep["series"]
    X = lambda f: L + (W - L - R) * f / n  # noqa: E731
    out, y = [], 8
    soft, ink = "#8d949b", "#e8e9e6"

    def label(text, yy, sub=None):
        out.append(f'<text x="0" y="{yy}" fill="{ink}" font-size="14" font-weight="600">{e(text)}</text>')
        if sub:
            out.append(f'<text x="0" y="{yy + 16}" fill="{soft}" font-size="12">{e(sub)}</text>')

    def frame_box(x0, x1, yy, h, fill, extra=""):
        out.append(f'<rect x="{X(x0):.1f}" y="{yy:.1f}" width="{max(1.0, X(x1) - X(x0)):.1f}" height="{h:.1f}" fill="{fill}" {extra}/>')
    tint = {sh["id"]: TINT[i % len(TINT)] for i, sh in enumerate(c["shots"])}
    top = y
    # shots
    label("Shots", y + 20, f"{len(c['shots'])} declared")
    for sh in c["shots"]:
        x0, x1 = X(sh["start"]), X(min(n, sh["end"]))
        dash = ' stroke="#15171a" stroke-width="2" stroke-dasharray="5 4"' if sh.get("wide") or not sh.get("subject") else ' stroke="#15171a" stroke-width="2"'
        out.append(f'<rect x="{x0:.1f}" y="{y}" width="{max(2, x1 - x0):.1f}" height="36" fill="{tint[sh["id"]]}" fill-opacity="{0.55 if sh.get("wide") or not sh.get("subject") else 1}"{dash}/>')
        if x1 - x0 > 8 * len(sh["id"]) + 8:
            out.append(f'<text x="{x0 + 7:.1f}" y="{y + 23}" fill="#15171a" font-size="14" font-weight="600">{e(sh["id"])}</text>')
        if sh.get("wide") and x1 - x0 > 8 * len(sh["id"]) + 60:
            out.append(f'<text x="{x1 - 7:.1f}" y="{y + 23}" fill="#15171a" font-size="12" text-anchor="end">wide</text>')
    declared = {sh["start"] for sh in c["shots"] if sh["enter"] == "cut"}
    for g in s["cuts"]:
        col = ink if g in declared else MARK["FAIL"]
        out.append(f'<path d="M{X(g):.1f} {y - 6}V{y + 44}" stroke="{col}" stroke-width="{1.5 if g in declared else 3}"/>')
    for g in declared - set(s["cuts"]) - {0}:
        out.append(f'<path d="M{X(g):.1f} {y - 6}V{y + 44}" stroke="{MARK["FAIL"]}" stroke-width="2" stroke-dasharray="3 3"/>')
    y += 62
    # motion
    m = np.array(s["motion"])
    cam = np.array([v if v is not None else np.nan for v in s.get("camera") or [np.nan] * n], float)
    cap = float(np.percentile(m[1:], 97)) * 1.15 + 1e-6
    label("Motion", y + 16, "change per frame")
    h = 54
    for sh in c["shots"]:
        for hd in sh["holds"]:
            frame_box(hd["from"], hd["to"], y, h, HELD, 'fill-opacity="0.45"')
    for a, b in list(s.get("still") or []) + [[x[0], x[1]] for x in s.get("ffFreeze") or []]:
        if not in_hold(c, a, b):
            frame_box(a, b, y, h, MARK["FAIL"], 'fill-opacity="0.22"')
    pts = [(X(i), y + h - h * min(1.0, m[i] / cap)) for i in range(1, n)]
    out.append(f'<path d="{path(pts)}L{X(n - 1):.1f} {y + h}L{X(1):.1f} {y + h}Z" fill="#6f7a85"/>')
    if np.isfinite(cam).any():
        top_c = np.nanpercentile(cam, 97) * 1.15 + 1e-6
        seg = []
        for i in range(1, n):
            if np.isfinite(cam[i]):
                seg.append((X(i), y + h - h * min(1.0, cam[i] / top_c)))
            elif len(seg) > 1:
                out.append(f'<path d="{path(seg)}" fill="none" stroke="#f0d9a0" stroke-width="1.3"/>')
                seg = []
            else:
                seg = []
        if len(seg) > 1:
            out.append(f'<path d="{path(seg)}" fill="none" stroke="#f0d9a0" stroke-width="1.3"/>')
        out.append(f'<text x="0" y="{y + 49}" fill="#f0d9a0" font-size="12">camera speed</text>')
    y += h + 22
    # subject
    if s.get("subjectWidth"):
        rows = rep["checks"]["subjectSize"].get("shots", {})
        most = max([p[1] for v in s["subjectWidth"].values() for p in v] + [1])
        top_w = min(most, 4.5 * max([r.get("need", 1) for r in rows.values()] + [1])) * 1.05  # very wide close-ups are cut off at the top
        h = 58
        label("Subject", y + 16, "visible width, px")
        for sid, pts in s["subjectWidth"].items():
            sh = next(q for q in c["shots"] if q["id"] == sid)
            if len(pts) > 1:
                P = [(X(f), y + h - h * min(1.0, w / top_w)) for f, w in pts]
                out.append(f'<path d="{path(P)}L{P[-1][0]:.1f} {y + h}L{P[0][0]:.1f} {y + h}Z" fill="{tint[sid]}" fill-opacity="{0.4 if sh.get("wide") else 0.85}"/>')
            need = rows.get(sid, {}).get("need")
            if need:
                yy = y + h - h * min(need, top_w) / top_w
                out.append(f'<path d="M{X(sh["start"]):.1f} {yy:.1f}H{X(min(n, sh["end"])):.1f}" stroke="{ink}" stroke-width="1.2" stroke-dasharray="{"2 5" if sh.get("wide") else "none"}"/>')
        out.append(f'<text x="0" y="{y + 49}" fill="{soft}" font-size="12">line: the minimum</text>')
        y += h + 8
    sm = s.get("subjectMotion") or {}
    if any(v["windows"] for v in sm.values()):
        label("Alive", y + 12, "blue: declared hold" if any(q["holds"] for q in c["shots"]) else None)
        for sid, v in sm.items():
            for w in v["windows"]:
                nxt = min((q[0] for q in v["windows"] if q[0] > w[0]), default=w[1])
                held = w[2] is False and in_hold(c, w[0], w[1], next(q.get("subject") for q in c["shots"] if q["id"] == sid))
                frame_box(w[0], max(nxt, w[0] + 1), y + 2, 11, HELD if held else {True: MARK["PASS"], False: MARK["FAIL"], None: MARK["UNKNOWN"]}[w[2]])
        y += 38
    # events and sound
    ev_rows = {r["id"]: r for r in rep["checks"]["eventSound"].get("events", [])}
    ev_pic = {r["id"]: r for r in rep["checks"]["eventPicture"].get("events", [])}
    if c["events"]:
        label("Events", y + 14, f"{len(c['events'])} declared")
        lanes, put = [], []
        for ev in sorted(c["events"], key=lambda q: q["frame"]):
            x = X(ev["frame"])
            w = 6.9 * len(ev["id"]) + 16
            lane = next((i for i, q in enumerate(lanes) if x - 8 > q), None)
            if lane is None:
                lane = len(lanes)
                lanes.append(0)
            lanes[lane] = x + w
            put.append((ev, x, lane))
        depth = 17 * len(lanes) + 8
        for ev, x, lane in put:
            st = [r["status"] for r in (ev_rows.get(ev["id"]), ev_pic.get(ev["id"])) if r]
            col = MARK["FAIL"] if "FAIL" in st else MARK["UNKNOWN"] if "UNKNOWN" in st else MARK["PASS"]
            yy = y + 10 + 17 * lane
            flip = x + 6.9 * len(ev["id"]) + 12 > W - R
            out.append(f'<path d="M{x:.1f} {y}V{y + depth}" stroke="{col}" stroke-width="1" stroke-opacity="0.55"/><path d="M{x:.1f} {yy - 5}l5 5l-5 5l-5 -5Z" fill="{col}"/><text x="{x - 9 if flip else x + 9:.1f}" y="{yy + 4}" fill="{ink}" font-size="12" text-anchor="{"end" if flip else "start"}">{e(ev["id"])}</text>')
        y += max(44, depth + 10)
    if s.get("wave"):
        w = np.array(s["wave"])
        h = 60
        label("Sound", y + 16, "after encode")
        mid = y + h / 2
        sec = rep["checks"]["audioLength"].get("audio") or rep["film"]["seconds"]
        xs = [L + (W - L - R) * (k / len(w)) * sec / rep["film"]["seconds"] for k in range(len(w))]
        up = [(x, mid - h / 2 * v) for x, v in zip(xs, w)]
        dn = [(x, mid + h / 2 * v) for x, v in zip(xs, w)][::-1]
        out.append(f'<path d="{path(up + dn)}Z" fill="#7fb2d9" fill-opacity="0.75"/>')
        extra = set(s.get("extraOnsets") or [])
        for t, rise, score in s.get("onsets") or []:
            col = MARK["FAIL"] if t in extra else "#ffffff"
            if score >= 1.5 or t in extra:
                out.append(f'<path d="M{X(t * fps):.1f} {y + h + 2}v8" stroke="{col}" stroke-width="{2.4 if t in extra else 1.2}"/>')
        out.append(f'<text x="0" y="{y + 49}" fill="{soft}" font-size="12">ticks: onsets heard</text>')
        y += h + 24
        mom = s.get("momentary") or []
        if mom:
            h = 40
            lo, hi = -50, 0
            Y = lambda v: y + h - h * (min(max(v, lo), hi) - lo) / (hi - lo)  # noqa: E731
            label("Loudness", y + 16, "momentary LUFS")
            pts = [(X((k * 0.1 + 0.2) * fps), Y(v)) for k, v in enumerate(mom) if (k * 0.1 + 0.2) * fps <= n]
            out.append(f'<path d="{path(pts)}" fill="none" stroke="{ink}" stroke-width="1.4"/>')
            tgt = rep["checks"]["loudness"].get("target")
            if tgt is not None:
                out.append(f'<path d="M{L} {Y(tgt):.1f}H{W - R}" stroke="#f0d9a0" stroke-width="1" stroke-dasharray="4 4"/><text x="{W - R}" y="{Y(tgt) - 4:.1f}" fill="#f0d9a0" font-size="12" text-anchor="end">target {tgt:g}</text>')
            y += h + 22
    # words
    tx = s.get("text") or []
    if tx:
        label("Words", y + 14, "outline: needed")
        rows_y, ends = [], []
        for t in tx:
            x0 = X(t["from"])
            need = (W - L - R) * t["needSeconds"] / rep["film"]["seconds"]
            good = t["readableSeconds"] + 1e-9 >= t["needSeconds"]
            right = max(X(t["to"]), min(W - R, x0 + need))
            lane = next((i for i, q in enumerate(ends) if x0 > q + 3), None)
            if lane is None:
                lane = len(ends)
                ends.append(0)
            ends[lane] = right
            yy = y + 20 * lane
            rows_y.append(yy)
            out.append(f'<rect x="{x0:.1f}" y="{yy + 2}" width="{max(2, X(t["to"]) - x0):.1f}" height="14" fill="{MARK["PASS"] if good else MARK["FAIL"]}"/>')
            out.append(f'<rect x="{x0:.1f}" y="{yy + 2}" width="{max(2, min(W - R, x0 + need) - x0):.1f}" height="14" fill="none" stroke="{ink}" stroke-width="1" stroke-dasharray="3 3"/>')
            if X(t["to"]) - x0 > 6.4 * len(t["id"]) + 8:
                out.append(f'<text x="{x0 + 5:.1f}" y="{yy + 13}" fill="#15171a" font-size="11.5" font-weight="600">{e(t["id"])}</text>')
        y = max(rows_y) + 34
    # axis
    sec = rep["film"]["seconds"]
    step = next(k for k in (0.5, 1, 2, 5, 10, 20, 60) if sec / k <= 20)
    grid = []
    k = 0
    while k * step <= sec + 1e-6:
        x = X(k * step * fps)
        grid.append(f'<path d="M{x:.1f} {top}V{y}" stroke="#ffffff" stroke-opacity="0.07"/>')
        out.append(f'<text x="{x:.1f}" y="{y + 16}" fill="{soft}" font-size="12" text-anchor="{"end" if x > W - R - 10 else "middle" if k else "start"}">{k * step:g}{" s" if k == 0 else ""}</text>')
        k += 1
    font = 'font-family="Bahnschrift,DIN Alternate,Roboto Condensed,Segoe UI,sans-serif"'
    return f'<svg viewBox="0 0 {W} {y + 24}" {font} role="img" aria-label="Timeline of shots, motion, subject, events, sound and words">{"".join(grid)}{"".join(out)}</svg>'


# ------------------------------------------------------------------ contact sheet
def font(size):
    return ImageFont.load_default(size=size)


def sheet(rep, gate, file):
    film, c = gate.film, gate.c
    fr = film.sheet_frames
    cols = 12 if len(fr) <= 96 else 16
    cw = 152 if cols == 12 else 118
    tw, th = cw - 6, round((cw - 6) * film.h / film.w)
    ch = th + 33
    rows = math.ceil(len(fr) / cols)
    im = Image.new("RGB", (cols * cw + 6, rows * ch + 6), (21, 23, 26))
    d = ImageDraw.Draw(im)
    f1, f2 = font(11), font(10)
    tint = {s["id"]: TINT[i % len(TINT)] for i, s in enumerate(c["shots"])}
    frozen = [x for v in (rep["series"].get("subjectMotion") or {}).values() for x in v["frozen"]]
    still = [[a, b] for a, b in rep["series"].get("still") or []]
    for k, i in enumerate(fr):
        x, y = 6 + (k % cols) * cw, 6 + (k // cols) * ch
        t = film.thumbs[i]
        im.paste(Image.fromarray(cv2.resize(t, (tw, th), interpolation=cv2.INTER_AREA)), (x, y))
        sh = next((s for s in c["shots"] if s["start"] <= i < s["end"]), None)
        col = tint[sh["id"]] if sh else "#e0503c"
        d.rectangle([x, y + th + 1, x + tw - 1, y + th + 4], fill=col)
        d.text((x, y + th + 6), f"{i / film.fps:.2f}  f{i}", font=f1, fill=(190, 195, 200))
        if sh and (k == 0 or not sh["start"] <= fr[k - 1] < sh["end"]):
            d.text((x + tw - 1, y + th + 6), sh["id"], font=f1, fill=col, anchor="ra")
        nxt = fr[k + 1] if k + 1 < len(fr) else film.n
        evs = [ev["id"] for ev in c["events"] if i <= ev["frame"] < nxt]
        if evs:
            label = ", ".join(evs)
            while d.textlength(label, font=f2) > tw - 10 and len(label) > 4:
                label = label[:-2]
            d.polygon([(x + 3, y + th + 22), (x + 6, y + th + 25), (x + 3, y + th + 28), (x, y + th + 25)], fill=(240, 217, 160))
            d.text((x + 10, y + th + 19), label, font=f2, fill=(240, 217, 160))
        who = sh.get("subject") if sh else None
        if any(h["from"] <= i < h["to"] for q in c["shots"] for h in q["holds"] if h["who"] in ("frame", who)):
            d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(79, 126, 166), width=2)
        elif any(a <= i < b for a, b in still):
            d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(224, 80, 60), width=2)
        elif any(a <= i < b for a, b in frozen):
            d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(215, 155, 30), width=2)
    im.save(file, quality=68, optimize=True)


# ------------------------------------------------------------------ pages
def status(s):
    return f'<span class="s" style="--c:{MARK[s]}">{WORD[s]}</span>'


def finding(name, v):
    parts = [p for p in re.split(r"; (?![^(]*\))", v["detail"]) if p]
    body = f"<p>{e(parts[0])}</p>" if len(parts) == 1 else "<ul>" + "".join(f"<li>{e(p)}</li>" for p in parts) + "</ul>"
    return f'<div class="finding" style="--c:{MARK[v["status"]]}"><h3>{e(NAMES[name])} <b>{WORD[v["status"]]}</b></h3>{body}</div>'


def headline(rep):
    n = rep["counts"]
    fails = n["FAIL"]
    if rep["verdict"] == "FAIL":
        return f'{fails} check{"s" if fails != 1 else ""} failed', MARK["FAIL"]
    if rep["verdict"] == "PASS":
        return "Passed", MARK["PASS"]
    if rep["measured"] == "PASS":
        return "Measured clean", MARK["UNKNOWN"]
    return "Needs review", MARK["UNKNOWN"]


def dump(rep):
    """Readable JSON whose long series stay on one line each."""
    rest = {k: v for k, v in rep.items() if k != "series"}
    text = json.dumps(rest, indent=1)
    rows = ",\n  ".join(f"{json.dumps(k)}: {json.dumps(v, separators=(',', ':'))}" for k, v in rep["series"].items())
    return text[:-2] + ',\n "series": {\n  ' + rows + "\n }\n}\n"


def write_report(rep, gate, folder, stem=None):
    from filmgate import GROUPS, HUMAN
    folder.mkdir(parents=True, exist_ok=True)
    stem = stem or Path(rep["film"]["name"]).stem
    sheet(rep, gate, folder / f"{stem}.sheet.jpg")
    c, f = gate.c, rep["film"]
    word, col = headline(rep)
    bad = [(k, v) for k, v in rep["checks"].items() if v["status"] == "FAIL"]
    unk = [(k, v) for k, v in rep["checks"].items() if v["status"] == "UNKNOWN" and k not in HUMAN]
    pend = [(k, v) for k, v in rep["checks"].items() if k in HUMAN and v.get("state") == "PENDING"]
    b = []
    b.append(f'<header><div><h1>{e(rep["title"] or f["name"])}</h1><p>{e(f["name"])}, {f["seconds"]:.3f} s, {f["frames"]} frames at {e(f["fps"])} fps, {f["size"][0]} x {f["size"][1]}</p></div>'
             f'<div class="verdict"><div class="big" style="color:{col}">{word}</div><small>{rep["counts"]["PASS"]} passed, {rep["counts"]["FAIL"]} failed, {rep["counts"]["UNKNOWN"]} unknown, {rep["counts"]["N/A"]} not applicable</small></div></header>')
    b.append(f'<section class="band"><div class="wrap">{timeline(rep, c)}<h2>Every quarter second</h2><p class="key">Colored bar: the shot. Diamond: an event. Outlines: red for an undeclared still picture, amber for a frozen subject, blue for a declared hold.</p><img class="sheet" src="{e(stem)}.sheet.jpg" alt="Contact sheet with shots and events marked"></div></section><main>')
    if c.get("intent"):
        b.append(f'<h2>Intent</h2><p>{e(c["intent"])}</p>')
    if bad:
        b.append("<h2>Failed</h2>" + "".join(finding(k, v) for k, v in bad))
    if unk:
        b.append("<h2>Not proven</h2>" + "".join(finding(k, v) for k, v in unk))
    if pend:
        b.append('<h2>Waiting for a person</h2><div class="finding" style="--c:' + MARK["UNKNOWN"] + f'"><p>{e(", ".join(NAMES[k].lower() for k, _ in pend)).capitalize()}. No measurement here stands in for that. A signed record for this exact file closes it.</p></div>')
    rows = rep["checks"]["subjectSize"].get("shots") or {}
    if rows:
        b.append('<h2>Subject, shot by shot</h2><div class="scroll"><table class="tight"><tr><th>Shot</th><th>Measured by</th><th class="num">Median width</th><th class="num">Smallest</th><th class="num">Needed</th><th>Size</th><th>Moving</th></tr>')
        mv = rep["checks"]["freezeSubject"].get("shots") or {}
        for sid, r in rows.items():
            size = "wide exception" if r.get("wide") else WORD[r.get("status", "UNKNOWN")]
            px = lambda q: f"{r[q]:.0f} px" if r.get(q) is not None else ""  # noqa: E731
            m = mv.get(sid, {})
            b.append(f'<tr><td>{e(sid)}</td><td>{e(r["source"])}</td><td class="num">{px("median")}</td><td class="num">{px("minWidth")}</td><td class="num">{r["need"]:g} px</td><td>{e(size)}</td><td>{status(m["status"]) if m else ""} {e(m.get("detail", ""))}</td></tr>')
        b.append("</table></div>")
    evs = rep["checks"]["eventSound"].get("events") or []
    pics = {r["id"]: r for r in rep["checks"]["eventPicture"].get("events") or []}
    if c["events"]:
        snd = {r["id"]: r for r in evs}
        b.append('<h2>Events</h2><div class="scroll"><table><tr><th>Event</th><th class="num">Frame</th><th>Picture</th><th>Sound</th></tr>')
        for ev in c["events"]:
            p, q = pics.get(ev["id"]), snd.get(ev["id"])
            cell = lambda r: f'{status(r["status"])} {e(r["detail"])}' if r else '<span style="color:#8b9097">none declared</span>'  # noqa: E731
            b.append(f'<tr><td>{e(ev["id"])}</td><td class="num">{ev["frame"]}</td><td>{cell(p)}</td><td>{cell(q)}</td></tr>')
        b.append("</table></div>")
    for group, names in GROUPS:
        if all(rep["checks"][k]["status"] == "N/A" for k in names):
            b.append(f'<h2>{e(group)}</h2><p class="none">{len(names)} checks not applicable: {e(rep["checks"][names[0]]["detail"])}.</p>')
            continue
        b.append(f'<h2>{e(group)}</h2><table class="all">' + "".join(f'<tr><td>{e(NAMES[k])}</td><td>{status(rep["checks"][k]["status"])}</td><td>{e(rep["checks"][k]["detail"])}</td></tr>' for k in names) + "</table>")
    pg = rep["page"]
    b.append(f'<div class="evidence"><h2>Evidence</h2><p>Film SHA-256 <code>{f["sha256"]}</code><br>Contract SHA-256 <code>{rep["contract"]["sha256"]}</code>'
             + (f'<br>Page {e(pg["page"])} <code>{pg["pageSha256"]}</code>' + (f'<br>Hook {e(pg["hook"])} <code>{pg["hookSha256"]}</code>' if pg.get("hook") else "") + (f'<br>Patch, applied in memory <code>{pg["patchSha256"]}</code>' if pg.get("patchSha256") else "") if pg else "")
             + f'<br>filmgate {e(rep["version"])}, ffmpeg {e(rep["tools"]["ffmpeg"])}{", " + e(pg["chrome"]) if pg and pg.get("chrome") else ""}</p>' + "".join(f"<p>{e(x)}</p>" for x in rep["notes"] + (c.get("notes") or [])) + "</div></main>")
    doc = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="icon" href="data:,"><title>{e(rep["title"] or f["name"])}, filmgate</title><style>{CSS}</style></head><body>{"".join(b)}</body></html>\n'
    (folder / f"{stem}.html").write_text(doc, encoding="utf-8", newline="\n")
    (folder / f"{stem}.report.json").write_text(dump(rep), encoding="utf-8", newline="\n")


def write_compare(rep, ga, gb, folder):
    folder.mkdir(parents=True, exist_ok=True)
    stem = "compare"
    n = rep["picture"]["frames"]
    series = np.array(rep["picture"]["series"])
    picks, gap = [], max(6, n // 8)
    for i in np.argsort(-series):
        if series[i] > 0.3 and all(abs(int(i) - q) >= gap for q in picks):
            picks.append(int(i))
        if len(picks) == 4:
            break
    picks.sort()
    shots = {"old": {}, "new": {}}
    for tag, g in (("old", ga), ("new", gb)):
        for k, rgb in enumerate(M.frames(g.path, g.size)):
            if k in picks:
                shots[tag][k] = cv2.resize(rgb, (600, max(2, round(600 * g.film.h / g.film.w))), interpolation=cv2.INTER_AREA)
            if picks and k >= picks[-1]:
                break
    cells = []
    for i in picks:
        for tag in ("old", "new"):
            name = f"{stem}-{tag}-{i:05d}.jpg"
            Image.fromarray(shots[tag][i]).save(folder / name, quality=74)
            cells.append(f'<figure><img src="{name}" alt="{tag} frame {i}"><figcaption>{"Old" if tag == "old" else "New"}, frame {i}, {series[i]:.1f} levels apart</figcaption></figure>')
    W = 1200
    cap = max(1.0, float(series.max()) if n else 1.0)
    pts = [(W * i / max(1, n - 1), 70 - 64 * series[i] / cap) for i in range(n)]
    chart = f'<svg viewBox="0 0 {W} 92" role="img" aria-label="Difference per frame"><path d="{path(pts)}L{W} 70L0 70Z" fill="#7fb2d9"/><text x="0" y="88" fill="#8d949b" font-size="13">frame 0</text><text x="{W}" y="88" fill="#8d949b" font-size="13" text-anchor="end">frame {n - 1}, largest {cap:.1f} levels</text></svg>'
    col = {"WORSE": MARK["FAIL"], "BETTER": MARK["PASS"], "SAME": MARK["N/A"]}[rep["verdict"]]
    rows = "".join(f'<tr><td>{e(NAMES[r["check"]])}</td><td>{status(r["old"])}</td><td>{status(r["new"])}</td><td>{e(r["newDetail"]) if not r["sameWords"] else ""}</td></tr>' for r in sorted(rep["checks"], key=lambda r: {"worse": 0, "better": 1, "same": 2}[r["change"]]) if r["check"] != "evidence" and (r["change"] != "same" or not r["sameWords"]))
    snd = rep["sound"]
    said = "" if not snd else f'<h2>Sound</h2><p>{len(snd["onsetsGone"])} onset(s) gone, {len(snd["onsetsNew"])} new; level differs by over 6 dB in {len(snd["spans"])} place(s).</p>'
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="icon" href="data:,"><title>Two versions, filmgate</title><style>{CSS}</style></head><body><header><div><h1>{e(rep["old"]["name"])} and {e(rep["new"]["name"])}</h1>'
           f'<p>Two versions under one contract. Pictures differ by {rep["picture"]["median"]:.2f} levels on a median frame.</p></div><div class="verdict"><div class="big" style="color:{col}">{ {"WORSE": "Worse", "BETTER": "Better", "SAME": "No check changed"}[rep["verdict"]] }</div></div></header>'
           f'<section class="band"><div class="wrap"><h2 style="margin-top:0">Where the pictures differ</h2>{chart}<div class="two" style="margin-top:16px">{"".join(cells)}</div></div></section><main><h2>Checks that moved</h2><table><tr><th>Check</th><th>Old</th><th>New</th><th>New measurement</th></tr>{rows or "<tr><td>None</td></tr>"}</table>{said}'
           f'<div class="evidence"><p>Old <code>{rep["old"]["sha256"]}</code><br>New <code>{rep["new"]["sha256"]}</code></p></div></main></body></html>\n')
    (folder / f"{stem}.html").write_text(doc, encoding="utf-8", newline="\n")
    (folder / f"{stem}.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")

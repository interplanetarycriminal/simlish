#!/usr/bin/env python3
"""filmgate: hold a finished film against its director contract, and measure everything.

  python filmgate.py check contract.json [--film f.mp4] [--out folder] [--json r.json] [--html r.html] [--no-page] [--measured-only]
  python filmgate.py compare contract.json old.mp4 new.mp4 [--out folder]
  python filmgate.py verify report.json film.mp4          # is this report about this film?
  python filmgate.py adopt plan.json [--film f.mp4] --out contract.json   # start from templates/director-contract.json or a V16.1 timing.json

Every check reports PASS, FAIL, UNKNOWN or N/A with numbers. Exit 0 pass, 1 a check failed, 2 a check is unknown, 3 bad input.
Human playback and listening are PENDING (unknown) until a person's signed record for this exact file exists.
Needs numpy, scipy, opencv-python, Pillow; ffmpeg and ffprobe; Node 22+ and Chrome when the contract names a page.
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import threading
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contract as C  # noqa: E402
import media as M  # noqa: E402
import picture as P  # noqa: E402
import sound as S  # noqa: E402

VERSION = "1.0.0"
LOOPGATE = HERE.parent / "loopgate" / "loopgate.py"
GROUPS = [
    ("File", ["evidence", "container", "decode", "faststart", "colorTags", "cadence"]),
    ("Shots", ["coverage", "cuts", "freezeFrame", "freezeSubject", "holdBudget"]),
    ("Subject", ["subjectSize", "wideExceptions", "framing"]),
    ("Events", ["eventList", "eventPicture", "eventSound", "soundExtra"]),
    ("Sound", ["audioStream", "audioLength", "loudness", "truePeak", "clipping", "silence", "balance"]),
    ("Words", ["readingTime", "textContrast"]),
    ("Page", ["pageMatch", "seek", "loopSeam"]),
    ("People", ["humanWatch", "humanListen", "humanPhone"]),
]
CHECKS = [k for _, g in GROUPS for k in g]
HUMAN = ["humanWatch", "humanListen", "humanPhone"]


class BadInput(Exception):
    pass


def clean(v):
    """JSON-safe copy: no NaN, no numpy types, no fractions."""
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set)):
        return [clean(x) for x in v]
    if isinstance(v, np.ndarray):
        return clean(v.tolist())
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, Fraction):
        return str(v)
    if isinstance(v, (float, np.floating)):
        return round(float(v), 4) if math.isfinite(float(v)) else None
    return v


def res(status, detail, **numbers):
    return {"status": status, "detail": detail, **clean(numbers)}


def worst(items):
    st = [s for s in items]
    return "FAIL" if "FAIL" in st else "UNKNOWN" if "UNKNOWN" in st else "PASS" if "PASS" in st else "N/A"


def few(items, k=14):
    items = list(items)
    return "; ".join(items[:k]) + (f"; and {len(items) - k} more" if len(items) > k else "")


# ------------------------------------------------------------------ page work
class Page:
    """Runs pagecap once for everything the checks need, and keeps the pictures in a temporary folder."""

    def __init__(self, c, tmp):
        pg = c["page"]
        self.c, self.tmp, self.info, self.problem = c, Path(tmp), None, None
        self.root = (c["base"] / pg.get("root", str(Path(pg["file"]).parent))).resolve()
        self.file = (c["base"] / pg["file"]).resolve()
        self.size = pg.get("size") or c["media"]["size"]
        if not self.file.is_file():
            raise BadInput(f"page not found: {pg['file']}")
        try:
            self.rel = self.file.relative_to(self.root).as_posix()
        except ValueError:
            raise BadInput("page.file is outside page.root") from None
        self.inject = (c["base"] / pg["inject"]).resolve() if pg.get("inject") else None
        if self.inject and not self.inject.is_file():
            raise BadInput(f"page.inject not found: {pg['inject']}")

    def job(self, times, poses):
        pg = self.c["page"]
        return {"root": str(self.root), "file": self.rel, "query": pg.get("query", ""), "size": self.size, "ready": pg.get("ready"), "inject": str(self.inject) if self.inject else None,
                "patch": pg.get("patch") or [], "outDir": str(self.tmp), "times": times, "poses": poses}

    def capture(self, times, poses):
        job = self.tmp / "job.json"
        job.write_text(json.dumps(self.job(times, poses)), encoding="utf-8")
        try:
            r = subprocess.run(["node", str(HERE / "pagecap.mjs"), str(job), str(self.tmp / "cap.json")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=float(self.c["page"].get("timeout", 3600)))
        except subprocess.TimeoutExpired:
            self.problem = "page capture timed out"
            return
        if r.returncode != 0:
            self.problem = f"page capture failed: {r.stderr.strip().splitlines()[0][:200] if r.stderr.strip() else r.returncode}"
            return
        self.info = json.loads((self.tmp / "cap.json").read_text(encoding="utf-8"))

    def picture(self, name, size):
        im = cv2.imread(str(self.tmp / name), cv2.IMREAD_COLOR)
        im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        return cv2.resize(im, tuple(size), interpolation=cv2.INTER_AREA) if im.shape[1::-1] != tuple(size) else im

    def serve(self):
        """Serve the page as it is, unpatched, so loopgate can open it by URL."""
        job = self.tmp / "serve.json"
        job.write_text(json.dumps(self.job([], {})), encoding="utf-8")
        p = subprocess.Popen(["node", str(HERE / "pagecap.mjs"), str(job), "--serve"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        box = []
        th = threading.Thread(target=lambda: box.append(p.stdout.readline().strip()), daemon=True)
        th.start()
        th.join(20)
        return p, box[0] if box else None

    def hashes(self):
        out = {"page": self.file.name, "pageSha256": M.sha256(self.file), "chrome": (self.info or {}).get("chrome")}
        if self.inject:
            out["hook"], out["hookSha256"] = self.inject.name, M.sha256(self.inject)
        if self.c["page"].get("patch"):
            out["patchSha256"] = hashlib.sha256(json.dumps(self.c["page"]["patch"], sort_keys=True).encode()).hexdigest()
        return out


# ------------------------------------------------------------------ subject tracks
class Track:
    """Masks of one subject: where they come from and at which frames they exist (mid-size booleans)."""

    def __init__(self, source, masks, full=None, note=None):
        self.source, self.masks, self.full, self.note = source, masks, full or {}, note

    def frames(self, a, b):
        return sorted(i for i in self.masks if a <= i < b and self.masks[i] is not None)

    def at(self, i):
        return self.masks.get(i)


def box_mask(boxes, i, film):
    ks = sorted(boxes, key=lambda b: b[0])
    if i <= ks[0][0]:
        b = ks[0][1]
    elif i >= ks[-1][0]:
        b = ks[-1][1]
    else:
        for (f0, b0), (f1, b1) in zip(ks[:-1], ks[1:]):
            if f0 <= i <= f1:
                k = (i - f0) / max(1, f1 - f0)
                b = [x + (y - x) * k for x, y in zip(b0, b1)]
                break
    z = film.zoom
    m = np.zeros((film.mid_h, film.mid_w), bool)
    m[max(0, int(b[1] * z)):int(math.ceil((b[1] + b[3]) * z)), max(0, int(b[0] * z)):int(math.ceil((b[0] + b[2]) * z))] = True
    return m


# ------------------------------------------------------------------ the gate
class Gate:
    def __init__(self, c, film_path, use_page=True):
        self.c, self.path, self.out, self.series = c, Path(film_path), {}, {}
        if not self.path.is_file():
            raise BadInput(f"film not found: {film_path}")
        self.fps = c["fps"]
        self.W = max(3, math.ceil(Fraction(str(c["freeze"]["seconds"])) * self.fps))
        self.use_page = use_page and c.get("page") is not None
        self.tmp = tempfile.TemporaryDirectory(prefix="filmgate-", ignore_cleanup_errors=True)
        self.page = None
        self.notes = []

    # -------------------------------------------------- run
    def run(self):
        c = self.c
        try:
            self.sha = M.sha256(self.path)
            self.pr = M.probe(self.path)
            v = self.pr["video"]
            self.size = (int(v["width"]), int(v["height"]))
            chroma = {k: (s["mask"]["chroma"], float(s["mask"].get("tolerance", 26))) for k, s in c["subjects"].items() if s.get("mask") and "chroma" in s["mask"]}
            hint = int(v.get("nb_read_frames") or c["n"])
            self.keep = self.binding_frames(hint)
            self.film = P.Film(M.frames(self.path, self.size), self.size, self.fps, hint, chroma, c["text"], set(self.keep))
            if self.film.n < 2:
                raise BadInput(f"{self.path.name} decodes to {self.film.n} frames")
            self.load_audio()
            self.file_checks()
            self.shots_and_cuts()
            self.page_work()
            self.tracks()
            self.camera = P.Camera(self.film, self.cuts, self.any_mask)
            self.page_checks()
            self.freezes()
            self.subjects()
            self.events()
            self.sound_checks()
            self.words()
            self.people()
            return self.report()
        except M.BadFilm as e:
            raise BadInput(str(e)) from None
        finally:
            self.tmp.cleanup()

    def put(self, name, status, detail, **n):
        self.out[name] = res(status, detail, **n)

    def binding_frames(self, n):
        """Frames used to prove that the page made this film: spread out, away from cuts and ends."""
        pts = []
        starts = {s["start"] for s in self.c["shots"]} | {s["end"] for s in self.c["shots"]}
        for k in range(10):
            f = int((k + 0.5) / 10 * n)
            while any(abs(f - s) < 3 for s in starts) and f < n - 4:
                f += 1
            pts.append(min(max(3, f), max(3, n - 4)))
        return sorted({j for f in pts for j in range(f - 2, f + 3) if 0 <= j < n})

    # -------------------------------------------------- file
    def load_audio(self):
        self.audio, self.rate, self.astream = None, None, None
        if self.pr["audio"]:
            self.astream = self.pr["audio"][0]
            self.audio, self.rate = M.audio(self.path, self.astream)

    def file_checks(self):
        c, v, fm, film = self.c, self.pr["video"], self.pr["format"], self.film
        m = c["media"]
        # evidence
        if c.get("sha256"):
            same = c["sha256"].lower() == self.sha
            self.put("evidence", "PASS" if same else "FAIL", f"film SHA-256 {self.sha[:16]}..., " + ("as the contract says" if same else f"the contract is for {c['sha256'][:16]}..."), sha256=self.sha, contract=c["sha256"])
        else:
            self.put("evidence", "PASS", f"report bound to film SHA-256 {self.sha[:16]}... (the contract names no hash)", sha256=self.sha)
        # container
        p = []
        r, a = M.frac(v.get("r_frame_rate")), M.frac(v.get("avg_frame_rate"))
        if r != self.fps:
            p.append(f"frame rate {r}, contract {self.fps}")
        if a is not None and abs(a - self.fps) / self.fps > Fraction(1, 2000):
            p.append(f"average frame rate {a}, contract {self.fps}")
        header = int(v["nb_frames"]) if str(v.get("nb_frames", "")).isdigit() else None
        if film.n != c["n"]:
            p.append(f"{film.n} frames decode, contract {c['n']}")
        if header is not None and header != film.n:
            p.append(f"header says {header} frames, {film.n} decode")
        if list(self.size) != m["size"]:
            p.append(f"{self.size[0]}x{self.size[1]}, contract {m['size'][0]}x{m['size'][1]}")
        sar = v.get("sample_aspect_ratio")
        if sar not in (None, "1:1", "0:1", "N/A"):
            p.append(f"pixels are not square ({sar})")
        dur = Fraction(str(v.get("duration") or fm.get("duration") or 0))
        want = C.rational(m["duration"], "media.duration") if m.get("duration") is not None else Fraction(c["n"]) / self.fps
        if m.get("duration") is not None and want != Fraction(c["n"]) / self.fps:
            p.append(f"the contract's duration {want} s is not {c['n']} frames at {self.fps} fps ({float(Fraction(c['n']) / self.fps):.4f} s)")
        if abs(dur - want) > Fraction(1, 2) / self.fps:
            p.append(f"duration {float(dur):.4f} s, contract {float(want):.4f} s")
        for key, have in (("codec", v.get("codec_name")), ("profile", v.get("profile")), ("pixFmt", v.get("pix_fmt"))):
            if m.get(key) and m[key] != have:
                p.append(f"{key} {have}, contract {m[key]}")
        if m.get("container") and m["container"] not in str(fm.get("format_name", "")).split(","):
            p.append(f"container {fm.get('format_name')}, contract {m['container']}")
        self.put("container", "FAIL" if p else "PASS", "; ".join(p) if p else f"{film.n} frames at {r} fps, {self.size[0]}x{self.size[1]}, {float(dur):.3f} s, {v.get('codec_name')} {v.get('profile')} {v.get('pix_fmt')}",
                 fps=str(r), frames=film.n, headerFrames=header, duration=float(dur), size=list(self.size), codec=v.get("codec_name"), profile=v.get("profile"), pixFmt=v.get("pix_fmt"), bitRate=int(fm.get("bit_rate") or 0))
        # decode
        err = M.decode_errors(self.path)
        self.put("decode", "FAIL" if err else "PASS", few(err, 2)[:200] if err else f"every stream decodes to the end, {film.n} frames, no error", errors=len(err))
        # faststart
        bx = M.boxes(self.path)
        if not bx:
            self.put("faststart", "N/A", "not an MP4 or MOV file")
        else:
            order = [k for k, _, _ in bx]
            ok = "moov" in order and "mdat" in order and order.index("moov") < order.index("mdat")
            wanted = m.get("faststart", True)
            self.put("faststart", "PASS" if ok or not wanted else "FAIL", f"box order {' '.join(order)}" + ("" if ok else ": a player must fetch the end of the file first"), order=order)
        # cadence, by loopgate
        self.cadence()

    def holds(self, who=None):
        out = []
        for s in self.c["shots"]:
            for h in s["holds"]:
                if h["who"] == "frame" or h["who"] == who:
                    out.append([h["from"], h["to"]])
        return out

    def loopgate(self, source, spec):
        sp, rp = Path(self.tmp.name) / "lg-spec.json", Path(self.tmp.name) / "lg-report.json"
        sp.write_text(json.dumps(spec), encoding="utf-8")
        if rp.exists():
            rp.unlink()
        r = subprocess.run([sys.executable, str(LOOPGATE), str(source), "--spec", str(sp), "--json", str(rp)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
        if not rp.exists():
            return None, (r.stderr.strip().splitlines() or ["no report"])[-1][:200]
        return json.loads(rp.read_text(encoding="utf-8")), None

    def cadence(self):
        c = self.c
        spec = {"loop": c["loop"], "fps": float(self.fps), "holds": self.holds(), "cadence": c["media"].get("cadence"), "timeout": 3000}
        rep, err = self.loopgate(self.path, {k: v for k, v in spec.items() if v})
        if rep is None:
            self.put("cadence", "UNKNOWN", f"loopgate did not run: {err}")
            self.put("loopSeam", "UNKNOWN" if c["loop"] != "none" else "N/A", f"loopgate did not run: {err}")
            return
        ck = rep["checks"]
        self.lg = {k: ck[k] for k in ("timestamps", "repeats", "dropped", "seam", "seamVelocity", "terminalDuplicate")}
        three = ("timestamps", "repeats", "dropped")
        st = {k: ck[k]["status"] for k in three}
        undeclared = ck["repeats"].get("undeclaredHolds") or []
        # an undeclared hold is judged by the freeze checks below; shorter ones are pauses, not repeats
        if st["repeats"] == "UNKNOWN" and undeclared:
            long = [u for u in undeclared if u[1] - u[0] >= self.W]
            st["repeats"] = "PASS"
            self.notes.append(f"loopgate sees {len(undeclared)} pause(s), {len(long)} of them at least {self.W} frames, judged by freezeFrame")
        # under a strobe the light steps are so large that ordinary motion looks like a repeat beside them: look at the two frames themselves
        rep_runs = ck["repeats"].get("repeated") or []
        if st["repeats"] == "FAIL" and rep_runs and all(max(P.block_change(self.film.low[i], self.film.low[i + 1]) for i in range(a, min(b, self.film.n - 1))) > 1.2 for a, b in rep_runs):
            st["repeats"] = "PASS"
            self.notes.append(f"loopgate reads repeated frames at {', '.join(f'{a} to {b}' for a, b in rep_runs[:4])}, but something moves between them")
        # words that pop on or off are a jump in the picture that loopgate reads as a missing frame
        edges = {f for t in c["text"] for f in (t["from"], t["to"])} | {e["frame"] for e in c["events"] if (e.get("picture") or {}).get("kind") in ("light", "cut")}
        sus = ck["dropped"].get("suspects") or []
        if st["dropped"] == "FAIL" and sus and all(any(abs(x["frame"] - f) <= 1 for f in edges) for x in sus):
            st["dropped"] = "PASS"
            self.notes.append(f"loopgate reads a missing frame at {', '.join(str(x['frame']) for x in sus)}, where the contract has words or light switch on or off")
        flag = [f"{k}: {ck[k]['detail']}" for k in three if st[k] not in ("PASS", "N/A")]
        self.put("cadence", worst(st.values()), few(flag, 2)[:260] if flag else "frames evenly spaced, none repeated or dropped (loopgate timestamps, repeats, dropped)", loopgate=st)
        seams = ("seam", "seamVelocity", "terminalDuplicate")
        if c["loop"] == "none":
            self.put("loopSeam", "N/A", "not declared as a loop")
        else:
            sst = {k: ck[k]["status"] for k in seams}
            bad = [f"{k}: {ck[k]['detail']}" for k in seams if sst[k] not in ("PASS", "N/A")]
            self.put("loopSeam", worst(sst.values()), few(bad, 2)[:300] if bad else "the last frame leads into the first (loopgate seam, seamVelocity, terminalDuplicate)", loopgate=sst)

    # -------------------------------------------------- shots
    def shots_and_cuts(self):
        c, film = self.c, self.film
        p = C.coverage(c, film.n)
        self.put("coverage", "FAIL" if p else "PASS", few(p) if p else f"{len(c['shots'])} shots cover frames 0 to {film.n - 1} without gap or overlap", shots=len(c["shots"]))
        hard = {s["start"]: s["id"] for s in c["shots"] if s["enter"] == "cut" and s["start"] > 0}
        soft = {s["start"]: s for s in c["shots"] if s["enter"] == "dissolve"}
        self.cuts, zone, ct = P.find_cuts(film, list(hard) + list(soft))
        self.zone = zone
        found, problems, unknown, used = set(self.cuts), [], [], set()
        for f, sid in sorted(hard.items()):
            if f in found:
                used.add(f)
                continue
            near = [g for g in self.cuts if 0 < abs(g - f) <= 2 and g not in hard]
            if near:
                used.add(near[0])
                problems.append(f"{sid} is declared to cut in at frame {f}, the picture cuts at {near[0]} ({near[0] - f:+d})")
            elif any(abs(z - f) <= 1 for z in zone):
                unknown.append(f"{sid}: frame {f} is inside motion too fast to read")
            else:
                s = ct.same(f - 1, f) if 0 < f < film.n else 0
                problems.append(f"{sid} is declared to cut in at frame {f}, but the picture carries on ({s * 100:.0f}% of it unchanged)")
        for f, s in soft.items():
            e = min(film.n - 1, f + s["dissolve"])
            inside = [g for g in self.cuts if f <= g < e]
            used.update(inside)
            if inside:
                problems.append(f"{s['id']} is declared as a dissolve, the picture cuts at {inside[0]}")
            elif ct.same(max(0, f - 1), e) > 0.5:
                problems.append(f"{s['id']} is declared as a dissolve over frames {f} to {e}, but the picture is still the same after it")
        extra = [g for g in self.cuts if g not in used]
        owner = lambda g: next((s["id"] for s in c["shots"] if s["start"] <= g < s["end"]), "?")  # noqa: E731
        problems += [f"undeclared cut at frame {g}, inside {owner(g)}" for g in extra]
        st = "FAIL" if problems else "UNKNOWN" if unknown else "PASS"
        self.put("cuts", st, few(problems) or few(unknown) or (f"{len(hard)} declared cuts found at their exact frames, no others" if hard else "no cut declared, none found"), declared=sorted(hard), found=self.cuts, fastMotion=zone, extra=extra)

    # -------------------------------------------------- page
    def mask_frames(self, sid):
        """Frames at which a hook mask is needed, per subject."""
        ev = (self.c.get("page") or {}).get("maskEvery") or max(1, self.W // 4)
        out = set()
        for s in self.c["shots"]:
            if s.get("subject") == sid:
                b = min(s["end"], self.film.n)
                out.update(range(s["start"], b, ev))
                if b - 1 >= s["start"]:
                    out.add(b - 1)
        return sorted(f for f in out if 0 <= f < self.film.n)

    def page_work(self):
        c = self.c
        if not self.use_page:
            return
        self.page = Page(c, self.tmp.name)
        times = {}

        def at(f):
            return times.setdefault(f, {"frame": f, "t": float(Fraction(f) / self.fps), "shot": False, "masks": [], "bounds": [], "exprs": []})
        self.centers = [f for f in self.keep if all(k in self.keep for k in range(f - 2, f + 3))]
        for f in self.centers:
            at(f)["shot"] = True
        poses = {}
        for sid, s in c["subjects"].items():
            mk = s.get("mask") or {}
            if "hook" in mk:
                for f in self.mask_frames(sid):
                    at(f)["masks"].append(mk["hook"])
                poses[mk["hook"]] = [float(Fraction(f) / self.fps) for f in range(0, self.film.n)]
            if "bounds" in mk:
                for f in self.mask_frames(sid):
                    at(f)["bounds"].append(mk["bounds"])
        for e in C.event_frames(c):
            pic = e.get("picture")
            if pic and pic["kind"] == "state":
                for f in range(e["frame"] - 3, e["frame"] + 4):
                    if 0 <= f < self.film.n:
                        at(f)["exprs"].append(pic["expr"])
        self.page.capture([times[f] for f in sorted(times)], poses)

    def mask_png(self, name):
        p = Path(self.tmp.name) / name
        g = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if g is None:
            return None
        mixed = float(np.mean((g > 40) & (g < 215)))
        if mixed > 0.04:  # not a mask: a picture
            return None
        return cv2.resize(g, (self.film.mid_w, self.film.mid_h), interpolation=cv2.INTER_AREA) > 127

    def tracks(self):
        c, film = self.c, self.film
        self.track, self.bounds = {}, {}
        for sid, s in c["subjects"].items():
            mk = s.get("mask") or {}
            if "chroma" in mk:
                self.track[sid] = Track("chroma", film.masks[sid], film.full_boxes[sid])
            elif "idPass" in mk:
                f = (c["base"] / mk["idPass"]).resolve()
                if not f.is_file():
                    raise BadInput(f"subject {sid}: ID pass not found: {mk['idPass']}")
                v = M.probe(f)["video"]
                size = (int(v["width"]), int(v["height"]))
                k = P.Film(M.frames(f, size), size, self.fps, None, {sid: (mk.get("color") or [255, 255, 255], float(mk.get("tolerance", 40)))} if mk.get("color") else {sid: ([255, 0, 0], 40)})
                note = None if k.n == film.n else f"the ID pass has {k.n} frames, the film {film.n}"
                ms = {i: (cv2.resize(m.astype(np.uint8) * 255, (film.mid_w, film.mid_h), interpolation=cv2.INTER_AREA) > 127) for i, m in k.masks[sid].items() if i < film.n}
                self.track[sid] = Track("ID pass", ms if not note else {}, None, note)
            elif "hook" in mk:
                if self.page is None or self.page.info is None:
                    self.track[sid] = Track("page mask", {}, None, "no page" if self.page is None else self.page.problem)
                    continue
                if not self.page.info["hooks"]["mask"]:
                    self.track[sid] = Track("page mask", {}, None, "the page has no window.__mask")
                    continue
                ms, bad = {}, 0
                for f in self.mask_frames(sid):
                    name = ((self.page.info["times"].get(str(f)) or {}).get("masks") or {}).get(mk["hook"])
                    m = self.mask_png(name) if name else None
                    bad += m is None
                    ms[f] = m
                agree = [a for f in list(ms)[:: max(1, len(ms) // 12)] if ms[f] is not None and (a := P.outline_agreement(film.mid[f], ms[f])) is not None]
                med = float(np.median(agree)) if agree else None
                note = None
                if bad and bad > 0.1 * max(1, len(ms)):
                    note = f"{bad} of {len(ms)} masks are missing or are not black and white"
                elif med is not None and med < 1.3:
                    note = f"the mask outline does not follow edges in the film (ratio {med:.2f})"
                self.track[sid] = Track("page mask", ms, None, note)
                self.track[sid].agree = med
            elif "boxes" in mk:
                every = max(1, self.W // 4)
                ms = {}
                for s2 in c["shots"]:
                    if s2.get("subject") == sid:
                        for i in range(s2["start"], min(s2["end"], film.n), every):
                            ms[i] = box_mask(mk["boxes"], i, film)
                self.track[sid] = Track("declared box", ms)
            elif "bounds" in mk:
                t = {}
                for f in self.mask_frames(sid):
                    b = (((self.page.info if self.page else None) or {}).get("times", {}).get(str(f)) or {}).get("bounds", {}).get(mk["bounds"])
                    if b:
                        k = self.size[0] / self.page.size[0]
                        t[f] = [v * k for v in b]
                self.bounds[sid] = t
                self.track[sid] = Track("projected bounds", {f: box_mask([[f, b]], f, film) for f, b in t.items()}, None, None if t else "the page has no window.__bounds")
            else:
                self.track[sid] = Track("none", {}, None, "no mask is declared")

    def any_mask(self, i):
        ms = []
        for t in self.track.values():
            if t.source == "projected bounds" or not t.masks:
                continue
            m = t.at(i)
            if m is None:
                k = min(t.masks, key=lambda j: abs(j - i), default=None)
                m = t.masks[k] if k is not None and abs(k - i) <= self.W else None
            if m is not None:
                ms.append(m)
        return np.any(ms, 0) if ms else None

    def page_checks(self):
        film = self.film
        self.page_ok = False
        if self.c.get("page") is None or not self.use_page:
            why = "the contract names no page" if self.c.get("page") is None else "page checks were switched off"
            st = "N/A" if self.c.get("page") is None else "UNKNOWN"
            self.put("pageMatch", st, why)
            self.put("seek", st, why)
            self.color(None)
            return
        if self.page.info is None:
            self.put("pageMatch", "UNKNOWN", self.page.problem)
            self.put("seek", "UNKNOWN", self.page.problem)
            self.color(None)
            return
        rows, lags = [], []
        for f in self.centers:
            name = self.page.info["times"][str(f)].get("shot")
            pic = self.page.picture(name, self.size)
            pl = cv2.resize(cv2.cvtColor(pic, cv2.COLOR_RGB2GRAY), (P.LOW_W, film.low_h), interpolation=cv2.INTER_AREA).astype(np.float32)
            d = {k: float(np.mean(np.abs(pl - film.low[f + k].astype(np.float32)))) for k in range(-2, 3) if 0 <= f + k < film.n}
            rows.append(d[0])
            best = min(d, key=d.get)
            others = [x for k, x in d.items() if k != 0]
            if max(others) > d[0] + 0.5 or min(others) < d[0] - 0.5:
                lags.append(best)
        med, top = float(np.median(rows)), float(np.max(rows))
        off = sum(1 for x in lags if x != 0)
        problems = []
        if med > 5 or top > 14:
            problems.append(f"page frames differ from the film by {med:.1f} levels (worst {top:.1f}), so this page did not make it")
        if lags and off > 0.5 * len(lags):
            problems.append(f"page time {int(np.median(lags)):+d} frame(s) from the film at {off} of {len(lags)} moving samples")
        self.page_ok = not problems
        self.put("pageMatch", "FAIL" if problems else "PASS", few(problems) if problems else f"{len(rows)} frames drawn by the page match the film within {med:.2f} gray levels (worst {top:.2f}), best at no time shift in {len(lags) - off} of {len(lags)} moving samples", median=med, worst=top, samples=len(rows), shifted=off, errors=self.page.info["errors"][:3])
        self.color(self.page)
        # seek determinism, by loopgate, on the page as it is
        dur = float(Fraction(self.c["n"]) / self.fps)
        k = int(self.c["page"].get("seekSamples", 16))
        proc, url = self.page.serve()
        try:
            rep, err = self.loopgate(url, {"fps": k / dur, "frames": k, "probe": min(k, 12), "size": list(self.page.size), "timeout": 3000}) if url else (None, "server did not start")
        finally:
            proc.stdin.close()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.terminate()
        if rep is None:
            self.put("seek", "UNKNOWN", f"loopgate could not open the page: {err}")
        else:
            s = rep["checks"]["seek"]
            self.put("seek", s["status"], f"loopgate, {k} times spread over the film: {s['detail']}", probes=s.get("probes"))
        if not self.page_ok:  # a page that did not make this film proves nothing about it
            for t in self.track.values():
                if t.source in ("page mask", "projected bounds"):
                    t.note = "the page does not match the film, so its masks are no evidence"

    def color(self, page):
        v, want = self.pr["video"], self.c["media"].get("color")
        tags = {"matrix": v.get("color_space"), "primaries": v.get("color_primaries"), "transfer": v.get("color_transfer"), "range": v.get("color_range")}
        tags = {k: (None if x in (None, "unknown", "reserved") else x) for k, x in tags.items()}
        missing = [k for k, x in tags.items() if x is None]
        used, gap = None, {}
        if page is not None and self.page_ok and v.get("pix_fmt") == "yuv420p":
            yuv = M.frames_yuv(self.path, self.size, self.centers)
            err = {"bt601": [], "bt709": []}
            for f in self.centers:  # only colorful pixels tell the matrices apart
                pic = cv2.blur(page.picture(page.info["times"][str(f)]["shot"], self.size).astype(np.float32), (4, 4))
                vivid = pic.max(2) - pic.min(2) > 40
                if f not in yuv or vivid.mean() < 0.005:
                    continue
                for mx in err:
                    err[mx].append(float(np.abs(cv2.blur(M.yuv_to_rgb(yuv[f], mx, tags["range"] == "pc"), (4, 4)) - pic)[vivid].mean()))
            if len(err["bt601"]) >= 3:
                gap = {k: float(np.mean(x)) for k, x in err.items()}
                wins = float(np.mean(np.array(err["bt601"]) < np.array(err["bt709"])))
                if abs(gap["bt601"] - gap["bt709"]) > 0.05 * max(gap.values()) and (wins >= 0.8 or wins <= 0.2):
                    used = "bt601" if wins >= 0.8 else "bt709"
        assumed = {"bt709": "bt709", "smpte170m": "bt601", "bt470bg": "bt601"}.get(tags["matrix"]) or ("bt709" if self.size[1] >= 720 else "bt601")
        p = []
        if want:
            for k, x in want.items():
                if tags.get(k) != x:
                    p.append(f"{k} {tags.get(k) or 'not tagged'}, contract {x}")
        if used and used != assumed:
            shift = gap[assumed] - gap[used]
            p.append(f"the picture was made with the {used.upper()} matrix and is {'tagged ' + tags['matrix'] if tags['matrix'] else 'not tagged'}; a player that assumes {assumed.upper()} shows vivid colors {gap[assumed]:.1f} levels off on average instead of {gap[used]:.1f}")
            self.series["colorShift"] = shift
        nums = dict(tags=tags, missing=missing, matrixUsed=used, errorByMatrix=gap or None)
        if p:
            self.put("colorTags", "FAIL", few(p), **nums)
        elif missing:
            self.put("colorTags", "UNKNOWN", f"{', '.join(missing)} not tagged, so players choose" + (f"; measured matrix {used}" if used else ""), **nums)
        else:
            self.put("colorTags", "PASS", f"{tags['matrix']}, {tags['primaries']}, {tags['transfer']}, {tags['range']}" + (f"; page pixels agree with {used}" if used else ""), **nums)

    # -------------------------------------------------- stillness
    def left_over(self, spans, holds, slack=0):
        """Parts of spans not covered by holds, as long as the freeze length itself."""
        out = []
        for a, b in spans:
            flags = np.ones(b - a, bool)
            for x, y in holds:
                lo, hi = max(a, x - slack), min(b, y + slack)
                if hi > lo:
                    flags[lo - a:hi - a] = False
            out += [[a + s, a + e] for s, e in P.spans(flags) if e - s >= self.W]
        return out

    def freezes(self):
        c, film, fr = self.c, self.film, self.c["freeze"]
        ff = [[a, b if b is not None else film.n] for a, b in M.freezedetect(self.path, fr["noiseDb"], fr["seconds"], self.fps)]
        own = P.still_spans(film, float(fr["seconds"]))
        holds = self.holds()
        by_shot = lambda sp: [[max(a, s["start"]), min(b, s["end"]), s["id"]] for a, b in sp for s in c["shots"] if min(b, s["end"]) - max(a, s["start"]) > 0]  # noqa: E731
        # freezedetect averages the whole picture, so a small subject on a plain set is frozen to it: it needs the block measure to agree
        seen = []
        for a, b in ff:
            k = max(1, self.W // 2)
            moving = [P.block_change(film.low[i], film.low[i + k]) > 1.6 for i in range(a, max(a + 1, b - k)) if i + k < film.n]
            if moving and float(np.mean(moving)) > 0.4:
                self.notes.append(f"freezedetect calls frames {a} to {b} frozen, but a small part of the picture moves")
            else:
                seen.append([a, b])
        bad = [x for x in by_shot(self.left_over(seen + own, holds)) if x[1] - x[0] >= self.W]
        merged = {}
        for a, b, sid in bad:
            k = merged.setdefault(sid, [a, b])
            k[0], k[1] = min(k[0], a), max(k[1], b)
        msgs = [f"{sid} stands still from frame {a} to {b} ({(b - a) / film.fps:.2f} s)" for sid, (a, b) in merged.items()]
        if fr.get("meanGray"):
            slow = [s for s in P.spans(film.d < float(fr["meanGray"])) if s[1] - s[0] >= self.W]
            msgs += [f"mean change under {fr['meanGray']} from frame {a} to {b}" for a, b in self.left_over(slow, holds)]
        self.series["ffFreeze"], self.series["still"] = ff, own
        self.put("freezeFrame", "FAIL" if msgs else "PASS", few(msgs) if msgs else f"no undeclared still span of {fr['seconds']} s (freezedetect at {fr['noiseDb']} dB: {len(ff)} span(s); block motion: {len(own)}; declared holds: {len(holds)})", freezedetect=ff, still=own)
        # subjects
        results, msgs, unk, spans_out = [], [], [], {}
        for s in c["shots"]:
            sid = s.get("subject")
            if sid is None:
                continue
            r = self.freeze_subject(s, sid)
            results.append(r["status"])
            spans_out[s["id"]] = r
            if r["status"] == "FAIL":
                msgs.append(f"{s['id']}: {r['detail']}")
            elif r["status"] == "UNKNOWN":
                unk.append(f"{s['id']}: {r['detail']}")
        self.series["subjectMotion"] = {k: {"windows": v.get("windows", []), "frozen": v.get("frozen", [])} for k, v in spans_out.items()}
        if not results:
            self.put("freezeSubject", "UNKNOWN" if any(not s.get("noSubject") for s in c["shots"]) else "N/A", "no shot names a subject, so camera motion could hide a frozen actor")
        else:
            st = worst(results)
            ok = [k for k, v in spans_out.items() if v["status"] == "PASS"]
            self.put("freezeSubject", st, few(msgs) or few(unk) or f"subjects keep moving apart from the camera in {len(ok)} shots", shots={k: {"status": v["status"], "frozen": v.get("frozen"), "detail": v["detail"]} for k, v in spans_out.items()})
        # holds
        msgs, total = [], 0
        for s in c["shots"]:
            for h in s["holds"]:
                if not s["start"] <= h["from"] < h["to"] <= s["end"]:
                    msgs.append(f"{s['id']}: hold {h['from']} to {h['to']} is outside the shot")
                if not C.is_reason(h.get("why")):
                    msgs.append(f"{s['id']}: hold {h['from']} to {h['to']} gives no reason")
        flags = np.zeros(film.n, bool)
        for a, b in [x for s in c["shots"] for x in [[h["from"], h["to"]] for h in s["holds"]]]:
            flags[max(0, a):max(0, b)] = True
        total = float(flags.mean())
        if total > c["rules"]["maxHoldShare"]:
            msgs.append(f"declared holds cover {total * 100:.0f}% of the film, the limit is {c['rules']['maxHoldShare'] * 100:.0f}%")
        self.put("holdBudget", "FAIL" if msgs else "PASS", few(msgs) if msgs else f"declared holds cover {total * 100:.0f}% of the film", share=total)

    def freeze_subject(self, s, sid):
        film, t = self.film, self.track[sid]
        kind = self.c["subjects"][sid]["kind"]
        a, b = s["start"], min(s["end"], film.n)
        holds = self.holds(sid)
        base = {"status": "UNKNOWN", "frozen": [], "windows": []}
        pose = self.pose_series(sid)
        if not t.masks or t.note:
            if pose is None:  # no region at all: the most that can be said is whether anything but the camera moved
                flags, seen = np.zeros(film.n, bool), 0
                for i in range(a, b - self.W, max(1, self.W // 4)):
                    j = i + self.W
                    if any(i < x <= j for x in self.cuts):
                        continue
                    one = P.only_camera(film, self.camera, i, j)
                    seen += one is not None
                    if one and P.only_camera(film, self.camera, i, i + self.W // 2):
                        flags[i:j + 1] = True
                bad = self.left_over(P.spans(flags), holds, 2)
                if bad:
                    return {**base, "status": "FAIL", "frozen": P.spans(flags), "detail": ", ".join([f"nothing but the camera moves from frame {x} to {y} ({(y - x) / film.fps:.2f} s), so {sid} does not" for x, y in bad])}
                return {**base, "detail": (t.note or "no region to watch") + (": something moves apart from the camera, but nothing says it is the subject" if seen else "")}
        G = t.frames(a, b) if not t.note else []
        stride = max(1, self.W // 4)
        if t.source in ("chroma", "ID pass"):
            G = [i for i in G if (i - a) % stride == 0]
        W = self.W
        if b - a <= W:
            return {**base, "status": "PASS" if b - a < W else "UNKNOWN", "detail": f"the shot is {b - a} frames long, shorter than a freeze"}
        gap = float(np.median(np.diff(G))) if len(G) > 1 else 0.0  # spacing of the masks
        bm = P.BodyMotion(film, self.camera, kind)
        wins, frozen, unknown, samples = [], np.zeros(film.n, bool), [], []
        for i in G:
            later = [j for j in G if j - i >= W]
            half_ = [j for j in G if abs(j - i - W / 2) <= max(1, stride / 2, gap / 2 + 0.5)]
            if not later or later[0] - i > W + max(stride, gap) or not half_:
                continue
            j, m = later[0], half_[0]
            if any(i < x <= j for x in self.cuts):
                continue
            boxy = t.source in ("declared box", "projected bounds")
            r1 = bm.judge(i, j, t.at(i), t.at(j), boxy)
            mv = r1["moving"]
            if mv is False:
                r2 = bm.judge(i, m, t.at(i), t.at(m), boxy)
                if r2["moving"] is not False:
                    mv = r2["moving"]
            if mv is True:
                samples.append(r1)
            if pose is not None and self.page_ok:
                span = pose[i:j + 1]
                pd = float((span.max(0) - span.min(0)).max()) if len(span) else 0
                if pd < 0.004 and mv is not False:
                    mv = False
                    r1["why"] = f"pixels change but the pose does not (range {pd:.4f})"
                elif mv is None and pd >= 0.004:
                    mv = True
            wins.append([i, j, mv, round(r1.get("share", 0), 4), round(r1.get("relative", 0) or 0, 2), round(r1.get("camera", 0) or 0, 2)])
            if mv is False:
                frozen[i:j + 1] = True
            elif mv is None:
                unknown.append((i, j, r1.get("why", "")))
        sp = [x for x in P.spans(frozen)]
        bad = self.left_over(sp, holds, stride)
        out = {"windows": wins, "frozen": sp}
        if bad:
            return {**out, "status": "FAIL", "detail": ", ".join([f"{sid} does not move from frame {x} to {y} ({(y - x) / film.fps:.2f} s)" + (" while the camera does" if any(w[5] > 4 for w in wins if x <= w[0] and w[1] < y) else "") for x, y in bad])}
        if not wins:
            return {**out, "status": "UNKNOWN", "detail": t.note or (f"masks every {gap:.0f} frames are too far apart for windows of {W}" if gap > W else f"{sid} is not visible long enough to judge")}
        left = [u for u in unknown if not any(h[0] - stride <= u[0] and u[1] <= h[1] + stride + 1 for h in holds)]
        if len(left) > 0.25 * len(wins):
            return {**out, "status": "UNKNOWN", "detail": f"{len(left)} of {len(wins)} windows cannot be judged: {left[0][2]}"}
        if kind == "rigid" and pose is None and samples:
            moving_cam = [x for x in samples if (x.get("camera") or 0) > 4]
            if len(moving_cam) >= 3 and len(moving_cam) > 0.6 * len(samples) and P.parallax_like(moving_cam):
                return {**out, "status": "UNKNOWN", "detail": f"{sid} moves against the background exactly as a still object at another distance would"}
        return {**out, "status": "PASS", "detail": f"{sid} moves in {sum(1 for w in wins if w[2] is True)} of {len(wins)} windows of {W} frames" + (f", {len(sp)} still span(s) inside declared holds or shorter than a freeze" if sp else "")}

    def pose_series(self, sid):
        mk = self.c["subjects"][sid].get("mask") or {}
        if self.page is None or self.page.info is None or "hook" not in mk:
            return None
        v = self.page.info["poses"].get(mk["hook"])
        if not v or any(x is None for x in v):
            return None
        return np.array(v, float)

    # -------------------------------------------------- subjects
    def samples(self, s, sid):
        """Measured subject sizes in film pixels at the sampled frames of a shot."""
        t, film = self.track[sid], self.film
        a, b = s["start"], min(s["end"], film.n)
        fr = t.frames(a, b)
        step = max(1, round(0.25 * film.fps))
        if t.source in ("chroma", "ID pass"):
            pick = sorted(set(range(a, b, step)) | {b - 1})
        else:
            pick = [i for i in fr]
        out = []
        for i in pick:
            if t.full and i in t.full:
                m = t.full[i]
                k = 1.0
            else:
                mask = t.at(i)
                if mask is None:
                    continue
                m = P.measure(mask)
                k = 1 / film.zoom
            if m is None:
                out.append({"frame": i, "width": 0.0, "height": 0.0, "area": 0.0, "piece": 0.0, "box": None, "edge": {}})
            else:
                out.append({"frame": i, "width": m["width"] * k, "height": m["height"] * k, "area": m["area"] * k * k, "piece": m["piece"] * k, "box": [v * k for v in m["box"]], "edge": {e: n * k for e, n in m["edge"].items()}})
        return out

    def subjects(self):
        c, film = self.c, self.film
        rules = c["rules"]
        rows, st, fails, unk, frame_fail, frame_unk, frame_n = {}, [], [], [], [], [], 0
        for s in c["shots"]:
            sid = s.get("subject")
            if sid is None:
                continue
            t = self.track[sid]
            need = float(s.get("minWidth") or rules["minSubjectWidth"])
            row = {"subject": sid, "source": t.source, "need": need, "wide": bool(s.get("wide"))}
            rows[s["id"]] = row
            if not s.get("wide") and need < rules["minSubjectWidth"]:
                fails.append(f"{s['id']}: the minimum is lowered to {need:g} px, under the film's {rules['minSubjectWidth']:g} px, with no wide reason")
            if need > self.size[0]:
                fails.append(f"{s['id']}: the minimum {need:g} px is wider than the picture")
            if t.source in ("declared box", "none") or t.note or not t.masks:
                why = t.note or ("a declared box is not a measurement" if t.source == "declared box" else "nothing to measure")
                if not s.get("wide"):
                    unk.append(f"{s['id']}: {why}")
                frame_unk.append(f"{s['id']}: {why}")
                row["status"] = "UNKNOWN"
                continue
            sm = self.samples(s, sid)
            if not sm:
                unk.append(f"{s['id']}: no sample")
                frame_unk.append(f"{s['id']}: no sample")
                continue
            w = np.array([x["width"] for x in sm])
            row.update(samples=len(sm), minWidth=float(w.min()), p10=float(np.percentile(w, 10)), median=float(np.median(w)), maxWidth=float(w.max()), medianHeight=float(np.median([x["height"] for x in sm])), areaShare=float(np.median([x["area"] for x in sm]) / (self.size[0] * self.size[1])), shareBelow=float(np.mean(w < need)), widestPiece=float(np.median([x["piece"] for x in sm])))
            self.series.setdefault("subjectWidth", {})[s["id"]] = [[x["frame"], round(x["width"], 1)] for x in sm]
            self.series.setdefault("subjectBox", {})[s["id"]] = {x["frame"]: x["box"] for x in sm}
            small = row["shareBelow"] > 0.10
            if t.source == "projected bounds":
                if small and not s.get("wide"):
                    fails.append(f"{s['id']}: even the projected bounds, an over-estimate, are {row['median']:.0f} px wide, {need:g} needed")
                    row["status"] = "FAIL"
                elif not s.get("wide"):
                    unk.append(f"{s['id']}: projected bounds are {row['median']:.0f} px wide, an over-estimate that cannot pass alone")
                    row["status"] = "UNKNOWN"
                frame_unk.append(f"{s['id']}: projected bounds only")
                continue
            row["status"] = "FAIL" if small and not s.get("wide") else "PASS"
            if small and not s.get("wide"):
                fails.append(f"{s['id']}: {sid} is {row['median']:.0f} px wide (median, {row['shareBelow'] * 100:.0f}% of samples under {need:g} px)")
            if not small and not s.get("wide") and row["widestPiece"] < need:
                row["status"] = "UNKNOWN"
                unk.append(f"{s['id']}: {sid} is seen in pieces: {row['median']:.0f} px of it is visible, the widest piece is {row['widestPiece']:.0f} px of {need:g} needed")
            if s.get("wide") and not small:
                self.notes.append(f"{s['id']} is declared wide but {sid} is {row['median']:.0f} px, over the minimum: the exception is not needed")
            # framing
            frame_n += 1
            allow = set(s["allow"].get("clip") or [])
            lim = max(3.0, 0.004 * self.size[1])
            for e in ("left", "right", "top", "bottom"):
                hit = [x["frame"] for x in sm if x["edge"].get(e, 0) >= lim]
                if hit and e not in allow:
                    frame_fail.append(f"{s['id']}: {sid} is cut by the {e} edge at {len(hit)} of {len(sm)} samples, first at frame {hit[0]}")
                if hit and e in allow and not C.is_reason(s["allow"].get("why")):
                    frame_fail.append(f"{s['id']}: clipping is allowed but allow.why gives no reason")
            mx, my = rules["safe"] * self.size[0], rules["safe"] * self.size[1]
            out = []
            for x in sm:
                if not x["box"]:
                    continue
                bx = x["box"]
                over = {"left": mx - bx[0], "top": my - bx[1], "right": bx[0] + bx[2] - (self.size[0] - mx), "bottom": bx[1] + bx[3] - (self.size[1] - my)}
                ov = {k: v for k, v in over.items() if v > 2 and k not in allow}
                if ov:
                    out.append((x["frame"], ov))
            if out and not s["allow"].get("outsideSafe"):
                k = max(out, key=lambda o: max(o[1].values()))
                side = max(k[1], key=k[1].get)
                frame_fail.append(f"{s['id']}: {sid} passes the {rules['safe'] * 100:g}% safe edge at {len(out)} of {len(sm)} samples, most at frame {k[0]} ({k[1][side]:.0f} px past the {side})")
            if s["allow"].get("outsideSafe") and not C.is_reason(s["allow"].get("why")):
                frame_fail.append(f"{s['id']}: leaving the safe area is allowed but allow.why gives no reason")
            row["outsideSafe"] = len(out)
        measured = [k for k, r in rows.items() if r.get("status") == "PASS"]
        if not rows:
            self.put("subjectSize", "UNKNOWN", "no shot names a subject")
        else:
            self.put("subjectSize", "FAIL" if fails else "UNKNOWN" if unk else "PASS", few(fails) or few(unk) or f"visible width measured in {len(measured)} shots: " + ", ".join(f"{k} {rows[k]['median']:.0f} px" for k in measured)[:200], shots=rows)
        # exceptions
        p = []
        base = 170 * self.size[0] / 1920
        if rules["minSubjectWidth"] < 0.5 * base:
            p.append(f"the film's own minimum is {rules['minSubjectWidth']:g} px, under half of the starting value {base:.0f} px")
        exempt, frames_ex = [], 0
        for s in c["shots"]:
            if s.get("wide") is not None and not C.is_reason(s["wide"]):
                p.append(f"{s['id']}: the wide exception gives no reason")
            if s.get("subject") is None and not C.is_reason(s.get("noSubject")):
                p.append(f"{s['id']}: names no subject and gives no reason (noSubject)")
            if s.get("wide") or s.get("subject") is None:
                exempt.append(s["id"])
                frames_ex += max(0, min(s["end"], film.n) - s["start"])
        share = frames_ex / film.n
        if len(exempt) == len(c["shots"]):
            p.append(f"every shot is an exception ({len(exempt)} of {len(exempt)})")
        elif share > rules["maxExemptShare"]:
            p.append(f"exceptions cover {share * 100:.0f}% of the film, the limit is {rules['maxExemptShare'] * 100:.0f}%")
        self.put("wideExceptions", "FAIL" if p else "PASS", few(p) if p else f"{len(exempt)} of {len(c['shots'])} shots are exceptions, {share * 100:.0f}% of the film", exempt=exempt, share=share)
        self.frame_fail, self.frame_unk, self.frame_n = frame_fail, frame_unk, frame_n

    # -------------------------------------------------- events
    def events(self):
        c, film = self.c, self.film
        p = C.event_list(c, film.n, self.rate)
        for e in c["events"]:
            if e.get("picture") is None and e.get("sound") is None:
                p.append(f"event {e['id']} drives neither picture nor sound")
        self.put("eventList", "FAIL" if p else ("PASS" if c["events"] else "N/A"), few(p) if p else (f"{len(c['events'])} events in order, inside the film, frames and samples exact" if c["events"] else "no events declared"), events=len(c["events"]), bpm=c["bpm"])
        rows, st = [], []
        for e in c["events"]:
            pic = e.get("picture")
            if not pic:
                continue
            r = self.event_picture(e, pic)
            rows.append({"id": e["id"], "kind": pic["kind"], "frame": e["frame"], **r})
            st.append(r["status"])
        bad = [f"{r['id']} ({r['kind']}): {r['detail']}" for r in rows if r["status"] == "FAIL"]
        unk = [f"{r['id']} ({r['kind']}): {r['detail']}" for r in rows if r["status"] == "UNKNOWN"]
        self.put("eventPicture", worst(st) if st else "N/A", few(bad) or few(unk) or (f"{len(rows)} picture events seen at their frames" if rows else "no picture events"), events=rows)
        self.event_sound()

    def event_picture(self, e, pic):
        film, f = self.film, e["frame"]
        tol = int(pic.get("tolerance", 0 if pic["kind"] == "cut" else self.c["rules"]["eventToleranceFrames"]))
        win = int(pic.get("window", max(4, round(0.25 * film.fps))))
        if pic["kind"] == "cut":
            near = sorted(self.cuts, key=lambda g: abs(g - f))
            if not near or abs(near[0] - f) > win:
                return {"status": "FAIL", "detail": f"no cut within {win} frames of {f}", "measured": None}
            d = near[0] - f
            return {"status": "PASS" if abs(d) <= tol else "FAIL", "detail": f"cut at frame {near[0]} ({d:+d})", "measured": near[0]}
        if pic["kind"] == "state":
            if self.page is None or self.page.info is None:
                return {"status": "UNKNOWN", "detail": "no page to ask", "measured": None}
            if not self.page_ok:
                return {"status": "UNKNOWN", "detail": "the page does not match the film", "measured": None}
            vals = {}
            for i in range(f - 3, f + 4):
                got = (self.page.info["times"].get(str(i)) or {}).get("exprs", {}).get(pic["expr"])
                if isinstance(got, dict) and "error" in got:
                    return {"status": "UNKNOWN", "detail": got["error"][:100], "measured": None}
                if str(i) in self.page.info["times"]:
                    vals[i] = bool(got)
            true = [i for i in sorted(vals) if vals[i]]
            if not true:
                return {"status": "FAIL", "detail": f"the page state is not true by frame {max(vals)}", "measured": None}
            first = true[0]
            if first == min(vals) and first > 0:
                return {"status": "FAIL", "detail": f"the page state is already true at frame {first}", "measured": first}
            return {"status": "PASS" if abs(first - f) <= tol else "FAIL", "detail": f"page state first true at frame {first} ({first - f:+d})", "measured": first}
        box = pic.get("box")
        if box is None and pic.get("subject"):
            t = self.track[pic["subject"]]
            near = [m for i, m in t.masks.items() if m is not None and abs(i - f) <= win + self.W]
            bs = [P.measure(m) for m in near]
            bs = [b["box"] for b in bs if b]
            if not bs or t.note:
                return {"status": "UNKNOWN", "detail": t.note or f"{pic['subject']} is not visible there", "measured": None}
            x0, y0 = min(b[0] for b in bs), min(b[1] for b in bs)
            x1, y1 = max(b[0] + b[2] for b in bs), max(b[1] + b[3] for b in bs)
            box = [v / film.zoom for v in (x0 - 4, y0 - 4, x1 - x0 + 8, y1 - y0 + 8)]
        lo, hi = f - win - 3, f + win + 3
        for g in self.cuts:  # never look across a cut, except at one frame past it
            if lo < g <= f:
                lo = g
            if f < g <= hi:
                hi = g - 1
        Mx, V, L = P.region_signal(film, lo, hi, box)
        got, strength, note = P.locate(pic["kind"], f, Mx, V, L, win)
        if got is None:
            return {"status": "FAIL" if "nothing" in note or "never" in note or "no start" in note or "no stop" in note else "UNKNOWN", "detail": note, "measured": None}
        d = got - f
        if abs(d) <= tol:
            return {"status": "PASS", "detail": f"{note} at frame {got} ({d:+d})", "measured": got, "strength": strength}
        if pic["kind"] in ("peak", "hit", "light") and strength < 1.15:
            return {"status": "UNKNOWN", "detail": f"no clear {pic['kind']}: several like it, the largest at frame {got}", "measured": got, "strength": strength}
        return {"status": "FAIL", "detail": f"{note} at frame {got}, declared {f} ({d:+d})", "measured": got, "strength": strength}

    def event_sound(self):
        c = self.c
        want = [e for e in c["events"] if e.get("sound") is not None]
        self.on = []
        if self.audio is None:
            self.put("eventSound", "FAIL" if want else "N/A", f"{len(want)} sounds are declared and the film has no audio" if want else "no sounds declared")
            self.put("soundExtra", "N/A", "the film has no audio")
            return
        # the numpy detector works on at most two channels; more are summed by power anyway
        self.on = S.onsets(self.audio, self.rate)
        self.series["onsets"] = [[round(o["t"], 4), round(o["rise"], 1), round(o["score"], 1)] for o in self.on]
        seconds = len(self.audio) / self.rate
        cache = {None: self.on}
        default = c["rules"]["soundToleranceMs"]
        default = float(default) / 1000 if default is not None else 0.5 / float(self.fps) + 0.006
        rows, used = [], set()
        groups = {}
        for e in want:
            b = tuple(e["sound"]["band"]) if e["sound"].get("band") else None
            groups.setdefault(b, []).append(e)
        found = {}
        for b, evs in groups.items():
            if b not in cache:
                cache[b] = S.onsets(self.audio, self.rate, b)
            on = cache[b]
            lead = [e for e in evs if not e["sound"].get("with")]
            T = [float(Fraction(e["sampleExact"], self.rate)) for e in lead]
            cost = np.full((len(lead), len(on) + len(lead)), 0.25)
            for i, t in enumerate(T):
                for j, o in enumerate(on):
                    if abs(o["t"] - t) < 0.25:
                        cost[i, j] = abs(o["t"] - t)
            if len(lead):
                ri, cj = linear_sum_assignment(cost)
                for i, j in zip(ri, cj):
                    if j < len(on) and cost[i, j] < 0.25:
                        found[lead[i]["id"]] = on[j]
                    else:
                        found[lead[i]["id"]] = None
        for e in want:
            s = e["sound"]
            src = s["with"] if s.get("with") else e["id"]
            o = found.get(src)
            t = float(Fraction(e["sampleExact"], self.rate))
            tol = float(s["tolerance"]) / 1000 if s.get("tolerance") is not None else default
            b = tuple(s["band"]) if s.get("band") else None
            rate_ = len(cache[b]) / max(0.5, seconds)
            chance = 1 - math.exp(-rate_ * 2 * tol)
            row = {"id": e["id"], "frame": e["frame"], "sample": e["sampleExact"], "time": t, "tolerance": tol, "chance": chance}
            if o is None:
                near = min((abs(x["t"] - t) for x in cache[b]), default=None)
                rows.append({**row, "status": "FAIL", "detail": f"no onset within 250 ms of {t:.3f} s" + (f", the nearest is {near * 1000:.0f} ms away" if near is not None else "")})
                continue
            d = o["t"] - t
            row.update(measured=o["t"], error=d, rise=o["rise"])
            if abs(d) > tol:
                rows.append({**row, "status": "FAIL", "detail": f"{abs(d) * 1000:.0f} ms {'late' if d > 0 else 'early'} (tolerance {tol * 1000:.0f} ms, {abs(d) * float(self.fps):.1f} frames)"})
            elif chance > 0.2:
                rows.append({**row, "status": "UNKNOWN", "detail": f"an onset is there ({d * 1000:+.0f} ms), but onsets are so dense that one would be there by chance {chance * 100:.0f}% of the time: declare a band"})
            else:
                rows.append({**row, "status": "PASS", "detail": f"{d * 1000:+.1f} ms"})
            used.add(round(o["t"], 4))
        bad = [f"{r['id']}: {r['detail']}" for r in rows if r["status"] == "FAIL"]
        unk = [f"{r['id']}: {r['detail']}" for r in rows if r["status"] == "UNKNOWN"]
        err = [abs(r["error"]) for r in rows if r.get("error") is not None and r["status"] == "PASS"]
        self.put("eventSound", worst([r["status"] for r in rows]) if rows else "N/A", few(bad) or few(unk) or (f"{len(rows)} sounds start at their events, worst {max(err) * 1000:.1f} ms" if err else "no sounds declared"), events=rows)
        # onsets nobody declared
        spans = []
        for e in want:
            t = float(Fraction(e["sampleExact"], self.rate))
            tol = float(e["sound"].get("tolerance", default * 1000)) / 1000
            spans.append((t - max(tol, 0.03), t + max(tol, 0.03) + float(e["sound"].get("burst", 0.0))))
        extra = [o for o in self.on if o["t"] > 0.03 and round(o["t"], 4) not in used and not any(a <= o["t"] <= b for a, b in spans) and o["score"] >= 3 and o["rise"] >= 10 and o["level"] > -50]
        self.series["extraOnsets"] = [round(o["t"], 4) for o in extra]
        if c["audio"] is None:
            self.put("soundExtra", "FAIL" if extra else "N/A", f"{len(extra)} onsets in a film declared silent" if extra else "no audio declared")
        elif c["audio"].get("unlisted") == "allow":
            self.put("soundExtra", "N/A", f"{len(extra)} other onsets, declared as {c['audio']['bed'][:80]}", count=len(extra))
        else:
            self.put("soundExtra", "FAIL" if extra else "PASS", f"{len(extra)} onset(s) belong to no event: " + few([f"{o['t']:.3f} s (frame {o['t'] * float(self.fps):.1f}, +{o['rise']:.0f} dB)" for o in extra]) if extra else f"every clear onset belongs to an event ({len(self.on)} heard)", extra=[o["t"] for o in extra])

    # -------------------------------------------------- sound
    def sound_checks(self):
        c, a = self.c, self.c["audio"]
        film_s = self.film.n / float(self.fps)
        names = ("audioLength", "loudness", "truePeak", "clipping", "silence", "balance")
        if self.audio is None:
            self.put("audioStream", "FAIL" if a is not None else "N/A", "the contract declares audio and the film has none" if a is not None else "no audio declared and none present")
            for k in names:
                self.put(k, "N/A" if a is None else "UNKNOWN", "no audio to measure")
            return
        x, r = self.audio, self.rate
        p = []
        if a is None:
            p.append("the film has an audio stream and the contract declares none")
        else:
            for key, have in (("codec", self.astream.get("codec_name")), ("rate", r), ("channels", x.shape[1])):
                if a.get(key) is not None and a[key] != have:
                    p.append(f"{key} {have}, contract {a[key]}")
            if len(self.pr["audio"]) > 1:
                p.append(f"{len(self.pr['audio'])} audio streams")
        self.put("audioStream", "FAIL" if p else "PASS", "; ".join(p) if p else f"{self.astream.get('codec_name')} {r} Hz, {x.shape[1]} channels", codec=self.astream.get("codec_name"), rate=r, channels=x.shape[1], bitRate=int(self.astream.get("bit_rate") or 0))
        a = a or {}
        if len(x) == 0:
            for k in names:
                self.put(k, "FAIL", "the audio stream decodes to nothing")
            return
        dur = len(x) / r
        lim = max(1 / float(self.fps), 1024 / r) + 1e-3
        self.put("audioLength", "PASS" if abs(dur - film_s) <= lim else "FAIL", f"audio {dur:.3f} s, picture {film_s:.3f} s (difference {1000 * (dur - film_s):+.0f} ms, limit {lim * 1000:.0f} ms)", audio=dur, picture=film_s)
        eb, own, tp = M.ebur128(self.path), S.loudness(x, r), S.true_peak(x)
        self.series["momentary"], self.series["wave"] = own["momentary"], S.wave_outline(x, r, 900)
        li = eb["integrated"]
        # ffmpeg's meter starts at -70 LUFS for silence
        if li is None or own["integrated"] is None or li <= -70:
            self.put("loudness", "UNKNOWN" if a.get("loudness") else "N/A", "too short or too quiet to have a loudness")
        elif abs(li - own["integrated"]) > 0.5:
            self.put("loudness", "UNKNOWN", f"two meters disagree: ffmpeg {li:.1f}, ours {own['integrated']:.1f} LUFS")
        elif "loudness" not in a:
            self.put("loudness", "UNKNOWN", f"{li:.1f} LUFS, range {eb['range']:.1f} LU; the contract declares no target", lufs=li, own=own["integrated"])
        elif a["loudness"] is None:
            self.put("loudness", "N/A", f"{li:.1f} LUFS, no target by declaration", lufs=li, own=own["integrated"])
        else:
            t, tol = a["loudness"]
            self.put("loudness", "PASS" if abs(li - t) <= tol + 1e-9 else "FAIL", f"{li:.1f} LUFS after encode (target {t:g} within {tol:g}), range {eb['range']:.1f} LU", lufs=li, own=own["integrated"], range=eb["range"], target=t)
        fp = eb["truePeak"]
        if tp is None or fp is None:
            self.put("truePeak", "UNKNOWN", "no signal")
        else:
            top = max(tp, fp)
            if a.get("truePeak") is None:
                self.put("truePeak", "UNKNOWN" if "truePeak" not in a else "N/A", f"{top:.1f} dBTP; the contract declares no limit", dbtp=top, ffmpeg=fp, own=tp)
            else:
                ok = top <= a["truePeak"] + 0.05
                self.put("truePeak", "PASS" if ok else "FAIL", f"{top:.2f} dBTP after encode (limit {a['truePeak']:g}; ffmpeg {fp:.1f}, ours {tp:.2f})", dbtp=top, ffmpeg=fp, own=tp)
        cl = S.clipping(x)
        bad = cl["over"] > 0 or cl["pinned"] > 0
        self.put("clipping", "FAIL" if bad else "PASS", f"{cl['over']} samples over full scale, {cl['pinned']} runs pinned at the top" + (f", first at {cl['first'] / r:.3f} s" if cl["first"] is not None else ""), **cl)
        sl = [s for s in S.silences(x, r) if s[1] - s[0] >= float(a.get("maxSilence", 1.0))]
        ok_sl = [[float(v) for v in q] for q in a.get("silences") or []]
        odd = [s for s in sl if not any(q[0] - 0.1 <= s[0] and s[1] <= q[1] + 0.1 for q in ok_sl)]
        self.put("silence", "FAIL" if odd else "PASS", few([f"silent from {s[0]:.2f} to {s[1]:.2f} s" for s in odd]) if odd else f"no undeclared silence of {a.get('maxSilence', 1.0):g} s (under -60 dBFS)", spans=sl)
        bl = S.balance(x)
        if bl is None:
            self.put("balance", "N/A", "one channel")
        else:
            lim = float(a.get("balance", 3.0))
            p = []
            if min(bl["levels"]) < -70 < max(bl["levels"]):
                p.append("one channel is silent")
            elif abs(bl["difference"]) > lim:
                p.append(f"{'left' if bl['difference'] > 0 else 'right'} is {abs(bl['difference']):.1f} dB louder (limit {lim:g})")
            if bl["correlation"] is not None and bl["correlation"] < -0.3:
                p.append(f"channels are out of phase (correlation {bl['correlation']:+.2f}), so mono playback cancels")
            self.put("balance", "FAIL" if p else "PASS", "; ".join(p) if p else f"left minus right {bl['difference']:+.2f} dB, correlation {bl['correlation'] if bl['correlation'] is None else round(bl['correlation'], 2)}", **bl)

    # -------------------------------------------------- words
    def words(self):
        c, film, rules = self.c, self.film, self.c["rules"]
        read, rf, ru, cf, cu = [], [], [], [], []
        mx, my = rules["safe"] * self.size[0], rules["safe"] * self.size[1]
        for t in c["text"]:
            if t["from"] < 0 or t["to"] > film.n:
                rf.append(f"{t['id']} is declared for frames {t['from']} to {t['to']}, outside the film")
                continue
            n = len(t["words"].split())
            need = rules["readPerWord"] * n + rules["readBase"]
            r = P.read_text(film, t)
            if r is None:
                ru.append(f"{t['id']}: no frames")
                cu.append(f"{t['id']}: no frames")
                continue
            spans_ = P.spans([i in set(r["visible"]) for i in range(film.n)])
            # the longest run of readable frames, joined over gaps of two frames
            joined = []
            for a, b in spans_:
                if joined and a - joined[-1][1] <= 2:
                    joined[-1][1] = b
                else:
                    joined.append([a, b])
            best = max(joined, key=lambda s: s[1] - s[0], default=[0, 0])
            have = (best[1] - best[0]) / film.fps
            large = r["cap"] >= 14
            limit = float(t.get("minContrast") or (rules["largeContrast"] if large else rules["minContrast"]))
            row = {"id": t["id"], "words": n, "needSeconds": need, "readableSeconds": have, "from": best[0], "to": best[1], "contrast": r["peak"], "limit": limit, "capHeightHalf": r["cap"], "box": r["box"]}
            read.append(row)
            if r["peak"] < 1.15:
                cf.append(f"{t['id']}: no lettering found in its box")
                rf.append(f"{t['id']}: no lettering found in its box")
                continue
            if have + 1e-9 < need:
                rf.append(f"{t['id']}: {n} words need {need:.1f} s, readable for {have:.2f} s (frames {best[0]} to {best[1]})")
            if r["peak"] < limit:
                cf.append(f"{t['id']}: contrast {r['peak']:.2f} to 1 at half size, {limit:g} needed")
            if r["cap"] < rules["minCapHeight"]:
                cf.append(f"{t['id']}: letters are {r['cap']:.1f} px tall at half size, {rules['minCapHeight']:g} needed")
            if r["box"]:
                bx = r["box"]
                over = max(mx - bx[0], my - bx[1], bx[0] + bx[2] - (self.size[0] - mx), bx[1] + bx[3] - (self.size[1] - my))
                self.frame_n += 1
                if over > 4:
                    self.frame_fail.append(f"text {t['id']} is {over:.0f} px past the {rules['safe'] * 100:g}% safe edge")
        self.series["text"] = read
        if not c["text"]:
            self.put("readingTime", "N/A", "no text declared")
            self.put("textContrast", "N/A", "no text declared")
        else:
            self.put("readingTime", "FAIL" if rf else "UNKNOWN" if ru else "PASS", few(rf) or few(ru) or f"{len(read)} texts stay readable long enough (tightest margin {min(x['readableSeconds'] - x['needSeconds'] for x in read):+.2f} s)", texts=read)
            self.put("textContrast", "FAIL" if cf else "UNKNOWN" if cu else "PASS", few(cf) or few(cu) or "at half size: " + ", ".join(f"{x['id']} {x['contrast']:.1f} to 1, letters {x['capHeightHalf']:.0f} px" for x in read)[:220])
        ff, fu = self.frame_fail, self.frame_unk
        self.put("framing", "FAIL" if ff else "UNKNOWN" if fu else "PASS" if self.frame_n else "N/A", few(ff) or few(fu) or (f"{self.frame_n} subjects and texts inside the {rules['safe'] * 100:g}% safe area, none clipped" if self.frame_n else "nothing to frame"))

    # -------------------------------------------------- people
    def people(self):
        rel = self.c["human"].get("signoff")
        rec, why = None, "PENDING: no signed record by a person"
        if rel:
            p = (self.c["base"] / rel)
            if p.is_file():
                try:
                    rec = json.loads(p.read_text(encoding="utf-8"))
                    if not isinstance(rec, dict):
                        rec, why = None, "PENDING: the record is not an object"
                except ValueError:
                    why = "PENDING: the record cannot be read"
            else:
                why = f"PENDING: {Path(rel).name} does not exist yet"
        if rec is not None:
            if str(rec.get("film_sha256", "")).lower() != self.sha:
                rec, why = None, "PENDING: the record is for another file"
            elif not (isinstance(rec.get("person"), str) and len(rec["person"].strip()) >= 2 and isinstance(rec.get("date"), str) and rec["date"].strip()):
                rec, why = None, "PENDING: the record names no person or no date"
        for check, key, what in (("humanWatch", "watched_full_speed", "watched at full speed"), ("humanListen", "listened", "listened to"), ("humanPhone", "watched_phone_size", "watched at phone size")):
            if check == "humanListen" and self.audio is None and self.c["audio"] is None:
                self.put(check, "N/A", "the film is silent by contract")
            elif rec is None:
                self.put(check, "UNKNOWN", why, state="PENDING")
            elif rec.get(key) is True:
                self.put(check, "PASS", f"{what} by {rec['person']} on {rec['date']}", state="SIGNED")
            elif rec.get(key) is False:
                self.put(check, "FAIL", f"{rec['person']} did not approve it: {str(rec.get('remarks', 'no remark'))[:120]}", state="REJECTED")
            else:
                self.put(check, "UNKNOWN", f"PENDING: the record does not say it was {what}", state="PENDING")

    # -------------------------------------------------- report
    def report(self):
        c, film = self.c, self.film
        st = {k: self.out[k]["status"] for k in CHECKS}
        machine = {k: v for k, v in st.items() if k not in HUMAN}
        verdict = "FAIL" if "FAIL" in st.values() else "UNKNOWN" if "UNKNOWN" in st.values() else "PASS"
        measured = "FAIL" if "FAIL" in machine.values() else "UNKNOWN" if "UNKNOWN" in machine.values() else "PASS"
        rep = {"tool": "filmgate", "version": VERSION, "title": c.get("title"), "verdict": verdict, "measured": measured,
               "film": {"name": self.path.name, "sha256": self.sha, "bytes": self.path.stat().st_size, "frames": film.n, "fps": str(self.fps), "size": list(self.size), "seconds": film.n / float(self.fps)},
               "contract": {"sha256": hashlib.sha256(c["raw"]).hexdigest(), "shots": [{k: s.get(k) for k in ("id", "start", "end", "enter", "subject", "wide", "action", "holds")} for s in c["shots"]], "events": [{"id": e["id"], "frame": e["frame"], "picture": bool(e.get("picture")), "sound": bool(e.get("sound"))} for e in c["events"]]},
               "page": self.page.hashes() if self.page is not None else None, "tools": M.tool_versions(),
               "counts": {s: sum(1 for v in st.values() if v == s) for s in ("PASS", "FAIL", "UNKNOWN", "N/A")},
               "notes": self.notes, "checks": {k: self.out[k] for k in CHECKS}}
        rep["series"] = {**self.series, "motion": [round(float(x), 2) for x in film.d], "cuts": self.cuts, "camera": [None if self.camera.step[i] is None else round(float(self.camera.moved(i - 1, i) * film.w / P.LOW_W), 2) for i in range(film.n)] if film.n > 1 else []}
        return clean(rep)


def check(source, film=None, use_page=True):
    """Check a contract (path or dict) against its film. Returns (report, gate)."""
    c = C.load(source)
    path = Path(film) if film else (c["base"] / c["film"] if c.get("film") else None)
    if path is None:
        raise BadInput("no film: name it in the contract or pass --film")
    g = Gate(c, path, use_page)
    return g.run(), g


# ------------------------------------------------------------------ compare
def compare(source, old, new, use_page=True):
    a, ga = check(source, old, use_page)
    b, gb = check(source, new, use_page)
    rows = []
    rank = {"PASS": 0, "N/A": 0, "UNKNOWN": 1, "FAIL": 2}
    for k in CHECKS:
        x, y = a["checks"][k], b["checks"][k]
        change = "same"
        if rank[y["status"]] > rank[x["status"]]:
            change = "worse"
        elif rank[y["status"]] < rank[x["status"]]:
            change = "better"
        rows.append({"check": k, "old": x["status"], "new": y["status"], "change": change, "oldDetail": x["detail"], "newDetail": y["detail"], "sameWords": x["detail"] == y["detail"]})
    n = min(ga.film.n, gb.film.n)
    diff = []
    for i in range(n):
        p, q = ga.film.low[i], gb.film.low[i]
        if p.shape != q.shape:
            q = cv2.resize(q, p.shape[1::-1], interpolation=cv2.INTER_AREA)
        diff.append(float(np.mean(cv2.absdiff(p, q))))
    d = np.array(diff)
    spans_ = [s for s in P.spans(d > max(1.0, 3 * float(np.median(d)))) if s[1] - s[0] >= 1]
    sound = None
    if ga.audio is not None and gb.audio is not None and ga.rate == gb.rate:
        m = min(len(ga.audio), len(gb.audio))
        hop = ga.rate // 100
        ea, eb = ([float(np.sqrt(np.mean(z[i:i + hop] ** 2))) for i in range(0, m - hop, hop)] for z in (ga.audio, gb.audio))
        level = lambda e: 20 * np.log10(np.maximum(np.array(e), 1e-4))  # noqa: E731
        dl = np.abs(level(ea) - level(eb))
        loud = np.maximum(level(ea), level(eb)) > -55
        sp = [[s[0] / 100, s[1] / 100] for s in P.spans((dl > 6) & loud) if s[1] - s[0] >= 2]
        oa, ob = [o["t"] for o in ga.on if o["score"] >= 2], [o["t"] for o in gb.on if o["score"] >= 2]
        gone = [t for t in oa if min((abs(t - u) for u in ob), default=9) > 0.015]
        came = [t for t in ob if min((abs(t - u) for u in oa), default=9) > 0.015]
        sound = {"spans": sp, "onsetsGone": gone, "onsetsNew": came}
    worse = [r["check"] for r in rows if r["change"] == "worse"]
    verdict = "WORSE" if worse else "BETTER" if any(r["change"] == "better" for r in rows) else "SAME"
    rep = {"tool": "filmgate compare", "version": VERSION, "verdict": verdict, "old": a["film"], "new": b["film"], "identical": a["film"]["sha256"] == b["film"]["sha256"], "checks": rows, "worse": worse,
           "picture": {"frames": n, "median": float(np.median(d)) if n else None, "max": float(d.max()) if n else None, "maxFrame": int(d.argmax()) if n else None, "changedSpans": spans_, "series": [round(float(x), 2) for x in d]}, "sound": sound}
    return clean(rep), ga, gb


# ------------------------------------------------------------------ adopt a plan
def adopt(source, film=None):
    """A draft filmgate contract from a plan: the catalogue's director contract, or the V16.1 starter's timing.json. Reported numbers are dropped: filmgate measures."""
    m = json.loads(Path(source).read_text(encoding="utf-8"))
    if isinstance(m, dict) and "format" in m and "timebase" in m:
        return adopt_director(m, film)
    if film is None:
        raise BadInput("a timing manifest needs --film")
    pr = M.probe(film)
    v = pr["video"]
    shots = []
    for i, s in enumerate(m["shots"]):
        d = {"id": f"S{i + 1}", "start": s["start"], "end": s["end_exclusive"], "subject": "hero"}
        if s.get("wide_exception_reason"):
            d["wide"] = s["wide_exception_reason"]
        if s.get("required_width_px"):
            d["minWidth"] = s["required_width_px"]
        shots.append(d)
    events = []
    for e in m.get("events", []):
        d = {"id": e["id"], "frame": e["frame"]}
        if pr["audio"] or "audio_frame" in e:
            d["sound"] = {"offset": e.get("audio_frame", e["frame"]) - e["frame"]}
        events.append(d)
    sound = pr["audio"] or any("audio_frame" in e for e in m.get("events", []))
    return {"schema": "filmgate-contract/1", "title": Path(film).stem, "film": Path(film).name, "media": {"fps": str(m["fps"]), "frames": m["frames"], "size": [int(v["width"]), int(v["height"])]},
            "subjects": {"hero": {"kind": "character"}}, "shots": shots, "events": events, "audio": {"loudness": None, "truePeak": None} if sound else None}


def adopt_director(m, film=None):
    """templates/director-contract.json to a filmgate contract. What filmgate cannot know (masks, text boxes, picture kinds) is left for a person and listed in notes."""
    q = lambda r: str(Fraction(r["num"], r["den"]))  # noqa: E731
    fps, rate, t = Fraction(m["format"]["rational_fps"]["num"], m["format"]["rational_fps"]["den"]), m["timebase"]["sample_rate"], m["timebase"]
    notes, subjects, shots = ["Adopted from a director contract. Declare how each subject is measured before checking."], {}, []
    ctl = m.get("controls") or {}
    for i, s in enumerate(m["shots"]):
        sid = s["subject"]["id"] if s.get("subject") else None
        d = {"id": s["id"], "start": s["start_frame"], "end": s["end_frame"], "subject": sid, "action": s.get("action"), "camera": (s.get("camera") or {}).get("move")}
        if sid:
            subjects.setdefault(sid, {"kind": "character"})
        if i and "dissolve" in str(m["shots"][i - 1].get("transition_out", "")).lower():
            notes.append(f"{s['id']}: the plan says dissolve, give its length in frames")
        if s.get("wide_exception"):
            d["wide"] = s["wide_exception"]["reason"]
        size = s.get("subject_size")
        if size and size.get("axis") == "width":
            d["minWidth"] = size["min_px"]
        elif size:
            notes.append(f"{s['id']}: the plan asks for {size.get('min_px')} px of {size.get('axis')}, filmgate measures width")
        d["holds"] = [{"from": h["from"], "to": h["to"], "who": sid, "why": h["reason"]} for r in s.get("motion") or [] if r.get("kind") == "subject" and r.get("region") == sid for h in r.get("holds") or []]
        for x in s.get("allowed_text") or []:
            notes.append(f"{s['id']}: text {x['text']!r} from {x['from']} to {x['to']} needs a box")
        shots.append({k: v for k, v in d.items() if v not in (None, [])})
    events = []
    for e in m.get("events") or []:
        d = {"id": e["id"], "frame": e["frame"], "why": e.get("what")}
        if e.get("beat"):
            d["beat"] = q(e["beat"])
        if e.get("sound"):
            d["sound"] = {"offset": str(Fraction(e["sound"]["offset_samples"]) * fps / rate), "sample": e["sound"]["sample"]}
        else:
            d["picture"] = {"kind": "start", "subject": next((s["subject"]["id"] for s in m["shots"] if s["id"] == e.get("shot_id") and s.get("subject")), None)}
            notes.append(f"event {e['id']} is silent: say what kind of change shows it (start, stop, hit, peak, light, cut or state)")
        events.append(d)
    tg = (m.get("audio") or {}).get("targets") or {}
    silent = not m.get("audio") or m["audio"].get("mode") in (None, "none", "silent")
    audio = None if silent else {"rate": rate, "loudness": [tg["integrated_lufs"], tg.get("tolerance_lu", 1)] if tg.get("integrated_lufs") is not None else None, "truePeak": tg.get("true_peak_max_dbtp"), "maxOffsetFrames": ctl.get("max_sound_offset_frames", 3)}
    rules = {k: ctl[j] for k, j in (("readPerWord", "reading_seconds_per_word"), ("readBase", "reading_base_seconds"), ("maxExemptShare", "max_wide_share"), ("maxHoldShare", "max_hold_share")) if ctl.get(j) is not None}
    out = {"schema": "filmgate-contract/1", "title": m.get("film_id"), "intent": (m.get("intent") or {}).get("response"), "notes": notes, "film": Path(film).name if film else None,
           "media": {"fps": str(fps), "frames": m["format"]["frames"], "size": [m["format"]["width"], m["format"]["height"]]}, "timing": {"bpm": q(t["bpm"]), "beat0": t["beat_zero_frame"]} if t.get("bpm") else {},
           "rules": rules, "subjects": subjects, "shots": shots, "events": events, "audio": audio, "loop": m["format"].get("loop", "none")}
    return {k: v for k, v in out.items() if v is not None or k == "audio"}


# ------------------------------------------------------------------ command line
def write(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("contract")
    p.add_argument("--film")
    p.add_argument("--out")
    p.add_argument("--json")
    p.add_argument("--html")
    p.add_argument("--no-page", action="store_true")
    p.add_argument("--measured-only", action="store_true", help="exit code ignores the pending human checks; the report still lists them")
    p = sub.add_parser("compare")
    p.add_argument("contract")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--out")
    p.add_argument("--no-page", action="store_true")
    p = sub.add_parser("verify")
    p.add_argument("report")
    p.add_argument("film")
    p = sub.add_parser("adopt")
    p.add_argument("timing", metavar="plan.json")
    p.add_argument("--film")
    p.add_argument("--out", required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 3
    try:
        if a.cmd == "verify":
            rep = json.loads(Path(a.report).read_text(encoding="utf-8"))
            if rep.get("tool") != "filmgate" or not rep.get("film", {}).get("sha256"):
                raise BadInput("not a filmgate report")
            same = rep["film"]["sha256"] == M.sha256(a.film)
            print(f"{'PASS' if same else 'FAIL'}  the report is {'' if same else 'not '}about {Path(a.film).name}")
            return 0 if same else 1
        if a.cmd == "adopt":
            write(a.out, json.dumps(adopt(a.timing, a.film), indent=1) + "\n")
            print(f"wrote {Path(a.out).name}; declare how the subject is measured before checking")
            return 0
        import report as R
        if a.cmd == "compare":
            rep, ga, gb = compare(a.contract, a.old, a.new, not a.no_page)
            for r in rep["checks"]:
                if r["check"] != "evidence" and (r["change"] != "same" or not r["sameWords"]):
                    print(f"{r['change']:7}{r['check']:16}{r['old']} -> {r['new']}  {r['newDetail'][:110]}")
            print(f"{rep['verdict']}  {rep['old']['name']} -> {rep['new']['name']}; pictures differ most at frame {rep['picture']['maxFrame']} ({rep['picture']['max']:.1f} levels)")
            if a.out:
                R.write_compare(rep, ga, gb, Path(a.out))
            return 1 if rep["verdict"] == "WORSE" else 0
        rep, gate = check(a.contract, a.film, not a.no_page)
    except (BadInput, C.BadContract, M.BadFilm, OSError, ValueError, KeyError) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 3
    for group, names in GROUPS:
        print(group)
        for k in names:
            v = rep["checks"][k]
            print(f"  {v['status']:8}{k:16}{v['detail']}")
    for n in rep["notes"]:
        print(f"  note    {n}")
    print(f"{rep['verdict']}  {rep['film']['name']}  measured {rep['measured']}; " + ", ".join(f"{n} {s}" for s, n in rep["counts"].items()))
    if a.out:
        R.write_report(rep, gate, Path(a.out))
    if a.json:
        write(a.json, json.dumps(rep, indent=1) + "\n")
    if a.html:
        R.write_report(rep, gate, Path(a.html).parent, Path(a.html).stem)
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[rep["measured"] if a.measured_only else rep["verdict"]]


if __name__ == "__main__":
    sys.exit(main())

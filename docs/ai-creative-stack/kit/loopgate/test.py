#!/usr/bin/env python3
"""Test loopgate on synthetic films with known motion: clean cases must pass, every planted defect must be caught."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import fixtures as F  # noqa: E402
import loopgate as L  # noqa: E402

checks, reports = [], {}


def ok(name, cond, detail):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    print(f"{'PASS' if cond else 'FAIL'}  {name}: {str(detail)[:230]}", flush=True)


def statuses(rep):
    return {k: v["status"] for k, v in rep["checks"].items()}


def clean_case(name, src, spec, must=()):
    """Nothing may be flagged, nothing required may be unknown, and the named checks must really have run."""
    rep = reports[name] = L.check(src, spec, name if isinstance(src, list) else None)
    st = statuses(rep)
    flagged = [f"{k} {s}: {rep['checks'][k]['detail'][:90]}" for k, s in st.items() if s == "FAIL" or (s == "UNKNOWN" and k not in rep["optional"])]
    ran = [k for k in must if st[k] == "PASS"]
    ok(f"clean_{name}", not flagged and len(ran) == len(must) and rep["verdict"] == "PASS", flagged or f"{sum(s == 'PASS' for s in st.values())} PASS, {sum(s == 'N/A' for s in st.values())} N/A; ran {', '.join(ran)}")
    return rep


def planted(name, src, spec, target, also=(), status="FAIL"):
    """The target check must report the status; other failures are only allowed when they describe the same defect."""
    rep = reports[name] = L.check(src, spec, name if isinstance(src, list) else None)
    st = statuses(rep)
    other = [k for k, s in st.items() if s == "FAIL" and k != target and k not in also]
    ok(f"planted_{name}", st[target] == status and not other, f"{target} {st[target]}: {rep['checks'][target]['detail'][:150]}" + (f"; unexpected {other}" if other else ""))
    return rep


def cli(*args):
    return subprocess.run([sys.executable, str(HERE / "loopgate.py"), *map(str, args)], capture_output=True, text=True)


def main():
    work = Path(tempfile.mkdtemp(prefix="loopgate-test-"))
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    w = lambda name, frames, **k: F.write(work / name, frames, **k)  # noqa: E731
    seam = dict(loop="seamless")
    base = F.seamless()
    LOOP = ("seam", "seamVelocity", "terminalDuplicate", "overrun", "repeats", "dropped", "sequence")

    # ------------------------------------------------------------------ clean loops and films
    d_base = w("seamless", base)
    rep = clean_case("seamless", d_base, seam, LOOP)
    # ground truth: in a steady loop the seam step moves exactly as far as every other step
    s = rep["checks"]["seam"]
    ok("truth_seam_step", abs(s["seamSpeed"] / rep["motion"]["speeds"][0] - 1) < 0.15, f"seam flow {s['seamSpeed']:.2f} px, first step {rep['motion']['speeds'][0]:.2f} px (equal by construction of the loop)")
    clean_case("eased_rest_at_seam", F.eased_loop(), seam, LOOP)
    clean_case("fast_motion_loop", F.fast_loop(), seam, LOOP)
    clean_case("grain_loop", F.grain_loop(), seam, LOOP)
    # symmetric subjects: the true period is one spoke, not one turn
    for name, n in (("spokes_one_period", 48), ("spokes_two_periods", 96)):
        clean_case(name, F.spokes(n), seam, ("seam", "overrun", "repeats"))
    rep = reports["blink"] = L.check(F.blink_at_both_ends(), seam, "blink")
    ok("clean_same_gesture_at_both_ends", rep["checks"]["overrun"]["status"] == "PASS", rep["checks"]["overrun"]["detail"])
    for n in (48, 96):
        rep = L.check(F.small_hero(n), seam, "small")
        ok(f"clean_small_hero_{n}", rep["checks"]["overrun"]["status"] == "PASS", rep["checks"]["overrun"]["detail"])
    d_cuts = w("cuts", F.hard_cuts())
    rep = clean_case("hard_cut_film", d_cuts, {}, ("repeats", "dropped"))
    ok("truth_cuts", rep["motion"]["cuts"] == [15, 31], f"hard cuts found after frames {rep['motion']['cuts']} (shots are 16 frames long)")
    clean_case("hard_cut_loop_declared", d_cuts, dict(loop="cut"), ("seam", "repeats", "dropped"))
    d_pan = F.pan(speed=3.0)
    rep = clean_case("pan", d_pan, {}, ("repeats", "dropped"))
    sp = float(np.median(rep["motion"]["speeds"]))
    ok("truth_pan_speed", abs(sp - 3.0 * 320 / F.W) < 0.12, f"measured {sp:.3f} analysis px per frame, drawn {3.0 * 320 / F.W:.3f}")
    clean_case("on_twos_declared", F.on_twos(), dict(cadence=2), ("repeats",))
    d_hold = w("hold", F.title_hold())
    clean_case("declared_hold", d_hold, dict(holds=[[0, 12]]), ("repeats",))
    rep = L.check(F.duplicate_end(), dict(loop="seamless", duplicateTerminal=True))
    ok("clean_declared_duplicate_end", rep["checks"]["terminalDuplicate"]["status"] == "PASS", rep["checks"]["terminalDuplicate"]["detail"])

    # ------------------------------------------------------------------ planted loop defects
    rep = planted("seam_jump", w("seam_jump", F.seam_jump()), seam, "seam", also=("seamVelocity",))
    planted("velocity_jump", F.velocity_jump(), seam, "seamVelocity")
    planted("duplicate_terminal", F.duplicate_end(), seam, "terminalDuplicate", also=("seamVelocity",))
    planted("eased_seam_jump", F.eased_seam_jump(), seam, "seamVelocity", also=("seam",))
    planted("cut_at_undeclared_seam", d_cuts, seam, "seam", also=("seamVelocity",))
    # the loop runs past its period and ticks backward; on a symmetric wheel that tick is as long as an ordinary step
    for extra in (2, 3, 12):
        rep = planted(f"overrun_{extra}", F.spokes(48 + extra), seam, "overrun", also=("seam", "seamVelocity"))
        o = rep["checks"]["overrun"]
        ok(f"truth_overrun_{extra}", o.get("overrun") == extra and o.get("suggestedFrames") == 48, f"measured {o.get('overrun')} extra frames, suggests {o.get('suggestedFrames')} (period 48 by construction)")
        if extra == 2:
            others = {k: rep["checks"][k]["status"] for k in ("seam", "seamVelocity", "terminalDuplicate")}
            ok("no_seam_check_fails_on_the_two_frame_overrun", "FAIL" not in others.values(), others)
    rep = planted("overrun_small_hero", F.small_hero(50), seam, "overrun", also=("seam", "seamVelocity", "terminalDuplicate"))
    mp4 = F.encode(w("overrun", F.spokes(50)), work / "overrun.mp4")
    planted("overrun_mp4", mp4, seam, "overrun", also=("seam", "seamVelocity"))
    ok48 = F.encode(w("spokes48", F.spokes(48)), work / "spokes48.mp4")
    rep = L.check(ok48, seam)
    ok("clean_spokes_mp4", rep["checks"]["overrun"]["status"] == "PASS", rep["checks"]["overrun"]["detail"])
    planted("frozen_run", F.freeze(base, 18, 4), {}, "repeats", also=("dropped",))
    planted("one_repeated_frame", F.stutter(base, 22), {}, "repeats")
    planted("broken_cadence", F.drop(F.on_twos(), 17), dict(cadence=2), "repeats")
    planted("undeclared_twos", F.on_twos(), {}, "repeats", status="UNKNOWN")
    planted("undeclared_hold", d_hold, {}, "repeats", status="UNKNOWN")
    rep = planted("dropped_frame", F.drop(base, 20), {}, "dropped")
    rep = planted("dropped_frame_pan", F.drop(F.pan(), 20), {}, "dropped")
    sus = rep["checks"]["dropped"]["suspects"]
    ok("truth_drop", len(sus) == 1 and sus[0]["frame"] == 20 and abs(sus[0]["ratio"] - 2) < 0.12, f"one suspect, into frame {sus[0]['frame']}, {sus[0]['ratio']:.3f} times the neighbours (exactly 2 by construction)")
    d = w("gap", base)
    (d / "f00011.png").unlink()
    planted("missing_number", d, {}, "sequence", also=("dropped",))
    d = w("mixed", base[:20])
    Image.open(d / "f00007.png").resize((F.W // 2, F.H // 2)).save(d / "f00007.png")
    rep = L.check(d, {})
    ok("planted_mixed_size", rep["checks"]["sequence"]["status"] == "FAIL", rep["checks"]["sequence"]["detail"])

    # ------------------------------------------------------------------ alpha
    st, pm = dict(alpha="straight"), dict(alpha="premultiplied")
    A = ("alphaPresent", "alphaConvention", "alphaFringe", "matteHoles", "maskFlicker")
    d_alpha = w("alpha", F.alpha_clean())
    clean_case("alpha_straight", d_alpha, {**st, **seam}, A)
    clean_case("alpha_fast_spinning_star", F.alpha_fast(), st, A)
    d_pre = w("premul", F.alpha_premultiplied())
    clean_case("alpha_premultiplied", d_pre, pm, A)
    rep = clean_case("alpha_donut", F.donut(), st, A)
    ok("truth_donut", set(rep["checks"]["matteHoles"]["largeHoles"]) == {1}, f"holes per sampled frame {set(rep['checks']['matteHoles']['largeHoles'])}")
    planted("premultiplied_as_straight", d_pre, st, "alphaConvention", also=("alphaFringe",))
    planted("straight_as_premultiplied", d_alpha, pm, "alphaConvention", also=("alphaFringe",))
    fg = np.array([0.86, 0.50, 0.34])  # mean of star_color: 0.80 + 0.12 k and so on with k about 0.5
    for name, bg in (("dark_fringe", (0.08, 0.06, 0.10)), ("white_halo", (1.0, 1.0, 1.0)), ("green_spill", (0.10, 0.85, 0.20))):
        rep = planted(name, w(name, F.alpha_matted(bg)), st, "alphaFringe", also=("alphaConvention",))
        sl, want = np.array(rep["checks"]["alphaFringe"]["slope"]), np.array(bg) - fg
        ok(f"truth_{name}", float(np.max(np.abs(sl - want))) < 0.06, f"measured color drift {np.round(sl, 3).tolist()}, background minus foreground {np.round(want, 3).tolist()}")
    ok("names_the_kind", all(reports[k]["checks"]["alphaFringe"]["detail"].startswith(v) for k, v in (("dark_fringe", "dark fringe"), ("white_halo", "light halo"), ("green_spill", "color bleed"))), [reports[k]["checks"]["alphaFringe"]["detail"].split(":")[0] for k in ("dark_fringe", "white_halo", "green_spill")])
    rep = planted("pinholes", F.pinholes(), st, "matteHoles", also=("maskFlicker",))
    ph = rep["checks"]["matteHoles"]["pinholes"]
    ok("truth_pinholes", all(p["count"] == 3 and p["largest"] == 4 for p in ph), f"3 holes of 2 x 2 px drawn per frame, found {ph[0]}")
    rep = planted("hole_comes_and_goes", F.intermittent_hole(), st, "matteHoles", also=("maskFlicker",))
    ok("truth_hole_frames", all(str(k) in rep["checks"]["matteHoles"]["detail"] for k in (7, 8, 15)), rep["checks"]["matteHoles"]["detail"])
    planted("edge_flicker", F.flicker_edges(), st, "maskFlicker")
    planted("area_flicker", F.flicker_area(), st, "maskFlicker")
    d = w("onegone", F.alpha_clean())
    f9 = np.asarray(Image.open(d / "f00009.png")).copy()
    f9[:, : F.W // 2, 3] = 0
    Image.fromarray(f9).save(d / "f00009.png")
    planted("mask_pops_once", d, st, "maskFlicker")
    planted("no_alpha_in_png", d_base, st, "alphaPresent")
    op = [np.dstack([f, np.full(f.shape[:2], 255, np.uint8)]) for f in base[:12]]
    planted("opaque_alpha", w("opaque", op), st, "alphaPresent", also=("alphaConvention", "alphaFringe"))
    planted("undeclared_alpha", d_alpha, {}, "alphaPresent", status="UNKNOWN")
    # a separate mask folder for an opaque film
    masks = [np.repeat(f[..., 3:4], 3, -1) for f in F.flicker_edges()]
    good_masks = w("maskok", [np.repeat(f[..., 3:4], 3, -1) for f in F.alpha_clean()])
    d24 = base[:24]
    planted("mask_folder_flicker", d24, dict(maskFrames=[m[..., 0] for m in masks]), "maskFlicker")
    rep = clean_case("mask_folder", d24, dict(mask=str(good_masks)), ("maskFlicker",))

    # ------------------------------------------------------------------ containers
    tags = ("-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709:out_range=tv,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709")
    good = F.encode(d_base, work / "good.mp4", args=tags)
    spec = dict(loop="seamless", fps=24, frames=40, duration=40 / 24, pixFmt="yuv420p", codec="h264", size=[F.W, F.H], color={"matrix": "bt709", "primaries": "bt709", "transfer": "bt709", "range": "tv"})
    clean_case("mp4_tagged", good, spec, ("container", "timestamps", "colorTags", "seam", "seamVelocity", "repeats", "dropped"))
    untagged = F.encode(d_base, work / "untagged.mp4")
    rep = reports["mp4_untagged"] = L.check(untagged, dict(loop="seamless", fps=24, frames=40))
    ok("clean_mp4_untagged", rep["checks"]["colorTags"]["status"] == "UNKNOWN" and rep["verdict"] == "PASS", f"colorTags UNKNOWN is optional by default, verdict {rep['verdict']}")
    planted("wrong_fps", good, {**spec, "fps": 30}, "container")
    planted("wrong_frame_count", good, {**spec, "frames": 48, "duration": 2.0}, "container")
    planted("wrong_pixel_format", good, {**spec, "pixFmt": "yuv444p"}, "container")
    planted("wrong_color", good, {**spec, "color": {"matrix": "bt2020nc"}}, "colorTags")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "24", "-i", str(d_base / "f%05d.png"), "-vf", "select=not(eq(n\\,15))", "-fps_mode", "vfr", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(work / "vfr.mp4")], check=True)
    rep = planted("timestamp_gap", work / "vfr.mp4", {}, "timestamps", also=("container", "dropped"))
    ok("truth_gap", rep["checks"]["timestamps"]["irregular"] == [15], f"gap before decoded frame {rep['checks']['timestamps']['irregular']} (source frame 15 was removed)")
    F.encode(w("frozenmp4", F.freeze(base, 18, 5)), work / "frozen.mp4")
    planted("frozen_mp4", work / "frozen.mp4", {}, "repeats", also=("dropped",))
    prores = ("-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-alpha_bits", "16")
    mov = F.encode(d_alpha, work / "alpha.mov", args=prores)
    clean_case("prores_4444", mov, {**st, "pixFmt": None, "fps": 24, "frames": 24}, ("container", "alphaPresent", "alphaFringe", "matteHoles", "maskFlicker"))
    vp9 = F.encode(d_alpha, work / "alpha.webm", args=("-c:v", "libvpx-vp9", "-crf", "18", "-b:v", "0", "-pix_fmt", "yuva420p", "-auto-alt-ref", "0", "-cpu-used", "6"))
    rep = reports["vp9_alpha"] = L.check(vp9, {**st, "fps": 24, "frames": 24})
    ok("clean_vp9_alpha", rep["checks"]["alphaPresent"]["status"] == "PASS" and rep["checks"]["maskFlicker"]["status"] == "PASS" and rep["checks"]["alphaFringe"]["status"] == "PASS" and "FAIL" not in statuses(rep).values(), f"alphaPresent {rep['checks']['alphaPresent']['detail']}; {[k for k, s in statuses(rep).items() if s == 'UNKNOWN']} unknown")
    planted("alpha_lost_in_h264", F.encode(d_alpha, work / "lost.mp4"), {**st, "fps": 24}, "alphaPresent")
    opq = F.encode(work / "opaque", work / "opaque.mov", args=prores)
    planted("prores_opaque_alpha", opq, st, "alphaPresent", also=("alphaConvention", "alphaFringe"))
    blob = good.read_bytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(good), "-c", "copy", "-movflags", "+faststart", str(work / "fs.mp4")], check=True)
    blob = (work / "fs.mp4").read_bytes()
    (work / "cut.mp4").write_bytes(blob[: int(len(blob) * 0.6)])
    r = cli(work / "cut.mp4", "--json", work / "cut.json")
    cut = json.loads((work / "cut.json").read_text()) if (work / "cut.json").exists() else None
    ok("planted_truncated_file", r.returncode in (1, 3) and (cut is None or cut["checks"]["container"]["status"] == "FAIL"), f"exit {r.returncode}: {(cut['checks']['container']['detail'] if cut else r.stderr.strip())[:120]}")

    # ------------------------------------------------------------------ pages
    pages = work / "pages"
    pages.mkdir()
    for name, html in (("ok", F.PAGE_OK), ("stepped", F.PAGE_STEPPED), ("random", F.PAGE_RANDOM), ("noseek", F.PAGE_NOSEEK), ("fresh", F.PAGE_FRESH)):
        (pages / f"{name}.html").write_text(html, encoding="utf-8")
    pspec = dict(fps=12, size=[320, 180], probe=5)
    rep = clean_case("page_seekable", pages / "ok.html", {**pspec, **seam}, ("seek", "seam", "seamVelocity", "terminalDuplicate", "repeats", "dropped", "sequence"))
    ok("truth_page_frames", rep["frames"] == 12 and rep["checks"]["seek"]["probes"] == 5, f"{rep['frames']} frames from window.duration = 1 at 12 fps, {rep['checks']['seek']['probes']} probes")
    for name in ("stepped", "random", "fresh"):
        rep = reports[name] = L.check(pages / f"{name}.html", pspec)
        sk = rep["checks"]["seek"]
        ok(f"planted_page_{name}", sk["status"] == "FAIL" and (name != "fresh" or (not sk["shuffledDiffer"] and sk["freshDiffer"])), sk["detail"])
    rep = L.check(pages / "noseek.html", pspec)
    ok("planted_page_noseek", rep["checks"]["seek"]["status"] == "FAIL" and rep["verdict"] == "FAIL", rep["checks"]["seek"]["detail"])

    # ------------------------------------------------------------------ exit codes
    codes = {"pass": cli(d_base, "--loop", "seamless", "--json", OUT / "seamless.report.json").returncode, "fail": cli(work / "seam_jump", "--loop", "seamless", "--json", OUT / "seam_jump.report.json").returncode,
             "unknown": cli(d_hold).returncode, "hold_declared": cli(d_hold, "--hold", "0-12").returncode, "require_tags": cli(untagged, "--require", "colorTags").returncode,
             "missing": cli(work / "nothing").returncode, "empty_folder": cli(pages).returncode, "bad_option": cli(d_base, "--loop", "forever").returncode}
    ok("exit_codes", codes == {"pass": 0, "fail": 1, "unknown": 2, "hold_declared": 0, "require_tags": 2, "missing": 3, "empty_folder": 3, "bad_option": 3}, codes)
    rejson = json.loads((OUT / "seam_jump.report.json").read_text(encoding="utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    ok("json_valid", set(rejson["checks"]) == set(L.CHECKS) and rejson["input"] == "seam_jump", f"{len(rejson['checks'])} checks, no NaN, input name without a path")

    # the pop-up film made by the neighbouring tool, if it is there: a real, non-looping film with a declared hold
    film = HERE.parent / "popup" / "out" / "lantern-rock.mp4"
    if film.exists():
        rep = reports["lantern_rock"] = L.check(film, dict(fps=24, frames=156, size=[1200, 800], holds=[[0, 10], [153, 155]]))
        bad = {k: v["detail"] for k, v in rep["checks"].items() if v["status"] == "FAIL"}
        (OUT / "lantern-rock.report.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
        ok("real_film", not bad and rep["verdict"] == "PASS", bad or f"verdict {rep['verdict']}; " + ", ".join(f"{k} {v['status']}" for k, v in rep["checks"].items() if v["status"] != "N/A"))

    sheet(work)
    shutil.rmtree(work, ignore_errors=True)
    result = {"pass": all(c["pass"] for c in checks), "checks": checks}
    (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(c['pass'] for c in checks)}/{len(checks)} checks pass")
    return 0 if result["pass"] else 1


def sheet(work):
    """One picture of what the gate looks at: the seam step, and matte edges on two backgrounds."""
    img = lambda d, i: np.asarray(Image.open(work / d / f"f{i:05d}.png").convert("RGBA")).astype(np.float32)  # noqa: E731
    W, pad = 1200, 24
    cv = Image.new("RGB", (W, 1010), "#f4f1ea")
    g = ImageDraw.Draw(cv)
    try:
        f1, f2 = ImageFont.truetype("georgia.ttf", 22), ImageFont.truetype("georgia.ttf", 15)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    ink, sub, bad, good = "#1c2233", "#5c6275", "#b3261e", "#1d6b45"
    g.text((pad, 16), "Loop seam: last frame, first frame, and the step between them", fill=ink, font=f1)
    y = 54
    cw = (W - 2 * pad - 3 * 16) // 4
    for row, (d, label, name) in enumerate((("seamless", "clean loop", "seamless"), ("seam_jump", "planted: 0.9 of a turn", "seam_jump"))):
        a, b = img(d, 39)[..., :3], img(d, 0)[..., :3]
        before = img(d, 38)[..., :3]
        ch = round(cw * F.H / F.W)
        for k, im in enumerate((a, b, np.clip(255 - 2.2 * np.abs(a - b), 0, 255), np.clip(255 - 2.2 * np.abs(a - before), 0, 255))):
            cv.paste(Image.fromarray(im.astype(np.uint8)).resize((cw, ch), Image.LANCZOS), (pad + k * (cw + 16), y))
        c = reports[name]["checks"]
        g.text((pad, y + ch + 6), f"{label}: seam {c['seam']['status']}, velocity {c['seamVelocity']['status']}", fill=good if c["seam"]["status"] == "PASS" else bad, font=f2)
        g.text((pad + 2 * (cw + 16), y + ch + 6), f"seam step {c['seam']['seam']:.2f}", fill=sub, font=f2)
        g.text((pad + 3 * (cw + 16), y + ch + 6), f"step before it {reports[name]['motion']['steps'][-1]:.2f}", fill=sub, font=f2)
        y += ch + 36
    y += 8
    g.text((pad, y), "Matte edges, 5x, on black and on white", fill=ink, font=f1)
    y += 38
    cols = (("alpha", "clean", "alpha_straight"), ("white_halo", "white halo", "white_halo"), ("dark_fringe", "dark fringe", "dark_fringe"), ("green_spill", "green spill", "green_spill"), ("premul", "premultiplied read as straight", "premultiplied_as_straight"))
    cw = (W - 2 * pad - 4 * 16) // 5
    for k, (d, label, name) in enumerate(cols):
        fr = img(d, 3) / 255
        ys, xs = np.nonzero((fr[..., 3] > 0.3) & (fr[..., 3] < 0.7))
        j = int(np.argmax(xs))
        cx, cy = int(xs[j]) - 12, int(ys[j])
        x0, y0 = max(0, cx - 22), max(0, cy - 18)
        crop = fr[y0:y0 + 36, x0:x0 + 44]
        for r, bg in enumerate((0.04, 0.97)):
            comp = crop[..., :3] * crop[..., 3:] + bg * (1 - crop[..., 3:])
            cv.paste(Image.fromarray((np.clip(comp, 0, 1) * 255).astype(np.uint8)).resize((cw, round(cw * 36 / 44)), Image.NEAREST), (pad + k * (cw + 16), y + r * (round(cw * 36 / 44) + 8)))
        bottom = y + 2 * (round(cw * 36 / 44) + 8)
        c = reports[name]["checks"]["alphaFringe"]
        g.text((pad + k * (cw + 16), bottom + 2), label, fill=ink, font=f2)
        g.text((pad + k * (cw + 16), bottom + 22), f"{c['status']}, drift {c.get('bleed', 0):.3f}", fill=good if c["status"] == "PASS" else bad, font=f2)
    cv = cv.crop((0, 0, W, bottom + 56))
    cv.save(OUT / "sheet.png", optimize=True)


if __name__ == "__main__":
    sys.exit(main())

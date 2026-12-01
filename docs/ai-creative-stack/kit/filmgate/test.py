#!/usr/bin/env python3
"""Test filmgate on films with known ground truth. Every planted defect names, in this file, the check that must catch it.

  python test.py [--starter <folder of the V16.1 package's examples/v16_1-direction>] [--only name,name] [--jobs 5]
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contract as C  # noqa: E402
import filmgate as G  # noqa: E402
import fixtures as F  # noqa: E402
import media as M  # noqa: E402
import picture as P  # noqa: E402
import sound as S  # noqa: E402

OUT = HERE / "out"
ed = F.edit


def film(d, frames=None, sound="base", name="film.mp4", **k):
    fr = frames if frames is not None else F.base()
    snd = F.base_sound(len(fr)) if isinstance(sound, str) else sound
    return F.encode(d / name, fr, snd, **k)


def plain(n, **over):
    """A contract with no sound, text or events, one shot."""
    c = F.contract(n, timing={}, audio=None, events=[], text=[], shots=[{"id": "A", "start": 0, "end": n, "subject": "hero"}])
    c.update(over)
    return c


# ------------------------------------------------------------------ planted defects: name -> (check that must report, status, checks that may fail with it, build)
PLANTED = {}


def plant(target, status="FAIL", also=(), name=None):
    def deco(fn):
        PLANTED[name or fn.__name__] = (target, status, tuple(also), fn)
        return fn
    return deco


ALL = tuple(G.CHECKS)


@plant("freezeFrame", also=("cadence", "freezeSubject", "eventPicture"))
def frozen_film(d):
    fr = F.base()
    fr[79:103] = [fr[78]] * 24
    return F.contract(), film(d, fr)


@plant("freezeFrame", also=("cadence", "freezeSubject", "eventPicture"))
def hold_declared_too_short(d):
    fr = F.base()
    fr[79:103] = [fr[78]] * 24
    return ed(F.contract(), lambda c: c["shots"][1].update(holds=[{"from": 78, "to": 84, "why": "a held look at the tide"}])), film(d, fr)


@plant("freezeSubject")
def actor_frozen_while_camera_pans(d):
    return F.contract(), film(d, F.base(pose_at=lambda f: 64 if 60 <= f < 120 else f, glue="world"))


@plant("freezeSubject")
def actor_frozen_nearer_than_background(d):
    return F.contract(), film(d, F.base(pose_at=lambda f: 64 if 60 <= f < 120 else f, glue="near"))


@plant("freezeSubject")
def actor_frozen_during_push_in(d):
    fr = F.base()
    fr[120:] = [F.base_frame(f, pose_at=lambda g: 128, glue="world") for f in range(120, 180)]
    return F.contract(), film(d, fr)


@plant("freezeSubject")
def actor_frozen_for_under_a_second(d):
    return F.contract(), film(d, F.base(pose_at=lambda f: 70 if 70 <= f < 98 else f, glue="world"))


@plant("freezeSubject")
def actor_frozen_under_flickering_light(d):
    fr = F.base(pose_at=lambda f: 20 if f < 60 else f, sway=1e9)
    for f in range(60):
        fr[f] = np.clip(fr[f] * (0.87 + 0.08 * (-1) ** f + 0.02 * math.sin(f * 1.3)), 0, 255).astype(np.uint8)
    return F.contract(), film(d, fr)


def no_mask(c):
    c["subjects"]["hero"].pop("mask")


@plant("freezeSubject", also=("subjectSize",))
def nothing_but_the_camera_moves_and_no_mask(d):
    s, fr = F.sets(), []
    rgb, a = F.hero(190, 0.3)
    for f in range(75):
        fr.append(F.paste(F.view(s[1], 60 + 4.0 * f, 140), rgb, a, 520 - 4.0 * f, 205))
    return ed(plain(75), no_mask), film(d, fr, None)


@plant("freezeSubject", "UNKNOWN")
def something_moves_and_no_mask(d):
    s, fr = F.sets(), []
    for f in range(75):
        rgb, a = F.hero(190, math.sin(f / 4))
        fr.append(F.paste(F.view(s[1], 60 + 4.0 * f, 140), rgb, a, 320, 205))
    return ed(plain(75), no_mask), film(d, fr, None)


def crate(mode, n=75):
    s, out = F.sets(), []
    for f in range(n):
        cam = 4.0 * f
        img = F.view(s[1], 60 + cam, 140)
        rgb, a = F.block(110, 110, 5)
        x = {"world": 500 - cam, "near": 540 - 1.4 * cam, "moves": 260 + 40 * math.sin(f / 8) + 0.6 * f}[mode]
        out.append(F.paste(img, rgb, a, x, 220))
    return out


def rigid(c):
    c["subjects"]["hero"]["kind"] = "rigid"
    c["shots"][0]["allow"] = {"outsideSafe": True, "why": "the crate is passed by the camera"}


@plant("freezeSubject")
def crate_fixed_to_the_set(d):
    return ed(plain(75), rigid), film(d, crate("world"), None)


@plant("freezeSubject", "UNKNOWN")
def crate_still_but_nearer(d):
    return ed(plain(75), rigid), film(d, crate("near"), None)


@plant("cuts")
def cut_one_frame_late(d):
    return F.contract(), film(d, F.base(cut1=61))


@plant("cuts")
def cut_one_frame_early(d):
    return F.contract(), film(d, F.base(cut2=119))


@plant("cuts")
def cut_missing(d):
    return ed(F.contract(), lambda c: c["shots"][1].update(camera="locked")), film(d, F.base(noCut=True))


@plant("cuts")
def cut_not_declared(d):
    return F.contract(), film(d, F.base(cut3=150))


@plant("cuts")
def dissolve_that_is_a_cut(d):
    return ed(F.contract(), lambda c: c["shots"][1].update(enter="dissolve", dissolve=10)), film(d)


@plant("coverage")
def coverage_gap(d):
    return ed(F.contract(), lambda c: c["shots"][0].update(end=55)), film(d)


@plant("coverage", also=("cuts",))
def coverage_overlap(d):
    return ed(F.contract(), lambda c: c["shots"][1].update(start=58)), film(d)


@plant("coverage")
def coverage_past_the_end(d):
    return ed(F.contract(), lambda c: c["shots"][2].update(end=181)), film(d)


@plant("eventPicture")
def ball_lands_three_frames_late(d):
    return F.contract(), film(d, F.base(ball={"hit": 18}))


@plant("eventPicture")
def ball_never_moves(d):
    return ed(F.contract(), lambda c: c["shots"][1].update(camera="locked")), film(d, F.base(ball={"stop": 0}))


@plant("eventSound")
def sound_two_frames_late(d):
    return F.contract(), film(d, sound=F.base_sound(shift={3: 2}))


@plant("eventSound")
def sound_one_frame_early(d):
    return F.contract(), film(d, sound=F.base_sound(shift={2: -1}))


@plant("eventSound")
def sound_missing(d):
    return F.contract(), film(d, sound=F.base_sound(drop=(4,)))


@plant("eventSound", also=("audioLength", "soundExtra"))  # the bed's own start is then an onset too
def whole_track_starts_late_in_the_container(d):
    return F.contract(), film(d, itsoffset=0.12)


@plant("soundExtra")
def sound_nobody_listed(d):
    return F.contract(), film(d, sound=F.base_sound(extra=(3.2,)))


@plant("eventSound", "UNKNOWN")
def dense_music_proves_nothing(d):
    x = F.music(6) + F.base_sound(bed=0.0, gain=0.4)
    c = ed(F.contract(), lambda c: c["audio"].update(loudness=None, truePeak=-1, bed="a busy tune by the test", unlisted="allow"))
    return c, film(d, sound=x)


@plant("eventList", also=("eventPicture", "eventSound", "soundExtra"))
def beats_rounded_step_by_step(d):
    def fn(c):
        c["timing"] = {"bpm": 110, "beat0": 15}
        for k, e in enumerate(c["events"]):
            e["frame"] = 15 + 16 * k  # 16.36 frames per beat, rounded at every step
    return ed(F.contract(), fn), film(d)


@plant("eventList")
def sample_index_off_by_one(d):
    return ed(F.contract(), lambda c: c["events"][1]["sound"].update(sample=(45 + 1) * 1600 + 1)), film(d)


@plant("eventList")
def events_out_of_order(d):
    return ed(F.contract(), lambda c: c["events"].reverse()), film(d)


@plant("eventList")
def event_that_drives_nothing(d):
    return ed(F.contract(), lambda c: c["events"].append({"id": "idle", "frame": 170})), film(d)


@plant("eventList", also=("eventSound", "soundExtra"))
def sound_offset_of_half_a_second(d):
    return ed(F.contract(), lambda c: c["events"][1]["sound"].update(offset=15)), film(d)


@plant("loudness")
def too_quiet(d):
    return F.contract(), film(d, sound=F.base_sound(bed=0.05, gain=0.2))


@plant("truePeak")
def peaks_too_high(d):
    return F.contract(), film(d, sound=F.base_sound(gain=0.72))


@plant("clipping", also=("truePeak", "loudness", "eventSound", "soundExtra"))
def clipped(d):
    return F.contract(), film(d, sound=np.clip(F.base_sound() * 5, -1, 1))


@plant("silence", also=("soundExtra", "loudness"))
def hole_in_the_sound(d):
    x = F.base_sound()
    t = np.arange(len(x)) / F.SR
    x *= (1 - np.clip((t - 2.7) / 0.1, 0, 1) * np.clip((3.5 - t) / 0.1, 0, 1))[:, None]
    return ed(F.contract(), lambda c: c["audio"].update(maxSilence=0.4)), film(d, sound=x)


@plant("balance", also=("loudness",))
def one_channel_dead(d):
    x = F.base_sound()
    x[:, 1] = 0
    return F.contract(), film(d, sound=x)


@plant("balance")
def channels_out_of_phase(d):
    x = F.base_sound()
    x[:, 1] *= -1
    return F.contract(), film(d, sound=x)


@plant("audioLength")
def sound_ends_early(d):
    x = F.base_sound()[:int(5.75 * F.SR)]
    x[-1440:] *= np.linspace(1, 0, 1440)[:, None]  # no click at the end
    return F.contract(), film(d, sound=x)


@plant("audioStream", also=("eventSound",))
def no_sound_at_all(d):
    return F.contract(), film(d, sound=None)


@plant("audioStream", also=("soundExtra",))
def sound_nobody_declared(d):
    def fn(c):
        c["audio"] = None
        for e in c["events"]:
            del e["sound"]
    return ed(F.contract(), fn), film(d)


@plant("container")
def tagged_25_fps(d):
    return F.contract(), film(d, tag_fps=25)


@plant("container")
def tagged_2997_fps(d):
    return F.contract(), film(d, tag_fps="30000/1001")


@plant("container", also=("coverage",))
def one_frame_short(d):
    return F.contract(), film(d, F.base()[:179], sound=F.base_sound(179))


@plant("container")
def duration_does_not_match_frames(d):
    return ed(F.contract(), lambda c: c["media"].update(duration="6.1")), film(d)


@plant("cadence")
def repeated_frames(d):
    fr = F.base()
    for f in (84, 90, 96):
        fr[f] = fr[f - 1]
    return F.contract(), film(d, fr)


@plant("faststart")
def index_at_the_end(d):
    return F.contract(), film(d, faststart=False)


@plant("decode", also=ALL)
def damaged_bytes(d):
    p = film(d)
    b = bytearray(p.read_bytes())
    kinds = {k: (o, n) for k, o, n in M.boxes(p)}
    o, n = kinds["mdat"]
    for i in range(o + n // 3, o + n // 3 + 4000):
        b[i] ^= 0x5A
    p.write_bytes(b)
    return F.contract(), p


@plant("colorTags")
def color_tags_missing(d):
    return F.contract(), film(d, tags=None)


@plant("colorTags", "UNKNOWN")
def color_tags_missing_and_not_asked_for(d):
    return ed(F.contract(), lambda c: c["media"].pop("color")), film(d, tags=None)


@plant("evidence")
def wrong_hash(d):
    return ed(F.contract(), lambda c: c.update(sha256="0" * 64)), film(d)


@plant("subjectSize")
def tiny_hero(d):
    return F.contract(), film(d, F.base(hero=62))


@plant("subjectSize", also=("freezeSubject",))
def hero_seen_through_two_slots(d):
    return F.contract(), film(d, F.base(pole=True))


@plant("subjectSize", "UNKNOWN", also=("freezeSubject",))
def hero_behind_a_fence(d):
    fr = F.base(hero=238)
    for f in range(180):
        for x in range(0, 520, 22):
            fr[f][60:350, x:x + 8] = (58, 60, 72)
    return F.contract(), film(d, fr)


@plant("subjectSize")
def minimum_quietly_lowered(d):
    return ed(F.contract(), lambda c: c["shots"][1].update(minWidth=10)), film(d)


@plant("subjectSize", "UNKNOWN")
def declared_box_is_not_a_measurement(d):
    return ed(F.contract(), lambda c: c["subjects"]["hero"].update(mask={"boxes": [[0, [160, 110, 190, 220]]]})), film(d)


@plant("framing")
def hero_cut_by_the_edge(d):
    return F.contract(), film(d, F.base(heroAt=lambda f, x, y: (x - 205, y) if f < 60 else (x, y)))


@plant("framing")
def hero_outside_the_safe_area(d):
    return F.contract(), film(d, F.base(heroAt=lambda f, x, y: (x, y + 38) if f < 60 else (x, y)))


@plant("framing")
def text_outside_the_safe_area(d):
    return ed(F.contract(), lambda c: c["text"][0].update(box=[4, 44, 250, 44])), film(d, F.base(title={"x": 9}))


@plant("wideExceptions")
def every_shot_is_wide(d):
    return ed(F.contract(), lambda c: [s.update(wide="Establish the harbor geography") for s in c["shots"]]), film(d)


@plant("wideExceptions")
def most_of_the_film_is_wide(d):
    return ed(F.contract(), lambda c: [s.update(wide="Establish the harbor geography") for s in c["shots"][:2]]), film(d)


@plant("wideExceptions")
def wide_for_no_reason(d):
    return ed(F.contract(), lambda c: c["shots"][0].update(wide=" . ")), film(d)


@plant("wideExceptions", also=("freezeSubject",))
def subject_left_out(d):
    return ed(F.contract(), lambda c: c["shots"][0].pop("subject")), film(d)


@plant("wideExceptions")
def floor_of_the_whole_film_lowered(d):
    return ed(F.contract(), lambda c: c.update(rules={"minSubjectWidth": 5})), film(d)


@plant("holdBudget")
def holds_cover_everything(d):
    return ed(F.contract(), lambda c: [s.update(holds=[{"from": s["start"], "to": s["end"], "why": "calm throughout the film"}]) for s in c["shots"]]), film(d)


@plant("holdBudget")
def hold_for_no_reason(d):
    return ed(F.contract(), lambda c: c["shots"][0].update(holds=[{"from": 10, "to": 30, "why": ""}])), film(d)


@plant("readingTime")
def text_too_brief(d):  # the contract says frames 6 to 54; the film shows it for 20 frames
    return F.contract(), film(d, F.base(title={"from": 20, "to": 40}))


@plant("textContrast")
def text_too_faint(d):
    return F.contract(), film(d, F.base(title={"color": (150, 152, 168)}))


@plant("textContrast")
def text_too_small(d):
    return F.contract(), film(d, F.base(title={"scale": 0.36, "thick": 1}))


@plant("textContrast", also=("readingTime",))
def text_not_there(d):
    c = ed(F.contract(), lambda c: c["text"][0].update(box=[330, 44, 120, 44]))
    fr = F.base(title={"to": 0})
    for f in range(60):
        fr[f][30:100, 320:470] = (96, 98, 116)
    return c, film(d, fr)


def loop_frames(jump=False):
    return [F.base_frame(f + (9 if jump and f >= 56 else 0), period=30, sway=30, title={"to": 0}, cut1=999, cut2=999) for f in range(60)]


def loop_contract():
    return plain(60, loop="seamless")


@plant("loopSeam", also=("cadence",))
def loop_jumps_at_the_seam(d):
    return loop_contract(), film(d, loop_frames(True), None)


# pages
def page_frames(d, page, n=90, size=(F.W, F.H)):
    """Frames of a page, captured through Chrome."""
    shots = d / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    job = {"root": str(page.parent), "file": page.name, "query": "", "size": list(size), "outDir": str(shots), "times": [{"t": f / F.FPS, "frame": f, "shot": True} for f in range(n)], "poses": {}}
    (d / "cap.json").write_text(json.dumps(job), encoding="utf-8")
    r = subprocess.run(["node", str(HERE / "pagecap.mjs"), str(d / "cap.json"), str(d / "cap-out.json")], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])
    import cv2
    out = [cv2.cvtColor(cv2.imread(str(shots / f"s{f:06d}.png")), cv2.COLOR_BGR2RGB) for f in range(n)]
    shutil.rmtree(shots)
    return out


def page_case(d, opts=None, page_opts=None, enc=None, **over):
    opts = opts or {}
    made = F.page(d / "made.html", **opts)
    fr = page_frames(d, made)
    p = F.encode(d / "film.mp4", fr, None, **(enc or {}))
    F.page(d / "page.html", **(opts if page_opts is None else page_opts))
    return F.page_contract(**over), p


@plant("pageMatch", also=())
def page_of_another_film(d):
    return page_case(d, page_opts={"size": 120, "x": 200})


@plant("pageMatch")
def page_two_frames_off(d):
    c, p = page_case(d)
    c["page"]["patch"] = [{"file": "page.html", "find": "window.seek = (t) => { last = t;", "replace": "window.seek = (t) => { t += 2 / 30; last = t;"}]
    return c, p


@plant("seek", also=("pageMatch",))
def page_with_chance_in_it(d):
    return page_case(d, page_opts={"random": True})


@plant("subjectSize", "UNKNOWN")
def mask_hook_that_draws_a_bigger_hero(d):
    return page_case(d, {"size": 90}, {"size": 90, "lie": 2.2})


@plant("subjectSize", "UNKNOWN")
def mask_hook_that_is_just_the_picture(d):
    c, p = page_case(d)
    c["page"]["patch"] = [{"file": "page.html", "find": "window.__bounds = ", "replace": "window.__mask = () => true; window.__bounds = "}]
    return c, p


@plant("subjectSize", "UNKNOWN")
def page_without_a_mask_hook(d):
    return page_case(d, {"noMask": True})


@plant("subjectSize", also=("freezeSubject",))
def page_hero_behind_a_wall(d):
    return page_case(d, {"wall": [300, 330]})


@plant("subjectSize", "UNKNOWN", name="bounds_alone_never_pass")
def bounds_alone(d):
    return page_case(d, subjects={"hero": {"kind": "character", "mask": {"bounds": "hero"}}})


@plant("subjectSize", name="bounds_too_small_still_fail")
def bounds_small(d):
    return page_case(d, {"size": 50}, subjects={"hero": {"kind": "character", "mask": {"bounds": "hero"}}})


@plant("freezeSubject")
def page_actor_frozen_under_camera(d):
    return page_case(d, {"frozen": True, "x": 400})


@plant("freezeSubject", name="page_actor_frozen_seen_by_pose_only")
def pose_only(d):  # a moving picture on the chest of a frozen body: pixels change, the pose does not
    return page_case(d, {"frozen": True, "x": 400, "screen": True})


@plant("freezeSubject")
def page_actor_frozen_masks_far_apart(d):
    c, p = page_case(d, {"frozen": True, "x": 400, "noPose": True})
    c["page"]["maskEvery"] = 10
    return c, p


@plant("colorTags")
def encoded_601_tagged_709(d):
    return page_case(d, enc={"matrix": "bt601"})


@plant("colorTags")
def encoded_709_untagged_small(d):
    return page_case(d, enc={"tags": None}, media={**F.contract(90)["media"], "color": None})


@plant("eventPicture")
def page_state_three_frames_late(d):
    return page_case(d, events=[{"id": "lamp", "frame": 27, "picture": {"kind": "state", "expr": "window.lampOn()"}}])


# people
def signed(d, p, **k):
    (d / "signoff.json").write_text(json.dumps({"film_sha256": F.sha(p), "person": "A. Viewer", "date": "2026-11-30", "watched_full_speed": True, "listened": True, "watched_phone_size": True, **k}), encoding="utf-8")
    return ed(F.contract(), lambda c: c.update(human={"signoff": "signoff.json"}))


@plant("humanWatch", "UNKNOWN")
def nobody_watched(d):
    return F.contract(), film(d)


@plant("humanWatch", "UNKNOWN")
def signed_for_another_file(d):
    p = film(d)
    return signed(d, p, film_sha256="1" * 64), p


@plant("humanPhone", "UNKNOWN")
def phone_size_not_mentioned(d):
    p = film(d)
    return signed(d, p, watched_phone_size=None), p


@plant("humanListen")
def listener_says_no(d):
    p = film(d)
    return signed(d, p, listened=False, remarks="the last click is harsh"), p


# ------------------------------------------------------------------ clean films that look suspicious: name -> (checks that must have passed, build)
CLEAN = {}


def good(*must):
    def deco(fn):
        CLEAN[fn.__name__] = (must, fn)
        return fn
    return deco


@good("container", "cuts", "freezeFrame", "freezeSubject", "subjectSize", "framing", "eventList", "eventPicture", "eventSound", "soundExtra", "loudness", "truePeak", "clipping", "silence", "balance", "readingTime", "textContrast", "colorTags", "cadence", "faststart", "decode")
def the_base_film(d):
    return F.contract(), film(d)


@good("freezeFrame", "freezeSubject", "holdBudget")
def an_intentional_hold(d):
    fr = F.base()
    fr[79:103] = [fr[78]] * 24

    def fn(c):
        c["shots"][1]["holds"] = [{"from": 78, "to": 103, "why": "she holds her breath before the wave"}]
        c["events"] = [e for e in c["events"] if e["frame"] not in (75, 105)]
        c["audio"]["unlisted"], c["audio"]["bed"] = "allow", "two clicks of the metronome during the hold"
    return ed(F.contract(), fn), film(d, fr)


@good("freezeSubject", "freezeFrame")
def an_actor_hold_under_a_pan(d):
    return ed(F.contract(), lambda c: c["shots"][1].update(holds=[{"from": 68, "to": 100, "who": "hero", "why": "she freezes when she hears the bell"}])), film(d, F.base(pose_at=lambda f: 70 if 70 <= f < 98 else f, glue="world"))


@good("cuts", "freezeFrame", "freezeSubject", "coverage")
def a_hard_cut_film(d):
    s, fr, shots = F.sets() + [F.world(31, (110, 96, 120)), F.world(47, (74, 82, 96))], [], []
    for k in range(9):
        shots.append({"id": f"C{k}", "start": 20 * k, "end": 20 * k + 20, "subject": "hero"})
        for f in range(20):
            img = F.view(s[k % 5], 100 + 130 * k + (1.5 * f if k % 2 else 0), 60 + 30 * k)
            rgb, a = F.hero(170, math.sin((f + 7 * k) / 3.2))
            fr.append(F.paste(img, rgb, a, 200 + 30 * (k % 5) + 2 * f, 200))
    return plain(180, shots=shots), film(d, fr, None)


@good("freezeFrame", "freezeSubject", "cadence", "cuts")
def a_slow_push_in(d):
    s, fr = F.sets(), []
    for f in range(90):
        z = 1.0 + 0.0009 * f
        img = F.view(s[2], 250 + 320 - 320 / z, 160 + 180 - 180 / z, z)
        rgb, a = F.hero(180, 0.55 * math.sin(f / 7))
        fr.append(F.paste(img, rgb, a, 300, 205))
    return plain(90), film(d, fr, None)


@good("freezeFrame", "cuts", "readingTime", "textContrast", "wideExceptions")
def a_still_title_card(d):
    card = np.zeros((F.H, F.W, 3), np.uint8) + np.uint8([24, 28, 44])
    card = F.words(card, "THE TIDE KEEPS TIME", 130, 190, 1.0)
    fr = [card] * 72 + F.base()[60:180]
    c = plain(192, shots=[{"id": "T", "start": 0, "end": 72, "noSubject": "a title card with words only", "holds": [{"from": 0, "to": 72, "why": "a still title card, read in silence"}]},
                          {"id": "B", "start": 72, "end": 132, "subject": "hero"}, {"id": "C", "start": 132, "end": 192, "subject": "hero"}],
              text=[{"id": "card", "words": "THE TIDE KEEPS TIME", "from": 0, "to": 72, "box": [124, 160, 400, 44]}])
    return c, film(d, fr, None)


@good("cuts", "freezeFrame", "freezeSubject")
def a_whip_pan(d):
    s, fr, x = F.sets(), [], 60.0
    for f in range(90):
        v = 1.0 + 88 * math.exp(-((f - 45) / 4.0) ** 2)
        x += v
        img = F.view(s[0], x, 150, 1.0, int(min(61, v)))
        rgb, a = F.hero(180, math.sin(f / 4.2))
        fr.append(F.paste(img, rgb, a, 320, 205))
    return plain(90), film(d, fr, None)


@good("cuts", "freezeFrame", "freezeSubject", "cadence")
def a_strobing_light(d):
    fr = F.base(title={"to": 0})[:60]
    for f in range(20, 50):
        fr[f] = np.clip(fr[f] * (1.0 if (f // 3) % 2 else 0.72), 0, 255).astype(np.uint8)
    return plain(60), film(d, fr, None)


@good("cuts", "freezeFrame")
def two_white_flashes(d):
    fr = F.base(60, title={"to": 0})
    for f in range(44):
        img = F.view(F.sets()[2], 250 + 1.2 * f, 160)
        fr.append(np.clip(img * 0.15 + 216, 0, 255).astype(np.uint8) if f in (22, 23, 35) else img)
    return plain(104, shots=[{"id": "A", "start": 0, "end": 60, "subject": "hero"}, {"id": "B", "start": 60, "end": 104, "noSubject": "lightning over the empty harbor"}]), film(d, fr, None)


@good("eventSound")
def music_with_many_onsets(d):
    x = F.music(6)
    for f in F.HITS:
        F.click(x, (f + 1) * 1600, 0.4, f=9000)

    def fn(c):
        c["audio"].update(loudness=None, truePeak=-1, bed="a busy tune below two kilohertz", unlisted="allow")
        for e in c["events"]:
            e["sound"]["band"] = [7000, 12000]
    return ed(F.contract(), fn), film(d, sound=x)


@good("loopSeam", "cadence")
def a_seamless_loop(d):
    return loop_contract(), film(d, loop_frames(), None)


@good("container", "eventList", "eventSound", "eventPicture")
def sixty_fps_at_128_bpm(d):  # 28.125 frames per beat
    n, hits = 180, [round(28.125 * k + 15) for k in range(6)]
    s, fr = F.sets(), []
    for f in range(n):
        img = F.view(s[0], 120, 150)
        rgb, a = F.hero(180, math.sin(f / 8))
        F.paste(img, rgb, a, 260, 210)
        k = max([h for h in hits if h <= f], default=hits[0] - 28)
        nxt = min([h for h in hits if h > f], default=k + 28)
        y = F.FLOOR - 14 - 90 * math.sin(math.pi * (f - k) / (nxt - k))
        import cv2
        cv2.circle(img, (F.BALL_X * 8, int(y * 8)), 14 * 8, (236, 120, 40), -1, cv2.LINE_AA, 3)
        fr.append(img)
    x = F.tone(F.empty(3), amp=0.158)
    for h in hits:
        F.click(x, (h + 1) * 800, 0.42)
    c = plain(n, timing={"bpm": 128, "beat0": 15}, audio={"codec": "aac", "rate": 48000, "channels": 2, "loudness": [-16, 1.5], "truePeak": -3},
              events=[{"id": f"b{k}", "beat": k, "frame": h, "picture": {"kind": "hit", "box": F.BALL_BOX, "tolerance": 1}, "sound": {"offset": 1, "sample": (h + 1) * 800}} for k, h in enumerate(hits)])
    c["media"]["fps"] = "60"
    return c, film(d, fr, x, fps=60)


@good("container", "cuts")
def a_2398_fps_film(d):
    c = ed(F.contract(fps="24000/1001"), lambda c: c.update(events=[], audio=None, timing={}, text=[]))
    return c, film(d, F.base(title={"to": 0}), None, fps="24000/1001")


@good("cuts")
def a_dissolve(d):
    a, b = F.base(90), [F.base_frame(f, title={"to": 0}) for f in range(90, 180)]
    import cv2
    s = F.sets()
    out = []
    for f in range(90):
        x = F.base_frame(f, title={"to": 0}, cut1=999, cut2=999)
        img = F.view(s[2], 250, 160)
        rgb, al = F.hero(180, math.sin(f / 5))
        y = F.paste(img, rgb, al, 250 + 12 * math.sin(f / 9), 215)
        k = np.clip((f - 40) / 12, 0, 1)
        out.append(cv2.addWeighted(x, 1 - k, y, k, 0))
    del a, b
    return plain(90, shots=[{"id": "A", "start": 0, "end": 40, "subject": "hero"}, {"id": "B", "start": 40, "end": 90, "enter": "dissolve", "dissolve": 12, "subject": "hero"}]), film(d, out, None)


@good("freezeFrame", "freezeSubject", "subjectSize")
def a_small_hero_on_a_plain_set(d):  # about the size the rule asks for, so whole-frame numbers call it frozen
    fr = []
    for f in range(90):
        img = np.zeros((F.H, F.W, 3), np.uint8) + np.uint8([120, 122, 130])
        rgb, a = F.hero(112, 0.2 + 0.8 * abs((f / 11) % 2 - 1))
        fr.append(F.paste(img, rgb, a, 320, 190))
    return plain(90), film(d, fr, None)


@good("wideExceptions", "subjectSize")
def one_honest_wide(d):
    fr = F.base()
    fr[:60] = F.base(60, hero=70)
    return ed(F.contract(), lambda c: c["shots"][0].update(wide="Shows the whole harbor before we come close")), film(d, fr)


@good("framing")
def a_clipped_close_up_on_purpose(d):
    fr = F.base()
    fr[120:] = [F.base_frame(f, hero=330, heroAt=lambda g, x, y: (x, y + 40)) for f in range(120, 180)]
    return ed(F.contract(), lambda c: c["shots"][2].update(allow={"clip": ["bottom", "top", "left"], "outsideSafe": True, "why": "a close-up of the face and shoulders"})), film(d, fr)


@good("freezeSubject")
def a_crate_that_moves_under_a_pan(d):
    return ed(plain(75), rigid), film(d, crate("moves"), None)


@good("pageMatch", "seek", "subjectSize", "freezeSubject", "colorTags", "eventPicture", "framing")
def a_page_and_its_film(d):
    return page_case(d, events=[{"id": "lamp", "frame": 30, "picture": {"kind": "state", "expr": "window.lampOn()"}}])


@good("humanWatch", "humanListen", "humanPhone")
def a_signed_film(d):
    p = film(d)
    return signed(d, p), p


# ------------------------------------------------------------------ run one case in a worker
def run_case(name, kind, work):
    d = Path(work) / name
    d.mkdir(parents=True, exist_ok=True)
    t = time.time()
    try:
        c, p = (PLANTED[name][3] if kind == "planted" else CLEAN[name][1])(d)
        (d / "contract.json").write_text(json.dumps(c), encoding="utf-8")
        rep, _ = G.check(d / "contract.json", p)
        return name, rep, None, time.time() - t
    except Exception:
        return name, None, traceback.format_exc()[-600:], time.time() - t


# ------------------------------------------------------------------ truth tests
checks = []


def ok(name, cond, detail):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    print(f"{'PASS' if cond else 'FAIL'}  {name}: {str(detail)[:220]}", flush=True)


def truths(work):
    d = Path(work) / "truth"
    d.mkdir(parents=True, exist_ok=True)
    # beats: exact arithmetic against Python integers worked by hand
    want = [(2 * (k * 60 * 30000 * 1) + 110 * 1001) // (2 * 110 * 1001) for k in range(400)]
    got = [C.beat_frame(Fraction(k), Fraction(110), Fraction(30000, 1001)) for k in range(400)]
    drift = [round(60 * 30000 / 1001 / 110) * k for k in range(400)]
    ok("truth_beats", got == want and abs(drift[399] - want[399]) > 100, f"400 beats at 110 BPM and 29.97 fps equal integer arithmetic; adding rounded steps would be {abs(drift[399] - want[399])} frames off by then")
    ok("truth_sample", C.sample_at(61, Fraction(60), 48000) == 48800 and C.sample_at(1, Fraction(24000, 1001), 48000) == 2002, "frame 61 at 60 fps is sample 48800; frame 1 at 23.976 is 2002")
    # the catalogue's own director contract becomes a contract filmgate accepts, with the template's samples agreeing with exact arithmetic
    tpl = HERE.parent.parent / "templates" / "director-contract.json"
    if tpl.is_file():
        c = C.load(G.adopt(tpl))
        p = C.coverage(c, c["n"]) + C.event_list(c, c["n"], 48000)
        tick = next(e for e in c["events"] if e["id"] == "e-tick")
        ok("truth_adopts_the_template", not p and len(c["shots"]) == 3 and tick["sampleExact"] == (330 + 1) * 800, p or f"templates/director-contract.json: {len(c['shots'])} shots, {len(c['events'])} events, coverage, beats and samples consistent; the tick one frame late is sample {tick['sampleExact']}")
    # the three real contracts are well formed
    rows = []
    for f in sorted((HERE / "contracts").glob("*.json")):
        c = C.load(f)
        want = [c["base"] / c["page"]["inject"], c["base"] / c["page"]["file"], c["base"] / c["film"]]
        rows.append((f.stem, all(x.is_file() for x in want), C.coverage(c, c["n"]) + C.event_list(c, c["n"], 48000)))
    ok("truth_real_contracts_load", len(rows) == 3 and all(a and not b for _, a, b in rows), rows)
    # meters
    t = np.arange(F.SR * 4) / F.SR
    for amp in (0.1, 0.5):
        x = np.repeat((amp * np.sin(2 * np.pi * 997 * t))[:, None], 2, 1)
        F.wav(d / "s.wav", x)
        a, b, w = S.loudness(x, F.SR)["integrated"], M.ebur128(d / "s.wav")["integrated"], 20 * math.log10(amp)
        ok(f"truth_loudness_{amp}", abs(a - w) < 0.1 and abs(b - w) < 0.15, f"997 Hz stereo sine of amplitude {amp} is {w:.2f} LUFS by definition; ours {a:.2f}, ffmpeg {b:.1f}")
    # a quarter-rate sine sampled at 45 degrees: sample peak 3.01 dB under the true peak
    k = np.arange(F.SR)
    y = (0.6 * np.sin(2 * np.pi * 0.25 * k + math.pi / 4))[:, None]
    e = np.clip(np.minimum(k, k[::-1]) / 2000, 0, 1)[:, None]
    tp = S.true_peak(y * e)
    ok("truth_true_peak", abs(tp - 20 * math.log10(0.6)) < 0.1 and abs(20 * math.log10(np.abs(y * e).max()) - (20 * math.log10(0.6) - 3.01)) < 0.02, f"true peak {tp:.2f} dBTP, closed form {20 * math.log10(0.6):.2f}; the samples alone read 3.01 dB lower")
    # onsets through AAC: clicks, struck bells, low thumps and noise bursts over a noise bed, at chosen samples
    r = np.random.default_rng(4)
    at = sorted(int(v) for v in np.cumsum(r.integers(20000, 30000, 24)))
    x = F.empty(at[-1] / F.SR + 1.5)
    x += r.standard_normal(x.shape) * 0.004
    kinds = ["click", "bell", "thump", "burst"]
    for i, s in enumerate(at):
        F.strike(x, s, kinds[i % 4], r)
    p = F.encode(d / "on.mp4", [np.zeros((64, 64, 3), np.uint8)] * int(len(x) / F.SR * 30), x)
    z, rate = M.audio(p, M.probe(p)["audio"][0])
    on = S.onsets(z, rate)
    err = {k: max(min(abs(o["t"] - s / F.SR) for o in on) for i, s in enumerate(at) if kinds[i % 4] == k) * 1000 for k in kinds}
    extra = [o for o in on if o["t"] > 0.03 and min(abs(o["t"] - s / F.SR) for s in at) > 0.03 and o["score"] >= 3 and o["rise"] >= 10]
    ok("truth_onsets", max(err.values()) < 6 and not extra, f"{len(at)} sounds at known samples read back after AAC; worst error " + ", ".join(f"{k} {v:.1f} ms" for k, v in err.items()) + f"; {len(extra)} false")
    # visible size
    m = np.zeros((360, 640), bool)
    m[100:220, 200:350] = True
    a = P.measure(m)
    m2 = m.copy()
    m2[:, 206:344] = False
    b = P.measure(m2)
    ok("truth_visible_width", a["width"] == 150 and a["box"][2] == 150 and b["width"] == 12 and b["box"][2] == 150, f"a 150 px block reads {a['width']}; two 6 px slivers of it read {b['width']} although their box is {b['box'][2]}")
    rows = []
    for w in (40, 57, 120, 211):
        fr = []
        for f in range(24):
            img = F.view(F.sets()[0], 120, 150)
            rgb, al = F.block(w, 100, f)
            fr.append(F.paste(img, rgb, al, 300, 190))
        p = F.encode(d / f"b{w}.mp4", fr, None)
        flm = P.Film(M.frames(p, (F.W, F.H)), (F.W, F.H), 30, 24, {"hero": (F.GREEN, 30)})
        rows.append((w, float(np.median([flm.full_boxes["hero"][i]["width"] for i in range(24)]))))
    ok("truth_width_after_encode", all(abs(a - b) <= 2 for a, b in rows), "drawn and measured after H.264: " + ", ".join(f"{a} and {b:.0f} px" for a, b in rows))
    # camera speed and freezedetect spans
    p = film(d, sound=None)
    flm = P.Film(M.frames(p, (F.W, F.H)), (F.W, F.H), 30, 180)
    cuts, zone, _ = P.find_cuts(flm, [60, 120])
    cam = P.Camera(flm, cuts)
    sp = float(np.median([cam.over(i - 1, i)[0, 2] for i in range(62, 118) if cam.known[i]])) * F.W / P.LOW_W
    ok("truth_camera", abs(sp + 4.0) < 0.15 and cuts == [60, 120], f"pan drawn at 4.00 px per frame, measured {-sp:.2f}; cuts found at {cuts}")
    fr = F.base()
    fr[79:103] = [fr[78]] * 24
    p = film(d, fr, None, name="fz.mp4")
    ff = M.freezedetect(p, -60, 0.5, 30)
    flm = P.Film(M.frames(p, (F.W, F.H)), (F.W, F.H), 30, 180)
    own = P.still_spans(flm, 0.5)
    ok("truth_freeze_span", any(abs(a - 78) <= 1 and abs(b - 103) <= 1 for a, b in own) and any(abs(a - 78) <= 1 and abs(b - 103) <= 1 for a, b in ff), f"frames 78 to 102 show one picture; freezedetect {ff}, ours {own}")
    # where picture events of each kind really are
    fr, s0 = [], F.sets()[0]
    for f in range(100):
        img = F.view(s0, 120, 150)
        x = 120 + (0 if f <= 20 else 200 if f >= 40 else 200 * (f - 20) / 20)  # moves in steps 21 to 40
        y = 100 + (0 if f < 60 else 3.0 * (f - 60) if f <= 70 else 30 - 3.0 * (f - 70) if f <= 80 else 0)  # turns back at 70
        rgb, al = F.block(60, 60, 0)
        F.paste(img, rgb, al, x, y)
        fr.append(np.clip(img * (1.25 if f >= 90 else 1), 0, 255).astype(np.uint8))
    p = F.encode(d / "ev.mp4", fr, None)
    flm = P.Film(M.frames(p, (F.W, F.H)), (F.W, F.H), 30, 100)
    got = {}
    for kind, f in (("start", 23), ("stop", 38), ("hit", 68), ("light", 88)):
        Mx, V, L = P.region_signal(flm, f - 12, f + 12)
        got[kind] = P.locate(kind, f, Mx, V, L, 9)[0]
    Mx, V, L = P.region_signal(flm, 40, 58)
    ok("truth_event_kinds", got == {"start": 21, "stop": 40, "hit": 70, "light": 90} and P.locate("start", 50, Mx, V, L, 7)[0] is None, f"drawn at start 21, stop 40, turn 70, light 90; asked 2 frames off, found {got}; nothing found where nothing moves")
    # WCAG
    img = np.zeros((40, 200, 3), np.uint8)
    img[10:30, 20:26] = 255
    mk = np.zeros((40, 200), bool)
    mk[11:29, 21:25] = True
    ok("truth_contrast", abs(P.ink_ratio(img, mk, 1) - 21.0) < 0.01, f"white on black reads {P.ink_ratio(img, mk, 1):.2f} to 1, 21 by definition")


def command_line(work):
    d = Path(work) / "cli"
    d.mkdir(parents=True, exist_ok=True)
    p = film(d)

    def cli(*a):
        r = subprocess.run([sys.executable, str(HERE / "filmgate.py"), *map(str, a)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, r.stdout + r.stderr
    (d / "c.json").write_text(json.dumps(F.contract()), encoding="utf-8")
    (d / "signed.json").write_text(json.dumps(signed(d, p)), encoding="utf-8")
    rc2, _ = cli("check", d / "c.json", "--film", p, "--json", d / "r.json")
    rc0, _ = cli("check", d / "signed.json", "--film", p)
    rcm, _ = cli("check", d / "c.json", "--film", p, "--measured-only")
    ok("exit_codes_0_and_2", (rc0, rc2, rcm) == (0, 2, 0), f"signed and clean {rc0}, unsigned {rc2}, unsigned with --measured-only {rcm}")
    rep = json.loads((d / "r.json").read_text(encoding="utf-8"))
    ok("report_is_bound", rep["film"]["sha256"] == F.sha(p) and rep["verdict"] == "UNKNOWN" and rep["measured"] == "PASS", f"report names the film's own SHA-256 and says measured {rep['measured']}, verdict {rep['verdict']}")
    late = film(d, sound=F.base_sound(shift={3: 2}), name="late.mp4")
    rc1, _ = cli("check", d / "c.json", "--film", late)
    v0, _ = cli("verify", d / "r.json", p)
    v1, _ = cli("verify", d / "r.json", late)
    ok("exit_code_1_and_verify", (rc1, v0, v1) == (1, 0, 1), f"late sound {rc1}; verify own film {v0}, another film {v1}")
    bad = {"unknown key": ed(F.contract(), lambda c: c.update(evnts=[])), "float fps": ed(F.contract(), lambda c: c["media"].update(fps=29.97)), "float bpm": ed(F.contract(), lambda c: c["timing"].update(bpm=119.5)),
           "no shots": ed(F.contract(), lambda c: c.update(shots=[])), "events null": ed(F.contract(), lambda c: c.update(events=None)), "boolean frame": ed(F.contract(), lambda c: c["shots"][0].update(end=True)),
           "undeclared subject": ed(F.contract(), lambda c: c["shots"][0].update(subject="villain")), "music with no bed": ed(F.contract(), lambda c: c["audio"].update(unlisted="allow"))}
    codes = {}
    for k, c in bad.items():
        (d / "bad.json").write_text(json.dumps(c), encoding="utf-8")
        codes[k] = cli("check", d / "bad.json", "--film", p)[0]
    (d / "text.mp4").write_text("not a film", encoding="utf-8")
    codes["not a film"] = cli("check", d / "c.json", "--film", d / "text.mp4")[0]
    codes["no film"] = cli("check", d / "c.json", "--film", d / "absent.mp4")[0]
    ok("exit_code_3", set(codes.values()) == {3}, f"bad input: {codes}")
    # compare
    rep, _, _ = G.compare(d / "c.json", p, late)
    moved = rep["sound"]["onsetsGone"], rep["sound"]["onsetsNew"]
    ok("compare_worse", rep["verdict"] == "WORSE" and rep["worse"] == ["eventSound"] and len(moved[0]) == 1 and abs(moved[1][0] - moved[0][0] - 2 / 30) < 0.005, f"{rep['verdict']}: {rep['worse']}; one onset moved by {1000 * (moved[1][0] - moved[0][0]):.1f} ms (2 frames are 66.7)")
    rep, _, _ = G.compare(d / "c.json", late, p)
    same, _, _ = G.compare(d / "c.json", p, p)
    fr = F.base()
    for f in range(130, 140):
        fr[f][100:200, 400:500] = 30
    alt = film(d, fr, name="alt.mp4")
    pic, _, _ = G.compare(d / "c.json", p, alt)
    ok("compare_better_same_and_where", rep["verdict"] == "BETTER" and same["verdict"] == "SAME" and same["identical"] and pic["picture"]["changedSpans"] == [[130, 140]], f"{rep['verdict']}, {same['verdict']}; a patch drawn on frames 130 to 139 found at {pic['picture']['changedSpans']}")


# ------------------------------------------------------------------ the package's own validator: what it accepts, decided before running it
# name -> (manifest edit, film options, the filmgate check that must refuse it)
STARTER = {
    "reported width 190, hero 45 px wide on film": ("subjectSize", lambda m: None, {"hero": 62}),
    "every shot carries a wide reason": ("wideExceptions", lambda m: [s.update(wide_exception_reason="geography of the place") for s in m["shots"]], {}),
    "wide reason is one space": ("wideExceptions", lambda m: m["shots"][0].update(wide_exception_reason=" "), {}),
    "required width lowered to 1 px": ("subjectSize", lambda m: m["shots"][1].update(required_width_px=1, reported_min_width_px=1), {"hero": 62}),
    "required width 5000 px, reported 6000": ("subjectSize", lambda m: m["shots"][1].update(required_width_px=5000, reported_min_width_px=6000), {}),
    "film is 30 fps, manifest says 60": ("container", lambda m: m.update(fps=60), {}),
    "film is one frame short": ("container", lambda m: None, {"n": 179}),
    "picture cuts one frame late": ("cuts", lambda m: None, {"cut1": 61}),
    "cut that no shot declares": ("cuts", lambda m: None, {"cut3": 150}),
    "film frozen for 0.8 s": ("freezeFrame", lambda m: None, {"freeze": True}),
    "actor frozen under a pan": ("freezeSubject", lambda m: None, {"pose_at": "B", "glue": "world"}),
    "sound two frames late": ("eventSound", lambda m: None, {"sound": {"shift": {3: 2}}}),
    "sound missing": ("eventSound", lambda m: None, {"sound": {"drop": (4,)}}),
    "sound nobody listed": ("soundExtra", lambda m: None, {"sound": {"extra": (3.2,)}}),
    "audio frame 40 frames before its picture": ("eventList", lambda m: m["events"][2].update(audio_frame=35), {}),
    "no events, film full of sounds": ("soundExtra", lambda m: m.update(events=[]), {}),
    "evidence_status claims a finished review": ("humanWatch", lambda m: m.update(evidence_status="measured, watched and approved"), {}),
}
# and inputs on which it should answer but does not: decided beforehand to crash or to accept
STARTER_SHAPES = {"misspelled key evnts": ("accepts", lambda m: {**m, "evnts": m.pop("events")}), "events is null": ("crashes", lambda m: {**m, "events": None}), "manifest is a list": ("crashes", lambda m: [m]), "shot is a string": ("crashes", lambda m: {**m, "shots": ["all"]})}


def starter_manifest():
    return {"fps": 30, "frames": 180, "events": [{"id": f"hit{k + 1}", "frame": f, "audio_frame": f + 1} for k, f in enumerate(F.HITS)],
            "shots": [{"start": 60 * k, "end_exclusive": 60 * k + 60, "required_width_px": 60, "reported_min_width_px": 190} for k in range(3)]}


def starter_case(name, work, folder):
    d = Path(work) / ("starter-" + "".join(ch if ch.isalnum() else "-" for ch in name)[:50])
    d.mkdir(parents=True, exist_ok=True)
    target, fn, o = STARTER[name]
    o = dict(o)
    m = starter_manifest()
    fn(m)
    n, snd, freeze = o.pop("n", 180), o.pop("sound", {}), o.pop("freeze", False)
    if o.get("pose_at") == "B":
        o["pose_at"] = lambda f: 64 if 60 <= f < 120 else f
    fr = F.base(n, title={"to": 0}, **o)
    if freeze:
        fr[79:103] = [fr[78]] * 24
    p = F.encode(d / "film.mp4", fr, F.base_sound(n, **snd))
    code = "import json,sys\nsys.path.insert(0, sys.argv[1])\nfrom validate import validate\nprint(json.dumps(validate(json.load(open(sys.argv[2], encoding='utf-8')))))"
    (d / "timing.json").write_text(json.dumps(m), encoding="utf-8")
    r = subprocess.run([sys.executable, "-B", "-c", code, str(folder), str(d / "timing.json")], capture_output=True, text=True)
    accepted = r.returncode == 0 and r.stdout.strip() == "[]"
    c = G.adopt(d / "timing.json", p)
    c["subjects"]["hero"]["mask"] = {"chroma": list(F.GREEN), "tolerance": 30}
    if c["audio"] is None:
        c["audio"] = {"loudness": None, "truePeak": None}
    (d / "contract.json").write_text(json.dumps(c), encoding="utf-8")
    rep, _ = G.check(d / "contract.json", p)
    return name, target, accepted, r.stdout.strip() or r.stderr.strip()[-120:], rep["checks"][target]


def starter_case_safe(name, work, folder):
    try:
        return starter_case(name, work, folder)
    except Exception:
        return name, STARTER[name][0], None, traceback.format_exc()[-300:], {"status": "ERROR", "detail": ""}


def starter_shapes(work, folder):
    out = {}
    for name, (want, fn) in STARTER_SHAPES.items():
        m = fn(starter_manifest())
        p = Path(work) / "shape.json"
        p.write_text(json.dumps(m), encoding="utf-8")
        code = "import json,sys\nsys.path.insert(0, sys.argv[1])\nfrom validate import validate\nprint(json.dumps(validate(json.load(open(sys.argv[2], encoding='utf-8')))))"
        r = subprocess.run([sys.executable, "-B", "-c", code, str(folder), str(p)], capture_output=True, text=True)
        got = "crashes" if r.returncode else "accepts" if r.stdout.strip() == "[]" else "rejects"
        out[name] = (want, got, (r.stdout.strip() or r.stderr.strip().splitlines()[-1])[:90])
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--starter", default=os.environ.get("V16_DIRECTION"))
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--keep", help="keep films and reports in this folder")
    a = ap.parse_args()
    t0 = time.time()
    work = Path(a.keep) if a.keep else Path(tempfile.mkdtemp(prefix="filmgate-test-"))
    work.mkdir(parents=True, exist_ok=True)
    only = set(a.only.split(",")) if a.only else None
    if not only or "truths" in only:
        truths(work)
    not_run, reports = [], {}
    jobs = [(k, "planted") for k in PLANTED] + [(k, "clean") for k in CLEAN]
    if only:
        jobs = [j for j in jobs if j[0] in only]
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(run_case, n, k, str(work)) for n, k in jobs]
        st = [ex.submit(starter_case_safe, n, str(work), a.starter) for n in STARTER] if a.starter and (not only or "starter" in only) else []
        for (name, kind), f in zip(jobs, futs):
            _, rep, err, secs = f.result()
            if rep is None:
                ok(f"{kind}_{name}", False, f"crashed: {err}")
                continue
            reports[name] = rep
            s = {k: v["status"] for k, v in rep["checks"].items()}
            if kind == "planted":
                target, want, also, _ = PLANTED[name]
                other = [k for k, v in s.items() if v == "FAIL" and k != target and k not in also]
                ok(f"planted_{name}", s[target] == want and not other, f"{target} {s[target]}: {rep['checks'][target]['detail'][:170]}" + (f"; unexpected {other}: {rep['checks'][other[0]]['detail'][:120]}" if other else ""))
            else:
                must, _ = CLEAN[name]
                flagged = [f"{k} {v}: {rep['checks'][k]['detail'][:130]}" for k, v in s.items() if v in ("FAIL", "UNKNOWN") and (k not in G.HUMAN or k in must)]
                ran = [k for k in must if s[k] == "PASS"]
                ok(f"clean_{name}", not flagged and len(ran) == len(must), flagged or (f"{sum(v == 'PASS' for v in s.values())} PASS, {sum(v == 'N/A' for v in s.values())} N/A" if len(ran) == len(must) else f"did not run: {set(must) - set(ran)}"))
        star = [f.result() for f in st]
    if star:
        for name, target, accepted, said, c in star:
            want = "UNKNOWN" if target == "humanWatch" else "FAIL"
            ok(f"starter_{name.replace(' ', '_')}", accepted is True and c["status"] == want, f"validate.py {'accepts' if accepted else 'says ' + said}; filmgate {target} {c['status']}: {c['detail'][:130]}")
        for name, (want, got, said) in starter_shapes(work, a.starter).items():
            ok(f"starter_shape_{name.replace(' ', '_')}", want == got, f"validate.py {got}: {said}")
    elif not only:
        not_run.append("the V16.1 package's validate.py: pass --starter or set V16_DIRECTION")
    if not only or "cli" in only:
        command_line(work)
    passed = all(c["pass"] for c in checks) and bool(checks)
    if not only:
        OUT.mkdir(exist_ok=True)
        n_pl = sum(c["name"].startswith("planted_") for c in checks)
        n_cl = sum(c["name"].startswith("clean_") for c in checks)
        (OUT / "result.json").write_text(json.dumps({"pass": passed, "seconds": round(time.time() - t0), "planted": n_pl, "clean": n_cl, "not_run": not_run, "checks": checks}, indent=1) + "\n", encoding="utf-8", newline="\n")
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    else:
        (work / "reports.json").write_text(json.dumps(reports), encoding="utf-8")
    print(f"{'PASS' if passed else 'FAIL'}  {sum(c['pass'] for c in checks)} of {len(checks)} in {time.time() - t0:.0f} s")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

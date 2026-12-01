#!/usr/bin/env python3
"""Derive expected.json from the contract in closed form, with exact fractions.

  python derive.py            write expected.json
  python derive.py --check    recompute, compare with the file, and cross-check the closed form against a brute-force simulation

No door code is used or imported. Each scenario's motion is written below as a short list of segments worked out by hand
from the contract's rules: a full opening takes T = 6/5 s, progress p is linear in time, the angle is 90(3p^2 - 2p^3),
an obstacle at p = 1/4 or 3/4 is 14.0625 or 75.9375 degrees, and a reversal starts from the current p.
The simulation in --check is a second derivation from the rules alone. It steps at 1/7200 s and shares no code with the first.
"""
import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
T = F(6, 5)
END = F(10 ** 6)
HALF = F(1, 2)


def S(a, b):
    return F(a, b)


# (start, end, progress at start, direction). A sample exactly at a boundary belongs to the earlier segment.
MOTION = {
    "open_once": [(0, HALF, 0, 0), (HALF, S(17, 10), 0, 1), (S(17, 10), END, 1, 0)],
    "toggle_cycle": [(0, HALF, 0, 0), (HALF, S(17, 10), 0, 1), (S(17, 10), S(23, 10), 1, 0), (S(23, 10), S(35, 10), 1, -1), (S(35, 10), END, 0, 0)],
    "press_while_opening": [(0, HALF, 0, 0), (HALF, S(14, 10), 0, 1), (S(14, 10), S(23, 10), S(3, 4), -1), (S(23, 10), END, 0, 0)],
    "press_while_closing": [(0, HALF, 0, 0), (HALF, S(17, 10), 0, 1), (S(17, 10), 2, 1, 0), (2, S(26, 10), 1, -1), (S(26, 10), S(32, 10), HALF, 1), (S(32, 10), END, 1, 0)],
    "blocked_closing": [(0, HALF, 0, 0), (HALF, S(17, 10), 0, 1), (S(17, 10), 2, 1, 0), (2, S(29, 10), 1, -1), (S(29, 10), S(38, 10), S(1, 4), 1), (S(38, 10), END, 1, 0)],
    "blocked_opening": [(0, HALF, 0, 0), (HALF, S(14, 10), 0, 1), (S(14, 10), S(23, 10), S(3, 4), -1), (S(23, 10), END, 0, 0)],
    "reset_while_moving": [(0, HALF, 0, 0), (HALF, S(11, 10), 0, 1), (S(11, 10), 2, 0, 0), (2, S(32, 10), 0, 1), (S(32, 10), END, 1, 0)],
    "repeat_cycles": [seg for k in range(3) for seg in [(S(3 * k * 10 + 2, 10) if k else 0, 3 * k + HALF, 0, 0), (3 * k + HALF, 3 * k + S(17, 10), 0, 1),
                                                       (3 * k + S(17, 10), 3 * k + 2, 1, 0), (3 * k + 2, 3 * k + S(32, 10), 1, -1)]] + [(S(92, 10), END, 0, 0)],
    "bounce": [(0, HALF, 0, 0), (HALF, S(17, 10), 0, 1), (S(17, 10), S(5, 2), 1, 0), (S(5, 2), S(37, 10), 1, -1), (S(37, 10), END, 0, 0)],
    # One cadence pattern lasts 49/360 s. Presses fall after 1 and after 12 patterns.
    "cadence": [(0, S(49, 360), 0, 0), (S(49, 360), S(49, 360) + T, 0, 1), (S(49, 360) + T, S(49, 30), 1, 0), (S(49, 30), S(49, 30) + T, 1, -1), (S(49, 30) + T, END, 0, 0)],
}
P, O, C = "pressed", "opening", "closing"
EVENTS = {
    "open_once": [(HALF, P), (HALF, O), (S(17, 10), "opened")],
    "toggle_cycle": [(HALF, P), (HALF, O), (S(17, 10), "opened"), (S(23, 10), P), (S(23, 10), C), (S(35, 10), "closed")],
    "press_while_opening": [(HALF, P), (HALF, O), (S(14, 10), P), (S(14, 10), C), (S(23, 10), "closed")],
    "press_while_closing": [(HALF, P), (HALF, O), (S(17, 10), "opened"), (F(2), P), (F(2), C), (S(26, 10), P), (S(26, 10), O), (S(32, 10), "opened")],
    "blocked_closing": [(HALF, P), (HALF, O), (S(17, 10), "opened"), (F(2), P), (F(2), C), (S(29, 10), "blocked"), (S(29, 10), O), (S(38, 10), "opened")],
    "blocked_opening": [(HALF, P), (HALF, O), (S(14, 10), "blocked"), (S(14, 10), C), (S(23, 10), "closed")],
    "reset_while_moving": [(HALF, P), (HALF, O), (S(11, 10), "reset"), (F(2), P), (F(2), O), (S(32, 10), "opened")],
    "repeat_cycles": [e for k in range(3) for e in [(3 * k + HALF, P), (3 * k + HALF, O), (3 * k + S(17, 10), "opened"), (F(3 * k + 2), P), (F(3 * k + 2), C), (3 * k + S(32, 10), "closed")]],
    "bounce": [(HALF, P), (HALF, O), (S(31, 60), "press_ignored"), (S(32, 60), "press_ignored"), (S(17, 10), "opened"), (S(5, 2), P), (S(5, 2), C), (S(151, 60), "press_ignored"), (S(37, 10), "closed")],
    "cadence": [(S(49, 360), P), (S(49, 360), O), (S(49, 360) + T, "opened"), (S(49, 30), P), (S(49, 30), C), (S(49, 30) + T, "closed")],
}


def clock(scenario):
    t, out = F(0), [F(0)]
    for k in range(scenario["ticks"]):
        a, b = scenario["dt_pattern"][k % len(scenario["dt_pattern"])]
        t += F(a, b)
        out.append(t)
    return out


def segment(sid, t):
    return next(s for s in MOTION[sid] if t <= s[1])


def progress(sid, t):
    start, _, p, direction = segment(sid, t)
    return p + direction * (t - start) / T


def ease(p):
    return p * p * (3 - 2 * p)


def angle(sid, t):
    return 90 * ease(progress(sid, t))


def state(sid, t):
    _, _, p, direction = segment(sid, t)
    return {1: "opening", -1: "closing"}.get(direction) or ("open" if p == 1 else "closed")


def lever(sid, t):
    return 30 if state(sid, t) in ("opening", "open") else -30


def rational(x):
    return F(str(x))


# The doorway ray crosses the panel plane 0.45 m from the hinge. A 0.9 m panel reaches it up to acos(0.45 / 0.9) = 60 degrees.
def doorway_blocked(sid, t):
    return angle(sid, t) < 60


def expected_value(a, scenarios):
    p = a["probe"]
    sid = p.get("scenario")
    kind = p["kind"]
    if kind in ("series_max_error", "channel_difference", "state_motion"):
        return 0
    ev = EVENTS[sid]
    times = lambda name: [t for t, n in ev if n == name]  # noqa: E731
    if kind == "event_order":
        return [n for _, n in ev]
    if kind == "event_count":
        return len(times(p["event"]))
    if kind == "event_time":
        return float(times(p["event"])[p["index"]])
    if kind == "event_interval":
        return float(times(p["to"][0])[p["to"][1]] - times(p["from"][0])[p["from"][1]])
    grid = clock(scenarios[sid])
    if p.get("channel") == "tip_radius":
        return 0.9
    if kind == "sample":
        t = rational(p["t"])
        assert t in grid, f"{a['id']}: {t} is not on the clock"
        return {"angle": lambda: float(angle(sid, t)), "state": lambda: state(sid, t), "lever": lambda: lever(sid, t), "doorway_blocked": lambda: doorway_blocked(sid, t)}[p["channel"]]()
    if kind == "final":
        return float(angle(sid, grid[-1]))
    lo, hi = p.get("window", [0, float(END)])
    v = [angle(sid, t) for t in grid if lo <= t <= hi]
    if kind == "max":
        return float(max(v))
    if kind == "min":
        return float(min(v))
    if kind == "max_abs":
        return float(max(map(abs, v)))
    if kind == "peak_rate":
        return float(max(abs((angle(sid, b) - angle(sid, a)) / (b - a)) for a, b in zip(grid, grid[1:])))
    raise ValueError(kind)


# The asset expectations come from the drawing in the contract: a 0.9 by 2.0 by 0.05 m panel hung on its edge, lever down at rest.
ASSET = {"asset.panel_width": 0.9, "asset.panel_height": 2.0, "asset.panel_thickness": 0.05, "asset.hinge_to_near_edge": 0.0, "asset.panel_parent": "hinge",
         "asset.hinge_parent": "frame", "asset.lever_parent": "leverpivot", "asset.rest_angle": 0.0, "asset.rest_lever": -30.0, "asset.missing_references": 0,
         "asset.reload_errors": 0, "asset.panel_solid": True, "asset.reopened_from_disk": True}


def derive(contract):
    scenarios = {s["id"]: s for s in contract["scenarios"]}
    for sid, segs in MOTION.items():  # every segment starts where the one before it ended, except at the reset
        for (s0, e0, p0, d0), (s1, _, p1, _) in zip(segs, segs[1:]):
            assert e0 == s1, (sid, e0, s1)
            assert p0 + d0 * (e0 - s0) / T == p1 or sid == "reset_while_moving", (sid, e0)
    values = {a["id"]: {"value": ASSET[a["id"]], "unit": a["unit"]} for a in contract["gates"]["asset"]["assertions"]}
    for a in contract["gates"]["runtime"]["assertions"]:
        values[a["id"]] = {"value": expected_value(a, scenarios), "unit": a["unit"]}
    series = {sid: {"angle": [round(float(angle(sid, t)), 9) for t in clock(s)]} for sid, s in scenarios.items()}
    return {"schema": "runtimegate.expected/1", "contract_id": contract["id"], "derived_by": "contract/derive.py, closed form in exact fractions", "values": values, "series": series}


def simulate(scenario, debounce=0.04):
    """The rules, stepped at 1/7200 s with integer bookkeeping. Returns the angle at every contract tick and the event names."""
    h = 7200
    travel = 8640  # substeps in one full travel (1.2 s)
    inputs = {}
    t = F(0)
    stamps = [0]
    for k in range(scenario["ticks"]):
        a, b = scenario["dt_pattern"][k % len(scenario["dt_pattern"])]
        t += F(a, b)
        stamps.append(t * h)
    assert all(F(s).denominator == 1 for s in stamps)
    stamps = [int(s) for s in stamps]
    for i in scenario["inputs"]:
        inputs.setdefault(stamps[i["tick"]], []).append(i)
    pos, moving, last, wall, names, out = 0, 0, None, None, [], []
    wanted = {s: k for k, s in enumerate(stamps)}
    for n in range(stamps[-1] + 1):
        if n:
            if moving:
                before = pos
                pos += moving
                if wall is not None and ((moving > 0 and before < wall <= pos) or (moving < 0 and before > wall >= pos)):
                    names.append("blocked")
                    moving = -moving
                    names.append("opening" if moving > 0 else "closing")
                elif moving > 0 and pos == travel:
                    moving = 0
                    names.append("opened")
                elif moving < 0 and pos == 0:
                    moving = 0
                    names.append("closed")
        if n in wanted:
            p = pos / travel
            out.append(90 * (3 * p ** 2 - 2 * p ** 3))
        for i in inputs.get(n, []):
            if i["action"] == "press":
                if last is not None and n - last < debounce * h:
                    names.append("press_ignored")
                    continue
                last = n
                names.append("pressed")
                heading_open = moving > 0 or (moving == 0 and pos == travel)
                moving = -1 if heading_open else 1
                names.append("opening" if moving > 0 else "closing")
            elif i["action"] == "reset":
                pos, moving, last, wall = 0, 0, None, None
                names.append("reset")
            else:
                lo, hi = 0, travel  # bisect for the obstacle's progress
                while lo < hi:
                    mid = (lo + hi) // 2
                    lo, hi = (mid + 1, hi) if 90 * (3 * (mid / travel) ** 2 - 2 * (mid / travel) ** 3) < i["angle_deg"] - 1e-9 else (lo, mid)
                wall = lo
    return out, names


def main():
    contract = json.loads((HERE / "contract.json").read_text(encoding="utf-8"))
    derived = derive(contract)
    path = HERE / "expected.json"
    if "--check" not in sys.argv:
        head = {k: v for k, v in derived.items() if k not in ("values", "series")}
        lines = ["{"] + [f' {json.dumps(k)}: {json.dumps(v)},' for k, v in head.items()]
        lines += [' "values": {'] + [",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in derived["values"].items())] + [" },", ' "series": {']
        lines += [",\n".join(f'  {json.dumps(k)}: {{"angle": {json.dumps(v["angle"], separators=(",", ":"))}}}' for k, v in derived["series"].items())] + [" }", "}"]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {len(derived['values'])} expected values and {sum(len(s['angle']) for s in derived['series'].values())} series samples")
        return 0
    same = json.loads(path.read_text(encoding="utf-8")) == json.loads(json.dumps(derived))
    worst, names_ok = 0.0, True
    for s in contract["scenarios"]:
        angles, names = simulate(s)
        closed = derived["series"][s["id"]]["angle"]
        if s["id"] == "reset_while_moving":
            assert len(angles) == len(closed)
        worst = max(worst, max(abs(a - b) for a, b in zip(angles, closed)))
        names_ok &= names == [n for _, n in EVENTS[s["id"]]]
    print(json.dumps({"expected_json_matches_derivation": same, "largest_difference_to_simulation_deg": worst, "event_orders_match_simulation": names_ok}))
    return 0 if same and names_ok and worst < 1e-6 and math.isfinite(worst) else 1


if __name__ == "__main__":
    sys.exit(main())

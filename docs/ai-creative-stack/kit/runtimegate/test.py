#!/usr/bin/env python3
"""Tests for runtimegate. Builds synthetic bundles, plants every trick in tricks.py, and writes out/result.json.

Expected values come from closed-form math, numpy or hashlib here, never from the gate's own output.
"""
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runtimegate as rg  # noqa: E402
import tricks as tk  # noqa: E402

OUT = HERE / "out"
CHECKS = []


def ok(name, passed, detail=""):
    CHECKS.append({"name": name, "pass": bool(passed), "detail": str(detail)})
    if not passed:
        print(f"FAIL  {name}: {detail}")


def bundle(folder, change=None, after=None):
    b = tk.Bundle(rg.build_identity)
    if change:
        change(b)
    paths = b.write(folder, tk.same_file if after == "same_file" else after)
    return paths, b


def run(paths, **kw):
    kw.setdefault("source", paths["source"])
    kw.setdefault("artifacts", paths["artifacts"])
    return rg.check(paths["evidence"], paths["contract"], paths["expected"], paths["lock"], now=tk.NOW, **kw)


def cli(*args):
    r = subprocess.run([sys.executable, str(HERE / "runtimegate.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def by_name(report):
    return {c["name"]: c for c in report["checks"]}


def test_clean(tmp):
    for name, what, change, _ in tk.CLEAN:
        paths, _b = bundle(tmp / f"clean-{name}", change)
        r = run(paths)
        ok(f"clean: {what}", r["overall"] == "PASS", r["failed"] + r["unknown"])
    r = run(bundle(tmp / "clean-again")[0])
    ok("clean: the only unknown is the packaged gate, which this contract does not require", [u["name"] for u in r["unknown"]] == ["packaged.run"] and not r["unknown"][0]["required"], r["unknown"])
    ok("clean: 13 assertions, 3 runtime runs each, none flaky", len(r["assertions"]) == 13 and all(a["runs"] == 3 for a in r["assertions"].values() if a["gate"] == "runtime") and not r["flaky"])


def test_tricks(tmp):
    caught = 0
    for name, what, (verdict, check_name), change, after, _ in tk.TRICKS:
        paths, _b = bundle(tmp / f"trick-{name}", change, after)
        try:
            r = run(paths)
        except rg.BadInput as e:
            good = verdict == "BAD" and check_name in str(e)
            ok(f"trick {name}: {what}", good, f"refused as bad input: {e}")
            caught += good
            continue
        c = by_name(r).get(check_name, {})
        good = r["overall"] == verdict and c.get("status") == (rg.UNKNOWN if verdict == "NEEDS_REVIEW" else rg.FAIL)
        ok(f"trick {name}: {what}", good, f"{r['overall']}; {check_name}: {c.get('status')} {c.get('detail', '')}")
        caught += good
    return caught


def test_known_misses(tmp):
    """The limits in the README, kept true by a test: these pass, and only a lock hash held outside the bundle stops the last one."""
    trusted = hashlib.sha256(bundle(tmp / "original")[0]["lock"].read_bytes()).hexdigest()
    for name, what, change, _ in tk.KNOWN_MISSES:
        paths, _b = bundle(tmp / f"miss-{name}", change)
        ok(f"known limit: {what} is not detected from inside the bundle", run(paths)["overall"] == "PASS", run(paths)["failed"])
        if name == "history_rewritten":
            r = run(paths, trust_lock=trusted)
            ok("a lock hash held outside the bundle catches the rewritten history", {f["name"] for f in r["failed"]} == {"lock.matches_trusted_hash"}, r["failed"])


def test_reasons(tmp):
    """A trick must fail for its own reason and leave unrelated checks alone."""
    def failing(name):
        t = next(t for t in tk.TRICKS if t[0] == name)
        return {f["name"] for f in run(bundle(tmp / f"reason-{name}", t[3], t[4])[0])["failed"]}
    ok("one edited source file fails exactly one check", failing("source_changed") == {"build.inputs_rehashed"}, failing("source_changed"))
    ok("one replaced binary fails exactly one check", failing("artifact_changed") == {"build.artifacts_rehashed"})
    ok("a wrong unit fails exactly that assertion", failing("wrong_unit") == {"asset.panel_width"})
    ok("an error line in one log fails exactly that log", failing("log_has_error") == {"runtime.run-3.log"})
    ok("a double event fails the count and the order, not the motion", failing("flaky") == {"activation_count", "press_order"}, failing("flaky"))
    ok("widening the 0.1 degree tolerances hides the angle checks, so the contract lock has to catch it",
       failing("tolerance_widened") == {"lock.contract_unchanged", "press_series", "press_state"}, failing("tolerance_widened"))


def test_unknown(tmp):
    paths, _ = bundle(tmp / "no-roots")
    r = run(paths, source=None, artifacts=None)
    ok("without the source and the binaries the verdict is NEEDS_REVIEW, not PASS",
       r["overall"] == "NEEDS_REVIEW" and {u["name"] for u in r["unknown"] if u["required"]} == {"build.inputs_rehashed", "build.artifacts_rehashed"}, r["unknown"])
    r = run(paths, release=True)
    ok("a release check requires the packaged gate", r["overall"] == "NEEDS_REVIEW" and any(u["name"] == "packaged.run" and u["required"] for u in r["unknown"]))
    trusted = hashlib.sha256(paths["lock"].read_bytes()).hexdigest()
    ok("a lock hash supplied by the reviewer is compared", run(paths, trust_lock=trusted)["overall"] == "PASS" and run(paths, trust_lock="0" * 64)["overall"] == "FAIL")

    def trimmed(b):
        b.entries["build"] = {"log": {"path": "build.log", "sha256": tk.sha(b.build_log), "trimmed_from": {"sha256": "ab" * 32, "lines": 900, "problems": 0}}}
    r = run(bundle(tmp / "trimmed", trimmed)[0])
    ok("a trimmed log is UNKNOWN, never a pass", r["overall"] == "NEEDS_REVIEW" and by_name(r)["build.log_is_complete"]["status"] == rg.UNKNOWN)


def test_run_length(tmp):
    """Run-length channels carry the same data as plain ones, and bad counts are refused."""
    def runs(values):
        out = []
        for v in values:
            if out and out[-1][0] == v and type(out[-1][0]) is type(v):
                out[-1][1] += 1
            else:
                out.append([v, 1])
        return {"rle": out}

    def pack(b):
        for t in b.telemetry.values():
            for s in t["scenarios"]:
                s["state"], s["is_open"] = runs(s["state"]), runs(s["is_open"])
    plain, packed = run(bundle(tmp / "rle-plain")[0]), run(bundle(tmp / "rle-packed", pack)[0])
    ok("run-length channels give the same measurements", packed["overall"] == "PASS" and all(packed["assertions"][i]["values"] == a["values"] for i, a in plain["assertions"].items()), packed["failed"])
    for name, bad in (("short", [[0, 3], [2, 4]]), ("negative", [[0, -1], [0, 22]]), ("bool count", [[0, True], [0, 20]]), ("fraction", [[0, 10.5], [0, 10.5]]), ("not pairs", [0, 21])):
        def break_it(b):
            for t in b.telemetry.values():
                tk.scen(t)["state"] = {"rle": bad}
        r = run(bundle(tmp / f"rle-{name.replace(' ', '-')}", break_it)[0])
        ok(f"run-length channel with {name} data fails", "runtime.run-1.press.series" in {f["name"] for f in r["failed"]}, r["failed"][:2])


def test_odd_files(tmp):
    def empty_source(b):
        b.source["src/empty.toy"] = b""
        b.make()
    r = run(bundle(tmp / "empty-source", empty_source)[0])
    ok("an empty source file is allowed, unlike empty evidence", r["overall"] == "PASS", r["failed"])

    def escape(b):
        b.artifacts = {"../source/src/door.toy": b.source["src/door.toy"]}
        b.make()
    r = run(bundle(tmp / "escaping-artifact", escape)[0])
    ok("an artifact path that leaves its folder fails", "build.artifact_paths" in {f["name"] for f in r["failed"]}, r["failed"])


def test_identity(tmp):
    """The build ID against a second implementation written here."""
    _, b = bundle(tmp / "identity")
    rec = b.build

    def second(r):
        arts = [dict(path=a["path"], sha256=a["sha256"], bytes=a["bytes"], runtime=a["runtime"]) for a in r["artifacts"]]
        body = dict(artifacts=arts, command=r["command"], engine=r["engine"], external=r["external"], input_globs=r["input_globs"], inputs=r["inputs"], toolchain=r["toolchain"])
        text = json.dumps(body, separators=(",", ":"), sort_keys=True)
        return "rg-" + hashlib.new("sha256", text.encode()).hexdigest()[0:24]
    ok("build ID equals an independent computation", second(rec) == rec["build_id"], rec["build_id"])
    ids = {rec["build_id"]}
    for edit in (lambda r: r["inputs"][0].update(sha256="0" * 64), lambda r: r["artifacts"][1].update(sha256="1" * 64), lambda r: r.update(toolchain="toycc 5"),
                 lambda r: r["engine"].update(version="1.2.4"), lambda r: r.update(command="toycc -O2 src"), lambda r: r["inputs"].pop()):
        copy = json.loads(json.dumps(rec))
        edit(copy)
        ids.add(rg.build_identity(copy))
    ok("any change of input, artifact, toolchain, engine or command changes the ID", len(ids) == 7)
    root = tmp / "crlf"
    root.mkdir()
    (root / "a.txt").write_bytes(b"one\r\ntwo\r\n")
    (root / "b.txt").write_bytes(b"one\ntwo\n")
    ok("text hashing folds CRLF, raw hashing does not", rg.sha(root / "a.txt", "lf") == rg.sha(root / "b.txt", "lf") == hashlib.sha256(b"one\ntwo\n").hexdigest() and rg.sha(root / "a.txt") != rg.sha(root / "b.txt"))


def test_probes(tmp):
    """Measurements against numpy, on noisy series the gate has not seen."""
    rng = random.Random(15)

    def noisy(b):
        for k, t in enumerate(b.telemetry.values()):
            for s in t["scenarios"]:
                s["angle"] = [v + rng.uniform(-0.03, 0.03) + 0.001 * k for v in s["angle"]]
    paths, b = bundle(tmp / "probes", noisy)
    r = run(paths)
    series = {s["id"]: np.array([tk.angle(x) for x in tk.clock(s)]) for s in tk.SCENARIOS}
    good = {"press_series": True, "jitter_series": True, "peak_angle": True, "open_angle_deg": True}
    for k, t in enumerate(b.telemetry.values()):
        press, jitter = (np.array(tk.scen(t, s)["angle"]) for s in ("press", "jitter"))
        good["press_series"] &= bool(np.isclose(r["assertions"]["press_series"]["values"][k], np.abs(press - series["press"]).max(), atol=1e-8))
        good["jitter_series"] &= bool(np.isclose(r["assertions"]["jitter_series"]["values"][k], np.abs(jitter - series["jitter"]).max(), atol=1e-8))
        good["peak_angle"] &= bool(np.isclose(r["assertions"]["peak_angle"]["values"][k], press.max(), atol=1e-8))
        good["open_angle_deg"] &= bool(np.isclose(r["assertions"]["open_angle_deg"]["values"][k], press[14], atol=1e-8))
    for name, value in good.items():
        ok(f"probe {name} equals numpy over three runs", value)
    v = np.array(r["assertions"]["peak_angle"]["values"])
    ok("spread over repeated runs equals numpy's peak to peak", np.isclose(r["assertions"]["peak_angle"]["spread"], np.ptp(v)))

    c = rg.validate_contract(tk.contract())
    rec = tk.recording(tk.SCENARIOS[0])
    a = np.array(rec["angle"])
    t = np.array(rec["t"])
    probe = lambda **p: rg.probe_value(c, tk.expected(), {"probe": p}, rec, tk.STATES)  # noqa: E731
    ok("peak_rate equals the largest finite difference", np.isclose(probe(kind="peak_rate", scenario="press", channel="angle"), np.abs(np.diff(a) / np.diff(t)).max()))
    w = (t >= 0.5) & (t <= 1.0)
    ok("max, min and max_abs respect the window", np.isclose(probe(kind="max", scenario="press", channel="angle", window=[0.5, 1.0]), a[w].max())
       and np.isclose(probe(kind="min", scenario="press", channel="angle", window=[0.5, 1.0]), a[w].min()) and np.isclose(probe(kind="max_abs", scenario="press", channel="angle", window=[0.5, 1.0]), np.abs(a[w]).max()))
    d = dict(rec, angle=list(rec["angle"]))
    d["angle"][6], d["angle"][7], d["angle"][18] = d["angle"][7], d["angle"][6], 0.4
    n = rg.probe_value(c, tk.expected(), {"probe": next(x["probe"] for x in tk.contract()["gates"]["runtime"]["assertions"] if x["id"] == "press_state")}, d, tk.STATES)
    ok("state_motion counts one wrong-way step and one wrong rest pose", n == 2, n)
    x, y = rng.uniform(0.1, 1), rng.uniform(0.1, 1)
    ok("derived channels: atan2 and hypot", np.isclose(rg.DERIVED["atan2_deg"][1](x, y), np.degrees(np.arctan2(x, y))) and np.isclose(rg.DERIVED["hypot"][1](x, y), np.sqrt(x * x + y * y)))


def test_flaky(tmp):
    t = next(t for t in tk.TRICKS if t[0] == "flaky")
    r = run(bundle(tmp / "flaky", t[3])[0])
    a = r["assertions"]["activation_count"]
    ok("flakiness is measured: passed 2 of 3 runs, values 1, 2, 1", a["flaky"] and a["passed_runs"] == 2 and a["pass_rate"] == 0.6667 and a["values"] == [1, 2, 1] and a["spread"] == 1, a)
    ok("the flaky assertions are named", r["flaky"] == ["activation_count", "press_order"], r["flaky"])


def test_compare(tmp):
    def offset(b):
        for t in b.telemetry.values():
            t["implementation"] = "other-door"
            tk.scen(t)["angle"] = [v + 0.03 if v > 1 else v for v in tk.scen(t)["angle"]]
        b.assets["run-1"]["implementation"] = "other-door"
        b.evidence_extra["implementation"] = "other-door"
    a, _ = bundle(tmp / "cmp-a")
    b, _ = bundle(tmp / "cmp-b", offset)
    roots = lambda p: (p["source"], p["artifacts"])  # noqa: E731
    r = rg.compare(a["evidence"], b["evidence"], a["contract"], a["expected"], a["lock"], roots(a), roots(b), now=tk.NOW)
    ok("compare: two passing implementations of one contract", r["overall"] == "PASS" and r["same_locked_contract"] and not r["disagreements"], r["disagreements"])
    ok("compare: the trace difference is the planted 0.03 degrees", np.isclose(r["traces"]["press"]["angle"], 0.03) and r["traces"]["jitter"]["angle"] == 0 and r["traces"]["press"]["events_equal"], r["traces"])

    def eighty_five(b):
        offset(b)
        tk.eighty_five(b)
    c, _ = bundle(tmp / "cmp-c", eighty_five)
    r = rg.compare(a["evidence"], c["evidence"], a["contract"], a["expected"], a["lock"], roots(a), roots(c), now=tk.NOW)
    ok("compare: an 85 degree door disagrees on the angle and not on the events", r["overall"] == "FAIL" and "open_angle_deg" in r["disagreements"] and "activation_count" not in r["disagreements"], r["disagreements"])

    def easier(b):
        b.expected["values"]["open_angle_deg"]["value"] = 85
        b.lock["expected_sha256"] = tk.sha(tk.dumps(b.expected))
        b.challenge["lock_sha256"] = tk.sha(tk.dumps(b.lock))
        b.evidence_extra["expected_sha256"] = b.lock["expected_sha256"]
    d, _ = bundle(tmp / "cmp-d", easier)
    r = rg.compare(a["evidence"], d["evidence"], a["contract"], a["expected"], a["lock"], roots(a), roots(d), now=tk.NOW)
    ok("compare: an implementation judged on easier expectations is refused", r["overall"] == "FAIL" and not r["same_locked_contract"])


def test_cli(tmp):
    """The whole sequence on the real clock: lock, stamp, challenge, run, check."""
    work = tmp / "cli"
    (work / "src").mkdir(parents=True)
    (work / "bin").mkdir()
    (work / "src" / "door.toy").write_text("open 90\n", newline="\n")
    (work / "bin" / "door.bin").write_bytes(b"binary")
    (work / "contract.json").write_bytes(tk.dumps(tk.contract()))
    (work / "expected.json").write_bytes(tk.dumps(tk.expected()))
    lock = ["lock", work / "contract.json", work / "expected.json", "--out", work / "lock.json"]
    ok("cli lock", cli(*lock)[0] == 0)
    ok("cli lock refuses to replace a lock", cli(*lock)[0] == 3)
    code, text = cli("stamp", "--root", work, "--input", "src/*", "--artifacts-root", work, "--artifact", "bin/door.bin", "--engine", "Toy Engine", "--engine-version", "1.2.3",
                     "--toolchain", "toycc", "--build-command", "toycc src", "--exit-code", "0", "--out", work / "b" / "build.json")
    build = json.loads((work / "b" / "build.json").read_text())
    ok("cli stamp prints the bound ID", code == 0 and text.strip() == build["build_id"], text)
    ok("cli challenge", cli("challenge", "--lock", work / "lock.json", "--build", work / "b" / "build.json", "--runs", "3", "--out", work / "b" / "challenge.json")[0] == 0)
    challenge = json.loads((work / "b" / "challenge.json").read_text())

    start = rg.now_utc()
    b = tk.Bundle(rg.build_identity)
    stamp = lambda: rg.iso(rg.now_utc())  # noqa: E731
    files = {}

    def put(name, data):
        (work / "b" / name).write_bytes(data)
        files[name] = {"path": name, "sha256": hashlib.sha256(data).hexdigest()}
        return files[name]
    runs, assets = [], []
    for r in b.runs:
        head = {"build_id": build["build_id"], "nonce": challenge["nonces"][r], "loaded": [{"name": "door.bin", "sha1": hashlib.sha1(b"binary").hexdigest()}], "started_at": stamp(), "finished_at": stamp()}
        runs.append({"run_id": r, "exit_code": 0, "started_at": head["started_at"], "finished_at": stamp(), "telemetry": put(f"t-{r}.json", tk.dumps(b.telemetry[r] | head)), "log": put(f"{r}.log", b.logs[r])})
        if r == "run-1":
            assets.append({"run_id": r, **put("asset.json", tk.dumps(b.assets[r] | head))})
    sealed = json.loads((work / "lock.json").read_text())
    evidence = {"schema": "runtimegate.evidence/1", "contract_id": "synthetic-door", "contract_sha256": sealed["contract_sha256"], "expected_sha256": sealed["expected_sha256"], "implementation": "toy-door",
                "build_id": build["build_id"], "challenge": {"path": "challenge.json", "sha256": rg.sha(work / "b" / "challenge.json")},
                "gates": {"build": {"status": "passed", "record": {"path": "build.json", "sha256": rg.sha(work / "b" / "build.json")}, "log": put("build.log", b.build_log)},
                          "asset": {"status": "passed", "reports": assets}, "runtime": {"status": "passed", "runs": runs}, "packaged": {"status": "not_run", "reason": "test"}},
                "attempts": [{"n": 1, "outcome": "passed", "started_at": rg.iso(start), "finished_at": stamp()}]}
    (work / "b" / "evidence.json").write_bytes(tk.dumps(evidence))
    base = ["check", work / "b", "--contract", work / "contract.json", "--expected", work / "expected.json", "--lock", work / "lock.json"]
    code, text = cli(*base, "--source", work, "--artifacts", work, "--out", work / "report.json")
    ok("cli check exits 0 on a complete bundle", code == 0, text)
    ok("the report is strict JSON", rg.strict_load(work / "report.json")["overall"] == "PASS")
    ok("cli check exits 2 without the binaries", cli(*base, "--source", work)[0] == 2)
    (work / "src" / "door.toy").write_text("open 95\n", newline="\n")
    code, text = cli(*base, "--source", work, "--artifacts", work)
    ok("cli check exits 1 after a source edit", code == 1 and "src/door.toy changed after the build" in text, text)
    ok("cli check exits 3 on an unusable contract", cli("check", work / "b", "--contract", work / "b" / "build.log", "--expected", work / "expected.json", "--lock", work / "lock.json")[0] == 3)
    ok("cli check exits 3 when there is no evidence", cli("check", work / "src", "--contract", work / "contract.json", "--expected", work / "expected.json", "--lock", work / "lock.json")[0] == 3)
    ok("cli usage error exits 3", cli("check")[0] == 3)
    ok("a challenge is fresh each time", cli("challenge", "--lock", work / "lock.json", "--build", work / "b" / "build.json", "--out", work / "c2.json")[0] == 0
       and set(json.loads((work / "c2.json").read_text())["nonces"].values()).isdisjoint(challenge["nonces"].values()))


def test_logs(tmp):
    profile = {"must_contain": ["RUN COMPLETE"], "must_not_match": ["\\bERROR\\b"], "allow": [{"pattern": "no audio device", "reason": "headless", "max": 1}]}
    text = "\n".join(["first"] + [f"line {k}" for k in range(300)] + ["12:00 ERROR: hinge missing in Q:\\builds\\someone\\work\\door", "RUN COMPLETE", "last"]) + "\n"
    problems, _ = rg.scan_log(text, profile)
    ok("scan finds the one error among 303 lines, with its line number", len(problems) == 1 and problems[0].startswith("line 302:"), problems)
    cut, manifest = rg.trim_log(text, profile, scrub=[("Q:/builds/someone/work", "<work>")])
    ok("trimming keeps error lines and markers and says how much it cut", "ERROR: hinge missing" in cut and "RUN COMPLETE" in cut and "lines cut" in cut and len(cut) < len(text) / 4, manifest)
    ok("scrubbing removes the path with either slash", "someone" not in cut and "<work>" in cut, cut[-200:])
    ok("the manifest binds the full log", manifest["sha256"] == hashlib.sha256(text.encode()).hexdigest() and manifest["lines"] == 304 and manifest["problems"] == 1, manifest)
    two = "ERROR: no audio device\nERROR: no audio device\nRUN COMPLETE\n"
    ok("an allowed line is bounded", len(rg.scan_log(two, profile)[0]) == 1 and not rg.scan_log(two.split("\n", 1)[1], profile)[0])
    ok("a missing marker is a problem", rg.scan_log("all quiet\n", profile)[0] == ["missing marker: RUN COMPLETE"])
    p = tmp / "utf16.log"
    p.write_bytes("ERROR: hidden\nRUN COMPLETE\n".encode("utf-16"))
    ok("UTF-16 logs are decoded before the scan", len(rg.scan_log(rg.read_log(p), profile)[0]) == 1)
    p.write_bytes(b"R\0U\0N\0 \0C\0" * 20)
    try:
        rg.read_log(p)
        ok("binary data is not a log", False)
    except rg.BadEvidence:
        ok("binary data is not a log", True)


def test_paths(tmp):
    (tmp / "box" / "in").mkdir(parents=True)
    (tmp / "box" / "in" / "f.txt").write_text("x")
    (tmp / "outside.txt").write_text("y")
    bad = []
    for ref in ("../outside.txt", "in/../../outside.txt", "/etc/hosts", "C:/Windows/win.ini", "in\\f.txt", "in", "nothing.txt", "", None, 5):
        try:
            rg.inside(tmp / "box", ref)
            bad.append(ref)
        except rg.BadEvidence:
            pass
    ok("evidence references cannot leave the bundle", not bad and rg.inside(tmp / "box", "in/f.txt").is_file(), bad)


def main():
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="runtimegate-"))
    try:
        test_clean(tmp)
        caught = test_tricks(tmp)
        test_known_misses(tmp)
        test_reasons(tmp)
        test_unknown(tmp)
        test_run_length(tmp)
        test_odd_files(tmp)
        test_identity(tmp)
        test_probes(tmp)
        test_flaky(tmp)
        test_compare(tmp)
        test_cli(tmp)
        test_logs(tmp)
        test_paths(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok("tricks have distinct names", len({t[0] for t in tk.TRICKS}) == len(tk.TRICKS))
    result = {"pass": all(c["pass"] for c in CHECKS), "tricks_planted": len(tk.TRICKS), "tricks_caught_for_the_right_reason": caught, "clean_bundles": len(tk.CLEAN), "checks": CHECKS}
    (OUT / "result.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{sum(c['pass'] for c in CHECKS)}/{len(CHECKS)} checks; {caught}/{len(tk.TRICKS)} tricks rejected for the right reason")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

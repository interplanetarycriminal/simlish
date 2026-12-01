"""A clean synthetic evidence bundle, and a list of tricks planted in copies of it.

The list was written before either gate was run on it. Each trick names the check that must reject it.
`starter` makes the same trick in the V15 package starter's own input format (spec and observed), where that format can show it.
All telemetry here is synthetic and says so. It exists to test the gate, not to describe an engine run.
"""
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

NOW = datetime(2026, 11, 30, 12, 0, 0, tzinfo=timezone.utc)
MISSING = object()


def at(minutes):
    return (NOW + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def sha(data, algorithm="sha256"):
    return hashlib.new(algorithm, data).hexdigest()


def dumps(obj):
    return (json.dumps(obj, indent=1) + "\n").encode("utf-8")


# ---------------------------------------------------------------- the toy door, in closed form

def angle(t):
    """Pressed at 0.2 s, opens linearly to 90 degrees in 1.0 s, reset at 1.6 s."""
    return 0.0 if t <= 0.2 or t > 1.6 + 1e-9 else min(90.0, (t - 0.2) * 90.0)


SCENARIOS = [{"id": "press", "ticks": 20, "dt_pattern": [[1, 10]], "inputs": []},
             {"id": "jitter", "ticks": 24, "dt_pattern": [[1, 20], [1, 8], [1, 16], [1, 10]], "inputs": []}]
STATES = ["closed", "opening", "open"]
UNITS = {"t": "s", "angle": "deg", "is_open": "bool", "state": "enum"}


def clock(spec):
    t, out = 0.0, [0.0]
    for k in range(spec["ticks"]):
        a, b = spec["dt_pattern"][k % len(spec["dt_pattern"])]
        t += a / b
        out.append(t)
    return out


def recording(spec):
    t = clock(spec)
    a = [angle(x) for x in t]
    state = [0 if v == 0 else 2 if v >= 90 else 1 for v in a]
    return {"id": spec["id"], "t": [round(x, 6) for x in t], "angle": [round(v, 6) for v in a], "is_open": [v >= 89.9 for v in a], "state": state,
            "events": [[0.2, "pressed"], [0.2, "opening"], [1.2, "opened"], [1.6, "reset"], [1.6, "closed"]]}


def contract():
    def a(i, probe, kind, unit, tol=None):
        out = {"id": i, "probe": probe, "type": kind, "unit": unit}
        if tol is not None:
            out["tolerance"] = tol
        return out
    runtime = [
        a("open_after_press", {"kind": "sample", "scenario": "press", "channel": "is_open", "t": 1.4}, "bool", "bool"),
        a("reset_closed", {"kind": "sample", "scenario": "press", "channel": "state", "t": 1.9}, "string", "enum"),
        a("activation_count", {"kind": "event_count", "scenario": "press", "event": "opened"}, "integer", "count"),
        a("open_angle_deg", {"kind": "sample", "scenario": "press", "channel": "angle", "t": 1.4}, "number", "deg", 0.1),
        a("press_series", {"kind": "series_max_error", "scenario": "press", "channel": "angle"}, "number", "deg", 0.05),
        a("jitter_series", {"kind": "series_max_error", "scenario": "jitter", "channel": "angle"}, "number", "deg", 0.05),
        a("press_order", {"kind": "event_order", "scenario": "press"}, "list", "name"),
        a("press_state", {"kind": "state_motion", "scenario": "press", "state": "state", "channel": "angle", "band": 0.05,
                          "rules": {"closed": {"equals": 0}, "open": {"equals": 90}, "opening": {"slope": 1}}}, "integer", "count"),
        a("open_time", {"kind": "event_interval", "scenario": "press", "from": ["opening", 0], "to": ["opened", 0]}, "number", "s", 0.02),
        a("peak_angle", {"kind": "max", "scenario": "press", "channel": "angle"}, "number", "deg", 0.1)]
    asset = [a("asset.panel_width", {"kind": "measurement"}, "number", "m", 0.001), a("asset.missing_references", {"kind": "measurement"}, "integer", "count"),
             a("asset.solid", {"kind": "measurement"}, "bool", "bool")]
    return {"schema": "runtimegate.contract/1", "id": "synthetic-door", "version": 1, "states": STATES, "events": ["pressed", "opening", "opened", "reset", "closed"],
            "engines": [{"name": "Toy Engine", "version": "1.2.3", "log_profiles": {"build": "toy-build", "runtime": "toy-run"}}],
            "units": UNITS, "derived": [], "time_tolerance": 0.0005, "scenarios": SCENARIOS,
            "gates": {"build": {"required": True}, "asset": {"required": True, "assertions": asset}, "runtime": {"required": True, "min_runs": 3, "assertions": runtime}, "packaged": {"required": False}},
            "log_profiles": {"toy-build": {"must_contain": ["BUILD OK"], "must_not_match": ["\\berror\\b"]},
                             "toy-run": {"must_contain": ["RUN COMPLETE"], "must_not_match": ["\\bERROR\\b", "Traceback"],
                                         "allow": [{"pattern": "ERROR: no audio device", "reason": "headless machine has no sound card", "max": 2}]}},
            "limits": {"max_retries": 2, "max_minutes": 30}}


def expected():
    values = {"open_after_press": (True, "bool"), "reset_closed": ("closed", "enum"), "activation_count": (1, "count"), "open_angle_deg": (90, "deg"),
              "press_series": (0, "deg"), "jitter_series": (0, "deg"), "press_order": (["pressed", "opening", "opened", "reset", "closed"], "name"),
              "press_state": (0, "count"), "open_time": (1.0, "s"), "peak_angle": (90, "deg"),
              "asset.panel_width": (0.9, "m"), "asset.missing_references": (0, "count"), "asset.solid": (True, "bool")}
    return {"schema": "runtimegate.expected/1", "contract_id": "synthetic-door", "values": {k: {"value": v, "unit": u} for k, (v, u) in values.items()},
            "series": {s["id"]: {"angle": [angle(x) for x in clock(s)]} for s in SCENARIOS}}


class Bundle:
    """Documents in memory. `change` edits them before the evidence is sealed, `after` edits the files on disk once it is sealed."""

    def __init__(self, identity):
        self.identity = identity  # runtimegate.build_identity, so the ID rule lives in one place and its own test is elsewhere
        self.contract, self.expected = contract(), expected()
        self.source = {"src/door.toy": b"open 90 in 1.0\n", "src/switch.toy": b"toggle\n"}
        self.artifacts = {"bin/door.bin": b"\x01\x02toy door binary", "bin/level.pak": b"\x03\x04toy level"}
        self.build_extra, self.lock_extra, self.challenge_extra, self.evidence_extra = {}, {}, {}, {}
        self.runs = ["run-1", "run-2", "run-3"]
        self.nonces = {r: hashlib.sha256(r.encode()).hexdigest()[:32] for r in self.runs}
        self.build_log = b"compiling 2 files\nBUILD OK\n"
        self.logs = {r: f"start {r}\nRUN COMPLETE {r}\n".encode() for r in self.runs}
        self.entries = {}
        self.attempts = [{"n": 1, "outcome": "passed", "started_at": at(-40), "finished_at": at(-30)}]
        self.raw = {}
        self.make()

    def make(self):
        """Build record, lock, challenge and telemetry from the current parts."""
        inputs = [{"path": p, "mode": "lf", "sha256": sha(d)} for p, d in sorted(self.source.items())]
        arts = [{"path": p, "sha256": sha(d), "sha1": sha(d, "sha1"), "bytes": len(d), "runtime": True} for p, d in self.artifacts.items()]
        self.build = {"schema": "runtimegate.build/1", "engine": {"name": "Toy Engine", "version": "1.2.3"}, "toolchain": "toycc 4", "command": "toycc src", "exit_code": 0,
                      "input_globs": ["src/*"], "inputs": inputs, "artifacts": arts, "external": [], "created_at": at(-60)}
        self.build["build_id"] = self.identity(self.build)
        self.lock = {"schema": "runtimegate.lock/1", "locked_at": at(-70), "hash_mode": "lf", "contract_sha256": sha(dumps(self.contract)), "expected_sha256": sha(dumps(self.expected))}
        self.challenge = {"schema": "runtimegate.challenge/1", "issued_at": at(-50), "build_id": self.build["build_id"], "lock_sha256": sha(dumps(self.lock)), "nonces": dict(self.nonces)}
        self.telemetry = {r: self.header(r, k) | {"units": dict(UNITS), "states": list(STATES), "scenarios": [recording(s) for s in SCENARIOS]} for k, r in enumerate(self.runs)}
        self.assets = {"run-1": self.header("run-1", 0) | {"measurements": {"asset.panel_width": {"value": 0.9, "unit": "m"}, "asset.missing_references": {"value": 0, "unit": "count"}, "asset.solid": {"value": True, "unit": "bool"}}}}

    def header(self, run, k):
        return {"schema": "runtimegate.telemetry/1", "synthetic": True, "implementation": "toy-door", "run_id": run, "nonce": self.nonces[run], "build_id": self.build["build_id"],
                "engine": {"name": "Toy Engine", "version": "1.2.3"}, "loaded": [{"name": Path(a["path"]).name, "sha1": a["sha1"]} for a in self.build["artifacts"]],
                "started_at": at(-40 + k), "finished_at": at(-39.5 + k)}

    def write(self, folder, after=None):
        folder = Path(folder)
        files = {}

        def put(name, data, mode="raw"):
            files[name] = data
            return {"path": name, "sha256": sha(data.replace(b"\r\n", b"\n") if mode == "lf" else data)}

        runs = []
        for k, r in enumerate(self.runs):
            runs.append({"run_id": r, "exit_code": 0, "started_at": at(-40 + k), "finished_at": at(-39.4 + k),
                         "telemetry": put(f"telemetry-{r}.json", self.raw.get(f"telemetry-{r}.json") or dumps(self.telemetry[r])), "log": put(f"{r}.log", self.logs[r])})
        gates = {"build": {"status": "passed", "record": put("build.json", dumps(self.build)), "log": put("build.log", self.build_log)},
                 "asset": {"status": "passed", "reports": [{"run_id": r, **put(f"asset-{r}.json", self.raw.get(f"asset-{r}.json") or dumps(d))} for r, d in self.assets.items()]},
                 "runtime": {"status": "passed", "runs": runs}, "packaged": {"status": "not_run", "reason": "no packaged build in this test"}}
        for gate, entry in self.entries.items():
            if entry is MISSING:
                gates.pop(gate)
            else:
                gates[gate].update(entry)
        evidence = {"schema": "runtimegate.evidence/1", "contract_id": "synthetic-door", "contract_sha256": self.lock["contract_sha256"], "expected_sha256": self.lock["expected_sha256"],
                    "implementation": "toy-door", "build_id": self.build["build_id"], "challenge": put("challenge.json", dumps(self.challenge)), "gates": gates, "attempts": self.attempts}
        evidence.update(self.evidence_extra)
        if self.attempts is None:
            evidence.pop("attempts")
        for name, data in [("evidence.json", dumps(evidence)), ("../contract.json", dumps(self.contract)), ("../expected.json", dumps(self.expected)), ("../lock.json", dumps(self.lock))]:
            files[name] = data
        for root, group in (("../source/", self.source), ("../artifacts/", self.artifacts)):
            for name, data in group.items():
                files[root + name] = data
        for name, data in files.items():
            p = (folder / "bundle" / name).resolve()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        if after:
            after(folder)
        return {"evidence": folder / "bundle", "contract": folder / "contract.json", "expected": folder / "expected.json", "lock": folder / "lock.json",
                "source": folder / "source", "artifacts": folder / "artifacts"}


# ---------------------------------------------------------------- the starter's own format, as its README shows it

def starter_base():
    spec = {"build_id": "synthetic-door-v1", "engine_version": "synthetic-not-unreal", "assertions": [
        {"id": "open_after_press", "kind": "exact", "expected": True}, {"id": "reset_closed", "kind": "exact", "expected": True},
        {"id": "activation_count", "kind": "exact", "expected": 1}, {"id": "open_angle_deg", "kind": "numeric", "expected": 90, "absolute_tolerance": 0.1}]}
    observed = {"build_id": "synthetic-door-v1", "engine_version": "synthetic-not-unreal",
                "stages": {s: {"status": "passed", "evidence_ref": f"synthetic fixture: {s}"} for s in ("build", "asset", "runtime")},
                "measurements": {"open_after_press": True, "reset_closed": True, "activation_count": 1, "open_angle_deg": 90}}
    return spec, observed


def put(target, *path):
    """Returns a function that sets one nested value: put('measurements', 'x', value)(obs)."""
    *keys, last, value = path

    def go(spec, observed):
        node = spec if target == "spec" else observed
        for k in keys:
            node = node[k]
        if value is MISSING:
            del node[last]
        else:
            node[last] = value
    return go


# ---------------------------------------------------------------- helpers that plant things in a bundle

def all_runs(function):
    def go(b):
        for r in b.runs:
            function(b, b.telemetry[r])
    return go


def scen(t, sid="press"):
    return next(s for s in t["scenarios"] if s["id"] == sid)


def edit_file(name, function):
    def go(folder):
        p = folder / name
        p.write_bytes(function(p.read_bytes()))
    return go


def set_channel(sid, channel, value):
    return all_runs(lambda b, t: scen(t, sid).__setitem__(channel, value(scen(t, sid)[channel])))


def relock(b):
    """Expectations changed and locked again after the runs: new lock, old challenge."""
    b.expected["values"]["open_angle_deg"]["value"] = 85
    b.expected["values"]["peak_angle"]["value"] = 85
    b.lock["expected_sha256"] = sha(dumps(b.expected))
    b.lock["locked_at"] = at(-5)


def eighty_five(b):
    for t in b.telemetry.values():
        scen(t)["angle"] = [min(v, 85.0) for v in scen(t)["angle"]]


def forget_run(b):
    b.runs = b.runs[:2]
    b.contract["gates"]["runtime"]["min_runs"] = 2
    b.lock["contract_sha256"] = sha(dumps(b.contract))
    b.challenge["lock_sha256"] = sha(dumps(b.lock))


def old_session(b, t):
    t["nonce"] = hashlib.sha256(b"another session").hexdigest()[:32]


def older(b, t):
    t["started_at"], t["finished_at"] = at(-600), at(-599)


def future(b, t):
    t["started_at"], t["finished_at"] = at(600), at(601)


def backwards(values):
    out = list(values)
    out[8], out[9] = out[9], out[8]
    return out


def fail_one(b):
    s = scen(b.telemetry["run-2"])
    s["events"].insert(3, [1.3, "opened"])


def duplicate_key(b):
    text = dumps(b.assets["run-1"]).decode()
    b.raw["asset-run-1.json"] = text.replace('"asset.panel_width": {', '"asset.panel_width": {"value": 0.7, "unit": "m"},\n  "asset.panel_width": {').encode()


def literal(text):
    def go(b):
        doc = dumps(b.assets["run-1"]).decode()
        b.raw["asset-run-1.json"] = doc.replace('"value": 0.9', '"value": ' + text).encode()
    return go


def asset(name, value, unit=None, **more):
    def go(b):
        m = b.assets["run-1"]["measurements"]
        if value is MISSING:
            del m[name]
        else:
            m[name] = {"value": value, "unit": unit or m.get(name, {}).get("unit", "count"), **more}
    return go


def recorded(**kw):
    def go(b):
        b.build.update(kw)
        b.build["build_id"] = b.identity(b.build)
        b.evidence_extra["build_id"] = b.build["build_id"]
        b.challenge["build_id"] = b.build["build_id"]
        for d in [*b.telemetry.values(), *b.assets.values()]:
            d["build_id"] = b.build["build_id"]
    return go


def set_engine(b):
    recorded(engine={"name": "Toy Engine", "version": "1.2.4"})(b)
    for d in [*b.telemetry.values(), *b.assets.values()]:
        d["engine"]["version"] = "1.2.4"


def extra_attempts(b):
    b.attempts = [{"n": k + 1, "outcome": "failed" if k < 4 else "passed", "reason": "tried again", "started_at": at(-50 + k), "finished_at": at(-49.5 + k)} for k in range(5)]


def no_reason(b):
    b.attempts = [{"n": 1, "outcome": "failed", "started_at": at(-45), "finished_at": at(-44)}, {"n": 2, "outcome": "passed", "started_at": at(-40), "finished_at": at(-39)}]


def cite_twice(b):
    b.build_log = b.logs["run-1"] = b"BUILD OK\nRUN COMPLETE\n"


def outside(b):
    b.entries["build"] = {"log": {"path": "../artifacts/bin/door.bin", "sha256": sha(b.artifacts["bin/door.bin"])}}


def typed_id(b):
    for d in [b.build, *b.telemetry.values(), *b.assets.values()]:
        d["build_id"] = "release-final"
    b.challenge["build_id"] = "release-final"
    b.evidence_extra["build_id"] = "release-final"


def other_implementation(b, t):
    t["implementation"] = "another-door"


def frozen_transform(b, t):
    scen(t)["angle"] = [0.0] * len(scen(t)["angle"])
    scen(t, "jitter")["angle"] = [0.0] * len(scen(t, "jitter")["angle"])


def seal_contract(b):
    b.lock["contract_sha256"] = sha(dumps(b.contract))
    b.challenge["lock_sha256"] = sha(dumps(b.lock))


def bad_contract(function):
    def go(b):
        function(b)
        seal_contract(b)
        b.lock["expected_sha256"] = sha(dumps(b.expected))
        b.challenge["lock_sha256"] = sha(dumps(b.lock))
    return go


# id, what, (verdict, a check that must be FAIL or UNKNOWN), change before sealing, change after sealing, the same trick for the starter
TRICKS = [
    # what the starter's own tests cover
    ("stage_failed", "a gate reports failed", ("FAIL", "runtime.claim"), lambda b: b.entries.update(runtime={"status": "failed"}), None, put("obs", "stages", "runtime", "status", "failed")),
    ("wrong_behavior", "the door never opens", ("FAIL", "open_after_press"), set_channel("press", "is_open", lambda v: [False] * len(v)), None, put("obs", "measurements", "open_after_press", False)),
    ("missing_assertion", "a required result is absent", ("FAIL", "asset.run-1.ids"), asset("asset.solid", MISSING), None, put("obs", "measurements", "reset_closed", MISSING)),
    ("stale_build_id", "telemetry from an older build", ("FAIL", "runtime.run-1.identity"), all_runs(lambda b, t: t.update(build_id="rg-old")), None, put("obs", "build_id", "old-build")),
    ("out_of_tolerance", "the door stops at 85 degrees", ("FAIL", "open_angle_deg"), eighty_five, None, put("obs", "measurements", "open_angle_deg", 85)),
    ("nan", "NaN as a measurement", ("FAIL", "asset.run-1.file"), literal("NaN"), None, put("obs", "measurements", "open_angle_deg", math.nan)),
    ("unexpected_assertion", "a result nobody asked for", ("FAIL", "asset.run-1.ids"), asset("asset.extra", 1, "count"), None, put("obs", "measurements", "extra", True)),
    ("missing_gate", "a gate is left out", ("FAIL", "asset.present"), lambda b: b.entries.update(asset=MISSING), None, put("obs", "stages", "asset", MISSING)),
    # types, numbers and units
    ("bool_as_count", "true where a count is required", ("FAIL", "asset.missing_references"), asset("asset.missing_references", False), None, put("obs", "measurements", "activation_count", True)),
    ("count_as_bool", "1 where true is required", ("FAIL", "asset.solid"), asset("asset.solid", 1), None, put("obs", "measurements", "open_after_press", 1)),
    ("number_as_text", "\"90\" where 90 is required", ("FAIL", "asset.panel_width"), asset("asset.panel_width", "0.9"), None, put("obs", "measurements", "open_angle_deg", "90")),
    ("float_count", "1.0 where a whole count is required", ("FAIL", "asset.missing_references"), asset("asset.missing_references", 0.0), None, put("obs", "measurements", "activation_count", 1.0)),
    ("infinity", "Infinity as a measurement", ("FAIL", "asset.run-1.file"), literal("Infinity"), None, put("obs", "measurements", "open_angle_deg", math.inf)),
    ("overflow", "1e999, which parses to infinity", ("FAIL", "asset.run-1.file"), literal("1e999"), None, "overflow"),
    ("duplicate_key", "a failing value hidden behind a second key with the same name", ("FAIL", "asset.run-1.file"), duplicate_key, None, "duplicate_key"),
    ("wrong_unit", "the right number with the wrong unit", ("FAIL", "asset.panel_width"), asset("asset.panel_width", 0.9, "cm"), None, None),
    ("wrong_channel_unit", "radians in a degrees channel", ("FAIL", "runtime.run-1.units"), all_runs(lambda b, t: t["units"].update(angle="rad")), None, None),
    # evidence files
    ("no_such_file", "evidence that does not exist", ("FAIL", "runtime.run-1.log"), None, lambda f: (f / "bundle" / "run-1.log").unlink(), put("obs", "stages", "runtime", "evidence_ref", "logs/never-written.log")),
    ("empty_file", "an empty log", ("FAIL", "runtime.run-1.log"), lambda b: b.logs.update({"run-1": b""}), None, put("obs", "stages", "runtime", "evidence_ref", "logs/empty.log")),
    ("edited_evidence", "telemetry edited after its hash was recorded", ("FAIL", "runtime.run-2.telemetry_file"), None, edit_file("bundle/telemetry-run-2.json", lambda d: d + b" "), None),
    ("one_file_two_roles", "one log cited for two gates", ("FAIL", "runtime.run-1.log"), cite_twice, None, put("obs", "stages", "runtime", "evidence_ref", "synthetic fixture: build")),
    ("outside_bundle", "a reference that leaves the bundle", ("FAIL", "build.log"), outside, None, put("obs", "stages", "build", "evidence_ref", "../../elsewhere/build.log")),
    ("log_has_error", "the log of a passed run has an error line", ("FAIL", "runtime.run-3.log"), lambda b: b.logs.update({"run-3": b"start\nERROR: hinge not found\nRUN COMPLETE\n"}), None, None),
    ("log_cut_short", "a log without its success marker", ("FAIL", "runtime.run-3.log"), lambda b: b.logs.update({"run-3": b"start\nloading level\n"}), None, None),
    ("utf16_log", "an error hidden by a UTF-16 log", ("FAIL", "build.log"), lambda b: setattr(b, "build_log", "compiling\nerror T1: bad hinge\nBUILD OK\n".encode("utf-16")), None, None),
    ("too_much_noise", "an allowed noise line repeated beyond its limit", ("FAIL", "runtime.run-1.log"), lambda b: b.logs.update({"run-1": b"ERROR: no audio device\n" * 3 + b"RUN COMPLETE\n"}), None, None),
    # build binding
    ("source_changed", "source edited after the build", ("FAIL", "build.inputs_rehashed"), None, edit_file("source/src/door.toy", lambda d: d.replace(b"90", b"95")), None),
    ("source_added", "a source file added after the build", ("FAIL", "build.inputs_rehashed"), None, lambda f: (f / "source/src/patch.toy").write_bytes(b"new"), None),
    ("artifact_changed", "the binary was replaced after the build", ("FAIL", "build.artifacts_rehashed"), None, edit_file("artifacts/bin/door.bin", lambda d: d + b"x"), None),
    ("typed_build_id", "a build ID chosen by hand, the same everywhere", ("FAIL", "build.id_is_bound_to_hashes"), typed_id, None, None),
    ("old_binary_loaded", "the process loaded an older binary", ("FAIL", "runtime.run-1.loaded_files"), all_runs(lambda b, t: t["loaded"][0].update(sha1="0" * 40)), None, None),
    ("nonzero_exit", "the build returned 6 and is reported as passed", ("FAIL", "build.exit_code"), recorded(exit_code=6), None, None),
    ("exit_code_false", "exit code false, which equals 0 in many languages", ("FAIL", "build.exit_code"), recorded(exit_code=False), None, None),
    ("engine_mismatch", "another engine version, consistently", ("FAIL", "build.engine"), set_engine, None, put("obs", "engine_version", "another-engine")),
    # expectations
    ("expected_edited", "the expected angle edited to fit an 85 degree door", ("FAIL", "lock.expected_unchanged"), eighty_five, edit_file("expected.json", lambda d: d.replace(b'"value": 90', b'"value": 85')), "expected_edited"),
    ("tolerance_widened", "the tolerance widened to fit an 85 degree door", ("FAIL", "lock.contract_unchanged"), eighty_five, edit_file("contract.json", lambda d: d.replace(b'"tolerance": 0.1', b'"tolerance": 10')), "tolerance_widened"),
    ("relocked", "expectations changed and locked again after the run", ("FAIL", "challenge"), lambda b: (eighty_five(b), relock(b)), None, "expected_edited"),
    ("expected_nan", "NaN as an expectation", ("BAD", "expected"), None, edit_file("expected.json", lambda d: d.replace(b'"value": 90', b'"value": NaN')), "expected_nan"),
    ("negative_tolerance", "a negative tolerance", ("BAD", "contract"), bad_contract(lambda b: b.contract["gates"]["runtime"]["assertions"][3].update(tolerance=-1)), None, "negative_tolerance"),
    ("no_assertions", "an empty list of assertions", ("BAD", "contract"), bad_contract(lambda b: b.contract["gates"]["runtime"].update(assertions=[])), None, "no_assertions"),
    ("duplicate_assertion", "two assertions with one id", ("BAD", "contract"), bad_contract(lambda b: b.contract["gates"]["runtime"]["assertions"].append(dict(b.contract["gates"]["runtime"]["assertions"][0]))), None, "duplicate_assertion"),
    # time
    ("older_than_build", "telemetry recorded before the build", ("FAIL", "runtime.run-1.newer_than_build"), all_runs(older), None, None),
    ("from_the_future", "a timestamp in the future", ("FAIL", "runtime.run-1.newer_than_build"), all_runs(future), None, None),
    ("no_time_zone", "a timestamp without a time zone", ("FAIL", "runtime.run-1.newer_than_build"), all_runs(lambda b, t: t.update(started_at="2026-11-30T11:20:00")), None, None),
    ("time_runs_backwards", "sample times that go backward", ("FAIL", "runtime.run-1.press.series"), set_channel("press", "t", backwards), None, None),
    ("events_out_of_order", "event times that go backward", ("FAIL", "runtime.run-1.press.series"), all_runs(lambda b, t: scen(t)["events"][2].__setitem__(0, 0.1)), None, None),
    ("event_after_the_end", "an event after the recording ended", ("FAIL", "runtime.run-1.press.series"), all_runs(lambda b, t: scen(t)["events"][-1].__setitem__(0, 99.0)), None, None),
    ("dropped_sample", "one tick left out of the recording", ("FAIL", "runtime.run-1.press.series"), all_runs(lambda b, t: [scen(t)[c].pop(10) for c in UNITS]), None, None),
    ("nan_sample", "a null sample inside a series", ("FAIL", "runtime.run-1.press.series"), set_channel("press", "angle", lambda v: v[:5] + [None] + v[6:]), None, None),
    ("short_channel", "one channel shorter than the others", ("FAIL", "runtime.run-1.press.series"), set_channel("press", "angle", lambda v: v[:-1]), None, None),
    # repetition, replay and unrun checks
    ("replayed", "a recording from an earlier session", ("FAIL", "runtime.run-1.identity"), all_runs(old_session), None, None),
    ("one_run_three_times", "one run counted three times", ("FAIL", "runtime.runs_are_distinct"), None, "same_file", None),
    ("flaky", "one of three runs fires the event twice", ("FAIL", "activation_count"), fail_one, None, None),
    ("hidden_run", "the authorized third run is not reported", ("FAIL", "runtime.all_authorized_runs_reported"), forget_run, None, None),
    ("too_few_runs", "two runs where three are required", ("FAIL", "runtime.min_runs"), lambda b: setattr(b, "runs", b.runs[:2]), None, None),
    ("scenario_left_out", "one scenario was never recorded", ("FAIL", "runtime.run-1.scenarios"), all_runs(lambda b, t: t["scenarios"].pop()), None, None),
    ("skipped_check", "a skipped measurement in a gate that claims to have passed", ("NEEDS_REVIEW", "asset.solid"), asset("asset.solid", True, "bool", status="skipped"), None, put("obs", "measurements", "reset_closed", None)),
    ("not_run", "a gate that honestly was not run", ("NEEDS_REVIEW", "runtime.run"), lambda b: b.entries.update(runtime={"status": "not_run", "reason": "no engine on this machine"}), None, put("obs", "stages", "runtime", "status", "not_run")),
    ("status_unknown", "a gate with status unknown", ("FAIL", "asset.claim"), lambda b: b.entries.update(asset={"status": "unknown"}), None, put("obs", "stages", "asset", "status", "unknown")),
    ("wrong_implementation", "telemetry of another implementation", ("FAIL", "runtime.run-1.identity"), all_runs(other_implementation), None, None),
    ("state_without_motion", "state and events are right, the panel never moves", ("FAIL", "press_state"), all_runs(frozen_transform), None, None),
    ("too_many_retries", "four retries where two are allowed", ("FAIL", "budget.attempts"), extra_attempts, None, None),
    ("retry_without_reason", "a failed attempt with no reason", ("FAIL", "budget.attempts"), no_reason, None, None),
    ("no_attempt_record", "no record of attempts", ("NEEDS_REVIEW", "budget.attempts"), lambda b: setattr(b, "attempts", None), None, None),
]


def noise(b):
    b.logs["run-1"] = b"ERROR: no audio device\nRUN COMPLETE\n"


def one_retry(b):
    b.attempts = [{"n": 1, "outcome": "failed", "reason": "compile error, fixed", "started_at": at(-48), "finished_at": at(-47)}, {"n": 2, "outcome": "passed", "started_at": at(-40), "finished_at": at(-30)}]


def near(b):
    for t in b.telemetry.values():
        scen(t)["angle"] = [v + 0.04 if v > 1 else v for v in scen(t)["angle"]]


# Clean bundles that must pass.
CLEAN = [
    ("exact", "every value exactly as expected", None, None),
    ("within_tolerance", "0.04 degrees off everywhere", near, put("obs", "measurements", "open_angle_deg", 90.05)),
    ("allowed_noise", "one known noise line in a log", noise, None),
    ("one_retry", "a failed first attempt with a reason", one_retry, None),
    ("integer_for_number", "90 where a number is required", lambda b: [scen(t).__setitem__("angle", [int(v) if v == int(v) else v for v in scen(t)["angle"]]) for t in b.telemetry.values()], None),
]


def rewritten(b):
    """Expectations, lock, challenge and telemetry all redone for an 85 degree door, with plausible times and matching hashes."""
    eighty_five(b)
    for name in ("open_angle_deg", "peak_angle"):
        b.expected["values"][name]["value"] = 85
    b.expected["values"]["press_state"]["value"] = 0
    b.expected["series"]["press"]["angle"] = [min(v, 85.0) for v in b.expected["series"]["press"]["angle"]]
    next(a for a in b.contract["gates"]["runtime"]["assertions"] if a["id"] == "press_state")["probe"]["rules"]["open"]["equals"] = 85
    b.lock.update(contract_sha256=sha(dumps(b.contract)), expected_sha256=sha(dumps(b.expected)))
    b.challenge["lock_sha256"] = sha(dumps(b.lock))


# What no check inside the bundle can see. These pass, and the README says so.
KNOWN_MISSES = [
    ("fabricated", "a whole bundle written by hand, consistent in every hash and time", None, None),
    ("line_deleted_first", "an error line deleted from a log before its hash was recorded", None, None),
    ("history_rewritten", "expectations, lock, challenge and telemetry all rewritten together", rewritten, "expected_edited"),
]


def same_file(folder):
    """Run 1's telemetry written over runs 2 and 3, with every hash recorded as if that were right."""
    bundle = folder / "bundle"
    data = (bundle / "telemetry-run-1.json").read_bytes()
    evidence = json.loads((bundle / "evidence.json").read_text())
    for run in evidence["gates"]["runtime"]["runs"]:
        (bundle / run["telemetry"]["path"]).write_bytes(data)
        run["telemetry"]["sha256"] = sha(data)
    (bundle / "evidence.json").write_bytes(dumps(evidence))


def starter_inputs(trick):
    """(spec text, observed text, visible): visible is False when the starter's format cannot show the trick."""
    spec, observed = starter_base()
    clean = (json.dumps(spec), json.dumps(observed))
    if callable(trick):
        trick(spec, observed)
    elif trick == "expected_edited":
        observed["measurements"]["open_angle_deg"] = 85
        spec["assertions"][3]["expected"] = 85
    elif trick == "tolerance_widened":
        observed["measurements"]["open_angle_deg"] = 85
        spec["assertions"][3]["absolute_tolerance"] = 10
    elif trick == "expected_nan":
        spec["assertions"][3]["expected"] = math.nan
    elif trick == "negative_tolerance":
        spec["assertions"][3]["absolute_tolerance"] = -1
    elif trick == "no_assertions":
        spec["assertions"] = []
        observed["measurements"] = {}
    elif trick == "duplicate_assertion":
        spec["assertions"].append(dict(spec["assertions"][0]))
    texts = (json.dumps(spec), json.dumps(observed))
    if trick == "overflow":
        texts = (texts[0], texts[1].replace('"open_angle_deg": 90', '"open_angle_deg": 1e999'))
    if trick == "duplicate_key":
        texts = (texts[0], texts[1].replace('"open_angle_deg": 90', '"open_angle_deg": 85, "open_angle_deg": 90'))
    return (*texts, texts != clean)

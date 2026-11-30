#!/usr/bin/env python3
"""runtimegate: check an acceptance contract against observed evidence, in separate build, asset and runtime gates.

  python runtimegate.py lock CONTRACT EXPECTED --out LOCK
  python runtimegate.py stamp --root DIR --input GLOB... --artifacts-root DIR --artifact FILE... ... --out build.json
  python runtimegate.py challenge --lock LOCK --build build.json --runs 3 --out challenge.json
  python runtimegate.py check EVIDENCE --contract C --expected E --lock L [--source DIR] [--artifacts DIR] [--out report.json]
  python runtimegate.py compare EVIDENCE_A EVIDENCE_B --contract C --expected E --lock L [...] [--out compare.json]
  python runtimegate.py trim-log LOG --contract C --profile NAME --out TRIMMED [--scrub TEXT=REPLACEMENT...]

Exit codes: 0 PASS, 1 FAIL, 2 NEEDS_REVIEW (a required check is UNKNOWN), 3 bad input or usage.
Standard library only.
"""
import argparse
import fnmatch
import hashlib
import json
import math
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

PASS, FAIL, UNKNOWN, NA = "PASS", "FAIL", "UNKNOWN", "N/A"
GATES = ("build", "asset", "runtime", "packaged")
TYPES = ("number", "integer", "bool", "string", "list")
CLOCK_SKEW = timedelta(seconds=120)


class BadInput(Exception):
    """The contract, expectations, lock or command line cannot be used at all."""


class BadEvidence(Exception):
    """A piece of evidence is missing, malformed or not what it claims to be."""


# ---------------------------------------------------------------- strict reading and hashing

def _no_constant(name):
    raise ValueError(f"{name} is not a number")


def _finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"{text} is not finite")
    return value


def _no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate key {key!r}")
        out[key] = value
    return out


def strict_loads(text):
    """JSON without NaN, Infinity, overflowing floats or duplicate keys."""
    return json.loads(text, parse_constant=_no_constant, parse_float=_finite, object_pairs_hook=_no_duplicates)


def strict_load(path, error=BadInput):
    path = Path(path)
    try:
        return strict_loads(path.read_bytes().decode("utf-8"))
    except FileNotFoundError:
        raise error(f"{path.name}: file not found")
    except (ValueError, UnicodeDecodeError, OSError) as e:
        raise error(f"{path.name}: {e}")


def sha(path, mode="raw", algorithm="sha256"):
    """mode 'lf' hashes text with CRLF folded to LF, so a checkout on another system still matches."""
    data = Path(path).read_bytes()
    if mode == "lf":
        data = data.replace(b"\r\n", b"\n")
    elif mode != "raw":
        raise BadInput(f"unknown hash mode {mode!r}")
    return hashlib.new(algorithm, data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def inside(root, relative, allow_empty=False):
    """A regular file inside root, or BadEvidence. Evidence may not be empty; a source file may. Absolute paths, '..' and links that leave root are refused."""
    if not isinstance(relative, str) or not relative.strip():
        raise BadEvidence("evidence reference is empty")
    if "\\" in relative or re.match(r"^[A-Za-z]:", relative) or PurePosixPath(relative).is_absolute() or ".." in PurePosixPath(relative).parts:
        raise BadEvidence(f"{relative}: must be a relative path inside the bundle")
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise BadEvidence(f"{relative}: leaves the bundle")
    if not path.is_file():
        raise BadEvidence(f"{relative}: no such file")
    if path.stat().st_size == 0 and not allow_empty:
        raise BadEvidence(f"{relative}: empty file")
    return path


def now_utc():
    return datetime.now(timezone.utc)


def iso(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_time(text, what):
    if not isinstance(text, str):
        raise BadEvidence(f"{what}: missing timestamp")
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise BadEvidence(f"{what}: {text!r} is not an ISO 8601 time")
    if moment.tzinfo is None:
        raise BadEvidence(f"{what}: {text!r} has no time zone")
    return moment.astimezone(timezone.utc)


def is_number(x):
    return type(x) in (int, float) and math.isfinite(x)


def is_int(x):
    return type(x) is int


# ---------------------------------------------------------------- the contract and the locked expectations

PROBES = {
    "measurement": (), "sample": ("scenario", "channel", "t"), "final": ("scenario", "channel"),
    "max": ("scenario", "channel"), "min": ("scenario", "channel"), "max_abs": ("scenario", "channel"),
    "peak_rate": ("scenario", "channel"), "series_max_error": ("scenario", "channel"),
    "channel_difference": ("scenario", "a", "b"), "state_motion": ("scenario", "state", "channel", "rules", "band"),
    "event_count": ("scenario", "event"), "event_time": ("scenario", "event", "index"),
    "event_interval": ("scenario", "from", "to"), "event_order": ("scenario",),
}
DERIVED = {"atan2_deg": (2, lambda a, b: math.degrees(math.atan2(a, b))), "hypot": (2, math.hypot)}


def assertions_of(contract, gate):
    return contract["gates"].get(gate, {}).get("assertions", [])


def validate_contract(c):
    def need(ok, why):
        if not ok:
            raise BadInput(f"contract: {why}")
    need(isinstance(c, dict) and c.get("schema") == "runtimegate.contract/1", "schema must be runtimegate.contract/1")
    need(isinstance(c.get("id"), str) and c["id"], "id is missing")
    need(isinstance(c.get("engines"), list) and c["engines"], "engines is empty")
    for e in c["engines"]:
        need(isinstance(e.get("name"), str) and isinstance(e.get("version"), str) and e["version"], "every engine needs a name and a version")
        for profile in e.get("log_profiles", {}).values():
            need(profile in c.get("log_profiles", {}), f"log profile {profile!r} is not defined")
    for name, p in c.get("log_profiles", {}).items():
        need(p.get("must_contain"), f"log profile {name!r} requires no marker, so an empty log would pass it")
        for pattern in p.get("must_contain", []) + p.get("must_not_match", []) + [a.get("pattern") for a in p.get("allow", [])]:
            try:
                re.compile(pattern)
            except (re.error, TypeError) as e:
                raise BadInput(f"contract: log profile {name!r}: bad pattern {pattern!r}: {e}")
        for a in p.get("allow", []):
            need(a.get("reason") and is_int(a.get("max")) and a["max"] >= 0, f"log profile {name!r}: an allowed line needs a reason and a maximum count")
    gates = c.get("gates", {})
    need(set(gates) <= set(GATES) and all(g in gates for g in ("build", "asset", "runtime")), "gates must name build, asset and runtime")
    scenarios = c.get("scenarios", [])
    ids = [s.get("id") for s in scenarios]
    need(len(set(ids)) == len(ids), "duplicate scenario id")
    for s in scenarios:
        need(is_int(s.get("ticks")) and s["ticks"] > 0, f"scenario {s.get('id')}: ticks must be a positive integer")
        need(s.get("dt_pattern") and all(is_int(a) and is_int(b) and a > 0 and b > 0 for a, b in s["dt_pattern"]), f"scenario {s['id']}: dt_pattern")
    need(is_number(c.get("time_tolerance", 0.001)) and c.get("time_tolerance", 0.001) > 0, "time_tolerance")
    channels = set(c.get("units", {})) | {d["channel"] for d in c.get("derived", [])}
    for d in c.get("derived", []):
        need(d.get("op") in DERIVED and len(d.get("args", [])) == DERIVED[d["op"]][0] and all(a in c.get("units", {}) for a in d["args"]), f"derived channel {d.get('channel')}")
    seen = set()
    for gate in GATES:
        for a in assertions_of(c, gate):
            i = a.get("id")
            need(isinstance(i, str) and i, "an assertion has no id")
            need(i not in seen, f"duplicate assertion id {i}")
            seen.add(i)
            need(a.get("type") in TYPES, f"{i}: type must be one of {TYPES}")
            need(isinstance(a.get("unit"), str) and a["unit"], f"{i}: unit is missing")
            if a["type"] == "number":
                need(is_number(a.get("tolerance")) and a["tolerance"] >= 0, f"{i}: a number needs a tolerance of 0 or more")
            probe = a.get("probe", {})
            kind = probe.get("kind")
            need(kind in PROBES and all(k in probe for k in PROBES[kind]), f"{i}: probe {kind!r} is unknown or incomplete")
            need((kind == "measurement") == (gate == "asset"), f"{i}: probe {kind!r} does not belong in the {gate} gate")
            if "scenario" in probe:
                need(probe["scenario"] in ids, f"{i}: scenario {probe['scenario']!r} is not in the contract")
            for key in ("channel", "a", "b", "state"):
                if key in probe:
                    need(probe[key] in channels, f"{i}: channel {probe[key]!r} is not in the contract")
            if "event" in probe:
                need(probe["event"] in c.get("events", []), f"{i}: event {probe['event']!r} is not in the contract")
    need(assertions_of(c, "asset"), "the asset gate has no assertions")
    need(assertions_of(c, "runtime"), "the runtime gate has no assertions")
    need(is_int(gates["runtime"].get("min_runs", 1)) and gates["runtime"].get("min_runs", 1) >= 1, "min_runs must be 1 or more")
    limits = c.get("limits", {})
    need(is_int(limits.get("max_retries")) and limits["max_retries"] >= 0, "limits.max_retries must be an integer")
    return c


def right_type(value, kind):
    if kind == "number":
        return is_number(value)
    if kind == "integer":
        return is_int(value)
    if kind == "bool":
        return type(value) is bool
    if kind == "string":
        return type(value) is str
    return type(value) is list and all(type(v) is str for v in value)


def validate_expected(contract, expected):
    """Every assertion has exactly one expectation of the right type and unit, and nothing else is expected."""
    if not isinstance(expected, dict) or expected.get("schema") != "runtimegate.expected/1":
        raise BadInput("expected: schema must be runtimegate.expected/1")
    if expected.get("contract_id") != contract["id"]:
        raise BadInput("expected: written for another contract")
    values = expected.get("values", {})
    wanted = {a["id"]: a for g in GATES for a in assertions_of(contract, g)}
    missing, extra = sorted(set(wanted) - set(values)), sorted(set(values) - set(wanted))
    if missing or extra:
        raise BadInput(f"expected: ids do not match the contract; missing {missing[:4]}, unexpected {extra[:4]}")
    for i, a in wanted.items():
        v = values[i]
        if not isinstance(v, dict) or not right_type(v.get("value"), a["type"]):
            raise BadInput(f"expected: {i} is not a {a['type']}")
        if v.get("unit") != a["unit"]:
            raise BadInput(f"expected: {i} has unit {v.get('unit')!r}, the contract says {a['unit']!r}")
    for a in wanted.values():
        if a["probe"]["kind"] == "series_max_error":
            s = expected.get("series", {}).get(a["probe"]["scenario"], {}).get(a["probe"]["channel"])
            ticks = next(x["ticks"] for x in contract["scenarios"] if x["id"] == a["probe"]["scenario"])
            if not isinstance(s, list) or len(s) != ticks + 1 or not all(is_number(x) for x in s):
                raise BadInput(f"expected: {a['id']} needs a finite series of {ticks + 1} values")
    return expected


def make_lock(contract_path, expected_path):
    validate_expected(validate_contract(strict_load(contract_path)), strict_load(expected_path))
    return {"schema": "runtimegate.lock/1", "locked_at": iso(now_utc()), "hash_mode": "lf",
            "contract_sha256": sha(contract_path, "lf"), "expected_sha256": sha(expected_path, "lf")}


# ---------------------------------------------------------------- build records and challenges

def expand(root, globs):
    """Files under root that match any pattern, as sorted posix paths. A pattern that starts with '!' removes matches."""
    root = Path(root)
    files = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    keep = [f for f in files if any(fnmatch.fnmatchcase(f, g) for g in globs if not g.startswith("!"))]
    return sorted(f for f in keep if not any(fnmatch.fnmatchcase(f, g[1:]) for g in globs if g.startswith("!")))


def build_identity(record):
    """The build ID is a hash of everything that went in and came out. It is never chosen by hand."""
    body = {k: record.get(k) for k in ("engine", "toolchain", "command", "input_globs", "inputs", "external")}
    body["artifacts"] = [{k: a.get(k) for k in ("path", "sha256", "bytes", "runtime")} for a in record.get("artifacts", [])]
    return "rg-" + hashlib.sha256(canonical(body)).hexdigest()[:24]


def make_build(source, globs, artifacts_root, artifacts, engine, toolchain, command, exit_code, seconds=None, external=(), text_mode="lf", data_artifacts=()):
    inputs = [{"path": f, "mode": text_mode, "sha256": sha(Path(source) / f, text_mode)} for f in expand(source, globs)]
    if not inputs:
        raise BadInput("stamp: no input file matches the patterns")
    outputs = []
    for f in list(artifacts) + list(data_artifacts):
        p = Path(artifacts_root) / f
        if not p.is_file():
            raise BadInput(f"stamp: artifact {f} does not exist")
        outputs.append({"path": f, "sha256": sha(p), "sha1": sha(p, "raw", "sha1"), "bytes": p.stat().st_size, "runtime": f in artifacts})
    record = {"schema": "runtimegate.build/1", "engine": engine, "toolchain": toolchain, "command": command, "exit_code": exit_code,
              "input_globs": list(globs), "inputs": inputs, "artifacts": outputs, "external": list(external),
              "created_at": iso(now_utc())}
    if seconds is not None:
        record["seconds"] = round(seconds, 2)
    record["build_id"] = build_identity(record)
    return record


def make_challenge(lock_path, build, runs):
    return {"schema": "runtimegate.challenge/1", "issued_at": iso(now_utc()), "build_id": build["build_id"],
            "lock_sha256": sha(lock_path, "lf"), "nonces": {f"run-{k + 1}": secrets.token_hex(16) for k in range(runs)}}


# ---------------------------------------------------------------- logs

def read_log(path):
    data = Path(path).read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if data.count(b"\0") > len(data) // 50:
        raise BadEvidence("log is not readable text")
    return data.decode("utf-8-sig", errors="replace")


def scan_log(text, profile):
    """Returns (problems, allowed). A problem is a forbidden line or a missing marker."""
    problems, allowed = [], {}
    lines = text.splitlines()
    rules = [(a, re.compile(a["pattern"])) for a in profile.get("allow", [])]
    for pattern in profile.get("must_not_match", []):
        rx = re.compile(pattern)
        for number, line in enumerate(lines, 1):
            if not rx.search(line):
                continue
            hit = next((a for a, r in rules if r.search(line)), None)
            if hit:
                allowed.setdefault(hit["pattern"], {"reason": hit["reason"], "max": hit["max"], "lines": set()})["lines"].add(number)
            else:
                problems.append(f"line {number}: {line.strip()[:160]}")
    for pattern, a in allowed.items():
        a["count"] = len(a.pop("lines"))
        if a["count"] > a["max"]:
            problems.append(f"allowed line {pattern!r} appears {a['count']} times, at most {a['max']}")
    for pattern in profile.get("must_contain", []):
        if not re.search(pattern, text, re.M):
            problems.append(f"missing marker: {pattern}")
    return problems, allowed


# ---------------------------------------------------------------- telemetry probes

def scenario_channels(contract, record):
    """Raw channels plus derived ones, for one recorded scenario."""
    out = {k: record.get(k) for k in contract["units"]}
    for d in contract.get("derived", []):
        op = DERIVED[d["op"]][1]
        out[d["channel"]] = [op(*row) for row in zip(*(record[a] for a in d["args"]))]
    return out


def expand_runs(value):
    """A channel may be written as {"rle": [[value, count], ...]}. Anything else is returned as it is."""
    if not isinstance(value, dict):
        return value
    runs = value.get("rle")
    if set(value) != {"rle"} or not isinstance(runs, list) or not all(isinstance(r, list) and len(r) == 2 and is_int(r[1]) and 0 < r[1] <= 10 ** 6 for r in runs):
        raise BadEvidence("run-length channel is malformed")
    return [v for v, n in runs for _ in range(n)]


def in_window(t, values, window):
    return [v for x, v in zip(t, values) if window is None or window[0] <= x <= window[1]]


def probe_value(contract, expected, assertion, record, states):
    p = assertion["probe"]
    kind = p["kind"]
    t = record["t"]
    if kind.startswith("event"):
        events = record["events"]
        if kind == "event_order":
            return [name for _, name in events]
        if kind == "event_count":
            return sum(name == p["event"] for _, name in events)
        def when(name, index):
            times = [x for x, n in events if n == name]
            if index >= len(times):
                raise BadEvidence(f"event {name!r} number {index} never happened")
            return times[index]
        if kind == "event_time":
            return when(p["event"], p["index"])
        return when(*p["to"]) - when(*p["from"])
    ch = scenario_channels(contract, record)
    if kind == "channel_difference":
        return max(abs(a - b) for a, b in zip(ch[p["a"]], ch[p["b"]]))
    v = ch[p["channel"]]
    if kind == "sample":
        i = min(range(len(t)), key=lambda k: abs(t[k] - p["t"]))
        if abs(t[i] - p["t"]) > contract["time_tolerance"]:
            raise BadEvidence(f"no sample at t = {p['t']}")
        value = v[i]
        return states[value] if contract["units"].get(p["channel"]) == "enum" else value
    if kind == "final":
        return v[-1]
    if kind in ("max", "min", "max_abs"):
        w = in_window(t, v, p.get("window"))
        if not w:
            raise BadEvidence("no sample in the window")
        return {"max": max, "min": min, "max_abs": lambda x: max(map(abs, x))}[kind](w)
    if kind == "peak_rate":
        return max(abs((b - a) / (y - x)) for a, b, x, y in zip(v, v[1:], t, t[1:]))
    if kind == "series_max_error":
        return max(abs(a - b) for a, b in zip(v, expected["series"][p["scenario"]][p["channel"]]))
    if kind == "state_motion":
        s = [states[i] for i in ch[p["state"]]]
        bad = 0
        for k, name in enumerate(s):
            rule = p["rules"].get(name)
            if rule is None:
                bad += 1
            elif "equals" in rule:
                bad += abs(v[k] - rule["equals"]) > p["band"]
            elif k and s[k - 1] == name:
                bad += (v[k] - v[k - 1]) * rule["slope"] < -p["band"]
        return bad
    raise BadInput(f"probe {kind}")


def judge(assertion, want, value):
    """(status, detail) for one observed value against one locked expectation."""
    if not right_type(value, assertion["type"]):
        return FAIL, f"observed {value!r} ({type(value).__name__}) is not a {assertion['type']}"
    if assertion["type"] == "number":
        off = abs(value - want)
        return (PASS if off <= assertion["tolerance"] else FAIL), f"observed {value:.6g}, expected {want:.6g} +/- {assertion['tolerance']:g} {assertion['unit']}"
    return (PASS if value == want else FAIL), f"observed {value!r}, expected {want!r}"


# ---------------------------------------------------------------- the check

class Checker:
    def __init__(self, evidence_path, contract_path, expected_path, lock_path, source=None, artifacts=None, now=None, release=False, trust_lock=None):
        self.path = Path(evidence_path)
        if self.path.is_dir():
            self.path = self.path / "evidence.json"
        self.root = self.path.parent
        self.contract = validate_contract(strict_load(contract_path))
        # Integrity of the expectations is judged below. A malformed file cannot be judged at all.
        self.expected = validate_expected(self.contract, strict_load(expected_path))
        self.lock = strict_load(lock_path)
        if self.lock.get("schema") != "runtimegate.lock/1":
            raise BadInput("lock: schema must be runtimegate.lock/1")
        self.paths = {"contract": contract_path, "expected": expected_path, "lock": lock_path}
        self.source, self.artifacts = source, artifacts
        self.now = now or now_utc()
        self.release, self.trust_lock = release, trust_lock
        self.checks, self.results, self.cited = [], {}, {}
        self.evidence = self.build = self.challenge = None
        self.telemetry = []

    def add(self, gate, name, status, detail="", required=True, **extra):
        self.checks.append({"gate": gate, "name": name, "status": status, "required": bool(required), "detail": detail, **extra})
        return status

    def require(self, gate, name, function, good=""):
        """Runs function. BadEvidence becomes a FAIL, anything else it returns is kept."""
        try:
            value = function()
        except BadEvidence as e:
            self.add(gate, name, FAIL, str(e))
            return None
        self.add(gate, name, PASS, good)
        return value

    def cite(self, role, ref):
        """A referenced file: inside the bundle, non-empty, hash as recorded, and not already used for another role."""
        if not isinstance(ref, dict):
            raise BadEvidence(f"{role}: no reference")
        path = inside(self.root, ref.get("path"))
        mode = ref.get("mode", "raw")
        if mode not in ("raw", "lf"):
            raise BadEvidence(f"{role}: unknown hash mode {mode!r}")
        got = sha(path, mode)
        if got != ref.get("sha256"):
            raise BadEvidence(f"{ref['path']}: hash {got[:12]} does not match the recorded {str(ref.get('sha256'))[:12]}")
        other = self.cited.setdefault(got, role)
        if other != role:
            raise BadEvidence(f"{ref['path']}: the same content is already the evidence for {other}")
        return path

    def run(self):
        try:
            self.evidence = strict_load(self.path, BadEvidence)
            if not isinstance(self.evidence, dict) or self.evidence.get("schema") != "runtimegate.evidence/1":
                raise BadEvidence("evidence: schema must be runtimegate.evidence/1")
        except BadEvidence as e:
            if not self.path.exists():
                raise BadInput(str(e))
            self.add("evidence", "evidence.readable", FAIL, str(e))
            return self.report()
        self.check_lock()
        self.check_build()
        self.check_challenge()
        self.check_asset()
        self.check_runs("runtime")
        self.check_packaged()
        self.check_budget()
        return self.report()

    # -- lock

    def check_lock(self):
        e = self.evidence
        self.add("lock", "lock.contract_unchanged", PASS if sha(self.paths["contract"], "lf") == self.lock.get("contract_sha256") else FAIL, "contract hash against the lock")
        self.add("lock", "lock.expected_unchanged", PASS if sha(self.paths["expected"], "lf") == self.lock.get("expected_sha256") else FAIL, "expected results hash against the lock")
        same = e.get("contract_id") == self.contract["id"] and e.get("contract_sha256") == self.lock.get("contract_sha256") and e.get("expected_sha256") == self.lock.get("expected_sha256")
        self.add("lock", "lock.evidence_names_this_lock", PASS if same else FAIL, "evidence was collected for this contract and these expectations")
        if self.trust_lock:
            self.add("lock", "lock.matches_trusted_hash", PASS if sha(self.paths["lock"], "lf") == self.trust_lock else FAIL, "lock file against the hash the reviewer supplied")
        self.locked_at = self.require("lock", "lock.time", lambda: self.in_past(parse_time(self.lock.get("locked_at"), "lock"), "lock"))

    def in_past(self, moment, what):
        if moment > self.now + CLOCK_SKEW:
            raise BadEvidence(f"{what}: {iso(moment)} is in the future")
        if moment.year < 2000:
            raise BadEvidence(f"{what}: {iso(moment)} is not a plausible time")
        return moment

    # -- build gate

    def gate_entry(self, gate):
        entry = self.evidence.get("gates", {}).get(gate)
        if not isinstance(entry, dict):
            return None
        return entry

    def claim(self, gate, required=True):
        """The claimed status. Returns True when the gate should be examined."""
        entry = self.gate_entry(gate)
        if entry is None:
            self.add(gate, f"{gate}.present", FAIL if required else UNKNOWN, "no entry for this gate", required)
            return False
        status = entry.get("status")
        if status == "not_run":
            why = entry.get("reason")
            self.add(gate, f"{gate}.run", UNKNOWN if why else FAIL, f"NOT RUN: {why}" if why else "not run, and no reason given", required)
            return False
        if status != "passed":
            self.add(gate, f"{gate}.claim", FAIL, f"claimed status is {status!r}")
        return True

    def check_build(self):
        if not self.claim("build"):
            return
        entry = self.gate_entry("build")
        record = None

        def load():
            path = self.cite("build record", entry.get("record"))
            r = strict_load(path, BadEvidence)
            if r.get("schema") != "runtimegate.build/1":
                raise BadEvidence("build record: schema")
            return r
        record = self.require("build", "build.record", load, "build record present, hash matches")
        if record is None:
            return
        self.build = record

        def exit_code():
            if not is_int(record.get("exit_code")) or record["exit_code"] != 0:
                raise BadEvidence(f"exit code is {record.get('exit_code')!r}")
        self.require("build", "build.exit_code", exit_code, "exit code 0")

        def identity():
            got = build_identity(record)
            if record.get("build_id") != got:
                raise BadEvidence(f"recorded ID {record.get('build_id')!r}, recomputed {got}")
            if self.evidence.get("build_id") != got:
                raise BadEvidence(f"evidence names build {self.evidence.get('build_id')!r}, the record is {got}")
        self.require("build", "build.id_is_bound_to_hashes", identity, f"{record.get('build_id')} recomputed from {len(record.get('inputs', []))} inputs and {len(record.get('artifacts', []))} artifacts")

        self.engine = None

        def engine():
            e = record.get("engine") or {}
            for known in self.contract["engines"]:
                if e.get("name") == known["name"] and e.get("version") == known["version"]:
                    self.engine = known
                    return
            raise BadEvidence(f"engine {e.get('name')!r} {e.get('version')!r} is not in the contract")
        self.require("build", "build.engine", engine, f"{(record.get('engine') or {}).get('name')} {(record.get('engine') or {}).get('version')}")
        self.built_at = self.require("build", "build.time", lambda: self.in_past(parse_time(record.get("created_at"), "build"), "build"), str(record.get("created_at")))
        self.check_inputs(record)
        self.check_artifacts(record)
        self.check_log("build", "build", entry.get("log"), "build")

    def check_inputs(self, record):
        if self.source is None:
            self.add("build", "build.inputs_rehashed", UNKNOWN, "no source folder given, so the inputs were not compared")
            return

        def go():
            listed = {i["path"]: i for i in record.get("inputs", [])}
            if not listed:
                raise BadEvidence("no inputs recorded")
            found = expand(self.source, record.get("input_globs", []))
            extra, gone = sorted(set(found) - set(listed)), sorted(set(listed) - set(found))
            if extra or gone:
                raise BadEvidence(f"source files changed since the build: added {extra[:3]}, removed {gone[:3]}")
            for path, i in listed.items():
                if sha(inside(self.source, path, allow_empty=True), i.get("mode", "raw")) != i.get("sha256"):
                    raise BadEvidence(f"{path} changed after the build")
        self.require("build", "build.inputs_rehashed", go, f"{len(record.get('inputs', []))} source files match the build")

    def check_artifacts(self, record):
        artifacts = record.get("artifacts", [])
        if not artifacts:
            self.add("build", "build.artifacts_rehashed", FAIL, "the build lists no artifact")
            return
        absent, wrong = [], []
        for a in artifacts:
            try:
                path = inside(self.artifacts, a["path"], allow_empty=True) if self.artifacts else None
            except BadEvidence as e:
                if not str(e).endswith("no such file"):
                    self.add("build", "build.artifact_paths", FAIL, str(e))
                path = None
            if path is None:
                absent.append(a["path"])
            elif sha(path) != a.get("sha256"):
                wrong.append(a["path"])
        if wrong:
            self.add("build", "build.artifacts_rehashed", FAIL, f"changed after the build: {wrong[:3]}")
        elif absent:
            self.add("build", "build.artifacts_rehashed", UNKNOWN, f"{len(absent)} of {len(artifacts)} artifacts are not here to hash: {absent[:3]}")
        else:
            self.add("build", "build.artifacts_rehashed", PASS, f"{len(artifacts)} artifacts match the build")

    def check_log(self, gate, name, ref, purpose):
        if self.build is None or not getattr(self, "engine", None):
            self.add(gate, f"{name}.log", UNKNOWN, "no valid build record, so no log profile applies")
            return
        profile_name = self.engine.get("log_profiles", {}).get(purpose)
        if not profile_name:
            self.add(gate, f"{name}.log", UNKNOWN, f"the contract has no {purpose} log profile for this engine")
            return
        profile = self.contract["log_profiles"][profile_name]
        allowed = {}

        def go():
            path = self.cite(f"{name} log", ref)
            problems, hits = scan_log(read_log(path), profile)
            allowed.update(hits)
            if problems:
                raise BadEvidence(f"contradicts a pass ({len(problems)}): " + "; ".join(problems[:3]))
        self.require(gate, f"{name}.log", go, f"profile {profile_name}: markers present, no error line")
        for pattern, a in allowed.items():
            self.add(gate, f"{name}.log_allowed", PASS, f"{a['count']} line(s) allowed: {a['reason']}", required=False)
        cut = (ref or {}).get("trimmed_from") if isinstance(ref, dict) else None
        if cut:
            self.add(gate, f"{name}.log_is_complete", UNKNOWN, f"trimmed from {cut.get('lines')} lines (sha256 {str(cut.get('sha256'))[:12]}); the full log is not here, its scan found {cut.get('problems')} problems when recorded")

    # -- challenge

    def check_challenge(self):
        def go():
            c = strict_load(self.cite("challenge", self.evidence.get("challenge")), BadEvidence)
            if c.get("schema") != "runtimegate.challenge/1" or not isinstance(c.get("nonces"), dict) or not c["nonces"]:
                raise BadEvidence("challenge: schema or nonces")
            if len(set(c["nonces"].values())) != len(c["nonces"]) or not all(isinstance(n, str) and len(n) >= 16 for n in c["nonces"].values()):
                raise BadEvidence("challenge: nonces must be distinct and at least 16 characters")
            if c.get("lock_sha256") != sha(self.paths["lock"], "lf"):
                raise BadEvidence("challenge was issued for another lock: the expectations were re-locked after the runs")
            if self.build and c.get("build_id") != self.build.get("build_id"):
                raise BadEvidence("challenge was issued for another build")
            issued = self.in_past(parse_time(c.get("issued_at"), "challenge"), "challenge")
            if self.locked_at and issued < self.locked_at:
                raise BadEvidence("expectations were locked after the runs were authorized")
            if getattr(self, "built_at", None) and issued < self.built_at:
                raise BadEvidence("challenge is older than the build")
            c["_issued"] = issued
            return c
        self.challenge = self.require("lock", "challenge", go, "issued after the lock and the build, for this lock and this build")

    def check_header(self, gate, name, doc, run_id, schema="runtimegate.telemetry/1"):
        """Identity of one observed document: implementation, build, engine, nonce, loaded files, units of time."""
        e, b = self.evidence, self.build or {}

        def identity():
            if doc.get("schema") != schema:
                raise BadEvidence("schema")
            if not e.get("implementation") or doc.get("implementation") != e["implementation"]:
                raise BadEvidence(f"recorded by {doc.get('implementation')!r}, evidence is for {e.get('implementation')!r}")
            if not b.get("build_id") or doc.get("build_id") != b["build_id"]:
                raise BadEvidence(f"recorded on build {doc.get('build_id')!r}, not {b.get('build_id')!r}")
            de, be = doc.get("engine") or {}, b.get("engine") or {}
            if not be.get("version") or (de.get("name"), de.get("version")) != (be.get("name"), be.get("version")):
                raise BadEvidence(f"recorded on engine {de.get('name')!r} {de.get('version')!r}")
            if doc.get("run_id") != run_id:
                raise BadEvidence(f"run id {doc.get('run_id')!r}, expected {run_id!r}")
            if not self.challenge or self.challenge["nonces"].get(run_id) != doc.get("nonce"):
                raise BadEvidence("nonce does not answer this challenge (a recording from another session)")
        self.require(gate, f"{name}.identity", identity, "implementation, build, engine, run and nonce agree")

        def fresh():
            started = self.in_past(parse_time(doc.get("started_at"), "started_at"), "started_at")
            finished = self.in_past(parse_time(doc.get("finished_at"), "finished_at"), "finished_at")
            if finished < started:
                raise BadEvidence("finished before it started")
            if getattr(self, "built_at", None) is None:
                raise BadEvidence("no build time to compare with")
            if started < self.built_at:
                raise BadEvidence(f"recorded at {iso(started)}, before the build at {iso(self.built_at)}")
            if self.challenge and started < self.challenge["_issued"]:
                raise BadEvidence("recorded before the challenge was issued")
            return started, finished
        times = self.require(gate, f"{name}.newer_than_build", fresh, "recorded after the build, the lock and the challenge")

        def loaded():
            known = {Path(a["path"]).name: a for a in b.get("artifacts", [])}
            names = set()
            if not isinstance(doc.get("loaded"), list) or not doc["loaded"]:
                raise BadEvidence("no record of the files the process loaded")
            for item in doc["loaded"]:
                a = known.get(item.get("name"))
                if a is None:
                    raise BadEvidence(f"loaded {item.get('name')!r}, which is not an artifact of this build")
                algorithm = "sha256" if "sha256" in item else "sha1"
                if not item.get(algorithm) or item[algorithm] != a.get(algorithm):
                    raise BadEvidence(f"loaded a different {item['name']} from the one that was built")
                names.add(item["name"])
            missing = sorted(n for n, a in known.items() if a.get("runtime") and n not in names)
            if missing:
                raise BadEvidence(f"never loaded: {missing[:3]}")
        self.require(gate, f"{name}.loaded_files", loaded, "the process loaded the artifacts of this build")
        return times

    # -- asset gate

    def check_asset(self):
        wanted = {a["id"]: a for a in assertions_of(self.contract, "asset")}
        required = self.contract["gates"]["asset"].get("required", True)
        if not self.claim("asset", required):
            for i in wanted:
                self.record(i, "asset", [(UNKNOWN, "asset gate not run", None)], required)
            return
        reports = self.gate_entry("asset").get("reports")
        if not isinstance(reports, list) or not reports:
            self.add("asset", "asset.reports", FAIL, "claims to have run but has no report")
            reports = []
        outcome = {i: [] for i in wanted}
        for ref in reports:
            run_id = ref.get("run_id") if isinstance(ref, dict) else None
            name = f"asset.{run_id}"
            doc = self.require("asset", f"{name}.file", lambda: strict_load(self.cite(f"asset report {run_id}", ref), BadEvidence), "report present, hash matches")
            if doc is None:
                for i in wanted:
                    outcome[i].append((UNKNOWN, "no readable report", None))
                continue
            self.check_header("asset", name, doc, run_id)
            got = doc.get("measurements") if isinstance(doc.get("measurements"), dict) else {}
            missing, extra = sorted(set(wanted) - set(got)), sorted(set(got) - set(wanted))
            self.add("asset", f"{name}.ids", FAIL if missing or extra else PASS, f"missing {missing[:3]}, unexpected {extra[:3]}" if missing or extra else f"{len(got)} assertion ids, as in the contract")
            for i, a in wanted.items():
                m = got.get(i)
                if not isinstance(m, dict) or "value" not in m:
                    outcome[i].append((FAIL, "reported as run but has no measurement", None))
                elif m.get("status") in ("skipped", "not_run", "unknown"):
                    outcome[i].append((UNKNOWN, f"measurement is {m['status']}", None))
                elif m.get("unit") != a["unit"]:
                    outcome[i].append((FAIL, f"unit {m.get('unit')!r}, contract says {a['unit']!r}", m["value"]))
                else:
                    outcome[i].append((*judge(a, self.expected["values"][i]["value"], m["value"]), m["value"]))
        for i in wanted:
            self.record(i, "asset", outcome[i] or [(UNKNOWN, "no report", None)], required)

    def record(self, assertion_id, gate, outcomes, required):
        """Combines one assertion over repeated runs. Mixed results are flaky, and flaky is a failure."""
        statuses = [s for s, _, _ in outcomes]
        numbers = [v for _, _, v in outcomes if is_number(v)]
        passed = statuses.count(PASS)
        out = {"gate": gate, "runs": len(outcomes), "passed_runs": passed, "pass_rate": round(passed / len(outcomes), 4), "values": [v for _, _, v in outcomes],
               "spread": (max(numbers) - min(numbers)) if len(numbers) > 1 else None, "flaky": PASS in statuses and FAIL in statuses}
        if FAIL in statuses:
            detail = next(d for s, d, _ in outcomes if s == FAIL)
            status = FAIL
            if out["flaky"]:
                detail = f"flaky: passed {passed} of {len(outcomes)} runs; {detail}"
        elif UNKNOWN in statuses:
            status, detail = UNKNOWN, next(d for s, d, _ in outcomes if s == UNKNOWN)
        else:
            status, detail = PASS, outcomes[0][1]
        out.update(status=status, detail=detail)
        self.results[assertion_id] = out
        self.add(gate, assertion_id, status, detail, required, kind="assertion")

    # -- runtime gate

    def check_runs(self, gate, required=None):
        spec = self.contract["gates"][gate]
        required = spec.get("required", True) if required is None else required
        wanted = assertions_of(self.contract, "runtime")
        prefix = "" if gate == "runtime" else gate + ":"
        if not self.claim(gate, required):
            for a in wanted:
                if gate == "runtime":
                    self.record(a["id"], gate, [(UNKNOWN, f"{gate} gate not run", None)], required)
            return
        runs = self.gate_entry(gate).get("runs")
        runs = runs if isinstance(runs, list) else []
        need = spec.get("min_runs", 1)
        self.add(gate, f"{gate}.min_runs", PASS if len(runs) >= need else FAIL, f"{len(runs)} runs, the contract asks for {need}", required)
        ids = [r.get("run_id") for r in runs if isinstance(r, dict)]
        hashes = [(r.get("telemetry") or {}).get("sha256") for r in runs if isinstance(r, dict)]
        distinct = len(set(ids)) == len(runs) and len(set(hashes)) == len(runs)
        self.add(gate, f"{gate}.runs_are_distinct", PASS if distinct else FAIL, "every run has its own id and its own telemetry" if distinct else "a run was counted twice", required)
        unused = sorted(set((self.challenge or {}).get("nonces", {})) - set(ids)) if gate == "runtime" and self.challenge else []
        self.add(gate, f"{gate}.all_authorized_runs_reported", FAIL if unused else PASS, f"authorized but not reported: {unused}" if unused else "no authorized run is missing", required)
        outcome = {a["id"]: [] for a in wanted}
        for r in runs:
            run_id = r.get("run_id") if isinstance(r, dict) else None
            good = self.check_one_run(gate, run_id, r if isinstance(r, dict) else {})
            for a in wanted:
                i = a["id"]
                want = self.expected["values"][i]["value"]
                sid = a["probe"]["scenario"]
                if sid not in good:
                    outcome[i].append((UNKNOWN, f"{run_id}: no valid telemetry for scenario {sid}", None))
                    continue
                record, states = good[sid]
                try:
                    value = probe_value(self.contract, self.expected, a, record, states)
                    if type(value) is float and not math.isfinite(value):
                        raise BadEvidence("not finite")
                    outcome[i].append((*judge(a, want, value), round(value, 9) if type(value) is float else value))
                except BadEvidence as e:
                    outcome[i].append((FAIL, f"{run_id}: {e}", None))
        for a in wanted:
            if gate == "runtime":
                self.record(a["id"], gate, outcome[a["id"]] or [(UNKNOWN, "no runs", None)], required)
            else:
                bad = [d for s, d, _ in outcome[a["id"]] if s != PASS]
                self.add(gate, prefix + a["id"], FAIL if bad else PASS if outcome[a["id"]] else UNKNOWN, bad[0] if bad else "", required)

    def check_one_run(self, gate, run_id, run):
        name = f"{gate}.{run_id}"

        def exit_code():
            if not is_int(run.get("exit_code")) or run["exit_code"] != 0:
                raise BadEvidence(f"exit code is {run.get('exit_code')!r}")
        self.require(gate, f"{name}.exit_code", exit_code, "exit code 0")
        self.check_log(gate, name, run.get("log"), "runtime")
        doc = self.require(gate, f"{name}.telemetry_file", lambda: strict_load(self.cite(f"{gate} telemetry {run_id}", run.get("telemetry")), BadEvidence), "telemetry present, hash matches, strict JSON")
        if doc is None:
            return {}
        times = self.check_header(gate, name, doc, run_id)

        def bracket():
            a = parse_time(run.get("started_at"), "run started_at")
            z = parse_time(run.get("finished_at"), "run finished_at")
            if z < a:
                raise BadEvidence("run finished before it started")
            if times and (times[0] < a - CLOCK_SKEW or times[1] > z + CLOCK_SKEW):
                raise BadEvidence("telemetry was recorded outside the run")
        self.require(gate, f"{name}.inside_the_run", bracket, "telemetry lies inside the recorded run")

        def units():
            if doc.get("units") != self.contract["units"]:
                wrong = {k: v for k, v in (doc.get("units") or {}).items() if self.contract["units"].get(k) != v}
                raise BadEvidence(f"units differ from the contract: {wrong or 'missing channel'}")
        unit_ok = self.require(gate, f"{name}.units", lambda: units() or True, "units as in the contract")

        states = doc.get("states", [])
        if self.contract.get("states"):
            self.add(gate, f"{name}.states", PASS if states == self.contract["states"] else FAIL, "state names as in the contract")
            states = self.contract["states"]
        records = [s for s in doc.get("scenarios", []) if isinstance(s, dict)]
        got = [s.get("id") for s in records]
        wanted = [s["id"] for s in self.contract["scenarios"]]
        same = sorted(map(str, got)) == sorted(wanted)
        self.add(gate, f"{name}.scenarios", PASS if same else FAIL,
                 "every scenario recorded once" if same else f"missing {sorted(set(wanted) - set(got))[:3]}, unexpected or repeated {[g for g in got if g not in wanted or got.count(g) > 1][:3]}")
        good = {}
        for spec in self.contract["scenarios"]:
            mine = [s for s in records if s.get("id") == spec["id"]]
            if len(mine) != 1:
                continue
            ok = self.require(gate, f"{name}.{spec['id']}.series", lambda: self.check_series(spec, mine[0], len(states)) or True, f"{spec['ticks'] + 1} samples on the contract's clock, events in order")
            if ok and unit_ok:
                good[spec["id"]] = (mine[0], states)
        self.telemetry.append((gate, run_id, good))
        return good

    def check_series(self, spec, record, state_count):
        c = self.contract
        size = spec["ticks"] + 1
        for channel, unit in c["units"].items():
            v = record[channel] = expand_runs(record.get(channel))
            if not isinstance(v, list):
                raise BadEvidence(f"channel {channel} is missing")
            if len(v) != size:
                raise BadEvidence(f"channel {channel} has {len(v)} samples, expected {size}")
            for k, x in enumerate(v):
                ok = type(x) is bool if unit == "bool" else (is_int(x) and 0 <= x < state_count) if unit == "enum" else is_number(x)
                if not ok:
                    raise BadEvidence(f"channel {channel} sample {k} is {x!r}, not a valid {unit}")
        t = record["t"]
        clock = 0.0
        for k in range(size):
            if k and t[k] <= t[k - 1]:
                raise BadEvidence(f"time does not increase at sample {k}")
            if abs(t[k] - clock) > c["time_tolerance"]:
                raise BadEvidence(f"sample {k} is at {t[k]}, the contract's clock says {clock:.6f}")
            a, b = spec["dt_pattern"][k % len(spec["dt_pattern"])]
            clock += a / b
        events = record.get("events")
        if not isinstance(events, list):
            raise BadEvidence("no event list")
        last = 0.0
        for e in events:
            if not isinstance(e, list) or len(e) != 2 or not is_number(e[0]) or e[1] not in c.get("events", []):
                raise BadEvidence(f"bad event {e!r}")
            if e[0] < last - 1e-9:
                raise BadEvidence(f"event {e[1]!r} at {e[0]} is earlier than the event before it")
            if e[0] < -c["time_tolerance"] or e[0] > t[-1] + c["time_tolerance"]:
                raise BadEvidence(f"event {e[1]!r} at {e[0]} is outside the recording")
            last = e[0]

    # -- packaged gate, budget

    def check_packaged(self):
        spec = self.contract["gates"].get("packaged")
        if spec is None:
            return
        self.check_runs("packaged", spec.get("required", False) or self.release)

    def check_budget(self):
        limits = self.contract["limits"]
        attempts = self.evidence.get("attempts")
        if not isinstance(attempts, list) or not attempts:
            self.add("budget", "budget.attempts", UNKNOWN, "no record of attempts")
            return

        def go():
            minutes = 0.0
            for k, a in enumerate(attempts, 1):
                if not isinstance(a, dict) or a.get("n") != k or type(a.get("n")) is not int:
                    raise BadEvidence(f"attempt {k} is missing or out of order")
                if a.get("outcome") not in ("passed", "failed", "error"):
                    raise BadEvidence(f"attempt {k}: outcome {a.get('outcome')!r}")
                if a["outcome"] != "passed" and not a.get("reason"):
                    raise BadEvidence(f"attempt {k} failed and gives no reason")
                start, end = parse_time(a.get("started_at"), f"attempt {k}"), parse_time(a.get("finished_at"), f"attempt {k}")
                if end < start:
                    raise BadEvidence(f"attempt {k} ends before it starts")
                minutes += (end - start).total_seconds() / 60
            if len(attempts) - 1 > limits["max_retries"]:
                raise BadEvidence(f"{len(attempts) - 1} retries, at most {limits['max_retries']}")
            if is_number(limits.get("max_minutes")) and minutes > limits["max_minutes"]:
                raise BadEvidence(f"{minutes:.1f} minutes, at most {limits['max_minutes']}")
            if attempts[-1]["outcome"] != "passed":
                raise BadEvidence("the last attempt did not pass")
            return f"{len(attempts)} attempt(s), {minutes:.1f} minutes"
        self.require("budget", "budget.attempts", go, f"{len(attempts)} attempt(s) of {limits['max_retries'] + 1} allowed")

    # -- result

    def report(self):
        required = [c for c in self.checks if c["required"]]
        if any(c["status"] == FAIL for c in required):
            overall = "FAIL"
        elif any(c["status"] == UNKNOWN for c in required) or not required:
            overall = "NEEDS_REVIEW"
        else:
            overall = "PASS"
        gates = {}
        for c in self.checks:
            g = gates.setdefault(c["gate"], {PASS: 0, FAIL: 0, UNKNOWN: 0, NA: 0})
            g[c["status"]] += 1
        for name, g in gates.items():
            mine = [c for c in self.checks if c["gate"] == name]
            bad = [c for c in mine if c["required"]] or mine
            g["status"] = FAIL if any(c["status"] == FAIL for c in bad) else UNKNOWN if any(c["status"] == UNKNOWN for c in bad) else PASS
        e = self.evidence if isinstance(self.evidence, dict) else {}
        build = self.build or {}
        return {"schema": "runtimegate.report/1", "overall": overall, "checked_at": iso(self.now), "contract": self.contract["id"],
                "implementation": e.get("implementation"), "engine": build.get("engine"), "build_id": build.get("build_id"),
                "built_at": build.get("created_at"), "gates": gates, "counts": {s: sum(c["status"] == s for c in self.checks) for s in (PASS, FAIL, UNKNOWN)},
                "flaky": sorted(i for i, r in self.results.items() if r["flaky"]),
                "attempts": len(e.get("attempts") or []) or None,
                "failed": [{"name": c["name"], "detail": c["detail"]} for c in self.checks if c["status"] == FAIL],
                "unknown": [{"name": c["name"], "detail": c["detail"], "required": c["required"]} for c in self.checks if c["status"] == UNKNOWN],
                "scope": "Consistency of this evidence with the contract. It does not prove that the person who produced the bundle did not fabricate all of it.",
                "assertions": self.results, "checks": self.checks}


EXIT = {"PASS": 0, "FAIL": 1, "NEEDS_REVIEW": 2}


def check(*args, **kwargs):
    return Checker(*args, **kwargs).run()


def compare(a_path, b_path, contract, expected, lock, a_roots=(None, None), b_roots=(None, None), now=None):
    """Two implementations against one locked contract: both verdicts, every assertion side by side, and how far the traces differ."""
    ca = Checker(a_path, contract, expected, lock, *a_roots, now=now)
    cb = Checker(b_path, contract, expected, lock, *b_roots, now=now)
    ra, rb = ca.run(), cb.run()
    same = all(getattr(c, "evidence", None) and c.evidence.get("contract_sha256") == ca.lock["contract_sha256"] and c.evidence.get("expected_sha256") == ca.lock["expected_sha256"] for c in (ca, cb))
    rows = []
    for i in list(dict.fromkeys([*ra["assertions"], *rb["assertions"]])):
        x, y = ra["assertions"].get(i, {}), rb["assertions"].get(i, {})
        vx, vy = (x.get("values") or [None])[0], (y.get("values") or [None])[0]
        rows.append({"id": i, "a": x.get("status", UNKNOWN), "b": y.get("status", UNKNOWN), "a_value": vx, "b_value": vy,
                     "difference": abs(vx - vy) if is_number(vx) and is_number(vy) else None})
    traces = {}
    ta = next((g for gate, _, g in ca.telemetry if gate == "runtime" and g), {})
    tb = next((g for gate, _, g in cb.telemetry if gate == "runtime" and g), {})
    for sid in ta:
        if sid in tb:
            ha, hb = scenario_channels(ca.contract, ta[sid][0]), scenario_channels(cb.contract, tb[sid][0])
            traces[sid] = {k: max(abs(p - q) for p, q in zip(ha[k], hb[k])) for k in ha if k != "t" and ca.contract["units"].get(k) not in ("bool", "enum")}
            traces[sid]["events_equal"] = [n for _, n in ta[sid][0]["events"]] == [n for _, n in tb[sid][0]["events"]]
    if not same or "FAIL" in (ra["overall"], rb["overall"]):
        overall = "FAIL"
    elif "NEEDS_REVIEW" in (ra["overall"], rb["overall"]):
        overall = "NEEDS_REVIEW"
    else:
        overall = "PASS"
    return {"schema": "runtimegate.compare/1", "overall": overall, "same_locked_contract": same,
            "a": {k: ra[k] for k in ("implementation", "engine", "build_id", "overall", "counts")},
            "b": {k: rb[k] for k in ("implementation", "engine", "build_id", "overall", "counts")},
            "disagreements": [r["id"] for r in rows if r["a"] != r["b"]],
            "largest_trace_difference": {k: max((t[k] for t in traces.values() if k in t), default=None) for k in sorted({k for t in traces.values() for k in t if k != "events_equal"})},
            "traces": traces, "assertions": rows}


def trim_log(text, profile, keep=(), head=6, tail=6, scrub=()):
    """Every line the profile cares about, plus the edges. Returns the text and a manifest of what was cut."""
    problems, _ = scan_log(text, profile)
    lines = text.splitlines()
    rx = [re.compile(p) for p in [*profile.get("must_contain", []), *profile.get("must_not_match", []), *keep]]
    chosen = [k for k, line in enumerate(lines) if k < head or k >= len(lines) - tail or any(r.search(line) for r in rx)]
    out, last = [], -1
    for k in chosen:
        if k != last + 1:
            out.append(f"[... {k - last - 1} lines cut ...]")
        out.append(lines[k].rstrip())
        last = k
    result = "\n".join(out) + "\n"
    for old, new in scrub:  # either slash direction, any case
        pattern = re.escape(old.replace("\\", "/")).replace("/", r"[\\/]+")
        result = re.sub(pattern, lambda m: new, result, flags=re.I)
    raw = text.encode("utf-8")
    return result, {"sha256": hashlib.sha256(raw).hexdigest(), "lines": len(lines), "bytes": len(raw), "kept": len(chosen), "problems": len(problems)}


# ---------------------------------------------------------------- command line

def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def summary(report):
    lines = [f"{report['overall']}  {report['implementation']}  build {report['build_id']}  " + "  ".join(f"{k} {v}" for k, v in report["counts"].items())]
    for name, g in report["gates"].items():
        lines.append(f"  {g['status']:8} {name:9} {g[PASS]} pass, {g[FAIL]} fail, {g[UNKNOWN]} unknown")
    for c in report["failed"][:30]:
        lines.append(f"  FAIL     {c['name']}: {c['detail']}")
    for c in report["unknown"][:20]:
        lines.append(f"  UNKNOWN  {c['name']}{'' if c['required'] else ' (not required)'}: {c['detail']}")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(prog="runtimegate", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("lock")
    s.add_argument("contract"); s.add_argument("expected"); s.add_argument("--out", required=True); s.add_argument("--relock", metavar="REASON")
    s = sub.add_parser("stamp")
    s.add_argument("--root", required=True); s.add_argument("--input", action="append", required=True)
    s.add_argument("--artifacts-root", required=True); s.add_argument("--artifact", action="append", required=True)
    s.add_argument("--engine", required=True); s.add_argument("--engine-version", required=True); s.add_argument("--toolchain", required=True)
    s.add_argument("--build-command", required=True); s.add_argument("--exit-code", type=int, required=True); s.add_argument("--out", required=True)
    s = sub.add_parser("challenge")
    s.add_argument("--lock", required=True); s.add_argument("--build", required=True); s.add_argument("--runs", type=int, default=3); s.add_argument("--out", required=True)
    for name in ("check", "compare"):
        s = sub.add_parser(name)
        s.add_argument("evidence", nargs=1 if name == "check" else 2)
        s.add_argument("--contract", required=True); s.add_argument("--expected", required=True); s.add_argument("--lock", required=True); s.add_argument("--out")
        if name == "check":
            s.add_argument("--source"); s.add_argument("--artifacts"); s.add_argument("--release", action="store_true"); s.add_argument("--trust-lock", metavar="SHA256")
        else:
            for side in "ab":
                s.add_argument(f"--source-{side}"); s.add_argument(f"--artifacts-{side}")
    s = sub.add_parser("trim-log")
    s.add_argument("log"); s.add_argument("--contract", required=True); s.add_argument("--profile", required=True); s.add_argument("--out", required=True)
    s.add_argument("--keep", action="append", default=[]); s.add_argument("--scrub", action="append", default=[], metavar="TEXT=REPLACEMENT")
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        if a.command == "lock":
            if Path(a.out).exists() and not a.relock:
                raise BadInput("lock exists; to change expectations give --relock REASON, which makes all earlier evidence stale")
            lock = make_lock(a.contract, a.expected)
            if a.relock:
                lock["relock_reason"] = a.relock
            write_json(a.out, lock)
            print(json.dumps(lock))
        elif a.command == "stamp":
            record = make_build(a.root, a.input, a.artifacts_root, a.artifact, {"name": a.engine, "version": a.engine_version}, a.toolchain, a.build_command, a.exit_code)
            write_json(a.out, record)
            print(record["build_id"])
        elif a.command == "challenge":
            write_json(a.out, make_challenge(a.lock, strict_load(a.build), a.runs))
        elif a.command == "check":
            report = check(a.evidence[0], a.contract, a.expected, a.lock, a.source, a.artifacts, release=a.release, trust_lock=a.trust_lock)
            if a.out:
                write_json(a.out, report)
            print(summary(report))
            return EXIT[report["overall"]]
        elif a.command == "compare":
            result = compare(*a.evidence, a.contract, a.expected, a.lock, (a.source_a, a.artifacts_a), (a.source_b, a.artifacts_b))
            if a.out:
                write_json(a.out, result)
            print(f"{result['overall']}  {result['a']['implementation']} ({result['a']['overall']}) against {result['b']['implementation']} ({result['b']['overall']}); "
                  f"same locked contract: {result['same_locked_contract']}; assertions that disagree: {len(result['disagreements'])}")
            print("  largest trace difference:", result["largest_trace_difference"])
            return EXIT[result["overall"]]
        elif a.command == "trim-log":
            contract = validate_contract(strict_load(a.contract))
            if a.profile not in contract["log_profiles"]:
                raise BadInput(f"no log profile {a.profile!r}")
            text, manifest = trim_log(read_log(a.log), contract["log_profiles"][a.profile], a.keep, scrub=[tuple(x.split("=", 1)) for x in a.scrub])
            Path(a.out).write_text(text, encoding="utf-8", newline="\n")
            print(json.dumps(manifest))
    except (BadInput, BadEvidence) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

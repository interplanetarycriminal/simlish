#!/usr/bin/env python3
"""oraclegate: a language-agnostic conformance gate with a locked oracle, plus scope and evidence linting.

  python oraclegate.py run --cases CASES.json --cmd "python impl.py" [--json out.json] [--timeout 10]
                           [--relock --reason "..."]
  python oraclegate.py scope-check SCOPE.json [--json out.json]
  python oraclegate.py evidence-check EVIDENCE.json --scope SCOPE.json [--json out.json]

Exit codes: 0 PASS, 1 FAIL, 2 NEEDS_REVIEW, 3 bad input or usage error.
Standard library only. The implementation under test is any command: it gets one case input as JSON on stdin and
prints JSON on stdout. It never sees the expected values.
"""
import argparse
import hashlib
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

VERSION = "1.0.0"
EXIT_PASS, EXIT_FAIL, EXIT_REVIEW, EXIT_USAGE = 0, 1, 2, 3
EXIT_FOR = {"PASS": EXIT_PASS, "FAIL": EXIT_FAIL, "NEEDS_REVIEW": EXIT_REVIEW}
COVERAGE_NOTE = ("A passing suite is limited evidence, not proof of equivalence. It covers only the listed cases inside "
                 "the stated domain. Behavior outside them, and the items listed as unresolved, is untested.")
EVIDENCE_TYPES = ("observed", "interpretation", "unresolved", "specification")
SCOPE_FIELDS = ("question", "target", "authorization", "allowed", "disallowed", "environment", "retry_budget",
                "retention", "publication")
EVIDENCE_FIELDS = ("evidence_id", "target", "type", "observation", "source", "limitations", "review_status", "redacted")
TAIL = 400

# Patterns for secret-looking strings. Matches are reported by name, location and a short masked prefix, never in full.
SECRET_PATTERNS = [
    ("private_key_block", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")),
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("slack_token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("credential_assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|apikey|secret(?:[_-]?key)?|access[_-]?token|auth[_-]?token|token|passwd|password|pwd)"
        r"\s*[:=]\s*[\"']?([^\s\"',;]{12,})")),
]
PLACEHOLDER = re.compile(r"(?i)^(?:<[^>]*>|\[[^\]]*\]|\$\{[^}]*\}|\*+|x+|redacted\S*|example\S*|placeholder\S*)$")


class BadInput(Exception):
    """Malformed input or usage. Carries one or more messages."""

    def __init__(self, errors):
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        sys.exit(EXIT_USAGE)


# ---------------------------------------------------------------- helpers

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _reject_constant(name):
    raise ValueError(f"non-standard JSON constant {name}")


def parse_json_text(text):
    return json.loads(text, parse_constant=_reject_constant)


def load_json(path, what):
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise BadInput(f"cannot read {what} {p}: {e.strerror or e}")
    try:
        return parse_json_text(text)
    except ValueError as e:
        raise BadInput(f"{what} {p} is not valid JSON: {e}")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def write_json(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def nonempty_str(v):
    return isinstance(v, str) and v.strip() != ""


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def short(v, n=160):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "..."


def verdict_of(findings):
    levels = {f["level"] for f in findings}
    return "FAIL" if "FAIL" in levels else "NEEDS_REVIEW" if "REVIEW" in levels else "PASS"


# ---------------------------------------------------------------- cases file

def check_compare(c, where, errors):
    if c == "exact":
        return
    if isinstance(c, dict) and c and set(c) <= {"abs_tol", "rel_tol"}:
        for k, v in c.items():
            if not is_number(v) or not math.isfinite(v) or v < 0:
                errors.append(f"{where}.{k} must be a non-negative finite number")
        return
    errors.append(f'{where} must be "exact" or an object with abs_tol and/or rel_tol')


def validate_cases(doc):
    """Return the normalized oracle document (the part that is hashed) or raise BadInput listing every problem."""
    errors = []
    if not isinstance(doc, dict):
        raise BadInput("cases file must be a JSON object")
    oracle = doc.get("oracle")
    if not isinstance(oracle, dict):
        errors.append("missing object 'oracle'")
    else:
        for k in ("source", "establishes", "domain"):
            if not nonempty_str(oracle.get(k)):
                errors.append(f"oracle.{k} must be a non-empty string")
        unresolved = oracle.get("unresolved")
        if not isinstance(unresolved, list) or not all(isinstance(u, str) for u in unresolved):
            errors.append("oracle.unresolved must be a list of strings (empty if nothing is unresolved)")
    compare = doc.get("compare", "exact")
    check_compare(compare, "compare", errors)
    cases = doc.get("cases")
    invalid = doc.get("invalid", [])
    seen = {}
    if not isinstance(cases, list):
        errors.append("missing list 'cases'")
        cases = []
    elif not cases:
        errors.append("zero valid cases: 'cases' is empty")
    if not isinstance(invalid, list):
        errors.append("'invalid' must be a list")
        invalid = []
    for kind, items in (("cases", cases), ("invalid", invalid)):
        for i, c in enumerate(items):
            where = f"{kind}[{i}]"
            if not isinstance(c, dict):
                errors.append(f"{where} must be an object")
                continue
            cid = c.get("id")
            if not nonempty_str(cid):
                errors.append(f"{where}.id must be a non-empty string")
            elif cid in seen:
                errors.append(f"duplicate id '{cid}' in {seen[cid]} and {where}")
            else:
                seen[cid] = where
            if "input" not in c:
                errors.append(f"{where} ({cid}) has no 'input'")
            if kind == "cases":
                if "expected" not in c:
                    errors.append(f"{where} ({cid}) has no 'expected'")
                if "compare" in c:
                    check_compare(c["compare"], f"{where}.compare", errors)
            else:
                if "expected" in c:
                    errors.append(f"{where} ({cid}) is an invalid case and must not carry 'expected'")
                if "reason" in c and not isinstance(c["reason"], str):
                    errors.append(f"{where}.reason must be a string")
    if errors:
        raise BadInput(errors)
    hashed = {"oracle": oracle, "compare": compare, "cases": cases, "invalid": invalid}
    try:
        canonical(hashed)
    except ValueError as e:
        raise BadInput(f"cases file cannot be hashed: {e}")
    return hashed


def oracle_sha256(hashed):
    return hashlib.sha256(canonical(hashed).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- oracle lock

def lock_path_for(cases_path):
    p = Path(cases_path)
    return p.with_name(p.stem + ".oracle.lock")


def handle_lock(lock_path, digest, cases_name, relock, reason):
    if not lock_path.exists():
        lock = {"tool": "oraclegate", "cases_file": cases_name, "sha256": digest, "locked": now(), "relock_history": []}
        write_json(lock_path, lock)
        return {"status": "created", "locked_sha256": digest, "current_sha256": digest, "relock_history_length": 0}
    lock = load_json(lock_path, "oracle lock")
    if (not isinstance(lock, dict) or not isinstance(lock.get("sha256"), str)
            or not isinstance(lock.get("relock_history", []), list)):
        raise BadInput(f"oracle lock {lock_path} is malformed (needs 'sha256' and a 'relock_history' list)")
    history = lock.setdefault("relock_history", [])
    old = lock["sha256"]
    if old == digest:
        info = {"status": "match", "locked_sha256": old, "current_sha256": digest, "relock_history_length": len(history)}
        if relock:
            info["note"] = "relock requested but the oracle is unchanged; the lock was left as is"
        return info
    if not relock:
        return {"status": "changed", "locked_sha256": old, "current_sha256": digest, "relock_history_length": len(history)}
    history.append({"old_sha256": old, "new_sha256": digest, "reason": reason, "date": now()})
    lock["sha256"] = digest
    write_json(lock_path, lock)
    return {"status": "relocked", "locked_sha256": digest, "previous_sha256": old, "current_sha256": digest,
            "reason": reason, "relock_history_length": len(history)}


# ---------------------------------------------------------------- running the implementation

def split_cmd(cmd):
    """Split a command string into argv. A leading python or python3 runs with the interpreter running oraclegate."""
    try:
        if os.name == "nt":
            parts = shlex.split(cmd, posix=False)
            parts = [p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'" else p for p in parts]
        else:
            parts = shlex.split(cmd)
    except ValueError as e:
        raise BadInput(f"cannot parse --cmd: {e}")
    if not parts:
        raise BadInput("--cmd is empty")
    substituted = parts[0].lower() in ("python", "python3")
    if substituted:
        parts[0] = sys.executable
    return parts, substituted


def kill_tree(proc):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        proc.kill()
    except OSError:
        pass


def invoke(argv, case_input, timeout):
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    payload = (json.dumps(case_input, ensure_ascii=False) + "\n").encode("utf-8")
    t0 = time.perf_counter()
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
    except OSError as e:
        raise BadInput(f"cannot start the implementation '{argv[0]}': {e.strerror or e}")
    timed_out = False
    try:
        out, err = proc.communicate(payload, timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(proc)
        try:
            out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            out, err = b"", b""
    return {"timed_out": timed_out, "exit_code": None if timed_out else proc.returncode,
            "stdout": out.decode("utf-8", "replace"), "stderr": err.decode("utf-8", "replace"),
            "seconds": round(time.perf_counter() - t0, 3)}


def interpret(res):
    """Classify one run: timeout, rejected, output, unparseable or empty."""
    if res["timed_out"]:
        return {"kind": "timeout"}
    text = res["stdout"].strip()
    parsed, ok, perr = None, False, None
    if text:
        try:
            parsed, ok = parse_json_text(text), True
        except ValueError as e:
            perr = str(e)
    is_error_obj = ok and isinstance(parsed, dict) and "error" in parsed
    if res["exit_code"] != 0:
        return {"kind": "rejected", "by": f"exit {res['exit_code']}", "message": parsed["error"] if is_error_obj else None}
    if not text:
        return {"kind": "empty"}
    if not ok:
        return {"kind": "unparseable", "message": perr, "text": short(text, 120)}
    if is_error_obj:
        return {"kind": "rejected", "by": "error object", "message": parsed["error"]}
    return {"kind": "output", "value": parsed}


def first_diff(got, exp, cmp, path="$"):
    """None when got matches exp under cmp, else (path, got, expected) for the first difference."""
    if isinstance(exp, bool) or isinstance(got, bool):
        return None if type(got) is type(exp) and got == exp else (path, got, exp)
    if is_number(exp) and is_number(got):
        if cmp == "exact":
            ok = got == exp
        else:
            ok = math.isclose(got, exp, rel_tol=cmp.get("rel_tol", 0.0), abs_tol=cmp.get("abs_tol", 0.0))
        return None if ok else (path, got, exp)
    if isinstance(exp, list) and isinstance(got, list):
        if len(got) != len(exp):
            return (f"{path}.length", len(got), len(exp))
        for i, (g, e) in enumerate(zip(got, exp)):
            d = first_diff(g, e, cmp, f"{path}[{i}]")
            if d:
                return d
        return None
    if isinstance(exp, dict) and isinstance(got, dict):
        if set(got) != set(exp):
            return (f"{path}.keys", sorted(got), sorted(exp))
        for k in sorted(exp):
            d = first_diff(got[k], exp[k], cmp, f"{path}.{k}")
            if d:
                return d
        return None
    if type(got) is type(exp) and got == exp:
        return None
    return (path, got, exp)


def judge(case, kind, res, info, cmp, timeout):
    r = {"id": case["id"], "kind": kind, "status": "fail", "exit_code": res["exit_code"], "seconds": res["seconds"]}
    if kind == "valid":
        r["compare"] = cmp
    elif case.get("reason"):
        r["why_invalid"] = case["reason"]
    k = info["kind"]
    if k == "timeout":
        r["reason"] = f"timed out after {timeout} s; the process was killed"
    elif kind == "valid":
        if k == "output":
            d = first_diff(info["value"], case["expected"], cmp)
            if d is None:
                r["status"], r["reason"] = "pass", "output matches expected"
            else:
                r["reason"] = f"mismatch at {d[0]}: got {short(d[1], 80)}, expected {short(d[2], 80)}"
                r["output"], r["expected"] = info["value"], case["expected"]
        elif k == "rejected":
            msg = f": {short(info['message'], 120)}" if info.get("message") is not None else ""
            r["reason"] = f"rejected a valid input ({info['by']}){msg}"
        elif k == "unparseable":
            r["reason"] = f"unparseable output ({info['message']}): {info['text']}"
        else:
            r["reason"] = "empty output with exit 0"
    else:
        if k == "rejected":
            r["status"], r["reason"] = "pass", f"rejected ({info['by']})"
            r["rejected_by"] = info["by"]
            if info.get("message") is not None:
                r["message"] = short(info["message"], 160)
        elif k == "output":
            r["reason"] = f"accepted an invalid input and printed {short(info['value'], 80)}"
            r["output"] = info["value"]
        elif k == "unparseable":
            r["reason"] = f"no clear rejection: exit 0 with unparseable output: {info['text']}"
        else:
            r["reason"] = "no clear rejection: exit 0 with empty output"
    if r["status"] == "fail" and res["stderr"].strip():
        r["stderr_tail"] = res["stderr"].strip()[-TAIL:]
    return r


def cmd_run(args):
    if args.timeout <= 0:
        raise BadInput("--timeout must be positive")
    if args.relock and not nonempty_str(args.reason):
        raise BadInput("--relock needs --reason with the evidence for the change")
    if args.reason and not args.relock:
        raise BadInput("--reason is only used with --relock")
    doc = load_json(args.cases, "cases file")
    hashed = validate_cases(doc)
    argv, substituted = split_cmd(args.cmd)
    digest = oracle_sha256(hashed)
    lock_path = lock_path_for(args.cases)
    lock = handle_lock(lock_path, digest, Path(args.cases).name, args.relock, args.reason)
    lock["path"] = lock_path.as_posix()

    results = []
    for kind, items in (("valid", hashed["cases"]), ("invalid", hashed["invalid"])):
        for case in items:
            cmp = case.get("compare", hashed["compare"]) if kind == "valid" else None
            res = invoke(argv, case["input"], args.timeout)
            results.append(judge(case, kind, res, interpret(res), cmp, args.timeout))

    valid = [r for r in results if r["kind"] == "valid"]
    inval = [r for r in results if r["kind"] == "invalid"]
    failed = [r["id"] for r in results if r["status"] != "pass"]
    counts = {"valid": len(valid), "valid_passed": sum(r["status"] == "pass" for r in valid),
              "invalid": len(inval), "invalid_passed": sum(r["status"] == "pass" for r in inval),
              "failed": len(failed), "timeouts": sum(r["reason"].startswith("timed out") for r in results)}
    reasons = []
    if lock["status"] == "changed":
        verdict = "NEEDS_REVIEW"
        reasons.append("oracle changed since lock: fix the implementation, or clarify the spec with evidence and "
                       "rerun with --relock --reason; never edit expected values just to pass. Case results below "
                       "are provisional.")
    elif failed:
        verdict = "FAIL"
    else:
        verdict = "PASS"
    if failed:
        reasons.append(f"{len(failed)} of {len(results)} cases failed: {', '.join(failed)}")
    oracle = hashed["oracle"]
    report = {
        "tool": "oraclegate", "version": VERSION, "command": "run", "date": now(), "verdict": verdict,
        "provisional": lock["status"] == "changed", "reasons": reasons,
        "cases_file": str(args.cases), "oracle_sha256": digest, "lock": lock,
        "implementation": {"cmd": args.cmd, "python_substituted": substituted, "timeout_s": args.timeout,
                           "receives": "one case input as JSON on stdin; never the expected values"},
        "compare_default": hashed["compare"], "counts": counts, "failed_ids": failed,
        "oracle": {"source": oracle["source"], "establishes": oracle["establishes"]},
        "limits": {"domain": oracle["domain"], "unresolved": oracle["unresolved"], "coverage_note": COVERAGE_NOTE},
        "results": results,
    }
    summary = {"verdict": verdict, "passed": f"{len(results) - len(failed)}/{len(results)}", "failed_ids": failed,
               "lock": lock["status"]}
    return report, summary


# ---------------------------------------------------------------- secrets

def walk_strings(obj, path="$"):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, f"{path}[{i}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield f"{path}.<key>", str(k)
            yield from walk_strings(v, f"{path}.{k}")


def find_secrets(obj, path="$"):
    hits = []
    for p, s in walk_strings(obj, path):
        for name, rx in SECRET_PATTERNS:
            for m in rx.finditer(s):
                if name == "credential_assignment" and PLACEHOLDER.match(m.group(1)):
                    continue
                token = m.group(0)
                hits.append({"pattern": name, "path": p.replace(".<key>", " (key)"),
                             "masked": f"{token[:4]}... ({len(token)} chars)"})
    return hits


# ---------------------------------------------------------------- scope

def scope_findings(scope):
    f = []

    def add(level, field, message):
        f.append({"level": level, "field": field, "message": message})

    for k in SCOPE_FIELDS:
        if k not in scope:
            add("FAIL", k, "missing")
    for k in ("question", "retention", "publication"):
        if k in scope and not nonempty_str(scope[k]):
            add("FAIL", k, "must be a non-empty string")
    if "environment" in scope:
        env = scope["environment"]
        if not (nonempty_str(env) or (isinstance(env, dict) and env)):
            add("FAIL", "environment", "must be a non-empty string or object")
    t = scope.get("target")
    if "target" in scope:
        if not isinstance(t, dict):
            add("FAIL", "target", 'must be an object {"id", "sha256" or null, "version"}')
        else:
            if not nonempty_str(t.get("id")):
                add("FAIL", "target.id", "must be a non-empty string")
            if not nonempty_str(t.get("version")):
                add("FAIL", "target.version", "must be a non-empty string")
            synthetic = t.get("synthetic", False)
            if not isinstance(synthetic, bool):
                add("FAIL", "target.synthetic", "must be true or false")
            if "sha256" not in t:
                add("FAIL", "target.sha256", "missing (use null only for a synthetic target)")
            elif t["sha256"] is None:
                if synthetic is not True:
                    add("REVIEW", "target.sha256", "null for a target not marked synthetic: record the hash of the "
                        "approved artifact before work starts")
            elif not (isinstance(t["sha256"], str) and re.fullmatch(r"[0-9a-fA-F]{64}", t["sha256"])):
                add("FAIL", "target.sha256", "must be 64 hex characters or null")
    a = scope.get("authorization")
    if "authorization" in scope:
        if not isinstance(a, dict):
            add("FAIL", "authorization", 'must be an object {"by", "reference", "date"}')
        else:
            for k in ("by", "reference", "date"):
                if not nonempty_str(a.get(k)):
                    add("FAIL", f"authorization.{k}", "must be a non-empty string")
            d = a.get("date")
            if nonempty_str(d):
                try:
                    if not re.match(r"\d{4}-\d{2}-\d{2}", d):
                        raise ValueError
                    date.fromisoformat(d[:10])
                except ValueError:
                    add("FAIL", "authorization.date", "must be an ISO date (YYYY-MM-DD)")
    lists = {}
    for k in ("allowed", "disallowed"):
        if k in scope:
            v = scope[k]
            if not isinstance(v, list) or not v or not all(nonempty_str(x) for x in v):
                add("FAIL", k, "must be a non-empty list of non-empty strings")
            else:
                lists[k] = {" ".join(x.split()).casefold(): x for x in v}
    if len(lists) == 2:
        both = sorted(set(lists["allowed"]) & set(lists["disallowed"]))
        if both:
            add("FAIL", "allowed/disallowed", "the same action is both allowed and disallowed: "
                + ", ".join(lists["allowed"][k] for k in both))
    if "retry_budget" in scope:
        rb = scope["retry_budget"]
        if isinstance(rb, bool) or not isinstance(rb, int) or rb <= 0:
            add("FAIL", "retry_budget", "must be a positive integer")
    for hit in find_secrets(scope):
        add("FAIL", hit["path"], f"secret-looking string ({hit['pattern']}): {hit['masked']}")
    return f


def load_scope(path):
    scope = load_json(path, "scope file")
    if not isinstance(scope, dict):
        raise BadInput("scope file must be a JSON object")
    return scope


def cmd_scope(args):
    scope = load_scope(args.scope)
    findings = scope_findings(scope)
    verdict = verdict_of(findings)
    report = {"tool": "oraclegate", "version": VERSION, "command": "scope-check", "date": now(), "verdict": verdict,
              "scope_file": str(args.scope), "target": scope.get("target"), "findings": findings}
    return report, {"verdict": verdict, "findings": len(findings)}


# ---------------------------------------------------------------- evidence

def mentions_public(text):
    return isinstance(text, str) and re.search(r"(?i)\bpublic(?:ly|ation)?\b", text) is not None


def cmd_evidence(args):
    records = load_json(args.evidence, "evidence file")
    if not isinstance(records, list):
        raise BadInput("evidence file must be a JSON list of records")
    scope = load_scope(args.scope)
    findings = []

    def add(level, where, message):
        findings.append({"level": level, "record": where, "message": message})

    scope_level = scope_findings(scope)
    for s in scope_level:
        add(s["level"], "scope", f"{s['field']}: {s['message']}")
    t = scope.get("target")
    target_id = t.get("id") if isinstance(t, dict) else None
    public = mentions_public(scope.get("publication"))
    if not records:
        add("FAIL", "ledger", "no evidence records")
    seen = set()
    counts = {k: 0 for k in EVIDENCE_TYPES}
    for i, rec in enumerate(records):
        where = f"[{i}]"
        if not isinstance(rec, dict):
            add("FAIL", where, "record must be an object")
            continue
        eid = rec.get("evidence_id")
        if nonempty_str(eid):
            where = f"[{i}] {eid}"
            if eid in seen:
                add("FAIL", where, "duplicate evidence_id")
            seen.add(eid)
        for k in EVIDENCE_FIELDS:
            if k not in rec:
                add("FAIL", where, f"missing field '{k}'")
        for k in ("evidence_id", "target", "observation", "source", "review_status"):
            if k in rec and not nonempty_str(rec[k]):
                add("FAIL", where, f"'{k}' must be a non-empty string")
        lim = rec.get("limitations")
        if "limitations" in rec and not (isinstance(lim, str) or (isinstance(lim, list)
                                                                   and all(isinstance(x, str) for x in lim))):
            add("FAIL", where, "'limitations' must be a string or a list of strings")
        if "redacted" in rec and not isinstance(rec["redacted"], bool):
            add("FAIL", where, "'redacted' must be true or false")
        typ = rec.get("type")
        if "type" in rec:
            if typ not in EVIDENCE_TYPES:
                add("FAIL", where, f"unknown type {short(typ, 40)}; use one of {', '.join(EVIDENCE_TYPES)}")
            else:
                counts[typ] += 1
        if "target" in rec and nonempty_str(rec["target"]) and rec["target"] != target_id:
            add("FAIL", where, f"target '{short(rec['target'], 60)}' does not match the scope target.id "
                f"'{target_id}'")
        for hit in find_secrets(rec, "$"):
            add("FAIL", where, f"secret-looking string ({hit['pattern']}) at {hit['path']}: {hit['masked']}")
        if public and rec.get("redacted") is False:
            add("REVIEW", where, "redacted is false while the scope's publication mentions public release")
        empty_lim = lim is None or (isinstance(lim, str) and not lim.strip()) or (isinstance(lim, list) and not
                                                                                   any(x.strip() for x in lim))
        if typ == "interpretation" and "limitations" in rec and empty_lim:
            add("REVIEW", where, "an interpretation record needs its limitations stated")
    verdict = verdict_of(findings)
    report = {"tool": "oraclegate", "version": VERSION, "command": "evidence-check", "date": now(), "verdict": verdict,
              "evidence_file": str(args.evidence), "scope_file": str(args.scope), "scope_target": target_id,
              "scope_verdict": verdict_of(scope_level), "publication_mentions_public": public,
              "records": len(records), "types": counts, "findings": findings}
    return report, {"verdict": verdict, "records": len(records), "findings": len(findings)}


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = Parser(prog="oraclegate", description="Conformance gate with a locked oracle, and scope and evidence lint.")
    ap.add_argument("--version", action="version", version=f"oraclegate {VERSION}")
    sub = ap.add_subparsers(dest="command", required=True, parser_class=Parser)
    r = sub.add_parser("run", help="run an implementation against an oracle cases file")
    r.add_argument("--cases", required=True)
    r.add_argument("--cmd", required=True, help='implementation command, for example "python impl.py"')
    r.add_argument("--json", help="write the full report here")
    r.add_argument("--timeout", type=float, default=10.0, help="seconds per case (default 10)")
    r.add_argument("--relock", action="store_true", help="accept a changed oracle and record why")
    r.add_argument("--reason", help="evidence for the relock, recorded in the lock history")
    s = sub.add_parser("scope-check", help="validate a scope manifest")
    s.add_argument("scope")
    s.add_argument("--json")
    e = sub.add_parser("evidence-check", help="validate an evidence ledger against its scope")
    e.add_argument("evidence")
    e.add_argument("--scope", required=True)
    e.add_argument("--json")
    args = ap.parse_args(argv)
    handler = {"run": cmd_run, "scope-check": cmd_scope, "evidence-check": cmd_evidence}[args.command]
    try:
        report, summary = handler(args)
    except BadInput as exc:
        for msg in exc.errors:
            print(f"oraclegate: {msg}", file=sys.stderr)
        if args.json:
            write_json(args.json, {"tool": "oraclegate", "version": VERSION, "command": args.command, "date": now(),
                                   "verdict": "BAD_INPUT", "errors": exc.errors})
        return EXIT_USAGE
    if args.json:
        write_json(args.json, report)
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return EXIT_FOR[report["verdict"]]


if __name__ == "__main__":
    sys.exit(main())

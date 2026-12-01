#!/usr/bin/env python3
"""Test oraclegate: build implementations and records in out/fixtures/, run every subcommand, check every verdict."""
import copy
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "out"
FIX = OUT / "fixtures"
REP = OUT / "reports"
REL_FIX = "out/fixtures"
REL_REP = "out/reports"

# Oracle values copied from the V12-plus software-analysis example (oracle_cases.json and test_frame_clock.py).
FRAME_ORACLE = {
    "source": "V12-plus software-analysis example: oracle_cases.json and the invalid inputs of test_frame_clock.py",
    "establishes": "timestamp(frame, fps_num, fps_den) = frame * fps_den / fps_num seconds as a reduced fraction",
    "domain": "non-negative integer frame; positive integer fps_num and fps_den",
    "unresolved": ["frames above 2^53", "variable frame rate"],
}
FRAME_CASES = [
    {"id": "frame0_30fps", "input": {"frame": 0, "fps_num": 30, "fps_den": 1}, "expected": [0, 1]},
    {"id": "frame30_30fps", "input": {"frame": 30, "fps_num": 30, "fps_den": 1}, "expected": [1, 1]},
    {"id": "frame1_24fps", "input": {"frame": 1, "fps_num": 24, "fps_den": 1}, "expected": [1, 24]},
    {"id": "frame30000_ntsc", "input": {"frame": 30000, "fps_num": 30000, "fps_den": 1001}, "expected": [1001, 1]},
    {"id": "frame60_ntsc", "input": {"frame": 60, "fps_num": 30000, "fps_den": 1001}, "expected": [1001, 500]},
]
FRAME_INVALID = [
    {"id": "negative_frame", "input": {"frame": -1, "fps_num": 30, "fps_den": 1}},
    {"id": "zero_fps", "input": {"frame": 0, "fps_num": 0, "fps_den": 1}},
    {"id": "negative_den", "input": {"frame": 0, "fps_num": 30, "fps_den": -1}},
    {"id": "bool_frame", "input": {"frame": True, "fps_num": 30, "fps_den": 1}},
    {"id": "float_fps", "input": {"frame": 1, "fps_num": 29.97, "fps_den": 1}},
]

FRAME_IMPL = '''import json, sys
from math import gcd
def timestamp(frame, fps_num, fps_den):
    if any(type(v) is not int for v in (frame, fps_num, fps_den)):
        raise ValueError("integer inputs required")
    if frame < 0 or fps_num <= 0 or fps_den <= 0:
        raise ValueError("invalid frame or rate")
    num, den = frame * fps_den, fps_num
    g = gcd(num, den)
    return [num // g, den // g]
try:
    d = json.load(sys.stdin)
    print(json.dumps(timestamp(d["frame"], d["fps_num"], d["fps_den"])))
except (ValueError, KeyError) as e:
    print(json.dumps({"error": str(e)}))
'''
# Counts frames from 1 instead of 0, clamped at zero.
OFF_BY_ONE_IMPL = FRAME_IMPL.replace("num, den = frame * fps_den, fps_num", "num, den = max(frame - 1, 0) * fps_den, fps_num")
# No type or sign checks: coerces with int() and normalizes the sign of the denominator.
LAX_IMPL = '''import json, sys
from math import gcd
try:
    d = json.load(sys.stdin)
    num, den = int(d["frame"]) * int(d["fps_den"]), int(d["fps_num"])
    if den == 0:
        raise ValueError("division by zero")
    if den < 0:
        num, den = -num, -den
    g = gcd(num, den) or 1
    print(json.dumps([num // g, den // g]))
except (ValueError, KeyError) as e:
    print(json.dumps({"error": str(e)}))
    sys.exit(1)
'''
HANG_IMPL = "import time\ntime.sleep(60)\n"
GARBAGE_IMPL = "print('this is not json')\n"
SPY_IMPL = '''import sys
data = sys.stdin.read()
with open(sys.argv[1], "a", encoding="utf-8") as f:
    f.write(data)
sys.stdout.write(data)
'''
SRGB_IMPL = '''import json, sys
def to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
d = json.load(sys.stdin)
rgb = d.get("rgb") if isinstance(d, dict) else None
if (not isinstance(rgb, list) or len(rgb) != 3
        or not all(isinstance(c, (int, float)) and not isinstance(c, bool) and 0 <= c <= 1 for c in rgb)):
    print(json.dumps({"error": "rgb must be three numbers in [0, 1]"}))
else:
    print(json.dumps([to_linear(c) for c in rgb]))
'''
SRGB_ORACLE = {
    "source": "IEC 61966-2-1 sRGB transfer function, values rounded to 6 decimals by hand",
    "establishes": "per-channel sRGB-encoded to linear conversion",
    "domain": "three channels, each a number in [0, 1]",
    "unresolved": ["extended-range values outside [0, 1]"],
}
SRGB_CASES = [
    {"id": "black", "input": {"rgb": [0.0, 0.0, 0.0]}, "expected": [0.0, 0.0, 0.0]},
    {"id": "white", "input": {"rgb": [1.0, 1.0, 1.0]}, "expected": [1.0, 1.0, 1.0]},
    {"id": "mid_grey", "input": {"rgb": [0.5, 0.5, 0.5]}, "expected": [0.214041, 0.214041, 0.214041]},
    {"id": "knee", "input": {"rgb": [0.04045, 0.2, 0.8]}, "expected": [0.003131, 0.033105, 0.603827]},
]
SRGB_INVALID = [
    {"id": "out_of_range", "input": {"rgb": [1.2, 0.0, 0.0]}},
    {"id": "two_channels", "input": {"rgb": [0.5, 0.5]}},
    {"id": "string_channel", "input": {"rgb": ["0.5", 0.0, 0.0]}},
]


def fake_secrets():
    """Secret-shaped strings built at runtime, so this file holds no secret-looking literal."""
    return {
        "private_key_block": "-----" + "BEGIN" + " RSA " + "PRIVATE" + " KEY-----",
        "aws_access_key_id": "AK" + "IA" + "QZ7X" * 4,
        "github_token": "gh" + "p_" + "aB3d" * 9,
        "slack_token": "xo" + "xb-" + "1234567890" + "-abcdefghij",
        "jwt": "ey" + "J" + "hbGciOiJIUzI1" + "." + "ey" + "J" + "zdWIiOiIxMjM0" + "." + "c2lnbmF0dXJlX3Rlc3Q",
        "credential_assignment": "api" + "_key" + "=" + "q8w7e6r5t4y3u2i1",
    }


def cli(*args, cwd=HERE):
    return subprocess.run([sys.executable, str(HERE / "oraclegate.py"), *map(str, args)], cwd=cwd,
                          capture_output=True, text=True, timeout=300)


def write(name, data):
    p = FIX / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data if isinstance(data, str) else json.dumps(data, indent=2), encoding="utf-8")
    return f"{REL_FIX}/{name}"


def read_json(path):
    return json.loads((HERE / path).read_text(encoding="utf-8"))


def cases_doc(oracle, cases, invalid, compare="exact"):
    return {"oracle": copy.deepcopy(oracle), "compare": compare, "cases": copy.deepcopy(cases),
            "invalid": copy.deepcopy(invalid)}


def main():
    t_start = time.time()
    if OUT.exists():
        shutil.rmtree(OUT)
    FIX.mkdir(parents=True)
    REP.mkdir(parents=True)
    checks, measured = {}, {}
    impl = {n: write(f"{n}.py", src) for n, src in (("frame_ok", FRAME_IMPL), ("frame_off_by_one", OFF_BY_ONE_IMPL),
                                                     ("frame_lax", LAX_IMPL), ("hang", HANG_IMPL),
                                                     ("garbage", GARBAGE_IMPL), ("spy", SPY_IMPL),
                                                     ("srgb", SRGB_IMPL))}
    frame = cases_doc(FRAME_ORACLE, FRAME_CASES, FRAME_INVALID)

    def run(name, cases_rel, impl_cmd, *extra):
        rep = f"{REL_REP}/{name}.json"
        r = cli("run", "--cases", cases_rel, "--cmd", impl_cmd, "--json", rep, *extra)
        data = read_json(rep) if (HERE / rep).exists() else {}
        measured[name] = {"exit": r.returncode, "verdict": data.get("verdict"), "failed_ids": data.get("failed_ids"),
                          "lock": (data.get("lock") or {}).get("status")}
        return r, data

    # 1. correct frame-timing implementation: PASS, lock created
    c = write("frame_cases.json", frame)
    r, rep = run("frame_ok", c, f"python {impl['frame_ok']}")
    checks["correct_impl_passes_exit_0"] = r.returncode == 0 and rep["verdict"] == "PASS"
    checks["correct_impl_10_of_10"] = rep["counts"] == {"valid": 5, "valid_passed": 5, "invalid": 5, "invalid_passed": 5,
                                                        "failed": 0, "timeouts": 0}
    checks["lock_created_next_to_cases"] = rep["lock"]["status"] == "created" and (FIX / "frame_cases.oracle.lock").is_file()
    checks["limits_echo_domain_and_unresolved"] = (rep["limits"]["domain"] == FRAME_ORACLE["domain"]
                                                   and rep["limits"]["unresolved"] == FRAME_ORACLE["unresolved"])
    checks["coverage_note_present"] = "limited evidence, not proof of equivalence" in rep["limits"]["coverage_note"]
    r, rep = run("frame_ok_again", c, f"python {impl['frame_ok']}")
    checks["second_run_lock_matches"] = r.returncode == 0 and rep["lock"]["status"] == "match"

    # 2. off-by-one: FAIL naming the failing ids
    r, rep = run("frame_off_by_one", write("off_cases.json", frame), f"python {impl['frame_off_by_one']}")
    checks["off_by_one_fails_exit_1"] = r.returncode == 1 and rep["verdict"] == "FAIL"
    checks["off_by_one_names_failing_ids"] = rep["failed_ids"] == ["frame30_30fps", "frame1_24fps", "frame30000_ntsc",
                                                                   "frame60_ntsc"]
    mm = next(x for x in rep["results"] if x["id"] == "frame30_30fps")
    checks["mismatch_reports_path_and_values"] = mm["reason"].startswith("mismatch at $[0]: got 29") and mm["expected"] == [1, 1]

    # 3. accepts invalid input: FAIL on exactly the accepted ones
    r, rep = run("frame_lax", write("lax_cases.json", frame), f"python {impl['frame_lax']}")
    checks["accepts_invalid_fails"] = r.returncode == 1 and rep["verdict"] == "FAIL" and rep["counts"]["valid_passed"] == 5
    checks["accepts_invalid_names_ids"] = rep["failed_ids"] == ["negative_frame", "negative_den", "bool_frame", "float_fps"]

    # 4. hanging implementation: FAIL with a timeout reason, and the run finishes
    hang_doc = cases_doc(FRAME_ORACLE, FRAME_CASES[:1], FRAME_INVALID[:1])
    t0 = time.time()
    r, rep = run("hang", write("hang_cases.json", hang_doc), f"python {impl['hang']}", "--timeout", "1")
    hang_s = round(time.time() - t0, 1)
    measured["hang"]["seconds"] = hang_s
    checks["hang_fails_with_timeout_reason"] = (r.returncode == 1 and rep["counts"]["timeouts"] == 2
                                                and all(x["reason"].startswith("timed out after 1.0 s") for x in rep["results"]))
    checks["hang_run_finishes_quickly"] = hang_s < 20

    # 5. unparseable output, and the implementation never sees expected values
    r, rep = run("garbage", write("garbage_cases.json", hang_doc), f"python {impl['garbage']}")
    checks["unparseable_output_fails"] = (r.returncode == 1
                                          and rep["results"][0]["reason"].startswith("unparseable output")
                                          and rep["results"][1]["reason"].startswith("no clear rejection"))
    spy_doc = {"oracle": copy.deepcopy(FRAME_ORACLE), "compare": "exact",
               "cases": [{"id": "spy", "input": {"x": 1}, "expected": {"marker": "ORACLE_ONLY_VALUE_7731"}}]}
    spy_log = f"{REL_FIX}/spy.log"
    run("spy", write("spy_cases.json", spy_doc), f"python {impl['spy']} {spy_log}")
    seen = (HERE / spy_log).read_text(encoding="utf-8") if (HERE / spy_log).exists() else ""
    checks["impl_never_sees_expected"] = seen.strip() == '{"x": 1}' and "ORACLE_ONLY" not in seen and "expected" not in seen

    # 6. tolerance compare: sRGB to linear passes with abs_tol, fails exact, passes with per-case tolerance
    tol = cases_doc(SRGB_ORACLE, SRGB_CASES, SRGB_INVALID, {"abs_tol": 1e-6})
    r, rep = run("srgb_tol", write("srgb_tol.json", tol), f"python {impl['srgb']}")
    checks["srgb_abs_tol_passes"] = r.returncode == 0 and rep["verdict"] == "PASS" and rep["counts"]["invalid_passed"] == 3
    exact = cases_doc(SRGB_ORACLE, SRGB_CASES, SRGB_INVALID, "exact")
    r, rep = run("srgb_exact", write("srgb_exact.json", exact), f"python {impl['srgb']}")
    checks["srgb_exact_fails"] = r.returncode == 1 and rep["failed_ids"] == ["mid_grey", "knee"]
    per = copy.deepcopy(exact)
    for case in per["cases"]:
        if case["id"] in ("mid_grey", "knee"):
            case["compare"] = {"abs_tol": 1e-6}
    r, rep = run("srgb_per_case", write("srgb_per_case.json", per), f"python {impl['srgb']}")
    checks["srgb_per_case_tolerance_passes"] = r.returncode == 0 and rep["verdict"] == "PASS"

    # 7. oracle lock: a wrong expected value fails; correcting it after lock needs review; relock with a reason passes
    wrong = copy.deepcopy(frame)
    wrong["cases"][4]["expected"] = [1001, 501]
    rc = write("relock_cases.json", wrong)
    r, rep = run("relock_1_wrong_oracle", rc, f"python {impl['frame_ok']}")
    checks["wrong_oracle_fails_and_locks"] = r.returncode == 1 and rep["lock"]["status"] == "created"
    write("relock_cases.json", frame)
    r, rep = run("relock_2_edited", rc, f"python {impl['frame_ok']}")
    checks["edited_expected_needs_review_exit_2"] = (r.returncode == 2 and rep["verdict"] == "NEEDS_REVIEW"
                                                     and rep["lock"]["status"] == "changed" and rep["provisional"] is True
                                                     and any("oracle changed since lock" in x for x in rep["reasons"]))
    r_noreason = cli("run", "--cases", rc, "--cmd", f"python {impl['frame_ok']}", "--relock")
    checks["relock_without_reason_exit_3"] = r_noreason.returncode == 3
    reason = "spec section 2: 60 frames at 30000/1001 fps is 60*1001/30000 = 1001/500 s; the fixture had a typo"
    r, rep = run("relock_3_relocked", rc, f"python {impl['frame_ok']}", "--relock", "--reason", reason)
    lock = json.loads((FIX / "relock_cases.oracle.lock").read_text(encoding="utf-8"))
    hist = lock["relock_history"]
    checks["relock_with_reason_passes"] = r.returncode == 0 and rep["verdict"] == "PASS" and rep["lock"]["status"] == "relocked"
    checks["relock_history_recorded"] = (len(hist) == 1 and hist[0]["reason"] == reason
                                         and hist[0]["new_sha256"] == lock["sha256"] == rep["oracle_sha256"]
                                         and hist[0]["old_sha256"] != hist[0]["new_sha256"] and bool(hist[0]["date"]))
    r, rep = run("relock_4_after", rc, f"python {impl['frame_ok']}")
    checks["run_after_relock_matches"] = r.returncode == 0 and rep["lock"]["status"] == "match"

    # 8. malformed cases files: exit 3
    bad = {
        "not_json": "{ this is not json",
        "missing_expected": {**cases_doc(FRAME_ORACLE, [{"id": "a", "input": {}}], [])},
        "duplicate_ids": cases_doc(FRAME_ORACLE, FRAME_CASES[:2], [{"id": "frame0_30fps", "input": {}}]),
        "zero_valid": cases_doc(FRAME_ORACLE, [], FRAME_INVALID),
        "missing_oracle_field": cases_doc({k: v for k, v in FRAME_ORACLE.items() if k != "domain"}, FRAME_CASES, []),
        "bad_compare": cases_doc(FRAME_ORACLE, FRAME_CASES, [], {"abs_tol": -1}),
    }
    bad_exits = {}
    for name, doc in bad.items():
        r = cli("run", "--cases", write(f"bad_{name}.json", doc), "--cmd", f"python {impl['frame_ok']}",
                "--json", f"{REL_REP}/bad_{name}.json")
        bad_exits[name] = r.returncode
        checks[f"malformed_{name}_exit_3"] = r.returncode == 3 and read_json(f"{REL_REP}/bad_{name}.json")["verdict"] == "BAD_INPUT"
        checks[f"malformed_{name}_writes_no_lock"] = not (FIX / f"bad_{name}.oracle.lock").exists()
    measured["malformed_exits"] = bad_exits
    # The catalogue's validator parses every .json file, so the deliberately broken one is removed after use.
    (FIX / "bad_not_json.json").unlink()
    r = cli("run", "--cases", c, "--cmd", "no-such-program-oraclegate-test")
    checks["missing_program_exit_3"] = r.returncode == 3

    # 9. scope-check
    good_scope = json.loads((HERE / "scope.example.json").read_text(encoding="utf-8"))

    def scope_run(name, doc):
        rep = f"{REL_REP}/scope_{name}.json"
        r = cli("scope-check", write(f"scope_{name}.json", doc), "--json", rep)
        data = read_json(rep)
        measured[f"scope_{name}"] = {"exit": r.returncode, "verdict": data["verdict"],
                                     "fields": [f["field"] for f in data.get("findings", [])]}
        return r, data

    r, rep = scope_run("good", good_scope)
    checks["scope_good_synthetic_passes"] = r.returncode == 0 and rep["verdict"] == "PASS"
    overlap = copy.deepcopy(good_scope)
    overlap["allowed"].append("Network  Capture")
    r, rep = scope_run("overlap", overlap)
    checks["scope_overlap_fails"] = r.returncode == 1 and any(f["field"] == "allowed/disallowed" for f in rep["findings"])
    nosha = copy.deepcopy(good_scope)
    nosha["target"] = {"id": "owned-importer-build", "sha256": None, "version": "2.3.1"}
    r, rep = scope_run("no_sha", nosha)
    checks["scope_missing_sha_needs_review"] = r.returncode == 2 and rep["verdict"] == "NEEDS_REVIEW"
    budget = copy.deepcopy(good_scope)
    budget["retry_budget"] = 0
    r, _ = scope_run("zero_budget", budget)
    checks["scope_zero_retry_budget_fails"] = r.returncode == 1
    missing = {k: v for k, v in good_scope.items() if k != "retention"}
    missing["question"] = ""
    r, rep = scope_run("missing", missing)
    checks["scope_missing_and_empty_fail"] = r.returncode == 1 and {"retention", "question"} <= {f["field"] for f in rep["findings"]}

    # 10. evidence-check
    scope_rel = write("ev_scope.json", good_scope)
    public_scope = copy.deepcopy(good_scope)
    public_scope["publication"] = "public release of the redacted report"
    public_rel = write("ev_scope_public.json", public_scope)
    good_ev = json.loads((HERE / "evidence.example.json").read_text(encoding="utf-8"))
    good_ev[0]["observation"] += "; the token count of the log was not recorded"

    def ev_run(name, records, scope=scope_rel):
        rep = f"{REL_REP}/evidence_{name}.json"
        r = cli("evidence-check", write(f"evidence_{name}.json", records), "--scope", scope, "--json", rep)
        data = read_json(rep)
        measured[f"evidence_{name}"] = {"exit": r.returncode, "verdict": data["verdict"], "findings": len(data.get("findings", []))}
        return r, data, (HERE / rep).read_text(encoding="utf-8")

    r, rep, _ = ev_run("good", good_ev)
    checks["evidence_good_passes"] = r.returncode == 0 and rep["verdict"] == "PASS" and rep["records"] == 4
    secrets = fake_secrets()
    planted = copy.deepcopy(good_ev)
    planted[1]["observation"] = "captured config: " + secrets["credential_assignment"]
    planted[1]["notes"] = {"blob": [secrets["private_key_block"], secrets["aws_access_key_id"]]}
    planted[2]["source"] = " ".join([secrets["github_token"], secrets["slack_token"], secrets["jwt"]])
    r, rep, raw = ev_run("secret", planted)
    found = {m.split("(")[1].split(")")[0] for m in (f["message"] for f in rep["findings"]) if "secret-looking" in m}
    checks["evidence_planted_secret_fails"] = r.returncode == 1 and rep["verdict"] == "FAIL"
    checks["evidence_all_six_secret_patterns_found"] = found == set(secrets)
    checks["evidence_report_does_not_echo_secrets"] = not any(s in raw for s in secrets.values())
    measured["secret_patterns_found"] = sorted(found)
    # Remove the planted fixture so the catalogue's own secret scan never meets a secret-shaped file.
    (HERE / FIX / "evidence_secret.json").unlink()
    checks["planted_secret_fixture_removed"] = not (HERE / FIX / "evidence_secret.json").exists()
    wrong_t = copy.deepcopy(good_ev)
    wrong_t[3]["target"] = "someone-elses-app"
    r, rep, _ = ev_run("wrong_target", wrong_t)
    checks["evidence_wrong_target_fails"] = r.returncode == 1 and any("does not match" in f["message"] for f in rep["findings"])
    r, rep, _ = ev_run("unredacted_public", good_ev, public_rel)
    checks["evidence_unredacted_public_needs_review"] = (r.returncode == 2 and rep["verdict"] == "NEEDS_REVIEW"
                                                         and rep["publication_mentions_public"] is True)
    redacted = copy.deepcopy(good_ev)
    for rec in redacted:
        rec["redacted"] = True
    r, rep, _ = ev_run("redacted_public", redacted, public_rel)
    checks["evidence_redacted_public_passes"] = r.returncode == 0
    nolim = copy.deepcopy(good_ev)
    nolim[2]["limitations"] = ""
    r, rep, _ = ev_run("interpretation_no_limits", nolim)
    checks["evidence_interpretation_without_limits_needs_review"] = r.returncode == 2
    broken = copy.deepcopy(good_ev)
    broken[1]["evidence_id"] = broken[0]["evidence_id"]
    broken[2]["type"] = "guess"
    del broken[3]["source"]
    r, rep, _ = ev_run("broken", broken)
    msgs = " | ".join(f["message"] for f in rep["findings"])
    checks["evidence_duplicate_unknown_type_missing_field_fail"] = (r.returncode == 1 and "duplicate evidence_id" in msgs
                                                                    and "unknown type" in msgs and "missing field 'source'" in msgs)

    # 11. the shipped examples, run from the catalogue root as the README shows
    ex_dir = FIX / "example"
    ex_dir.mkdir(parents=True)
    shutil.copy(HERE / "cases.example.json", ex_dir / "cases.example.json")
    shutil.copy(HERE / "cases.example.oracle.lock", ex_dir / "cases.example.oracle.lock")
    r = cli("run", "--cases", "kit/oraclegate/out/fixtures/example/cases.example.json",
            "--cmd", "python kit/oraclegate/example_impl.py", "--json", "kit/oraclegate/out/reports/example_run.json", cwd=ROOT)
    rep = read_json(f"{REL_REP}/example_run.json")
    checks["example_run_from_root_passes_with_shipped_lock"] = (r.returncode == 0 and rep["verdict"] == "PASS"
                                                                and rep["lock"]["status"] == "match")
    r1 = cli("scope-check", "kit/oraclegate/scope.example.json", cwd=ROOT)
    r2 = cli("evidence-check", "kit/oraclegate/evidence.example.json", "--scope", "kit/oraclegate/scope.example.json", cwd=ROOT)
    checks["example_scope_and_evidence_pass_from_root"] = r1.returncode == 0 and r2.returncode == 0

    secs = round(time.time() - t_start, 1)
    measured["test_seconds"] = secs
    checks["runs_under_2_minutes"] = secs < 120
    checks = {k: bool(v) for k, v in checks.items()}
    result = {"tool": "oraclegate", "pass": all(checks.values()), "checks": checks, "measured": measured}
    (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print(f"{sum(checks.values())}/{len(checks)} checks, {secs} s")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Run the V15 package starter and runtimegate on the same list of tricks and write out/crosscheck.json.

  python crosscheck.py [--starter DIR]

The starter is run unmodified, from a copy, through its own command line. It comes from the user's V15 package
(examples/v15-runtime-gate) and is not part of this kit. Without it this script exits 2 and keeps the last result.
The list in tricks.py was fixed before either gate was run on it.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runtimegate as rg  # noqa: E402
import tricks as tk  # noqa: E402

FILES = ("runtime_gate.py", "test_runtime_gate.py", "spec.json", "synthetic-observed.json")


def find_starter(given):
    root = HERE.parents[1]
    places = [given, os.environ.get("V15_STARTER"), root / "augur/data/v15/v15-runtime-gate", root / "augur/data/v15/examples/v15-runtime-gate", root / "examples/v15-runtime-gate"]
    return next((Path(p) for p in places if p and all((Path(p) / f).is_file() for f in FILES)), None)


def run_mine(folder, change, after):
    b = tk.Bundle(rg.build_identity)
    if change:
        change(b)
    p = b.write(folder, tk.same_file if after == "same_file" else after)
    try:
        return rg.check(p["evidence"], p["contract"], p["expected"], p["lock"], p["source"], p["artifacts"], now=tk.NOW)["overall"]
    except rg.BadInput:
        return "BAD_INPUT"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--starter")
    starter = find_starter(parser.parse_args().starter)
    if not starter:
        print("starter not found: NOT RUN (give --starter DIR). out/crosscheck.json keeps the last result.")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="crosscheck-"))
    try:
        home = tmp / "starter"
        home.mkdir()
        for f in FILES:
            shutil.copyfile(starter / f, home / f)
        tests = subprocess.run([sys.executable, "-m", "unittest", "-v"], cwd=home, capture_output=True, text=True)
        ran = re.search(r"Ran (\d+) tests?", tests.stderr)
        own = {"exit_code": tests.returncode, "tests": int(ran.group(1)) if ran else 0, "ok": tests.stderr.rstrip().endswith("OK")}

        def run_starter(name, spec, observed):
            (home / "s.json").write_text(spec)
            (home / "o.json").write_text(observed)
            r = subprocess.run([sys.executable, "runtime_gate.py", "s.json", "o.json"], cwd=home, capture_output=True, text=True)
            return "PASS" if r.returncode == 0 else "FAIL"

        rows = []
        for name, what, _, change, after, starter_trick in tk.TRICKS:
            spec, observed, visible = tk.starter_inputs(starter_trick)
            theirs = run_starter(name, spec, observed)
            rows.append({"trick": name, "what": what, "visible_in_starter_format": visible, "starter": theirs, "runtimegate": run_mine(tmp / name, change, after)})
        clean = []
        for name, what, change, starter_trick in tk.CLEAN:
            spec, observed, _ = tk.starter_inputs(starter_trick)
            clean.append({"clean": name, "what": what, "starter": run_starter(name, spec, observed), "runtimegate": run_mine(tmp / f"clean-{name}", change, None)})
        limits = []
        for name, what, change, starter_trick in tk.KNOWN_MISSES:
            spec, observed, _ = tk.starter_inputs(starter_trick)
            limits.append({"trick": name, "what": what, "starter": run_starter(name, spec, observed), "runtimegate": run_mine(tmp / f"limit-{name}", change, None)})
        missed = lambda who, rs: [r["trick"] for r in rs if r[who] == "PASS"]  # noqa: E731
        seen = [r for r in rows if r["visible_in_starter_format"]]
        result = {
            "date": date.today().isoformat(), "starter_sha256": {f: hashlib.sha256((starter / f).read_bytes()).hexdigest() for f in FILES}, "starter_own_tests": own,
            "tricks": len(rows), "starter_caught": sum(r["starter"] != "PASS" for r in rows), "runtimegate_caught": sum(r["runtimegate"] != "PASS" for r in rows),
            "visible_to_starter": {"tricks": len(seen), "caught": sum(r["starter"] != "PASS" for r in seen), "missed": missed("starter", seen)},
            "outside_starter_format": {"tricks": len(rows) - len(seen), "note": "the starter has no input that could show these; its README names most of them as out of scope"},
            "runtimegate_missed": missed("runtimegate", rows),
            "clean": {"bundles": len(clean), "starter_flagged": sum(c["starter"] != "PASS" for c in clean), "runtimegate_flagged": sum(c["runtimegate"] != "PASS" for c in clean)},
            "known_misses": limits, "rows": rows, "clean_rows": clean}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "crosscheck.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"starter's own tests: {own['tests']} ran, {'OK' if own['ok'] else 'NOT OK'}")
    print(f"{len(rows)} tricks: starter caught {result['starter_caught']}, runtimegate caught {result['runtimegate_caught']}")
    print(f"  visible in the starter's format: {len(seen)}, starter caught {result['visible_to_starter']['caught']}, missed {result['visible_to_starter']['missed']}")
    print(f"  outside its format: {len(rows) - len(seen)}")
    print(f"clean bundles flagged: starter {result['clean']['starter_flagged']}, runtimegate {result['clean']['runtimegate_flagged']} of {len(clean)}")
    print(f"known limits: {len(limits)} consistent forgeries, missed by the starter {sum(x['starter'] == 'PASS' for x in limits)}, by runtimegate {sum(x['runtimegate'] == 'PASS' for x in limits)}")
    return 0 if own["ok"] and not result["runtimegate_missed"] and not result["clean"]["runtimegate_flagged"] else 1


if __name__ == "__main__":
    sys.exit(main())

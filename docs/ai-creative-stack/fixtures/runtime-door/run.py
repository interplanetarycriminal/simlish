#!/usr/bin/env python3
"""One door contract, several implementations, one gate.

  python run.py                     record the browser door and, when Unreal Engine 5.7.3 is here, the C++ and Blueprint doors
  python run.py --skip-unreal       browser only; the Unreal part is reported as NOT RUN and its recorded evidence is kept
  python run.py --recheck           record nothing; check the committed evidence again
  Options: --work DIR (large, disposable), --ue DIR (or UE_ROOT), --no-probe, --no-pictures

Exit codes: 0 everything ran and passed, 1 something failed, 2 some part was NOT RUN, 3 bad input.
The Unreal project is copied to the work folder. Build output, DDC and binaries stay there and are never committed.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1] / "kit" / "runtimegate"
sys.path.insert(0, str(KIT))
import runtimegate as rg  # noqa: E402

CONTRACT, EXPECTED, LOCK = (HERE / "contract" / f for f in ("contract.json", "expected.json", "lock.json"))
EVIDENCE, OUT = HERE / "evidence", HERE / "out"
BROWSER_FILES = [f"browser/{f}" for f in ("index.html", "page.mjs", "door.mjs", "scene.mjs", "probe.mjs", "variants.mjs")]
UNREAL_GLOBS = ["unreal/Source/*", "unreal/Config/*", "unreal/DoorLab.uproject"]
UNREAL_IMPLEMENTATIONS = ["unreal-cpp", "unreal-blueprint", "unreal-cpp-open85", "unreal-cpp-double-event", "unreal-cpp-reset-velocity", "unreal-blueprint-no-reverse"]
UNREAL_ARTIFACTS = ["Binaries/Win64/UnrealEditor-DoorLab.dll", "Binaries/Win64/UnrealEditor-DoorLabEditor.dll", "Content/BP_Door.uasset", "Content/BP_DoorNoReverse.uasset", "Content/DoorLevel.umap"]
SOUND = ["threejs", "unreal-cpp", "unreal-blueprint"]
KEEP = [r"LogInit: (Build|Engine Version|Compiled|Branch|OS):", r"Test Completed\.", r"LogDoorLab", r"DoorLab python probe", r"^\[\d+/\d+\] ", r"^Using Visual Studio", r"Total execution time", r"Using Parallel executor"]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, obj):
    rg.write_json(path, obj)


def stamp():
    return rg.iso(rg.now_utc())


class Failed(Exception):
    pass


def call(argv, log=None, env=None, cwd=None, timeout=1500):
    """Runs a process and keeps its output. Returns (exit code, seconds)."""
    start = time.time()
    if log:
        with open(log, "wb") as f:
            r = subprocess.run([str(a) for a in argv], stdout=f, stderr=subprocess.STDOUT, env=env, cwd=cwd, timeout=timeout)
    else:
        r = subprocess.run([str(a) for a in argv], env=env, cwd=cwd, timeout=timeout)
    return r.returncode, round(time.time() - start, 2)


# ---------------------------------------------------------------- evidence bundles

class Recording:
    """One build, one challenge and its runs, turned into one bundle per implementation."""

    def __init__(self, work, name):
        self.work = work / name
        shutil.rmtree(self.work, ignore_errors=True)
        self.work.mkdir(parents=True)
        self.attempts = []
        self.runs = {}

    def attempt(self, function, limits):
        for n in range(1, limits["max_retries"] + 2):
            entry = {"n": n, "started_at": stamp()}
            try:
                function()
                entry.update(outcome="passed", finished_at=stamp())
                self.attempts.append(entry)
                return
            except (Failed, subprocess.TimeoutExpired, OSError) as e:
                entry.update(outcome="failed", reason=str(e)[:300], finished_at=stamp())
                self.attempts.append(entry)
                print(f"  attempt {n} failed: {entry['reason']}")
        raise Failed(f"{len(self.attempts)} attempts failed")

    def seal(self, implementation, bundle, files):
        """files: run id -> {telemetry, asset, log, exit_code, started_at, finished_at}; copies them in and records their hashes."""
        shutil.rmtree(bundle, ignore_errors=True)
        bundle.mkdir(parents=True)

        def put(source, name):
            shutil.copyfile(source, bundle / name)
            return {"path": name, "sha256": rg.sha(bundle / name)}
        lock = load(LOCK)
        evidence = {"schema": "runtimegate.evidence/1", "contract_id": load(CONTRACT)["id"], "contract_sha256": lock["contract_sha256"], "expected_sha256": lock["expected_sha256"],
                    "implementation": implementation, "build_id": self.build["build_id"], "challenge": put(self.work / "challenge.json", "challenge.json"),
                    "gates": {"build": {"status": "passed", "record": put(self.work / "build.json", "build.json"), "log": put(self.work / "build.log", "build.log")},
                              "asset": {"status": "passed", "reports": [{"run_id": r, **put(f["asset"], f"asset-{r}.json")} for r, f in files.items()]},
                              "runtime": {"status": "passed", "runs": [{"run_id": r, "exit_code": f["exit_code"], "started_at": f["started_at"], "finished_at": f["finished_at"],
                                                                        "telemetry": put(f["telemetry"], f"telemetry-{r}.json"), "log": put(f["log"], f"{r}.log")} for r, f in files.items()]},
                              "packaged": {"status": "not_run", "reason": "no packaged build was made for this fixture"}},
                    "attempts": self.attempts}
        save(bundle / "evidence.json", evidence)


def scrubs(work, ue=None):
    pairs = [(str(work), "<work>"), (str(HERE), "<fixture>"), (str(ue), "<UE>")] if ue else [(str(work), "<work>"), (str(HERE), "<fixture>")]
    short = [(re.sub(r"^[A-Za-z]:[\\/]", "", a), b) for a, b in pairs[:2]]  # the editor also writes ../../../Users/... paths
    names = [(os.environ.get(k), f"<{k.lower()}>") for k in ("COMPUTERNAME", "USERNAME")]
    return pairs + short + [(str(Path.home()), "<home>")] + [(a, b) for a, b in names if a and len(a) > 3]


def publish(bundle, target, work, ue):
    """Copies a bundle into the fixture. Editor logs are trimmed and scrubbed, and say so; everything else is copied as it is."""
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(bundle, target)
    evidence = load(target / "evidence.json")
    contract = load(CONTRACT)
    build = load(target / "build.json")
    profiles = next(e["log_profiles"] for e in contract["engines"] if e["name"] == build["engine"]["name"])
    logs = [("build", evidence["gates"]["build"]["log"])] + [("runtime", r["log"]) for r in evidence["gates"]["runtime"]["runs"]]
    for purpose, ref in logs:
        path = target / ref["path"]
        text = rg.read_log(path)
        if len(text) < 6000 and not re.search(r"[A-Za-z]:[\\/]", text):
            continue
        cut, manifest = rg.trim_log(text, contract["log_profiles"][profiles[purpose]], KEEP, head=2, tail=2, scrub=scrubs(work, ue))
        cut = re.sub(r"(?<![A-Za-z])[A-Za-z]:[\\/](?![\\/])(?:[^\s\"'()\[\]]+[\\/])*", "<path>/", cut)
        path.write_text(cut, encoding="utf-8", newline="\n")
        ref["sha256"] = rg.sha(path)
        ref["trimmed_from"] = manifest
    save(target / "evidence.json", evidence)


def compact(report):
    """The live verdict without the detail of every passing check."""
    out = {k: v for k, v in report.items() if k not in ("checks", "assertions")}
    out["assertions"] = {i: {"status": a["status"], "values": a["values"], "spread": a["spread"], **({} if a["status"] == "PASS" else {"detail": a["detail"]})} for i, a in report["assertions"].items()}
    return out


def write_report(path, report):
    """One line per assertion keeps the file readable and small."""
    head = {k: v for k, v in report.items() if k != "assertions"}
    text = json.dumps(head, indent=1, ensure_ascii=False)[:-2] + ',\n "assertions": {\n' + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in report["assertions"].items()) + "\n }\n}\n"
    Path(path).write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- browser

def browser_env(work):
    """Chrome's throwaway profile goes into the work folder, which is disposable."""
    temp = work / "tmp"
    shutil.rmtree(temp, ignore_errors=True)
    temp.mkdir(parents=True, exist_ok=True)
    return {**os.environ, **dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(temp))}


def record_browser(work, contract):
    rec = Recording(work, "browser")
    node = shutil.which("node")
    script = HERE / "browser" / "run-browser.mjs"

    def go():
        code, seconds = call([node, script, "check", "--log", rec.work / "build.log"])
        if code:
            raise Failed("syntax check failed")
        version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
        page = (HERE / "browser" / "index.html").read_text(encoding="utf-8")
        integrity = json.loads(re.search(r'<script type="importmap">(.*?)</script>', page, re.S).group(1))["integrity"]
        rec.build = rg.make_build(HERE, ["browser/*"], HERE, BROWSER_FILES, {"name": "three.js", "version": "0.187.0"}, f"node {version} --check", "node run-browser.mjs check", code, seconds,
                                  external=[{"url": u, "integrity": i} for u, i in integrity.items()])
        save(rec.work / "build.json", rec.build)
        runs = contract["gates"]["runtime"]["min_runs"]
        challenge = rg.make_challenge(LOCK, rec.build, runs)
        save(rec.work / "challenge.json", challenge)
        rec.runs = {}
        for run_id, nonce in challenge["nonces"].items():
            folder = rec.work / run_id
            shutil.rmtree(folder, ignore_errors=True)
            started = stamp()
            code, seconds = call([node, script, "run", "--run", run_id, "--nonce", nonce, "--build-id", rec.build["build_id"], "--out", folder], env=browser_env(work))
            if code:
                raise Failed(f"{run_id} exited {code}")
            rec.runs[run_id] = {"folder": folder, "exit_code": code, "started_at": started, "finished_at": stamp(), "seconds": seconds}
    rec.attempt(go, contract["limits"])
    names = sorted(p.name[len("telemetry-"):-len(".json")] for p in next(iter(rec.runs.values()))["folder"].glob("telemetry-*.json"))
    for name in names:
        rec.seal(name, work / "bundles" / name, {r: {**f, "telemetry": f["folder"] / f"telemetry-{name}.json", "asset": f["folder"] / f"asset-{name}.json", "log": f["folder"] / f"run-{name}.log"} for r, f in rec.runs.items()})
    return rec, {n: (work / "bundles" / n, HERE, HERE) for n in names}, {"run_seconds": [f["seconds"] for f in rec.runs.values()], "build_seconds": rec.build["seconds"]}


# ---------------------------------------------------------------- Unreal

def find_unreal(given, wanted):
    """(root, None) or (None, reason)."""
    places = [given, os.environ.get("UE_ROOT"), "C:/Program Files/Epic Games/UE_5.7"]
    for place in filter(None, places):
        version = Path(place) / "Engine" / "Build" / "Build.version"
        editor = Path(place) / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
        if version.is_file() and editor.is_file():
            v = load(version)
            found = f"{v['MajorVersion']}.{v['MinorVersion']}.{v['PatchVersion']}"
            if found == wanted:
                return Path(place), None
            return None, f"found Unreal Engine {found}, the contract asks for {wanted}"
    return None, f"Unreal Engine {wanted} is not installed here"


class EditorState:
    """The editor writes to the user's own files even for a disposable project (recent projects, project records, a privacy
    marker). This keeps their bytes and puts them back, unless another editor is open and may be writing them too."""

    def __init__(self, version):
        local, shared = os.environ.get("LOCALAPPDATA"), os.environ.get("PROGRAMDATA")
        files = [Path(local) / "UnrealEngine" / version / "Saved/Config/WindowsEditor/EditorSettings.ini", Path(local) / "UnrealEngine/Editor/ProjectEditorRecords.json",
                 Path(local) / "UnrealEngine/Editor/ContentBrowser.json"] if local else []
        files += [Path(shared) / "Epic/NotAllowedUnattendedBugReports"] if shared else []
        self.before = {f: f.read_bytes() if f.is_file() else None for f in files}

    def restore(self):
        if "UnrealEditor" in subprocess.run(["tasklist"], capture_output=True, text=True).stdout:
            return "not restored: another editor is open"
        changed = []
        for f, data in self.before.items():
            now = f.read_bytes() if f.is_file() else None
            if now == data:
                continue
            changed.append(f.name)
            if data is None:
                f.unlink()
            else:
                f.write_bytes(data)
        return changed


def log_time(text, pattern):
    """UTC time of the first log line that matches."""
    m = re.search(r"^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]\[[^\]]*\].*?" + pattern, text, re.M)
    if not m:
        raise Failed(f"log has no line matching {pattern}")
    *parts, ms = map(int, m.groups()[:7])
    return datetime(*parts, ms * 1000, tzinfo=timezone.utc)


def record_unreal(work, ue, contract, probe):
    rec = Recording(work, "unreal")
    project = work / "ue"
    ddc = work / "d"
    if len(str(ddc)) > 119:  # the file system DDC refuses longer paths
        ddc = Path(tempfile.gettempdir()) / "runtime-door-ddc"
    env = {**os.environ, "UE-LocalDataCachePath": str(ddc), "UE-SharedDataCachePath": "None"}
    timing = {}

    def editor(name, *args):
        log = rec.work / f"{name}.log"
        argv = [ue / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe", project / "DoorLab.uproject", *args, "-nullrhi", "-unattended", "-nopause", "-nosplash", "-NoSound", "-buildmachine",
                "-NoZenAutoLaunch", "-DDC=InstalledNoZenLocalFallback", "-httpproxy=127.0.0.1:9",
                "-ini:EditorSettings:[/Script/UnrealEd.AnalyticsPrivacySettings]:bSendUsageData=False,[/Script/UnrealEd.CrashReportsPrivacySettings]:bSendUnattendedBugReports=False",
                f"-abscrashreportclientlog={rec.work / 'crash-monitor.log'}", "-stdout", "-FullStdOutLogOutput", f"-abslog={log}"]
        begin = rg.now_utc()
        code, seconds = call(argv, rec.work / f"{name}.stdout.txt", env)
        return code, seconds, log, begin

    def go():
        shutil.rmtree(project, ignore_errors=True)
        shutil.copytree(HERE / "unreal", project, ignore=shutil.ignore_patterns("Python"))
        shutil.copyfile(CONTRACT, rec.work / "contract.json")
        command = ["Engine/Build/BatchFiles/Build.bat", "DoorLabEditor", "Win64", "Development", "-Project=DoorLab.uproject", "-WaitMutex", "-NoUBA", "-NoXGE", "-NoFASTBuild", "-NoHotReload", "-MaxParallelActions=8"]
        code, seconds = call([ue / command[0], *command[1:4], f"-Project={project / 'DoorLab.uproject'}", *command[5:], f"-Log={rec.work / 'ubt.log'}"], rec.work / "ubt.stdout.txt")
        timing["build_seconds"] = seconds
        if code:
            raise Failed(f"UnrealBuildTool exited {code}")
        build_code = code
        code, seconds, log, _ = editor("assets", "-run=DoorLabAssets", f"-DoorOut={rec.work}")
        timing["create_assets_seconds"] = seconds
        if code:
            raise Failed(f"asset commandlet exited {code}")
        ubt = rg.read_log(rec.work / "ubt.stdout.txt")
        (rec.work / "build.log").write_text(ubt + "\n--- asset commandlet ---\n" + rg.read_log(log), encoding="utf-8", newline="\n")
        toolchain = re.search(r"Using (Visual Studio \d+ [\d.]+ toolchain)", ubt)
        sdk = re.search(r"Windows ([\d.]+) SDK", ubt)
        rec.build = rg.make_build(HERE, UNREAL_GLOBS, project, UNREAL_ARTIFACTS, {"name": "Unreal Engine", "version": "5.7.3"},
                                  f"{toolchain.group(1) if toolchain else 'unknown'}, Windows SDK {sdk.group(1) if sdk else 'unknown'}", " ".join(command) + "; UnrealEditor-Cmd DoorLab.uproject -run=DoorLabAssets", build_code,
                                  timing["build_seconds"])
        save(rec.work / "build.json", rec.build)
        challenge = rg.make_challenge(LOCK, rec.build, contract["gates"]["runtime"]["min_runs"])
        save(rec.work / "challenge.json", challenge)
        rec.runs = {}
        timing["runs"] = []
        for run_id, nonce in challenge["nonces"].items():
            folder = rec.work / run_id
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir()
            started = stamp()
            code, seconds, log, begin = editor(run_id, "-ExecCmds=Automation RunTests DoorLab; Quit", "-TestExit=Automation Test Queue Empty", f"-DoorOut={folder}", f"-DoorContract={rec.work / 'contract.json'}",
                                               f"-DoorBuildId={rec.build['build_id']}", f"-DoorNonce={nonce}", f"-DoorRun={run_id}")
            if code:
                raise Failed(f"{run_id}: editor exited {code}")
            text = rg.read_log(log)
            ready, done = log_time(text, r"Found \d+ automation tests"), log_time(text, r"\*\*\*\* TEST COMPLETE")
            timing["runs"].append({"run": run_id, "editor_start_seconds": round((ready - begin).total_seconds(), 2), "test_seconds": round((done - ready).total_seconds(), 2), "process_seconds": seconds})
            print(f"  {run_id}: start {timing['runs'][-1]['editor_start_seconds']} s, tests {timing['runs'][-1]['test_seconds']} s")
            rec.runs[run_id] = {"folder": folder, "exit_code": code, "started_at": started, "finished_at": stamp(), "log": log}
    state = EditorState("5.7")
    try:
        rec.attempt(go, contract["limits"])
        if probe:
            script = HERE / "unreal" / "Python" / "probe_blueprint_api.py"
            for name, extra in (("probe", []), ("probe-plugins", ["-EnablePlugins=PCG,ControlRig"])):
                _, timing[f"{name}_seconds"], _, _ = editor(name, f"-ExecutePythonScript={script}", f"-DoorOut={rec.work}", *extra)
    finally:
        timing["user_files_restored"] = state.restore()
    for name in UNREAL_IMPLEMENTATIONS:
        rec.seal(name, work / "bundles" / name, {r: {**f, "telemetry": f["folder"] / f"telemetry-{name}.json", "asset": f["folder"] / f"asset-{name}.json"} for r, f in rec.runs.items()})
    OUT.mkdir(exist_ok=True)
    for graph in ("BP_Door", "BP_DoorNoReverse"):
        shutil.copyfile(rec.work / f"graph-{graph}.json", OUT / f"graph-{graph}.json")
    if probe:
        for f in ("blueprint-python-api.json", "blueprint-python-api-with-plugins.json"):
            shutil.copyfile(rec.work / f, OUT / f)
    return rec, {n: (work / "bundles" / n, HERE, project) for n in UNREAL_IMPLEMENTATIONS}, timing


# ---------------------------------------------------------------- judging

def judge_defect(defect, report):
    """Rejected for the right reason: exactly the predicted assertions fail, and no integrity check does."""
    failed = {f["name"] for f in report["failed"]}
    assertions = {i for i, a in report["assertions"].items() if a["status"] == "FAIL"}
    want = set(defect["must_fail"])
    other = sorted(failed - assertions)
    return {"implementation": defect["implementation"], "defect": defect["defect"], "overall": report["overall"], "predicted": len(want), "failed": len(assertions),
            "not_predicted": sorted(assertions - want), "predicted_but_passed": sorted(want - assertions), "integrity_failures": other,
            "rejected_for_the_right_reason": report["overall"] == "FAIL" and assertions == want and not other}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--work", default=os.environ.get("RUNTIME_DOOR_WORK") or str(Path(tempfile.gettempdir()) / "runtime-door"))
    p.add_argument("--ue")
    for flag in ("--skip-unreal", "--skip-browser", "--recheck", "--no-probe", "--no-pictures"):
        p.add_argument(flag, action="store_true")
    a = p.parse_args()
    work = Path(a.work).resolve()
    contract = rg.validate_contract(load(CONTRACT))
    OUT.mkdir(exist_ok=True)

    derived = subprocess.run([sys.executable, str(HERE / "contract" / "derive.py"), "--check"], capture_output=True, text=True)
    if derived.returncode or not LOCK.is_file():
        print("expected results do not match their derivation, or the lock is missing:", derived.stdout, derived.stderr)
        return 3
    previous = load(OUT / "result.json") if (OUT / "result.json").is_file() else {}
    parts, live = {}, {}

    def record(name, function, *args):
        print(f"{name}: recording")
        try:
            rec, bundles, timing = function(work, *args)
        except Failed as e:
            parts[name] = {"status": "FAIL", "reason": str(e)}
            return None
        live.update(bundles)
        parts[name] = {"status": "RECORDED", "date": rec.build["created_at"], "engine": rec.build["engine"], "toolchain": rec.build["toolchain"], "build_id": rec.build["build_id"],
                       "attempts": len(rec.attempts), "timing": timing, "implementations": sorted(bundles)}
        return rec

    ue = None
    if a.recheck or a.skip_browser:
        parts["browser"] = {"status": "NOT RUN", "reason": "recheck only" if a.recheck else "skipped on request"}
    elif not shutil.which("node"):
        parts["browser"] = {"status": "NOT RUN", "reason": "node is not installed"}
    else:
        record("browser", record_browser, contract)
    if a.recheck or a.skip_unreal:
        parts["unreal"] = {"status": "NOT RUN", "reason": "recheck only" if a.recheck else "skipped on request"}
    else:
        ue, why = find_unreal(a.ue, next(e["version"] for e in contract["engines"] if e["name"] == "Unreal Engine"))
        if ue is None:
            parts["unreal"] = {"status": "NOT RUN", "reason": why}
        else:
            record("unreal", record_unreal, ue, contract, not a.no_probe)

    # Live verdicts: source, binaries and full logs are all here.
    verdicts = {}
    for name, (bundle, source, artifacts) in live.items():
        report = rg.check(bundle, CONTRACT, EXPECTED, LOCK, source, artifacts)
        verdicts[name] = report
        publish(bundle, EVIDENCE / name, work, ue)
        write_report(EVIDENCE / name / "report.json", compact(report))
        print(f"{report['overall']:12} {name}: {report['counts']}")

    defects = {d["implementation"]: d for d in load(HERE / "contract" / "defects.json")["defects"]}
    judged = [judge_defect(defects[n], r) for n, r in verdicts.items() if n in defects]
    for j in judged:
        print(f"{'right reason' if j['rejected_for_the_right_reason'] else 'WRONG REASON':12} {j['implementation']}: {j['failed']} of {j['predicted']} predicted assertions failed; extra {j['not_predicted']}; missing {j['predicted_but_passed']}")

    comparisons = []
    for x, y in (("threejs", "unreal-cpp"), ("unreal-cpp", "unreal-blueprint"), ("threejs", "unreal-blueprint")):
        roots = [live[n][1:] if n in live else (None, None) for n in (x, y)]
        places = [live[n][0] if n in live else EVIDENCE / n for n in (x, y)]
        if all((q / "evidence.json").is_file() for q in places):
            c = rg.compare(*places, CONTRACT, EXPECTED, LOCK, *roots)
            comparisons.append({"a": x, "b": y, "recorded_now": all(n in live for n in (x, y)), **{k: c[k] for k in ("overall", "same_locked_contract", "disagreements", "largest_trace_difference")},
                                "event_orders_equal": all(t["events_equal"] for t in c["traces"].values())})
            print(f"{c['overall']:12} {x} against {y}: {len(c['disagreements'])} disagreements, largest angle difference {c['largest_trace_difference'].get('angle')}")

    # The committed copies, checked the way a reader without the engine can check them.
    recheck = {}
    for folder in sorted(EVIDENCE.glob("*/evidence.json")):
        name = folder.parent.name
        artifacts = HERE if name.startswith("threejs") else None
        r = rg.check(folder.parent, CONTRACT, EXPECTED, LOCK, HERE, artifacts)
        recorded = load(folder.parent / "report.json")
        same = {i: x["status"] for i, x in r["assertions"].items()} == {i: x["status"] for i, x in recorded["assertions"].items()}
        integrity = sorted(f["name"] for f in r["failed"] if f["name"] not in r["assertions"])
        unknown = sorted({u["name"].split(".")[-1] for u in r["unknown"] if u["required"]})
        recheck[name] = {"recorded": recorded["overall"], "recorded_at": recorded["checked_at"], "engine": recorded["engine"], "now": r["overall"], "assertions_reproduce": same, "integrity_failures": integrity, "unknown": unknown}
        print(f"recheck      {name}: recorded {recorded['overall']} on {recorded['checked_at'][:10]}, now {r['overall']}; assertions reproduce: {same}; not checkable here: {unknown}")

    if not a.no_pictures and not a.recheck and "threejs" in verdicts:
        sys.path.insert(0, str(HERE))
        import pictures
        pictures.make(HERE, work, EVIDENCE, OUT, browser_env(work))

    for name in ("browser", "unreal"):  # a part that was not run keeps its earlier record, marked as such
        if parts[name]["status"] == "NOT RUN" and previous.get("parts", {}).get(name, {}).get("status") in ("RECORDED", "NOT RUN"):
            old = previous["parts"][name]
            parts[name]["last_recorded"] = old if old["status"] == "RECORDED" else old.get("last_recorded")
    bad = [n for n, x in parts.items() if x["status"] == "FAIL"] + [n for n in SOUND if n in verdicts and verdicts[n]["overall"] != "PASS"] + [j["implementation"] for j in judged if not j["rejected_for_the_right_reason"]]
    bad += [f"compare {c['a']} {c['b']}" for c in comparisons if c["overall"] == "FAIL" or c["disagreements"]]
    bad += [f"recheck {n}" for n, r in recheck.items() if not r["assertions_reproduce"] or r["integrity_failures"]]
    waiting = [n for n, x in parts.items() if x["status"] == "NOT RUN"]
    status = "FAIL" if bad else "NEEDS_REVIEW" if waiting else "PASS"
    result = {"pass": status == "PASS", "status": status, "date": stamp(), "failed": bad, "not_run": waiting, "parts": parts,
              "derivation": json.loads(derived.stdout), "lock": load(LOCK),
              "live": {n: {"overall": r["overall"], "counts": r["counts"], "flaky": r["flaky"], "largest_spread_over_runs": max((x["spread"] or 0 for x in r["assertions"].values()), default=None)} for n, r in verdicts.items()} or previous.get("live", {}),
              "defects": judged or previous.get("defects", []), "comparisons": comparisons, "recheck": recheck}
    if not verdicts:
        result["live_note"] = "nothing was recorded by this run; live verdicts and defect results are from the last recording"
    save(OUT / ("recheck.json" if a.recheck else "result.json"), result)
    print(f"{status}  not run: {waiting or 'nothing'}  failed: {bad or 'nothing'}")
    return {"PASS": 0, "FAIL": 1, "NEEDS_REVIEW": 2}[status]


if __name__ == "__main__":
    sys.exit(main())

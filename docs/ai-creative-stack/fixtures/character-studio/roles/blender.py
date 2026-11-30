"""Run a role script in headless Blender with the fixture's fixed flags.

  python roles/blender.py roles/modeler.py [-- args]

Blender is found in this order: the BLENDER variable, blender on PATH, then a default install location.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ["C:/Program Files/Blender Foundation/Blender 5.2/blender.exe", "/Applications/Blender.app/Contents/MacOS/Blender", "/usr/bin/blender"]


def find_blender():
    for c in [os.environ.get("BLENDER"), shutil.which("blender"), *CANDIDATES]:
        if c and Path(c).is_file():
            return c
    sys.exit("Blender not found. Set BLENDER to its path.")


def main():
    script, rest = sys.argv[1], sys.argv[2:]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([find_blender(), "--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1", "--python", str(ROOT / script), *rest],
                       cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    keep = [x for x in r.stdout.splitlines() if x.split(" ")[0] in ("MODELER", "RIGGER", "ANIMATOR", "EXPORT", "CLEARANCE", "REIMPORT", "HERO") or x.startswith("  over") or "Error" in x]
    print("\n".join(keep))
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:])
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())

"""Does the delivered film's sound start where the film's own cue list says it should?

  python checks/soundsync.py VIDEO CUES_JSON

Onset ratio at t: RMS of the 0.12 s after t over RMS of the 0.12 s ending 0.03 s before t. A cue passes when the
ratio is at least 1.5, is below 1.5 a quarter second to either side, and the strongest onset within 0.2 s of the cue
is at most two film frames (83 ms) away.
"""
import json
import subprocess
import sys

import numpy as np

SR = 16000
raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", sys.argv[1], "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
x = np.frombuffer(raw, "<f4")
C = json.load(open(sys.argv[2], encoding="utf-8"))
rms = lambda a, b: float(np.sqrt((x[int(a * SR):int(b * SR)] ** 2).mean())) + 1e-9
ratio = lambda t: rms(t, t + 0.12) / rms(t - 0.15, t - 0.03)
cues = [("launch", C["launches"][0]), ("touchdown", C["touchdowns"][0])] + [(f"answer-{i + 1}", t) for i, t in enumerate(C["answers"])] + [("tower", C["tower"])]
rows = []
for name, t in cues:
    grid = np.arange(t - 0.2, t + 0.2, 1 / 96)
    best = float(grid[int(np.argmax([ratio(q) for q in grid]))])
    r = {"cue": name, "t": round(t, 4), "ratio": round(ratio(t), 2), "off_before": round(ratio(t - 0.25), 2), "off_after": round(ratio(t + 0.25), 2), "strongest_onset_ms": round((best - t) * 1000)}
    r["pass"] = r["ratio"] >= 1.5 and r["off_before"] < 1.5 and r["off_after"] < 1.5 and abs(r["strongest_onset_ms"]) <= 83
    rows.append(r)
late = [ratio(t + 0.5) >= 1.5 for _, t in cues]
print(json.dumps({"pass": all(r["pass"] for r in rows), "cues": rows, "planted_half_second_late_passes": sum(late)}))

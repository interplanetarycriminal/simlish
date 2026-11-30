"""Pictures of the recorded evidence: out/door-sheet.png (browser frames) and out/traces.svg (recorded curves against the locked ones)."""
import json
import shutil
import subprocess
from pathlib import Path

SURFACE, INK, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3de"
EXPECTED, SOUND, DEFECT = "#d3d2cb", "#2a78d6", "#e34948"
PANEL_W, PANEL_H, GAP, LEFT, TOP = 520, 250, 70, 64, 124


def sheet(here, work, out, env=None):
    from PIL import Image
    frames = work / "frames"
    shutil.rmtree(frames, ignore_errors=True)
    r = subprocess.run([shutil.which("node"), str(here / "browser" / "run-browser.mjs"), "frames", "--out", str(frames)], capture_output=True, text=True, env=env)
    if r.returncode:
        print("  frames not rendered:", r.stderr[-300:])
        return
    tiles = [Image.open(frames / f"frame-{i}.png").convert("RGB").resize((640, 360), Image.LANCZOS) for i in range(6)]
    page = Image.new("RGB", (2 * 640 + 8, 3 * 360 + 16), SURFACE)
    for i, tile in enumerate(tiles):
        page.paste(tile, ((i % 2) * 648, (i // 2) * 368))
    page.save(out / "door-sheet.png", optimize=True)


class Panel:
    """One small plot. Data coordinates in, SVG text out."""

    def __init__(self, index, title, note, xs, ys, xticks, yticks, xlabel, ylabel, square=False):
        self.x0 = LEFT + (index % 2) * (PANEL_W + GAP + 40)
        self.y0 = TOP + (index // 2) * (PANEL_H + 130)
        self.w = PANEL_H * (xs[1] - xs[0]) / (ys[1] - ys[0]) if square else PANEL_W
        self.xs, self.ys = xs, ys
        self.parts = [f'<text x="{self.x0}" y="{self.y0 - 36}" class="title">{title}</text>', f'<text x="{self.x0}" y="{self.y0 - 14}" class="note">{note}</text>']
        for v in yticks:
            y = self.py(v)
            self.parts.append(f'<line x1="{self.x0}" y1="{y:.1f}" x2="{self.x0 + self.w:.1f}" y2="{y:.1f}" stroke="{GRID}"/><text x="{self.x0 - 8}" y="{y + 4:.1f}" class="tick" text-anchor="end">{v:g}</text>')
        for v in xticks:
            self.parts.append(f'<text x="{self.px(v):.1f}" y="{self.y0 + PANEL_H + 20}" class="tick" text-anchor="middle">{v:g}</text>')
        self.parts.append(f'<text x="{self.x0 + self.w:.1f}" y="{self.y0 + PANEL_H + 40}" class="tick" text-anchor="end">{xlabel}</text><text x="{self.x0}" y="{self.y0 + PANEL_H + 40}" class="tick">{ylabel}</text>')

    def px(self, v):
        return self.x0 + (v - self.xs[0]) / (self.xs[1] - self.xs[0]) * self.w

    def py(self, v):
        return self.y0 + PANEL_H - (v - self.ys[0]) / (self.ys[1] - self.ys[0]) * PANEL_H

    def line(self, xs, ys, color, width, label, at=None):
        points = " ".join(f"{self.px(x):.1f},{self.py(y):.1f}" for x, y in zip(xs, ys))
        self.parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"><title>{label}</title></polyline>')

    def label(self, x, y, text, color, anchor="start"):
        """Text in ink, with a short colored mark beside it."""
        px, py = self.px(x), self.py(y)
        shift = 16 if anchor == "start" else -16
        mark = f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px + shift * 0.75:.1f}" y2="{py:.1f}" stroke="{color}" stroke-width="3" stroke-linecap="round"/>'
        self.parts.append(f'{mark}<text x="{px + shift:.1f}" y="{py + 4:.1f}" class="label" text-anchor="{anchor}">{text}</text>')


def traces(evidence, contract_dir, out):
    expected = json.loads((contract_dir / "expected.json").read_text(encoding="utf-8"))["series"]

    def recorded(name, scenario):
        doc = json.loads((evidence / name / "telemetry-run-1.json").read_text(encoding="utf-8"))
        return next(s for s in doc["scenarios"] if s["id"] == scenario)

    panels = []
    angle = ([0, 30, 60, 90], "seconds", "panel angle, degrees")

    a, b = recorded("threejs", "open_once"), recorded("threejs-open85", "open_once")
    p = Panel(0, "Stops at 85 degrees", "three.js, scenario open_once. Every event and count is still right.", (0, 2.2), (0, 96), [0, 0.5, 1, 1.5, 2], angle[0], *angle[1:])
    p.line(a["t"], expected["open_once"]["angle"], EXPECTED, 8, "locked expectation")
    p.line(a["t"], a["angle"], SOUND, 2, "sound door")
    p.line(b["t"], b["angle"], DEFECT, 2, "85 degree door")
    p.label(1.83, 70, "defect", DEFECT)
    p.label(0.42, 80, "sound door", SOUND)
    p.label(0.42, 68, "locked expectation", EXPECTED)
    panels.append(p)

    a, b = recorded("unreal-cpp", "reset_while_moving"), recorded("unreal-cpp-reset-velocity", "reset_while_moving")
    p = Panel(1, "Reset leaves it moving", "Unreal C++, scenario reset_while_moving. Reset at 1.1 s, press at 2.0 s.", (0, 3.4), (0, 96), [0, 1, 2, 3], angle[0], *angle[1:])
    p.line(a["t"], expected["reset_while_moving"]["angle"], EXPECTED, 8, "locked expectation")
    p.line(a["t"], a["angle"], SOUND, 2, "sound door")
    p.line(b["t"], b["angle"], DEFECT, 2, "reset velocity door")
    p.label(0.12, 74, "reported closed,", DEFECT)
    p.parts.append(f'<text x="{p.px(0.12) + 16:.1f}" y="{p.py(74) + 22:.1f}" class="label">drifting open</text>')
    panels.append(p)

    a, b = recorded("unreal-blueprint", "blocked_closing"), recorded("unreal-blueprint-no-reverse", "blocked_closing")
    p = Panel(2, "Closes through the obstacle", "Unreal Blueprint, scenario blocked_closing. Obstacle at 14.06 degrees.", (0, 4.1), (0, 96), [0, 1, 2, 3, 4], angle[0], *angle[1:])
    p.parts.append(f'<line x1="{p.px(1.83):.1f}" y1="{p.py(14.0625):.1f}" x2="{p.px(4.1):.1f}" y2="{p.py(14.0625):.1f}" stroke="{MUTED}" stroke-dasharray="3 4"/><text x="{p.px(1.83) - 6:.1f}" y="{p.py(14.0625) + 4:.1f}" class="label" text-anchor="end">obstacle</text>')
    p.line(a["t"], expected["blocked_closing"]["angle"], EXPECTED, 8, "locked expectation")
    p.line(a["t"], a["angle"], SOUND, 2, "sound door")
    p.line(b["t"], b["angle"], DEFECT, 2, "no reverse door")
    p.label(3.2, 7, "passes through", DEFECT)
    panels.append(p)

    a, b = recorded("threejs", "open_once"), recorded("threejs-center-pivot", "open_once")
    p = Panel(3, "Turns about its own center", "three.js, path of the latch edge from above. The angle is right, the place is not.", (0, 1.0), (0, 1.0), [0, 0.45, 0.9], [0, 0.45, 0.9], "meters along the wall", "meters into the swing", square=True)
    p.line(a["tip_along"], a["tip_swing"], SOUND, 2, "sound door")
    p.line(b["tip_along"], b["tip_swing"], DEFECT, 2, "center pivot door")
    p.parts.append(f'<circle cx="{p.px(0):.1f}" cy="{p.py(0):.1f}" r="5" fill="{INK}"/><text x="{p.px(0) + 10:.1f}" y="{p.py(0) - 10:.1f}" class="label">hinge axis</text>')
    p.label(0.94, 0.5, "sound door", SOUND)
    p.label(0.94, 0.28, "defect", DEFECT)
    panels.append(p)

    width, height = 2 * PANEL_W + GAP + 40 + LEFT + 30, TOP + 2 * PANEL_H + 130 + 70
    style = (f'text{{font-family:"Segoe UI",system-ui,-apple-system,sans-serif;fill:{INK}}}.title{{font-size:17px;font-weight:650}}.note{{font-size:13.5px;fill:{MUTED}}}'
             f'.tick{{font-size:12.5px;fill:{MUTED}}}.label{{font-size:13.5px}}.head{{font-size:14px;fill:{MUTED}}}')
    head = (f'<text x="{LEFT}" y="30" class="head">Recorded curves, run 1. Gray: the locked closed-form expectation. Blue: the sound door, which lies on it. Red: a planted defect.</text>')
    (out / "traces.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Recorded door curves against locked expectations, with four planted defects">'
                                    f'<style>{style}</style><rect width="100%" height="100%" fill="{SURFACE}"/>{head}' + "\n".join("\n".join(p.parts) for p in panels) + "</svg>\n", encoding="utf-8", newline="\n")


def make(here, work, evidence, out, env=None):
    here, work, evidence, out = map(Path, (here, work, evidence, out))
    sheet(here, work, out, env)
    need = ["threejs", "threejs-open85", "threejs-center-pivot", "unreal-cpp", "unreal-cpp-reset-velocity", "unreal-blueprint", "unreal-blueprint-no-reverse"]
    if all((evidence / n / "telemetry-run-1.json").is_file() for n in need):
        traces(evidence, here / "contract", out)
    print("  pictures written")

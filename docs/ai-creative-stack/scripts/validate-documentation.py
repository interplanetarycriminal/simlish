#!/usr/bin/env python3
"""Validate documentation: required files, local links, diagrams, workflows, JSON files, secrets and private paths.

  python scripts/validate-documentation.py
"""
import importlib.util
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SVG_NS = "{http://www.w3.org/2000/svg}"

REQUIRED = """README.md AGENTS.md CLAUDE.md DESIGN.md AI_CREATIVE_STACK.md AI_CREATIVE_STACK_VISUAL.md ARCHITECTURE.md
REPOSITORIES.md SOURCES.md WORKFLOWS.md TOOL_SELECTION.md COMPATIBILITY.md INSTALLATION.md HARDWARE.md SECURITY.md
QUALITY_GATES.md CHANGELOG.md TAXONOMY.md
docs/3d-pipeline/image-to-3d.md docs/3d-pipeline/retopology.md docs/3d-pipeline/uv-and-materials.md
docs/3d-pipeline/rigging-and-skinning.md docs/3d-pipeline/animation-and-physics.md docs/3d-pipeline/gaussian-splatting.md
docs/3d-pipeline/comfyui-orchestration.md docs/3d-pipeline/asset-validation.md docs/3d-pipeline/export-contracts.md
registry/repositories.json registry/repositories.txt registry/core-repositories.txt registry/supplementary-repositories.txt
registry/compatibility.json registry/schema.json
registry/contracts/work-packages.schema.json registry/contracts/execution-ledger.schema.json registry/contracts/decision-log.schema.json
docs/strategy/README.md templates/strategy-evaluation.md AI_CREATIVE_STACK_V7_DRAFT.md
docs/game-development/README.md docs/game-development/engines-and-physics.md docs/game-development/assets-and-levels.md
docs/game-development/audio-and-narrative.md docs/game-development/multiplayer.md docs/game-development/artifact-contracts.md
docs/expressive-motion/README.md docs/expressive-motion/ownership.md docs/expressive-motion/pixel-effects.md
docs/expressive-motion/reference-comparison.md docs/expressive-motion/react-3d.md docs/cinematic-pipeline/README.md
docs/visual-spatial/README.md docs/workflows/sketch-to-premiere.md
docs/verifiable-blender/README.md docs/workflows/measured-blender-part.md docs/workflows/generated-mesh-hardening.md
fixtures/game-dev/README.md fixtures/expressive-motion/README.md kit/workledger/README.md
prompts/game-developer.md prompts/expressive-motion.md
prompts/activate-creative-agent.md prompts/creative-director.md prompts/frontend-design.md prompts/motion-design.md
prompts/3d-technical-artist.md prompts/3d-asset-factory.md prompts/spatial-reconstruction.md prompts/video-production.md
prompts/project-intelligence.md
templates/creative-brief.md templates/design-system.md templates/toolchain-plan.md templates/asset-manifest.json
templates/mesh-quality-report.md templates/rig-validation-report.md templates/shot-list.md templates/execution-report.md
scripts/validate-registry.py scripts/check-repositories.py scripts/validate-documentation.py
docs/character-performance/README.md docs/character-performance/retargeting.md docs/character-performance/sound-and-finishing.md
docs/blender-technical-artistry/README.md docs/blender-technical-artistry/uv-materials-atlas.md
docs/blender-technical-artistry/cloaks-and-secondary-motion.md docs/blender-technical-artistry/addon-compatibility.md
docs/code-driven-cinema/README.md docs/code-driven-cinema/deterministic-frames.md docs/code-driven-cinema/escapement-case-study.md
docs/character-studio/README.md docs/character-studio/export-and-effects.md docs/character-studio/motion-sources.md
docs/illustration-paper/README.md docs/illustration-paper/paper-and-loops.md docs/illustration-paper/cutouts-and-alpha.md
docs/interactive-learning/README.md docs/interactive-learning/collections.md
docs/runtime-verification/README.md docs/runtime-verification/unreal.md docs/runtime-verification/benchmarks.md
docs/world-building/README.md docs/world-building/representations.md docs/world-building/geodata-and-terrain.md
docs/directing/README.md docs/directing/timebase-and-sound.md docs/directing/evidence.md
registry/contracts/world-manifest.schema.json templates/director-contract.schema.json templates/director-contract.json prompts/film-director.md
docs/shaders/README.md library/README.md library/glsl-studies/README.md library/glsl-studies/PIN.json
scripts/check-director-contract.py docs/examples/film-evidence/probes.py docs/examples/film-evidence/result.json
fixtures/miniature-world/README.md fixtures/world-tools/README.md
docs/manual-corrections.md docs/pattern-crosswalk.md registry/id-migration.json scripts/check-contracts.py
registry/contracts/character-manifest.schema.json registry/contracts/performance-manifest.schema.json registry/contracts/shot-manifest.schema.json
registry/contracts/edit-manifest.schema.json registry/contracts/shot-render-manifest.schema.json registry/contracts/vfx-event-manifest.schema.json
templates/illustration-motion-spec.json templates/illustration-motion-spec.schema.json templates/interactive-lesson.json
templates/interactive-lesson.schema.json templates/runtime-contract.schema.json templates/unreal-runtime-contract.example.json
fixtures/character-studio/README.md fixtures/runtime-door/README.md
prompts/character-studio.md prompts/interactive-lesson.md prompts/runtime-verification.md AGENT_GUIDE.md
kit/README.md kit/run-tests.py""".split()

WORKFLOWS = """premium-website application-interface interactive-3d illustration-and-animation cinematic-video full-creative-pipeline
persistent-intelligence design-system-extraction 3d-asset-factory animation-ready-character spatial-reconstruction
comfyui-asset-processing surreal-cinematic-3d interactive-learning web-2d-game standalone-game multiplayer-arena
expressive-motion-production interactive-react-3d sketch-to-premiere measured-blender-part generated-mesh-hardening
character-performance animated-short game-ready-character character-showcase code-driven-film character-studio
hand-drawn-loop paper-world style-study-short cutout-explainer product-ui-motion
model-first-exhibit exhibit-film tested-gameplay-feature unreal-content-delivery
furnished-room toy-city terrain-diorama printable-terrain captured-environment miniature-film-showcase directed-short procedural-shader""".split()

if (ROOT / "registry/optional").is_dir():  # the V15+ edition carries the opt-in module
    REQUIRED += """docs/optional/software-analysis/README.md docs/optional/software-analysis/REPOSITORIES.md
registry/optional/software-analysis.json registry/optional/software-analysis.txt kit/oraclegate/README.md""".split()
    WORKFLOWS += ["spec-oracle-conformance", "owned-build-diagnostics"]

# 38 and 39 belong to the opt-in module, so published workflow numbers never move.
NUMBERED = [n for n in range(1, 48) if (ROOT / "registry/optional").is_dir() or n not in (38, 39)]

DIAGRAMS = """collection-provenance creative-architecture 3d-asset-production mesh-vs-gaussian rigging-and-skinning
comfyui-orchestration agent-decision-loop design-system-intelligence persistent-intelligence cinematic-video
asset-handoffs capability-matrix hardware-execution compatibility-overlap game-engine-selection physics-routing
game-asset-imports narrative-audio multiplayer-authority expressive-motion-selector motion-ownership pixel-atlas-import
reference-comparison react-3d-architecture cinema-ownership strategy-governance plan-action-ledger decision-review sketch-to-premiere
verification-loop measured-blender-part generated-mesh-hardening
performance-pipeline performance-retarget sound-picture-finishing technical-artistry cloak-ownership material-delivery
production-method-router deterministic-frames five-role-studio character-export-contract draw-to-post style-loop-contract alpha-delivery
model-first-learning learning-delivery runtime-gates representation-routing
world-pipeline world-representations room-or-terrain-first directing-loop film-evidence shader-routes""".split()

EMBEDS = {
    "README.md": ["collection-provenance", "creative-architecture", "3d-asset-production", "mesh-vs-gaussian", "capability-matrix", "compatibility-overlap",
                  "game-engine-selection", "expressive-motion-selector", "strategy-governance", "verification-loop",
                  "performance-pipeline", "five-role-studio", "draw-to-post", "model-first-learning", "runtime-gates",
                  "world-pipeline", "directing-loop", "shader-routes"],
    "AI_CREATIVE_STACK_VISUAL.md": ["agent-decision-loop", "creative-architecture", "3d-asset-production", "mesh-vs-gaussian", "asset-handoffs"],
}

SECRETS = [r"gh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{40,}", r"sk-ant-[A-Za-z0-9-]{20,}", r"\bsk-[A-Za-z0-9]{32,}",
           r"AKIA[0-9A-Z]{16}", r"\bhf_[A-Za-z0-9]{30,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"xox[baprs]-[A-Za-z0-9-]{10,}",
           r"AIza[0-9A-Za-z_-]{35}", r"\bagw_[A-Za-z0-9]{16,}"]
PRIVATE = [r"[A-Za-z]:[\\/]+Users[\\/]", r"/Users/[a-z]", r"[A-Za-z]:[\\/]+Aitrepreneur", r"AppData[\\/]+Local", r"scratchpad"]
PRIVATE_BYTES = re.compile(rb"(?i)[A-Za-z]:[\\/]+Users[\\/]|[A-Za-z]:[\\/]+Aitrepreneur|AppData[\\/]+Local")
TEXT = {".md", ".json", ".py", ".mjs", ".js", ".html", ".mmd", ".svg", ".txt", ".yml", ".yaml"}


def fail(msg):
    raise SystemExit(f"FAIL {msg}")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    for rel in REQUIRED:
        p = ROOT / rel
        if not p.is_file():
            fail(f"missing required file {rel}")
        if rel != "CLAUDE.md" and p.stat().st_size < 200:
            fail(f"{rel} looks like a placeholder ({p.stat().st_size} bytes)")

    files = [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts and "node_modules" not in p.parts]
    # vendored third-party documentation keeps its own links to files that are not included
    md = [p for p in files if p.suffix == ".md" and "upstream" not in p.parts]

    def anchors(doc):
        heads = re.findall(r"^#+\s+(.+)$", doc.read_text(encoding="utf-8"), re.M)
        return {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in heads}

    links = 0
    for path in md:
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            url = urlsplit(target)
            if url.scheme or url.netloc:
                continue
            dest = (path.parent / unquote(url.path)) if url.path else path
            if not dest.exists():
                fail(f"{path.relative_to(ROOT)} links to missing {target}")
            if url.fragment and dest.suffix == ".md" and url.fragment not in anchors(dest):
                fail(f"{path.relative_to(ROOT)} links to missing heading {target}")
            links += 1

    for p in files:
        if p.suffix == ".json":
            json.loads(p.read_text(encoding="utf-8"))

    # vendored sources must be exactly the pinned bytes
    for pin in sorted(ROOT.glob("library/*/PIN.json")):
        data = json.loads(pin.read_text(encoding="utf-8"))
        have = {p.relative_to(pin.parent / "upstream").as_posix() for p in (pin.parent / "upstream").rglob("*") if p.is_file()}
        if have != set(data["files"]):
            fail(f"{pin.relative_to(ROOT)}: files differ from the pin: {sorted(have ^ set(data['files']))[:3]}")
        for rel, meta in data["files"].items():
            if hashlib.sha256((pin.parent / "upstream" / rel).read_bytes()).hexdigest() != meta["sha256"]:
                fail(f"{pin.relative_to(ROOT)}: {rel} is not the pinned file")

    svgs = sorted((ROOT / "docs/diagrams").glob("*.svg"))
    mmds = sorted((ROOT / "docs/diagrams").glob("*.mmd"))
    if [p.stem for p in svgs] != [p.stem for p in mmds]:
        fail("every diagram needs an .svg and an .mmd with the same name")
    for name in DIAGRAMS:
        if not (ROOT / f"docs/diagrams/{name}.svg").is_file():
            fail(f"missing required diagram {name}")
    for p in svgs:
        root = ET.parse(p).getroot()
        if root.tag != f"{SVG_NS}svg" or not root.get("viewBox") or root.get("role") != "img":
            fail(f"{p.name}: needs an svg root with viewBox and role=img")
        if root.find(f"{SVG_NS}title") is None or root.find(f"{SVG_NS}desc") is None:
            fail(f"{p.name}: needs <title> and <desc>")
        if "prefers-color-scheme:dark" not in p.read_text(encoding="utf-8").replace(" ", ""):
            fail(f"{p.name}: no dark theme")
        if not re.search(r"^\s*flowchart ", (p.with_suffix(".mmd")).read_text(encoding="utf-8"), re.M):
            fail(f"{p.stem}.mmd: not a Mermaid flowchart")

    renderer = load("render_diagrams", ROOT / "scripts/render-diagrams.py")
    auto = 0
    for mmd in mmds:
        if mmd.read_text(encoding="utf-8").startswith(renderer.MARK):
            auto += 1
            if renderer.render(mmd) != mmd.with_suffix(".svg").read_text(encoding="utf-8"):
                fail(f"{mmd.stem}.svg is stale: run scripts/render-diagrams.py")
    matrix = load("render_matrix", ROOT / "scripts/render-matrix.py")
    records = json.loads((ROOT / "registry/repositories.json").read_text(encoding="utf-8"))
    if matrix.svg(records) != (ROOT / "docs/diagrams/capability-matrix.svg").read_text(encoding="utf-8"):
        fail("capability-matrix.svg is stale: run scripts/render-matrix.py")

    for doc, names in EMBEDS.items():
        text = (ROOT / doc).read_text(encoding="utf-8")
        for n in names:
            if f"docs/diagrams/{n}.svg" not in text:
                fail(f"{doc} does not embed {n}.svg")
            if f"docs/diagrams/{n}.mmd" not in text:
                fail(f"{doc} does not link the editable source {n}.mmd")

    index = (ROOT / "WORKFLOWS.md").read_text(encoding="utf-8")
    for w in WORKFLOWS:
        p = ROOT / f"docs/workflows/{w}.md"
        if not p.is_file():
            fail(f"missing workflow {w}")
        if f"docs/workflows/{w}.md" not in index:
            fail(f"workflow {w} is not listed in WORKFLOWS.md")
        text = p.read_text(encoding="utf-8")
        if not re.search(r"!\[[^\]]+\]\(\.\./diagrams/[\w-]+\.svg\)", text) or "[Editable diagram]" not in text:
            fail(f"workflow {w} needs an embedded diagram and an editable source link")
        if "QUALITY_GATES.md" not in text:
            fail(f"workflow {w} does not reference the quality gates")
    extra = sorted(p.stem for p in (ROOT / "docs/workflows").glob("*.md") if p.stem not in WORKFLOWS)
    listed = re.findall(r"^(\d+)\. \[[^\]]+\]\(docs/workflows/([\w-]+)\.md\)", index, re.M)
    if sorted(slug for _, slug in listed) != sorted(WORKFLOWS) or [int(n) for n, _ in listed] != NUMBERED:
        fail(f"WORKFLOWS.md must list every workflow once, numbered in order; expected {NUMBERED}")
    for n, slug in listed:
        if not (ROOT / f"docs/workflows/{slug}.md").read_text(encoding="utf-8").startswith(f"# Workflow {n}: "):
            fail(f"workflow {slug}: heading must start with '# Workflow {n}: ', as in WORKFLOWS.md")
    if extra:
        fail(f"unlisted workflow files: {extra}")

    evidence = 0
    for f in sorted(ROOT.glob("fixtures/*/out/*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        if "pass" in data:
            evidence += 1
            if data["pass"] is not True:
                fail(f"recorded fixture evidence {f.relative_to(ROOT)} shows a failed check")
    if evidence < 10:
        fail(f"expected passing evidence from every fixture, found {evidence} files")
    for fx in ("game-dev", "expressive-motion", "character-studio", "runtime-door", "miniature-world", "world-tools"):
        if not (ROOT / f"fixtures/{fx}/out/result.json").is_file():
            fail(f"fixtures/{fx} has no recorded result")
    kit_tools = sorted(p.parent for p in ROOT.glob("kit/*/README.md") if p.parent.name != "skills")
    for tool in kit_tools:
        res = tool / "out" / "result.json"
        if not res.is_file():
            fail(f"kit/{tool.name} has no recorded test result")
        if json.loads(res.read_text(encoding="utf-8")).get("pass") is not True:
            fail(f"kit/{tool.name}'s recorded test result is not a pass")
        if not any((tool / n).is_file() for n in ("test.py", "test.mjs")):
            fail(f"kit/{tool.name} has no test")

    scanned = 0
    for p in files:
        if p.suffix.lower() not in TEXT:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        scanned += 1
        for pat in SECRETS:
            if re.search(pat, text):
                fail(f"possible secret in {p.relative_to(ROOT)} (pattern {pat})")
        if p.name != "validate-documentation.py":
            for pat in PRIVATE:
                if re.search(pat, text):
                    fail(f"private machine path in {p.relative_to(ROOT)} (pattern {pat})")

    for p in files:  # pictures, meshes and films can carry a path in their metadata; a .blend hides it behind compression
        if p.suffix.lower() in TEXT or "__pycache__" in p.parts or "augur" in p.parts:
            continue
        if p.suffix.lower().startswith(".blend"):
            fail(f"{p.relative_to(ROOT)}: do not keep .blend files, they record the user's folders")
        if PRIVATE_BYTES.search(p.read_bytes()):
            fail(f"private machine path inside {p.relative_to(ROOT)}")

    print(f"Validated {len(REQUIRED)} required files, {links} local links in {len(md)} Markdown files, "
          f"{len(svgs)} diagrams ({auto} rendered from source plus the generated matrix), {len(WORKFLOWS)} workflows, {evidence} passing fixture records, {len(kit_tools)} passing kit tools, "
          f"and scanned {scanned} text files for secrets and private paths")


if __name__ == "__main__":
    main()

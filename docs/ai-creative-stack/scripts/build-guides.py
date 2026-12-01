#!/usr/bin/env python3
"""Generate one guide per registry entry in docs/repositories/ and the REPOSITORIES.md index.

The registry is the single source of truth. Edit registry/repositories.json, then run:
(The opt-in software-analysis module has its own registry, registry/optional/software-analysis.json. Its guides go to
docs/optional/software-analysis/repositories/ with their own index, so they never appear in the core index or tool selection.)

  python scripts/build-guides.py          # write guides and index
  python scripts/build-guides.py --check  # exit 1 if any generated file is out of date
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = {
    "A": "Creative direction and design intelligence",
    "B": "Design and prototyping",
    "C": "Frontend components and creative coding",
    "D": "Illustration and animation",
    "E": "Core 3D authoring and rendering",
    "F": "Video composition and post-production",
    "G": "AI-assisted 3D asset production",
    "H": "Supplementary research candidates",
    "I": "Motion films, explainers and engines",
    "J": "Game development",
    "K": "Expressive motion",
    "L": "Visual direction and spatial production",
    "M": "Optional software analysis (opt-in)",
    "N": "Character performance and filmmaking",
    "O": "Blender technical artistry",
    "P": "Code-driven cinema",
    "Q": "Illustration, paper and delivery",
    "R": "World building and environments",
}
SOURCE = {"A": "Source A", "B": "Source B", "A+B": "Sources A and B", "C": "Source C (3D)", "D": "Source D (cinema)", "E": "Source E (games)",
          "F": "Source F (expressive motion)", "G": "Source G (visual and spatial production)",
          "H": "Source H (verifiable Blender engineering)", "I": "Source I (optional software analysis, opt-in)",
           "J": "Source J (filmmaking, V8)", "K": "Source K (Blender technical artistry, V9)", "L": "Source L (code-driven cinema, V10)",
           "M": "Source M (character studio, V10)", "N": "Source N (draw to post, V13)", "O": "Source O (interactive learning article, V14)",
           "P": "Source P (Unreal runtime article, V15)", "Q": "Source Q (world building, V16)",
           "R": "Source R (directing article, V16.1)",
           "S": "Source S (added directly)",
          "supplementary": "Supplementary"}
OPTIONAL = ROOT / "registry/optional/software-analysis.json"
OPTIONAL_DOCS = ROOT / "docs/optional/software-analysis"


def link(i):
    return f"[{i}]({i}.md)"


def relation(e):
    consider = ", ".join(link(x) for x in e["overlapping_tools"]) or "the existing project toolchain"
    comp = ", ".join(link(x) for x in e["complementary_tools"])
    return f"{e['conflicts'][0]} Consider {consider}." + (f" Complementary tools include {comp}." if comp else "")


def short(sha):
    return sha[:12] if sha else "unknown"


def fmt(v, empty="Not documented"):
    if v is None or v == "" or v == []:
        return empty
    if isinstance(v, list):
        return ", ".join(v)
    return str(v)


def guide(e):
    m = e["maintenance"]
    base = e["verified_url"].split("/tree/")[0]
    also = [SOURCE[s] for s in e.get("source_associations", []) if s != e["source_group"] and not (e["source_group"] == "A+B" and s in ("A", "B"))]
    lines = [f"# {e['name']}", "", e["intended_use"], "",
             f"> #{e['num']:02d} · {CATEGORIES[e['category']]} · {SOURCE[e['source_group']]}" + (f", also listed in {', '.join(also)}" if also else "")
             + f" · smoke test: **{e['smoke_test']['status']}**", "",
             "## Evidence and maintenance", ""]
    gated = not e["inspected_commit"]
    lines += [f"- [Canonical reference]({e['verified_url']})" + (" (access is gated; the repository itself was not read)" if gated else "")]
    if e["original_url"].rstrip("/").lower() != e["verified_url"].rstrip("/").lower():
        lines += [f"- Original reference: {e['original_url']} (status: {e['verification_status']}; see security notes for the evidence)"]
    if gated:
        lines += [f"- Status {e['verification_status']} on {e['verification_date']}: no commit could be pinned. Facts below come from the official pages listed here.", f"- Attribution: {e['attribution_status']}", ""]
    else:
        lines += [f"- Verified {e['verification_date']} against default branch `{m['default_branch']}` at [`{short(e['inspected_commit'])}`]({base}/commit/{e['inspected_commit']}).",
                  f"- GitHub reports archive state **{str(m['archived']).lower()}** and a repository push at `{m['last_repository_push']}`. Push activity is a maintenance signal, not a quality rating.",
                  f"- Attribution: {e['attribution_status']}", ""]
    # Label each source by its last path segment, or its host for a bare site URL ending in "/".
    lines += [f"- [{s.rstrip('/').rsplit('/', 1)[-1]}]({s})" for s in e["documentation_sources"]] + [""]

    h = e["hardware"] or {}
    lines += ["## Runtime, hardware and setup", "",
              f"- **Type** {e['tool_type']}." + (f" Primary language {e['language']}." if e.get("language") else ""),
              f"- **Platforms** {fmt(e['supported_platforms'], 'Unverified')}.",
              f"- **Runtime** {e['runtime_requirements']}",
              f"- **Execution** {e['execution']}.",
              f"- **Agent paths** {fmt(e['supported_agents'])}. Client claims describe documentation and remain untested here unless the smoke test says otherwise.",
              f"- **Configuration** {e['configuration']}",
              f"- **Credentials and services** {e['credentials_required']}", ""]
    if e["model"] or (h.get("gpu") not in (None, "not applicable", "none")):
        lines += ["| Hardware | Documented value |", "| --- | --- |",
                  f"| GPU | {fmt(h.get('gpu'), 'Unverified')} |",
                  f"| Minimum VRAM | {fmt(h.get('min_vram_gb'), 'Not documented')}{' GB' if isinstance(h.get('min_vram_gb'), (int, float)) else ''} |",
                  f"| Recommended VRAM | {fmt(h.get('recommended_vram_gb'), 'Not documented')}{' GB' if isinstance(h.get('recommended_vram_gb'), (int, float)) else ''} |",
                  f"| System RAM | {fmt(h.get('system_ram_gb'), 'Not documented')}{' GB' if isinstance(h.get('system_ram_gb'), (int, float)) else ''} |",
                  f"| Storage | {fmt(h.get('storage'))} |",
                  f"| CPU fallback | {fmt(h.get('cpu_fallback'))} |",
                  f"| Training versus inference | {fmt(h.get('training_vs_inference'))} |"]
        if e["model"]:
            mo = e["model"]
            lines += [f"| Weights | {fmt(mo.get('weights_source'))} ({fmt(mo.get('access'), 'access unknown')}) |",
                      f"| Weights size | {fmt(mo.get('weights_size'))} |"]
        if h.get("notes"):
            lines += [f"| Notes | {h['notes']} |"]
        lines += [""]
    if e["installation"]:
        lines += ["Review the source and pin the version before running the upstream-documented command. It was read in the pinned documentation; execution is recorded only under Smoke test.", "",
                  "```sh", e["installation"].strip(), "```", ""]
    else:
        lines += ["No install command is documented upstream. Follow the pinned documentation.", ""]

    lines += ["## Contracts and selection", "", "| Boundary | Contract |", "| --- | --- |",
              f"| Input | {fmt(e['inputs'])} |", f"| Output | {fmt(e['outputs'])} |",
              f"| Primary | {fmt(e['primary_capabilities'])} |", f"| Supporting | {fmt(e['secondary_capabilities'], '—')} |", "",
              relation(e), ""]
    if e.get("integration_notes"):
        lines += [e["integration_notes"], ""]
    for c in e["conflicts"][1:]:
        lines += [f"- {c}"]
    if len(e["conflicts"]) > 1:
        lines += [""]

    lines += ["## Craft notes", ""] + [f"- {n}" for n in e["craft_notes"]] + [""]
    ex = e["examples"] or {}
    lines += ["## Examples", "",
              f"1. **Independent** {ex.get('independent') or 'Not recorded.'}",
              f"2. **Combined** {ex.get('combined') or 'Not recorded.'}", "",
              "For both, save the inputs and output evidence with the selected version. Use a small authorized fixture first and review the actual render or inspection result before expanding scope.", ""]
    st = e["smoke_test"]
    lines += ["## Smoke test", "", f"**{st['status']}**." + (f" {st['evidence']}" if st.get("evidence") else " No run is recorded."), ""]

    lines += ["## Security, privacy and licensing", ""] + [f"- {s}" for s in e["security_notes"]] + [f"- {p}" for p in e["privacy_notes"]] + [""]
    lines += [f"**Software license** {e['license']}."]
    if e.get("model_license"):
        lines += ["", f"**Model license** {e['model_license']}."]
    lines += ["", f"**Commercial use** {e['commercial_use_notes']}", ""]
    if e.get("evidence"):
        lines += ["## Evidence quotes", "", "| Field | Upstream wording and file |", "| --- | --- |"]
        lines += [f"| {k} | {str(v).replace('|', '/')} |" for k, v in e["evidence"].items()] + [""]
    return "\n".join(lines)


def index(records):
    lines = ["# Repository index", "",
             "One guide per reference, generated from [the registry](registry/repositories.json) by `scripts/build-guides.py`. "
             "Each guide carries pinned evidence, hardware, licenses, craft notes and a smoke-test status. "
             "The [taxonomy](TAXONOMY.md) sorts the same references by how they behave in a workflow, and [SOURCES.md](SOURCES.md) records where each came from.", ""]
    for k, title in CATEGORIES.items():
        group = [e for e in records if e["category"] == k]
        if not group:  # category M lives in the optional module's own index
            continue
        lines += [f"## {k}. {title}", "", "| # | Reference | Type | Primary | License | Source | Smoke test |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for e in group:
            lic = e["license"] if len(e["license"]) < 48 else e["license"][:45] + "…"
            lines += [f"| {e['num']:02d} | [{e['name']}](docs/repositories/{e['id']}.md) | {e['tool_type']} | {', '.join(e['primary_capabilities'])} | {lic} | {SOURCE[e['source_group']]} | {e['smoke_test']['status']} |"]
        lines += [""]
    return "\n".join(lines)


def optional_index(records):
    lines = ["# Optional module: repository index", "",
             "Opt-in only. These references are for an explicitly authorized, scoped software-analysis task on software you own or are licensed to analyze; "
             "read [the module guide](README.md) first. They are kept out of the core [repository index](../../../REPOSITORIES.md) and "
             "[tool selection](../../../TOOL_SELECTION.md). Generated from [the optional registry](../../../registry/optional/software-analysis.json) by "
             "`scripts/build-guides.py`. None was installed or run.", "",
             "| # | Reference | Type | Primary | License | Smoke test |", "| --- | --- | --- | --- | --- | --- |"]
    for e in records:
        lic = e["license"] if len(e["license"]) < 48 else e["license"][:45] + "…"
        lines += [f"| {e['num']:02d} | [{e['name']}](repositories/{e['id']}.md) | {e['tool_type']} | {', '.join(e['primary_capabilities'])} | {lic} | {e['smoke_test']['status']} |"]
    return "\n".join(lines + [""])


def main():
    check = "--check" in sys.argv
    records = json.loads((ROOT / "registry/repositories.json").read_text(encoding="utf-8"))
    targets = {ROOT / f"docs/repositories/{e['id']}.md": guide(e) for e in records}
    targets[ROOT / "REPOSITORIES.md"] = index(records)
    for name, keep in (("repositories", lambda e: True), ("core-repositories", lambda e: e["source_group"] != "supplementary"),
                       ("supplementary-repositories", lambda e: e["source_group"] == "supplementary")):
        targets[ROOT / f"registry/{name}.txt"] = "".join(e["original_url"] + "\n" for e in records if keep(e))
    if OPTIONAL.exists():
        optional = json.loads(OPTIONAL.read_text(encoding="utf-8"))
        targets.update({OPTIONAL_DOCS / f"repositories/{e['id']}.md": guide(e) for e in optional})
        targets[OPTIONAL_DOCS / "REPOSITORIES.md"] = optional_index(optional)
        targets[ROOT / "registry/optional/software-analysis.txt"] = "".join(e["original_url"] + "\n" for e in optional)
    stale = []
    for path, text in targets.items():
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    if check and stale:
        print("Out of date: " + ", ".join(stale) + ". Run python scripts/build-guides.py", file=sys.stderr)
        return 1
    if not check:
        print(f"wrote {len(targets)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())

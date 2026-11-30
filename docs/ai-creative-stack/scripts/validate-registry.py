#!/usr/bin/env python3
"""Validate the registry against its schema, its source counts, its URL lists and the generated guides.

  python scripts/validate-registry.py

Uses the jsonschema package when it is installed; otherwise runs the structural checks below,
which cover the same required fields. Documentation, links, diagrams and secrets are checked by
scripts/validate-documentation.py.
"""
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"total": 148, "post_associated": 136, "article_derived": 2, "direct": 1, "supplementary": 9, "A_only": 10, "B_only": 10, "A+B": 5, "C": 7, "D": 9, "E": 16, "F": 6,
            "G": 7, "H": 1, "J": 12, "K": 13, "L": 8, "M": 10, "N": 7, "P": 2, "Q": 15}
# The manual's stable numbers: 132 to 149 belong to the opt-in module, in both editions; 150 to 165 are shared.
NUMBERS = list(range(1, 132)) + list(range(150, 166)) + [901]  # 901 onwards: added directly, outside the manual
OPTIONAL_NUMBERS = list(range(132, 150))
# Source G (V11) lists 17 references: six new, Anatomy promoted from the supplementary list, and these ten existing ones.
G_REPEATS = sorted(["rough-js", "lemo-opuscar", "impeccable", "hallmark", "comfyui", "blender-mcp", "three-js", "video-use", "hyperframes", "remotion"])
# Source H (V12, the recovered @0xCodio article) adds trimesh and names these.
H_REPEATS = sorted(["blender-mcp", "trellis-2", "blender"])
J_REPEATS = sorted(["unirig", "blender-mcp", "real-esrgan"])
L_REPEATS = []  # eight listed: seven new, Video Shotcraft promoted from the supplementary list
M_REPEATS = sorted(["blender-mcp", "blender", "godot", "three-js"])
N_REPEATS = sorted(["real-esrgan", "hallmark", "open-design", "comfyui", "three-js", "blender-mcp", "hyperframes", "remotion"])
O_REPEATS = ["anatomy"]  # the V14 article adds no reference
Q_REPEATS = ["blockbench"]  # 16 listed: 14 new, TRELLIS.2 promoted from the supplementary list
R_REPEATS = sorted(["excalidraw", "tldraw", "penpot", "remotion", "remotion-skills", "hyperframes", "blender-skills"])  # the directing article adds no reference


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAIL {message}")


def github(value):
    u = urlsplit(value)
    return u.scheme == "https" and u.netloc == "github.com"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    records = json.loads((ROOT / "registry/repositories.json").read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "registry/schema.json").read_text(encoding="utf-8"))
    required = schema["items"]["required"]

    try:
        import jsonschema
        errors = list(jsonschema.Draft202012Validator(schema).iter_errors(records))
        require(not errors, "schema: " + "; ".join(f"{list(e.path)[:3]} {e.message[:120]}" for e in errors[:5]))
        mode = "jsonschema"
    except ImportError:
        mode = "built-in"

    ids = [r["id"] for r in records]
    require(len(ids) == len(set(ids)), "duplicate ids")
    idset = set(ids)
    for key in ("original_url", "verified_url"):
        urls = [r[key].rstrip("/").lower() for r in records]
        require(len(urls) == len(set(urls)), f"duplicate {key}")

    for r in records:
        slug = r["id"]
        require(list(r) == required, f"{slug}: fields differ from schema order")
        require(re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug), f"{slug}: invalid id")
        require(github(r["original_url"]) and github(r["verified_url"]), f"{slug}: non-GitHub URL")
        date.fromisoformat(r["verification_date"])
        if r["verification_status"] in ("verified", "redirected"):
            sha = r["inspected_commit"] or ""
            require(re.fullmatch(r"[a-f0-9]{40}", sha), f"{slug}: invalid SHA")
            pinned = [s for s in r["documentation_sources"] if github(s)]
            # Every GitHub source is pinned to the inspected commit, except a source read at a named release tag (e.g. 4.4-stable).
            tagged = re.compile(r"/(?:blob|tree)/v?\d+(?:\.\d+)+(?:-[a-z]+)?/")
            require(pinned and all(sha in s or tagged.search(s) for s in pinned) and any(sha in s for s in pinned),
                    f"{slug}: GitHub evidence not pinned to the inspected commit or a release tag")
        if r["verification_status"] == "redirected":
            require(any("404" in s or "renamed" in s or "canonical" in s for s in r["security_notes"]), f"{slug}: redirect without recorded evidence")
        for key in ("complementary_tools", "overlapping_tools"):
            require(set(r[key]) <= idset - {slug}, f"{slug}: unknown {key}")
        require(not set(r["complementary_tools"]) & set(r["overlapping_tools"]), f"{slug}: tool both complementary and overlapping")
        require(r["conflicts"] and r["conflicts"][0].startswith("Skip "), f"{slug}: first conflict must start with 'Skip '")
        require(len(r["craft_notes"]) >= 2, f"{slug}: needs at least two craft notes")
        if r["model"]:
            require(r["model_license"] or r["model"].get("weights_license"), f"{slug}: model without a model licence statement")
        if r["smoke_test"]["status"] == "passed":
            require(r["smoke_test"]["evidence"], f"{slug}: passed smoke test without evidence")

    by = {r["id"]: r for r in records}
    for r in records:
        for x in r["complementary_tools"]:
            require(r["id"] in by[x]["complementary_tools"], f"{r['id']} -> {x}: complementary link not mirrored")
        for x in r["overlapping_tools"]:
            require(r["id"] in by[x]["overlapping_tools"], f"{r['id']} -> {x}: overlap link not mirrored")

    groups = [r["source_group"] for r in records]
    counts = {"total": len(records), "post_associated": sum(g not in ("supplementary", "P", "S") for g in groups), "article_derived": groups.count("P"), "direct": groups.count("S"),
              "supplementary": groups.count("supplementary"), "A_only": groups.count("A"), "B_only": groups.count("B"), "A+B": groups.count("A+B")}
    counts |= {g: groups.count(g) for g in "CDEFGHJKLMNPQ"}
    require(counts == EXPECTED, f"source counts {counts} differ from {EXPECTED}")
    nums = sorted(r["num"] for r in records)
    require(nums == NUMBERS, "numeric IDs must be 1 to 131, 150 to 165 and 901, once each")
    require([r["num"] for r in records] == nums, "records must be in numeric order")
    for r in records:
        first = {"A+B": ["A", "B"]}.get(r["source_group"], [r["source_group"]])
        require(all(g in r["source_associations"] for g in first), f"{r['id']}: source_associations must include its source group")
    repeats = sorted(r["id"] for r in records if "F" in r["source_associations"] and r["source_group"] != "F")
    require(len(repeats) == 6, f"source F repeats six existing references, found {repeats}")
    for g, want in (("G", G_REPEATS), ("H", H_REPEATS), ("J", J_REPEATS), ("K", []), ("L", L_REPEATS), ("M", M_REPEATS), ("N", N_REPEATS), ("O", O_REPEATS), ("P", []), ("Q", Q_REPEATS), ("R", R_REPEATS)):
        found = sorted(r["id"] for r in records if g in r["source_associations"] and r["source_group"] != g)
        require(found == want, f"source {g} repeats {want}, found {found}")
    migration = json.loads((ROOT / "registry/id-migration.json").read_text(encoding="utf-8"))
    by_num = {r["num"]: r["id"] for r in records}
    for m in migration["core"]:
        require(by_num.get(m["num"]) == m["id"], f"id-migration: {m} does not match the registry")
    require(counts["A_only"] + counts["A+B"] == 15 and counts["B_only"] + counts["A+B"] == 15, "sources A and B must each hold 15")

    lists = {
        "registry/repositories.txt": [r["original_url"] for r in records],
        "registry/core-repositories.txt": [r["original_url"] for r in records if r["source_group"] != "supplementary"],
        "registry/supplementary-repositories.txt": [r["original_url"] for r in records if r["source_group"] == "supplementary"],
    }
    for path, expected in lists.items():
        require((ROOT / path).read_text(encoding="utf-8").splitlines() == expected, f"{path} differs from the registry")

    compat = json.loads((ROOT / "registry/compatibility.json").read_text(encoding="utf-8"))
    kinds = set(compat["classifications"])
    for pair in compat["pairs"]:
        require(set(pair["tools"]) <= idset | set(compat.get("non_registry_tools", [])), f"compatibility: unknown tool in {pair['tools']}")
        require(pair["classification"] in kinds, f"compatibility: unknown classification {pair['classification']}")
        require(pair.get("evidence"), f"compatibility: {pair['tools']} has no evidence status")

    builder = load_module("build_guides", ROOT / "scripts/build-guides.py")
    for r in records:
        guide = ROOT / f"docs/repositories/{r['id']}.md"
        require(guide.is_file(), f"{r['id']}: missing guide")
        require(guide.read_text(encoding="utf-8") == builder.guide(r), f"{r['id']}: guide is stale, run scripts/build-guides.py")
    require((ROOT / "REPOSITORIES.md").read_text(encoding="utf-8") == builder.index(records), "REPOSITORIES.md is stale")
    require(sorted(p.stem for p in (ROOT / "docs/repositories").glob("*.md")) == sorted(ids), "guides without registry entries")

    has_optional = (ROOT / "registry/optional/software-analysis.json").is_file()
    optional_note = validate_optional(records, schema, builder, mode) if has_optional else "Standard edition: no optional module"

    smoke = {}
    for r in records:
        smoke[r["smoke_test"]["status"]] = smoke.get(r["smoke_test"]["status"], 0) + 1
    print(f"Validated {len(records)} records ({mode} schema check): {counts['post_associated']} post-associated "
          f"(A {counts['A_only']}, B {counts['B_only']}, shared {counts['A+B']}, C {counts['C']}, D {counts['D']}, E {counts['E']}, F {counts['F']}, G {counts['G']}, H {counts['H']}, J {counts['J']}, K {counts['K']}, L {counts['L']}, M {counts['M']}, N {counts['N']}, Q {counts['Q']}), "
          f"{counts['article_derived']} article-derived (P), {counts['direct']} added directly (S) and {counts['supplementary']} supplementary; "
          f"{sum(r['verification_status'] == 'verified' for r in records)} verified, {sum(r['verification_status'] == 'redirected' for r in records)} redirected, {sum(r['verification_status'] == 'unavailable' for r in records)} gated; "
          f"smoke tests {smoke}; {len(compat['pairs'])} compatibility pairs; guides and index current; {optional_note}")


OPTIONAL_COUNT = 18  # source I, the V12+ opt-in software-analysis module


def validate_optional(core, schema, builder, mode):
    """The opt-in module: same record contract, its own file, ids and numbers after the core, never linked from the core."""
    path = ROOT / "registry/optional/software-analysis.json"
    require(path.is_file(), "registry/optional/software-analysis.json is missing")
    records = json.loads(path.read_text(encoding="utf-8"))
    required = schema["items"]["required"]
    if mode == "jsonschema":
        import jsonschema
        errors = list(jsonschema.Draft202012Validator(schema).iter_errors(records))
        require(not errors, "optional schema: " + "; ".join(f"{list(e.path)[:3]} {e.message[:120]}" for e in errors[:5]))
    require(len(records) == OPTIONAL_COUNT, f"optional module holds {len(records)} records, expected {OPTIONAL_COUNT}")
    core_ids = {r["id"] for r in core}
    ids = [r["id"] for r in records]
    idset = set(ids)
    require(len(ids) == len(idset), "optional: duplicate ids")
    require(not idset & core_ids, f"optional ids clash with core ids: {sorted(idset & core_ids)}")
    core_urls = {r[k].rstrip("/").lower() for r in core for k in ("original_url", "verified_url")}
    for r in records:
        slug = r["id"]
        require(list(r) == required, f"optional {slug}: fields differ from schema order")
        require(r["category"] == "M" and r["source_group"] == "I" and r["source_associations"] == ["I"], f"optional {slug}: must be category M, source I only")
        require(github(r["original_url"]) and github(r["verified_url"]), f"optional {slug}: non-GitHub URL")
        require(r["original_url"].rstrip("/").lower() not in core_urls, f"optional {slug}: URL already in the core registry")
        require("authoriz" in r["intended_use"].lower(), f"optional {slug}: intended_use must state the authorization boundary")
        date.fromisoformat(r["verification_date"])
        if r["verification_status"] in ("verified", "redirected"):
            sha = r["inspected_commit"] or ""
            require(re.fullmatch(r"[a-f0-9]{40}", sha), f"optional {slug}: invalid SHA")
            pinned = [s for s in r["documentation_sources"] if github(s)]
            require(pinned and all(sha in s for s in pinned), f"optional {slug}: GitHub evidence not pinned to the inspected commit")
        for key in ("complementary_tools", "overlapping_tools"):
            require(set(r[key]) <= idset - {slug}, f"optional {slug}: {key} may only name other optional entries")
        require(not set(r["complementary_tools"]) & set(r["overlapping_tools"]), f"optional {slug}: tool both complementary and overlapping")
        require(r["conflicts"] and r["conflicts"][0].startswith("Skip "), f"optional {slug}: first conflict must start with 'Skip '")
        require(len(r["craft_notes"]) >= 2, f"optional {slug}: needs at least two craft notes")
        if r["smoke_test"]["status"] == "passed":
            require(r["smoke_test"]["evidence"], f"optional {slug}: passed smoke test without evidence")
    by = {r["id"]: r for r in records}
    for r in records:
        for x in r["complementary_tools"]:
            require(r["id"] in by[x]["complementary_tools"], f"optional {r['id']} -> {x}: complementary link not mirrored")
        for x in r["overlapping_tools"]:
            require(r["id"] in by[x]["overlapping_tools"], f"optional {r['id']} -> {x}: overlap link not mirrored")
    require(sorted(r["num"] for r in records) == OPTIONAL_NUMBERS, "optional numbers must be 132 to 149")
    for r in core:
        require(not (set(r["complementary_tools"]) | set(r["overlapping_tools"])) & idset, f"core {r['id']} links to an optional entry")
    require((ROOT / "registry/optional/software-analysis.txt").read_text(encoding="utf-8").splitlines() == [r["original_url"] for r in records],
            "registry/optional/software-analysis.txt differs from the optional registry")
    docs = ROOT / "docs/optional/software-analysis"
    for r in records:
        g = docs / f"repositories/{r['id']}.md"
        require(g.is_file() and g.read_text(encoding="utf-8") == builder.guide(r), f"optional {r['id']}: guide missing or stale, run scripts/build-guides.py")
    require(sorted(p.stem for p in (docs / "repositories").glob("*.md")) == sorted(ids), "optional guides without registry entries")
    require((docs / "REPOSITORIES.md").read_text(encoding="utf-8") == builder.optional_index(records), "optional REPOSITORIES.md is stale")
    return f"optional module: {len(records)} source I records (opt-in, #132-149), guides current"


if __name__ == "__main__":
    main()

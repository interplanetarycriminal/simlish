"""The part of JSON Schema 2020-12 that world-manifest.schema.json uses, so validation needs no package.

An unsupported keyword raises instead of passing silently.
"""
import math
import re

KNOWN = {"$schema", "$id", "$defs", "$ref", "title", "description", "type", "const", "enum", "required", "properties", "additionalProperties",
         "items", "minItems", "maxItems", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "minLength", "pattern", "oneOf", "if", "then"}


def _type(v, t):
    if t == "null":
        return v is None
    if t == "boolean":
        return isinstance(v, bool)
    if t == "integer":
        return (isinstance(v, int) or isinstance(v, float) and v.is_integer()) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    return isinstance(v, {"string": str, "array": list, "object": dict}[t])


def errors(v, s, root=None, path="$"):
    """List of (path, message)."""
    root = root if root is not None else s
    bad = set(s) - KNOWN
    if bad:
        raise ValueError(f"unsupported schema keywords {sorted(bad)} at {path}")
    out = []
    if "$ref" in s:
        node = root
        for part in s["$ref"].lstrip("#/").split("/"):
            node = node[part]
        out += errors(v, node, root, path)
    if "type" in s:
        ts = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(_type(v, t) for t in ts):
            return out + [(path, f"must be {' or '.join(ts)}, got {type(v).__name__} {str(v)[:40]}")]
    if "const" in s and not (v == s["const"] and type(v) is type(s["const"])):
        out.append((path, f"must be {s['const']!r}, got {str(v)[:60]!r}"))
    if "enum" in s and v not in s["enum"]:
        out.append((path, f"must be one of {s['enum']}, got {str(v)[:60]!r}"))
    if isinstance(v, dict):
        out += [(path, f"missing {k!r}") for k in s.get("required", []) if k not in v]
        props, extra = s.get("properties", {}), s.get("additionalProperties", True)
        for k, x in v.items():
            if k in props:
                out += errors(x, props[k], root, f"{path}.{k}")
            elif extra is False:
                out.append((path, f"unknown key {k!r}"))
            elif isinstance(extra, dict):
                out += errors(x, extra, root, f"{path}.{k}")
    if isinstance(v, list):
        if len(v) < s.get("minItems", 0):
            out.append((path, f"needs at least {s['minItems']} items, has {len(v)}"))
        if len(v) > s.get("maxItems", math.inf):
            out.append((path, f"takes at most {s['maxItems']} items, has {len(v)}"))
        if "items" in s:
            for i, x in enumerate(v):
                out += errors(x, s["items"], root, f"{path}[{i}]")
    if isinstance(v, str):
        if len(v) < s.get("minLength", 0):
            out.append((path, "must not be empty"))
        if "pattern" in s and not re.search(s["pattern"], v):
            out.append((path, f"{v[:60]!r} does not match {s['pattern']}"))
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        for k, ok, word in (("minimum", lambda a, b: a >= b, "at least"), ("maximum", lambda a, b: a <= b, "at most"),
                            ("exclusiveMinimum", lambda a, b: a > b, "more than"), ("exclusiveMaximum", lambda a, b: a < b, "less than")):
            if k in s and not ok(v, s[k]):
                out.append((path, f"must be {word} {s[k]}, got {v}"))
    if "oneOf" in s:
        res = [errors(v, q, root, path) for q in s["oneOf"]]
        n = sum(not r for r in res)
        if n != 1:
            # report the branch that got furthest: one whose errors lie deeper than this value itself
            best = min(res, key=lambda r: (any(p == path and m.startswith("must be ") for p, m in r), len(r))) if n == 0 else []
            out += best if n == 0 and not any(p == path for p, _ in best) else [(path, f"must match exactly one of {len(res)} forms, matches {n}" + (f" ({'; '.join(m for _, m in best[:2])})" if best else ""))]
    if "if" in s and not errors(v, s["if"], root, path):
        out += errors(v, s.get("then", {}), root, path)
    return out

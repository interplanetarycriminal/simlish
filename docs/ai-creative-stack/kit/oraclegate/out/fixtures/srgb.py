import json, sys
def to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
d = json.load(sys.stdin)
rgb = d.get("rgb") if isinstance(d, dict) else None
if (not isinstance(rgb, list) or len(rgb) != 3
        or not all(isinstance(c, (int, float)) and not isinstance(c, bool) and 0 <= c <= 1 for c in rgb)):
    print(json.dumps({"error": "rgb must be three numbers in [0, 1]"}))
else:
    print(json.dumps([to_linear(c) for c in rgb]))

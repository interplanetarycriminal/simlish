import json, sys
from math import gcd
try:
    d = json.load(sys.stdin)
    num, den = int(d["frame"]) * int(d["fps_den"]), int(d["fps_num"])
    if den == 0:
        raise ValueError("division by zero")
    if den < 0:
        num, den = -num, -den
    g = gcd(num, den) or 1
    print(json.dumps([num // g, den // g]))
except (ValueError, KeyError) as e:
    print(json.dumps({"error": str(e)}))
    sys.exit(1)

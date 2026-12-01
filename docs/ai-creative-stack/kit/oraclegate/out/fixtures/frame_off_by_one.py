import json, sys
from math import gcd
def timestamp(frame, fps_num, fps_den):
    if any(type(v) is not int for v in (frame, fps_num, fps_den)):
        raise ValueError("integer inputs required")
    if frame < 0 or fps_num <= 0 or fps_den <= 0:
        raise ValueError("invalid frame or rate")
    num, den = max(frame - 1, 0) * fps_den, fps_num
    g = gcd(num, den)
    return [num // g, den // g]
try:
    d = json.load(sys.stdin)
    print(json.dumps(timestamp(d["frame"], d["fps_num"], d["fps_den"])))
except (ValueError, KeyError) as e:
    print(json.dumps({"error": str(e)}))

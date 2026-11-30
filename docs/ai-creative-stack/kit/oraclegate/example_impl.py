#!/usr/bin/env python3
"""Example implementation for oraclegate: frame timing as an exact reduced fraction.

Reads one JSON object {"frame", "fps_num", "fps_den"} on stdin and prints [num, den] seconds.
Rejects bad input by printing {"error": ...} and exiting 1.
"""
import json
import sys
from math import gcd


def timestamp(frame, fps_num, fps_den=1):
    for name, value in (("frame", frame), ("fps_num", fps_num), ("fps_den", fps_den)):
        if type(value) is not int:
            raise ValueError(f"{name} must be an integer")
    if frame < 0:
        raise ValueError("frame must be non-negative")
    if fps_num <= 0 or fps_den <= 0:
        raise ValueError("fps_num and fps_den must be positive")
    num, den = frame * fps_den, fps_num
    g = gcd(num, den)
    return [num // g, den // g]


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("input must be an object")
        unknown = set(data) - {"frame", "fps_num", "fps_den"}
        if unknown:
            raise ValueError(f"unknown fields: {sorted(unknown)}")
        print(json.dumps(timestamp(data["frame"], data["fps_num"], data.get("fps_den", 1))))
        return 0
    except (ValueError, KeyError) as e:
        print(json.dumps({"error": str(e)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())

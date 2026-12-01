"""Reading the film itself: probe, full decode, MP4 boxes, audio samples. Nothing here trusts a reported number."""
import hashlib
import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np


class BadFilm(Exception):
    pass


def run(args, check=True, **kw):
    if args[0] == "ffmpeg":
        args = ["ffmpeg", "-nostdin", *args[1:]]
    try:
        r = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL, timeout=900, **kw)
    except subprocess.TimeoutExpired:
        raise BadFilm(f"{args[0]} did not finish") from None
    if check and r.returncode != 0:
        raise BadFilm(f"{args[0]} failed: {r.stderr.decode(errors='replace')[-300:]}")
    return r


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tool_versions():
    v = run(["ffmpeg", "-version"]).stdout.decode(errors="replace").splitlines()[0]
    m = re.match(r"ffmpeg version (\S+)", v)
    return {"ffmpeg": m.group(1) if m else v[:40], "numpy": np.__version__, "opencv": cv2.__version__}


def probe(path):
    try:
        out = json.loads(run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout)
    except (BadFilm, ValueError) as e:
        raise BadFilm(f"{Path(path).name} cannot be read as a film: {e}") from None
    v = next((s for s in out.get("streams", []) if s.get("codec_type") == "video"), None)
    a = [s for s in out.get("streams", []) if s.get("codec_type") == "audio"]
    if not v:
        raise BadFilm(f"{Path(path).name} has no video stream")
    return {"video": v, "audio": a, "format": out.get("format", {})}


def frac(s):
    try:
        f = Fraction(s)
        return f if f > 0 else None
    except (ValueError, ZeroDivisionError, TypeError):
        return None


def boxes(path):
    """Top-level MP4 boxes in file order: [(type, offset, size)]. Empty for other containers."""
    out, size = [], Path(path).stat().st_size
    with open(path, "rb") as f:
        pos = 0
        while pos + 8 <= size:
            f.seek(pos)
            head = f.read(16)
            n, kind = int.from_bytes(head[:4], "big"), head[4:8]
            if not re.fullmatch(rb"[A-Za-z0-9 ]{4}", kind):
                return out if out and out[0][0] == "ftyp" else []
            if n == 1:
                n = int.from_bytes(head[8:16], "big")
            elif n == 0:
                n = size - pos
            if n < 8:
                break
            out.append((kind.decode(), pos, n))
            pos += n
    return out if out and out[0][0] == "ftyp" else []


def decode_errors(path):
    """Error lines of a full decode of every stream. Not -err_detect explode: with frame threads ffmpeg 7.1 can hang on damaged H.264."""
    r = run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v?", "-map", "0:a?", "-f", "null", "-"], check=False)
    lines = [x for x in r.stderr.decode(errors="replace").splitlines() if x.strip()]
    if r.returncode != 0 and not lines:
        lines = [f"exit {r.returncode}"]
    return lines


def frames(path, size):
    """Yield every decoded frame as RGB, with no dropping or repeating."""
    w, h = size
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * h * 3
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    finally:
        p.stdout.close()
        p.wait()


def frames_yuv(path, size, wanted):
    """Planar YUV 4:2:0 of chosen frames, as stored, for measuring which matrix made them."""
    w, h = size
    sel = "+".join(f"eq(n\\,{i})" for i in sorted(wanted))
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-vf", f"select='{sel}'", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]).stdout
    cw, ch = (w + 1) // 2, (h + 1) // 2
    n = w * h + 2 * cw * ch
    out = {}
    for k, i in enumerate(sorted(wanted)):
        b = np.frombuffer(raw[k * n:(k + 1) * n], np.uint8)
        if len(b) < n:
            break
        y = b[:w * h].reshape(h, w)
        u = b[w * h:w * h + cw * ch].reshape(ch, cw)
        v = b[w * h + cw * ch:].reshape(ch, cw)
        out[i] = (y, u, v)
    return out


MATRIX = {"bt601": (0.299, 0.114), "bt709": (0.2126, 0.0722)}


def yuv_to_rgb(yuv, matrix, full=False):
    y, u, v = (p.astype(np.float32) for p in yuv)
    h, w = y.shape
    u = cv2.resize(u, (w, h), interpolation=cv2.INTER_LINEAR) - 128
    v = cv2.resize(v, (w, h), interpolation=cv2.INTER_LINEAR) - 128
    if not full:
        y, u, v = (y - 16) * 255 / 219, u * 255 / 224, v * 255 / 224
    kr, kb = MATRIX[matrix]
    r = y + 2 * (1 - kr) * v
    b = y + 2 * (1 - kb) * u
    g = (y - kr * r - kb * b) / (1 - kr - kb)
    return np.clip(np.dstack([r, g, b]), 0, 255)


def audio(path, stream):
    """Decoded audio as float32 (samples, channels), padded from the stream's own start so sample 0 is picture time 0."""
    rate, ch = int(stream["sample_rate"]), int(stream["channels"])
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-af", "aresample=async=1:first_pts=0", "-f", "f32le", "-ar", str(rate), "-ac", str(ch), "-"]).stdout
    return np.frombuffer(raw[:len(raw) // (4 * ch) * 4 * ch], np.float32).reshape(-1, ch).copy(), rate


def freezedetect(path, noise_db, seconds, fps):
    """ffmpeg's own freezedetect: [(first frame, last frame + 1)]."""
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:v:0", "-vf", f"freezedetect=n={noise_db}dB:d={seconds}", "-f", "null", "-"], check=False)
    txt = r.stderr.decode(errors="replace")
    spans, start = [], None
    for m in re.finditer(r"freeze_(start|end): ([\d.]+)", txt):
        f = round(float(m.group(2)) * float(fps))
        if m.group(1) == "start":
            start = f
        elif start is not None:
            spans.append([start, f])
            start = None
    if start is not None:
        spans.append([start, None])  # frozen to the end
    return spans


def ebur128(path):
    """ffmpeg's EBU R128 meter on the encoded audio."""
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0", "-af", "aresample=async=1:first_pts=0,ebur128=peak=true+sample", "-f", "null", "-"], check=False)
    txt = r.stderr.decode(errors="replace")
    tail = txt[txt.rfind("Summary:"):] if "Summary:" in txt else ""

    def num(pat):
        m = re.search(pat, tail)
        return float(m.group(1)) if m and m.group(1) not in ("-inf", "inf", "nan") else None
    tp = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    sp = re.search(r"Sample peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    f = lambda m: float(m.group(1)) if m and m.group(1) != "-inf" else None  # noqa: E731
    return {"integrated": num(r"I:\s+(-?[\d.]+) LUFS"), "range": num(r"LRA:\s+(-?[\d.]+) LU"), "truePeak": f(tp), "samplePeak": f(sp)}

"""What the encoded audio holds: onsets, loudness, peaks, clipping, silence and balance. Works on samples decoded from the film."""
import math

import numpy as np
from scipy.signal import lfilter, resample_poly

GROUPS = [(45, 160), (160, 420), (420, 1100), (1100, 2800), (2800, 7000), (7000, 16000)]
WIN = 0.0213  # seconds before and after a candidate moment
HOP = 0.002
EPS = 1e-8  # -80 dBFS power


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-12))


def band_power(x, rate, groups):
    """Power of each band in a window centered on each hop, summed over channels."""
    n, hop = int(round(WIN * rate)), int(round(HOP * rate))
    size = 1
    while size < n:
        size *= 2
    win = np.hanning(n)
    win /= math.sqrt((win ** 2).mean())
    pad = np.vstack([np.zeros((n // 2, x.shape[1]), np.float32), x, np.zeros((n, x.shape[1]), np.float32)])
    starts = np.arange(0, len(x), hop)
    f = np.fft.rfftfreq(size, 1 / rate)
    out = np.zeros((len(starts), len(groups)), np.float64)
    for s in range(0, len(starts), 512):
        idx = starts[s:s + 512]
        fr = np.stack([pad[i:i + n] for i in idx])  # (k, n, ch)
        sp = np.abs(np.fft.rfft(fr * win[None, :, None], size, axis=1)) ** 2
        sp = sp.sum(2) * 2 / (n * n)
        for g, (lo, hi) in enumerate(groups):
            out[s:s + 512, g] = sp[:, (f >= lo) & (f < hi)].sum(1)
    return out, starts / rate


def bandpass(seg, rate, lo, hi):
    n = len(seg)
    f = np.fft.rfftfreq(n, 1 / rate)
    lo2, hi2 = lo * 0.8, hi * 1.2
    g = np.clip((f - lo2) / max(1, lo - lo2), 0, 1) * np.clip((hi2 - f) / max(1, hi2 - hi), 0, 1)
    return np.fft.irfft(np.fft.rfft(seg, axis=0) * g[:, None], n, axis=0)


def envelope(seg, rate, ms=1.0):
    k = max(1, int(rate * ms / 1000))
    p = (seg ** 2).sum(1)
    return np.sqrt(np.maximum(0, np.convolve(p, np.ones(k) / k, "same")))


def refine(x, rate, t, lo, hi):
    """Moment that best splits the band's energy into before and after, near time t. Energy below -25 dB of the burst is ignored, so a codec's pre-echo is too."""
    c = int(t * rate)
    a, b = max(0, c - int(0.09 * rate)), min(len(x), c + int(0.09 * rate))
    if b - a < int(0.03 * rate):
        return t
    p = envelope(bandpass(x[a:b].astype(np.float64), rate, lo, hi), rate, 0.5) ** 2
    cum = np.concatenate([[0], np.cumsum(p)])
    m, w = c - a, int(0.032 * rate)
    post, pre = int((0.010 if lo < 160 else 0.006) * rate), int(0.010 * rate)
    k = np.arange(max(0, m - w), min(len(p) - post, m + w))
    if len(k) < 8:
        return t
    after = (cum[k + post] - cum[k]) / post
    before = (cum[k] - cum[np.maximum(0, k - pre)]) / pre
    eps = 0.003 * float(after.max()) + 1e-14
    return (a + int(k[int(np.argmax((after + eps) / (before + eps)))])) / rate


def onsets(x, rate, band=None, min_db=7.0):
    """Moments at which a band of the sound rises sharply. Returns dicts with time, rise in dB and band."""
    groups = [tuple(band)] if band else [g for g in GROUPS if g[0] < rate / 2]
    P, t = band_power(x, rate, groups)
    lag = int(round(WIN / 2 / HOP))
    rise = np.zeros_like(P)
    post, pre = np.roll(P, -lag, 0), np.roll(P, lag, 0)
    post[-lag:] = P[-1]
    pre[:lag] = 0  # silence before the film
    rise = db(post + EPS) - db(pre + EPS)
    score = np.zeros_like(rise)
    total = post.sum(1)
    k = int(0.6 / HOP)
    for g, (lo, hi) in enumerate(groups):
        r = rise[:, g]
        # the spread of ordinary fluctuation, measured around each moment in steps of 0.1 s
        thr = np.empty_like(r)
        for c in range(0, len(r), int(0.1 / HOP)):
            near = r[max(0, c - k):c + k]
            mad = 1.4826 * np.median(np.abs(near - np.median(near)))
            thr[c:c + int(0.1 / HOP)] = max(min_db + (3 if lo < 150 else 0), min(18, 4.5 * mad))
        audible = (db(post[:, g]) > -57) & (db(post[:, g]) > db(total) - 30)  # codec noise 30 dB under the rest of the sound is masked
        score[:, g] = np.where(audible, r - thr, -99)
    best = score.max(1)
    out, i = [], 0
    hot = best > 0
    while i < len(best):
        if not hot[i]:
            i += 1
            continue
        j = i
        while j < len(best) and hot[j]:
            j += 1
        # inside a hot run there may be several onsets: local maxima at least 45 ms apart
        seg = best[i:j]
        sep = int(0.045 / HOP)
        order, taken = np.argsort(-seg), []
        for q in order:
            lo_q, hi_q = max(0, q - 3), min(len(seg), q + 4)
            if seg[q] < seg[lo_q:hi_q].max() - 1e-9:
                continue
            if all(abs(q - z) >= sep for z in taken):
                taken.append(int(q))
        for q in sorted(taken):
            at = i + q
            near = [g for g in range(len(groups)) if score[at, g] > 0.6 * best[at]]
            g = max(near)  # the highest band that shows it has the sharpest edge
            # strongest level over the next 60 ms, for reporting
            lvl = float(db(P[at:at + int(0.06 / HOP)].sum(1).max()))
            out.append({"t": refine(x, rate, t[at], *groups[g]), "rise": float(rise[at].max()), "band": list(groups[int(np.argmax(score[at]))]), "level": lvl, "score": float(best[at])})
        i = j
    out.sort(key=lambda o: o["t"])
    merged = []
    for o in out:
        if merged and o["t"] - merged[-1]["t"] < 0.03:
            if o["score"] > merged[-1]["score"]:
                merged[-1] = o
        else:
            merged.append(o)
    return merged


# ------------------------------------------------------------------ BS.1770 loudness, our own meter
def k_weight(x, rate):
    if rate != 48000:
        g = math.gcd(rate, 48000)
        x = resample_poly(x, 48000 // g, rate // g, axis=0)
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], x, axis=0)
    return lfilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621], y, axis=0)


def loudness(x, rate):
    """Integrated loudness with gating, plus the momentary curve at 10 values per second."""
    y = k_weight(x.astype(np.float64), rate)
    n, hop = 19200, 4800
    if len(y) < n:
        return {"integrated": None, "momentary": []}
    p = np.concatenate([[0], np.cumsum((y ** 2).sum(1))])
    s = np.arange(0, len(y) - n + 1, hop)
    z = (p[s + n] - p[s]) / n
    lk = -0.691 + db(z)
    keep = lk > -70
    if not keep.any():
        return {"integrated": None, "momentary": [round(float(v), 1) for v in lk]}
    rel = -0.691 + db(np.array([z[keep].mean()]))[0] - 10
    keep &= lk > rel
    return {"integrated": float(-0.691 + db(np.array([z[keep].mean()]))[0]), "momentary": [round(float(max(v, -70)), 1) for v in lk]}


def true_peak(x):
    """Peak of the signal at eight times its rate, in dBTP."""
    top = 0.0
    for c in range(x.shape[1]):
        for a in range(0, len(x), 480000):
            seg = x[max(0, a - 256):a + 480000 + 256, c].astype(np.float64)
            if len(seg) > 8:
                top = max(top, float(np.abs(resample_poly(seg, 8, 1)).max()))
    return 20 * math.log10(top) if top > 0 else None


def clipping(x):
    """Samples over full scale, and runs of samples pinned at one level near full scale."""
    over = int((np.abs(x) > 1.0).sum())
    pinned, where = 0, None
    for c in range(x.shape[1]):
        a = np.abs(x[:, c])
        hot = a >= 0.985
        idx = np.nonzero(hot)[0]
        if not len(idx):
            continue
        runs = np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1)
        for r in runs:
            if len(r) >= 4 and np.all(np.sign(x[r, c]) == np.sign(x[r[0], c])):
                pinned += 1
                where = where if where is not None else int(r[0])
    return {"over": over, "pinned": pinned, "first": where}


def silences(x, rate, floor=-60.0, window=0.05):
    n = max(1, int(window * rate))
    k = len(x) // n
    if k == 0:
        return []
    p = db((x[:k * n].reshape(k, n, -1) ** 2).mean((1)).max(1))
    quiet, out, start = p < floor, [], None
    for i, q in enumerate(list(quiet) + [False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            out.append([start * window, i * window])
            start = None
    return out


def balance(x):
    """Level difference between channels in dB (left minus right) and their correlation."""
    if x.shape[1] < 2:
        return None
    l, r = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
    a, b = float((l ** 2).mean()), float((r ** 2).mean())
    return {"difference": float(db(np.array([a]))[0] - db(np.array([b]))[0]), "correlation": float((l * r).mean() / math.sqrt(a * b)) if a > 1e-12 and b > 1e-12 else None,
            "levels": [float(db(np.array([v]))[0]) for v in (a, b)]}


def wave_outline(x, rate, columns):
    """Peak level per column for drawing."""
    n = max(1, len(x) // columns)
    k = len(x) // n
    return [round(float(v), 3) for v in np.abs(x[:k * n]).reshape(k, -1).max(1)]


__all__ = ["onsets", "loudness", "true_peak", "clipping", "silences", "balance", "wave_outline"]

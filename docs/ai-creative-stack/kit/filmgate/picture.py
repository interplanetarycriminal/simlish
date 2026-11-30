"""What the pictures show: cuts, stillness, camera motion, subject masks, motion of a subject apart from the camera, light and text."""
import math

import cv2
import numpy as np
from scipy import ndimage

CUT_W = 192
LOW_W = 320
MID_W = 960


class Film:
    """One streaming pass over the film. Keeps gray copies for analysis, thumbnails, chroma masks and text crops."""

    def __init__(self, frames, size, fps, n_hint, chroma=None, text=None, keep=()):
        self.w, self.h = size
        self.fps = float(fps)
        self.mid_w = min(self.w, MID_W)
        if n_hint and self.mid_w * round(self.h * self.mid_w / self.w) * n_hint > 700e6:
            self.mid_w = int(self.mid_w * math.sqrt(700e6 / (self.mid_w * round(self.h * self.mid_w / self.w) * n_hint)))
        self.mid_h = round(self.h * self.mid_w / self.w)
        self.zoom = self.mid_w / self.w  # film pixels to mid pixels
        self.low_h = max(8, round(self.h * LOW_W / self.w))
        self.cut_h = max(8, round(self.h * CUT_W / self.w))
        self.mid, self.low, self.cut, self.tiny, self.mean, self.thumbs, self.kept = [], [], [], [], [], {}, {}
        self.chroma = chroma or {}
        self.masks = {k: {} for k in self.chroma}  # subject -> frame -> mask at mid size (bool)
        self.full_boxes = {k: {} for k in self.chroma}
        self.text = text or []
        self.crops = {t["id"]: {} for t in self.text}
        step = 0.25 * self.fps
        self.sheet_frames = []
        k = 0
        i = -1
        for i, rgb in enumerate(frames):
            g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            self.mid.append(cv2.resize(g, (self.mid_w, self.mid_h), interpolation=cv2.INTER_AREA) if self.mid_w != self.w else g)
            low = cv2.resize(g, (LOW_W, self.low_h), interpolation=cv2.INTER_AREA)
            self.low.append(low)
            self.cut.append(cv2.resize(g, (CUT_W, self.cut_h), interpolation=cv2.INTER_AREA))
            self.tiny.append(cv2.resize(rgb, (32, 18), interpolation=cv2.INTER_AREA).astype(np.float32))
            self.mean.append(float(g.mean()))
            if i >= k * step - 1e-9:
                self.thumbs[i] = cv2.resize(rgb, (192, max(2, round(192 * self.h / self.w))), interpolation=cv2.INTER_AREA)
                self.sheet_frames.append(i)
                k = int(i // step) + 1
            for s, (color, tol) in self.chroma.items():
                m = chroma_mask(rgb, color, tol)
                self.full_boxes[s][i] = measure(m)
                self.masks[s][i] = cv2.resize(m.astype(np.uint8) * 255, (self.mid_w, self.mid_h), interpolation=cv2.INTER_AREA) > 127
            for t in self.text:
                if t["from"] - round(self.fps) <= i <= t["to"] + round(self.fps):
                    x, y, w, h = text_box(t["box"], self.w, self.h)
                    self.crops[t["id"]][i] = rgb[y:y + h, x:x + w].copy()
            if i in keep:
                self.kept[i] = rgb.copy()
        self.n = i + 1
        self.d = np.array([0.0] + [float(np.mean(cv2.absdiff(self.low[j], self.low[j - 1]))) for j in range(1, self.n)])  # change into frame j


def text_box(b, w, h):
    pad = 6
    x0, y0 = max(0, int(b[0]) - pad), max(0, int(b[1]) - pad)
    x1, y1 = min(w, int(math.ceil(b[0] + b[2])) + pad), min(h, int(math.ceil(b[1] + b[3])) + pad)
    return x0, y0, max(1, x1 - x0), max(1, y1 - y0)


# ------------------------------------------------------------------ masks
def chroma_mask(rgb, color, tol):
    """Pixels whose color difference channels match a declared color, so shading does not matter."""
    yc = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb).astype(np.float32)
    ref = cv2.cvtColor(np.uint8([[color]]), cv2.COLOR_RGB2YCrCb).astype(np.float32)[0, 0]
    d = np.hypot(yc[..., 1] - ref[1], yc[..., 2] - ref[2])
    m = d < tol
    return ndimage.binary_opening(m, iterations=1)


def measure(mask):
    """Visible size of a mask in its own pixels. Width and height count occupied columns and rows, so two slivers do not make a hero."""
    lab, k = ndimage.label(mask)
    if k == 0:
        return None
    areas = ndimage.sum_labels(np.ones_like(lab), lab, np.arange(1, k + 1))
    keep = np.isin(lab, 1 + np.nonzero(areas >= max(6, 0.02 * areas.max()))[0])
    ys, xs = np.nonzero(keep)
    if len(xs) < 6:
        return None
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    col, row = keep.sum(0), keep.sum(1)
    need = max(2, 0.02 * (y1 - y0 + 1)), max(2, 0.02 * (x1 - x0 + 1))
    h, w = mask.shape
    parts, _ = ndimage.label(ndimage.binary_dilation(keep, iterations=1))
    piece = max((sl[1].stop - sl[1].start for sl in ndimage.find_objects(parts)), default=0) - 2
    edge = {"left": int(keep[:, 0].sum()), "right": int(keep[:, w - 1].sum()), "top": int(keep[0].sum()), "bottom": int(keep[h - 1].sum())}
    return {"box": [x0, y0, x1 - x0 + 1, y1 - y0 + 1], "width": int((col >= need[0]).sum()), "height": int((row >= need[1]).sum()), "area": int(keep.sum()), "piece": int(max(0, piece)), "edge": edge, "frame": [w, h]}


def outline_agreement(gray, mask):
    """Picture edges on the mask's outline against edges a few pixels inside and outside it. A true outline is a ridge; a wrong one is nowhere special."""
    if mask.sum() < 60:
        return None
    g = cv2.GaussianBlur(gray, (0, 0), 0.8).astype(np.float32)
    e = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    m = mask.astype(np.uint8)
    d = cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
    h, w = m.shape
    inner = np.zeros_like(mask)  # the frame's own border is no outline
    inner[8:h - 8, 8:w - 8] = True
    on = (np.abs(d) <= 1.5) & inner
    off = (np.abs(d) >= 4) & (np.abs(d) <= 7) & inner
    if on.sum() < 30 or off.sum() < 30:
        return None
    return float(e[on].mean()) / max(1.0, float(e[off].mean()))


# ------------------------------------------------------------------ cuts
def _hp(img):
    f = img.astype(np.float32)
    return f - cv2.GaussianBlur(f, (0, 0), 3.0)


def _one_way(a, b, block=14, stride=10, reach=(64, 30)):
    """Share of textured blocks of a that are found in b, moving together or not at all."""
    h, w = a.shape
    pts, dst, n, still = [], [], 0, 0
    for y in range(0, h - block + 1, stride):
        for x in range(0, w - block + 1, stride):
            t = a[y:y + block, x:x + block]
            if t.std() < 2.2:
                continue
            n += 1
            x0, x1, y0, y1 = max(0, x - reach[0]), min(w, x + block + reach[0]), max(0, y - reach[1]), min(h, y + block + reach[1])
            r = cv2.matchTemplate(b[y0:y1, x0:x1], t, cv2.TM_CCOEFF_NORMED)
            _, v, _, loc = cv2.minMaxLoc(r)
            if v >= 0.62:
                dx, dy = x0 + loc[0] - x, y0 + loc[1] - y
                pts.append((x, y))
                dst.append((x + dx, y + dy))
                if abs(dx) < 5 and abs(dy) < 5:
                    still += 1
    good = still
    if len(pts) >= 5:
        _, inl = cv2.estimateAffine2D(np.float32(pts), np.float32(dst), method=cv2.RANSAC, ransacReprojThreshold=2.5, maxIters=400)
        if inl is not None:
            both = inl.ravel().astype(bool) | np.array([abs(d[0] - p[0]) < 5 and abs(d[1] - p[1]) < 5 for p, d in zip(pts, dst)])
            good = max(still, int(both.sum()))
    return good, n


class Continuity:
    """Same(a, b): how much of the content of frame a is still there in frame b, 0 to 1, whatever the light does."""

    def __init__(self, film):
        self.film, self.hp, self.memo = film, {}, {}

    def h(self, i):
        if i not in self.hp:
            self.hp[i] = _hp(self.film.cut[i])
        return self.hp[i]

    def same(self, i, j):
        k = (i, j)
        if k not in self.memo:
            a, n = _one_way(self.h(i), self.h(j))
            b, m = _one_way(self.h(j), self.h(i))
            if n + m >= 8:
                s = (a + b) / (n + m)
            else:  # almost no texture: judge by color layout
                diff = float(np.mean(np.abs(self.film.tiny[i] - self.film.tiny[j])))
                s = 1.0 if diff < 10 else 0.0
            self.memo[k] = s
        return self.memo[k]

    def quick(self, i):
        return float(np.mean(np.abs(self.film.tiny[i] - self.film.tiny[i - 1])))


def find_cuts(film, declared):
    """Returns (cuts, unreadable). A cut at frame f means f is the first frame of new content. Unreadable frames move too fast to tell."""
    ct = Continuity(film)
    n = film.n
    q = np.array([0.0] + [ct.quick(i) for i in range(1, n)])
    cand = set()
    for i in range(1, n):
        near = [q[j] for j in range(max(1, i - 6), min(n, i + 7)) if j != i]
        if q[i] > max(2.2, 2.0 * float(np.median(near)) if near else 2.2):
            cand.add(i)
    for f in declared:
        cand.update(j for j in range(f - 3, f + 4) if 1 <= j < n)
    lost = {}
    for i in sorted(cand):
        s = ct.same(i - 1, i)
        if s > 0.42:
            continue
        # a flash or a strobe: the content is back within a few frames
        best = max(ct.same(a, b) for a in range(max(0, i - 3), i) for b in range(i, min(n, i + 3)))
        if best > 0.55:
            continue
        lost[i] = s
    cuts, zone = [], set()
    for i in sorted(lost):
        around = [ct.same(j - 1, j) for j in (i - 1, i + 1) if 1 <= j < n]
        if any(j in lost for j in (i - 1, i + 1)) or (around and min(around) < lost[i] + 0.22):
            zone.add(i)
        else:
            cuts.append(i)
    return cuts, sorted(zone), ct


# ------------------------------------------------------------------ stillness of the whole frame
def block_change(a, b, block=10):
    """Largest change of any block between two low-resolution frames, after a light blur, with overall light change removed."""
    d = cv2.GaussianBlur(a, (0, 0), 1.0).astype(np.float32) - cv2.GaussianBlur(b, (0, 0), 1.0).astype(np.float32)
    h, w = d.shape
    d = np.abs(d[:h // block * block, :w // block * block]).reshape(h // block, block, w // block, block).mean((1, 3))
    return float(d.max())


def still_spans(film, seconds, limit=1.6):
    """Spans of at least `seconds` in which no part of the picture changes, at one step and at longer lags."""
    k = max(2, round(seconds * film.fps))
    flags = np.zeros(film.n, bool)
    for i in range(0, film.n - k):
        if block_change(film.low[i], film.low[i + k]) > limit or block_change(film.low[i], film.low[i + k // 2]) > limit or block_change(film.low[i], film.low[i + 1]) > limit:
            continue
        flags[i:i + k + 1] = True
    # a window that repeats after k and k // 2 frames could hide a fast cycle: every step inside must be still too
    for i in range(1, film.n):
        if flags[i] and flags[i - 1] and block_change(film.low[i - 1], film.low[i]) > limit:
            flags[i] = False
    return [s for s in spans(flags) if s[1] - s[0] > k]


def spans(flags):
    out, start = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append([start, i])
            start = None
    return out


# ------------------------------------------------------------------ camera
def irls_affine(pts, flow, iters=12, scale=None):
    """Robust affine fit of flow at points. Returns A (2x3) with flow ~ A @ [x, y, 1], and residual lengths."""
    X = np.column_stack([pts, np.ones(len(pts))])
    w = np.ones(len(pts))
    A = np.zeros((2, 3))
    r = np.hypot(*flow.T)
    for _ in range(iters):
        W = X * w[:, None]
        try:
            A = np.linalg.solve(W.T @ X + 1e-6 * np.eye(3), W.T @ flow).T
        except np.linalg.LinAlgError:
            break
        r = np.hypot(*(flow - X @ A.T).T)
        s = scale or max(0.08, 1.4826 * float(np.median(r)))
        w = 1 / (1 + (r / (2.0 * s)) ** 2) ** 2
    return A, r


class Camera:
    """Motion of the background between neighboring low-resolution frames, as an affine map, away from the subjects."""

    def __init__(self, film, cuts, mask_at=None):
        self.film, self.cuts, self.step = film, set(cuts), [None] * film.n
        self.known = np.zeros(film.n, bool)
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
        low = [cv2.GaussianBlur(x, (0, 0), 0.8) for x in film.low]
        h, w = low[0].shape
        gy, gx = np.mgrid[0:h, 0:w]
        for i in range(1, film.n):
            if i in self.cuts:
                continue
            a, b = low[i - 1], low[i]
            g = np.hypot(cv2.Sobel(a, cv2.CV_32F, 1, 0), cv2.Sobel(a, cv2.CV_32F, 0, 1))
            sel = g > 12
            m = mask_at(i - 1) if mask_at else None
            if m is not None:
                sel &= ~cv2.dilate(cv2.resize(m.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST), np.ones((9, 9), np.uint8)).astype(bool)
            if sel.sum() < 250:
                continue
            if abs(float(a.mean()) - float(b.mean())) > 0.6:  # a change of light must not read as motion
                fa, fb = a.astype(np.float32), b.astype(np.float32)
                b = np.clip((fb - fb.mean()) * np.clip(fa.std() / max(1e-3, fb.std()), 0.5, 2) + fa.mean(), 0, 255).astype(np.uint8)
            f = dis.calc(a, b, None)
            p = np.column_stack([gx[sel], gy[sel]]).astype(np.float64)
            v = f[sel].astype(np.float64)
            if len(p) > 4000:
                p, v = p[:: len(p) // 4000 + 1], v[:: len(v) // 4000 + 1]
            A, r = irls_affine(p, v)
            if float(np.mean(r < 0.6)) > 0.5:
                self.step[i] = A
                self.known[i] = True

    def over(self, i, j):
        """Background map from frame i to frame j in low pixels, or None where it is not known."""
        M = np.eye(3)
        for k in range(i + 1, j + 1):
            A = self.step[k] if k < len(self.step) else None
            if A is None:
                return None
            B = np.eye(3)
            B[:2, :3] += A
            M = B @ M
        return M

    def moved(self, i, j):
        """Largest displacement of the picture corners and center, in low pixels, or None."""
        M = self.over(i, j)
        if M is None:
            return None
        h, w = self.film.low_h, LOW_W
        p = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1], [w / 2, h / 2, 1]], float)
        return float(np.hypot(*((p @ M.T)[:, :2] - p[:, :2]).T).max())


# ------------------------------------------------------------------ motion of a subject apart from the camera
def crop(gray, cx, cy, half, out, mask=None):
    s = out / (2 * half)
    M = np.float32([[s, 0, out / 2 - s * cx], [0, s, out / 2 - s * cy]])
    g = cv2.warpAffine(gray, M, (out, out), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if mask is None:
        return g, None
    m = cv2.warpAffine(mask.astype(np.uint8) * 255, M, (out, out), flags=cv2.INTER_LINEAR) / 255.0
    return g, m


class BodyMotion:
    """Does the subject itself move between frames i and j, once its own travel or the camera's is taken out?"""

    def __init__(self, film, camera, kind):
        self.film, self.camera, self.kind = film, camera, kind
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)

    def judge(self, i, j, mi, mj, box_only=False):
        """mi, mj: masks at mid size. Returns dict(moving=True/False/None, ...)."""
        f, z = self.film, self.film.zoom
        bi, bj = measure(mi), measure(mj)
        if bi is None or bj is None:
            return {"moving": None, "why": "not visible"}
        (xi, yi, wi, hi), (xj, yj, wj, hj) = bi["box"], bj["box"]
        size = max(wi, hi, wj, hj)
        if size < 14:
            return {"moving": None, "why": f"only {size / z:.0f} px large"}
        half, out = 0.62 * size, int(np.clip(1.24 * size, 96, 256))
        s = out / (2 * half)  # crop pixels per mid pixel
        ci, cj = (xi + wi / 2, yi + hi / 2), (xj + wj / 2, yj + hj / 2)
        a, ma = crop(f.mid[i], *ci, half, out, mi)
        b, mb = crop(f.mid[j], *cj, half, out, mj)
        a, b = a.astype(np.float32), b.astype(np.float32)
        inside = ma > 0.5
        if not box_only:  # put both on the same gray so only the subject can move
            gain = 1.0
            sa, sb = float(a[inside].std()), float(b[mb > 0.5].std())
            if sa > 2 and sb > 2:
                gain = np.clip(sa / sb, 0.6, 1.7)
            b = (b - float(b[mb > 0.5].mean())) * gain + float(a[inside].mean())
            # the surround is darker or lighter than the subject, so the outline itself is texture
            back = 0.0 if float(a[inside].mean()) > 110 else 255.0
            a = a * ma + back * (1 - ma)
            b = np.clip(b, 0, 255) * mb + back * (1 - mb)
        ua, ub = np.clip(a, 0, 255).astype(np.uint8), np.clip(b, 0, 255).astype(np.uint8)
        ua, ub = cv2.GaussianBlur(ua, (0, 0), 0.9), cv2.GaussianBlur(ub, (0, 0), 0.9)
        fl = self.dis.calc(ua, ub, None)
        g = np.hypot(cv2.Sobel(ua, cv2.CV_32F, 1, 0), cv2.Sobel(ua, cv2.CV_32F, 0, 1))
        region = cv2.dilate(inside.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) if not box_only else inside
        sel = region & (g > 14)
        if sel.sum() < 60:
            return {"moving": None, "why": "too little detail to follow"}
        ys, xs = np.nonzero(sel)
        # in mid pixels, with the crop centers' own travel put back
        p = np.column_stack([xs / s + ci[0] - half, ys / s + ci[1] - half]).astype(np.float64)
        v = fl[sel].astype(np.float64) / s + np.array([cj[0] - ci[0], cj[1] - ci[1]])
        if len(p) > 6000:
            k = len(p) // 6000 + 1
            p, v = p[::k], v[::k]
        A, r = irls_affine(p, v, scale=0.35)

        def unexplained(Q):
            """Pixels that differ after moving frame j back onto frame i by one affine map, beyond half a pixel of misfit and the noise."""
            yy, xx = np.mgrid[0:out, 0:out].astype(np.float32)
            mx, my = xx / s + ci[0] - half, yy / s + ci[1] - half
            tx = (mx + Q[0, 0] * mx + Q[0, 1] * my + Q[0, 2] - cj[0] + half) * s
            ty = (my + Q[1, 0] * mx + Q[1, 1] * my + Q[1, 2] - cj[1] + half) * s
            wb = cv2.remap(b.astype(np.float32), tx.astype(np.float32), ty.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            x, y = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 1.3), cv2.GaussianBlur(wb, (0, 0), 1.3)
            slope = np.maximum(np.hypot(cv2.Sobel(x, cv2.CV_32F, 1, 0, scale=0.125), cv2.Sobel(x, cv2.CV_32F, 0, 1, scale=0.125)), np.hypot(cv2.Sobel(y, cv2.CV_32F, 1, 0, scale=0.125), cv2.Sobel(y, cv2.CV_32F, 0, 1, scale=0.125)))
            slip = max(0.8, 0.8 * s)  # tolerated misfit in crop pixels
            return (np.abs(x - y) > 9 + slip * cv2.dilate(slope, np.ones((3, 3)))) & region
        miss = unexplained(A)
        share = float(miss.sum() / max(1, region.sum()))
        info = {"share": share, "p95": float(np.percentile(r, 95) / z), "affine": A}
        c = np.array([ci[0], ci[1], 1.0])
        own = A @ c
        bg = self.camera.over(i, j)
        lowz = LOW_W / f.mid_w
        cam = self.camera.moved(i, j)
        info["camera"] = None if cam is None else cam * f.w / LOW_W
        internal = share > 0.015 and miss.sum() >= 20
        if bg is not None:
            q = bg @ np.array([ci[0] * lowz, ci[1] * lowz, 1.0])
            expected = np.array([q[0] / lowz - ci[0], q[1] / lowz - ci[1]])
            info["relative"] = float(np.hypot(*(own - expected)) / z)
            info["u"], info["bgu"] = own / z, expected / z
            L = np.eye(3)
            L[:2, :2] = bg[:2, :2]
            T = np.eye(2) + A[:, :2]
            D = T @ np.linalg.inv(bg[:2, :2])
            info["turn"] = float(math.degrees(math.atan2(D[1, 0] - D[0, 1], D[0, 0] + D[1, 1])))
            info["stretch"] = float(np.sqrt(abs(np.linalg.det(D))) - 1)
        still_camera = cam is not None and cam < 0.8
        rel = info.get("relative")
        rel_lim = max(1.2, 0.012 * hi / z)
        info["relLimit"] = rel_lim
        if internal:
            if box_only and not still_camera:  # two rigid layers inside a box look like motion
                rest = r > max(0.9, 0.006 * hi)
                if rest.sum() > 40:
                    A2, _ = irls_affine(p[rest], v[rest], scale=0.35)
                    if float((miss & unexplained(A2)).sum() / max(1, region.sum())) < 0.02:
                        return {**info, "moving": None, "why": "two rigid layers inside the box: parallax or motion"}
            return {**info, "moving": True}
        if self.kind == "character":
            if still_camera:
                return {**info, "moving": bool(rel is not None and rel > rel_lim)}
            if cam is None:
                if float(np.hypot(*own)) / z < rel_lim:
                    return {**info, "moving": False}
                return {**info, "moving": None, "why": "the pose does not change and the background is too plain to say whether camera or body moves"}
            return {**info, "moving": False}
        # rigid: it moves if it moves against the background
        if rel is None:
            if float(np.hypot(*own)) / z < rel_lim and float(np.abs(A[:, :2]).max()) < 0.01:
                return {**info, "moving": False}
            return {**info, "moving": None, "why": "the background is too plain to compare with"}
        turns = abs(info["turn"]) > 0.6
        return {**info, "moving": bool(rel > rel_lim or turns or (still_camera and abs(info["stretch"]) > 0.015))}


def only_camera(film, camera, i, j):
    """True when frame j is frame i seen through a moved camera and nothing else changed, False when something else moved, None when the camera is not known."""
    M = camera.over(i, j)
    if M is None:
        return None
    a, b = film.low[i].astype(np.float32), film.low[j].astype(np.float32)
    h, w = a.shape
    if abs(a.mean() - b.mean()) > 0.6:
        b = (b - b.mean()) * np.clip(a.std() / max(1e-3, b.std()), 0.5, 2) + a.mean()
    wb = cv2.warpAffine(b, M[:2].astype(np.float32), (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT, borderValue=-1000)
    valid = cv2.erode((wb > -1).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    if valid.mean() < 0.3:
        return None
    x, y = cv2.GaussianBlur(a, (0, 0), 1.2), cv2.GaussianBlur(np.maximum(wb, 0), (0, 0), 1.2)
    slope = np.maximum(np.hypot(cv2.Sobel(x, cv2.CV_32F, 1, 0, scale=0.125), cv2.Sobel(x, cv2.CV_32F, 0, 1, scale=0.125)), np.hypot(cv2.Sobel(y, cv2.CV_32F, 1, 0, scale=0.125), cv2.Sobel(y, cv2.CV_32F, 0, 1, scale=0.125)))
    miss = (np.abs(x - y) > 9 + 1.2 * cv2.dilate(slope, np.ones((3, 3)))) & valid
    return bool(miss.sum() / valid.sum() < 0.0015)


def parallax_like(samples):
    """True when a rigid subject moves over several windows exactly in proportion to the background, as a still object nearer or farther would."""
    plain = [s for s in samples if s.get("u") is not None and abs(s.get("turn", 0)) <= 0.6 and s.get("share", 0) <= 0.03]
    if len(plain) < 3 or len(plain) < 0.75 * len(samples):
        return False
    u, b = np.array([s["u"] for s in plain]), np.array([s["bgu"] for s in plain])
    if np.hypot(*b.T).max() < 3:
        return False
    k = float((u * b).sum() / (b * b).sum())
    left = np.hypot(*(u - k * b).T)
    return bool(np.sqrt(np.mean(left ** 2)) < 0.12 * np.sqrt(np.mean((u ** 2).sum(1))) and k > 0)


# ------------------------------------------------------------------ picture events
def region_signal(film, lo, hi, box=None, masks=None):
    """Motion, velocity and light of a region for frames lo..hi. Motion into frame i is the change from i - 1 to i."""
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    z = film.zoom
    if box is not None:
        x0, y0 = max(0, int(box[0] * z)), max(0, int(box[1] * z))
        x1, y1 = min(film.mid_w, int(math.ceil((box[0] + box[2]) * z))), min(film.mid_h, int(math.ceil((box[1] + box[3]) * z)))
    else:
        x0, y0, x1, y1 = 0, 0, film.mid_w, film.mid_h
    scale = min(1.0, 320 / max(1, max(x1 - x0, y1 - y0)))

    def get(i):
        g = film.mid[i][y0:y1, x0:x1]
        if scale < 1:
            g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        return cv2.GaussianBlur(g, (0, 0), 0.9)
    lo, hi = max(0, lo), min(film.n - 1, hi)
    M, V, L = {}, {}, {}
    prev = get(lo)
    L[lo] = float(prev.mean())
    for i in range(lo + 1, hi + 1):
        cur = get(i)
        d = cv2.absdiff(cur, prev).astype(np.float32)
        M[i] = float(np.mean(d))
        L[i] = float(cur.mean())
        mv = cv2.dilate((d > 5).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        if min(cur.shape) >= 16 and mv.sum() > 20:
            f = dis.calc(prev, cur, None)
            V[i] = f[mv].mean(0) * (mv.mean() ** 0.5) / (scale * z)
        else:
            V[i] = np.zeros(2, np.float32)
        prev = cur
    return M, V, L


def locate(kind, frame, M, V, L, window):
    """Where the event really is. Returns (measured frame or None, strength, note)."""
    idx = [i for i in range(frame - window, frame + window + 1) if i in M]
    if len(idx) < 4:
        return None, 0.0, "too close to the ends of the film"
    m = np.array([M[i] for i in idx])
    top = float(m.max())
    if kind == "light":
        dl = np.array([abs(L[i] - L[i - 1]) if i - 1 in L else 0 for i in idx])
        k = int(np.argmax(dl))
        rest = np.delete(dl, k)
        if dl[k] < 0.5:
            return None, float(dl[k]), f"light never changes by more than {dl[k]:.2f} levels per frame"
        return idx[k], float(dl[k] / max(0.05, np.percentile(rest, 80))), f"light steps {dl[k]:.1f} levels"
    if top < 0.12:
        return None, top, f"nothing moves there (largest change {top:.2f} levels)"
    if kind == "peak":
        k = int(np.argmax(m))
        return idx[k], float(top / max(0.05, np.median(m))), f"motion peaks at {top:.2f}"
    if kind == "hit":
        acc = np.array([float(np.hypot(*(V[i + 1] - V[i]))) if i + 1 in V else 0 for i in idx])
        k = int(np.argmax(acc))
        rest = np.delete(acc, range(max(0, k - 1), min(len(acc), k + 2)))
        return idx[k], float(acc[k] / max(0.02, rest.max() if len(rest) else 0.02)), f"velocity changes most here ({acc[k]:.1f} px per frame)"
    level = 0.15 * top
    on = m > level
    if kind == "start":  # the first moving step after the longest quiet
        best, where = 0, None
        for k in range(1, len(idx)):
            if on[k] and not on[k - 1]:
                quiet = 0
                while k - 1 - quiet >= 0 and not on[k - 1 - quiet]:
                    quiet += 1
                run = 0
                while k + run < len(idx) and on[k + run]:
                    run += 1
                score = min(quiet, 4) * min(run, 4) * float(m[k:k + run].mean())
                if score > best:
                    best, where = score, idx[k]
        return where, float(best), "motion starts" if where is not None else "no start of motion from rest in the window"
    best, where = 0, None  # stop: the last moving step before quiet
    for k in range(0, len(idx) - 1):
        if on[k] and not on[k + 1]:
            quiet = 0
            while k + 1 + quiet < len(idx) and not on[k + 1 + quiet]:
                quiet += 1
            run = 0
            while k - run >= 0 and on[k - run]:
                run += 1
            score = min(quiet, 4) * min(run, 4) * float(m[k - run + 1:k + 1].mean())
            if score > best:
                best, where = score, idx[k]
    return where, float(best), "motion stops" if where is not None else "no stop of motion in the window"


# ------------------------------------------------------------------ text
def luminance(rgb):
    c = rgb.astype(np.float32) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def half(rgb):
    h, w = rgb.shape[:2]
    return cv2.resize(rgb, (max(2, w // 2), max(2, h // 2)), interpolation=cv2.INTER_AREA)


def strokes(stack):
    """Letter pixels of a box, from several half-size crops: thin detail that stays put and stands out from its own surroundings."""
    lum = np.median(np.stack([luminance(x) for x in stack]), 0)
    p = np.sqrt(lum + 1e-4)
    size = max(5, int(0.5 * p.shape[0]) | 1)
    med = cv2.medianBlur((p * 255).astype(np.uint8), min(size, 31)).astype(np.float32) / 255
    d = p - med
    best = None
    for sign in (1, -1):
        x = np.clip(sign * d, 0, None)
        top = float(np.percentile(x, 99.5))
        if top < 0.02:
            continue
        m = x > 0.45 * top
        lab, k = ndimage.label(m, structure=np.ones((3, 3)))
        if k == 0:
            continue
        sizes = ndimage.sum_labels(m, lab, np.arange(1, k + 1))
        keep = np.isin(lab, 1 + np.nonzero(sizes >= 3)[0])
        if keep.sum() >= 8 and (best is None or top > best[0]):
            best = (top, keep, sign)
    return best


def ink_ratio(rgb_half, mask, sign):
    """WCAG contrast between the cores of the letters and the pixels around them."""
    lum = luminance(rgb_half)
    ring = ndimage.binary_dilation(mask, iterations=3) & ~ndimage.binary_dilation(mask, iterations=1)
    if mask.sum() < 4 or ring.sum() < 8:
        return 1.0
    ink = float(np.percentile(lum[mask], 75 if sign > 0 else 25))
    paper = float(np.median(lum[ring]))
    a, b = max(ink, paper), min(ink, paper)
    r = (a + 0.05) / (b + 0.05)
    return r if (ink > paper) == (sign > 0) else 1.0


def read_text(film, t):
    """Contrast of a text box over time at half resolution, its measured height, and when it can be read."""
    crops = film.crops[t["id"]]
    if not crops:
        return None
    mid = [i for i in range(t["from"], t["to"]) if i in crops]
    if not mid:
        return None
    halves = {i: half(crops[i]) for i in crops}
    # reference frames: the strongest contrast of fine detail inside the declared time
    energy = {i: float(np.percentile(np.abs(luminance(halves[i]) - cv2.GaussianBlur(luminance(halves[i]), (0, 0), 3)), 99)) for i in mid}
    ref = sorted(sorted(mid, key=lambda i: -energy[i])[:7])
    s = strokes([halves[i] for i in ref])
    if s is None:
        return {"peak": 1.0, "cap": 0.0, "series": {i: 1.0 for i in crops}, "visible": [], "box": None}
    _, mask, sign = s
    series = {i: ink_ratio(halves[i], mask, sign) for i in sorted(crops)}
    peak = float(np.percentile([series[i] for i in mid], 95))
    rows = np.nonzero(mask.sum(1) >= 1)[0]
    # height of the letters: the tallest connected strokes, so accents and specks do not count
    lab, k = ndimage.label(ndimage.binary_dilation(mask, structure=np.ones((3, 1))), structure=np.ones((3, 3)))
    hs = sorted((sl[0].stop - sl[0].start for sl in ndimage.find_objects(lab)), reverse=True)
    cap = float(np.percentile(hs, 80)) - 1 if hs else 0.0
    x, y, w, h = text_box(t["box"], film.w, film.h)
    cols = np.nonzero(mask.sum(0) >= 1)[0]
    ink = [x + 2 * int(cols.min()), y + 2 * int(rows.min()), 2 * int(cols.max() - cols.min() + 1), 2 * int(rows.max() - rows.min() + 1)] if len(cols) else None
    shown = [i for i in sorted(series) if series[i] - 1 >= 0.5 * (peak - 1) and peak > 1.15]
    return {"peak": peak, "cap": max(0.0, cap), "series": series, "visible": shown, "box": ink, "coverage": float(mask.mean())}

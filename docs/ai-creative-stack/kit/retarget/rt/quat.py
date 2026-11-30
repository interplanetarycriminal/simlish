"""Vectorized quaternion math. Order is x, y, z, w (glTF). Every function broadcasts over leading axes."""
import numpy as np

IDENTITY = np.array([0.0, 0.0, 0.0, 1.0])


def normalize(q):
    q = np.asarray(q, float)
    return q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-30)


def mul(a, b):
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
    av, aw, bv, bw = a[..., :3], a[..., 3:], b[..., :3], b[..., 3:]
    return np.concatenate([aw * bv + bw * av + np.cross(av, bv), aw * bw - (av * bv).sum(-1, keepdims=True)], -1)


def conj(q):
    return np.asarray(q, float) * np.array([-1.0, -1.0, -1.0, 1.0])


def rotate(q, v):
    q, v = np.asarray(q, float), np.asarray(v, float)
    u, w = q[..., :3], q[..., 3:]
    t = 2.0 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def axis_angle(axis, rad):
    axis = np.asarray(axis, float)
    axis = axis / np.maximum(np.linalg.norm(axis, axis=-1, keepdims=True), 1e-30)
    half = np.asarray(rad, float)[..., None] * 0.5
    return np.concatenate([axis * np.sin(half), np.cos(half) * np.ones(axis.shape[:-1] + (1,))], -1)


def angle(q):
    """Rotation angle in radians, 0 to pi."""
    q = np.asarray(q, float)
    return 2.0 * np.arctan2(np.linalg.norm(q[..., :3], axis=-1), np.abs(q[..., 3]))


def between(a, b):
    """Shortest rotation that takes direction a to direction b."""
    a = np.asarray(a, float) / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-30)
    b = np.asarray(b, float) / np.maximum(np.linalg.norm(b, axis=-1, keepdims=True), 1e-30)
    a, b = np.broadcast_arrays(a, b)
    d = (a * b).sum(-1, keepdims=True)
    q = np.concatenate([np.cross(a, b), 1.0 + d], -1)
    opposite = d[..., 0] < -1.0 + 1e-9
    if np.any(opposite):  # any perpendicular axis will do; pick one deterministically
        trial = np.where(np.abs(a[..., :1]) < 0.9, [1.0, 0, 0], [0, 1.0, 0])
        perp = np.cross(a, trial)
        perp = perp / np.linalg.norm(perp, axis=-1, keepdims=True)
        q = np.where(opposite[..., None], np.concatenate([perp, np.zeros_like(d)], -1), q)
    return normalize(q)


def slerp(a, b, u):
    a, b = np.asarray(a, float), np.asarray(b, float)
    u = np.asarray(u, float)[..., None]
    d = (a * b).sum(-1, keepdims=True)
    b = np.where(d < 0, -b, b)
    d = np.clip(np.abs(d), 0.0, 1.0)
    th = np.arccos(d)
    s = np.sin(th)
    small = s < 1e-6
    wa = np.where(small, 1 - u, np.sin((1 - u) * th) / np.where(small, 1, s))
    wb = np.where(small, u, np.sin(u * th) / np.where(small, 1, s))
    return normalize(wa * a + wb * b)


def continuous(q):
    """Flip signs along axis 0 so that consecutive keys have a non-negative dot product."""
    q = np.array(q, float)
    d = (q[1:] * q[:-1]).sum(-1)
    sign = np.cumprod(np.where(d < 0, -1.0, 1.0), axis=0)
    q[1:] *= sign[..., None]
    return q


def to_matrix(q):
    q = normalize(q)
    x, y, z, w = np.moveaxis(q, -1, 0)
    m = np.empty(q.shape[:-1] + (3, 3))
    m[..., 0, 0], m[..., 0, 1], m[..., 0, 2] = 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)
    m[..., 1, 0], m[..., 1, 1], m[..., 1, 2] = 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)
    m[..., 2, 0], m[..., 2, 1], m[..., 2, 2] = 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)
    return m


def from_matrix(m):
    """Shepperd's method: take the largest of the four candidates for stability."""
    m = np.asarray(m, float)
    tr = m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2]
    cand = np.stack([m[..., 0, 0] * 2 - tr, m[..., 1, 1] * 2 - tr, m[..., 2, 2] * 2 - tr, tr], -1)
    k = np.argmax(cand, -1)
    out = np.empty(m.shape[:-2] + (4,))
    for i in range(4):
        sel = k == i
        if not np.any(sel):
            continue
        M = m[sel]
        if i == 3:
            q = np.stack([M[:, 2, 1] - M[:, 1, 2], M[:, 0, 2] - M[:, 2, 0], M[:, 1, 0] - M[:, 0, 1], 1 + tr[sel]], -1)
        else:
            j, l = (i + 1) % 3, (i + 2) % 3
            q = np.empty((len(M), 4))
            q[:, i] = 1 + M[:, i, i] - M[:, j, j] - M[:, l, l]
            q[:, j] = M[:, j, i] + M[:, i, j]
            q[:, l] = M[:, l, i] + M[:, i, l]
            q[:, 3] = M[:, l, j] - M[:, j, l]
        out[sel] = q
    return normalize(out)


def from_euler(order, rad):
    """Intrinsic rotations in channel order: 'ZXY' with [z, x, y] means Rz * Rx * Ry (the BVH rule)."""
    rad = np.asarray(rad, float)
    q = np.broadcast_to(IDENTITY, rad.shape[:-1] + (4,))
    for i, axis in enumerate(order):
        q = mul(q, axis_angle(np.eye(3)["XYZ".index(axis)], rad[..., i]))
    return q


def to_euler(order, q):
    """Inverse of from_euler for the six Tait-Bryan orders. Returns radians, unwrapped along axis 0.

    At gimbal lock the last angle is set to 0. A second solution exists for every rotation
    (a+pi, pi-b, c+pi); the one nearer the previous frame is kept, so curves do not jump.
    """
    i, j, k = ("XYZ".index(c) for c in order)
    sign = 1.0 if (j - i) % 3 == 1 else -1.0
    m = to_matrix(q)
    sb = np.clip(sign * m[..., i, k], -1, 1)
    b = np.arcsin(sb)
    lock = np.abs(sb) > 1 - 1e-12
    a = np.where(lock, np.arctan2(sign * m[..., k, j], m[..., j, j]), np.arctan2(-sign * m[..., j, k], m[..., k, k]))
    c = np.where(lock, 0.0, np.arctan2(-sign * m[..., i, j], m[..., i, i]))
    e = np.stack([a, b, c], -1)
    if e.ndim == 1 or len(e) == 1:
        return e
    flat = e.reshape(len(e), -1, 3)
    prev = flat[0].copy()
    for f in range(1, len(flat)):
        one = flat[f]
        two = np.stack([one[:, 0] + np.pi, np.pi - one[:, 1], one[:, 2] + np.pi], -1)
        near = []
        for cand in (one, two):
            near.append(prev + (cand - prev + np.pi) % (2 * np.pi) - np.pi)
        pick = np.abs(near[0] - prev).sum(-1) <= np.abs(near[1] - prev).sum(-1)
        flat[f] = np.where(pick[:, None], near[0], near[1])
        prev = flat[f]
    return flat.reshape(e.shape)

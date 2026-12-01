"""BVH reader and writer (Biovision hierarchy). Rest rotations are identity by definition of the format."""
import math

import numpy as np

from . import BadInput
from . import quat as Q
from .skeleton import Motion, Skeleton

CHANNELS = ("Xposition", "Yposition", "Zposition", "Xrotation", "Yrotation", "Zrotation")


def read(path):
    """Return (Motion, info). Motion is in the file's own units and axes."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = [ln.strip() for ln in fh]
    except (OSError, UnicodeDecodeError) as e:
        raise BadInput(f"cannot read {path}: {e}")
    lines = [ln for ln in lines if ln]
    if not lines or lines[0].upper() != "HIERARCHY":
        raise BadInput("not a BVH file: the first line must be HIERARCHY")
    names, parents, offs, chans, ends = [], [], [], [], {}
    stack, i, in_end, current = [], 1, False, None
    try:
        while lines[i].upper() != "MOTION":
            w = lines[i].split()
            key = w[0].upper()
            if key in ("ROOT", "JOINT"):
                names.append(" ".join(w[1:]))
                parents.append(stack[-1] if stack else -1)
                offs.append(None)
                chans.append([])
                current = len(names) - 1
            elif key == "END":
                in_end = True
            elif key == "{":
                stack.append("end" if in_end else current)
            elif key == "}":
                if stack.pop() == "end":
                    in_end = False
            elif key == "OFFSET":
                v = np.array([float(x) for x in w[1:4]])
                if len(v) != 3:
                    raise ValueError("OFFSET needs three numbers")
                if in_end:
                    ends.setdefault(stack[-2], []).append(v)
                else:
                    offs[current] = v
            elif key == "CHANNELS":
                names_in = w[2:]
                if len(names_in) != int(w[1]) or any(c not in CHANNELS for c in names_in):
                    raise ValueError(f"bad CHANNELS line: {lines[i]}")
                chans[current] = names_in
            else:
                raise ValueError(f"unexpected line: {lines[i]}")
            i += 1
        if stack:
            raise ValueError("unbalanced braces")
        n = int(lines[i + 1].split(":")[1])
        ft = float(lines[i + 2].split(":")[1])
        data = np.array([float(x) for ln in lines[i + 3:] for x in ln.split()])
    except (IndexError, ValueError, TypeError) as e:
        raise BadInput(f"malformed BVH near line {i + 1}: {e}")
    if not names or any(o is None for o in offs):
        raise BadInput("the hierarchy is empty or a joint has no OFFSET")
    total = sum(len(c) for c in chans)
    if n < 1 or data.size != n * total:
        raise BadInput(f"motion block has {data.size} numbers, expected {n} frames x {total} channels")
    if not np.isfinite(data).all():
        raise BadInput("motion block contains non-finite numbers")
    if not (math.isfinite(ft) and ft > 0):
        raise BadInput(f"Frame Time must be positive, got {ft}")
    data = data.reshape(n, total)
    J = len(names)
    off = np.array(offs)
    lt = np.tile(off, (n, 1, 1))
    lr = np.tile(Q.IDENTITY, (n, J, 1))
    col, orders = 0, []
    for j, c in enumerate(chans):
        block = data[:, col:col + len(c)]
        col += len(c)
        # A BVH position channel replaces the joint's offset on that axis.
        for k, name in enumerate(c):
            if name.endswith("position"):
                lt[:, j, "XYZ".index(name[0])] = block[:, k]
        rot = [(name[0], k) for k, name in enumerate(c) if name.endswith("rotation")]
        orders.append("".join(a for a, _ in rot))
        if rot:
            lr[:, j] = Q.from_euler(orders[-1], np.radians(block[:, [k for _, k in rot]]))
    skel = Skeleton(names, parents, off, np.tile(Q.IDENTITY, (J, 1)), np.ones(J), ends)
    lr = np.stack([Q.continuous(lr[:, j]) for j in range(J)], 1)
    return Motion(skel, lt, lr, 1.0 / ft), {"frame_time": ft, "channels": chans, "orders": orders, "frames": n}


def write(path, skel, root_pos, lr, fps, order="ZXY", digits=6):
    """Write a skeleton whose rest rotations are identity. root_pos is (F,3) for the single root joint."""
    roots = [j for j, p in enumerate(skel.parents) if p < 0]
    if len(roots) != 1:
        raise BadInput("BVH output needs exactly one root joint")
    F, J = lr.shape[:2]
    kids = {j: [k for k, p in enumerate(skel.parents) if p == j] for j in range(J)}
    out, seq = ["HIERARCHY"], []

    def num(v):
        return " ".join(f"{x:.{digits}f}" for x in v)

    def emit(j, depth):
        pad = "\t" * depth
        seq.append(j)
        rot = " ".join(c + "rotation" for c in order)
        out.append(f"{pad}{'ROOT' if depth == 0 else 'JOINT'} {skel.names[j]}")
        out.append(pad + "{")
        out.append(f"{pad}\tOFFSET {num(skel.t[j])}")
        out.append(f"{pad}\tCHANNELS " + (f"6 Xposition Yposition Zposition {rot}" if depth == 0 else f"3 {rot}"))
        for k in kids[j]:
            emit(k, depth + 1)
        if not kids[j]:
            for e in skel.ends.get(j) or [np.zeros(3)]:
                out.extend([f"{pad}\tEnd Site", pad + "\t{", f"{pad}\t\tOFFSET {num(e)}", pad + "\t}"])
        out.append(pad + "}")

    emit(roots[0], 0)
    out += ["MOTION", f"Frames: {F}", f"Frame Time: {1.0 / fps:.9f}"]
    deg = np.degrees(Q.to_euler(order, lr))
    for f in range(F):
        out.append(num(root_pos[f]) + " " + " ".join(num(deg[f, j]) for j in seq))
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")

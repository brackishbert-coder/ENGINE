# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Pixel arithmetic with numpy only: run-based labelling, grey dilation, box blur."""
from __future__ import annotations
import numpy as np


def label(mask, connectivity=4):
    """Label connected regions of a boolean mask by runs. Returns (labels int32, count). Labels start at 1."""
    h, w = mask.shape
    m = np.pad(mask.astype(np.int8), ((0, 0), (1, 1)))
    d = np.diff(m, axis=1)
    ys0, xs0 = np.nonzero(d == 1)
    ys1, xs1 = np.nonzero(d == -1)
    n = len(ys0)
    labels = np.zeros((h, w), np.int32)
    if n == 0:
        return labels, 0
    y = ys0.tolist(); a = xs0.tolist(); b = xs1.tolist()      # run covers a <= x < b
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    row_first = {}
    for i, yy in enumerate(y):
        row_first.setdefault(yy, i)
    slack = 0 if connectivity == 4 else 1
    for i in range(n):
        yy = y[i]
        j = row_first.get(yy - 1)
        if j is None:
            continue
        while j < n and y[j] == yy - 1:
            if a[j] < b[i] + slack and a[i] < b[j] + slack:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
            if b[j] > b[i] + slack:
                break
            j += 1
    roots = {}
    for i in range(n):
        r = find(i)
        if r not in roots:
            roots[r] = len(roots) + 1
        labels[y[i], a[i]:b[i]] = roots[r]
    return labels, len(roots)


def maxfilter(a, r):
    """Grey dilation with a square window of radius r (on the first two axes)."""
    out = a
    for axis in (0, 1):
        p = np.pad(out, [(r, r) if k == axis else (0, 0) for k in range(out.ndim)], mode="edge")
        n = out.shape[axis]
        cur = None
        for s in range(2 * r + 1):
            sl = [slice(None)] * out.ndim
            sl[axis] = slice(s, s + n)
            cur = p[tuple(sl)] if cur is None else np.maximum(cur, p[tuple(sl)])
        out = cur
    return out


def boxblur(a, r):
    out = a.astype(np.float64)
    for axis in (0, 1):
        p = np.pad(out, [(r + 1, r) if k == axis else (0, 0) for k in range(out.ndim)], mode="edge")
        c = np.cumsum(p, axis=axis)
        n = out.shape[axis]
        hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
        lo = np.take(c, np.arange(0, n), axis=axis)
        out = (hi - lo) / (2 * r + 1)
    return out


def dilate(mask, r):
    return maxfilter(mask.astype(np.uint8), r).astype(bool) if r > 0 else mask


def erode(mask, r):
    return ~dilate(~mask, r) if r > 0 else mask

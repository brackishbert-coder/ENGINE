# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Read a drawing as pen strokes.

A photograph or scan of marker drawing goes in; coloured polylines come out. Thin marks become single strokes
along their middle. Thick coloured areas become back-and-forth scribbles, the way a marker fills them. Nothing is
recognised: the result is only where the ink is, in what colour. Only numpy and Pillow are used.
"""
from __future__ import annotations
from collections import deque

import numpy as np
from PIL import Image

from ..readers.formats import read_image

NEIGH = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


def _erode(mask, times=1):
    m = mask
    for _ in range(times):
        p = np.pad(m, 1)
        m = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return m


def _dilate(mask, times=1):
    m = mask
    for _ in range(times):
        p = np.pad(m, 1)
        m = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return m


def _components(mask):
    """Label 8-connected regions. Returns (labels, count)."""
    h, w = mask.shape
    labels = np.zeros((h, w), np.int32)
    count = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if labels[y0, x0]:
            continue
        count += 1
        labels[y0, x0] = count
        q = deque([(y0, x0)])
        while q:
            y, x = q.popleft()
            for dy, dx in NEIGH:
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not labels[yy, xx]:
                    labels[yy, xx] = count
                    q.append((yy, xx))
    return labels, count


def _drop_small(mask, minimum):
    labels, n = _components(mask)
    if not n:
        return mask
    sizes = np.bincount(labels.ravel(), minlength=n + 1)
    keep = sizes >= minimum
    keep[0] = False
    return keep[labels]


def _skeleton(mask):
    """Zhang-Suen thinning."""
    m = mask.copy()
    while True:
        changed = False
        for step in (0, 1):
            p = np.pad(m, 1).astype(np.uint8)
            P = [p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:], p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]]
            c = m.astype(bool)
            B = sum(x.astype(np.int16) for x in P)
            A = sum(((P[i] == 0) & (P[(i + 1) % 8] == 1)).astype(np.int16) for i in range(8))
            if step == 0:
                cond = (P[0] * P[2] * P[4] == 0) & (P[2] * P[4] * P[6] == 0)
            else:
                cond = (P[0] * P[2] * P[6] == 0) & (P[0] * P[4] * P[6] == 0)
            kill = c & (B >= 2) & (B <= 6) & (A == 1) & cond
            if kill.any():
                m = m & ~kill
                changed = True
        if not changed:
            return m


def _walk_paths(skel):
    """Turn a thin mask into lists of (x, y) points, one list per branch."""
    ys, xs = np.nonzero(skel)
    pts = set(zip(ys.tolist(), xs.tolist()))
    adj = {p: [(p[0] + dy, p[1] + dx) for dy, dx in NEIGH if (p[0] + dy, p[1] + dx) in pts] for p in pts}
    # prefer straight neighbours so a branch is not split by diagonal shortcuts
    seen, paths = set(), []

    def run(start, nxt):
        path = [start, nxt]
        seen.add(frozenset((start, nxt)))
        prev, cur = start, nxt
        while len(adj[cur]) == 2:
            cand = [q for q in adj[cur] if q != prev and frozenset((cur, q)) not in seen]
            if not cand:
                break
            q = cand[0]
            seen.add(frozenset((cur, q)))
            path.append(q)
            prev, cur = cur, q
            if cur == start:
                break
        return path

    nodes = [p for p in pts if len(adj[p]) != 2]
    for n in sorted(nodes):
        for q in adj[n]:
            if frozenset((n, q)) not in seen:
                paths.append(run(n, q))
    for p in sorted(pts):
        for q in adj[p]:
            if frozenset((p, q)) not in seen:
                paths.append(run(p, q))
    return [[(x, y) for y, x in path] for path in paths]


def _simplify(points, eps):
    """Douglas-Peucker, written without recursion."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    pts = np.asarray(points, float)
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        ab = b - a
        n = np.hypot(*ab)
        seg = pts[i + 1:j]
        d = np.hypot(*(seg - a).T) if n == 0 else np.abs(ab[0] * (seg[:, 1] - a[1]) - ab[1] * (seg[:, 0] - a[0])) / n
        k = int(np.argmax(d))
        if d[k] > eps:
            m = i + 1 + k
            keep[m] = True
            stack += [(i, m), (m, j)]
    return [p for p, k in zip(points, keep) if k]


def _kmeans(pixels, k, rng, iterations=8):
    centres = pixels[rng.choice(len(pixels), size=k, replace=False)].astype(float)
    for _ in range(iterations):
        d = ((pixels[:, None, :] - centres[None, :, :]) ** 2).sum(-1)
        lab = d.argmin(1)
        for c in range(k):
            sel = pixels[lab == c]
            if len(sel):
                centres[c] = sel.mean(0)
    return centres


def _scribble(mask, spacing):
    """Back-and-forth lines that colour a thick area. One polyline per connected stretch."""
    out, open_lines = [], []
    h, w = mask.shape
    for y in range(spacing // 2, h, spacing):
        row = mask[y]
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row.astype(np.int8), [0]))))
        runs = list(zip(edges[::2].tolist(), (edges[1::2] - 1).tolist()))
        still_open = []
        for x0, x1 in runs:
            if x1 - x0 < 2:
                continue
            joined = None
            for line in open_lines:
                lx, ly, direction = line["end"]
                if ly == y - spacing and x0 - spacing <= lx <= x1 + spacing:
                    joined = line
                    break
            if joined:
                open_lines.remove(joined)
                direction = -joined["end"][2]
                a, b = (x0, x1) if direction > 0 else (x1, x0)
                joined["pts"] += [(a, y), (b, y)]
                joined["end"] = (b, y, direction)
                still_open.append(joined)
            else:
                still_open.append({"pts": [(x0, y), (x1, y)], "end": (x1, y, 1)})
        out += [l["pts"] for l in open_lines]
        open_lines = still_open
    out += [l["pts"] for l in open_lines]
    return out


def trace_picture(path, crop=None, max_side=420, colours=6, seed=1, scribble_gap=3):
    """Return {'size': (w, h), 'strokes': [...]} where each stroke is
    {'points': [(x, y), ...], 'colour': (r, g, b), 'width': float, 'kind': 'line' | 'fill'}.
    crop is (left, top, right, bottom) as fractions of the picture; fills come before lines in the list."""
    im = read_image(path).convert("RGB")
    if crop:
        W, H = im.size
        im = im.crop((int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H)))
    s = max_side / max(im.size)
    im = im.resize((max(8, round(im.width * s)), max(8, round(im.height * s))), Image.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    lum = a.sum(2)
    paper = np.median(a[lum >= np.percentile(lum, 80)], axis=0)             # the colour of the blank page in this photo
    far = np.sqrt(((a - paper) ** 2).sum(2))
    ink = (far > 58) | (a.max(2) < 0.42 * paper.max())
    ink = _drop_small(ink, 10)
    rng = np.random.default_rng(seed)
    ys, xs = np.nonzero(ink)
    if len(ys) < 20:
        return {"size": im.size, "strokes": []}
    pix = a[ys, xs]
    sample = pix[rng.choice(len(pix), size=min(len(pix), 12000), replace=False)]
    k = max(2, min(colours, len(np.unique(sample, axis=0))))
    centres = _kmeans(sample, k, rng)
    lab = ((pix[:, None, :] - centres[None, :, :]) ** 2).sum(-1).argmin(1)
    fills, lines = [], []
    for c in range(k):
        mask = np.zeros(ink.shape, bool)
        sel = lab == c
        mask[ys[sel], xs[sel]] = True
        mask = _drop_small(mask, 10)
        if mask.sum() < 25:
            continue
        col = tuple(int(v) for v in np.clip(centres[c], 0, 255))
        core = _erode(mask, 3)
        fill_area = _dilate(core, 3) & mask
        thin = mask & ~fill_area
        for pts in _scribble(fill_area, scribble_gap):
            if len(pts) >= 2:
                fills.append({"points": pts, "colour": col, "width": 3.0, "kind": "fill"})
        thin = _drop_small(thin, 8)
        if thin.any():
            for pts in _walk_paths(_skeleton(thin)):
                pts = _simplify(pts, 1.1)
                if len(pts) >= 2 and sum(np.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)) >= 6:
                    lines.append({"points": pts, "colour": col, "width": 2.6, "kind": "line"})
    w, h = im.size
    edge = 5                                    # marks hugging the crop's border are the table or the page edge, not the drawing
    def inside(st):
        return any(edge <= x < w - edge and edge <= y < h - edge for x, y in st["points"])
    return {"size": im.size, "strokes": [st for st in fills + lines if inside(st)]}

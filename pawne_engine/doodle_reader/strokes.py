# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Lines that join things. A drawn graph is often letters or shapes joined by lines and arrows with no closed shape around any of them, which the
place finder cannot see. This finds the long straight runs of ink (generic arithmetic: ink that survives an opening by a line of fixed length in
four directions), treats each connected set of such runs as one stroke, and links the two marks (a place, a word or a single letter) that stand at
the stroke's two ends. Arrow heads and direction are not read. Only numpy is used.
"""
from __future__ import annotations
import numpy as np
from .pixels import label, dilate

DIRECTIONS = [(0, 1), (1, 0), (1, 1), (1, -1)]


def _shift(m, dy, dx):
    """m moved by (dy, dx) with False filled in."""
    out = np.zeros_like(m)
    H, W = m.shape
    ys, ye = max(0, dy), min(H, H + dy); xs, xe = max(0, dx), min(W, W + dx)
    out[ys:ye, xs:xe] = m[ys - dy:ye - dy, xs - dx:xe - dx]
    return out


def line_runs(ink, length):
    """Ink pixels that lie on a straight run at least `length` pixels long in one of four directions (horizontal, vertical, two diagonals)."""
    out = np.zeros_like(ink)
    for dy, dx in DIRECTIONS:
        e = ink.copy()
        for k in range(1, length):
            e &= _shift(ink, -dy * k, -dx * k)                 # a pixel survives if the next length-1 pixels along the direction are all ink
        grown = e.copy()
        for k in range(1, length):
            grown |= _shift(e, dy * k, dx * k)
        out |= grown
    return out


def _endpoints(ys, xs):
    pts = np.stack([xs, ys], 1).astype(float)
    c = pts - pts.mean(0)
    w, v = np.linalg.eigh(np.cov(c.T)) if len(pts) > 2 else (None, np.eye(2))
    t = c @ v[:, -1]
    return pts[int(t.argmin())], pts[int(t.argmax())]


def _distance_to_box(p, box):
    dx = max(box[0] - p[0], 0, p[0] - box[2]); dy = max(box[1] - p[1], 0, p[1] - box[3])
    return float(np.hypot(dx, dy))


def find_stroke_links(ink, shape, places, writing, keep_regions, bg_labels, length=None, reach=None):
    """Returns (letter_marks, links). letter_marks: single letters found once the lines are taken away, each {"box","cx","cy","letters":1}.
    links: list of dicts {"a": mark key, "b": mark key, "length": pixels}; a key is ("place", region), ("writing", index) or ("letter", index)."""
    H, W = shape
    length = length or max(14, int(0.05 * max(H, W)))
    reach = reach or 0.04 * max(H, W)
    wall = np.zeros_like(ink)
    for p in places:
        wall |= dilate(bg_labels == p["region"], 6) & ~(bg_labels == p["region"])             # a place's own wall is not a stroke
    runs = line_runs(ink & ~wall, length)
    runs_lab, n_runs = label(runs, 8)
    # single letters: what is left of the ink when the strokes are taken away
    rest = ink & ~dilate(runs, 1) & ~wall
    lab, n = label(rest, 8)
    letters = []
    in_words = np.zeros(ink.shape, bool)
    for g in writing:
        x0, y0, x1, y1 = g["box"]; in_words[y0:y1 + 1, x0:x1 + 1] = True
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
        if 0.012 * H <= h <= 0.07 * H and w <= 0.07 * W and len(ys) >= 6:
            cx, cy = float(xs.mean()), float(ys.mean())
            if not in_words[int(cy), int(cx)]:
                letters.append({"box": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())], "cx": cx, "cy": cy, "letters": 1})
    marks = [(("place", p["region"]), p["box"]) for p in places] + [(("writing", k), g["box"]) for k, g in enumerate(writing)] + \
            [(("letter", k), m["box"]) for k, m in enumerate(letters)]
    links, seen = [], set()
    for s in range(1, n_runs + 1):
        ys, xs = np.nonzero(runs_lab == s)
        if len(ys) < length:
            continue
        ends = _endpoints(ys, xs)
        hit = []
        for e in ends:
            best, d = None, reach
            for key, box in marks:
                dd = _distance_to_box(e, box)
                if dd < d:
                    best, d = key, dd
            hit.append(best)
        if hit[0] is not None and hit[1] is not None and hit[0] != hit[1] and (hit[0], hit[1]) not in seen and (hit[1], hit[0]) not in seen:
            seen.add((hit[0], hit[1])); links.append({"a": hit[0], "b": hit[1], "length": int(len(ys))})
    return letters, links

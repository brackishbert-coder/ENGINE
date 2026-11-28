# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Read a page of art as characters, parts and relationships.

A photograph of a marker drawing goes in. What comes out is not strokes along the ink but a small world:

    parts          one per patch of one colour that hangs together (a fish's body, its tail, its eye, the bowl's wall)
    characters     parts that hang together as one thing (the fish, the bowl, a balloon, the animal)
    relations      which parts touch, which sit inside which, which stand above which

Every number is measured from the picture, nothing is named by hand. A part is either a fill (a solid patch, kept as a
polygon) or a line (a thin mark, kept as a path along its middle). Dark ink is kept as ink: its own kind of part.
Only numpy and Pillow are used.
"""
from __future__ import annotations
import colorsys
import numpy as np
from PIL import Image, ImageFilter

from ..readers.formats import read_image
from ..ingest.trace import _components, _dilate, _erode, _skeleton, _walk_paths, _simplify

COLOUR_WORDS = [(0, "red"), (20, "orange"), (50, "yellow"), (70, "lime"), (105, "green"), (185, "teal"), (215, "blue"),
                (260, "purple"), (300, "pink"), (345, "red")]


def colour_word(rgb):
    r, g, b = [v / 255.0 for v in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if v < 0.28:
        return "black"
    if s < 0.16:
        return "grey" if v < 0.85 else "white"
    deg = h * 360.0
    word = "red"
    for d, w in COLOUR_WORDS:
        if deg >= d:
            word = w
    return word


def _blur(x, r, passes=3):
    """Box blur by running sums, repeated: close to a Gaussian, and only numpy."""
    out = x.astype(np.float64)
    for _ in range(passes):
        for axis in (0, 1):
            c = np.cumsum(np.pad(out, [(r + 1, r) if i == axis else (0, 0) for i in range(out.ndim)], mode="edge"), axis=axis)
            hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis); lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
            out = (hi - lo) / (2 * r + 1)
    return out


def _paper_light(a, light0):
    """The paper's own light, wherever it lies, from the paper pixels around: so a big patch of marker is not mistaken for paper."""
    lum = a.mean(2); sat = (a.max(2) - a.min(2)) / np.maximum(a.max(2), 1e-3)
    ref = np.percentile(lum, 90)
    m = ((sat < 0.10) & (lum > 0.72 * ref)).astype(np.float64)
    r = max(8, int(0.07 * max(a.shape[:2])))
    den = _blur(m, r); num = _blur(a * m[..., None], r)
    est = num / np.maximum(den[..., None], 1e-6)
    return np.maximum(np.where((den > 0.04)[..., None], est, light0), light0)              # the brighter of the two: paper, never a patch of marker or a pale line


def _is_ink(rgb):
    """Black or near-black marker: dark, or dark and not very coloured."""
    h, s_, v = colorsys.rgb_to_hsv(*[c / 255.0 for c in rgb])
    return v < 0.30 or (v < 0.45 and s_ < 0.45)


def _paper_box(a):
    """The sheet of paper inside the photograph: the biggest pale, colourless region. Returns (x0, y0, x1, y1)."""
    h, w = a.shape[:2]; s = 6
    small = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((max(4, w // s), max(4, h // s)), Image.BILINEAR), float) / 255
    lum = small.mean(2); sat = (small.max(2) - small.min(2)) / np.maximum(small.max(2), 1e-3)
    cand = (lum > 0.55 * lum.max()) & (sat < 0.24)
    cand = _erode(_dilate(cand, 3), 3)
    labels, n = _components(cand)
    if n == 0:
        return (0, 0, w, h)
    sizes = np.bincount(labels.ravel())[1:]; keep = labels == (1 + int(np.argmax(sizes)))
    rows = keep.mean(1); cols = keep.mean(0)
    ys = np.nonzero(rows > 0.12 * rows.max())[0]; xs = np.nonzero(cols > 0.12 * cols.max())[0]
    return (int(xs[0] * s), int(ys[0] * s), int(min(w, (xs[-1] + 1) * s)), int(min(h, (ys[-1] + 1) * s)))


def _contour(mask):
    """The outer edge of one region, as a closed list of (x, y): the cracks between its pixels and the background, chained."""
    p = np.pad(mask, 1)
    c = p[1:-1, 1:-1]
    top = c & ~p[:-2, 1:-1]; right = c & ~p[1:-1, 2:]; bottom = c & ~p[2:, 1:-1]; left = c & ~p[1:-1, :-2]
    nxt = {}
    for (m, fn) in ((top, lambda x, y: ((x, y), (x + 1, y))), (right, lambda x, y: ((x + 1, y), (x + 1, y + 1))),
                    (bottom, lambda x, y: ((x + 1, y + 1), (x, y + 1))), (left, lambda x, y: ((x, y + 1), (x, y)))):
        ys, xs = np.nonzero(m)
        for y, x in zip(ys.tolist(), xs.tolist()):
            s0, e0 = fn(x, y); nxt.setdefault(s0, []).append(e0)
    if not nxt:
        return []
    ys, xs = np.nonzero(mask); y0 = int(ys.min()); x0 = int(xs[ys == y0].min())
    start = (x0, y0); out = [start]; cur = start
    for _ in range(len(nxt) * 4 + 8):
        outs = nxt.get(cur)
        if not outs:
            break
        cur = outs.pop(0) if len(outs) == 1 else outs.pop(0)
        if cur == start:
            break
        out.append(cur)
    return out


def _kmeans_labels(pix, k, rng, iterations=10):
    centres = pix[rng.choice(len(pix), size=k, replace=False)].astype(float)
    for _ in range(iterations):
        d = ((pix[:, None, :] - centres[None, :, :]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            m = lab == j
            if m.any():
                centres[j] = pix[m].mean(0)
    return centres


def _merge_close(centres, gap):
    """Colours nearer than gap are one colour: a flat marker patch is not cut in two because k-means had a spare centre."""
    out = []
    for c in centres:
        for j, o in enumerate(out):
            if np.linalg.norm(c - o) < gap:
                break
        else:
            out.append(c)
    return np.array(out)


def _majority(labmap, k, fg, r=2):
    """Each coloured pixel takes the colour most common around it, so the blur at an edge does not become its own patch."""
    H, W = labmap.shape; best = np.full((H, W), -1.0); out = labmap.copy()
    for c in range(k):
        m = (labmap == c).astype(np.float32); p = np.pad(m, r + 1).cumsum(0).cumsum(1)
        n = 2 * r + 1
        box = p[n + 1:, n + 1:][:H, :W] - p[:H, n + 1:][:H, :W] - p[n + 1:, :W][:H, :W] + p[:H, :W]
        better = box > best; best = np.where(better, box, best); out = np.where(better, c, out)
    return np.where(fg, out, -1)


def describe(mask, polygon=None):
    """What kind of shape a patch is, as numbers: size along and across its long axis, which way it points, which end is heavier,
    how much of its hull it fills, how ragged its edge is, and (for a ring) how much of the circle is there."""
    ys, xs = np.nonzero(mask); x = xs.astype(float); y = ys.astype(float)
    cx, cy = x.mean(), y.mean(); dx, dy = x - cx, y - cy
    cov = np.array([[(dx * dx).mean(), (dx * dy).mean()], [(dx * dy).mean(), (dy * dy).mean()]])
    w, v = np.linalg.eigh(cov); major = v[:, 1]; ang = float(np.arctan2(major[1], major[0]))
    u = dx * major[0] + dy * major[1]; t = -dx * major[1] + dy * major[0]
    sd_u, sd_t = float(np.sqrt(max(w[1], 1e-6))), float(np.sqrt(max(w[0], 1e-6)))
    skew = float((u ** 3).mean() / (sd_u ** 3 + 1e-9))
    bend = float(np.polyfit(u / (sd_u + 1e-9), t, 2)[0]) if len(u) > 8 else 0.0               # across-distance as a curve along the long axis
    r = np.hypot(dx, dy); rr = float(r.std() / (r.mean() + 1e-9))
    th = np.arctan2(dy, dx); occupied = np.zeros(24, bool); occupied[((th + np.pi) / (2 * np.pi) * 24).astype(int) % 24] = True
    n_pts = len(xs); hull = None; solid = 1.0; rough = 1.0
    if polygon and len(polygon) >= 4:
        P = np.asarray(polygon, float)
        per = float(np.hypot(*np.diff(np.vstack([P, P[:1]]), axis=0).T).sum())
        rough = per * per / (4 * np.pi * max(1.0, float(n_pts)))
        solid = float(n_pts / max(1.0, _hull_area(P)))
    return {"major": 2.0 * sd_u * (1.0 if sd_t < 0.6 * sd_u or True else 1.0), "minor": 2.0 * sd_t, "length": float(2 * np.sqrt(3) * sd_u), "angle": ang, "skew": skew, "bend": bend,
            "ringness": float(rr), "arc": float(occupied.mean()), "radius": float(r.mean()), "occupied": [bool(b) for b in occupied], "rect": float(n_pts / max(1.0, float((u.max() - u.min() + 1) * (t.max() - t.min() + 1)))), "roughness": float(rough), "solidity": min(1.0, float(solid)), "elong": float(sd_u / sd_t)}


def _hull_area(P):
    pts = sorted(map(tuple, P.tolist()))
    def half(ps):
        h = []
        for q in ps:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h
    lo = half(pts); up = half(pts[::-1]); hull = np.array(lo[:-1] + up[:-1])
    if len(hull) < 3:
        return 1.0
    return 0.5 * abs(float(np.dot(hull[:, 0], np.roll(hull[:, 1], -1)) - np.dot(hull[:, 1], np.roll(hull[:, 0], -1))))


def _symmetry(mask):
    ys, xs = np.nonzero(mask)
    sub = mask[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    f = sub[:, ::-1]
    u = (sub | f).sum()
    return float((sub & f).sum() / u) if u else 0.0


def read_page(path, seed=1, side=560, k=9, min_part=45, need=0):
    """One picture into {'size', 'parts', 'characters', 'relations', 'palette'}.
    need: how many characters the caller must have. A picture with fewer is read again more finely, and if it still has fewer each part becomes a character."""
    art = _read_page(path, seed, side, k, min_part)
    if need and len(art["characters"]) < need:
        art = _read_page(path, seed, int(side * 1.9), k, max(3, min_part // 8))
    if need and len(art["characters"]) < need:
        art = split_characters(art)
    return art


def split_characters(art):
    """Each part its own character (for a picture that reads as too few characters)."""
    chars = []
    for p in art["parts"]:
        col = tuple(int(v) for v in p["colour"]); w = max(1, p["bbox"][2] - p["bbox"][0]) if len(p["bbox"]) == 4 else 1; h = max(1, p["bbox"][3] - p["bbox"][1]) if len(p["bbox"]) == 4 else 1
        chars.append({"id": len(chars), "key": len(chars), "parts": [p["id"]], "area": p["area"], "centroid": p["centroid"], "bbox": p["bbox"], "main": col, "colours": [col], "symmetry": 0.0,
                      "form": "wide" if w > 1.3 * h else ("tall" if h > 1.3 * w else "round"), "name": f"{colour_word(col)} {'wide' if w > 1.3 * h else ('tall' if h > 1.3 * w else 'round')}"})
        p["char"] = chars[-1]["id"]
    art = dict(art); art["characters"] = chars
    return art


def _read_page(path, seed=1, side=560, k=9, min_part=45):
    im = read_image(path).convert("RGB"); sc = side / max(im.size)
    if sc < 1:
        im = im.resize((max(8, round(im.width * sc)), max(8, round(im.height * sc))), Image.LANCZOS)
    a = np.asarray(im, float) / 255.0; H, W = a.shape[:2]
    light = np.asarray(im.filter(ImageFilter.MaxFilter(23)).filter(ImageFilter.GaussianBlur(14)), float) / 255.0
    light = _paper_light(a, light)
    flat = np.clip(a / np.maximum(light, 1 / 255.0), 0, 1.15)
    lum = flat.mean(2); chroma = flat.max(2) - flat.min(2)
    fg = (lum < 0.80) | ((chroma > 0.10) & (lum < 0.98))
    x0, y0, x1, y1 = _paper_box(a)
    ix = int(0.035 * (x1 - x0)); iy = int(0.025 * (y1 - y0))
    box = np.zeros_like(fg); box[y0 + iy: y1 - iy, x0 + ix: x1 - ix] = True
    bw_ = int(0.12 * (x1 - x0)); band = np.zeros_like(fg); band[:, x0: x0 + bw_] = True; band[:, x1 - bw_: x1] = True
    bl, bn = _components(fg & band)
    if bn >= 6:
        sz = np.bincount(bl.ravel())[1:]
        if np.median(sz) < 0.0015 * fg.size and (sz < 0.004 * fg.size).sum() >= 6:                   # a spiral binding: a row of small rings along an edge
            cut = int(0.095 * (x1 - x0)); box[:, x0: x0 + cut] = False; box[:, x1 - cut: x1] = False
    fg &= box
    fg = _erode(_dilate(fg, 1), 1) | (fg & _erode(fg, 1))                    # close pin-holes, keep thin lines
    rng = np.random.default_rng(seed)
    ys, xs = np.nonzero(fg)
    if len(ys) < 200:
        return {"size": (W, H), "parts": [], "characters": [], "relations": [], "palette": []}
    feat = flat[ys, xs]
    pick = rng.choice(len(feat), size=min(len(feat), 30000), replace=False)
    centres = _merge_close(_kmeans_labels(feat[pick], k, rng), 0.10)
    k = len(centres)
    lab_all = ((feat[:, None, :] - centres[None, :, :]) ** 2).sum(-1).argmin(1)
    labmap = np.full((H, W), -1, np.int32); labmap[ys, xs] = lab_all
    labmap = _majority(labmap, k, fg)
    # parts: connected patches of one colour
    parts = []; plabel = np.zeros((H, W), np.int32)
    for c in range(k):
        m = labmap == c
        if m.sum() < min_part:
            continue
        lab, n = _components(m)
        for j in range(1, n + 1):
            pm = lab == j; area = int(pm.sum())
            if area < min_part:
                continue
            col = tuple(int(round(v * 255)) for v in np.clip(flat[pm].mean(0), 0, 1))
            yy, xx = np.nonzero(pm)
            thick = _erode(pm, 2).sum() > 0.22 * area
            parts.append({"id": len(parts), "mask": pm, "area": area, "colour": col, "word": colour_word(col),
                          "bbox": (int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())),
                          "centroid": (float(xx.mean()), float(yy.mean())), "kind": "fill" if thick else "line",
                          "ink": _is_ink(col)})
    for p in parts:
        p["char"] = -1
    # geometry of every part: polygon for fills, paths for lines
    for p in parts:
        if p["kind"] == "fill":
            poly = _contour(p["mask"])
            p["polygon"] = [(float(x), float(y)) for x, y in _simplify(poly, 1.4)] if len(poly) > 6 else []
            if len(p["polygon"]) < 3:
                p["kind"] = "line"
        if p["kind"] == "line":
            sk = _skeleton(p["mask"]); paths = _walk_paths(sk) if sk.any() else []
            p["paths"] = [[(float(x), float(y)) for x, y in _simplify(q, 1.6)] for q in paths if len(q) >= 3]
            if not p["paths"]:
                p["paths"] = []
    parts = [p for p in parts if (p["kind"] == "fill" and p.get("polygon")) or (p["kind"] == "line" and p.get("paths"))]
    for p in parts:
        p["shape"] = describe(p["mask"], p.get("polygon"))
    remap = {p["id"]: i for i, p in enumerate(parts)}
    for p in parts:
        p["id"] = remap[p["id"]]
    # relations between parts
    n = len(parts); lab2 = np.zeros((H, W), np.int32)
    for p in parts:
        lab2[p["mask"]] = p["id"] + 1
    touch = {}
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            if (dy, dx) <= (0, 0):
                continue
            A = lab2[max(0, dy): H + min(0, dy), max(0, dx): W + min(0, dx)]
            B = lab2[max(0, -dy): H + min(0, -dy), max(0, -dx): W + min(0, -dx)]
            m = (A > 0) & (B > 0) & (A != B)
            if m.any():
                a_, b_ = A[m] - 1, B[m] - 1
                key = np.minimum(a_, b_).astype(np.int64) * 100000 + np.maximum(a_, b_)
                u, cnt = np.unique(key, return_counts=True)
                for kk, cc in zip(u.tolist(), cnt.tolist()):
                    touch[(kk // 100000, kk % 100000)] = touch.get((kk // 100000, kk % 100000), 0) + cc
    # characters: every big solid patch, and every long line (a bowl's wall), starts one; what is left joins what it touches
    total = sum(p["area"] for p in parts) or 1; span = 0.30 * max(W, H) * 0.7
    seeds = []
    for p in parts:
        ext = max(p["bbox"][2] - p["bbox"][0], p["bbox"][3] - p["bbox"][1])
        if (p["kind"] == "fill" and not p["ink"] and p["area"] >= 0.012 * total) or (p["kind"] == "line" and not p["ink"] and ext >= span):
            seeds.append(p["id"])
    if not seeds and parts:
        seeds = [max(parts, key=lambda q: q["area"])["id"]]
    for sid in seeds:
        parts[sid]["char"] = sid
    nbr = {i: {} for i in range(n)}
    for (i, j), cnt in touch.items():
        if cnt >= 6:
            nbr[i][j] = cnt; nbr[j][i] = cnt
    changed = True
    while changed:
        changed = False
        for p in sorted(parts, key=lambda q: -q["area"]):
            if p["char"] >= 0:
                continue
            votes = {}
            for j, w_ in nbr[p["id"]].items():
                if parts[j]["char"] >= 0:
                    votes[parts[j]["char"]] = votes.get(parts[j]["char"], 0) + w_
            if votes:
                p["char"] = max(votes, key=votes.get); changed = True
    for p in parts:
        if p["char"] < 0:
            cx, cy = p["centroid"]
            p["char"] = min(seeds, key=lambda sid: (parts[sid]["centroid"][0] - cx) ** 2 + (parts[sid]["centroid"][1] - cy) ** 2)
    rel = []
    for (i, j), cnt in sorted(touch.items()):
        if cnt >= 6:
            rel.append({"a": i, "b": j, "kind": "touch", "weight": round(float(cnt), 1)})
    for i, p in enumerate(parts):
        bi = p["bbox"]
        for j, q in enumerate(parts):
            if i == j or q["area"] <= p["area"]:
                continue
            bj = q["bbox"]
            if bi[0] >= bj[0] and bi[1] >= bj[1] and bi[2] <= bj[2] and bi[3] <= bj[3] and not p["ink"] and q["area"] > 2.2 * p["area"]:
                rel.append({"a": i, "b": j, "kind": "inside", "weight": round(p["area"] / q["area"], 3)})
    for i, p in enumerate(parts):
        for j, q in enumerate(parts):
            if i == j or p["char"] == q["char"] or p["ink"] or q["ink"]:
                continue
            ov = min(p["bbox"][2], q["bbox"][2]) - max(p["bbox"][0], q["bbox"][0])
            if ov > 0.4 * min(p["bbox"][2] - p["bbox"][0], q["bbox"][2] - q["bbox"][0]) and p["bbox"][3] <= q["bbox"][1] + 4:
                rel.append({"a": i, "b": j, "kind": "above", "weight": round(float(q["bbox"][1] - p["bbox"][3]), 1)})
    # characters
    chars = []
    for cid in sorted({p["char"] for p in parts}):
        ps = [p for p in parts if p["char"] == cid]
        area = sum(p["area"] for p in ps)
        if area < 3 * min_part:
            continue
        xs_ = [p["bbox"][0] for p in ps] + [p["bbox"][2] for p in ps]; ys_ = [p["bbox"][1] for p in ps] + [p["bbox"][3] for p in ps]
        cx = sum(p["centroid"][0] * p["area"] for p in ps) / area; cy = sum(p["centroid"][1] * p["area"] for p in ps) / area
        solid = [p for p in ps if not p["ink"]] or ps
        main = max(solid, key=lambda p: p["area"])
        cm = np.zeros((H, W), bool)
        for p in ps:
            cm |= p["mask"]
        bw = max(xs_) - min(xs_); bh = max(ys_) - min(ys_)
        form = "round" if 0.75 < bw / max(1, bh) < 1.33 else ("tall" if bh > bw else "wide")
        chars.append({"id": len(chars), "key": cid, "parts": [p["id"] for p in ps], "area": area, "centroid": (cx, cy),
                      "bbox": (min(xs_), min(ys_), max(xs_), max(ys_)), "main": main["colour"],
                      "colours": sorted({p["word"] for p in solid}, key=lambda w: -sum(p["area"] for p in solid if p["word"] == w)),
                      "symmetry": round(_symmetry(cm), 3), "form": form, "name": f"{main['word']} {form}"})
    keep = {c["key"]: c["id"] for c in chars}
    for p in parts:
        p["char"] = keep.get(p["char"], -1)
    parts = [p for p in parts if p["char"] >= 0]
    remap = {p["id"]: i for i, p in enumerate(parts)}
    for p in parts:
        p["id"] = remap[p["id"]]
    for c in chars:
        c["parts"] = [remap[i] for i in c["parts"] if i in remap]
    rel = [{**r, "a": remap[r["a"]], "b": remap[r["b"]]} for r in rel if r["a"] in remap and r["b"] in remap]
    for p in parts:
        p.pop("mask", None)
    pal = sorted({p["colour"] for p in parts if not p["ink"]}, key=lambda c: -colorsys.rgb_to_hsv(*[v / 255 for v in c])[1])[:6]
    return {"size": (W, H), "parts": parts, "characters": chars, "relations": rel, "palette": pal}

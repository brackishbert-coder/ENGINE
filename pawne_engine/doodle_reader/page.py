# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Find the sheet of paper in a photograph and separate the ink from the paper."""
from __future__ import annotations
import numpy as np
from PIL import Image

from ..readers.formats import read_image
from .pixels import label, maxfilter, boxblur, erode, dilate


def _otsu(values):
    hist, edges = np.histogram(values, bins=64)
    mids = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist); w1 = w0[-1] - w0
    m0 = np.cumsum(hist * mids) / np.maximum(w0, 1)
    m1 = (np.sum(hist * mids) - np.cumsum(hist * mids)) / np.maximum(w1, 1)
    between = w0 * w1 * (m0 - m1) ** 2
    return float(mids[int(np.argmax(between))])


def _paper_estimate(af, radius_px=22, step=4):
    """The colour of blank paper under the drawing: look past ink by taking the brightest nearby colour, then smooth.
    Computed on a shrunken copy for speed and brought back to full size."""
    h, w = af.shape[:2]
    hh, ww = (h + step - 1) // step, (w + step - 1) // step
    pad = np.pad(af, ((0, hh * step - h), (0, ww * step - w), (0, 0)), mode="edge")
    small = pad.reshape(hh, step, ww, step, 3).mean((1, 3))
    r = max(2, radius_px // step)
    est = boxblur(maxfilter(small, r), r * 2)
    big = np.repeat(np.repeat(est, step, 0), step, 1)[:h, :w]
    return big.astype(np.float32)


def _hull_mask(xs, ys, shape):
    """Filled convex hull of a set of points (monotone chain), as a boolean image of `shape`."""
    from PIL import ImageDraw
    pts = sorted(set(zip(xs.tolist(), ys.tolist())))
    def half(points):
        h = []
        for p in points:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    hull = half(pts)[:-1] + half(pts[::-1])[:-1]
    im = Image.new("L", (shape[1], shape[0]), 0); ImageDraw.Draw(im).polygon(hull, fill=255)
    return np.asarray(im) > 0


def load_page(path, max_side=760, find_sheet=True):
    """Returns (rgb uint8 array of the sheet, info). The sheet is the largest area of bright paper (drawn ink looked past);
    if none stands out, the whole picture."""
    im = read_image(path).convert("RGB")
    s = max_side / max(im.size)
    if s < 1:
        im = im.resize((max(8, round(im.width * s)), max(8, round(im.height * s))), Image.LANCZOS)
    a = np.asarray(im)
    info = {"picture": list(im.size), "sheet_found": False, "crop": [0, 0, im.width, im.height]}
    if not find_sheet:
        return a, info
    est = _paper_estimate(a.astype(np.float32)); paper = est.mean(2)
    t = _otsu(paper[::2, ::2].ravel())
    bright = erode(paper > t, 3)
    lab, n = label(bright, 8)
    if n:
        sizes = np.bincount(lab.ravel(), minlength=n + 1); sizes[0] = 0
        k = int(np.argmax(sizes))
        if sizes[k] > 0.25 * paper.size:
            ys, xs = np.nonzero(lab == k)
            inset = int(0.015 * max(im.size))
            x0, x1, y0, y1 = xs.min() + inset, xs.max() - inset, ys.min() + inset, ys.max() - inset
            if x1 - x0 > 50 and y1 - y0 > 50:
                info.update(sheet_found=True, crop=[int(x0), int(y0), int(x1), int(y1)])
                sm = np.stack([boxblur(a[..., c], 2) for c in range(3)], 2)
                sat = (sm.max(2) - sm.min(2)) / np.maximum(sm.max(2), 1.0)
                vivid = dilate(erode(sat > 0.38, 6), 6); vivid = erode(dilate(vivid, 7), 7)                                   # coloured paper is far more saturated than what it lies on
                l2, n2 = label(vivid, 8); sz = np.bincount(l2.ravel(), minlength=n2 + 1); sz[0] = 0
                solid = np.ones(lab.shape, bool)
                if n2 and sz.max() >= 0.15 * lab.size:                                    # (white paper has no such colour: then the crop is used as it is)
                    ys2, xs2 = np.nonzero(l2 == int(sz.argmax()))
                    solid = _hull_mask(xs2, ys2, lab.shape)                               # a sheet is convex, so its hull holds the writing the colour test misses
                info["paper_mask"] = np.ascontiguousarray(erode(solid, 4)[y0:y1, x0:x1])
                a = a[y0:y1, x0:x1]
    return np.ascontiguousarray(a), info


def ink_mask(a, contrast=52, min_speck=10):
    """Ink is what is far from the local colour of the paper. Returns (ink bool array, paper colour array)."""
    af = a.astype(np.float32)
    paper = _paper_estimate(af)
    far = np.sqrt(((af - paper) ** 2).sum(2))
    ink = far > contrast
    lab, n = label(ink, 8)
    if n:
        sizes = np.bincount(lab.ravel(), minlength=n + 1)
        keep = sizes >= min_speck; keep[0] = False
        ink = keep[lab]
    return ink, paper

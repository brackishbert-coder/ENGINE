# HIGH-LEVEL, OUT-OF-SYSTEM WORK
# RESULT (2026-11-25): DOES NOT WORK. Shape-matching handwriting against bundled fonts gave noise on the clearest page (e.g. "RHo-wH-f)=5").
# Confidence scores did not separate good readings from bad. Reading letters needs a small learned model, which needs generic handwriting data the engine does not have.
"""Read single letters by shape. Each letter-sized ink piece is shrunk to a small grid and compared with the same grid
made from letters drawn in the engine's bundled fonts. No training, no handwriting data of anyone's: only the fonts.
Confidence is reported so a bad reading can be thrown away."""
from __future__ import annotations
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from pawne_engine.doodle_reader.pixels import boxblur

CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789#.:=/()-+"
GRID = 14
_FONT_DIR = Path(__file__).resolve().parent.parent / "fonts"
_bank = None


def _normalise(mask):
    """Crop a boolean mask to its ink, then shrink to GRID x GRID inside a square, blurred a little. Returns (vector, aspect)."""
    ys, xs = np.nonzero(mask)
    if len(ys) < 4:
        return None, None
    crop = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = crop.shape
    side = max(h, w)
    sq = np.zeros((side, side), np.float32)
    oy, ox = (side - h) // 2, (side - w) // 2
    sq[oy:oy + h, ox:ox + w] = crop
    im = Image.fromarray((sq * 255).astype(np.uint8)).resize((GRID, GRID), Image.BILINEAR)
    v = boxblur(np.asarray(im, np.float32) / 255.0, 1).ravel()
    v = v - v.mean()
    n = np.linalg.norm(v)
    return (v / n if n > 1e-6 else None), w / h


def _build():
    global _bank
    if _bank is not None:
        return _bank
    vecs, aspects, chars = [], [], []
    for name, bold in (("DejaVuSans.ttf", False), ("DejaVuSansMono.ttf", False), ("DejaVuSansMono-Bold.ttf", True)):
        path = _FONT_DIR / name
        if not path.exists():
            continue
        font = ImageFont.truetype(str(path), 64)
        for ch in CHARS:
            im = Image.new("L", (110, 110), 0)
            ImageDraw.Draw(im).text((20, 10), ch, font=font, fill=255)
            m = np.asarray(im) > 110
            # thicken a little: marker strokes are wide compared with a font's
            p = np.pad(m, 1)
            m = m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
            v, asp = _normalise(m)
            if v is not None:
                vecs.append(v); aspects.append(asp); chars.append(ch)
    _bank = (np.array(vecs), np.array(aspects), chars)
    return _bank


def read_letter(mask):
    """Returns (character, confidence 0..1) for a boolean mask of one ink piece."""
    vecs, aspects, chars = _build()
    v, asp = _normalise(mask)
    if v is None:
        return "?", 0.0
    score = vecs @ v
    score = score - 0.35 * np.abs(np.log((asp + 0.05) / (aspects + 0.05)))      # a letter's width to height must be about right
    k = int(np.argmax(score))
    return chars[k], float(max(0.0, min(1.0, score[k])))


def read_group(ink_labels, group, h_ref=None):
    """Read one writing group left to right. Returns (text, mean confidence)."""
    pieces = sorted(group["pieces"], key=lambda p: np.nonzero(ink_labels == p)[1].min() if False else 0)
    x0, y0, x1, y1 = group["box"]
    sub = ink_labels[y0:y1 + 1, x0:x1 + 1]
    items = []
    for p in group["pieces"]:
        m = sub == p
        ys, xs = np.nonzero(m)
        if len(xs):
            items.append((xs.min(), xs.max(), m))
    items.sort(key=lambda t: t[0])
    text, conf, last_x1 = [], [], None
    height = max(1, y1 - y0 + 1)
    for a, b, m in items:
        if last_x1 is not None and a - last_x1 > 0.55 * height:
            text.append(" ")
        ch, c = read_letter(m)
        text.append(ch); conf.append(c)
        last_x1 = max(b, last_x1 or b)
    return "".join(text), (float(np.mean(conf)) if conf else 0.0)

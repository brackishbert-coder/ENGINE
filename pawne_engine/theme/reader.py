# HIGH-LEVEL, OUT-OF-SYSTEM WORK
from __future__ import annotations
import numpy as np
from PIL import Image

DIALS = ("brightness", "warmth", "busyness", "turbulence", "lean_degrees", "symmetry")


def _load(path_or_image, side=256):
    im = path_or_image if isinstance(path_or_image, Image.Image) else __import__('PIL.ImageOps', fromlist=['x']).exif_transpose(Image.open(path_or_image))
    im = im.convert("RGB"); w, h = im.size
    s = side / max(w, h)
    return np.asarray(im.resize((max(8, int(w * s)), max(8, int(h * s))), Image.BILINEAR), dtype=float) / 255.0


def _palette(a, count=4):
    """The most common colours that are not the paper or background. Colours are grouped in 8 steps per channel."""
    q = (a * 7.999).astype(int).reshape(-1, 3)
    key = q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2]
    n = np.bincount(key, minlength=512)
    order = np.argsort(-n)
    background = order[0]
    out = []
    for k in order[1:]:
        if n[k] < 0.004 * len(key):
            break
        c = np.array([k // 64, (k // 8) % 8, k % 8]) / 7.0
        bc = np.array([background // 64, (background // 8) % 8, background % 8]) / 7.0
        if np.linalg.norm(c - bc) < 0.2 or any(np.linalg.norm(c - np.array(o) / 255) < 0.25 for o in out):
            continue
        out.append(tuple(int(round(x * 255)) for x in c))
        if len(out) == count:
            break
    return out, tuple(int(round(x * 255)) for x in (np.array([background // 64, (background // 8) % 8, background % 8]) / 7.0))


def read_theme(path_or_image) -> dict:
    """One picture into dials (each a plain number you can read) and a palette."""
    a = _load(path_or_image)
    lum = a @ np.array([0.299, 0.587, 0.114])
    palette, background = _palette(a)
    gy, gx = np.gradient(lum)
    mag = np.hypot(gx, gy)
    strong = mag > max(0.04, float(np.percentile(mag, 80)) * 0.5)
    ang2 = 2 * np.arctan2(gy, gx)
    wts = mag * strong
    tot = float(wts.sum()) + 1e-9
    cx, cy = float((wts * np.cos(ang2)).sum() / tot), float((wts * np.sin(ang2)).sum() / tot)
    coherence = float(np.hypot(cx, cy))                                           # 1: everything leans one way; 0: all ways
    lean = (np.degrees(np.arctan2(cy, cx)) / 2 + 90) % 180                      # along the strokes, not across them
    mirror = lum[:, ::-1]
    sym = float(np.corrcoef(lum.ravel(), mirror.ravel())[0, 1]) if lum.std() > 1e-6 else 1.0
    ink = a[strong] if strong.any() else a.reshape(-1, 3)
    return {"palette": palette, "background": background,
            "dials": {"brightness": round(float(lum.mean()), 3), "warmth": round(float((ink[:, 0] - ink[:, 2]).mean()), 3),
                      "busyness": round(float(strong.mean()), 3), "turbulence": round(1 - coherence, 3),
                      "lean_degrees": round(float(lean), 1), "symmetry": round(sym, 3)}}

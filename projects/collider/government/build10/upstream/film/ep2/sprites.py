# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The five walkers, drawn with the Doodle Director's pen, as sprites.pkl.

Restored 2026-11-28. The original sprites.py and its sprites.pkl were not in the package; everything
else of the film was. These drawings were made by reading the finished film itself
(episode/assets/base_episode_24m48s.mp4) frame by frame and matching what is there: a cloud with legs,
a lumpy null check on a stick body, a marble with a glint, a square with an open mouth, and a tapered
bin with its eyes over the rim. They are a reconstruction, not the originals. If the original file
turns up, it replaces this.

What film.py expects, and what this provides:
  sprites.pkl   {(kind, mouth, blink): picture}  kind in KINDS, mouth 0..2, blink 0 or 1
  the picture   the walker standing with its feet 83/100 of the way down (film.py pastes at that point
                and draws the shadow itself), its own colour as the ink, a dark fill
  eyes, mouth, dark, WHITE   the helpers ron_sprites.py imports from here

usage: python3 sprites.py   -> sprites.pkl, sprite_sheet.png
"""
from __future__ import annotations

import math
import pickle
import sys

_here = __import__("pathlib").Path(__file__).resolve()
for _up in _here.parents:                      # the folder that holds doodle_director/, wherever this sits
    if (_up / "doodle_director").is_dir():
        sys.path.insert(0, str(_up)); break
sys.path.insert(0, str(_here.parent))

import doodle_director as dd

from puppets import F, S

KINDS = ["cloud", "nullcheck", "marble", "square", "trash"]
COL = {"cloud": (150, 200, 255), "nullcheck": (255, 225, 90), "marble": (200, 140, 255),
       "square": (110, 255, 120), "trash": (255, 110, 110)}
WHITE = (240, 245, 240)
PUPIL = (18, 20, 24)

CX, CY = 360, 300
GROUND = CY + 30                      # where the feet stand; the crop puts this 83/100 down
BOX = (CX - 100, CY - 120, CX + 100, CY + 60)


def dark(c, k=0.35):
    """The same colour, taken down towards black: the fill under an ink outline."""
    return tuple(max(0, min(255, int(v * k))) for v in c)


# ------------------------------------------------------------------ the parts every walker shares
def eyes(it, x, y, dx, r, blink):
    """Two eyes, `dx` either side of x. Shut, they are a stroke; open, a white round with a pupil."""
    for side in (-1, 1):
        ex = x + side * dx
        if blink:
            it.append(S([(ex - r, y), (ex + r, y)], PUPIL, 1.8))
        else:
            it.append(F(dd.ell(ex, y, r, r, n=18), WHITE))
            it.append(S(dd.ell(ex, y, r, r, n=18), PUPIL, 1.2))
            it.append(F(dd.ell(ex + side * r * 0.18, y + r * 0.12, r * 0.42, r * 0.46, n=12), PUPIL))


def mouth(it, x, y, r, m, c):
    """Three positions, so a mouth can follow its own voice: closed and smiling, open a little, open wide."""
    if m <= 0:
        it.append(S(dd.ell(x, y - r * 0.5, r, r * 0.85, 30, 150, n=14), c, 1.8))
    elif m == 1:
        it.append(F(dd.ell(x, y, r * 0.62, r * 0.42, n=14), dark(c, 0.18)))
        it.append(S(dd.ell(x, y, r * 0.62, r * 0.42, n=14), c, 1.6))
    else:
        it.append(F(dd.ell(x, y, r * 0.80, r * 0.78, n=16), dark(c, 0.18)))
        it.append(S(dd.ell(x, y, r * 0.80, r * 0.78, n=16), c, 1.8))


def _blob(cx, cy, rx, ry, lobes, depth=0.17, turn=0.0, n=120):
    """A closed outline that bulges in `lobes` rounded lumps: the cloud and the null check."""
    out = []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        rr = 1.0 + depth * math.cos(lobes * a + turn)
        out.append((cx + rx * rr * math.cos(a), cy + ry * rr * math.sin(a)))
    return out


def _limb(it, x0, y0, x1, y1, c, w=1.6):
    it.append(S([(x0, y0), (x1, y1)], c, w))


# ------------------------------------------------------------------ the five
def cloud(m, blink):
    c = COL["cloud"]; it = []
    cy = GROUND - 52
    body = _blob(CX, cy, 56, 37, 6, 0.13, 0.4)
    it.append(F(body, dark(c))); it.append(S(body, c, 2.4))
    for side in (-1, 1):                                                   # two thin legs, and arms out to the sides
        _limb(it, CX + side * 15, cy + 30, CX + side * 13, GROUND, c, 1.6)
        _limb(it, CX + side * 46, cy + 2, CX + side * 62, cy + 20, c, 1.4)
    eyes(it, CX, cy - 4, 15, 7, blink)
    mouth(it, CX, cy + 17, 9, m, c)
    return it


def nullcheck(m, blink):
    c = COL["nullcheck"]; it = []
    cy = GROUND - 74
    head = _blob(CX, cy, 31, 26, 7, 0.12, 1.1)
    it.append(F(head, dark(c))); it.append(S(head, c, 2.2))
    _limb(it, CX, cy + 24, CX, GROUND - 24, c, 2.0)                        # the neck and body, one line down
    for side in (-1, 1):
        _limb(it, CX, GROUND - 24, CX + side * 15, GROUND, c, 1.8)         # legs
        _limb(it, CX, GROUND - 46, CX + side * 24, GROUND - 28, c, 1.6)    # arms
    eyes(it, CX, cy - 3, 11, 6, blink)
    mouth(it, CX, cy + 13, 7, m, c)
    return it


def marble(m, blink):
    c = COL["marble"]; it = []
    r = 32; cy = GROUND - r
    ball = dd.ell(CX, cy, r, r, n=40)
    it.append(F(ball, dark(c))); it.append(S(ball, c, 2.4))
    it.append(S(dd.ell(CX, cy, r * 0.74, r * 0.74, 150, 215, n=16), (235, 215, 255), 1.6))    # the glint
    eyes(it, CX, cy - 2, 11, 6, blink)
    mouth(it, CX, cy + 14, 7, m, c)
    return it


def square(m, blink):
    c = COL["square"]; it = []
    half = 31; cy = GROUND - 20 - half
    body = dd.rect(CX - half, cy - half + 2, CX + half, cy + half - 2)
    it.append(F(body, dark(c))); it.append(S(body, c, 2.4))
    for side in (-1, 1):
        _limb(it, CX + side * 13, cy + half - 2, CX + side * 13, GROUND, c, 1.6)
        _limb(it, CX + side * half, cy - 2, CX + side * (half + 18), cy + 12, c, 1.4)
    eyes(it, CX, cy - 7, 13, 7, blink)
    mouth(it, CX, cy + 16, 8, m, c)
    return it


def trash(m, blink):
    c = COL["trash"]; it = []
    top, bot = GROUND - 72, GROUND
    can = [(CX - 32, top), (CX + 32, top), (CX + 23, bot), (CX - 23, bot), (CX - 32, top)]
    it.append(F(can[:4], dark(c))); it.append(S(can, c, 2.4))
    it.append(S([(CX - 33, top + 9), (CX + 33, top + 9)], c, 2.0))                      # the rim
    teeth = []                                                                           # the torn edge under the rim
    for k in range(9):
        x = CX - 28 + k * 7
        teeth += [(x, top + 15), (x + 3.5, top + 25)]
    it.append(S(teeth, c, 1.6))
    for side in (-1, 1):                                                                 # the eyes stand over the rim on stalks
        _limb(it, CX + side * 12, top + 2, CX + side * 14, top - 11, c, 1.4)
    eyes(it, CX, top - 16, 14, 7, blink)
    if m > 0:
        mouth(it, CX, top + 40, 9, m, c)
    return it


BUILD = {"cloud": cloud, "nullcheck": nullcheck, "marble": marble, "square": square, "trash": trash}


def render(items, box=BOX):
    D = dd.Director("", None, seed=7); D.group("c", items, layer="sticky")
    im = D.render({"reveal": {"c": 10 ** 6}, "offset": {"c": (0, 0)}, "caption": None, "head": None,
                   "camera": {"flip": 0.0, "cut": False}}, check=False)
    return im.crop(box).copy()


def make():
    out = {}
    for kind in KINDS:
        for m in range(3):
            for blink in (0, 1):
                out[(kind, m, blink)] = render(BUILD[kind](m, blink))
    return out


if __name__ == "__main__":
    from PIL import Image
    sp = make()
    where = sys.argv[1] if len(sys.argv) > 1 else "."
    with open("%s/sprites.pkl" % where, "wb") as f:
        pickle.dump(sp, f)
    w, h = sp[("cloud", 0, 0)].size
    sheet = Image.new("RGB", (w * 5, h * 3), (0, 0, 0))
    for i, kind in enumerate(KINDS):
        for m in range(3):
            sheet.paste(sp[(kind, m, 1 if m == 2 else 0)], (i * w, m * h))
    sheet.save("%s/sprite_sheet.png" % where)
    print("ok", len(sp), "sprites,", w, "x", h, "each")

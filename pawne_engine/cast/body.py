# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A character's body. It is drawn as a doodle on paper (closed shapes joined by lines, in ink), then READ BACK through the
doodle interpreter, and the film walks the parts the interpreter found. The drawing is seeded by the character's name, its film
count, the story's motif and the film's seed, so a body changes with the story and with what the character has lived through,
and the same inputs always give the same body.

  torso   one large closed shape            head   a smaller closed shape above it, joined by a neck
  limbs   lines from the torso, each ending in a small closed shape (a hand or foot)
  carry   one closed shape held in a hand, picked from the character's first job"""
from __future__ import annotations
import math, tempfile, zlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

PAPER = (244, 240, 226)
PALETTE = {"scatter": [(130, 130, 130), (25, 25, 30)], "chain": [(35, 50, 170), (30, 150, 160)], "branch": [(50, 150, 60), (235, 130, 30)],
           "hub": [(235, 210, 30), (225, 90, 160)], "cycle": [(110, 30, 130), (225, 90, 160)], "tangle": [(200, 40, 40), (110, 30, 130)]}
CARRY = {"draw": "square", "sing": "circle", "follow": "triangle", "carry": "box", "walk": "triangle", "ask": "triangle",
         "build": "box", "observe": "circle", "listen": "circle", "inspect": "ring", "consume": "box", "wait": "circle"}
SHAPE_BY_MOTIF = {"scatter": "ellipse", "chain": "long", "branch": "tall", "hub": "wide", "cycle": "ellipse", "tangle": "lump"}
SIZE = 520
FORMS = ["ellipse", "long", "tall", "wide", "lump"]
COLOUR_PAIRS = [((200, 40, 40), (235, 130, 30)), ((35, 50, 170), (30, 150, 160)), ((50, 150, 60), (235, 210, 30)), ((110, 30, 130), (225, 90, 160)),
                ((235, 130, 30), (35, 50, 170)), ((30, 150, 160), (200, 40, 40)), ((225, 90, 160), (50, 150, 60)), ((235, 210, 30), (110, 30, 130))]
INKS = [c for c, _ in COLOUR_PAIRS]


def _pair(r):
    main = int(r.integers(len(INKS))); acc = (main + 1 + int(r.integers(len(INKS) - 1))) % len(INKS)
    return INKS[main], INKS[acc]


HEADS = ["ellipse", "square", "triangle", "box"]


def signature(name):
    """What makes a character itself: fixed by its name alone (so it survives from film to film), never by any list of names.
    Returns the torso form, colour pair, head shape, head size, base limb count and torso scale."""
    r = np.random.default_rng(zlib.crc32(("signature|" + name).encode()) & 0xFFFFFFFF)
    return {"form": FORMS[int(r.integers(len(FORMS)))], "colours": _pair(r),
            "head": HEADS[int(r.integers(len(HEADS)))], "head_r": int(r.integers(20, 40)), "limbs": int(r.integers(2, 5)),
            "scale": float(0.8 + 0.5 * r.random())}


def _seed(name, films, motif, seed):
    return zlib.crc32(f"{name}|{films}|{motif}|{seed}".encode()) & 0xFFFFFFFF


def _poly(kind, cx, cy, rx, ry, rng, n=40):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        wob = 1 + (0.12 * math.sin(3 * a + rng.random() * 6) if kind == "lump" else 0.02 * math.sin(2 * a))
        if kind == "box":
            x = rx * max(-1, min(1, 1.4 * math.cos(a))); y = ry * max(-1, min(1, 1.4 * math.sin(a)))
        elif kind == "square":
            x = rx * max(-1, min(1, 3 * math.cos(a))); y = ry * max(-1, min(1, 3 * math.sin(a)))
        elif kind == "triangle":
            k = (a + math.pi / 2) % (2 * math.pi) / (2 * math.pi) * 3
            corners = [(0, -ry), (rx, ry), (-rx, ry)]; i0 = int(k) % 3; f = k - int(k)
            p0, p1 = corners[i0], corners[(i0 + 1) % 3]
            x, y = p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f
        else:
            x, y = rx * math.cos(a) * wob, ry * math.sin(a) * wob
        pts.append((cx + x, cy + y))
    return pts


def draw_body(name, jobs, films=0, motif="scatter", seed=0, size=SIZE, slot=None) -> Image.Image:
    """`slot` (optional) is the character's place in the cast; when given, the main colour is the slot's own, so no two in a cast share one."""
    rng = np.random.default_rng(_seed(name, films, motif, seed))
    im = Image.new("RGB", (size, size), PAPER); d = ImageDraw.Draw(im)
    sig = signature(name)
    main, accent = sig["colours"]
    if slot is not None:
        main = INKS[slot % len(INKS)]
        if accent == main: accent = INKS[(slot + 3) % len(INKS)]
    mm, ma = PALETTE.get(motif, PALETTE["scatter"])
    if films > 0 or motif != "scatter":                                                          # the story tints the accent; the character keeps its own main colour
        accent = tuple((a + b) // 2 for a, b in zip(accent, ma))
    ink = (25, 25, 30)
    form = sig["form"]
    tw, th = {"ellipse": (70, 70), "long": (55, 100), "tall": (55, 90), "wide": (95, 60), "lump": (75, 75)}[form]
    tw *= sig["scale"] * (1 + 0.05 * rng.standard_normal()); th *= sig["scale"] * (1 + 0.05 * rng.standard_normal())
    cx, cy = size / 2, size * 0.52
    d.polygon(_poly("lump" if form == "lump" else "ellipse", cx, cy, tw, th, rng), outline=main, width=6)
    hr = sig["head_r"] + 2 * (films % 3)
    hy = cy - th - hr - 22
    d.polygon(_poly(sig["head"], cx, hy, hr, hr, rng), outline=ink, width=5)
    d.line([(cx, hy + hr), (cx, cy - th)], fill=ink, width=5)                                   # neck
    limbs = sig["limbs"] + (1 if motif in ("tangle", "hub") and films > 0 else 0)
    ends = []
    for i in range(limbs):
        a = math.pi * (0.15 + 0.7 * (i + 0.5) / limbs) + (0 if i % 2 else math.pi)         # spread to left and right, up and down
        a = math.pi * 2 * (i + 0.5) / limbs + math.pi / 2 * 0 + 0.4
        sx, sy = cx + tw * math.cos(a), cy + th * math.sin(a)
        L = 60 + 25 * rng.random()
        ex, ey = sx + L * math.cos(a), sy + L * math.sin(a)
        ex = min(max(ex, 40), size - 40); ey = min(max(ey, 40), size - 40)
        d.line([(sx, sy), (ex, ey)], fill=accent, width=5)
        d.polygon(_poly("ellipse", ex, ey, 17, 17, rng), outline=accent, width=5)
        ends.append((ex, ey))
    job = jobs[0] if jobs else None
    if job and ends:
        ex, ey = ends[0]
        ox, oy = ex + (30 if ex < cx else -30) * 1.4, ey + (30 if ey < cy else -30) * 0.2
        ox = min(max(ox, 40), size - 40)
        kind = CARRY.get(job, "circle")
        if kind == "ring":
            d.polygon(_poly("ellipse", ox, oy, 24, 24, rng), outline=ink, width=5); d.polygon(_poly("ellipse", ox, oy, 11, 11, rng), outline=ink, width=4)
        else:
            d.polygon(_poly(kind, ox, oy, 24, 24, rng), outline=ink, width=5)
        d.line([(ex + (17 if ox > ex else -17), ey), (ox + (-24 if ox > ex else 24), oy)], fill=ink, width=4)
    im.info["parts"] = 2 + len(ends) + (1 if (job and ends) else 0)                          # the truth, for checking the reading
    return im


def distinctness(names, jobs_by_name=None, films=0, motif="scatter", seed=0, use_slots=True):
    """Readout: how different the bodies are. Each body is read back and described by torso aspect, part count, main colour, head size and carried
    shape; the readout gives the smallest and mean pairwise distance (0 = identical, larger = more different) and the count of identical pairs."""
    feats = {}
    for n in names:
        im = draw_body(n, (jobs_by_name or {}).get(n, []), films, motif, seed, slot=sorted(names).index(n) if use_slots else None); rb = read_body(im, n); rg = rb["rig"]
        if not rg: continue
        sizes = sorted((q["size"] for q in rg["parts"]), reverse=True)
        feats[n] = np.array([rg["torso"]["aspect"], len(rg["parts"]) / 4.0, sizes[0] if sizes else 0, sum(q["dy"] < 0 for q in rg["parts"]) / 4.0, im.info["parts"] / 5.0] + [c / 255.0 for c in COLOURS_RGB(rg["torso"]["colour"])])
    ks = list(feats); dist = [float(np.linalg.norm(feats[a] - feats[b])) for i, a in enumerate(ks) for b in ks[i + 1:]]
    return {"bodies": len(ks), "min_distance": round(min(dist), 3) if dist else 0.0, "mean_distance": round(float(np.mean(dist)), 3) if dist else 0.0, "identical_pairs": sum(d < 0.05 for d in dist)}


def COLOURS_RGB(name):
    from ..doodle_reader.reader import COLOURS
    return COLOURS.get(name, COLOURS["black"])


def read_body(image: Image.Image, title="a body") -> dict:
    """Run the drawing through the doodle interpreter. Returns the structure plus a rig: the torso (largest closed shape),
    the head (highest of the rest) and the other parts, each with its place relative to the torso in torso widths."""
    from ..doodle_reader import read_doodle, interpret_to_structure
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "body.png"; image.save(p)
        s = interpret_to_structure(read_doodle(str(p), max_nodes=18, min_place=0.0001), title)
    places = [n for n in s["nodes"] if n.get("kind") == "place" and "box" in n]
    if not places:
        return {"structure": s, "rig": None}
    area = lambda n: (n["box"][2] - n["box"][0]) * (n["box"][3] - n["box"][1])
    torso = max(places, key=area)
    cx, cy = (torso["box"][0] + torso["box"][2]) / 2, (torso["box"][1] + torso["box"][3]) / 2
    w = max(1.0, torso["box"][2] - torso["box"][0])
    rest = [n for n in places if n is not torso]
    sig_head = None
    head = min(rest, key=lambda n: n["box"][1]) if rest else None
    parts = []
    for n in rest:
        mx, my = (n["box"][0] + n["box"][2]) / 2, (n["box"][1] + n["box"][3]) / 2
        parts.append({"id": n["id"], "role": "head" if n is head else "part", "dx": round((mx - cx) / w, 3), "dy": round((my - cy) / w, 3),
                      "size": round(math.sqrt(area(n)) / w, 3), "colour": n.get("colour", "black")})
    return {"structure": s, "rig": {"torso": {"id": torso["id"], "colour": torso.get("colour", "black"), "width": w, "aspect": round((torso["box"][3] - torso["box"][1]) / w, 3)}, "head_shape": sig_head, "parts": parts}}

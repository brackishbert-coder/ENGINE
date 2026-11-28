# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The shared sheet for the two machines.

Both machines transform a selected source: Pawnee island (default) or the original Commander Carrot (legacy).
They differ only in what exists first:
  object_first.py   versions of the doodle exist first, stacked into one higher-dimensional object; the director's
                    choices travel through it, and every frame is a real slice of that object
  route_first.py    nothing exists but the doodle; every choice the director makes opens a new direction, and the
                    route the choices take traces the object out

What is shared here:
  the source         Pawnee crayon map contours by default; Commander Carrot original strokes in legacy mode
  the sheet          a square grid, 2.8 units across, G cells a side; ink becomes a signed distance field
  the readers        the three 96969 readers, reading a slice of the doodle instead of a bar of the wave:
                       anger (force and boundary)   sharp corners on the slice's edges, plus pieces pushed against
                                                    the sheet's walls (two each)
                       love  (hold and return)      the engine's own love formula, the Kuramoto order of phases
                                                    agreeing, with the directions of the slice's edges as the phases
                                                    (closures held are counted on the bench too)
                       fear  (tension and hiding)   the share of the selected source ink that is not on this slice:
                                                    what original input geometry is hidden in the other directions
                     each is averaged over the four beats of a bar, then the glyph's own rule (glyph.run_glyph,
                     unchanged) gives fit, new mark or gap, with its own median thresholds
  the circling game  a port of the choice rule on Wes's Doodle Director page (D109): the director circles what stands
                     out (how different the inside is from its surround, how far it sits from its neighbours), picks
                     among the circles with some chance, never the whole page, and the same shape circled again gets
                     the same letter
  the sound          the 96969 engine's own mix (run96969.build_audio), with this doodle's ledger in place of the
                     wave's: the doodle's readings decide which engine is heard in every bar
"""
import os, sys, math, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from skimage import measure

E = os.environ.get("E96969_ROOT", "/home/claude/e96969")
sys.path.insert(0, E)
_c = os.getcwd()
import run96969 as R
os.chdir(_c)
dd, G_ = R.dd, R.G
GLYPH = R.G

W, H, FPS = 720, 480, R.FPS
INTRO, BAR, NB, NFR, TOTAL = R.INTRO, R.BAR, R.NB, R.NFR, R.TOTAL
BEATS = 4
INK, DIM, GHOST, ORANGE, LEAF, PURPLE, LOVE, CYAN, YELLOW, BLUE, WARM = (dd.INK, dd.DIM, dd.GHOST, dd.ORANGE, dd.LEAF,
                                                                          dd.PURPLE, dd.LOVE, dd.CYAN, dd.YELLOW, dd.BLUE, dd.WARM)
AXCOL = [(255, 90, 90), (250, 220, 60), (60, 255, 90), (60, 200, 255), (200, 110, 255), (255, 120, 220), (255, 160, 60),
         (120, 255, 220), (160, 160, 255), (220, 255, 120), (255, 180, 120), (90, 220, 120), (40, 210, 230), (255, 70, 60)]
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 10)

# ---------------------------------------------------------------- input selection
SOURCE_NAME = os.environ.get("PAWNEE_SOURCE", "pawnee").strip().lower()
if SOURCE_NAME not in ("pawnee", "carrot"):
    raise ValueError("PAWNEE_SOURCE must be pawnee or carrot")

# In Pawnee mode the Commander Carrot generator is never called.
# The original geometry construction is retained verbatim in legacy mode.
CARROT = []
if SOURCE_NAME == "carrot":
    _items = [it for it in dd.commander_carrot(0, 0, 1.0) if not it.name.startswith(("carrot.card", "carrot.date"))]
    _all = np.vstack([np.array(it.ideal, float) for it in _items if it.kind == "stroke"])
    _cen = (_all.max(0) + _all.min(0)) / 2
    _hgt = (_all.max(0) - _all.min(0))[1]
    CARROT = [{"name": it.name.replace("carrot.", ""), "pts": (np.array(it.ideal, float) - _cen) / _hgt * 2.0,
               "col": tuple(it.color), "w": float(it.base_w)} for it in _items if it.kind == "stroke"]

if SOURCE_NAME == "pawnee":
    from pathlib import Path
    _environment = json.loads((Path(__file__).resolve().parent / "pawnee_environment.json").read_text())
    SOURCE_STROKES = [{"name": s["name"], "pts": np.asarray(s["pts"], float),
                       "col": tuple(s["col"]), "w": float(s["w"])}
                      for s in _environment["features"]]
    SOURCE_DESCRIPTION = "Pawnee island drawing (page 1, indexed environment)"
else:
    SOURCE_STROKES = CARROT
    SOURCE_DESCRIPTION = "Commander Carrot (legacy experiment)"

# ---------------------------------------------------------------- the sheet
G = 176
HALF = 1.4
CELL = 2 * HALF / G
PEN = 1.2                      # half the pen's thickness, in cells


def to_grid(P):
    return (np.asarray(P) + HALF) / CELL


def to_sheet(Q):
    return np.asarray(Q) * CELL - HALF


def ink_mask(strokes, scale=1):
    """the strokes drawn on the grid as one-cell lines (scale>1 draws finer and shrinks)"""
    g = G * scale
    im = Image.new("L", (g, g), 0)
    d = ImageDraw.Draw(im)
    for s in strokes:
        q = to_grid(s["pts"]) * scale
        if len(q) >= 2:
            d.line([tuple(p) for p in q], fill=255, width=max(1, scale))
    m = np.array(im) > 0
    if scale > 1:
        m = m.reshape(G, scale, G, scale).any((1, 3))
    return m                                             # [row = y, col = x]


def field(strokes):
    """signed distance to the ink (cells), negative inside the pen's line; and the colour of the nearest ink"""
    g = G
    im = Image.new("RGB", (g, g), 0)
    d = ImageDraw.Draw(im)
    for s in strokes:
        q = to_grid(s["pts"])
        if len(q) >= 2:
            d.line([tuple(p) for p in q], fill=tuple(int(v) for v in s["col"]), width=1)
    rgb = np.array(im)
    m = rgb.max(2) > 0
    if not m.any():
        return np.full((g, g), 99.0), np.zeros((g, g, 3))
    dist, (iy, ix) = ndi.distance_transform_edt(~m, return_indices=True)
    inside = ndi.distance_transform_edt(m)
    f = dist - inside - PEN
    col = rgb[iy, ix].astype(float)
    return f, col


def slice_contours(f, col=None, min_len=6):
    """the slice's edges: the zero level of the field, as sheet polylines with a colour each"""
    out = []
    pad = np.pad(f, 1, constant_values=f.max() if f.max() > 0 else 1.0)
    for c in measure.find_contours(pad, 0.0):
        c = c - 1
        if len(c) < min_len:
            continue
        xy = c[:, ::-1]
        if col is not None:
            ix = np.clip(np.round(xy).astype(int), 0, G - 1)
            cc = col[ix[:, 1], ix[:, 0]].mean(0)
            cc = tuple(int(v) for v in cc) if cc.max() > 20 else INK
        else:
            cc = INK
        out.append((to_sheet(xy), cc))
    return out


# ---------------------------------------------------------------- the three readers
_C_MASK = None


def source_mask():
    global _C_MASK
    if _C_MASK is None:
        f, _ = field(SOURCE_STROKES)
        _C_MASK = f <= 0
    return _C_MASK


def carrot_mask():
    """Compatibility alias: originally the reference was always Commander Carrot."""
    return source_mask()


def corners_of(contours, step=2.0, ang=60.0):
    n = 0
    for P, _ in contours:
        q = dd.resample([tuple(p) for p in to_grid(P)], step) if len(P) > 2 else []
        q = np.array(q)
        if len(q) < 9:
            continue
        a = q[2:-2] - q[:-4]
        b = q[4:] - q[2:-2]
        cosv = (a * b).sum(1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-9)
        turn = np.degrees(np.arccos(np.clip(cosv, -1, 1)))
        sharp = turn > ang
        n += int(np.sum(sharp[1:] & ~sharp[:-1]) + (1 if sharp[0] else 0))
    return n


def agreement(contours):
    """love's reading, the engine's own formula: the Kuramoto order r = |mean of e^(i phi)| of the phases, where the
    phases are the directions of the slice's edges (doubled, since a line has no head), weighted by length"""
    z, L = 0j, 0.0
    for P, _ in contours:
        d = np.diff(P, axis=0)
        l = np.linalg.norm(d, axis=1)
        th = np.arctan2(d[:, 1], d[:, 0])
        z += (l * np.exp(2j * th)).sum()
        L += l.sum()
    return float(abs(z) / L) if L > 0 else 0.0


def read(f):
    """the three readers on one slice (a field): anger, love, fear, plus the counts behind them"""
    m = f <= 0
    lab, npieces = ndi.label(m)
    walls = 0
    if npieces:
        edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        walls = int((edge > 0).sum())
    bg, nbg = ndi.label(~m)
    outer = set(np.unique(np.concatenate([bg[0], bg[-1], bg[:, 0], bg[:, -1]]))) - {0}
    sizes = ndi.sum(np.ones_like(bg), bg, index=np.arange(1, nbg + 1)) if nbg else []
    holes = [i + 1 for i in range(nbg) if (i + 1) not in outer and sizes[i] >= 4]
    cont = slice_contours(f)
    corners = corners_of(cont)
    cm = source_mask()
    near = ndi.binary_dilation(m, iterations=1)
    hidden = float((cm & ~near).sum() / max(1, cm.sum()))
    love = agreement(cont)
    return {"anger": corners + 2 * walls, "love": love, "fear": hidden,
            "corners": corners, "walls": walls, "pieces": int(npieces), "closures": len(holes), "ink": int(m.sum())}


def glyph(bars):
    """bars: per bar, a list of BEATS readings. Returns the engine's own ledger (glyph.run_glyph, unchanged)."""
    levels = []
    for b, rs in enumerate(bars):
        levels.append({"bar": b, "t": b * BAR, "anger": float(np.mean([r["anger"] for r in rs])),
                       "love": float(np.mean([r["love"] for r in rs])), "fear": float(np.mean([r["fear"] for r in rs])),
                       "latched": False})
    omega, ledger = GLYPH.run_glyph(levels)
    return levels, omega, ledger


# ---------------------------------------------------------------- the circling game (D109, ported)
class Circler:
    """circles what stands out on a slice; every circle that holds gets a letter, the same shape the same letter"""

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.letters = []              # shape keys
        self.log = []

    @staticmethod
    def key(area, holes, aspect):
        return (int(round(math.log2(max(1, area)) * 2)), int(min(holes, 4)), int(round(min(aspect, 4) * 2)))

    def letter(self, k):
        if k in self.letters:
            return self.letters.index(k), False
        self.letters.append(k)
        return len(self.letters) - 1, True

    def play(self, f):
        """returns the chosen circle: bbox in cells (r0, c0, r1, c1), letter, new?, the candidates count, the reason"""
        m = f <= 0
        if not m.any():
            return None
        filled = ndi.binary_fill_holes(m)
        lab, n = ndi.label(filled)                       # each piece together with whatever sits inside it is one thing
        sl = ndi.find_objects(lab)
        cands = []
        cents = [np.array([(s[0].start + s[0].stop) / 2, (s[1].start + s[1].stop) / 2]) for s in sl]
        for i, s in enumerate(sl):
            r0, r1, c0, c1 = s[0].start, s[0].stop, s[1].start, s[1].stop
            if (r1 - r0) * (c1 - c0) > 0.85 * G * G:       # the challenger: a whole-page circle separates nothing
                continue
            if (r1 - r0) * (c1 - c0) < 9:
                continue
            pad = 4
            R0, R1, C0, C1 = max(0, r0 - pad), min(G, r1 + pad), max(0, c0 - pad), min(G, c1 + pad)
            inside = m[r0:r1, c0:c1].mean()
            ring = (m[R0:R1, C0:C1].sum() - m[r0:r1, c0:c1].sum()) / max(1, (R1 - R0) * (C1 - C0) - (r1 - r0) * (c1 - c0))
            contrast = abs(inside - ring)
            others = [np.linalg.norm(cents[i] - cents[j]) for j in range(n) if j != i]
            apart = (min(others) / G) if others else 0.5
            area = int((lab[r0:r1, c0:c1] == i + 1).sum())
            holes = int(ndi.label(~m[r0:r1, c0:c1] & filled[r0:r1, c0:c1])[1])
            aspect = max(r1 - r0, c1 - c0) / max(1, min(r1 - r0, c1 - c0))
            cands.append({"box": (r0, c0, r1, c1), "stand": contrast + apart, "area": area, "holes": holes, "aspect": aspect})
        if True:                                         # the director may also go inside a closure (D103)
            bg, nb = ndi.label(~m)
            outer = set(np.unique(np.concatenate([bg[0], bg[-1], bg[:, 0], bg[:, -1]])))
            for i, s in enumerate(ndi.find_objects(bg)):
                if (i + 1) in outer or s is None:
                    continue
                r0, r1, c0, c1 = s[0].start, s[0].stop, s[1].start, s[1].stop
                if (r1 - r0) * (c1 - c0) >= 9:
                    pad = 4
                    R0, R1, C0, C1 = max(0, r0 - pad), min(G, r1 + pad), max(0, c0 - pad), min(G, c1 + pad)
                    ring = (m[R0:R1, C0:C1].sum() - m[r0:r1, c0:c1].sum()) / max(1, (R1 - R0) * (C1 - C0) - (r1 - r0) * (c1 - c0))
                    cands.append({"box": (r0, c0, r1, c1), "stand": abs(m[r0:r1, c0:c1].mean() - ring) + 0.1, "area": int((bg == i + 1).sum()), "holes": 0,
                                  "aspect": max(r1 - r0, c1 - c0) / max(1, min(r1 - r0, c1 - c0)), "closure": True})
        if not cands:
            return None
        s = np.array([c["stand"] for c in cands])
        p = np.exp((s - s.max()) * 3.0)
        p /= p.sum()
        i = int(self.rng.choice(len(cands), p=p))        # with some chance, not always the most outstanding
        c = cands[i]
        L, new = self.letter(self.key(c["area"], c["holes"], c["aspect"]))
        c.update(letter=L, new=new, among=len(cands))
        return c


def box_ink(f, box, pad=3):
    r0, c0, r1, c1 = box
    return float((f[max(0, r0 - pad):r1 + pad, max(0, c0 - pad):c1 + pad] <= 0).sum())


# ---------------------------------------------------------------- the engine's sound, with this ledger
def sound(ledger, path):
    import soundfile as sf
    R.LEDGER = ledger
    R.NB = len(ledger)
    R.CLOCK = {"love": [0.0], "fear": [0.0]}
    for b in range(R.NB):
        a, l, f_ = R.gains_at_bar(b)
        R.CLOCK["love"].append(R.CLOCK["love"][-1] + (BAR if l > 0 else 0.0))
        R.CLOCK["fear"].append(R.CLOCK["fear"][-1] + (BAR if f_ > 0 else 0.0))
    mix = R.build_audio()
    sf.write(path, mix, R.CFG.sample_rate, subtype="PCM_16")
    return mix


# ---------------------------------------------------------------- drawing
def S_(name, pts, col=INK, w=2.0, wob=.35, seed=1918):
    return dd.Stroke(name, [tuple(p) for p in pts], col, w, seed, wobble=wob, step=2.5)


class Page:
    def __init__(self, title, subtitle, seed):
        self.D = dd.Director(title, subtitle, seed=seed)

    def render(self, groups, caption, card=None):
        D = self.D
        D.groups, D.order = {}, []
        spec = {"reveal": {}, "offset": {}, "caption": caption, "head": None, "camera": {"flip": 0.0, "cut": card is not None}}
        for name, items, frac in groups:
            for it in items:
                it.layer = "sticky"
            D.groups[name] = ("sticky", items)
            D.order.append(name)
            tot = dd.cost(items)
            spec["reveal"][name] = tot if frac >= 1 else int(tot * max(0, frac))
            spec["offset"][name] = (0, 0)
            if 0 < frac < 1:
                spec["head"] = name
        if card:
            spec["card"] = card
        return D.render(spec, check=False)


def sheet_to_page(P, cx, cy, s):
    P = np.asarray(P)
    return np.stack([cx + P[:, 0] * s, cy + P[:, 1] * s], 1)


def bench(img, lines, x=330):
    d = ImageDraw.Draw(img)
    for i, s in enumerate(lines):
        d.text((x, 4 + 11 * i), s, fill=INK, font=FONT)


KIND_COL = {"fit": INK, "new mark": LOVE, "gap": PURPLE}


def ledger_strip(ledger, upto, y=424, x0=24, dx=13.2, extra=None):
    """one mark per bar: fit a filled dot, new mark a star, gap an open dashed ring"""
    items = []
    for b, ev in enumerate(ledger[:upto]):
        x = x0 + b * dx
        k = ev["kind"]
        if k == "fit":
            items.append(dd.Fill(f"lf{b}", [tuple(p) for p in dd.ell(x, y, 3.2, 3.2, n=12)], INK, cost=1))
        elif k == "new mark":
            st = []
            for j in range(11):
                a = -math.pi / 2 + j * math.pi * 2 / 10
                r = 5.5 if j % 2 == 0 else 2.4
                st.append((x + r * math.cos(a), y + r * math.sin(a)))
            items.append(S_(f"ln{b}", st, LOVE, 1.3, .1))
        else:
            for j in range(4):
                items.append(S_(f"lg{b}.{j}", dd.ell(x, y, 4, 4, j * 90 + 10, j * 90 + 60, n=6), PURPLE, 1.1, .1))
    return items


def credits(title, sub, extra):
    if SOURCE_NAME == "carrot":
        # Original credits, retained for legacy reproductions.
        return [title, sub, ""] + extra + ["", "Commander Carrot: Wes's character, who went through",
               "the 96969 engine: Sesame's Doodle Wave, the giraffe engine,",
               "the CAT3 whale and the glyph",
               "the choice rules: from Wes's Doodle Director page (D103, D106, D109)",
               "the idea, both machines: Wes      built: Claude",
               "high-level, out-of-system work"]
    return [title, sub, ""] + extra + ["", "Pawnee, Indiana: original island drawing and indexed places by Wes",
           "map contours reconstructed from the drawing; place positions are unassigned",
           "the same original 96969 reader, Doodle Director choices and motion rules",
           "original machine architecture: Wes and Claude; environmental adaptation: GPT",
           "high-level, out-of-system work"]

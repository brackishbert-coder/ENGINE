# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""pen.py: a small pen-stroke drawing layer.

A pen moves along a path and leaves ink behind it, frame by frame. Nothing
is pasted in whole; every item is drawn stroke by stroke in the order it was
added. The paper is black and the default ink is green.

Contents
  paper      size, colours, fonts
  geometry   pure paths: resampling, smoothing, ellipses, rectangles
  pen        Stroke, Line, Fill, Label, the pen-width model, the drawing budget
  director   the timeline: draw, hold, caption, move, pan, cut and card shots,
             and render() to a list of frames
  export     one shared palette, saved as an animated GIF

Canvas: 720 x 480, drawn at 2x and shrunk.
"""
import math, random, zlib, copy, sys
from PIL import Image, ImageDraw, ImageFont


# One file, one namespace: the drawing code refers to its own names through pp.
pp = sys.modules[__name__]


# ==========================================================================
# PART 3. PAPER: size, colours, fonts
# ==========================================================================
# The sheet as the camera sees it: size, colours, fonts.
# Green on black, a terminal palette. Layout numbers follow the observed
# observed defaults (720 x 480, supersample 2) unless noted.


W, H = 720, 480          # output pixels
SS = 2                   # supersample: draw at 2x, shrink with Lanczos
TITLE_ZONE_Y = 78        # nothing drawn here except the title
CAPTION_TOP = 440        # caption bar; no ink below this line

BG = (0, 0, 0)
INK = (57, 255, 20)      # neon green: the default ink, and all text
DIM = (22, 110, 10)      # dim green: card outlines, ghost ink
GHOST = (14, 60, 8)

# Accent inks. On black, each is bright enough to read and far enough
# from the others that a camera can tell them apart. The rule from the
# alphabet card: if a reader can't separate two colours, it says "warm"
# instead of guessing, so the palette never relies on pink versus red.
ORANGE = (255, 140, 30)   # the warm amber used for the first reader
LEAF = (120, 230, 60)
PURPLE = (190, 120, 255)  # Fear
LOVE = (90, 220, 120)     # Love
WARM = (255, 70, 60)      # the red family, one shade only
CYAN = (40, 210, 230)
YELLOW = (250, 220, 60)
BLUE = (80, 140, 255)

PALETTE_COLOURS = [INK, DIM, GHOST, ORANGE, LEAF, PURPLE, LOVE, WARM, CYAN, YELLOW, BLUE]

FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
_cache = {}


def font(kind="caption"):
    spec = {
        "title": ("DejaVuSansMono-Bold.ttf", 22),
        "caption": ("DejaVuSansMono.ttf", 15),
        "label": ("DejaVuSansMono-Bold.ttf", 15),
        "small": ("DejaVuSansMono.ttf", 12),
        "hand": ("DejaVuSans.ttf", 14),
    }[kind]
    if kind not in _cache:
        _cache[kind] = ImageFont.truetype(FONT_DIR + spec[0], spec[1] * SS)
    return _cache[kind]


def P(x, y):
    """Output pixels to canvas pixels."""
    return (x * SS, y * SS)


# ==========================================================================
# PART 4. GEOMETRY: pure paths, no drawing, no randomness
# ==========================================================================
# geom.py -- pure paths: lists of (x, y). No drawing, no randomness.


def resample(pts, step=3.0):
    """Points spaced `step` apart along the arc length; last point kept."""
    if len(pts) < 2:
        return list(pts)
    out = [pts[0]]
    carry = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg == 0:
            continue
        d = step - carry
        while d <= seg + 1e-9:
            t = d / seg
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            d += step
        carry = seg - (d - step)
    if math.hypot(out[-1][0] - pts[-1][0], out[-1][1] - pts[-1][1]) > 1e-6:
        out.append(pts[-1])
    return out


def smooth(pts, n=10, closed=False):
    """Catmull-Rom spline through key points."""
    p = list(pts)
    if closed:
        p = [p[-1]] + p + [p[0], p[1]]
    else:
        p = [p[0]] + p + [p[-1]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * b[j]) + (-a[j] + c[j]) * t
                                    + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t2
                                    + (-a[j] + 3 * b[j] - 3 * c[j] + d[j]) * t3) for j in (0, 1)))
    out.append(p[-2])
    return out


def ell(cx, cy, rx, ry, a0=0, a1=360, n=None, bump=None):
    n = n or max(12, int(abs(a1 - a0) / 6))
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        r = bump(a) if bump else 1.0
        out.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)))
    return out


def lemniscate(cx, cy, a, n=60, sy=1.0):
    out = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        den = 1 + math.sin(t) ** 2
        out.append((cx + a * math.cos(t) / den, cy + sy * a * math.sin(t) * math.cos(t) / den))
    return out


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def param(fx, fy, n):
    return [(fx(i / (n - 1)), fy(i / (n - 1))) for i in range(n)]


def tf(pts, ox, oy, s=1.0):
    return [(ox + s * x, oy + s * y) for x, y in pts]


def arc_length(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


# ==========================================================================
# PART 5. THE PEN: Stroke, Line, Fill, Label, the width model, the budget
# ==========================================================================
# the pen -- the pen and what it leaves. A Stroke is a pen path revealed
# point by point; a Line is a ruler line revealed by length; a Fill is a
# wash that lands all at once under the ink; a Label is handwriting placed
# as one mark. Every item belongs to a layer:
#   "ink"    index-card layer. What gets programmed. Only ever added.
#   "sticky" sticky-note layer. The flip book: may move between frames.


def seed_for(scene_seed, name):
    """One generator per item, from the scene seed and the item's name, so
    adding an item never changes another item's tremor."""
    return random.Random(zlib.crc32(f"{scene_seed}:{name}".encode()))


def pen_width(w, t, i, ph):
    """The observed pen model: lands and lifts at 55%, swells in the
    middle, slow ripple of +-20%. Always within [0.44 w, 1.2 w]."""
    return w * (0.55 + 0.45 * math.sin(math.pi * t) ** 0.6) * (1 + 0.2 * math.sin(0.23 * i + ph))


class Stroke:
    kind = "stroke"

    def __init__(self, name, path, color=INK, width=2.6, scene_seed=1, wobble=0.6,
                 step=3.0, width_fn=None, dashed=False, layer="ink", resample_path=True):
        self.name, self.color, self.base_w, self.dashed, self.layer = name, color, width, dashed, layer
        self.ideal = resample(path, step) if resample_path else list(path)
        rng = seed_for(scene_seed, name)
        ph1, ph2 = rng.uniform(0, 6.3), rng.uniform(0, 6.3)
        self.ph = ph1
        self.wobble = wobble
        self.points = [(x + wobble * math.sin(0.09 * i + ph1), y + wobble * math.cos(0.07 * i + ph2))
                       for i, (x, y) in enumerate(self.ideal)]
        n = len(self.points)
        self.widths = []
        for i in range(n):
            t = i / (n - 1) if n > 1 else 0.0
            self.widths.append(width_fn(t, i) if width_fn else pen_width(width, t, i, ph1))

    @property
    def cost(self):
        return len(self.points)

    @property
    def end(self):
        return self.ideal[-1]

    def moved(self, dx, dy):
        """A copy at another place, same tremor. Only sticky items move."""
        c = object.__new__(Stroke)
        c.__dict__.update(self.__dict__)
        c.ideal = [(x + dx, y + dy) for x, y in self.ideal]
        c.points = [(x + dx, y + dy) for x, y in self.points]
        return c

    def paint(self, d, k):
        k = min(k, len(self.points))
        if self.dashed:
            for i in range(1, k):
                if (i // 3) % 2 == 0:
                    d.line([_P(self.points[i - 1]), _P(self.points[i])], fill=self.color, width=int(1.6 * SS))
            return
        if k == 1:
            _disc(d, self.points[0], self.widths[0], self.color)
        for i in range(1, k):
            w = self.widths[i]
            d.line([_P(self.points[i - 1]), _P(self.points[i])], fill=self.color, width=max(1, int(w * SS)))
            _disc(d, self.points[i], w, self.color)

    def head(self, k):
        k = max(1, min(k, len(self.points)))
        return self.points[k - 1]


class Line:
    kind = "line"

    def __init__(self, name, a, b, color=INK, width=3, steps=4, layer="ink"):
        self.name, self.a, self.b, self.color, self.width, self.steps, self.layer = name, a, b, color, width, steps, layer
        self.points = [a, b]

    @property
    def cost(self):
        return self.steps

    def paint(self, d, k):
        f = min(k, self.steps) / self.steps
        if f <= 0:
            return
        end = (self.a[0] + (self.b[0] - self.a[0]) * f, self.a[1] + (self.b[1] - self.a[1]) * f)
        d.line([_P(self.a), _P(end)], fill=self.color, width=int(self.width * SS))

    def head(self, k):
        f = min(k, self.steps) / self.steps
        return (self.a[0] + (self.b[0] - self.a[0]) * f, self.a[1] + (self.b[1] - self.a[1]) * f)


class Fill:
    kind = "fill"

    def __init__(self, name, polygon, color, cost=6, layer="ink"):
        self.name, self.polygon, self.color, self._cost, self.layer = name, polygon, color, cost, layer
        self.points = list(polygon)

    @property
    def cost(self):
        return self._cost

    def moved(self, dx, dy):
        return Fill(self.name, [(x + dx, y + dy) for x, y in self.polygon], self.color, self._cost, self.layer)

    def paint(self, d, k):
        if k >= self._cost:
            d.polygon([_P(p) for p in self.polygon], fill=self.color)

    def head(self, k):
        return self.polygon[0]


class Label:
    """Handwriting on a card, placed as one mark when the pen reaches it."""
    kind = "label"

    def __init__(self, name, xy, text, color=INK, kind="hand", cost=4, anchor="la", layer="ink"):
        self.name, self.xy, self.text, self.color, self.fkind, self._cost, self.anchor, self.layer = \
            name, xy, text, color, kind, cost, anchor, layer
        self.points = [xy]

    @property
    def cost(self):
        return self._cost

    def moved(self, dx, dy):
        return Label(self.name, (self.xy[0] + dx, self.xy[1] + dy), self.text, self.color, self.fkind,
                     self._cost, self.anchor, self.layer)

    def paint(self, d, k):
        if k >= self._cost:
            d.text(_P(self.xy), self.text, font=font(self.fkind), fill=self.color, anchor=self.anchor)

    def head(self, k):
        return self.xy


def moved(item, dx, dy):
    return item.moved(dx, dy)


def _P(p):
    return (p[0] * SS, p[1] * SS)


def _disc(d, p, w, col):
    r = w / 2 * SS
    x, y = p[0] * SS, p[1] * SS
    d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def cost(items):
    return sum(i.cost for i in items)


def paint_budget(d, items, n, fills_only=None):
    """Spend a pen budget of n through items in order. With fills_only True
    paint only the washes; False paints only the ink. None paints both."""
    left = n
    for it in items:
        if left <= 0:
            break
        k = min(left, it.cost)
        if fills_only is None or (it.kind == "fill") == fills_only:
            it.paint(d, k)
        left -= it.cost


def head_at(items, n):
    left = n
    for it in items:
        if left <= it.cost:
            return it.head(max(1, left))
        left -= it.cost
    return items[-1].head(items[-1].cost) if items else None


# ==========================================================================
# PART 6. THE TIMELINE: the director and the camera
# ==========================================================================
# The timeline. The director owns time; nothing else decides
# what frame it is. A frame is a pure function of its spec: which groups are
# revealed how far, where the sticky notes sit, what the camera is doing,
# and the caption. The director stores specs, never pictures, so any frame
# can be rendered again, forward or backward.
#
# Sheet rules carried into the code:
#   - Ink is only added. Within the "ink" layer a group's budget never goes
#     down. Going backward is a camera replay, captioned as one.
#   - Sticky notes are the flip book. They may move; ink may not.
#   - A full flip turns the whole board at once, alphabet card included,
#     so it is a camera operation on everything, never on one card.


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def steps(total, per):
    out, n = [], per
    while n < total:
        out.append(n)
        n += per
    out.append(total)
    return out


class Director:
    def __init__(self, title, subtitle=None, seed=1, ms=80):
        self.title, self.subtitle, self.seed, self.ms = title, subtitle, seed, ms
        self.groups = {}           # name -> (layer, items)
        self.order = []            # paint order of groups
        self.state = {"reveal": {}, "offset": {}, "caption": None, "head": None,
                      "camera": {"flip": 0.0, "cut": False}}
        self.specs = []            # (spec, ms)
        self.problems = []

    # ---- groups -------------------------------------------------------
    def group(self, name, items, layer="ink"):
        for it in items:
            it.layer = layer
        self.groups[name] = (layer, list(items))
        self.order.append(name)
        self.state["reveal"].setdefault(name, 0)
        self.state["offset"].setdefault(name, (0, 0))
        return name

    def total(self, name):
        return cost(self.groups[name][1])

    # ---- shots ------------------------------------------------------
    def _push(self, ms):
        self.specs.append((copy.deepcopy(self.state), int(round(ms / 10.0)) * 10))

    def draw(self, name, frames=20, ms=None, caption=None, eased=True, head=True):
        names = [name] if isinstance(name, str) else list(name)
        ms = ms or self.ms
        if caption is not None:
            self.state["caption"] = caption
        starts = {n: self.state["reveal"][n] for n in names}
        for f in range(frames):
            u = (f + 1) / frames
            u = ease(u) if eased else u
            for n in names:
                tot = self.total(n)
                self.state["reveal"][n] = max(starts[n], int(round(starts[n] + (tot - starts[n]) * u)))
            self.state["head"] = names[-1] if head and f < frames - 1 else None
            self._push(ms)
        self.state["head"] = None

    def reveal_to(self, name, budgets, ms):
        """Explicit budgets, one frame each (used to reproduce an old GIF)."""
        for b, m in zip(budgets, ms if isinstance(ms, list) else [ms] * len(budgets)):
            assert b >= self.state["reveal"][name] or self.groups[name][0] != "ink", "ink only grows"
            self.state["reveal"][name] = b
            self._push(m)

    def hold(self, ms, caption=None):
        if caption is not None:
            self.state["caption"] = caption
        self._push(ms)

    def caption(self, text):
        self.state["caption"] = text

    def move(self, name, dx, dy, frames=10, ms=None, caption=None):
        layer, _ = self.groups[name]
        assert layer == "sticky", "only sticky notes move; ink stays where it was laid"
        if caption is not None:
            self.state["caption"] = caption
        x0, y0 = self.state["offset"][name]
        for f in range(frames):
            u = ease((f + 1) / frames)
            self.state["offset"][name] = (x0 + dx * u, y0 + dy * u)
            self._push(ms or self.ms)

    def move_together(self, names, dx, dy, frames=10, ms=None, caption=None):
        """Slide several sticky groups as one: what a bridge card forces."""
        for n in names:
            assert self.groups[n][0] == "sticky", "only sticky notes move; ink stays where it was laid"
        if caption is not None:
            self.state["caption"] = caption
        starts = {n: self.state["offset"][n] for n in names}
        for f in range(frames):
            u = ease((f + 1) / frames)
            for n in names:
                x0, y0 = starts[n]
                self.state["offset"][n] = (x0 + dx * u, y0 + dy * u)
            self._push(ms or self.ms)

    def pan(self, x, y=0, frames=20, ms=None, caption=None):
        """Move the camera over the infinite sheet. The ink doesn't move."""
        if caption is not None:
            self.state["caption"] = caption
        x0, y0 = self.state["camera"].get("pan", (0, 0))
        for f in range(frames):
            u = ease((f + 1) / frames)
            self.state["camera"]["pan"] = (x0 + (x - x0) * u, y0 + (y - y0) * u)
            self._push(ms or self.ms)

    def full_flip(self, frames=12, ms=None, caption="Full flip: the alphabet card turns, so everything turns."):
        self.state["caption"] = caption
        start = self.state["camera"]["flip"]
        for f in range(frames):
            self.state["camera"]["flip"] = start + (f + 1) / frames
            self._push(ms or self.ms)
        self.state["camera"]["flip"] = round(self.state["camera"]["flip"]) % 2

    def replay_backward(self, frames=24, ms=None, caption="Played backward: the camera rewinds. The ink is still there."):
        """A camera replay of stored specs. Nothing is computed backward."""
        forward = [s for s, _ in self.specs]
        n = len(forward)
        for f in range(frames):
            i = n - 1 - int(round(ease((f + 1) / frames) * (n - 1)))
            spec = copy.deepcopy(forward[i])
            spec["caption"] = caption
            spec["head"] = None
            self.specs.append((spec, int(round((ms or self.ms) / 10.0)) * 10))

    def cut(self, ms, caption=None):
        """Camera cut to an empty view. The sheet keeps its ink."""
        self.state["camera"]["cut"] = True
        self.state["caption"] = caption
        self._push(ms)
        self.state["camera"]["cut"] = False

    def card(self, lines, ms):
        """A title or credits card: camera cut with centred text."""
        self.state["camera"]["cut"] = True
        self.state["caption"] = None
        self.state["card"] = list(lines)
        self._push(ms)
        self.state["camera"]["cut"] = False
        self.state.pop("card", None)

    # ---- rendering ----------------------------------------------------
    def items_at(self, spec, name):
        layer, items = self.groups[name]
        dx, dy = spec["offset"].get(name, (0, 0))
        px, py = spec["camera"].get("pan", (0, 0))
        dx, dy = dx - px, dy - py
        if (dx, dy) != (0, 0):
            items = [moved(it, dx, dy) for it in items]
        return items

    def render(self, spec, check=True):
        im = Image.new("RGB", (pp.W * pp.SS, pp.H * pp.SS), pp.BG)
        d = ImageDraw.Draw(im)
        cam = spec["camera"]
        if not cam["cut"]:
            for layer in ("ink", "sticky"):
                names = [n for n in self.order if self.groups[n][0] == layer]
                for fills_only in (True, False):
                    for n in names:
                        paint_budget(d, self.items_at(spec, n), spec["reveal"].get(n, 0), fills_only)
            if spec.get("head"):
                n = spec["head"]
                h = head_at(self.items_at(spec, n), spec["reveal"].get(n, 0))
                if h:
                    r = 4 * pp.SS
                    d.ellipse([h[0] * pp.SS - r, h[1] * pp.SS - r, h[0] * pp.SS + r, h[1] * pp.SS + r], fill=pp.WARM)
            f = cam["flip"] % 2
            if f:
                im = _flip_view(im, f)
                d = ImageDraw.Draw(im)
        self._title(d)
        if spec.get("card"):
            lines = spec["card"]
            y = pp.H / 2 - 18 * len(lines)
            for ln in lines:
                d.text((pp.W / 2 * pp.SS, y * pp.SS), ln, font=pp.font("title"), fill=pp.INK, anchor="mt")
                y += 36
        if spec.get("caption"):
            self._caption(im, d, spec["caption"], check)
        if check and not cam["cut"]:
            self._check_points(spec)
        return im.resize((pp.W, pp.H), Image.LANCZOS)

    def _title(self, d):
        d.text(pp.P(30, 14), self.title, font=pp.font("title"), fill=pp.INK)
        tw = d.textlength(self.title, font=pp.font("title")) / pp.SS
        d.line([pp.P(30, 46), pp.P(30 + tw + 12, 46)], fill=pp.DIM, width=2 * pp.SS)
        if self.subtitle:
            d.text(pp.P(30, 52), self.subtitle, font=pp.font("small"), fill=pp.DIM)

    def _caption(self, im, d, text, check):
        f = pp.font("caption")
        tw = d.textlength(text, font=f) / pp.SS
        x = (pp.W - tw) / 2
        y = pp.CAPTION_TOP + 10
        if check:
            box = im.crop((int((x - 6) * pp.SS), int((y - 6) * pp.SS), int((x + tw + 6) * pp.SS), int((y + 26) * pp.SS)))
            if any(px != pp.BG for px in (box.get_flattened_data() if hasattr(box, 'get_flattened_data') else box.getdata())):
                self.problems.append(("caption over ink", text))
            if x < 4:
                self.problems.append(("caption too wide", text))
            missing = [c for c in text if not _has_glyph(c)]
            if missing:
                self.problems.append(("missing glyph", "".join(missing)))
        d.text(pp.P(x, y), text, font=f, fill=pp.INK)

    def _check_points(self, spec):
        for n in self.order:
            if spec["reveal"].get(n, 0) == 0:
                continue
            for it in self.items_at(spec, n):
                pts = list(it.points)
                if it.kind == "label" and it.text:
                    tw = pp.font(it.fkind).getlength(it.text) / pp.SS
                    x0 = it.xy[0] - (tw / 2 if it.anchor[0] == "m" else 0)
                    pts += [(x0, it.xy[1]), (x0 + tw, it.xy[1])]
                panned = "pan" in spec["camera"]
                for (x, y) in pts:
                    if panned and (x < -40 or x > pp.W + 40):
                        continue          # elsewhere on the infinite sheet, out of the camera's window
                    if not panned and (x < 3 or y < 3 or x > pp.W - 3 or y > pp.H - 3):
                        self.problems.append(("off frame", n)); break
                    if y < pp.TITLE_ZONE_Y and x < 30 + 14 + 300:
                        self.problems.append(("on title", n)); break
                    if y > pp.CAPTION_TOP:
                        self.problems.append(("in caption bar", n)); break

    # ---- output -------------------------------------------------------
    def frames(self, check=True):
        """Render, merging consecutive identical specs and summing delays."""
        merged = []
        for spec, ms in self.specs:
            if merged and merged[-1][0] == spec:
                merged[-1] = (spec, merged[-1][1] + ms)
            else:
                merged.append((spec, ms))
        self.problems = []
        out = [(self.render(s, check), ms) for s, ms in merged]
        # identical pictures from different specs merge too
        final = []
        for im, ms in out:
            if final and final[-1][0].tobytes() == im.tobytes():
                final[-1] = (final[-1][0], final[-1][1] + ms)
            else:
                final.append((im, ms))
        return final

    def save(self, path):
        fr = self.frames()
        save(fr, path)
        uniq = sorted(set(self.problems))
        return len(fr), sum(ms for _, ms in fr), uniq


def _flip_view(im, f):
    """Camera view of the whole board turning over: squash to an edge, then
    open mirrored. f in (0, 2)."""
    w, h = im.size
    phase = f if f <= 1 else f - 1
    scale = abs(math.cos(math.pi * phase))
    mirrored = (f > 0.5 and f <= 1.5)
    src = im.transpose(Image.FLIP_LEFT_RIGHT) if mirrored else im
    nw = max(2, int(w * scale))
    squashed = src.resize((nw, h), Image.LANCZOS)
    out = Image.new("RGB", (w, h), pp.BG)
    out.paste(squashed, ((w - nw) // 2, 0))
    return out


_cmap = None


def _has_glyph(c):
    global _cmap
    if _cmap is None:
        from fontTools.ttLib import TTFont
        _cmap = TTFont(pp.FONT_DIR + "DejaVuSansMono.ttf").getBestCmap()
    return c in " " or ord(c) in _cmap


# ==========================================================================
# PART 7. EXPORT: one shared palette
# ==========================================================================
# One shared palette built from the palette colours, each mixed
# with the black paper at fixed strengths, so antialiased edges and faded
# accents snap to the right family and unchanged pixels keep their index.

STRENGTHS = [0.12, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0]


def palette_image():
    cols = [pp.BG]
    for c in pp.PALETTE_COLOURS:
        for s in STRENGTHS:
            cols.append(tuple(int(round(pp.BG[i] + (c[i] - pp.BG[i]) * s)) for i in range(3)))
    seen, uniq = set(), []
    for c in cols:
        if c not in seen:
            seen.add(c); uniq.append(c)
    flat = [v for c in uniq for v in c]
    flat += [0] * (768 - len(flat))
    pal = Image.new("P", (1, 1))
    pal.putpalette(flat)
    return pal, uniq


def save(frames, path):
    pal, _ = palette_image()
    q = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im, _ in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=[ms for _, ms in frames],
              loop=0, optimize=False, disposal=1)



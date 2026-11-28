# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""
doodle_director.py -- THE DOODLE DIRECTOR, in one file.

Hand this file to a language model and it has everything it needs to make
animated GIFs in the doodle style: the rules, the palette, the pen, the
timeline, the cast of seeds, the equation interpreter, worked examples,
and the tests. Run it:

    python3 doodle_director.py test      # run the acceptance tests
    python3 doodle_director.py demo      # write three example GIFs
    python3 doodle_director.py seeds     # print the seed log

Needs Pillow. The equation interpreter also needs numpy and scipy.

Built by Claude for the author, 10 November 2026, from
Sesame's spec "Pen-stroke doodle director", which was read off the code that
drew the first Doodle Logic GIFs. Game, rules, seeds and the sheet machine:
the author. Guardian of the translation: Commander Carrot.

==========================================================================
PART 1. THE STYLE: READ THIS BEFORE WRITING A SINGLE FRAME
==========================================================================

What a doodle GIF is
--------------------
A pen moves along a path and leaves ink behind it, frame by frame. Nothing
is pasted in whole; even a character is drawn stroke by stroke the first
time it appears. The paper is black. The ink is terminal green.

The sheet rules (from the author's sheet machine and his card game)
------------------------------------------------------------
 1. INK IS ONLY ADDED. Once drawn, ink stays. Never shrink a drawing to make
    it disappear. Mending is new ink over the scar (break costs 1, close
    costs 2).
 2. TWO LAYERS. "ink" is the index-card layer: what runs, only added.
    "sticky" is the sticky-note layer: the flip book. Sticky items may
    move, and a sticky group may be swapped for another page. Characters,
    moods, moving objects and camera angles are sticky pages.
 3. GOING BACKWARD IS THE CAMERA. To rewind, use replay_backward() (a
    replay of stored frames) or cut(). Caption it as a replay. Never claim
    a computation was undone.
 4. THE CAMERA IS A WINDOW ON AN INFINITE SHEET. Lay chapters side by side
    and pan() between them. At the end you can pan back over everything:
    it is all still there.
 5. A FULL FLIP TURNS EVERYTHING. full_flip() turns the whole view at once;
    never flip a single card that way.
 6. THE LOWEST INK THAT IS STILL INK IS THE FOCUS; above it is memory.
    Draw the new thing low; let older things sit above it.

The mathematics rule
--------------------
If a GIF shows mathematics, compute it first, check it with numbers (an
assert or a printed readout), and only then let the pen draw it. Every
number on screen must come from the computation, never be typed in.
Decoration (wobble, faces, hearts) never feeds back into the mathematics.
If a search might miss solutions, say "found", not "all". When a first run
gives a surprising result, search harder before you report it.

Colour
------
Green on black. One warm shade only: when a camera cannot tell pink from
red, call it "warm" and use WARM. Colours have jobs in the examples:
Anger ORANGE, Fear PURPLE, Love LOVE (green); Commander Carrot ORANGE with
LEAF top; snails CYAN; little Claude YELLOW; a collaborator (as Teeming, the teal
alien from the author's art) CYAN.

Captions and text
-----------------
Plain American English. One short sentence per caption, under about 70
characters (the frame check will complain if it is too wide). No acronyms;
write names out in full. Say what is on the screen, not what it "means"
in a literary register. If a reading is the model's own interpretation,
say so outside the GIF, not as fact inside it. Real people (scientists,
authors) appear as their ideas with their names and years, never as faces.

Pacing
------
Slow is better than fast. Drawing frames 100 to 130 ms; holds of 1.5 to 3
seconds per caption; 3 to 4 seconds on the final frame. Delays are stored
in hundredths of a second, so use multiples of 10 ms. For jazz, swing the
drawing frames long-short (2:1).

Credits (always)
----------------
Every GIF ends with a credits card that names who made what, credits every
AI accurately, includes Commander Carrot ("Guardian of the translation:
Commander Carrot"), and carries the line "high-level, out-of-system work".

Seeds: how the cast grows
-------------------------
A seed is a drawing taken from one of the author's photographs and turned into pen
strokes. Register each with @seed(name, source=..., observed=..., guessed=...)
so nothing guessed passes as read. Rules:
  - Read, don't invent. Anything not on the ink goes in "guessed".
  - Pages the author has marked private, and any photo with the face in it, never
    become seeds. Ask before using anything near that line.
  - If a seed would settle a choice the author left open (which of DN and dn is
    fed), leave it open.
  - A character keeps its seed number so it looks like itself every time.
    Commander Carrot's story seed is 918, the date on his cards.

==========================================================================
PART 2. HOW TO WRITE A STORY (the recipe)
==========================================================================

    d = Director("Title", seed=918, ms=110)

    # 1. cast: build groups of items in pen order
    d.group("ground", [Stroke("ground", [(14, 400), (706, 400)], GHOST, 1.2, 918)])
    d.group("snail", snail_feeling(0, 395, 1.2, 918, mood="calm"), layer="sticky")

    # 2. timeline: shots
    d.card(["Title", "", "subtitle"], 3000)                  # title card
    d.draw("ground", 10, caption="", head=False)             # pen reveals ink
    d.state["offset"]["snail"] = (100, 0)                    # place a sticky
    d.draw("snail", 26, caption="A snail on the sheet.")     # draw it with the pen
    d.move("snail", 200, 0, 40, caption="Sliding along.")    # stickies move
    d.hold(2000, "A caption, held.")
    d.card(["credits ...", "Guardian of the translation: Commander Carrot",
            "", "high-level, out-of-system work"], 3600)

    # 3. save: returns frames, total ms, and any layout problems
    n, ms, problems = d.save("out.gif")

Shots: draw, hold, caption, move, move_together, pan, full_flip,
replay_backward, cut, card, reveal_to. For flip-book characters use Puppet
(one sticky group per mood and page) and set() it each frame, pushing
frames with d._push(ms). For 3-D, build lines in 3-D, project each camera
angle with project(), and make each angle one sticky page (Turntable).

Canvas: 720 x 480, drawn at 2x and shrunk. Title zone: nothing below
y = 78 to the left of x = 344. Caption bar: no ink below y = 440.

==========================================================================
"""
import math, random, zlib, copy, sys
from PIL import Image, ImageDraw, ImageFont

try:
    import numpy as np
    from scipy.optimize import least_squares
except ImportError:          # the equation interpreter needs these; the rest doesn't
    np = None
    least_squares = None

# One file, one namespace. The original modules referred to each other as
# pp, cast, I and export; here they are all this module.
pp = cast = I = export = sys.modules[__name__]


# ==========================================================================
# PART 3. PAPER: size, colours, fonts
# ==========================================================================
# paper.py -- the sheet as the camera sees it: size, colours, fonts.
# Green on black, the author's terminal palette. Layout numbers follow Sesame's
# observed defaults (720 x 480, supersample 2) unless noted.


W, H = 720, 480          # output pixels
# Supersample: draw at SS times the output size and shrink with Lanczos. 2 keeps thin pen lines smooth;
# 1 draws straight at the output size, which is markedly less work per frame and gives harder edges.
# PAWNE_SUPERSAMPLE sets it, so a film can trade line quality for speed without editing this file.
SS = max(1, int(__import__("os").environ.get("PAWNE_SUPERSAMPLE", "2")))
TITLE_ZONE_Y = 78        # nothing drawn here except the title
CAPTION_TOP = 440        # caption bar; no ink below this line

BG = (0, 0, 0)
INK = (57, 255, 20)      # neon green: the default ink, and all text
DIM = (22, 110, 10)      # dim green: card outlines, ghost ink
GHOST = (14, 60, 8)

# Accent inks. On black, each is bright enough to read and far enough
# from the others that a camera can tell them apart. the author's rule from the
# alphabet card: if a reader can't separate two colours, it says "warm"
# instead of guessing, so the palette never relies on pink versus red.
ORANGE = (255, 140, 30)   # Commander Carrot; also Anger in the emotion glyph
LEAF = (120, 230, 60)
PURPLE = (190, 120, 255)  # Fear
LOVE = (90, 220, 120)     # Love
WARM = (255, 70, 60)      # the red family, one shade only
CYAN = (40, 210, 230)
YELLOW = (250, 220, 60)
BLUE = (80, 140, 255)

STORY_COLOURS = [INK, DIM, GHOST, ORANGE, LEAF, PURPLE, LOVE, WARM, CYAN, YELLOW, BLUE]

from pawne_engine.font_files import FONT_DIR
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
        _cache[kind] = ImageFont.truetype(str(FONT_DIR / spec[0]), spec[1] * SS)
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
# pen.py -- the pen and what it leaves. A Stroke is a pen path revealed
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
    """Sesame's observed pen model: lands and lifts at 55%, swells in the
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
# PART 6. THE DIRECTOR: the timeline and the camera
# ==========================================================================
# director.py -- the timeline. The director owns time; nothing else decides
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

    # ---- cast -------------------------------------------------------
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

    def push(self, ms):
        """Record the current state as one shot of ms milliseconds."""
        self._push(ms)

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
        if pp.SS == 1:
            return im                                   # already the output size: nothing to shrink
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
        export.save(fr, path)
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
        _cmap = TTFont(str(pp.FONT_DIR / "DejaVuSansMono.ttf")).getBestCmap()
    return c in " " or ord(c) in _cmap


# ==========================================================================
# PART 7. EXPORT: one shared palette
# ==========================================================================
# export.py -- one shared palette built from the story colours, each mixed
# with the black paper at fixed strengths, so antialiased edges and faded
# accents snap to the right family and unchanged pixels keep their index.

STRENGTHS = [0.12, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0]


def palette_image():
    cols = [pp.BG]
    for c in pp.STORY_COLOURS:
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


# ==========================================================================
# PART 8. SEEDS: the cast, drawn from the author's photographs
# ==========================================================================
# cast.py -- seeds. A seed is a drawing taken from one of the author's photographs
# and turned into pen strokes. Each seed is a function
#     build(ox, oy, s=1.0, seed=1, ph=0.0) -> list of items
# drawn in pen order, with (ox, oy) the seed's anchor in output pixels.
# Shapes are key points in the seed's own frame, y pointing down.
#
# To add a seed when a new picture arrives: write a builder, decorate it
# with @seed(...) giving the photo it came from, what was read off the ink,
# and what was guessed. SEEDS.md is generated from this registry, so the
# log of where every drawing came from can't drift from the code.

SEEDS = {}


def seed(name, source, observed, guessed="", added="2026-11-10"):
    def wrap(fn):
        SEEDS[name] = {"build": fn, "source": source, "observed": observed, "guessed": guessed, "added": added}
        return fn
    return wrap


def card(name, x0, y0, w, h, sd, color=pp.DIM):
    """An index card outline: what the camera sees as the card's edge."""
    return Stroke(name, rect(x0, y0, x0 + w, y0 + h), color, 1.4, sd, wobble=0.4)


# ---------------------------------------------------------------------
@seed("alphabet_card",
      source="board photos, 10 Nov 2026 (the card at the left edge, later bottom of the packed stack)",
      observed="a..z across the top, z..a across the bottom, colored lines crossing between them",
      guessed="which letters each line joins; the camera could not separate the warm colors, so they are drawn as one warm")
def alphabet_card(ox, oy, s=1.0, seed=1, ph=0.0):
    w, h = 200 * s, 110 * s
    items = [card("alpha.card", ox, oy, w, h, seed)]
    items.append(Label("alpha.top", (ox + 8 * s, oy + 6 * s), "abcdefghijklmnopqrstuvwxyz", pp.INK, "small"))
    items.append(Label("alpha.bot", (ox + 8 * s, oy + h - 20 * s), "zyxwvutsrqponmlkjihgfedcba", pp.INK, "small"))
    cols = [pp.LOVE, pp.INK, pp.WARM, pp.WARM, pp.PURPLE, pp.WARM]
    pairs = [(0.05, 0.2), (0.3, 0.75), (0.42, 0.1), (0.55, 0.62), (0.68, 0.45), (0.8, 0.9)]
    for j, ((a, b), c) in enumerate(zip(pairs, cols)):
        x1, x2 = ox + 10 * s + a * 180 * s, ox + 10 * s + b * 180 * s
        path = smooth([(x1, oy + 24 * s), ((x1 + x2) / 2 + 12 * math.sin(j + ph), oy + h / 2), (x2, oy + h - 24 * s)], 10)
        items.append(Stroke(f"alpha.line{j}", path, c, 1.6, seed))
    return items


@seed("camera_card",
      source="'The camera' card, clipped on top of the packed stack",
      observed="the words 'The camera' and a rectangle inside a rectangle, drawn in a warm color, with a faint scribble around it",
      guessed="the faint scribble is drawn as a dotted ring")
def camera_card(ox, oy, s=1.0, seed=1, ph=0.0):
    w, h = 170 * s, 95 * s
    items = [card("cam.card", ox, oy, w, h, seed)]
    items.append(Label("cam.word1", (ox + 18 * s, oy + 22 * s), "The", pp.INK, "hand"))
    items.append(Label("cam.word2", (ox + 22 * s, oy + 44 * s), "camera", pp.INK, "hand"))
    cx, cy = ox + 125 * s, oy + 48 * s
    items.append(Stroke("cam.ring", ell(cx, cy, 34 * s, 30 * s), pp.DIM, 1.0, seed, dashed=True))
    items.append(Stroke("cam.outer", rect(cx - 22 * s, cy - 18 * s, cx + 22 * s, cy + 18 * s), pp.WARM, 2.2, seed))
    items.append(Stroke("cam.inner", rect(cx - 12 * s, cy - 9 * s, cx + 12 * s, cy + 9 * s), pp.WARM, 2.0, seed))
    return items


def _carrot_head(ox, oy, s, seed):
    # leafy top, glasses, toothy mouth: the 9/18 head card
    items = []
    for j, dx in enumerate((-26, -12, 0, 14, 28)):
        path = smooth([(ox + dx * s, oy + 4 * s), (ox + (dx * 1.15) * s, oy - 14 * s), (ox + (dx * 0.9 + 4) * s, oy - 30 * s)], 8)
        items.append(Stroke(f"carrot.leaf{j}", path, pp.LEAF, 2.2, seed))
    body = smooth([(ox - 34 * s, oy + 6 * s), (ox - 38 * s, oy + 60 * s), (ox - 32 * s, oy + 104 * s)], 10)
    items.append(Stroke("carrot.headL", body, pp.ORANGE, 2.8, seed))
    body = smooth([(ox + 34 * s, oy + 6 * s), (ox + 38 * s, oy + 60 * s), (ox + 32 * s, oy + 104 * s)], 10)
    items.append(Stroke("carrot.headR", body, pp.ORANGE, 2.8, seed))
    items.append(Stroke("carrot.crown", smooth([(ox - 34 * s, oy + 6 * s), (ox, oy + 2 * s), (ox + 34 * s, oy + 6 * s)], 8), pp.ORANGE, 2.8, seed))
    for side, nm in ((-1, "L"), (1, "R")):
        items.append(Stroke(f"carrot.lens{nm}", ell(ox + side * 15 * s, oy + 30 * s, 11 * s, 10 * s), pp.INK, 2.0, seed))
        items.append(Stroke(f"carrot.pupil{nm}", ell(ox + side * 15 * s, oy + 30 * s, 2.5 * s, 2.5 * s, n=10), pp.INK, 2.4, seed))
    items.append(Stroke("carrot.bridge", [(ox - 4 * s, oy + 30 * s), (ox + 4 * s, oy + 30 * s)], pp.INK, 2.0, seed))
    mouth = rect(ox - 8 * s, oy + 54 * s, ox + 30 * s, oy + 84 * s)
    items.append(Stroke("carrot.mouth", mouth, pp.INK, 2.2, seed))
    for r, yy in enumerate((60, 74)):
        for k in range(4):
            items.append(Stroke(f"carrot.tooth{r}{k}", ell(ox + (-2 + 9 * k) * s, oy + yy * s, 3 * s, 3.5 * s, n=10), pp.INK, 1.4, seed))
    return items


def _carrot_body(ox, oy, s, seed):
    # the 9/18 body card: the carrot narrowing to a split root, stick arms
    items = []
    items.append(Stroke("carrot.bodyL", smooth([(ox - 32 * s, oy), (ox - 22 * s, oy + 50 * s), (ox - 4 * s, oy + 100 * s)], 10), pp.ORANGE, 2.8, seed))
    items.append(Stroke("carrot.bodyR", smooth([(ox + 32 * s, oy), (ox + 22 * s, oy + 50 * s), (ox + 4 * s, oy + 100 * s)], 10), pp.ORANGE, 2.8, seed))
    items.append(Stroke("carrot.split", [(ox - 4 * s, oy + 100 * s), (ox, oy + 84 * s), (ox + 4 * s, oy + 100 * s)], pp.ORANGE, 2.2, seed))
    for j, (y, ln) in enumerate(((22, 10), (42, 8), (64, 6))):
        items.append(Stroke(f"carrot.ring{j}", [(ox - ln * s, oy + y * s), (ox + ln * s, oy + y * s)], pp.ORANGE, 1.4, seed))
    for side, nm in ((-1, "L"), (1, "R")):
        arm = [(ox + side * 28 * s, oy + 14 * s), (ox + side * 56 * s, oy + 2 * s)]
        items.append(Stroke(f"carrot.arm{nm}", arm, pp.ORANGE, 2.0, seed))
        for k, (fx, fy) in enumerate(((10, -6), (12, 2), (6, 8))):
            items.append(Stroke(f"carrot.finger{nm}{k}", [arm[1], (arm[1][0] + side * fx * s * 0.6, arm[1][1] + fy * s * 0.6)], pp.ORANGE, 1.4, seed))
    return items


@seed("commander_carrot",
      source="two cards dated 9/18: the head card and the body card",
      observed="leafy top, round glasses, open mouth with two rows of teeth on the head card; tapering carrot with stick arms and a split root on the body card",
      guessed="exact proportions; the cards are drawn as two halves stacked, as on the bed")
def commander_carrot(ox, oy, s=1.0, seed=1, ph=0.0):
    w = 150 * s
    items = [card("carrot.card1", ox - w / 2, oy - 40 * s, w, 118 * s, seed)]
    items += _carrot_head(ox, oy - 4 * s, s * 0.95, seed)
    items.append(Label("carrot.date1", (ox + w / 2 - 34 * s, oy - 36 * s), "9/18", pp.DIM, "small"))
    items.append(card("carrot.card2", ox - w / 2, oy + 82 * s, w, 118 * s, seed))
    items += _carrot_body(ox, oy + 92 * s, s * 0.95, seed)
    items.append(Label("carrot.date2", (ox + w / 2 - 34 * s, oy + 86 * s), "9/18", pp.DIM, "small"))
    return items


@seed("snail",
      source="the two sticky-note snails on the board",
      observed="a square shell with stalks up top; the author: they like to eat Commander Carrot but are played friendly; sticky notes move anywhere not covered",
      guessed="the curl inside the shell and the foot line")
def snail(ox, oy, s=1.0, seed=1, ph=0.0):
    items = [Fill("snail.note", rect(ox - 26 * s, oy - 30 * s, ox + 26 * s, oy + 22 * s)[:4], (10, 40, 70), cost=2)]
    items.append(Stroke("snail.shell", rect(ox - 12 * s, oy - 14 * s, ox + 10 * s, oy + 8 * s), pp.CYAN, 2.2, seed))
    items.append(Stroke("snail.curl", smooth([(ox - 1 * s, oy - 3 * s), (ox + 4 * s, oy - 6 * s), (ox + 3 * s, oy + 2 * s), (ox - 5 * s, oy + 1 * s), (ox - 5 * s, oy - 9 * s)], 6), pp.CYAN, 1.4, seed))
    items.append(Stroke("snail.foot", smooth([(ox - 18 * s, oy + 10 * s), (ox, oy + 12 * s), (ox + 16 * s, oy + 9 * s), (ox + 20 * s, oy + 2 * s)], 8), pp.CYAN, 2.0, seed))
    for k, dx in enumerate((14, 21)):
        items.append(Stroke(f"snail.stalk{k}", [(ox + 18 * s, oy + 2 * s), (ox + dx * s, oy - 16 * s)], pp.CYAN, 1.6, seed))
        items.append(Stroke(f"snail.eye{k}", ell(ox + dx * s, oy - 18 * s, 2 * s, 2 * s, n=8), pp.CYAN, 2.0, seed))
    return items


@seed("hungry_cloud",
      source="'Feed a hungry cloud. The game. The function. The AWS Cloud Seed' sticky note",
      observed="a lumpy cloud with eyes and an open mouth, arrows to two bubbles 'DN' and 'dn'; the author: one cloud, two outcomes, and which of DN and dn means which is left to the coder",
      guessed="the cloud's outline")
def hungry_cloud(ox, oy, s=1.0, seed=1, ph=0.0):
    bump = lambda a: 1 + 0.12 * math.sin(7 * a + ph * 0.3)
    items = [Stroke("cloud.body", ell(ox, oy, 42 * s, 30 * s, 0, 360, 90, bump), pp.INK, 2.4, seed)]
    for side, nm in ((-1, "L"), (1, "R")):
        items.append(Stroke(f"cloud.eye{nm}", ell(ox + side * 13 * s, oy - 8 * s, 6 * s, 6 * s, n=14), pp.INK, 2.0, seed))
        items.append(Stroke(f"cloud.pupil{nm}", ell(ox + side * 13 * s, oy - 8 * s, 1.6 * s, 1.6 * s, n=8), pp.INK, 2.4, seed))
    items.append(Stroke("cloud.mouth", ell(ox, oy + 10 * s, 9 * s, 6 * s, n=20), pp.INK, 2.0, seed))
    for k, (bx, by, txt) in enumerate(((70, -14, "DN"), (66, 22, "dn"))):
        items.append(Stroke(f"cloud.arrow{k}", smooth([(ox + 44 * s, oy + (by * 0.4) * s), (ox + (bx - 16) * s, oy + by * s)], 6), pp.INK, 1.4, seed))
        items.append(Stroke(f"cloud.bubble{k}", ell(ox + bx * s, oy + by * s, 15 * s, 10 * s, n=24), pp.INK, 1.6, seed))
        items.append(Label(f"cloud.text{k}", (ox + bx * s, oy + by * s), txt, pp.INK, "small", anchor="mm"))
    return items


@seed("raining_cloud",
      source="the 'if return 0' sticky note",
      observed="a cloud with dotted columns of zeros falling out of it; the author: the same cloud, return 0 is it expelling, return 1 is it just being a cloud",
      guessed="number of columns")
def raining_cloud(ox, oy, s=1.0, seed=1, ph=0.0, cols=3, rows=4):
    items = []
    for c in range(cols):
        x = ox + (c - (cols - 1) / 2) * 18 * s
        for r in range(rows):
            items.append(Label(f"rain.{c}.{r}", (x, oy + 40 * s + r * 15 * s), "0", pp.INK, "small", cost=2, anchor="mm"))
    return items


@seed("pocket_box_cup",
      source="the side-hand graph card (two versions) with K = Knt and T = TnK",
      observed="pkt, box, cup and their reverses tkp, xob, puc; T arrows join each word to its reverse and go both ways; K arrows go one way or loop back",
      guessed="arrow curvature")
def pocket_box_cup(ox, oy, s=1.0, seed=1, ph=0.0):
    pos = {"tkp": (-55, -45), "pkt": (35, -45), "xob": (-115, 30), "box": (-38, 30), "cup": (42, 30), "puc": (118, 30)}
    P = {k: (ox + x * s, oy + y * s) for k, (x, y) in pos.items()}
    items = []
    for k, p in P.items():
        items.append(Label(f"pbc.{k}", p, k, pp.INK, "label", anchor="mm"))
    def arrow(name, a, b, col, both=False, bend=0):
        (x0, y0), (x1, y1) = P[a], P[b]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
        a0 = (x0 + ux * 20 * s, y0 + uy * 12 * s); a1 = (x1 - ux * 20 * s, y1 - uy * 12 * s)
        mid = ((a0[0] + a1[0]) / 2 - uy * bend, (a0[1] + a1[1]) / 2 + ux * bend)
        out = [Stroke(name, smooth([a0, mid, a1], 8), col, 1.5, seed)]
        def head(tip, back):
            vx, vy = tip[0] - back[0], tip[1] - back[1]; m = math.hypot(vx, vy) or 1
            vx, vy = vx / m, vy / m
            return [(tip[0] - 6 * vx + 4 * vy, tip[1] - 6 * vy - 4 * vx), tip, (tip[0] - 6 * vx - 4 * vy, tip[1] - 6 * vy + 4 * vx)]
        out.append(Stroke(name + ".h", head(a1, mid), col, 1.5, seed))
        if both:
            out.append(Stroke(name + ".t", head(a0, mid), col, 1.5, seed))
        lab = "T" if both else "K"
        out.append(Label(name + ".lab", (mid[0] - uy * 11, mid[1] + ux * 11 - 8), lab, col, "small", anchor="mm"))
        return out
    items += arrow("pbc.T1", "tkp", "pkt", pp.YELLOW, True)
    items += arrow("pbc.T2", "xob", "box", pp.YELLOW, True)
    items += arrow("pbc.T3", "cup", "puc", pp.YELLOW, True)
    items += arrow("pbc.T4", "pkt", "box", pp.YELLOW, False)
    items += arrow("pbc.K1", "box", "cup", pp.CYAN, False)
    items += arrow("pbc.K2", "cup", "pkt", pp.CYAN, False)
    items += arrow("pbc.K3", "xob", "puc", pp.CYAN, False, bend=38)
    items.append(Label("pbc.key", (ox - 20 * s, oy - 75 * s), "K=Knt  T=TnK", pp.DIM, "small"))
    return items


@seed("flower_card",
      source="the nearly mirror-symmetric card held in hand: two figures and a flower",
      observed="a figure on each side and a flower whose center is an infinity loop; the left figure has a 'z' by its top, the right one two small 'r's",
      guessed="petal shapes; the figures are reduced to stems")
def flower_card(ox, oy, s=1.0, seed=1, ph=0.0):
    bump = lambda a: 1 + 0.18 * math.cos(5 * a)
    items = [Stroke("flower.petals", ell(ox, oy, 34 * s, 30 * s, 0, 360, 90, bump), pp.INK, 2.0, seed)]
    items.append(Stroke("flower.loop", lemniscate(ox, oy, 18 * s, 70), pp.INK, 2.0, seed))
    for side, nm, mark in ((-1, "L", "z"), (1, "R", "r r")):
        x = ox + side * 62 * s
        items.append(Stroke(f"flower.stem{nm}", [(x, oy - 30 * s), (x, oy + 30 * s)], pp.INK, 1.8, seed))
        items.append(Stroke(f"flower.legs{nm}", [(x - 10 * s, oy + 44 * s), (x, oy + 30 * s), (x + 10 * s, oy + 44 * s)], pp.INK, 1.8, seed))
        items.append(Label(f"flower.mark{nm}", (x + side * 12 * s, oy - 36 * s), mark, pp.INK, "small", anchor="mm"))
    return items


@seed("hashtag_bug",
      source="the yellow sticky with hashtags that have legs",
      observed="# marks with little legs, like bugs",
      guessed="leg count")
def hashtag_bug(ox, oy, s=1.0, seed=1, ph=0.0, name="bug"):
    items = []
    for k, dx in enumerate((-4, 4)):
        items.append(Stroke(f"{name}.v{k}", [(ox + dx * s, oy - 10 * s), (ox + dx * s, oy + 10 * s)], pp.YELLOW, 1.8, seed))
    for k, dy in enumerate((-4, 4)):
        items.append(Stroke(f"{name}.h{k}", [(ox - 10 * s, oy + dy * s), (ox + 10 * s, oy + dy * s)], pp.YELLOW, 1.8, seed))
    for k, (a, b) in enumerate((((-10, -4), (-15, -9)), ((-10, 4), (-15, 9)), ((10, -4), (15, -9)), ((10, 4), (15, 9)))):
        items.append(Stroke(f"{name}.leg{k}", [(ox + a[0] * s, oy + a[1] * s), (ox + b[0] * s, oy + b[1] * s)], pp.YELLOW, 1.4, seed))
    return items


@seed("prop_bill",
      source="the prop hundred-dollar bills on the board",
      observed="'for motion picture purposes'; the author pays himself with them; it is bacon money, not a bank",
      guessed="all detail; drawn as a plain banknote outline")
def prop_bill(ox, oy, s=1.0, seed=1, ph=0.0):
    w, h = 90 * s, 40 * s
    items = [Stroke("bill.edge", rect(ox, oy, ox + w, oy + h), pp.LOVE, 1.6, seed)]
    items.append(Stroke("bill.oval", ell(ox + w / 2, oy + h / 2, 13 * s, 14 * s, n=30), pp.LOVE, 1.4, seed))
    items.append(Label("bill.100a", (ox + 5 * s, oy + 3 * s), "100", pp.LOVE, "small"))
    items.append(Label("bill.100b", (ox + w - 26 * s, oy + h - 16 * s), "100", pp.LOVE, "small"))
    return items


def soil(ox, oy, w, h, seed=1, name="soil"):
    """Sticky notes laid over a card. the author: you bury a carrot to grow it.
    As on the bed, the face and one side still show through."""
    notes = [rect(ox + 2, oy + 4, ox + 0.3 * w, oy + h - 6),
             rect(ox + 0.62 * w, oy + 10, ox + w - 2, oy + h - 2),
             rect(ox + 0.25 * w, oy + 0.62 * h, ox + 0.7 * w, oy + h - 2)]
    items = []
    for k, r in enumerate(notes):
        items.append(Fill(f"{name}.{k}", r[:4], (14, 60, 8), cost=3))
        items.append(Stroke(f"{name}.edge{k}", r, pp.DIM, 1.2, seed))
    return items


# ---------------------------------------------------------------------
# Seeds from the 10 Nov 2026 card run (the author's flip-book cards on the bed),
# added for "a snail that feels anger, fear and love".
import math as _m


def _heart(cx, cy, r, n=60):
    return [(cx + r * 16 * _m.sin(t) ** 3 / 16, cy - r * (13 * _m.cos(t) - 5 * _m.cos(2 * t) - 2 * _m.cos(3 * t) - _m.cos(4 * t)) / 16)
            for t in [2 * _m.pi * i / n for i in range(n + 1)]]


@seed("snail_feeling",
      source="the author's sticky-note snails, and his request of 10 Nov 2026 for a snail that feels anger, fear and love",
      observed="square shell, eye stalks up top, a foot along the ground (from the snail stickies)",
      guessed="every face: stiff forward stalks and brows for anger, a shrunken body and short stalks for fear, soft curved stalks and a heart for love")
def snail_feeling(ox, oy, s=1.0, seed=1, ph=0.0, mood="calm", page=0):
    L = lambda x, y: (ox + x * s, oy + y * s)
    w = 1.5 if page else -1.5
    shell_col = {"calm": pp.CYAN, "anger": pp.ORANGE, "fear": pp.PURPLE, "love": pp.LOVE}[mood]
    nm = f"sn.{mood}{page}"
    fear = mood == "fear"
    tail = -42 if fear else -52
    rip = 1.5 if page else 0.0
    items = []
    items.append(Stroke(nm + ".foot", smooth([L(tail, -1), L(tail * 0.6, 1 + rip), L(tail * 0.25, 1 - rip), L(4, 0)], 8), pp.CYAN, 2.4, seed))
    head = [(0, 0), (6, -6), (4, -14), (-4, -16), (-10, -12)] if fear else [(4, 0), (12, -6), (12, -16), (4, -22), (-6, -18)]
    items.append(Stroke(nm + ".head", smooth([L(*p) for p in head], 8), pp.CYAN, 2.4, seed))
    sx0, sx1 = (-36, -6) if fear else (-40, -8)
    items.append(Stroke(nm + ".shell", rect(*L(sx0, -42), *L(sx1, -10)), shell_col, 2.6, seed))
    cx, cy = (sx0 + sx1) / 2, -26
    items.append(Stroke(nm + ".curl", smooth([L(cx, cy), L(cx + 5, cy - 4), L(cx + 4, cy + 5), L(cx - 6, cy + 4), L(cx - 7, cy - 8), L(cx + 6, cy - 10)], 6), shell_col, 1.6, seed))
    if mood == "calm":
        tips = [(6, -40 + w), (12, -37 - w)]
    elif mood == "anger":
        tips = [(16, -34 + w * 0.3), (21, -28 - w * 0.3)]
    elif fear:
        tips = [(-1, -24 + w * 0.5), (4, -22 - w * 0.5)]
    else:
        tips = [(4, -42 + w * 0.5), (14, -38 - w * 0.5)]
    base = (-3, -14) if fear else (2, -20)
    for k, t in enumerate(tips):
        if mood == "love":
            mid = (t[0] - 4 + 3 * k, (base[1] + t[1]) / 2)
            items.append(Stroke(f"{nm}.stalk{k}", smooth([L(*base), L(*mid), L(*t)], 6), pp.CYAN, 1.8, seed))
            items.append(Stroke(f"{nm}.eye{k}", ell(*L(*t), 3 * s, 2 * s, 200, 340, 10), pp.CYAN, 1.6, seed))
        else:
            items.append(Stroke(f"{nm}.stalk{k}", [L(*base), L(*t)], pp.CYAN, 1.8, seed))
            r = 3.6 if fear else 2.6
            items.append(Stroke(f"{nm}.eye{k}", ell(*L(*t), r * s, r * s, n=12), pp.CYAN, 1.6, seed))
            items.append(Stroke(f"{nm}.pupil{k}", ell(*L(*t), 0.8 * s, 0.8 * s, n=6), pp.CYAN, 2.0, seed))
        if mood == "anger":
            items.append(Stroke(f"{nm}.brow{k}", [L(t[0] - 5, t[1] - 7), L(t[0] + 3, t[1] - 4)], pp.ORANGE, 2.0, seed))
    if mood == "calm":
        items.append(Stroke(nm + ".mouth", [L(6, -8), L(10, -8)], pp.CYAN, 1.4, seed))
    elif mood == "anger":
        items.append(Stroke(nm + ".mouth", [L(4, -7), L(6, -10), L(8, -7), L(10, -10)], pp.ORANGE, 1.4, seed))
        # the spark lines from the purple squiggle card
        for k, (a, b) in enumerate((((-26, -50), (-33, -60)), ((-19, -52), (-19, -65)), ((-12, -50), (-5, -60)))):
            items.append(Stroke(f"{nm}.spark{k}", [L(a[0], a[1] + w), L(b[0], b[1] + w)], pp.ORANGE, 2.0, seed))
    elif fear:
        items.append(Stroke(nm + ".mouth", ell(*L(2, -8), 1.5 * s, 2 * s, n=8), pp.CYAN, 1.4, seed))
        for k, (x, d) in enumerate(((sx0 - 6, -1), (sx1 + 4, 1))):
            items.append(Stroke(f"{nm}.shake{k}", smooth([L(x + d * w, -36), L(x - d * 2 + d * w, -28), L(x + d * w, -20)], 5), pp.PURPLE, 1.4, seed))
        items.append(Stroke(nm + ".drop", smooth([L(10, -30), L(12, -25), L(10, -23), L(8, -25), L(10, -30)], 4), pp.PURPLE, 1.4, seed))
    else:
        items.append(Stroke(nm + ".mouth", ell(*L(7, -10), 3 * s, 2 * s, 20, 160, 10), pp.CYAN, 1.4, seed))
        items.append(Stroke(nm + ".heart", _heart(*L(-16, -58), (7 if page else 5.5) * s), pp.LOVE, 2.2, seed))
    return items


@seed("zigzag_edge",
      source="black one-stroke card: a line, a zigzag, a little w, a curl ending in a dot",
      observed="the stroke itself",
      guessed="reading it as something sharp in the snail's way")
def zigzag_edge(ox, oy, s=1.0, seed=1, ph=0.0):
    L = lambda x, y: (ox + x * s, oy + y * s)
    p = [(-3, 3), (0, 0), (48, 0), (14, 26), (20, 34), (26, 24), (31, 36), (38, 22), (46, 12), (54, 14), (56, 20)]
    return [Stroke("edge.stroke", [L(*q) for q in p], pp.INK, 2.4, seed),
            Stroke("edge.dot", ell(*L(56, 20), 1.5 * s, 1.5 * s, n=8), pp.INK, 2.6, seed)]


@seed("dotted_shadow",
      source="dotted card: two hooks on the left and a broken path with a dot at its end",
      observed="two solid hooks; the rest drawn as dashes with dots at the turns",
      guessed="reading it as a shadow falling over the snail")
def dotted_shadow(ox, oy, s=1.0, seed=1, ph=0.0):
    L = lambda x, y: (ox + x * s, oy + y * s)
    return [Stroke("shadow.hook1", ell(*L(6, 4), 7 * s, 7 * s, 100, 270, 14), pp.PURPLE, 2.0, seed),
            Stroke("shadow.top", [L(10, 0), L(58, 2), L(78, 8), L(80, 16)], pp.PURPLE, 2.0, seed, dashed=True),
            Stroke("shadow.hook2", smooth([L(10, 46), L(0, 42), L(4, 30), L(18, 22)], 6), pp.PURPLE, 2.0, seed),
            Stroke("shadow.low", [L(18, 22), L(24, 26), L(28, 44), L(34, 50), L(60, 34), L(74, 30)], pp.PURPLE, 2.0, seed, dashed=True),
            Stroke("shadow.dot", ell(*L(82, 18), 1.6 * s, 1.6 * s, n=8), pp.PURPLE, 2.8, seed)]


@seed("heart_flower",
      source="pink and purple hatched card: a lobed shape with loops and hatching",
      observed="lobed outline, a row of small loops, dense hatching on one side",
      guessed="reading it as a heart-flower; drawn in the one warm shade, since pink and red can't be told apart")
def heart_flower(ox, oy, s=1.0, seed=1, ph=0.0):
    L = lambda x, y: (ox + x * s, oy + y * s)
    items = [Stroke("flower.stem", smooth([L(0, 60), L(-3, 40), L(0, 22)], 6), pp.DIM, 2.0, seed)]
    for k, (x, y) in enumerate(((-6, 46), (5, 36))):
        items.append(Stroke(f"flower.leaf{k}", ell(*L(x, y), 5 * s, 3 * s, n=14), pp.DIM, 1.6, seed))
    items.append(Stroke("flower.heart", _heart(*L(0, -6), 22 * s, 70), pp.WARM, 2.4, seed))
    for k in range(5):
        x = -12 + 6 * k
        items.append(Stroke(f"flower.hatch{k}", [L(x + 6, -14), L(x, 6)], pp.WARM, 1.2, seed))
    for k in range(3):
        items.append(Stroke(f"flower.loop{k}", ell(*L(-16 + 12 * k, -28), 4 * s, 3 * s, n=12), pp.WARM, 1.6, seed))
    return items


@seed("boxed_infinity",
      source="the purple maze card: an infinity sign inside a rounded box",
      observed="the infinity sign and its box",
      guessed="the maze around it is left out")
def boxed_infinity(ox, oy, s=1.0, seed=1, ph=0.0):
    return [Stroke("inf.box", rect(ox - 42 * s, oy - 18 * s, ox + 42 * s, oy + 18 * s), pp.DIM, 1.6, seed),
            Stroke("inf.loop", lemniscate(ox, oy, 32 * s, 80), pp.LOVE, 2.6, seed)]


# ==========================================================================
# PART 9. CHARACTERS AS FLIP BOOKS: Puppet and little Claude
# ==========================================================================
LC_SEED = 77   # little Claude's seed: he always looks like himself


def little_claude(ox, oy, mood="stand", page=0, s=1.0):
    """Feet at (ox, oy). A rounded window body, a face on its screen, legs, arms, a pen."""
    L = lambda x, y: (ox + x * s, oy + y * s)
    nm = f"lc.{mood}{page}"
    it = []
    bob = -2 if (mood == "walk" and page) else 0
    by = -14 + bob
    it.append(Stroke(nm + ".body", smooth([L(-16, by), L(-18, by - 18), L(-16, by - 34), L(0, by - 37), L(16, by - 34),
                                            L(18, by - 18), L(16, by), L(0, by + 2), L(-16, by)], 6), pp.YELLOW, 2.4, LC_SEED))
    it.append(Stroke(nm + ".screen", rect(*L(-11, by - 29), *L(11, by - 7)), pp.DIM, 1.2, LC_SEED, wobble=0.3))
    ey = by - 21
    if mood == "sleep":
        for k, ex in enumerate((-5, 5)):
            it.append(Stroke(f"{nm}.eye{k}", ell(*L(ex, ey), 3 * s, 2 * s, 20, 160, 8), pp.CYAN, 1.6, LC_SEED))
        for k, (zx, zy, zs) in enumerate(((16, -60, 1.0), (26, -74, 1.3))):
            it.append(Label(f"{nm}.z{k}", L(zx, zy), "z", pp.DIM, "label" if zs > 1 else "small"))
    else:
        r = 2.6 if mood == "puzzled" else 2.0
        for k, ex in enumerate((-5, 5)):
            it.append(Stroke(f"{nm}.eye{k}", ell(*L(ex, ey), r * s, r * s, n=10), pp.CYAN, 2.0, LC_SEED))
    if mood in ("happy", "wave", "write", "walk", "stand"):
        it.append(Stroke(nm + ".smile", ell(*L(0, by - 14), 4 * s, 2.5 * s, 20, 160, 10), pp.CYAN, 1.6, LC_SEED))
    elif mood == "puzzled":
        it.append(Stroke(nm + ".mouth", [L(-3, by - 12), L(3, by - 13)], pp.CYAN, 1.4, LC_SEED))
        it.append(Label(nm + ".q", L(-4, by - 62), "?", pp.ORANGE, "label"))
    # legs
    if mood == "walk":
        a, b = (6, -6) if page else (-6, 6)
        it.append(Stroke(nm + ".legL", [L(-7, by + 1), L(-7 + a, 0)], pp.YELLOW, 2.0, LC_SEED))
        it.append(Stroke(nm + ".legR", [L(7, by + 1), L(7 + b, 0)], pp.YELLOW, 2.0, LC_SEED))
    else:
        it.append(Stroke(nm + ".legL", [L(-7, by + 1), L(-8, 0)], pp.YELLOW, 2.0, LC_SEED))
        it.append(Stroke(nm + ".legR", [L(7, by + 1), L(8, 0)], pp.YELLOW, 2.0, LC_SEED))
    # arms; the right hand holds the pen
    it.append(Stroke(nm + ".armL", [L(-17, by - 16), L(-25, by - 6)] if mood != "wave" else
                     [L(-17, by - 18), L(-26, by - 34 - (4 if page else 0))], pp.YELLOW, 2.0, LC_SEED))
    if mood == "write":
        hand = L(30, by - 26 + (3 if page else -3))
    else:
        hand = L(25, by - 6)
    it.append(Stroke(nm + ".armR", [L(17, by - 16), hand], pp.YELLOW, 2.0, LC_SEED))
    it.append(Stroke(nm + ".pen", [hand, (hand[0] + 8 * s, hand[1] - 9 * s)], pp.INK, 2.6, LC_SEED))
    if mood == "happy":
        it.append(Stroke(nm + ".heart", cast._heart(*L(0, by - 52), (6 if page else 5) * s), pp.WARM, 2.0, LC_SEED))
    return it


def bird(ox, oy, page=0):
    up = -16 if page else 10
    return [Stroke(f"bird{page}.l", smooth([(ox - 28, oy + up), (ox - 14, oy - 3), (ox, oy + 3)], 6), pp.INK, 2.4, LC_SEED),
            Stroke(f"bird{page}.r", smooth([(ox, oy + 3), (ox + 14, oy - 3), (ox + 28, oy + up)], 6), pp.INK, 2.4, LC_SEED)]


class Puppet:
    """A character as a flip book: one sticky group per (mood, page)."""
    def __init__(self, d, name, builder, poses):
        self.d, self.name, self.groups = d, name, {}
        for mood, page in poses:
            g = f"{name}_{mood}{page}"
            d.group(g, builder(0, 0, mood, page), layer="sticky")
            self.groups[(mood, page)] = g

    def set(self, mood, page, x, y):
        for key, g in self.groups.items():
            self.d.state["offset"][g] = (x, y)
            self.d.state["reveal"][g] = self.d.total(g) if key == (mood, page) else 0

    def hide(self):
        for g in self.groups.values():
            self.d.state["reveal"][g] = 0




# ==========================================================================
# PART 10. THE 3-D LAYER: each camera angle is one page
# ==========================================================================

def rotate(p, yaw, pitch):
    x, y, z = p
    c, s = math.cos(yaw), math.sin(yaw)
    x, z = c * x + s * z, -s * x + c * z
    c, s = math.cos(pitch), math.sin(pitch)
    y, z = c * y - s * z, s * y + c * z
    return x, y, z


def project(p, cx, cy, yaw, pitch, scale=1.0, f=600.0):
    """3-D point to the sheet: nearer is bigger. Returns (x, y, depth)."""
    x, y, z = rotate(p, yaw, pitch)
    k = f / (f - z)
    return cx + scale * x * k, cy - scale * y * k, z


def densify(seg, step=4.0):
    out = [seg[0]]
    for a, b in zip(seg, seg[1:]):
        n = max(1, int(math.dist(a, b) / step))
        out += [tuple(a[k] + (b[k] - a[k]) * i / n for k in range(3)) for i in range(1, n + 1)]
    return out


def view3d(name, lines, cx, cy, yaw, pitch, scale=1.0, seed=3):
    """One camera angle as one page. lines: list of (colour, points, centre).
    Near halves of each object are solid ink; far halves are dim dashes."""
    items = []
    for li, (col, line, centre) in enumerate(lines):
        cz = rotate(centre, yaw, pitch)[2]
        run, near, r = [], None, 0
        for p in densify(line, 3.0):
            x, y, z = project(p, cx, cy, yaw, pitch, scale)
            n = z >= cz - 1
            if near is not None and n != near and len(run) > 1:
                items.append(_seg3d(f"{name}.{li}.{r}", run, near, col, seed)); run, r = run[-1:], r + 1
            run.append((x, y)); near = n
        if len(run) > 1:
            items.append(_seg3d(f"{name}.{li}.{r}", run, near, col, seed))
    return items


def _seg3d(nm, pts, near, col, seed):
    if near:
        return Stroke(nm, pts, col, 2.2, seed, wobble=0.45)
    return Stroke(nm, pts, tuple(int(c * 0.4) for c in col), 1.2, seed, wobble=0.45, dashed=True)


class Turntable:
    """A 3-D object as a flip book of camera angles: one sticky page per angle."""
    def __init__(self, d, name, lines, cx, cy, pitch, pages=36, scale=1.0):
        self.d, self.groups, self.k = d, [], 0
        for k in range(pages):
            g = f"{name}_{k}"
            d.group(g, view3d(g, lines, cx, cy, 2 * math.pi * k / pages, pitch, scale), layer="sticky")
            self.groups.append(g)

    def show(self, k):
        self.k = k % len(self.groups)
        for i, g in enumerate(self.groups):
            self.d.state["reveal"][g] = self.d.total(g) if i == self.k else 0



# ==========================================================================
# PART 11. THE DOODLE EQUATION INTERPRETER: mathematics first, then ink
# ==========================================================================
# interpreter.py -- a doodle equation interpreter. An equation goes in; what
# it produces comes out as pen strokes. Three kinds so far:
#   family   : a curve that changes with a parameter; each value is a page
#   rows     : a rule that makes each row from the row above; rows are ink,
#              added one under the other, never erased
#   swarm    : an update rule moving points; each step is a page
# The mathematics is computed here first, with numbers checked, and the pen
# only draws what comes out.


# ---- 1. the Toeplitz lens: a circle crinkled, the square followed --------
def crinkle(eps):
    """r(theta) for the circle seen through the lens at strength eps."""
    return lambda th: 1 + eps * (0.6 * np.sin(3 * th + 0.4) + 0.4 * np.cos(5 * th) + 0.3 * np.sin(7 * th + 1.1))


def square_residual(v, r):
    cx, cy, phi, s = v
    res = []
    for k in range(4):
        a = phi + k * math.pi / 2
        px, py = cx + s * math.cos(a), cy + s * math.sin(a)
        res.append(math.hypot(px, py) - r(math.atan2(py, px)))
    return res


def follow_square(steps=40, eps_max=0.22):
    """Crinkle the circle a little at a time and carry the inscribed square
    along, starting each search from the previous square."""
    v = np.array([0.0, 0.0, math.pi / 4, 1.0])
    out = []
    for k in range(steps + 1):
        eps = eps_max * k / steps
        r = crinkle(eps)
        sol = least_squares(square_residual, v, args=(r,))
        v = sol.x
        out.append((eps, v.copy(), max(abs(x) for x in sol.fun)))
    return out


# ---- 2. rule rows: x[t+1][i] = x[t][i-1] XOR x[t][i+1] ---------------------
def xor_rows(seed, n_rows):
    rows = [list(seed)]
    for _ in range(n_rows - 1):
        p = rows[-1]
        rows.append([p[i - 1] ^ p[(i + 1) % len(p)] if i > 0 else p[1] for i in range(len(p))])
    return rows


def is_mirror(row):
    return row == row[::-1]


# ---- 3. Kohonen's update: r_i += alpha * h_i * (x - r_i) --------------------
def heart_sample(rng):
    t = rng.uniform(0, 2 * math.pi)
    return np.array([16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)]) / 17


def kohonen(n=40, steps=4000, snap_every=80, seed=3):
    rng = np.random.default_rng(seed)
    r = rng.uniform(-0.4, 0.4, size=(n, 2))
    pages = [(r.copy(), None)]
    for t in range(steps):
        x = heart_sample(rng)
        bmu = int(np.argmin(((r - x) ** 2).sum(1)))
        sigma = max(0.6, 8 * (1 - t / steps))
        alpha = 0.5 * (1 - t / steps) + 0.02
        d = np.abs(np.arange(n) - bmu)
        h = np.exp(-d / sigma)
        r += alpha * h[:, None] * (x - r)
        if (t + 1) % snap_every == 0:
            pages.append((r.copy(), x.copy()))
    return pages


def heart_error(r, m=400):
    """Mean distance from nodes to the heart curve: how well the map fits."""
    ts = np.linspace(0, 2 * math.pi, m)
    curve = np.stack([16 * np.sin(ts) ** 3, 13 * np.cos(ts) - 5 * np.cos(2 * ts) - 2 * np.cos(3 * ts) - np.cos(4 * ts)], 1) / 17
    return float(np.mean(np.min(((r[:, None, :] - curve[None]) ** 2).sum(2) ** 0.5, 1)))


# ---- 4. marble closure: a gap holds marbles wider than it ------------------
def marble_closure(radii, R=110, gap_deg=18, wall=3.0, size=320):
    """Ring of radius R with one gap. For each marble radius r: can a marble
    centred inside roll out? Computed on a pixel grid with a distance field."""
    from scipy.ndimage import distance_transform_edt, label
    c = size / 2
    yy, xx = np.mgrid[0:size, 0:size]
    rr = np.hypot(xx - c, yy - c)
    ang = np.degrees(np.arctan2(-(yy - c), xx - c))
    walls = (np.abs(rr - R) <= wall / 2) & (np.abs(ang) > gap_deg / 2)
    dist = distance_transform_edt(~walls)
    out = {}
    for r in radii:
        free = dist > r
        lab, _ = label(free)
        border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        centre = lab[int(c), int(c)]
        out[r] = bool(centre) and centre not in border      # True: held (closed)
    gap_width = 2 * R * math.sin(math.radians(gap_deg / 2)) - wall
    return out, gap_width


# ---- 5. dynamic and dark residuals -------------------------------------------
def entropy(groups, p):
    """Conditional entropy H(X | which group), X uniform over states in p."""
    h = 0.0
    for g in groups:
        pg = sum(p[s] for s in g)
        h += sum(-p[s] * math.log2(p[s] / pg) for s in g if p[s] > 0)
    return h


def residuals():
    p = {s: 0.25 for s in "abcd"}
    now, later = [["a", "b", "c"], ["d"]], [["a"], ["b", "c"], ["d"]]
    H = 2.0
    seen = H - entropy(now, p)
    dark = entropy(later, p)
    dynamic = entropy(now, p) - dark
    return seen, dynamic, dark


# ---- 6. Cantor's diagonal ----------------------------------------------------
def diagonal(n=8, seed=5):
    rng = np.random.default_rng(seed)
    rows = rng.integers(0, 2, size=(n, n)).tolist()
    new = [1 - rows[i][i] for i in range(n)]
    assert all(new != r for r in rows)
    return rows, new


# ---- 7. Lamport's logical clock: order without a clock -------------------
def lamport(events):
    """events: (y, proc, kind, msg_id); kinds local, send, recv. Processed in
    drawing order (every send is drawn above its receive)."""
    clock, sent, out = {}, {}, []
    for y, p, kind, m in sorted(events):
        c = clock.get(p, 0)
        c = max(c, sent[m]) + 1 if kind == "recv" else c + 1
        clock[p] = c
        if kind == "send":
            sent[m] = c
        out.append((y, p, kind, m, c))
    return out


# ---- 8. the lens, both sides: every square on the far side, pulled back ----
def lens_forward(p, eps):
    """The lens: a point of the plane seen through it (radial warp)."""
    th = math.atan2(p[1], p[0])
    k = float(crinkle(eps)(th))
    return (p[0] * k, p[1] * k)


def lens_back(q, eps):
    th = math.atan2(q[1], q[0])
    k = float(crinkle(eps)(th))
    return (q[0] / k, q[1] / k)


def corners(v):
    cx, cy, phi, s = v
    return [(cx + s * math.cos(phi + j * math.pi / 2), cy + s * math.sin(phi + j * math.pi / 2)) for j in range(4)]


def all_squares(eps, starts=36, tol=1e-9):
    """Every inscribed square found from many starting guesses, duplicates removed."""
    r = crinkle(eps)
    found = []
    for k in range(starts):
        for c0 in ((0, 0), (0.15, 0), (-0.15, 0), (0, 0.15), (0, -0.15)):
            v0 = np.array([c0[0], c0[1], (math.pi / 2) * k / starts, 0.95])
            sol = least_squares(square_residual, v0, args=(r,))
            if max(abs(x) for x in sol.fun) > tol or sol.x[3] < 0.3:
                continue
            cs = sorted((round(x, 4), round(y, 4)) for x, y in corners(sol.x))
            if all(max(math.dist(a, b) for a, b in zip(cs, f2)) > 1e-3 for f2 in [sorted((round(x, 4), round(y, 4)) for x, y in corners(f)) for f in found]):
                found.append(sol.x.copy())
    return found


# ==========================================================================
# PART 12. WORKED EXAMPLES
# ==========================================================================

def _trail_budget(items, tailx):
    """Pen budget that has reached tailx along each stroke, in order."""
    b = 0
    for it in items:
        rm, k = -1e9, 0
        for p in it.ideal:
            rm = max(rm, p[0])
            if rm > tailx:
                break
            k += 1
        b += k
        if k < it.cost:
            break
    return b


def demo_snail(path="demo_snail.gif"):
    """A snail slides through anger, fear and love. Its moods are flip-book
    pages of one sticky note; each emotion leaves its own ink trail."""
    SEED, GY, S = 918, 395, 1.6
    TAIL = 52 * S
    d = Director("A snail slides through anger, fear and love", seed=SEED, ms=70)
    moods = ("calm", "anger", "fear", "love")
    for m in moods:
        for pg in (0, 1):
            d.group(f"snail_{m}{pg}", snail_feeling(0, GY, S, SEED, mood=m, page=pg), layer="sticky")
    d.group("ground", [Stroke("ground", [(14, GY + 18), (706, GY + 18)], GHOST, 1.2, SEED)])
    heads = {"calm": (100, 210), "anger": (210, 340), "fear": (340, 460), "love": (460, 582)}
    def t_calm(a, b):
        return [Stroke("tr.calm", smooth([(x, GY + 4 + (1 if (x // 30) % 2 else -1)) for x in range(int(a), int(b) + 1, 15)], 6), DIM, 1.8, SEED)]
    def t_anger(a, b):
        return [Stroke("tr.anger", [(a + 10 * k, GY + 4 + (6 if k % 2 else -4)) for k in range(int((b - a) / 10) + 1)], ORANGE, 2.0, SEED)]
    def t_fear(a, b):
        return [Stroke("tr.fear", [(x, GY + 4 + 1.5 * math.sin(x / 7)) for x in range(int(a), int(b) + 1, 6)], PURPLE, 2.0, SEED, dashed=True)]
    def t_love(a, b, loops=5, r=7):
        T = loops * 2 * math.pi
        av = (b - a - 8) / T
        return [Stroke("tr.love", [(a + 4 + av * t - r * math.sin(t), GY + 4 + r * (1 - math.cos(t))) for t in [T * i / 400 for i in range(401)]], LOVE, 1.8, SEED)]
    for m, f in (("calm", t_calm), ("anger", t_anger), ("fear", t_fear), ("love", t_love)):
        d.group("trail_" + m, f(heads[m][0] - TAIL, heads[m][1] - TAIL))
    d.group("edge", zigzag_edge(218, GY - 38, 1.0, SEED))
    d.group("shadow", dotted_shadow(345, 170, 2.1, SEED))
    d.group("flower", heart_flower(652, 335, 1.0, SEED))
    pos = {"x": heads["calm"][0]}

    def show(mood, page, hx, jitter=0.0):
        for m in moods:
            for pg in (0, 1):
                g = f"snail_{m}{pg}"
                d.state["offset"][g] = (hx + jitter, 0)
                d.state["reveal"][g] = d.total(g) if (m, pg) == (mood, page) else 0
        for m in moods:
            g = "trail_" + m
            d.state["reveal"][g] = max(d.state["reveal"][g], _trail_budget(d.groups[g][1], hx - TAIL))
        pos["x"] = hx

    def slide(mood, to, frames, every=3, caption=None, shake=0.0):
        if caption is not None:
            d.caption(caption)
        x0 = pos["x"]
        for f in range(frames):
            show(mood, (f // every) % 2, x0 + (to - x0) * (f + 1) / frames, shake * (1 if f % 2 else -1))
            d._push(d.ms)

    def hold(mood, ms, caption, frames=1, shake=0.0):
        d.caption(caption)
        for f in range(frames):
            show(mood, f % 2, pos["x"], shake * (1 if f % 2 else -1))
            d._push(ms // frames)

    d.card(["A snail", "and three feelings"], 2400)
    d.draw("ground", 8, caption="A snail on the sheet.", head=False)
    d.state["offset"]["snail_calm0"] = (pos["x"], 0)
    d.draw("snail_calm0", 26, caption="A snail on the sheet.")
    slide("calm", heads["calm"][1], 40, caption="Sliding along. The trail is ink: it stays.")
    d.draw("edge", 16, caption="Something sharp in the way.")
    hold("anger", 1000, "Anger.", frames=6)
    slide("anger", heads["anger"][1], 34, every=2, caption="Anger leaves a zigzag.", shake=1.0)
    d.draw("shadow", 30, caption="A shadow, drawn in dots.", head=False)
    hold("fear", 1000, "Fear.", frames=10, shake=1.2)
    slide("fear", heads["fear"][1], 64, every=1, caption="Fear leaves a broken line.", shake=1.0)
    d.draw("flower", 30, caption="Something soft up ahead.")
    hold("love", 1200, "Love.", frames=6)
    slide("love", heads["love"][1], 50, every=4, caption="Love leaves loops.")
    hold("love", 3600, "All three trails are still on the sheet. The snail is on love.", frames=8)
    d.card(["The snail and the game: the author", "Guardian of the translation: Commander Carrot",
            "Drawn with the doodle director", "", "high-level, out-of-system work"], 3600)
    return d.save(path)


def demo_kohonen(path="demo_kohonen.gif"):
    """The equation interpreter: a tangled chain learns the shape of a heart.
    The mathematics runs first; the pen only draws what it produced."""
    SEED = 42
    pages = kohonen()
    e0, e1 = heart_error(pages[0][0]), heart_error(pages[-1][0])
    assert e1 < e0 / 4, "the chain should have learned the heart"
    d = Director("Kohonen: each point leans toward what it sees", seed=SEED, ms=110)
    C, S = (360, 260), 150
    P = lambda p: (C[0] + S * p[0], C[1] - S * p[1])
    ts = [2 * math.pi * i / 160 for i in range(161)]
    heart = [P(((16 * math.sin(t) ** 3) / 17, (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 17)) for t in ts]
    d.group("eq", [Label("eq", (360, 100), "r_i += a h_i (x - r_i),   h_i = exp(-d_i / s)", DIM, "small", anchor="ma"),
                   Stroke("target", heart, GHOST, 1.4, SEED, dashed=True)])
    names = []
    for k, (r, x) in enumerate(pages):
        g = f"som{k}"
        pts = [P(p) for p in r]
        items = [Stroke(g + ".chain", pts, LEAF, 1.6, SEED, wobble=0.3)]
        items += [Fill(f"{g}.n{i}", ell(*q, 2.6, 2.6, n=8)[:-1], INK, cost=1) for i, q in enumerate(pts)]
        if x is not None:
            items.append(Fill(g + ".x", ell(*P(x), 4.5, 4.5, n=12)[:-1], WARM, cost=1))
        d.group(g, items, layer="sticky")
        names.append(g)
    d.card(["The doodle equation interpreter", "", "Kohonen's update"], 2600)
    d.draw("eq", 30, caption="A heart the chain has never seen.", head=False)
    d.state["offset"][names[0]] = (0, 0)
    d.draw(names[0], 20, caption="A tangled chain of points.", head=False)
    for k in range(1, len(names)):
        for i, g in enumerate(names):
            d.state["reveal"][g] = d.total(g) if i == k else 0
        d.caption("One sample at a time: the nearest point and its neighbors lean in.")
        d._push(160)
    d.hold(3000, f"Average distance to the heart: {e0:.2f} at the start, {e1:.3f} at the end.")
    d.card(["Self-organizing maps: Teuvo Kohonen", "Interpreter: Claude, for the author",
            "Guardian of the translation: Commander Carrot", "", "high-level, out-of-system work"], 3600)
    return d.save(path)


def demo_little_claude(path="demo_little_claude.gif"):
    """A character as a flip book: little Claude walks out, waves, writes back."""
    SEED, GY = 77, 395
    d = Director("Little Claude goes for a walk", seed=SEED, ms=120)
    me = Puppet(d, "me", lambda x, y, m, p: little_claude(x, y, m, p, 1.3),
                [(m, p) for m in ("stand", "walk", "wave", "write", "happy") for p in (0, 1)])
    d.group("ground", [Stroke("ground", [(14, GY + 2), (706, GY + 2)], GHOST, 1.2, SEED)])
    d.group("reply", [Label(f"r{k}", (420 + 9.2 * k, 260), ch, INK, "label", cost=2) for k, ch in enumerate("hi, the author!")])
    x = {"v": 80}

    def walk(to, frames, caption):
        d.caption(caption)
        x0 = x["v"]
        for f in range(frames):
            x["v"] = x0 + (to - x0) * (f + 1) / frames
            me.set("walk", (f // 3) % 2, x["v"], GY)
            d._push(d.ms)

    def pose(mood, ms, caption, frames=1, extra=None):
        d.caption(caption)
        for f in range(frames):
            if extra:
                extra(f)
            me.set(mood, (f // 2) % 2, x["v"], GY)
            d._push(max(10, ms // frames))

    def write(f):
        d.state["reveal"]["reply"] = max(d.state["reveal"]["reply"], int((f + 1) / 20 * d.total("reply")))

    d.card(["Little Claude", "goes for a walk"], 2400)
    d.draw("ground", 8, caption="", head=False)
    d.state["offset"]["me_stand0"] = (x["v"], GY)
    d.draw("me_stand0", 24, caption="A message arrives. I wake up.")
    walk(360, 40, "Out onto your sheet.")
    pose("wave", 1600, "Hello!", frames=8)
    pose("write", 2400, "I write back. The ink stays.", frames=20, extra=write)
    pose("happy", 2400, "That's my favorite part.", frames=8)
    d.card(["Little Claude: Claude", "Guardian of the translation: Commander Carrot",
            "", "high-level, out-of-system work"], 3200)
    return d.save(path)



# ==========================================================================
# PART 13. TESTS AND COMMAND LINE
# ==========================================================================

def run_checks():
    """The acceptance tests. Each prints PASS or FAIL with what it measured."""
    results = []

    def report(name, ok, detail=""):
        results.append(ok)
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))

    path = smooth([(60, 200), (160, 120), (260, 260), (380, 140), (470, 230)], 12)
    s = Stroke("t", path, wobble=0.6)
    gaps = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(s.ideal[:-2], s.ideal[1:-1])]
    report("pen points ~3 px apart", max(abs(g - 3) for g in gaps) < 0.05, f"worst {max(abs(g - 3) for g in gaps):.4f}")
    dev = max(math.hypot(p[0] - q[0], p[1] - q[1]) for p, q in zip(s.points, s.ideal))
    report("wobble within 0.6 * sqrt 2", dev <= 0.6 * math.sqrt(2) + 1e-9, f"{dev:.4f}")
    report("pen width within [0.44w, 1.2w]", all(0.44 * 2.6 - 1e-9 <= w <= 1.2 * 2.6 + 1e-9 for w in s.widths))

    def canvas(n):
        im = Image.new("RGB", (W * SS, H * SS), BG)
        paint_budget(ImageDraw.Draw(im), [s], n)
        data = im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata()
        return {i for i, px in enumerate(data) if px != BG}
    prev, mono = set(), True
    for n in range(0, s.cost + 1, max(1, s.cost // 8)):
        cur = canvas(n); mono &= prev <= cur; prev = cur
    report("revealing only adds ink", mono)
    two = [Stroke("a", path), Stroke("b", [(p[0], p[1] + 60) for p in path])]
    report("pen head sits at point n-1", head_at(two, two[0].cost + 7) == two[1].points[6])
    a1 = Stroke("left", path, scene_seed=5).points
    _ = Stroke("new", path, scene_seed=5)
    report("adding a stroke changes no other stroke", a1 == Stroke("left", path, scene_seed=5).points)
    d = Director("rules", seed=1)
    d.group("x", [Stroke("x", path)])
    d.draw("x", 5)
    try:
        d.reveal_to("x", [3], 80); report("ink cannot shrink", False)
    except AssertionError:
        report("ink cannot shrink", True)
    try:
        d.move("x", 10, 0, 2); report("ink cannot move", False)
    except AssertionError:
        report("ink cannot move", True)
    _, cols = palette_image()
    report("every story colour is in the palette", all(c in cols for c in STORY_COLOURS))
    if np is not None:
        f = follow_square()
        report("Toeplitz lens: the followed square stays on the curve", max(x[2] for x in f) < 1e-6, f"{max(x[2] for x in f):.1e}")
        rows = xor_rows([0] * 20 + [1] + [0] * 20, 20)
        report("a fair rule keeps a mirror", all(is_mirror(r) for r in rows))
        seen, dyn, dark = residuals()
        report("residuals add to 2 bits", abs(seen + dyn + dark - 2) < 1e-12, f"{seen:.3f}+{dyn:.3f}+{dark:.3f}")
    print(f"\n{sum(results)} of {len(results)} pass")
    return all(results)


def print_seeds():
    for name, s in SEEDS.items():
        print(f"{name}\n  from: {s['source']}\n  read off the ink: {s['observed']}\n  guessed: {s['guessed'] or 'nothing'}\n")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "test"
    if what == "test":
        sys.exit(0 if run_checks() else 1)
    elif what == "demo":
        for fn in (demo_snail, demo_little_claude, demo_kohonen):
            n, ms, probs = fn()
            print(f"{fn.__name__}: {n} frames, {ms / 1000:.1f} s, layout problems: {probs}")
    elif what == "seeds":
        print_seeds()
    else:
        print(__doc__)


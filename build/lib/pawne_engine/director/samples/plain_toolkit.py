# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A small sample toolkit: straight lines, no tremor. Use it as a starting point for your own.

    python3 -m pawne_engine.wave --director pawne_engine.director.samples.plain_toolkit

It meets the toolkit contract in pawne_engine/director/toolkit.py. Marks are drawn up to a pen budget (their cost),
sticky groups can move, and a caption sits along the bottom.
"""
import copy
import math

from PIL import Image, ImageDraw, ImageFont

from pawne_engine.font_files import FONT_DIR

W, H = 720, 480
INK, DIM, GHOST = (57, 255, 20), (22, 110, 10), (14, 60, 8)
YELLOW, WARM, CYAN = (250, 220, 60), (255, 70, 60), (40, 210, 230)
_fonts = {}


def _font(size):
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(str(FONT_DIR / "DejaVuSansMono.ttf"), size)
    return _fonts[size]


def pen_width(width, t, i, phase):
    return width


def _resample(points, step):
    out = [points[0]]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) // step))
        out.extend((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(1, n + 1))
    return out


class Stroke:
    def __init__(self, name, points, color=INK, width=2.0, seed=1, wobble=0.0, step=3.0, layer="ink", **_):
        self.name, self.color, self.width, self.layer = name, color, width, layer
        self.points = _resample([tuple(p) for p in points], step) if len(points) > 1 else [tuple(points[0])]

    @property
    def cost(self):
        return len(self.points)

    def moved(self, dx, dy):
        c = copy.copy(self)
        c.points = [(x + dx, y + dy) for x, y in self.points]
        return c

    def paint(self, draw, k):
        pts = self.points[:max(1, k)]
        if len(pts) > 1:
            draw.line(pts, fill=self.color, width=max(1, int(round(self.width))))


class Label:
    def __init__(self, name, xy, text, color=INK, kind="small", cost=4, anchor="la", layer="ink", **_):
        self.name, self.xy, self.text, self.color, self.size = name, tuple(xy), text, color, 13
        self.anchor, self.layer, self._cost = anchor, layer, cost

    @property
    def cost(self):
        return self._cost

    def moved(self, dx, dy):
        c = copy.copy(self)
        c.xy = (self.xy[0] + dx, self.xy[1] + dy)
        return c

    def paint(self, draw, k):
        if k >= self._cost:
            draw.text(self.xy, self.text, font=_font(self.size), fill=self.color, anchor=self.anchor)


def cost(items):
    return sum(i.cost for i in items)


class Director:
    def __init__(self, title, subtitle=None, seed=1, ms=80):
        self.title, self.subtitle, self.ms = title, subtitle, ms
        self.groups, self.order, self.specs, self.problems = {}, [], [], []
        self.state = {"reveal": {}, "offset": {}, "caption": None, "head": None, "camera": {"cut": False}}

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

    def push(self, ms):
        self.specs.append((copy.deepcopy(self.state), int(round(ms / 10.0)) * 10))

    def draw(self, name, frames=20, ms=None, caption=None, eased=True, head=True):
        names = [name] if isinstance(name, str) else list(name)
        if caption is not None:
            self.state["caption"] = caption
        start = {n: self.state["reveal"][n] for n in names}
        for f in range(frames):
            u = (f + 1) / frames
            for n in names:
                self.state["reveal"][n] = max(start[n], int(round(start[n] + (self.total(n) - start[n]) * u)))
            self.push(ms or self.ms)

    def hold(self, ms, caption=None):
        if caption is not None:
            self.state["caption"] = caption
        self.push(ms)

    def card(self, lines, ms):
        self.state["camera"]["cut"] = True
        self.state["card"] = list(lines)
        self.push(ms)
        self.state["camera"]["cut"] = False
        self.state.pop("card", None)

    def render(self, spec, check=False):
        im = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(im)
        if not spec["camera"]["cut"]:
            for layer in ("ink", "sticky"):
                for n in self.order:
                    if self.groups[n][0] != layer:
                        continue
                    dx, dy = spec["offset"].get(n, (0, 0))
                    left = spec["reveal"].get(n, 0)
                    for it in self.groups[n][1]:
                        if left <= 0:
                            break
                        (it.moved(dx, dy) if (dx or dy) else it).paint(d, min(left, it.cost))
                        left -= it.cost
        d.text((30, 14), self.title, font=_font(20), fill=INK)
        for k, line in enumerate(spec.get("card", [])):
            d.text((W / 2, H / 2 - 18 * len(spec["card"]) + 36 * k), line, font=_font(20), fill=INK, anchor="mt")
        if spec.get("caption"):
            d.text((W / 2, 450), spec["caption"], font=_font(14), fill=INK, anchor="mt")
        return im

    def frames(self, check=True):
        return [(self.render(s, check), ms) for s, ms in self.specs]

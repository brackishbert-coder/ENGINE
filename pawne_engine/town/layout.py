# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The town as data: places, a road graph, shortest paths, and a top-down picture.

A town is a dictionary (see towns/lantern_harbor.json):
  name, width, height
  grid    {"xs": [...], "ys": [...]}      road junctions on a grid, each linked to its neighbours
  chains  [{"from": [i, j], "points": [[x, y], ...]}]   extra roads leaving a grid junction
  land    [[[x, y], ...], ...]            filled polygons
  water   [[[x, y], ...], ...]            polylines drawn as streams
  places  [{"name", "kind", "x", "y"}]    kind is civic, shop, home, park, square or empty
"""
import heapq
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..font_files import FONT_DIR

KINDS = ("civic", "shop", "home", "park", "square", "empty")
HERE = Path(__file__).resolve().parent


class Town:
    def __init__(self, spec):
        self.spec = spec
        self.name = spec["name"]; self.width = int(spec["width"]); self.height = int(spec["height"])
        self.nodes = []; self.adj = {}
        xs, ys = spec["grid"]["xs"], spec["grid"]["ys"]
        grid = {(i, j): self._node(x, y) for i, x in enumerate(xs) for j, y in enumerate(ys)}
        for i in range(len(xs)):
            for j in range(len(ys)):
                if i + 1 < len(xs): self._link(grid[i, j], grid[i + 1, j])
                if j + 1 < len(ys): self._link(grid[i, j], grid[i, j + 1])
        for ch in spec.get("chains", []):
            prev = grid[tuple(ch["from"])]
            for x, y in ch["points"]:
                n = self._node(x, y); self._link(prev, n); prev = n
        self.places = []
        for p in spec["places"]:
            if p["kind"] not in KINDS: raise ValueError(f"unknown place kind {p['kind']!r}")
            door = self._attach(p["x"], p["y"])
            self.places.append({"name": p["name"], "kind": p["kind"], "x": p["x"], "y": p["y"], "door": door,
                                "dx": self.nodes[door][0], "dy": self.nodes[door][1]})
        self.roads = [(a, b) for a in self.adj for b in self.adj[a] if a < b]
        self._map = None

    def _node(self, x, y):
        self.nodes.append((x, y)); self.adj[len(self.nodes) - 1] = {}; return len(self.nodes) - 1

    def _link(self, a, b):
        d = math.dist(self.nodes[a], self.nodes[b]); self.adj[a][b] = d; self.adj[b][a] = d

    def _attach(self, x, y):
        """Join (x, y) to the nearest road by splitting that road at the closest point."""
        best = None
        for a in self.adj:
            for b in list(self.adj[a]):
                if a > b: continue
                (ax, ay), (bx, by) = self.nodes[a], self.nodes[b]
                dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
                u = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2)); px, py = ax + u * dx, ay + u * dy
                d = math.hypot(x - px, y - py)
                if best is None or d < best[0]: best = (d, a, b, px, py, u)
        d, a, b, px, py, u = best
        if u < .03: return a
        if u > .97: return b
        n = self._node(px, py); del self.adj[a][b]; del self.adj[b][a]; self._link(a, n); self._link(n, b); return n

    def path(self, a, b):
        """Shortest road route between two nodes, as a list of (x, y) points."""
        dist = {a: 0.0}; prev = {}; q = [(0.0, a)]
        while q:
            d, u = heapq.heappop(q)
            if u == b: break
            if d > dist[u]: continue
            for v, w in self.adj[u].items():
                if d + w < dist.get(v, 1e18): dist[v] = d + w; prev[v] = u; heapq.heappush(q, (d + w, v))
        if b not in dist: raise ValueError("no road between these places")
        out = [b]
        while out[-1] != a: out.append(prev[out[-1]])
        return [self.nodes[n] for n in reversed(out)]

    def nearest_node(self, x, y):
        return min(range(len(self.nodes)), key=lambda n: (self.nodes[n][0] - x) ** 2 + (self.nodes[n][1] - y) ** 2)

    def nearest_place(self, x, y):
        return min(range(len(self.places)), key=lambda i: (self.places[i]["dx"] - x) ** 2 + (self.places[i]["dy"] - y) ** 2)

    def static_map(self):
        """The top-down picture, drawn once and cached."""
        if self._map is not None: return self._map
        rg = np.random.default_rng(3)
        fb = ImageFont.truetype(str(FONT_DIR / "DejaVuSansMono-Bold.ttf"), 14)
        fs = ImageFont.truetype(str(FONT_DIR / "DejaVuSansMono.ttf"), 12)
        im = Image.new("RGB", (self.width, self.height), (4, 8, 26)); d = ImageDraw.Draw(im)
        for _ in range(900):
            x, y = int(rg.integers(0, self.width)), int(rg.integers(0, self.height)); d.line([(x, y), (x + 26, y - 5)], fill=(18, 34, 90), width=2)
        for poly in self.spec.get("land", []):
            d.polygon([tuple(p) for p in poly], fill=(14, 44, 16)); d.line([tuple(p) for p in poly] + [tuple(poly[0])], fill=(60, 110, 255), width=4)
        for line in self.spec.get("water", []):
            pts = [tuple(p) for p in line]; d.line(pts, fill=(40, 110, 255), width=22); d.line(pts, fill=(120, 190, 255), width=4)
        for a, b in self.roads: d.line([self.nodes[a], self.nodes[b]], fill=(44, 44, 40), width=24)
        for a, b in self.roads:
            (x0, y0), (x1, y1) = self.nodes[a], self.nodes[b]; L = math.hypot(x1 - x0, y1 - y0) or 1.0
            for k in range(0, int(L), 40):
                u0, u1 = k / L, min(L, k + 18) / L
                d.line([(x0 + (x1 - x0) * u0, y0 + (y1 - y0) * u0), (x0 + (x1 - x0) * u1, y0 + (y1 - y0) * u1)], fill=(95, 95, 50), width=2)
        for p in self.places:
            d.line([(p["dx"], p["dy"]), (p["x"], p["y"])], fill=(44, 44, 40), width=10)
            w, h = (150, 76) if p["kind"] != "empty" else (96, 60)
            box = [p["x"] - w // 2, p["y"] - h // 2, p["x"] + w // 2, p["y"] + h // 2]
            if p["kind"] == "park": d.rectangle(box, fill=(24, 60, 20), outline=(80, 200, 60), width=3)
            elif p["kind"] == "square": d.rectangle(box, fill=(40, 40, 30), outline=(57, 255, 20), width=3)
            elif p["kind"] == "empty": d.rectangle(box, outline=(60, 130, 50), width=2)
            else: d.rectangle(box, fill=(18, 22, 18), outline=(57, 255, 20), width=3)
            words = p["name"].split(); rows, cur = [], ""
            for w_ in words:
                if len(cur) + len(w_) + 1 > 17: rows.append(cur); cur = w_
                else: cur = (cur + " " + w_).strip()
            rows.append(cur)
            y0 = p["y"] - 7 * len(rows)
            for j, r in enumerate(rows):
                d.text((p["x"], y0 + j * 15), r, fill=(57, 255, 20) if p["kind"] != "empty" else (60, 150, 50), font=fs, anchor="ma")
        d.text((self.width // 2, 40), self.name.upper(), fill=(57, 255, 20), font=fb, anchor="ma")
        self._map = im
        return im


def load_town(path=None):
    """Load a town from a JSON file, or the bundled demo town when no path is given."""
    p = Path(path) if path else HERE / "towns" / "lantern_harbor.json"
    with open(p, encoding="utf-8") as f:
        return Town(json.load(f))

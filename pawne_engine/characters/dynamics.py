# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""What the six structure pages do to the characters read from the art. All of it is exact arithmetic.

    topology    the art's own relations (what touches what) make a graph. A structure page makes another. The page's
                nodes are laid on the art's characters in reading order, so its drawn edges become links between
                characters that may never have touched. Components (b0) and independent loops (b1 = edges - nodes +
                components) are counted with whole numbers, before and after the page's links are added.
    phases      every part of every character has a phase, a turning clock. Clocks that share a link pull on each other
                (the Kuramoto model, integrated with fourth-order Runge-Kutta). A phase is a colour, so colour moves
                with the links, and a phase is a pitch, so the sound does.
    dimension   every character is a point in four dimensions: across, down, depth (its place in the stacking order) and
                colour (its hue as a fourth axis). The six planes of four dimensions turn, each at a speed set by how well
                the clocks agree: speed = 0.55 (1 + cos(phase - mean phase)); the plane swings back and forth by up to a little over
                a half turn's fifth (0.72 radians; 0.5 in the page's own plane), the swing's clock running at that speed. A character's size shows through
                perspective, and it can pass through another along the fourth axis.
    springs     each link is a spring in the four dimensions: the page's links pull characters toward each other; the
                art's own touches hold them at the distance they were drawn.

Analogy, not arithmetic: laying the page's nodes on the art in reading order is a choice, and it is labelled as one.
"""
from __future__ import annotations
import colorsys, math
import numpy as np

# The world has any number of dimensions, and the number can grow during a run (Page.grow). Nothing caps it.
# Planes are every pair of axes, listed so that the planes of n dimensions are the first n(n-1)/2 (adding an axis only appends planes).
AXIS_NAMES = ("x", "y", "z", "w", "v")                                         # the first five keep their old names; axis k >= 5 is called a<k>


def axis_name(k):
    return AXIS_NAMES[k] if k < len(AXIS_NAMES) else f"a{k}"


def planes_upto(n):
    return [(i, j) for j in range(1, n) for i in range(j)] if n > 1 else []


class _Planes:
    """PLANES[k] for any k: the k-th pair of axes in the growing order (0,1) (0,2) (1,2) (0,3) (1,3) (2,3) (0,4) ..."""
    def __getitem__(self, k):
        j = 1
        while j * (j + 1) // 2 <= k:
            j += 1
        return (k - (j - 1) * j // 2, j)

    def __len__(self):
        return 10 ** 9


class _PlaneNames:
    def __getitem__(self, k):
        i, j = PLANES[k]; return axis_name(i) + axis_name(j)


class _PlanesAt(dict):
    def __missing__(self, n):
        return tuple(range(n * (n - 1) // 2))


PLANES = _Planes()
PLANE_NAMES = _PlaneNames()
PLANES_AT = _PlanesAt()


def components(n, edges):
    """Whole-number count of pieces: union-find over undirected edges."""
    parent = list(range(n))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for a, b in edges:
        parent[find(a)] = find(b)
    return len({find(i) for i in range(n)})


def invariants(n, edges):
    """(pieces, loops, euler) of a graph: b0, b1 = E - V + b0, chi = V - E. Duplicate and self edges are not counted."""
    es = {tuple(sorted(e)) for e in edges if e[0] != e[1]}
    b0 = components(n, es); return {"nodes": n, "edges": len(es), "b0": b0, "b1": len(es) - n + b0, "euler": n - len(es)}


def lay_page_on_art(xy, characters):
    """The page's nodes in reading order (top to bottom, then left to right) laid on the art's characters in reading order.
    Returns {page node: character index}."""
    ids = sorted(xy, key=lambda i: (round(xy[i][1], 2), xy[i][0]))
    order = sorted(range(len(characters)), key=lambda c: (round(characters[c]["centroid"][1] / 40.0), characters[c]["centroid"][0]))
    m = len(order)
    return {i: order[min(m - 1, int(r * m / max(1, len(ids))))] for r, i in enumerate(ids)}


def rotation(angles, planes, dim=4):
    """The dim x dim matrix of turning by angles[k] in plane planes[k] (plane indices, any dimension), one after another. Orthogonal, determinant 1."""
    R = np.eye(dim)
    for ang, pl in zip(angles, planes):
        i, j = PLANES[pl]; c, s = math.cos(ang), math.sin(ang); G = np.eye(dim)
        G[i, i] = c; G[j, j] = c; G[i, j] = -s; G[j, i] = s
        R = G @ R
    return R


def kuramoto_step(theta, omega, W, K, dt):
    """One fourth-order Runge-Kutta step of d theta_i = omega_i + K sum_j W_ij sin(theta_j - theta_i)."""
    def f(t):
        d = t[None, :] - t[:, None]
        return omega + K * (W * np.sin(d)).sum(1)
    k1 = f(theta); k2 = f(theta + 0.5 * dt * k1); k3 = f(theta + 0.5 * dt * k2); k4 = f(theta + dt * k3)
    return theta + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6.0


def order_parameter(theta):
    z = np.exp(1j * theta).mean()
    return float(abs(z)), float(np.angle(z))


class Page:
    """One art page with one structure page laid on it. Everything the scene reads each frame lives here."""

    def __init__(self, art, structure_graph, seed=1, N=3):
        self.art = art; self.N = N
        chars = art["characters"]; self.chars = chars; parts = art["parts"]; self.nc = len(chars); self.n = len(parts)
        W, H = art["size"]; self.scale = H / 2.0
        self.char_of = np.array([p["char"] for p in parts])
        # relations of the art: part-level touches fold into character-level pairs
        cid = {c["id"]: i for i, c in enumerate(chars)}
        self.char_of_i = np.array([cid[c] for c in self.char_of])
        touch = {}; contain = []
        for r in art["relations"]:
            a, b = int(self.char_of_i[r["a"]]), int(self.char_of_i[r["b"]])
            if a == b:
                continue
            if r["kind"] == "touch":
                touch[tuple(sorted((a, b)))] = touch.get(tuple(sorted((a, b))), 0.0) + r["weight"]
            elif r["kind"] in ("inside", "above"):
                contain.append((a, b, r["kind"]))
        self.touch = touch; self.relations = contain
        self.inside = sorted({(a, b) for a, b, k in contain if k == "inside"})
        self.art_edges = sorted(touch)
        graphs = structure_graph if isinstance(structure_graph, list) else [structure_graph]   # owner D64: every structure page is read and used, none assigned
        self.sigma = {}; links = set()
        for g, (xy, adj) in enumerate(graphs):
            sig = lay_page_on_art(xy, chars) if xy else {}                # each page laid over the art by the same rule
            for u, c in sig.items():
                self.sigma[(g, u) if len(graphs) > 1 else u] = c
            for u, vs in adj.items():
                for v in vs:
                    a, b = sig.get(u), sig.get(v)
                    if a is not None and b is not None and a != b:
                        links.add((a, b))
        self.links = sorted(links)
        self.before = invariants(self.nc, self.art_edges)
        self.after = invariants(self.nc, list(self.art_edges) + [tuple(sorted(l)) for l in self.links])
        # places: across, down, depth (by size), colour (hue), vividness (saturation) on the first five axes; any further axes start at 0
        self.D = max(5, int(N)); self.home = np.zeros((self.nc, self.D)); order = np.argsort([-c["area"] for c in chars])
        rank = np.empty(self.nc); rank[order] = np.arange(self.nc)
        for i, c in enumerate(chars):
            r, g, b = [v / 255.0 for v in c["main"]]
            hue, sat, _ = colorsys.rgb_to_hsv(r, g, b)
            self.home[i, :5] = ((c["centroid"][0] - W / 2) / self.scale, (c["centroid"][1] - H / 2) / self.scale,
                                0.8 * (0.5 - rank[i] / max(1, self.nc - 1)), 0.9 * math.cos(2 * math.pi * hue), 0.8 * (2 * sat - 1))
        self.page_home = self.home[:, :2].copy()                                # where each character sits on the page itself (drawing only: likeness)
        self.likeness = 0.0                                                     # drawing only: 0 = the turned world as before, 1 = every character drawn at its own place on the page
        self.home[:, 0] *= 1.7                                                  # spread across the wide picture; shapes keep their own size
        self.pos = self.home.copy(); self.vel = np.zeros_like(self.pos)
        self.rest_link = [0.55 * float(np.linalg.norm(self.home[a] - self.home[b])) + 0.15 for a, b in self.links]
        self.rest_touch = {k: float(np.linalg.norm(self.home[k[0]] - self.home[k[1]])) for k in self.art_edges}
        # clocks: one per part; a part's own clock runs at a rate from its colour; clocks in a character, and clocks at the ends of a link, are coupled
        rng = np.random.default_rng(seed)
        hues = []
        for p in parts:
            r, g, b = [v / 255.0 for v in p["colour"]]; hues.append(colorsys.rgb_to_hsv(r, g, b)[0])
        self.hue = np.array(hues)
        self.theta = 2 * math.pi * self.hue + rng.normal(0, 0.3, self.n); self.theta0 = self.theta.copy()
        self.omega = 1.2 + 1.8 * self.hue
        Wm = np.zeros((self.n, self.n))
        for i in range(self.n):
            for j in range(i + 1, self.n):
                if self.char_of_i[i] == self.char_of_i[j]:
                    Wm[i, j] = Wm[j, i] = 0.5 / max(1, (self.char_of_i == self.char_of_i[i]).sum() - 1) * 3
        for r in art["relations"]:
            if r["kind"] == "touch":
                Wm[r["a"], r["b"]] += 0.4; Wm[r["b"], r["a"]] += 0.4
        big = {}
        for i, p in enumerate(parts):
            c = int(self.char_of_i[i])
            if c not in big or p["area"] > parts[big[c]]["area"]:
                big[c] = i
        self._big = big
        self.Wlink = np.zeros((self.n, self.n))                                 # the page's links: directed, from the biggest part to the biggest part
        for a, b in self.links:
            if a in big and b in big:
                self.Wlink[big[b], big[a]] += 1.0
        npl = self.D * (self.D - 1) // 2
        self.W = Wm; self.phi = np.zeros(npl); self.angles = np.zeros(npl); self.t = 0.0; self.R = np.eye(self.D); self.Rhist = []
        self.speeds = np.zeros(npl); self.fold = np.zeros(self.nc); self.mod = {"anger": 1.0, "fear": 1.0}; self.growth = []

    def grow(self, n, why=""):
        """Give the world n axes if it has fewer (it never shrinks). New axes start at 0 for every character; the turn gains the new planes.
        Each growth is recorded (self.growth) with its reason."""
        n = int(n)
        if n <= self.N:
            return False
        if n > self.D:
            pad = lambda A: np.hstack([A, np.zeros((A.shape[0], n - self.D))])
            self.home, self.pos, self.vel = pad(self.home), pad(self.pos), pad(self.vel)
            npl = n * (n - 1) // 2; add = npl - len(self.phi)
            self.phi = np.concatenate([self.phi, np.zeros(add)]); self.angles = np.concatenate([self.angles, np.zeros(add)]); self.speeds = np.concatenate([self.speeds, np.zeros(add)])
            R = np.eye(n); R[:self.D, :self.D] = self.R; self.R = R; self.Rhist = []
            self.D = n
        self.growth.append({"t": round(self.t, 3), "from": self.N, "to": n, "why": why}); self.N = n
        return True

    def step(self, dt, K=1.0, spring=2.2, damp=2.6, gain=1.0):
        # clocks
        self.theta = kuramoto_step(self.theta, self.omega, self.W + 2.5 * gain * self.Wlink, K, dt)
        r, mean = order_parameter(self.theta)
        # rotation speeds in the planes that exist at this dimension
        pl = PLANES_AT[self.N]
        mean_by_char = np.array([self.theta[self.char_of_i == c].mean() if (self.char_of_i == c).any() else 0.0 for c in range(self.nc)])
        sp = np.zeros(len(self.phi))
        for k, p in enumerate(pl):
            c = k % max(1, self.nc)
            sp[p] = 0.55 * (1 + math.cos(mean_by_char[c] - mean)) * 1.3 * (self.mod["anger"] if 3 in PLANES[p] else 1.0)
        self.speeds = sp; self.phi = self.phi + sp * dt                                  # each plane swings back and forth; the swing's clock runs at the speed
        amp = 0.16 * min(1.0, 1.7 / math.sqrt(len(pl)))                                 # a wobble, not a turn
        self.angles = np.array([(0.12 if k == 0 else amp) * math.sin(0.6 * v) for k, v in enumerate(self.phi)])
        self.R = rotation(self.angles[list(pl)], pl, self.D); self.Rhist = (self.Rhist + [self.R])[-4:]
        self.fold = (self.N - 2) / 3.0 * 0.55 * (1 + np.sin(mean_by_char)) * self.mod["fear"]          # how far each character bends through the other axes
        # springs
        F = np.zeros_like(self.pos)
        for (a, b), L in zip(self.links, self.rest_link):
            slide = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(0.55 * self.t + 1.3 * a + 0.7 * b))      # the two ends slide toward and away from each other along their line
            d = self.pos[b] - self.pos[a]; n_ = np.linalg.norm(d) + 1e-9; f = gain * 1.6 * spring * (n_ - L * slide) * d / n_
            F[a] += f; F[b] -= f
        for (a, b), L in self.rest_touch.items():
            d = self.pos[b] - self.pos[a]; n_ = np.linalg.norm(d) + 1e-9; f = 0.6 * spring * (n_ - L) * d / n_
            F[a] += f; F[b] -= f
        for a, b in self.inside:                                             # what was drawn inside something is held inside it
            L = float(np.linalg.norm(self.home[a] - self.home[b])); d = self.pos[b] - self.pos[a]; n_ = np.linalg.norm(d) + 1e-9
            f = 1.6 * spring * (n_ - L) * d / n_; F[a] += f; F[b] -= f
        F += 0.25 * (self.home - self.pos)
        for c, (tgt, k) in getattr(self, "pulls", {}).items():               # something outside asks a character to go somewhere (a meeting at a place); any number of coordinates
            g = np.asarray(tgt, float); m = min(len(g), self.D); F[c, :m] += k * (g[:m] - self.pos[c, :m])
        mask = (np.arange(self.D) < self.N).astype(float)
        self.vel = (self.vel + dt * F * mask) * math.exp(-damp * dt)
        self.pos = self.pos + dt * self.vel; self.t += dt
        return r

    def drift(self):
        """How far each part's clock has moved from where it began, less the drift they all share. Zero at the start."""
        d = self.theta - self.theta0
        return np.angle(np.exp(1j * (d - np.angle(np.exp(1j * d).mean()))))

    def set_home(self, c, v5):
        """A character's resting place, given outright (any number of coordinates; the world grows to hold them); the springs' rest lengths follow."""
        v = np.asarray(v5, float)
        if len(v) > self.D:
            self.grow(len(v), "a resting place with more coordinates")
        self.home[c] = 0.0; self.home[c, :len(v)] = v; self.pos[c] = self.home[c]
        self.rest_link = [0.55 * float(np.linalg.norm(self.home[a] - self.home[b])) + 0.15 for a, b in self.links]
        self.rest_touch = {k: float(np.linalg.norm(self.home[k[0]] - self.home[k[1]])) for k in self.art_edges}

    def add_link(self, a, b):
        """A new route between two characters (the glyph ledger registers one): counted in the topology from here on."""
        if a == b or (a, b) in self.links or (b, a) in self.links:
            return False
        self.links.append((a, b)); self.rest_link.append(0.55 * float(np.linalg.norm(self.home[a] - self.home[b])) + 0.15)
        if a in self._big and b in self._big:
            self.Wlink[self._big[b], self._big[a]] += 1.0
        self.after = invariants(self.nc, list(self.art_edges) + [tuple(sorted(l)) for l in self.links])
        return True

    def orthogonality_error(self):
        return float(np.abs(self.R.T @ self.R - np.eye(self.D)).max())

    def _persp(self, Q):
        """Drawing only (the screen has two axes; the data keep all of theirs): perspective, one axis at a time, every axis past the
        first two counted: what is deeper along any of them is smaller. Axes 2, 3, 4 keep their old weights; axis k >= 5 weighs 0.16 * 0.8^(k-4)."""
        Q = np.asarray(Q, float); n = Q.shape[1]
        wd = np.array([0.30, 0.20, 0.16] + [0.16 * 0.8 ** (k - 4) for k in range(5, n)])[: max(0, n - 2)]
        wz = np.array([1.0, 0.5, 0.3] + [0.3 * 0.8 ** (k - 4) for k in range(5, n)])[: max(0, n - 2)]
        den = np.clip(1.0 + Q[:, 2:] @ wd, 0.55, 1.8)
        return Q[:, 0] / den, Q[:, 1] / den, Q[:, 2:] @ wz, 1.0 / den

    def project(self, c, local_xy, R=None, shift=None):
        """Points of character c (offsets in page units) through the five-dimensional turn, into the picture. Each point has
        its own depth, colour and vividness, worked out from where it sits on the figure and how far the character is bent
        (the fold), so a figure folds and shears through the other axes; it is not one flat card turned. Returns (x, y, depth, scale)."""
        return self._persp(self.vertices5(c, local_xy, R, shift))

    def _L(self, c):
        """self.likeness: one number for the whole page, or one per character (the machines' reading of each, D60)"""
        L = self.likeness
        return float(L[c]) if np.ndim(L) else float(L)

    def screen(self, c, local_xy):
        """Drawing only (the world keeps every axis): the turned picture of project(), pulled toward the page's own layout by
        self.likeness. At 0 it is project() exactly; at 1 each point sits where it was drawn on the page, unturned and unbent.
        Depth and scale stay the world's, so the stacking and shading still come from all the axes. Returns (x, y, depth, scale)."""
        X, Y, Z, F = self.project(c, local_xy); X = X * getattr(self, "turned_squeeze", 1.0)      # drawing only: fit the turned world to a narrower canvas
        L = self._L(c)
        if L <= 0.0:
            return X, Y, Z, F
        Q = np.asarray(local_xy, float); hx, hy = self.page_home[c] + (self.pull[c] if getattr(self, "pull", None) is not None else 0.0)
        return (1 - L) * X + L * (hx + Q[:, 0]), (1 - L) * Y + L * (hy + Q[:, 1]), Z, (1 - L) * F + L

    def screen_line(self, a, b, P5):
        """Drawing only: a path between characters a and b (points of the world, a's end first), pulled toward the straight page line between them by self.likeness."""
        X, Y, Z, F = self.proj_pts(P5); X = X * getattr(self, "turned_squeeze", 1.0)
        L = 0.5 * (self._L(a) + self._L(b))
        if L <= 0.0:
            return X, Y, Z, F
        u = np.linspace(0.0, 1.0, len(X)); pl = getattr(self, "pull", None)
        pa = self.page_home[a] + (pl[a] if pl is not None else 0.0); pb = self.page_home[b] + (pl[b] if pl is not None else 0.0)
        return (1 - L) * X + L * (pa[0] + (pb[0] - pa[0]) * u), (1 - L) * Y + L * (pa[1] + (pb[1] - pa[1]) * u), Z, F

    def vertices5(self, c, local_xy, R=None, shift=None):
        """The same points as project, but left in the world's space with all its axes (after the turn): the places a viewer travelling through it would meet."""
        L = np.asarray(local_xy, float); u = L[:, 0]; v = L[:, 1]; f = self.fold[c]; t = self.t; D = self.D
        P = np.zeros((len(L), D)); P[:, :2] = L; P += self.pos[c]
        if shift is not None:
            sh = np.asarray(shift, float); P[:, :len(sh)] += sh
        P[:, 2] += f * (0.9 * u * np.sin(v * 3.0 + t * 0.6) + 0.6 * v)
        P[:, 3] += f * 0.5 * u * np.cos(t * 0.21 + u * 3.0)
        P[:, 4] += f * 0.55 * v * np.sin(t * 0.23 + v * 3.0)
        for k in range(5, self.N):                                            # the figure bends through every further axis too
            P[:, k] += f * 0.5 * (u if k % 2 else v) * np.sin(t * (0.19 + 0.02 * k) + (v if k % 2 else u) * 3.0 + k)
        return P @ (self.R if R is None else R).T

    def proj_pts(self, P5, R=None):
        """Any points of the world (the graph, the sheets, the rings), through the same turn. Points with fewer coordinates than the world are padded with zeros."""
        P = np.asarray(P5, float)
        if P.shape[1] < self.D:
            P = np.hstack([P, np.zeros((P.shape[0], self.D - P.shape[1]))])
        return self._persp(P @ (self.R if R is None else R).T)

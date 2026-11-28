# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The recorded government of Pawn-E, played on the characters read from the art.

What is taken as given, from a record file the Pawn-E run wrote (nothing here is invented or replaced):
  * meetings: the time, the two walkers, the place and the spot on the 2400 x 3000 map where two walkers met; each left an offer nobody has answered
  * exchanges: at a time, one walker told another a rule of the grammar as a packet of numbers (17 of them); it was delivered or not, learned or not
  * the codebook: each exchange's rules as points in 17 dimensions, lifted three times to 20; the point nearest the packet is the offered reading
  * the agency record: five walkers' coordinates (17 numbers each) at one moment
The grammar is read from its own file (the rules written out as text).

What the engine does with it, exact and labelled:
  * the five walkers are the five biggest characters of the art page; the other characters are the town, moving along the page's relationship lines
  * the walkers stand where the agency record puts them: across and down from its first two numbers, depth / colour / vividness from the other fifteen
  * at a meeting the two walkers go to the meeting's place on the map; the open offer stays there as a ring that nobody closes
  * at an exchange a route is drawn from teller to listener with the packet travelling it (gold delivered, red not); the codebook's points stand round the
    listener, the offered reading ringed; the packet's own numbers push the listener along the five axes
  * an exchange that was learned opens a permanent link between the two characters, and the loops and pieces are counted again; one that was not leaves nothing
Analogy, and said to be one: which characters stand for which walkers, and the five-dimensional place the 17 numbers are folded into (a fixed orthonormal projection).
"""
from __future__ import annotations
import json, math, re
import numpy as np

YELLOW, RED, GREEN, GREY = (255, 206, 71), (225, 85, 100), (110, 240, 180), (150, 160, 170)
EXCHANGE_S, MEETING_S = 4.5, 8.0


def load_government(path):
    d = json.loads(open(path).read())
    ex = d["grammar_feedback"]; offers = d["recursive"]["offers"]; nodes = d["recursive"]["nodes"]
    if not ex or len(ex) != len(offers):
        raise ValueError("every exchange needs its recorded offer")
    for e, o in zip(ex, offers):
        e["_cloud"] = np.asarray(nodes[o["node"]]["points"], float); e["_candidate"] = o["candidate_index"]
    out = {"meetings": d["meetings"], "exchanges": sorted(ex, key=lambda e: e["time"]), "agency": (d.get("agency") or [None])[0]}
    if d.get("story"):                                   # the run was given a story: its fragments, who held them, what each worker did with them
        out["story"] = d["story"]; out["remainder"] = d["remainder"]
    return out


def load_grammar(path):
    """{rule: literal text} for the rules written as one quoted piece of plain text."""
    out = {}
    if not path:
        return out
    for line in open(path, encoding="utf-8"):
        m = re.match(r'\s*<([a-z0-9-]+)>\s*::=\s*"(.*)"\s*$', line.rstrip("\n"))
        if m and all(ord(c) < 128 for c in m.group(2)):
            out[m.group(1)] = m.group(2).strip()
    return out


class GovernmentHook:
    def __init__(self, gov, grammar, t0, t1, seed, carry=(), size=(2400.0, 3000.0)):
        self.g, self.gram, self.t0, self.t1, self.seed, self.size = gov, grammar, t0, t1, seed, size
        self.carry = [tuple(x) for x in carry]; self.learned = list(self.carry); self.done = set(); self.log = []; self.rec = []; self.scale = 1.0; self.wants_vertices = False; self.verts = []; self.story = None
        rng = np.random.default_rng(seed + 17)
        # no projections: the record's 17-number packets, 17-number agency coordinates and 20-number codebook points are used on their own axes;
        # the world grows to hold them (Page.grow), it is never squeezed down
        self.tags = {}
        for m in gov["meetings"]:
            for w, tg in zip(m["characters"], m["character_tags"]):
                self.tags.setdefault(w, tg)
        if gov.get("story"):
            from ..story_input.overlay import make_overlay
            self.story = make_overlay(gov, self.tags, EXCHANGE_S)

    # --- the characters ---
    def setup(self, pg):
        self.pg = pg; self.w = self._walkers(pg)
        ag = self.g.get("agency")
        if ag and len(ag["coordinates"]) >= 5:
            C = np.asarray(ag["coordinates"][:5], float); n = C.shape[1]
            pg.grow(n, f"the agency record's coordinates have {n} numbers")
            h = pg.home[self.w]; xy = C[:, :2]; span = np.ptp(xy, axis=0); span[span == 0] = 1.0
            lo, hi = h[:, :2].min(axis=0), h[:, :2].max(axis=0)
            place = lo + (xy - xy.min(axis=0)) / span * (hi - lo)
            rest = C[:, 2:] - C[:, 2:].mean(axis=0); rest = 0.8 * rest / max(1e-9, np.abs(rest).max())   # every further number on its own axis, scaled only
            for k, c in enumerate(self.w):
                pg.set_home(c, np.concatenate([place[k], rest[k]]))
        for a, b in self.carry:
            if a < 5 and b < 5:
                pg.add_link(self.w[a], self.w[b])
        pg.pulls = {}

    def _walkers(self, pg):
        areas = [c["area"] for c in pg.chars]
        return sorted(range(pg.nc), key=lambda i: -areas[i])[:5]

    def title(self, N, pg):
        return ("Pawn-E: the recorded government on the art", "exact: the record's meetings, packets, rules; analogy: which character is which walker")

    # --- per frame ---
    def _anchor(self, m):
        return ((m["midpoint"][0] / self.size[0] - 0.5) * 3.0, (m["midpoint"][1] / self.size[1] - 0.5) * 1.7)

    def vertex(self, i, q, c, V5):
        self.verts[-1][(i, q)] = (c, V5.astype(np.float32))

    def pre(self, t, pg):
        T = self.t0 + t; pg.pulls = {}
        if self.wants_vertices:
            self.verts.append({})
        for m in self.g["meetings"]:
            if m["time"] <= T < m["time"] + MEETING_S:
                ax, ay = self._anchor(m)
                for k, w in enumerate(m["characters"]):
                    pg.pulls[self.w[w]] = ((ax + (0.12 if k else -0.12), ay), 2.2)
        for i, e in enumerate(self.g["exchanges"]):
            if e["time"] <= T < e["time"] + EXCHANGE_S and e["teller"] < 5 and e["listener"] < 5:
                a, b = self.w[e["teller"]], self.w[e["listener"]]
                if a not in pg.pulls:
                    pg.pulls[a] = (0.5 * pg.pos[a, :2] + 0.5 * pg.pos[b, :2], 1.0)
            if T >= e["time"] and i not in self.done and e["time"] >= self.t0 and e["teller"] < 5 and e["listener"] < 5:
                self.done.add(i); b = self.w[e["listener"]]
                pk = np.asarray(e["packet"], float); pg.grow(len(pk), f"an exchange's packet has {len(pk)} numbers"); pk = pk / max(1e-9, np.linalg.norm(pk))
                pg.vel[b, :len(pk)] += 0.9 * pk                                        # the packet's own numbers push the listener along their own axes
                made = False
                if e["learned"]:
                    pair = (e["teller"], e["listener"])
                    made = pg.add_link(self.w[pair[0]], self.w[pair[1]])
                    if made:
                        self.learned.append(pair)
                self.log.append({"t": round(e["time"], 3), "teller": e["teller"], "listener": e["listener"], "rule": e["rule"], "delivered": bool(e["delivered"]),
                                 "learned": bool(e["learned"]), "link_opened": bool(made), "loops": pg.after["b1"], "pieces": pg.after["b0"]})

    def _ring(self, pg, S, centre5, r, n=14):
        ang = np.linspace(0, 2 * math.pi, n + 1)
        P = np.stack([centre5[0] + r * np.cos(ang), centre5[1] + r * np.sin(ang), np.full_like(ang, centre5[2]), np.full_like(ang, centre5[3]), np.full_like(ang, centre5[4])], axis=1)
        X, Y, _, _ = pg.proj_pts(P); sx, sy = S(X, Y); return list(zip(sx.tolist(), sy.tolist()))

    def post(self, t, pg, S, tk, seed):
        T = self.t0 + t; items = []; Label = getattr(tk, "Label", None); cap = None
        self.scale = pg.scale; self.rec.append({"pos": pg.pos.copy(), "vel": pg.vel.copy(), "links": [tuple(l) for l in pg.links], "drift": pg.drift().copy(), "R": pg.R.copy(), "pos5": pg.pos @ pg.R.T, "dims": pg.N})
        # open offers: a ring stays where each meeting happened
        n_open = 0
        for j, m in enumerate(self.g["meetings"]):
            if m["time"] <= T:
                n_open += 1; ax, ay = self._anchor(m)
                items.append((30.0, tk.Stroke(f"of{j}", self._ring(pg, S, [ax, ay, 0, 0, 0], 0.13), GREY, 1.4, seed + j, dashed=True, step=9.0)))
                if Label is not None:
                    X, Y, _, _ = pg.proj_pts(np.array([[ax, ay + 0.17, 0, 0, 0]])); sx, sy = S(X, Y)
                    items.append((29.0, Label(f"pl{j}", (float(sx[0]), float(sy[0])), m["place"], GREY, "hand", 3, "ma")))
        if Label is not None:                                                         # which character is which walker
            for k, c in enumerate(self.w):
                X, Y, _, F = pg.project(c, np.zeros((1, 2))); sx, sy = S(X, Y)
                items.append((-5.0, Label(f"wk{k}", (float(sx[0]), float(sy[0]) - 34), self.tags.get(k, str(k)), (240, 240, 240), "hand", 3, "ma")))
        if self.story is not None and Label is not None:                              # optional story lines supplied by the project
            SL = self.story(T); Fill = getattr(tk, "Fill", None)
            if Fill is not None and SL:
                y1 = 64.0 + 22 * len(SL) + 8
                items.append((-48.0, Fill("stbg", [(20.0, 52.0), (700.0, 52.0), (700.0, y1), (20.0, y1)], (0, 0, 0), cost=1)))
            for j, (txt, col) in enumerate(SL):
                items.append((-50.0, Label(f"st{j}_{int(T * 20)}", (360.0, 64.0 + 22 * j), txt, col, "hand", 3, "ma")))
        shown = None
        for i, e in enumerate(self.g["exchanges"]):
            if e["teller"] >= 5 or e["listener"] >= 5 or not (e["time"] <= T < e["time"] + EXCHANGE_S):
                continue
            shown = e; a, b = self.w[e["teller"]], self.w[e["listener"]]; col = YELLOW if e["delivered"] else RED
            u = (T - e["time"]) / EXCHANGE_S; tt = np.linspace(0, 1, 16)[:, None]
            arch = np.stack([np.zeros(16), -np.sin(math.pi * tt[:, 0]) * 0.25, np.sin(math.pi * tt[:, 0]) * 0.3, np.sin(2 * math.pi * tt[:, 0]) * 0.3, np.zeros(16)], axis=1)
            arch = np.hstack([arch, np.zeros((16, pg.D - arch.shape[1]))]) if pg.D > arch.shape[1] else arch
            P5 = pg.pos[a][None, :] * (1 - tt) + pg.pos[b][None, :] * tt + arch
            X, Y, _, _ = pg.proj_pts(P5); sx, sy = S(X, Y)
            items.append((20.0, tk.Stroke(f"rt{i}", list(zip(sx.tolist(), sy.tolist())), col, 2.6, seed + i, step=7.0)))
            k = min(15, int(min(1.0, u / 0.65) * 15)); items.append((19.0, tk.Stroke(f"pk{i}", self._ring_at(sx[k], sy[k], 7 + 5 * math.sin(math.pi * u)), col, 3.0, seed, step=5.0)))
            cl = e["_cloud"] - e["_cloud"].mean(axis=0); pg.grow(cl.shape[1], f"the codebook has {cl.shape[1]} numbers"); c5 = 0.34 * cl / max(1e-9, np.abs(cl).max())
            P = np.zeros((len(c5), pg.D)); P[:, :c5.shape[1]] = c5
            X, Y, _, _ = pg.proj_pts(P + pg.pos[b][None, :]); cx, cy = S(X, Y)
            for q in range(len(cx)):
                r_ = 9.0 if q == e["_candidate"] else 3.2
                items.append((18.0, tk.Stroke(f"cb{i}_{q}", self._ring_at(cx[q], cy[q], r_), col if q == e["_candidate"] else (95, 150, 170), 1.6, seed, step=5.0)))
            if e["learned"] and u > 0.65:
                X, Y, _, _ = pg.project(b, np.zeros((1, 2))); rx, ry = S(X, Y)
                items.append((17.0, tk.Stroke(f"rc{i}", self._ring_at(rx[0], ry[0], 26 + 40 * (u - 0.65), 24), GREEN, 3.0, seed, step=6.0)))
        last = None
        for e in self.g["exchanges"]:
            if e["time"] <= T:
                last = e
        e = shown or last
        tail = f"loops {pg.before['b1']}>{pg.after['b1']} pieces {pg.before['b0']}>{pg.after['b0']} open {n_open}"
        if e is None:
            cap = f"{T:4.0f}s silence {tail}"
        else:
            lit = self.gram.get(e["rule"]); lit = f" {lit}" if lit and len(lit) < 22 else ""
            how = ("lost" if not e["delivered"] else "learned" if e["learned"] else "not learned")
            cap = f"{T:3.0f}s {e['teller']}>{e['listener']} {e['rule']}{lit} {how}  {tail}"
        self._active = shown
        return items, cap

    @staticmethod
    def _ring_at(x, y, r, n=10):
        return [(float(x) + r * math.cos(2 * math.pi * k / n), float(y) + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]

    def voice(self, t, c):
        T = self.t0 + t
        for e in self.g["exchanges"]:
            if e["teller"] < 5 and e["listener"] < 5 and e["time"] <= T < e["time"] + EXCHANGE_S:
                if c == self.w[e["teller"]]:
                    return 2 ** ((e["_candidate"] or 0) / 12.0), 2.2                      # the teller speaks the offered rule as a pitch
                if c == self.w[e["listener"]]:
                    return 1.0, 1.5
        return 1.0, 1.0

    def summary(self, pg):
        return {"walkers": [{"walker": k, "tag": self.tags.get(k), "character": pg.chars[c]["name"]} for k, c in enumerate(self.w)],
                "exchanges": self.log, "learned_pairs": [list(x) for x in self.learned], "open_offers": [m["offer_id"] for m in self.g["meetings"] if self.t0 <= m["time"] < self.t1],
                "topology": {"before": pg.before, "after": pg.after}}

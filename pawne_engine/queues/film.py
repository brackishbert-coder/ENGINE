# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The triptych of a queue-government run, drawn from its record only, through the doodle director.
  left    Main Street: the five workers (and #TRASH's extra bodies) where the record puts them, refuse lying in the street, tokens set down
  middle  the art world (one art picture per act, all its axes, drawn by the cutout scene): a worker's tag stands on the art character it is
          at; the line it has just travelled glows; the caption is the record's latest exchange or event
  third   the cross-section a worker sees travelling (every axis past the screen's two)
  fourth  the town in its higher dimensions, rebuilt from the record's machine events
python3 -m pawne_engine.queues.film --record record.json --art a1 a2 a3 --structures s1 .. s6 --acts 12 --act K --fps 10 --out act.mp4"""
import argparse, json, math, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image

from ..director.toolkit import get_toolkit
from ..characters.extract import read_page
from ..characters.figure import figure_part
from ..pipeline.cutout_scene import cutout_scene, _drain
from ..pipeline.story_film import _structure
from ..pipeline.firstperson_scene import first_person_scene
from .closures import extract
from .script import WORKERS

SIMFPS = 12
GOLD, RED, GREEN, GREY, WHITE = (255, 206, 71), (225, 85, 100), (110, 240, 180), (150, 160, 170), (235, 235, 235)


def _short(t, n=40):
    t = t.replace("\n", " ")
    return t if len(t) <= n else t[: n - 3] + "..."


class QueueHook:
    """drives the art world from the record: no rule of its own, it only shows what the record says happened"""
    def __init__(self, rec, page_name, t0, t1):
        self.r = rec; self.page = page_name; self.t0, self.t1 = t0, t1; self.rec = []; self.verts = []; self.wants_vertices = False
        self.ev = sorted(rec["events"], key=lambda e: e["t"]); self.items = rec["items"]

    def setup(self, pg):
        self.pg = pg
        self.char_units = [c.get("unit", f"{self.page}:char{c['id']}") for c in pg.chars]                 # one canvas: each piece carries its world name
        self.part_units = [p.get("unit", f"{self.page}:part{p['id']}") for p in pg.art["parts"]]
        self.pages = {u.split(":")[0] for u in self.char_units}
        self.cid = {u: i for i, u in enumerate(self.char_units)}
        self.part_char = {u: int(pg.char_of_i[k]) for k, u in enumerate(self.part_units)}
        pg.pulls = {}

    # D60: how each piece is drawn is the machines' reading of it, from the record (no setting of the film's own)
    LOOK = {None: (1.0, 1.0, 0.5), "object": (1.0, 1.0, 1.0), "path": (0.0, 0.0, 1.0), "inside": (1.0, 1.0, 1.0)}   # place, colour to the page; brightness
    EASE = 2.0                                                                                                        # seconds a new reading takes to settle in

    def _readings(self):
        if not hasattr(self, "_rd"):
            self._rd = {k: sorted(v, key=lambda x: x[0]) for k, v in self.r.get("art_readings", {}).items() if k.split(":")[0] in self.pages}
        return self._rd

    def _seen(self, unit, T):
        """(reading now, place, colour, brightness) for one art unit at record time T, easing from the reading before"""
        rs = [x for x in self._readings().get(unit, ()) if x[0] <= T]
        if not rs:
            return (None,) + self.LOOK[None]
        now = rs[-1]; before = rs[-2][3] if len(rs) > 1 else None
        a, b = self.LOOK[before], self.LOOK[now[3]]; k = min(1.0, (T - now[0]) / self.EASE)
        return (now[3],) + tuple(x + (y - x) * k for x, y in zip(a, b))

    def look(self, t, char_ids=None, part_ids=None):
        T = self.t0 + t
        ch = [self._seen(u, T) for u in self.char_units]
        out = {"char_L": [x[1] for x in ch], "part": []}
        for i, u in enumerate(self.part_units):
            own = self._seen(u, T)
            src = own if own[0] is not None else ch[int(self.pg.char_of_i[i])]
            out["part"].append((src[0], src[2], src[3]))
        out["pull"], out["machines"] = self.machines_at(T); self._machines = out["machines"]
        return out

    MACHINE_COLOURS = [(110, 240, 180), (255, 206, 71), (120, 170, 255), (235, 120, 200), (250, 150, 80)]

    @staticmethod
    def _hull(P):
        P = sorted(set(P))
        if len(P) < 3:
            return P

        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        lo, hi = [], []
        for q in P:
            while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
                lo.pop()
            lo.append(q)
        for q in reversed(P):
            while len(hi) >= 2 and cross(hi[-2], hi[-1], q) <= 0:
                hi.pop()
            hi.append(q)
        return lo[:-1] + hi[:-1]

    def machine_outlines(self, pg, S, tk, seed):
        """D62: a loop around each combined art machine, around its members wherever they are drawn"""
        items = []
        for g, members in enumerate(sorted(getattr(self, "_machines", []), key=lambda m: -len(m))):
            pts = []
            for c in members:
                ch = pg.chars[c]; cx, cy = ch["centroid"]; x0, y0, x1, y1 = ch["bbox"]
                rel = np.array([[(x - cx) / pg.scale, (y - cy) / pg.scale] for x in (x0, x1) for y in (y0, y1)])
                X, Y, _, _ = pg.screen(c, rel); sx, sy = S(X, Y)
                pts += [(float(a), float(b)) for a, b in zip(sx, sy)]
            H = self._hull(pts)
            if len(H) < 3:
                continue
            mx = sum(x for x, _ in H) / len(H); my = sum(y for _, y in H) / len(H)
            loop = [(mx + (x - mx) * 1.08, my + (y - my) * 1.08) for x, y in H]; loop.append(loop[0])
            items.append((60.0, tk.Stroke(f"am{g}", loop, self.MACHINE_COLOURS[g % len(self.MACHINE_COLOURS)], 1.6, seed + g, step=7.0)))
        return items

    PULL, PULL_EASE = 0.45, 3.0           # drawing only: how far a combined piece is drawn toward its machine's middle, and how long that takes

    def machines_at(self, T):
        """D62: the art machines combined by time T, from the readings that joined pieces. -> (pull per character in page units, [[chars]])"""
        pg = self.pg; parent = list(range(pg.nc)); since = [None] * pg.nc

        def root(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]; a = parent[a]
            return a
        for u, rs in self._readings().items():
            cu = self._char(u)
            for x in rs:
                if x[0] > T or len(x) < 5:
                    continue
                for v in x[4]:
                    cv = self._char(v)
                    if cu is None or cv is None or cu == cv:
                        continue
                    a, b = root(cu), root(cv)
                    for c in (cu, cv):
                        since[c] = x[0] if since[c] is None else min(since[c], x[0])
                    if a != b:
                        parent[b] = a
        groups = {}
        for c in range(pg.nc):
            groups.setdefault(root(c), []).append(c)
        pull = np.zeros((pg.nc, 2)); machines = [g for g in groups.values() if len(g) > 1]
        for g in machines:
            mid = pg.page_home[g].mean(axis=0)
            for c in g:
                k = self.PULL * min(1.0, (T - since[c]) / self.PULL_EASE) if since[c] is not None else 0.0
                pull[c] = (mid - pg.page_home[c]) * k
        return pull, machines

    def _char(self, unit):
        return self.cid.get(unit, self.part_char.get(unit))

    def at(self, T):
        tr = self.r["art_track"]; k = min(len(tr) - 1, max(0, int(T)))
        return {WORKERS[i]: self._char(u) for i, u in enumerate(tr[k])}

    def title(self, N, pg):
        if getattr(self, "machines_look", False):
            rd = [x[3] for v in self._readings().values() for x in v]
            return ("The queue government in the art world", f"exact: workers, lines, exchanges; each piece as the machines read it ({len(self._readings())} read: object {rd.count('object')} path {rd.count('path')} inside {rd.count('inside')})")
        L = float(getattr(pg, "likeness", 0.0)); shape = getattr(self, "shape", "invented"); Kc = float(getattr(self, "colour_likeness", 0.0))
        if L <= 0.0 and shape == "invented" and Kc <= 0.0:
            return ("The queue government in the art world", "exact: where each worker stands in the art, the lines it travels, the record's exchanges")
        return ("The queue government in the art world", f"exact: workers, lines, exchanges | drawing: place {L:.2f}, colour {Kc:.2f} to the page; {shape} outlines")

    def vertex(self, i, q, c, V):
        self.verts[-1][(i, q)] = (c, V.astype(np.float32))

    def pre(self, t, pg):
        if self.wants_vertices:
            self.verts.append({})
        pg.pulls = {}

    @staticmethod
    def _ring(x, y, r, n=10):
        return [(float(x) + r * math.cos(2 * math.pi * k / n), float(y) + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]

    def post(self, t, pg, S, tk, seed):
        T = self.t0 + t; items = []; Label = getattr(tk, "Label", None)
        if getattr(self, "machines_look", False):
            items += self.machine_outlines(pg, S, tk, seed)
        self.rec.append({"pos": pg.pos.copy(), "vel": pg.vel.copy(), "links": [tuple(l) for l in pg.links], "drift": pg.drift().copy(), "R": pg.R.copy(), "pos5": pg.pos @ pg.R.T, "dims": pg.N})
        for tag, c in self.at(T).items():
            if c is None:
                continue
            X, Y, _, _ = pg.screen(c, np.zeros((1, 2))); sx, sy = S(X, Y)
            items.append((-6.0, tk.Stroke(f"wr{tag}", self._ring(sx[0], sy[0], 16), GOLD if tag != "#TRASH" else GREY, 2.2, seed, step=5.0)))
            if Label is not None:
                items.append((-7.0, Label(f"wl{tag}", (float(sx[0]), float(sy[0]) - 30), tag, WHITE, "hand", 3, "ma")))
        for e in self.ev:                                                     # lines travelled in the last second, on this picture
            if e["event"] == "line travelled" and T - 1.0 <= e["t"] <= T:
                a, b = self._char(e["a"]), self._char(e["b"])
                if a is not None and b is not None and a != b:
                    Xa, Ya, _, _ = pg.screen(a, np.zeros((1, 2))); Xb, Yb, _, _ = pg.screen(b, np.zeros((1, 2))); ax, ay = S(Xa, Ya); bx, by = S(Xb, Yb)
                    items.append((-5.0, tk.Stroke(f"lt{e['t']}{e['worker']}", [(float(ax[0]), float(ay[0])), (float(bx[0]), float(by[0]))], GREEN, 2.6, seed, step=6.0)))
        cap = self.caption(T)
        if Label is not None:
            for j, (txt, col) in enumerate(self.lines(T)):
                items.append((-8.0, Label(f"cl{j}_{int(T * 4)}", (360.0, 64.0 + 22 * j), txt, col, "hand", 3, "ma")))
        return items, cap

    def lines(self, T):
        ex = [e for e in self.ev if e["event"] == "exchange" and e["t"] <= T and T - e["t"] < 6.0]
        if not ex:
            return []
        e = ex[-1]; out = [(f"{e['asker']} asks {e['presenter']}: {e['question']}", WHITE)]
        if e.get("about") and e["about"] in self.items:
            out.append(("about: " + _short(self.items[e["about"]]["text"] or e["about"], 50), GREY))
        out.append(("presented: " + _short(" | ".join(self.items[i]["text"] or i for i in e["presented"][:3]) if e["presented"] else "nothing", 54), GOLD))
        col = GREEN if e["outcome"] == "accepted" else (GOLD if e["outcome"] == "rejected" else RED)
        tail = f" -> {', '.join(e.get('answer', []))}" if e["outcome"] == "accepted" else ""
        out.append((e["outcome"] + tail, col)); return out

    def caption(self, T):
        rd = [r for r in self.r["readouts"] if r["t"] <= T]; r = rd[-1] if rd else self.r["readouts"][0]
        return f"{T:4.0f}s refuse {r['refuse']} trash bodies {r['trash_bodies']} tokens {r['tokens_placed']} shared rules {r['extended_rules']}"

    def voice(self, t, c):
        return 1.0, 1.0

    def summary(self, pg):
        return {"walkers": [], "exchanges": [], "topology": {"before": pg.before, "after": pg.after}}


# ------------------------------------------------------------------- bodies and spoken lines on Main Street
BODY_HOLD = 4.0                 # how long one exchange stays on screen: the simulator's seconds per question (C11)


def _ell(cx, cy, rx, ry, n=16):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]


def _creatures(path):
    """Load a file that draws the walkers, and return it. A creature file gives BUILD (a builder per kind),
    KINDS (one per worker, in the workers' own order) and the place it draws on (CX and GROUND), which is how
    the original episode's sprites.py is written. Named files are run as code, so only use ones you trust."""
    import importlib.util
    f = Path(path)
    if not f.is_file():
        raise FileNotFoundError("no creature file at %s" % f)
    spec = importlib.util.spec_from_file_location("pawne_creatures_" + f.stem, f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    for need in ("BUILD", "KINDS", "CX", "GROUND"):
        if not hasattr(mod, need):
            raise AttributeError("%s is missing %s, so it cannot draw walkers" % (f, need))
    return mod


def _placed(items, mod, x, y, scale, seed):
    """The creature's own marks, moved to stand at (x, y) on the street and scaled to fit the panel."""
    out = []
    at = lambda p: [(x + (px - mod.CX) * scale, y + (py - mod.GROUND) * scale) for px, py in p]
    for it in items:
        name = "cr%d" % len(out)
        poly = getattr(it, "polygon", None)
        if poly is not None:
            out.append(it.__class__(name, at(poly), it.color))
        else:
            out.append(it.__class__(name, at(it.ideal), it.color, max(0.8, it.base_w * scale), seed,
                                    step=max(2.0, 3.0 * scale), resample_path=False))
    return out


def _rigs(tags, seed, motif="chain", jobs=("carry",)):
    """One body per worker, drawn by cast.body and read back through the doodle interpreter.
    Returns {tag: rig} and leaves out any the interpreter could not rig."""
    from ..cast.body import draw_body, read_body
    out = {}
    for slot, tag in enumerate(tags):
        try:
            rig = read_body(draw_body(tag, list(jobs), films=0, motif=motif, seed=seed, slot=slot), tag)["rig"]
        except Exception:
            rig = None
        if rig:
            out[tag] = rig
    return out


def _body_items(tk, key, rig, x, y, height, colour, seed):
    """A worker as its drawn body: the torso, the head and the parts the interpreter found, at (x, y) standing on the road."""
    aspect = max(0.35, min(3.0, float(rig["torso"].get("aspect") or 1.0)))
    half = height / 2.0
    tw = half / max(0.6, aspect)                                   # the torso's half width from its read aspect
    cy = y - half
    items = [tk.Stroke(f"bd{key}", _ell(x, cy, tw, half), colour, 2.2, seed, step=4.0)]
    for i, part in enumerate(rig.get("parts", [])[:4]):
        px = x + float(part.get("dx") or 0.0) * tw * 2.0
        py = cy + float(part.get("dy") or 0.0) * tw * 2.0
        r = max(2.0, float(part.get("size") or 0.15) * tw * 2.2)
        if part.get("role") == "head":
            items.append(tk.Stroke(f"bh{key}", _ell(px, py, r * 1.15, r), colour, 2.0, seed, step=3.0))
            items.append(tk.Stroke(f"bn{key}", [(x, cy - half), (px, py + r)], colour, 1.4, seed, step=3.0))
        else:
            items.append(tk.Stroke(f"bp{key}{i}", _ell(px, py, r, r), colour, 1.6, seed, step=3.0))
            items.append(tk.Stroke(f"bl{key}{i}", [(x, cy), (px, py)], colour, 1.2, seed, step=4.0))
    return items


BAND_H = 74                     # the talk sits along the bottom, as the original film had it


def _band_items(tk, rows, seed, width=720, height=480):
    """What is being said, along the bottom: each speaker's tag in its own colour, then the line."""
    rows = [r for r in rows if r[2]][:3]
    if not rows:
        return []
    top = height - BAND_H
    # The director paints every fill before any stroke or writing, so a filled background would end up
    # under the walkers. The band is laid down as strokes instead, which are painted in order, after them.
    items = [tk.Fill("bandf", [(0, top), (width, top), (width, height), (0, height)], (0, 0, 0), cost=1)]
    for k, y in enumerate(range(int(top), int(height) + 3, 2)):
        items.append(tk.Stroke("bandb%d" % k, [(-12, y), (width + 12, y)], (0, 0, 0), 3.4, seed,
                               wobble=0.0, step=60.0))
    items.append(tk.Stroke("bandr", [(0, top), (width, top)], (40, 90, 40), 1.2, seed, wobble=0.0, step=14.0))
    for i, (tag, colour, line) in enumerate(rows):
        y = top + 20 + 22 * i
        items.append(tk.Label(f"bt{i}", (14, y), tag, colour, "hand", 3, "la"))
        items.append(tk.Label(f"bl{i}", (96, y), _short(line, 68), (235, 240, 235), "hand", 3, "la"))
    return items


def _said(rec, e, items):
    """The two sides of one exchange, as the record has it: what was asked, what was offered, how it ended.
    The story's pictures become their words (spoken.py): neither the handwriting nor a voice has a giraffe."""
    from .spoken import as_words
    text = lambda k: _short(as_words((items.get(k) or {}).get("text")) or k.split(":")[-1], 24)
    ask = "%s %s" % (e["question"], text(e["about"]))
    offer = ", ".join(t for t in (text(k) for k in (e.get("presented") or [])[:2]) if t)
    end = {"nothing fits": "nothing fits.", "rejected": "that one is wrong."}.get(e.get("outcome"), e.get("outcome") or "")
    if offer and end:
        offer = "%s - %s" % (offer, end)
    return ask.strip(), (offer or end).strip()


def _token_stack_rows(events, t, limit=3):
    """Active deposited tokens grouped by building for display.

    Real items are newest-first.  ``None`` is a visual-only ellipsis row when
    more than ``limit`` items remain at that building.
    """
    active = {}
    for e in events:
        if e["t"] > t:
            continue
        if e["event"] == "token placed":
            active[e["item"]] = (e["place"], e["t"])
        elif e["event"] == "token picked up":
            active.pop(e["item"], None)
    grouped = {}
    for item, (place, placed_at) in active.items():
        grouped.setdefault(place, []).append((placed_at, item))
    out = {}
    for place, rows in grouped.items():
        ordered = [item for _, item in sorted(rows, reverse=True)]
        out[place] = ordered[:limit] + ([None] if len(ordered) > limit else [])
    return out


def street_frames(tk, rec, pos, art, seed, t0, seconds, fps, T, bodies=False, dialogue=False, creatures=None, viewer=None, band=None):
    """Main Street from the record: positions, refuse, tokens, what each worker carries.

    `viewer` is which worker the camera keeps in the middle, the same one the first-person panel follows:
    an index, or something callable giving one, so the watcher can change while the film runs.
    Left out, the camera sits on the five of them together, as it did before.

    `band` decides what is written along the bottom: a function of the time giving [(worker, line), ...].
    Pass one when the lines are being spoken, so that what is written is what is being said at that moment
    -- the record's own timing cannot be used for both, because a meeting is four lines said one after
    another and they take longer to say than the meeting takes to happen. Left out, the bottom follows the
    record: the exchange that is current, for four seconds."""
    d = tk.Director("Main Street", None, seed=seed)          # no subtitle: it lay across the map and the place names
    names = rec["place_names"]; PL = T.PLACES; sc = 0.9; view = (720 / sc, 440 / sc)
    edges = sorted({(a, b) for a in T.ADJ for b in T.ADJ[a] if a < b}); ev = sorted(rec["events"], key=lambda e: e["t"])
    drops = [e for e in ev if e["event"] == "refuse dropped"]; picks = [e for e in ev if e["event"] == "refuse picked up"]
    placed = [e for e in ev if e["event"] in ("token placed", "token picked up")]
    KC = {"marble": (150, 160, 176), "cloud": (190, 205, 225), "code": (96, 170, 130), "square": (200, 180, 120), "empty": (50, 62, 52)}
    tags = list(WORKERS) + ["#TRASH 2", "#TRASH 3", "#TRASH 4", rec.get("newcomer_name") or "newcomer"]; cols = [GOLD, (120, 200, 255), (255, 140, 200), (170, 255, 140), GREY, GREY, GREY, GREY, (200, 140, 90)]
    houses = [e for e in ev if e["event"] == "house stage"]; lot = rec.get("newcomer_lot_index")
    crew = _creatures(creatures) if creatures else None
    rigs = _rigs(list(WORKERS), seed) if (bodies and crew is None) else {}
    blinks = np.random.default_rng(seed + 11).random((len(WORKERS), int(seconds * fps) + 2)) < 0.045
    exchanges = sorted((e for e in ev if e["event"] == "exchange"), key=lambda e: e["t"]) if dialogue else []
    for f in range(int(seconds * fps)):
        t = t0 + f / fps; sf = min(int(t * SIMFPS), pos.shape[1] - 1)
        cam = np.nanmean(pos[:5, sf], axis=0)
        who = viewer() if callable(viewer) else viewer
        if who is not None and 0 <= who < pos.shape[0] and not np.isnan(pos[who, sf, 0]):
            here = pos[who, sf]                                      # keep the one being watched in the middle
            cam = here if np.isnan(cam).any() else cam + (here - cam) * 0.92
        items = []
        S = lambda x, y: ((x - cam[0]) * sc + 360, (y - cam[1]) * sc + 240)
        vis = lambda x, y: abs(x - cam[0]) < view[0] / 2 + 80 and abs(y - cam[1]) < view[1] / 2 + 80
        for li, poly in enumerate(T.LAND):
            items.append(tk.Fill(f"ld{li}", [S(x, y) for x, y in poly], (34, 52, 36), cost=2))
        for a_, b_ in edges:
            (x0, y0), (x1, y1) = T.NODES[a_], T.NODES[b_]
            if vis(x0, y0) or vis(x1, y1):
                p0, p1 = S(x0, y0), S(x1, y1); dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L_ = math.hypot(dx, dy) + 1e-9; nx, ny = -dy / L_ * 13, dx / L_ * 13
                items.append(tk.Fill(f"r{a_}_{b_}", [(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)], (74, 72, 66), cost=1))
        for i, p in enumerate(PL):
            if vis(p["x"], p["y"]):
                w_, h_ = ((75, 38) if p["kind"] != "empty" else (48, 30)); x, y = S(p["x"], p["y"]); w_, h_ = w_ * sc * 2, h_ * sc * 2
                items.append(tk.Fill(f"b{i}", [(x - w_ / 2, y - h_ / 2), (x + w_ / 2, y - h_ / 2), (x + w_ / 2, y + h_ / 2), (x - w_ / 2, y + h_ / 2)], KC.get(p["kind"], (150, 160, 176)), cost=1))
                if y + h_ / 2 + 3 < 480 - BAND_H - 8:        # the band is painted first, so keep writing out of it
                    items.append(tk.Label(f"n{i}", (x, y + h_ / 2 + 3), T.SHORT.get(p["name"], p["name"]), (225, 235, 225), "hand", 3, "ma"))
        gone = {e["item"] for e in picks if e["t"] <= t}
        for k, e in enumerate(e for e in drops if e["t"] <= t and e["item"] not in gone):  # refuse lying in the street
            if vis(e["x"], e["y"]):
                x, y = S(e["x"], e["y"]); items.append(tk.Stroke(f"rf{k}", [(x - 4, y - 4), (x + 4, y + 4), (x, y), (x + 4, y - 4), (x - 4, y + 4)], RED, 1.6, seed, step=3.0))
        for pi, (pl, rows) in enumerate(_token_stack_rows(placed, t).items()):  # tokens set down, written on their building
            p = PL[names.index(pl)]
            if vis(p["x"], p["y"]):
                x, y = S(p["x"], p["y"])
                for row, it in enumerate(rows):
                    label = "..." if it is None else _short(rec["items"][it]["text"] or it, 16)
                    items.append(tk.Label(f"tk{pi}_{row}", (x, y - 15 + 10 * row), label, GREEN, "hand", 3, "ma"))
        st = max([e["stage"] for e in houses if e["t"] <= t] or [0])
        if st and lot is not None and vis(PL[lot]["x"], PL[lot]["y"]):            # the newcomer's house, in its five stages
            x, y = S(PL[lot]["x"], PL[lot]["y"]); hw = 30
            pts = [(x - hw, y + 20), (x - hw, y + 20 - 8 * min(st, 3)), (x + hw, y + 20 - 8 * min(st, 3)), (x + hw, y + 20)]
            items.append(tk.Fill("house", pts, (150, 110, 80), cost=1))
            if st >= 4:
                items.append(tk.Stroke("roof", [(x - hw - 6, y + 20 - 24), (x, y - 20), (x + hw + 6, y + 20 - 24)], (200, 140, 90), 2.4, seed, step=6.0))
            if st >= 5:
                items.append(tk.Label("hl", (x, y + 24), "moved in", (230, 200, 160), "hand", 3, "ma"))
        said = [r for r in (band(t) or []) if r and r[1]] if band is not None else None
        live = [ex for ex in exchanges if ex["t"] <= t < ex["t"] + BODY_HOLD]
        if said is not None:                                   # whoever is heard is the one whose mouth moves
            talking = {said[0][0]: 0} if said else {}
        else:
            talking = {live[-1]["asker"]: 0, live[-1]["presenter"]: 1} if live else {}
        screen = {}
        for k in range(pos.shape[0]):
            if np.isnan(pos[k, sf, 0]):
                continue
            x, y = S(*pos[k, sf])
            if -40 < x < 760 and -40 < y < 520:
                rig = rigs.get(tags[k]) if k < len(WORKERS) else None
                if crew is not None and k < len(WORKERS):
                    kind = crew.KINDS[k]
                    turn = talking.get(tags[k])
                    m = 0 if turn is None else 1 + ((f + turn * 3) // 2) % 2
                    items += _placed(crew.BUILD[kind](m, int(blinks[k, min(f, blinks.shape[1] - 1)])),
                                     crew, x, y, 0.46, seed)
                elif rig is not None:
                    items += _body_items(tk, k, rig, x, y, 34.0, cols[k], seed)
                else:
                    items.append(tk.Stroke(f"w{k}", QueueHook._ring(x, y - 12, 9), cols[k], 3.0, seed, step=4.0))
                items.append(tk.Label(f"t{k}", (x, y + 6), tags[k], WHITE, "hand", 3, "ma"))
                screen[tags[k]] = (x, y)
                if k < 5:
                    c = rec["carry"][k][sf]
                    if c is not None:
                        items.append(tk.Label(f"c{k}", (x, y - 40), _short(rec["items"][c]["text"] or c.split(":")[-1], 14), GOLD, "hand", 3, "ma"))
        col = lambda who: cols[WORKERS.index(who)] if who in WORKERS else WHITE
        if said is not None:                                                # what is being said, as it is said
            items += _band_items(tk, [(who, col(who), line) for who, line in said], seed)
        elif live:                                                          # no voice: the current exchange, from the record
            e = live[-1]
            ask, offer = _said(rec, e, rec["items"])
            items += _band_items(tk, [(e["asker"], col(e["asker"]), ask),
                                      (e["presenter"], col(e["presenter"]), offer)], seed)
        g = f"f{f}"; d.group(g, items, layer="ink"); d.state["reveal"][g] = d.total(g); d.caption(None); d.push(int(1000 / fps)); d.state["reveal"][g] = 0
        yield d
    return d


def street(*args, **kwargs):
    return _drain(street_frames(*args, **kwargs))


def town_frames(tk, rec, T, seed, t0, seconds, fps):
    """the town in its higher dimensions, rebuilt from the record's machine events (drawing choice C26)"""
    from .machines import Town, MOVES
    d = tk.Director("The town in its higher dimensions", "rebuilt from the record: the machines' moves, the path axes, what is inside", seed=seed)
    town = Town(T.PLACES); names = town.names; ev = sorted([e for e in rec["events"] if e["event"] in ("machine", "item fetched", "token placed", "interpretation opened", "swapped")], key=lambda e: e["t"])
    token_events = sorted([e for e in rec["events"] if e["event"] in ("token placed", "token picked up")], key=lambda e: e["t"])
    opened = []
    rng = np.random.default_rng(seed + 7); dirs = {}
    lying = {nm: list(v) for nm, v in (rec.get("start_art_at") or {}).items()}; lv = rec.get("object_levels", {})
    def dvec(k):
        if k not in dirs:
            a = rng.uniform(0, 2 * math.pi); dirs[k] = np.array([math.cos(a), math.sin(a)])
        return dirs[k]
    cxy = town.base.mean(0); k_ev = 0; last = None
    for f in range(int(seconds * fps)):
        t = t0 + f / fps
        while k_ev < len(ev) and ev[k_ev]["t"] <= t:
            e = ev[k_ev]; k_ev += 1
            if e["event"] == "item fetched" and e["place"] in lying and e["item"] in lying[e["place"]]:
                lying[e["place"]].remove(e["item"]); continue
            if e["event"] == "interpretation opened":
                opened.append(e); continue
            if e["event"] == "swapped" and e.get("a") in names and e.get("b") in names:
                town.swap(names.index(e["a"]), names.index(e["b"])); continue
            if e["event"] != "machine":
                continue
            last = e; md = e.get("machine_did"); pl = e.get("place")
            if md in MOVES and pl in names:
                town.apply(md, names.index(pl))
            elif md == "new axis" and e.get("segment"):
                sg = e["segment"]; town.open_axis(tuple(tuple(x) if isinstance(x, list) else x for x in sg), e.get("route") or [])
            elif md == "inside" and pl in names and e.get("object"):
                town.inside[names.index(pl)].append(e["object"])
        items = []; pts = []
        deposited = _token_stack_rows(token_events, t)
        for i in range(town.n):
            P = town.position(i); xy = (P[:2] - cxy) * 230.0
            for k in range(2, len(P)):
                xy = xy + dvec(k) * P[k] * (16.0 if k < 4 else 3.0)
            x, y = 360 + xy[0], 250 + xy[1]; pts.append((x, y))
            col = GOLD if town.turned[i] else (GREEN if town.lift[i] else WHITE)
            for r_ in range(int(town.ring[i]) + 1):
                items.append(tk.Stroke(f"pl{i}_{r_}", QueueHook._ring(x, y, 5 + 7 * r_), col if r_ == 0 else (120, 200, 255), 1.6, seed, step=4.0))
            if -20 < x < 740 and -20 < y < 500:
                items.append(tk.Label(f"nm{i}", (x, y + 8), _short(town.name(i), 18), (190, 200, 200), "hand", 3, "ma"))
                for row, ob in enumerate(deposited.get(names[i], ())):
                    label = "..." if ob is None else _short(rec["items"][ob]["text"] or ob, 16)
                    items.append(tk.Label(f"dt{i}_{row}", (x, y - 15 + 10 * row), label, GREEN, "hand", 3, "ma"))
            stack = (lying.get(names[i], []))[:6] + town.inside.get(i, [])[:6]
            for j, ob in enumerate(stack):                                 # objects stacked over the place, one step per level of nesting
                h = 12 + 9 * (lv.get(ob, 0) + 1) + 3 * j + 14 * town.out_of_place(i)     # out of place after a swap: it floats higher
                items.append(tk.Stroke(f"ob{i}_{j}", [(x - 3, y - h), (x + 3, y - h)], GREEN if ob in town.inside.get(i, []) else GREY, 2.0, seed, step=3.0))
        for j, e in enumerate(opened[-8:]):                                # opened interpretations, drawn up in the dimensions over the place they were opened at
            if e.get("place") in names:
                x, y = pts[names.index(e["place"])]; h = 30 + 14 * (e.get("level", 0) + 1) + 11 * (j % 4)
                items.append(tk.Label(f"op{j}_{int(e['t'])}", (x, y - h), _short(e["text"], 16), (255, 230, 120), "hand", 3, "ma"))
                items.append(tk.Stroke(f"opl{j}_{int(e['t'])}", [(x, y), (x, y - h + 10)], (120, 110, 60), 1.0, seed, step=6.0))
        cap = f"{t:4.0f}s {town.dims()} dimensions  slice " + " ".join(f"{m[0]}{v:.2f}" for m, v in zip(MOVES, town.point))
        if last is not None:
            cap += f"  {last['worker']} reached {last['believed']}, got {last['actual']}: {last['machine_did']}"
        g = f"f{f}"; d.group(g, items, layer="ink"); d.state["reveal"][g] = d.total(g); d.caption(cap[:96]); d.push(int(1000 / fps)); d.state["reveal"][g] = 0
        yield d
    return d


def town_panel(*args, **kwargs):
    return _drain(town_frames(*args, **kwargs))


def act(rec_path, art_paths, structure_paths, n_acts, k, fps, out, town_dir, main_street, seed=88, viewer_worker=1, likeness=0.0, shape="invented", colour_likeness=0.0, part=0, parts=1, look="settings", canvas="each"):
    import os, sys
    os.environ["PAWNE_MAIN_STREET"] = str(Path(main_street).resolve()); sys.path.insert(0, str(Path(town_dir).resolve()))
    import town as T
    rec = json.loads(Path(rec_path).read_text(encoding="utf-8")); pos = np.load(rec_path + ".pos.npy")
    total = rec["seconds"]; t0 = total * k / n_acts; t1 = total * (k + 1) / n_acts
    t0, t1 = t0 + (t1 - t0) * part / parts, t0 + (t1 - t0) * (part + 1) / parts     # an act may be drawn in pieces to fit in memory; each piece starts its world afresh
    seconds = t1 - t0
    tk = get_toolkit("doodle"); pi = k % len(art_paths); page = f"art_{pi + 1}"
    if canvas == "one":                                                    # D62: all the art on one canvas, every act
        from .art_canvas import merge
        names = [f"art_{q + 1}" for q in range(len(art_paths))]
        art = merge([read_page(pth, seed, side=int(rec.get("art_detail", 560)), need=5) for pth in art_paths], names); page = "+".join(names)
    else:
        art = read_page(art_paths[pi], seed, side=int(rec.get("art_detail", 560)), need=5)
    st = _structure(structure_paths[k % len(structure_paths)])
    hook = QueueHook(rec, page, t0, t1); hook.wants_vertices = True; hook.shape = shape; hook.colour_likeness = colour_likeness
    hook.machines_look = look == "machines"
    if hook.machines_look and "art_readings" not in rec:
        raise SystemExit("--look machines needs a record made with the machines reading the art (art_readings)")
    B, _, run = cutout_scene(tk, {"beat": "party", "start": 0.0, "end": seconds}, art, st, {}, fps, seed + k, 5, False, shape == "invented", True, hook, likeness=likeness, colour_likeness=colour_likeness)
    A = street(tk, rec, pos, art, seed + k, t0, seconds, fps, T)
    tr = rec["art_track"][min(len(rec["art_track"]) - 1, int(t0))][viewer_worker]; vc = hook._char(tr)
    vc = vc if vc is not None else 0
    C = first_person_scene(tk, art, hook.rec, hook.verts, vc, {vc: WORKERS[viewer_worker]}, seed + k, fps, seconds)
    Dt = town_panel(tk, rec, T, seed + k, t0, seconds, fps)
    n = min(len(A.specs), len(B.specs), len(C.specs), len(Dt.specs))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "2880x480", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(n):
        Wd = Image.new("RGB", (2880, 480))
        for i, dd in enumerate((A, B, C, Dt)):
            Wd.paste(dd.render(dd.specs[f][0]).convert("RGB").resize((720, 480)), (i * 720, 0))
        p.stdin.write(Wd.tobytes())
    p.stdin.close(); assert p.wait() == 0
    Path(out + ".json").write_text(json.dumps({"act": k, "from": round(t0, 2), "to": round(t1, 2), "art_page": page, "frames": n, "likeness": likeness, "shape": shape, "colour_likeness": colour_likeness, "art_detail": int(rec.get("art_detail", 560)), "part": part, "parts": parts, "look": look, "canvas": canvas}, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", required=True); ap.add_argument("--art", nargs=3, required=True); ap.add_argument("--structures", nargs="+", required=True)
    ap.add_argument("--acts", type=int, required=True); ap.add_argument("--act", type=int, required=True); ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--town", required=True); ap.add_argument("--main-street", required=True); ap.add_argument("--seed", type=int, default=88); ap.add_argument("--out", required=True)
    ap.add_argument("--likeness", type=float, default=0.0, help="drawing only: 0 = the turned world as before, 1 = each character at its own place on the page")
    ap.add_argument("--shape", choices=["invented", "drawn"], default="invented", help="drawing only: invented shapes from each part's measurements, or the picture's own outlines")
    ap.add_argument("--colour-likeness", type=float, default=0.0, help="drawing only: 0 = colours turned by the colour axis as before, 1 = the colours the picture was drawn in")
    ap.add_argument("--look", choices=["settings", "machines"], default="settings", help="machines: each art piece drawn as the machines in the run read it (D60); settings: by the drawing settings")
    ap.add_argument("--canvas", choices=["each", "one"], default="each", help="one: all the art pictures on one canvas in every act (D62); each: one picture per act")
    ap.add_argument("--part", type=int, default=0); ap.add_argument("--parts", type=int, default=1, help="draw the act in this many pieces (memory)")
    a = ap.parse_args()
    act(a.record, a.art, a.structures, a.acts, a.act, a.fps, a.out, a.town, a.main_street, a.seed, likeness=a.likeness, shape=a.shape, colour_likeness=a.colour_likeness, part=a.part, parts=a.parts, look=a.look, canvas=a.canvas)


if __name__ == "__main__":
    main()

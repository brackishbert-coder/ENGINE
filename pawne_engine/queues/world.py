# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The queue government, run. Every rule here is the owner's (see the specification and the decision ledger, ledger.py); every mechanism
the builder had to pick is a CHOICE in the ledger and is marked here with its ledger id.

  python3 -m pawne_engine.queues.world --town TOWN_DIR --story story.txt --grammar grammar_001.bnf --art a1 a2 a3 --structures s1 .. s6
         --seconds N --seed S [--script script.json] --out record.json

The record holds every event, the readouts sampled through the run, every worker's grammar, the trash grammar, the ledger, and the
positions of the five workers (and #TRASH's extra bodies) at 12 frames a second for the film."""
from __future__ import annotations
import argparse, json, math, os, random, sys
from collections import deque
from pathlib import Path
import numpy as np

from . import ledger
from .closures import extract
from .grammar import Grammar, read_bnf, expand
from .layout import art_units, layout
from .rules import page_relations, rule_from_relation
from .script import load_script, WORKERS

FPS = 12
SPEED = (105, 100, 135, 95, 80)                  # the original simulator's walking speeds for the five
MEET_R, COOL, TURN_S = 75.0, 50.0, 4.0           # the original simulator's meeting distance and cool-down; seconds per question (C11)
TRASH = 4


def _subs(text):
    return {o["text"] for o in extract(text)["objects"]} | {text}


class Body:
    def __init__(self, x, y, node):
        self.x, self.y, self.node = x, y, node; self.route = []; self.goal = None; self.queue = deque(); self.state = "idle"; self.until = 0.0; self.why = None


class Worker:
    def __init__(self, i, body, art_at):
        self.i = i; self.tag = WORKERS[i]; self.bodies = [body]; self.carrying = None; self.personal = Grammar(); self.pending = set()
        self.carrying_from = None
        self.art_at = art_at; self.turn = 0

    @property
    def queue(self):
        return self.bodies[0].queue


class World:
    def __init__(self, T, story_text, bnf_path, pages, page_objs, seconds, seed, script=None, trash_base=None):
        self.trash_base = trash_base; self.T = T; self.seconds = seconds; self.seed = seed; self.r = random.Random(seed); self.t = 0.0
        self.places = T.PLACES; self.names = [p["name"] for p in self.places]
        self.real = [i for i, p in enumerate(self.places) if p["kind"] != "empty"]
        self.city_hall = self.names.index("City Hall")
        # items (D22): the story's closures and endpoints go into the workers' queues; the art goes out to places on the map, to be fetched.
        # Each story object is paired with art by the seed alone (D13, C7); the pairing is what the grammar test reads.
        objs = extract(story_text)["objects"]; units = art_units(pages)
        pairs = layout(objs, units, [self.names[i] for i in self.real], seed)
        ckind = {o["id"]: o["kind"] for o in objs}; self.parent_of = {o["id"]: o["parent"] for o in objs}
        self.items = {p["object"]: {"id": p["object"], "text": p["text"], "art": p["art"], "kind": "object", "about": None, "ckind": ckind[p["object"]]} for p in pairs}
        paired = {}
        for p in pairs:
            paired.setdefault(p["art"], []).append(p["text"])
        for u in units:                                                   # art items: an art unit, read through the story texts the seed paired with it
            self.items[u["art"]] = {"id": u["art"], "text": " ".join(paired.get(u["art"], [])), "art": u["art"], "kind": "art", "about": None, "paired": paired.get(u["art"], []), "ckind": u["kind"]}
            self.parent_of[u["art"]] = u["parent"]
        self.pairs = pairs
        story_ids = [p["object"] for p in pairs]; self.r.shuffle(story_ids)
        self._start_queues = [story_ids[k::5] for k in range(5)]          # C19: dealt to the five queues in turn after a seed shuffle
        art_ids = [u["art"] for u in units]; self.r.shuffle(art_ids)
        self.at_place = {i: [] for i in range(len(self.places))}
        self._start_art = None
        for k, a in enumerate(art_ids):                                   # C20: every art unit, dealt across the non-empty places in turn after a seed shuffle
            self.at_place[self.real[k % len(self.real)]].append(a)
        self._start_art = {self.names[k]: list(v) for k, v in self.at_place.items() if v}
        # grammars: the original, the shared extended one (D14, D15)
        bnf = read_bnf(bnf_path); self.G0 = Grammar(bnf); self.GX = Grammar(bnf); self.bnf_path = bnf_path
        self.doc = expand(bnf, "document") if "document" in bnf else None
        # relationship lines a worker can travel (D19, C8)
        self.rels = {}
        for (name, art), pg in zip(pages, page_objs):
            for rel in page_relations(name, art, pg):
                self.rels.setdefault(rel["a"], []).append(rel); self.rels.setdefault(rel["b"], []).append({**rel, "a": rel["b"], "b": rel["a"]})
        chars = [u["art"] for u in units if u["kind"] == "character"]
        # where each art unit sits in the art space, all its axes (for the trash grammar's arrangement, C18)
        from .trash_grammar import TrashSpace
        art_pos = {}
        for (name, art), pg in zip(pages, page_objs):
            for ci, c in enumerate(pg.chars):
                art_pos[f"{name}:char{c['id']}"] = pg.home[ci].copy()
            for pi_, p in enumerate(art["parts"]):
                art_pos[f"{name}:part{p['id']}"] = pg.home[int(pg.char_of_i[pi_])].copy()
        relpairs = {(r["a"], r["b"]) for v in self.rels.values() for r in v}
        self.trash_space = TrashSpace(art_pos, relpairs); self.trash_snap = []
        # the five workers: each starts at a seed-chosen place and on a seed-chosen art character (C10)
        self.W = []
        for i in range(5):
            p = self.places[self.r.choice(self.real)]
            self.W.append(Worker(i, Body(p["dx"], p["dy"], p["door"]), self.r.choice(chars)))
            self.W[-1].queue.extend(self._start_queues[i])
        if self.trash_base is None:
            self.trash_base = len(self.W[TRASH].queue)                    # C21: #TRASH's original length is its starting queue's length
        from .machines import Town, Engine
        self.town = Town(self.places); self.engine = Engine(self.town, self.log)
        from .invitations import Invitations
        self.invites = Invitations(self.log); self.unlocked = set()
        self.town.hooks = {"consume": self.consume, "ring": self.ring_lock}
        roads = getattr(T, "ROADS", None)                                 # D59: the path machine counts only true road segments
        self.road_mid = [((T.NODES[a][0] + T.NODES[b][0]) / 2, (T.NODES[a][1] + T.NODES[b][1]) / 2, a, b) for a, b in roads] if roads else None
        self.art_triggered = set(); self.opened = set(); self._n_new = 0
        self.readings = {}                                                # the machines' interpretation of each art piece: [(t, worker, believed, actual)]
        outs = ["object", "rule", "joined", "line", "key"]; self.r.shuffle(outs)             # D48: one combine outcome per worker, by the seed
        for w, o in zip(self.W, outs):
            w.outcome = o; w.keys = set()
        carded = sorted({p["art"] for p in pairs}); self.card_of = {pi: self.r.choice(carded) for pi in self.real}   # D50, C27
        self.newcomer = None
        self.master_at = self.r.choice(self.real); self.master_holder = None
        self._master_start = self.names[self.master_at]
        self.items["master-key"] = {"id": "master-key", "text": "", "art": None, "kind": "key", "about": None, "ckind": "key"}   # D42: an item in a queue      # D30: one master key, placed by the seed, held by nobody
        self.refuse = []; self.tokens = {}            # refuse: [{item, x, y}]; tokens placed: {item: place index}
        self.events = []; self.readouts = []; self.cool = {}; self.busy_until = {}
        self.script = load_script(script, set(self.names)) if script else []; self._next_script = 0
        NF = int(seconds * FPS); self.pos = np.full((5 + 3 + 1, NF, 2), np.nan, np.float32); self.NF = NF
        self.carry_track = [[None] * NF for _ in range(5)]; self.art_track = []

    # ---------------------------------------------------------------- grammar tests
    def levels(self, w):
        return (self.G0, self.GX, w.personal)

    def produced(self, w):
        t, a = set(), set()
        for g in self.levels(w):
            tt, aa = g.produced(); t |= tt; a |= aa
        return t, a

    def fits(self, item, w):
        """D14, D17, D18: the item's text and its paired art must both fit, at one of the three levels"""
        if item["kind"] == "art":                                         # an art item fits when the grammar produces that art unit
            for name, g in zip(("original", "extended", "personal"), self.levels(w)):
                if self.art_in(item["art"], g.produced()[1]):
                    return name
            return None
        for name, g in zip(("original", "extended", "personal"), self.levels(w)):
            tt, aa = g.produced()
            if item["text"] in tt and (item["art"] is None or self.art_in(item["art"], aa)):
                return name
        tt, aa = self.produced(w)                                         # text from one level, art from another still fits the grammar as the worker holds it
        if item["text"] in tt and (item["art"] is None or self.art_in(item["art"], aa)):
            return "combined"
        return None

    # ---------------------------------------------------------------- the machines interpreting the art
    def _reach(self, unit, actual):
        """C32: which pieces one reading reaches. object -> none beyond itself; path -> the pieces its relationship lines reach;
        inside -> the parts it holds and the character that holds it."""
        if actual == "path":
            return {r["b"] for r in self.rels.get(unit, ())}
        if actual == "inside":
            out = {k for k, v in self.parent_of.items() if v == unit and k in self.items and self.items[k].get("kind") == "art"}
            if self.parent_of.get(unit):
                out.add(self.parent_of[unit])
            return out
        return set()

    def _root(self, u):
        g = self.art_group
        while g.get(u, u) != u:
            g[u] = g.get(g[u], g[u]); u = g[u]
        return u

    def read_art(self, w, unit, believed, actual):
        """D60, D61: a machine reads an art piece; owner D62: each piece is an art machine, and the pieces a reading reaches combine with it
        into one machine (C33: combining carries through: a piece in a combined machine is understood as all of it)."""
        joined = sorted(self._reach(unit, actual))
        self.readings.setdefault(unit, []).append((round(self.t, 2), w.tag, believed, actual, joined))
        self.art_group = getattr(self, "art_group", {}); self.art_members = getattr(self, "art_members", {})
        for v in joined:
            a, b = self._root(unit), self._root(v)
            if a != b:
                self.art_group[b] = a
                self.art_members.setdefault(a, {a}).update(self.art_members.pop(b, {b}))
        r = self._root(unit)
        self.log("art read", worker=w.tag, art=unit, believed=believed, actual=actual, joined=joined, machine_size=len(self.art_members.get(r, {r})))

    def understood_as(self, unit):
        """owner D62, C33: the whole combined art machine the piece is part of (just itself if nothing has joined it)"""
        if not hasattr(self, "art_group"):
            return {unit}
        r = self._root(unit)
        return set(self.art_members.get(r, {unit}))

    def art_in(self, unit, arts):
        """does a grammar's produced art take in this piece, as the machines have interpreted it"""
        return any(u in arts for u in self.understood_as(unit))

    def place_scores(self, text, w):
        """D4, D21: the item read through the worker's grammar against the name of every place: the count of sub-closures the item and the
        place name share that the grammar can produce (C12). -> {place index: score} for scores above zero"""
        tt, _ = self.produced(w); mine = _subs(text) & tt; out = {}
        if not mine:
            return out
        for i in range(len(self.names)):
            s = len(mine & _subs(self.town.name(i)))
            if s:
                out[i] = s
        return out

    def best_place(self, text, w):
        sc = self.place_scores(text, w)
        if not sc:
            return [], 0
        top = max(sc.values()); return sorted(i for i, s in sc.items() if s == top), top

    # ---------------------------------------------------------------- uncertainty (D9 with D16, C1)
    def uncertainty(self, w):
        q = list(w.queue) + ([x for b in w.bodies[1:] for x in b.queue])
        a = sum(1 for i in q if self.items[i]["kind"] != "question" and self.fits(self.items[i], w) is None)
        b = c = 0
        if w.carrying is not None:
            it = self.items[w.carrying]; b = 0 if self.fits(it, w) else 1
            places, _ = self.best_place(it["text"], w); c = 0 if len(places) == 1 else 1
        d = len(w.pending)
        return {"queue": a, "carried": b, "place": c, "rules": d, "total": a + b + c + d}

    # ---------------------------------------------------------------- movement
    def go(self, body, pi, why):
        P = self.places[pi]; body.route = [(x, y) for x, y in self.T.path(body.node, P["door"])] if body.node != P["door"] else [(P["dx"], P["dy"])]
        body.goal = pi; body.state = "walk"; body.why = why

    def go_to_refuse(self, w, body):
        """Route #TRASH to the refuse itself, using the nearest road node for the final leg."""
        if not self.refuse:
            return False
        rf = min(self.refuse, key=lambda r: math.hypot(r["x"] - body.x, r["y"] - body.y))
        nodes = self.T.NODES
        node = min(range(len(nodes)), key=lambda n: (nodes[n][0] - rf["x"]) ** 2 + (nodes[n][1] - rf["y"]) ** 2)
        choices = [i for i, p in enumerate(self.places) if p["door"] == node]
        if not choices:
            # Every traversable road node should have a corresponding place door.
            return False
        pi = choices[0]
        route = [(x, y) for x, y in self.T.path(body.node, node)] if body.node != node else []
        route.append((float(rf["x"]), float(rf["y"])))
        body.route = route; body.goal = pi; body.state = "walk"; body.why = "refuse"
        return True

    def wander(self, w, body):
        """C13: a worker that has been told nowhere to go walks to a seed-chosen place, as the original simulator's walkers carried things about"""
        self.go(body, self.r.choice(self.real), "wander")

    def travel_relation(self, w):
        self._last_line = getattr(self, "_last_line", {})
        """D19, C14: one relationship line travelled per road point passed; the line is chosen by the seed among the lines at the worker's art unit"""
        lines = self.rels.get(w.art_at)
        if not lines:
            return
        rel = self.r.choice(lines); w.art_at = rel["b"]; self.log("line travelled", worker=w.tag, a=rel["a"], b=rel["b"], kind=rel["kind"])
        w.seeing = rel["b"]                                                # owner D61: the path machine on this step is the machine seeing this piece
        rule = rule_from_relation({"kind": rel["kind"], "a": rel["a"], "b": rel["b"]}, self.pairs)
        if w.personal.add(rule):
            w.pending.add(rule["id"]); self.log("rule travelled", worker=w.tag, rule=rule["id"], kind=rule["kind"], produces=len(rule["produces"]))

    def step_body(self, w, body, dt, speed):
        if body.state != "walk":
            return False
        if w.i == TRASH:
            self.collect_refuse(w, body)
        d = speed * dt
        while d > 0 and body.route:
            tx, ty = body.route[0]; L = math.hypot(tx - body.x, ty - body.y)
            if L <= d:
                prev = (round(body.x), round(body.y)); body.x, body.y = tx, ty; d -= L; body.route.pop(0); self.travel_relation(w)
                seg = tuple(sorted((prev, (round(tx), round(ty)))))      # D27: walking a road segment reaches for the path machine
                if self.road_mid and seg[0] != seg[1]:                    # D59: the true road segment this piece of walking lies on
                    mx, my = (seg[0][0] + seg[1][0]) / 2, (seg[0][1] + seg[1][1]) / 2
                    k = min(range(len(self.road_mid)), key=lambda q: (self.road_mid[q][0] - mx) ** 2 + (self.road_mid[q][1] - my) ** 2)
                    seg = ("road", self.road_mid[k][2], self.road_mid[k][3])
                if seg[0] != seg[1]:
                    it = w.carrying if (w.carrying is not None and self.items[w.carrying]["kind"] != "art") else None   # D41: carried art has had its trigger for this worker
                    body.last_seg = seg
                    actual, _ = self.engine.use(w.tag, "path", {"segment": seg, "route": [body.goal], "place": body.goal, "object": it, "kind": self.items[it]["ckind"] if it else None, "path_object": True})
                    seen = getattr(w, "seeing", None); w.seeing = None
                    if seen is not None and (seen, w.tag) not in self.art_triggered:     # D61: walking onto a piece is the machine seeing it, once per worker per piece
                        self.art_triggered.add((seen, w.tag)); self.read_art(w, seen, "path", actual)
            else:
                body.x += (tx - body.x) / L * d; body.y += (ty - body.y) / L * d; d = 0
            if w.i == TRASH:
                self.collect_refuse(w, body)
        if not body.route:
            body.state = "idle"; body.node = self.places[body.goal]["door"]; body.until = self.t + 0.8
            return True
        return False

    def collect_refuse(self, w, body):
        """#TRASH picks up every discarded item within reach, including between destinations."""
        nearby = [rf for rf in self.refuse if math.hypot(rf["x"] - body.x, rf["y"] - body.y) < 60]
        for rf in nearby:
            self.refuse.remove(rf)
            body.queue.append(rf["item"])
            place = min(range(len(self.places)), key=lambda i: math.hypot(self.places[i]["dx"] - body.x,
                                                                          self.places[i]["dy"] - body.y))
            self.log("refuse picked up", worker=w.tag, item=rf["item"], body=w.bodies.index(body), place=self.names[place])
            self.touch(w, rf["item"], place)
        if nearby:
            self.check_split(w)

    def connections(self, piece, w):
        """C29: what an opened interpretation shows: nesting either way, shared sub-closures, paired art joined by a relationship line"""
        it = self.items[piece]; mine = _subs(it["text"]); out = []
        lines = {r["b"] for r in self.rels.get(it["art"], [])}
        for k in w.queue:
            if k == piece or self.items[k]["kind"] != "object":
                continue
            o = self.items[k]
            if self.parent_of.get(k) == piece or self.parent_of.get(piece) == k or (mine & _subs(o["text"])) or o["art"] in lines:
                out.append(k)
        return out

    def open_interpretation(self, w, piece, by, **lock):
        """D45, D46, D49, D50: the interpretation opens; the piece becomes a key to every building whose card is its art; the worker sees its
        connections and combines them by its outcome (D47, D48)"""
        self.opened.add(piece); it = self.items[piece]
        doors = [pi for pi, a in self.card_of.items() if a == it["art"]]
        for pi in doors:
            w.keys.add(pi)
        con = self.connections(piece, w)
        b = w.bodies[0]; near = min(range(len(self.places)), key=lambda i: math.hypot(self.places[i]["dx"] - b.x, self.places[i]["dy"] - b.y))
        self.log("interpretation opened", worker=w.tag, item=piece, text=it["text"], by=by, keys=[self.names[p] for p in doors], connections=con, place=self.names[near], level=self._levels(piece), **lock)
        if con:
            self.combine(w, [piece] + con)

    def combine(self, w, ids):
        texts = [self.items[i]["text"] for i in ids]; arts = [self.items[i]["art"] for i in ids if self.items[i]["art"]]; o = w.outcome
        if o in ("object", "joined"):
            self._n_new += 1; nid = f"m{self._n_new:03d}"
            text = ("( " + " ".join(texts) + " )") if o == "object" else "".join(texts)
            self.items[nid] = {"id": nid, "text": text, "art": arts[0] if arts else None, "kind": "object", "about": None, "ckind": "bracket()" if o == "object" else "joined"}
            for i in ids:
                if i in w.queue:
                    w.queue.remove(i)
                self.parent_of[i] = nid
            self.parent_of[nid] = None; w.queue.append(nid); self.log("combined", worker=w.tag, outcome=o, made=nid, text=text, parts=ids); self.touch(w, nid, w.bodies[0].goal)
        elif o == "rule":
            rule = {"id": "combine:" + "+".join(ids), "kind": "combine", "produces": texts + [" ".join(texts)], "art": arts}
            if w.personal.add(rule):
                w.pending.add(rule["id"])
            self.log("combined", worker=w.tag, outcome=o, rule=rule["id"], parts=ids)
        elif o == "line":
            for a in arts:
                for b in arts:
                    if a != b:
                        self.rels.setdefault(a, []).append({"kind": "combined", "a": a, "b": b, "level": "combined"})
            self.log("combined", worker=w.tag, outcome=o, line=arts, parts=ids)
        elif o == "key":
            g = w.bodies[0].goal
            if g is not None:
                w.keys.add(g)
            self.log("combined", worker=w.tag, outcome=o, key=self.names[g] if g is not None else None, parts=ids)

    def ring_lock(self, i):
        """D51: ring is protection: the place is locked, even if it was unlocked"""
        was = i in self.unlocked; self.unlocked.discard(i); self.log("ringed", place=self.names[i], relocked=was)

    def mixture(self, i):
        """D53, D55: a building's live mix of path, object and inside, from whatever is attached to it now (nothing stored):
        the grammar on its card's art (the pieces' kinds), the relationship lines through that art, what has been placed inside it, its keys"""
        from .machines import move_for
        card = self.card_of.get(i); v = np.zeros(3)                       # path, object, inside
        if card is None:
            return v
        for k, it in self.items.items():
            if it["kind"] == "object" and it["art"] == card:
                ck = it.get("ckind", "endpoint")
                if ck.startswith("bracket") or ck in ("comment", "quote", "sentence"):
                    v[2] += 1
                elif ck in ("joined", "dotted") or (ck == "endpoint" and not any(c.isalnum() for c in it["text"])):
                    v[0] += 1
                else:
                    v[1] += 1
        v[0] += 0.1 * len(self.rels.get(card, []))
        v[2] += len(self.town.inside.get(i, [])) + sum(1 for x, p in self.tokens.items() if p == i) + sum(1 for w in self.W if i in getattr(w, "keys", ()))
        s_ = v.sum(); return v / s_ if s_ else v

    def consume(self, i):
        """D52, D54, D57: swap with the most opposite building; ringed buildings never swap; ties go to invitations (D58)"""
        if self.town.ring[i] > 0:
            self.log("swap blocked by ring", place=self.names[i]); return
        mi = self.mixture(i); cands = [j for j in self.real if j != i and self.town.ring[j] == 0]
        if not cands:
            return
        d = {j: float(np.abs(self.mixture(j) - mi).sum()) for j in cands}; top = max(d.values())
        tied = sorted(j for j, x in d.items() if abs(x - top) < 1e-9)
        if len(tied) == 1:
            j = tied[0]
        else:
            j = self.invites.resolve(self.t, i, tied, self.names, lambda b: int(np.argmax(self.mixture(b)[[1, 0, 2]])) if self.mixture(b).any() else 0,
                                     lambda b: not self.town.inside.get(b) and not any(p == b for p in self.tokens.values()) and self.town.ring[b] == 0)
            if j is None:
                return
        self.town.swap(i, j); self.log("swapped", a=self.names[i], b=self.names[j], distance=round(top, 4))

    def other_keys(self):
        return sum(len(getattr(w, "keys", ())) for w in self.W)

    def has_master(self, w):
        """D42, D43: the master key works for whoever holds it in a queue, and stops working once any other key exists"""
        return any("master-key" in b.queue for b in w.bodies) and self.other_keys() == 0

    def holder(self):
        return next((w.tag for w in self.W if any("master-key" in b.queue for b in w.bodies)), None)

    def touch(self, w, item, place):
        """D26, D36: a worker interacts with an object: the object machine is reached for (the engine decides what happens)"""
        it = self.items.get(item, {})
        if it.get("kind") == "art":                                       # D41: an art object triggers the object machine every time a new worker touches it
            if (item, w.tag) in self.art_triggered:
                return None, {}
            self.art_triggered.add((item, w.tag))
            actual, done = self.engine.use(w.tag, "object", {"place": place, "object": item, "kind": it.get("ckind")})
            self.read_art(w, item, "object", actual)                         # D60: the machine that answered is how this worker read the piece
            return actual, done
        return self.engine.use(w.tag, "object", {"place": place, "object": item, "kind": it.get("ckind")})

    # ---------------------------------------------------------------- arriving
    def arrive(self, w, body):
        pi = body.goal; P = self.places[pi]
        if pi == self.city_hall and w.pending:                            # D15, D16: rules turned in at City Hall join the extended grammar
            for r in w.personal.extra:
                if r["id"] in w.pending:
                    self.GX.add(r)
            self.log("rules turned in", worker=w.tag, n=len(w.pending)); w.pending = set()
        if w.i == TRASH:
            self.collect_refuse(w, body)
        if self.master_at is not None and pi == self.master_at:            # D30, D42: the master key is found where it lies and goes into the finder's queue
            body.queue.append("master-key"); self.master_at = None; self.log("master key found", worker=w.tag, place=P["name"])
        if w.carrying is not None:                                        # D4, R22: does the carried token belong here?
            places, _ = self.best_place(self.items[w.carrying]["text"], w)
            if pi in places and self.fits(self.items[w.carrying], w):
                if pi not in self.unlocked and not self.has_master(w) and not (pi in getattr(w, "keys", set())):     # D29, D42, D43: going inside needs a key
                    self.log("door shut", worker=w.tag, place=P["name"])
                else:
                    if pi not in self.unlocked:                           # C31: a door opened with a key stays unlocked until a ring locks it again
                        self.unlocked.add(pi); self.log("door unlocked", worker=w.tag, place=P["name"])
                    it = w.carrying; w.carrying = None; w.carrying_from = None; actual, _ = self.engine.use(w.tag, "inside", {"place": pi, "object": it})
                    self.log("token placed", worker=w.tag, item=it, place=P["name"], believed="inside", actual=actual)
                    if actual == "inside":
                        self.tokens[it] = pi
                    else:                                                 # C23: the inside was swapped away; the token is left lying at the place
                        self.at_place[pi].append(it)
            elif not places and w.carrying_from is not None and pi != w.carrying_from:
                # An item with no semantic destination must not become permanent invisible cargo.
                # The walker deliberately leaves it outside at the next different building visited.
                it = w.carrying; w.carrying = None; w.carrying_from = None; self.tokens[it] = pi
                self.log("token placed", worker=w.tag, item=it, place=P["name"], believed="dropoff", actual="outside")
        for it in [x for x, p in self.tokens.items() if p == pi]:          # R23: a placed token stays until another worker decides it does not belong here
            places, _ = self.best_place(self.items[it]["text"], w)
            if w.carrying is None and len(places) == 1 and places[0] != pi:
                del self.tokens[it]; w.carrying = it; w.carrying_from = pi; self.log("token picked up", worker=w.tag, item=it, place=P["name"], to=self.names[places[0]]); self.touch(w, it, pi)
                self.go(body, places[0], "carry"); return
        if w.carrying is None and self.at_place[pi]:                       # D2: starting items are fetched
            it = self.at_place[pi].pop(0); w.carrying = it; w.carrying_from = pi; self.log("item fetched", worker=w.tag, item=it, place=P["name"]); self.touch(w, it, pi)

    # ---------------------------------------------------------------- the exchange (R13 to R21)
    def question(self, w):
        """D3, C15: a question at the top of the queue is asked; else carrying: where does this belong; else an object at the top of the
        queue: where does this item go; else: where do I go for my next item"""
        if w.queue and self.items[w.queue[0]]["kind"] == "question":
            qid = w.queue.popleft(); w.queue.append(qid); q = self.items[qid]; return {"ask": q["text"], "about": q["about"], "kind": "queued"}
        if w.carrying is not None:
            return {"ask": "where does this belong?", "about": w.carrying, "kind": "belong"}
        if w.queue:
            return {"ask": "where does this item go?", "about": w.queue[0], "kind": "item"}
        return {"ask": "where do I go for my next item?", "about": None, "kind": "next"}

    def judge(self, receiver, presenter, item):
        """R15, R16: does the item answer, in the form of the grammar? It must fit (text and art, D18), at the receiver's levels, or only by way
        of a rule the presenter holds (then the receiver takes that rule up). Its answer is the place(s) it matches best."""
        lvl = self.fits(item, receiver); taken = []
        if lvl is None:
            need = [r for r in presenter.personal.extra if item["art"] in r.get("art", ()) or item["text"] in r.get("produces", ())]
            trial = receiver.personal.copy()
            for r in need:
                trial.add(r)
            save = receiver.personal; receiver.personal = trial
            if self.fits(item, receiver):
                lvl = "new rule"; taken = [r for r in need if r["id"] not in {x["id"] for x in save.extra}]
            receiver.personal = save
        if lvl is None:
            return None
        places, score = self.best_place(item["text"], receiver) if not taken else self._best_with(receiver, taken, item["text"])
        return {"level": lvl, "places": places, "score": score, "rules": taken}

    def _best_with(self, w, rules, text):
        save = w.personal; w.personal = save.copy()
        for r in rules:
            w.personal.add(r)
        out = self.best_place(text, w); w.personal = save; return out

    def present(self, presenter):
        """R14: the top three of the queue; #TRASH presents everything in all its bodies' queues"""
        if presenter.i == TRASH:
            out = []
            for b in presenter.bodies:
                out += list(b.queue); b.queue.clear()
            return out
        return [presenter.queue.popleft() for _ in range(min(3, len(presenter.queue)))]

    def exchange(self, asker, presenter, where):
        q = self.question(asker); shown = self.present(presenter)
        if "master-key" in shown:                                         # D44: when the master key is offered, the asker simply takes it
            shown.remove("master-key"); asker.queue.append("master-key"); self.log("master key taken", asker=asker.tag, presenter=presenter.tag)
        verdicts = {i: self.judge(asker, presenter, self.items[i]) for i in shown}
        fit = {i: v for i, v in verdicts.items() if v is not None}
        ev = {"asker": asker.tag, "presenter": presenter.tag, "question": q["ask"], "about": q["about"], "presented": shown, "place": self.names[where] if where is not None else None}
        if not fit:                                                       # R19: tied at nothing: all of them are refuse (#TRASH keeps its own, R21)
            self.drop(presenter, shown, asker); ev.update(outcome="nothing fits"); self.log("exchange", **ev); return
        top = max(v["score"] for v in fit.values())
        best = [i for i, v in fit.items() if v["score"] == top]
        if top == 0:                                                      # C16: it fits the grammar but points to no place: rejected, back to the presenter
            for i in best:
                self._give_back(presenter, i)
            rest = [i for i in shown if i not in best]; self.drop(presenter, rest, asker)
            ev.update(outcome="rejected", rejected=best, refuse=rest); self.log("exchange", **ev); return
        for i in best:                                                    # R17, R20: all tied best answers are taken, to the bottom of the asker's queue
            asker.queue.append(i); self.touch(asker, i, where)
            for r in fit[i]["rules"]:
                if asker.personal.add(r):
                    asker.pending.add(r["id"]); self.log("rule taken up", worker=asker.tag, rule=r["id"], from_=presenter.tag)
        rest = [i for i in shown if i not in best]; self.drop(presenter, rest, asker)
        answer = fit[best[0]]["places"]
        ev.update(outcome="accepted", accepted=best, refuse=rest, answer=[self.names[p] for p in answer]); self.log("exchange", **ev)
        self.act_on_answer(asker, q, answer)

    def _give_back(self, presenter, i):
        (presenter.bodies[0] if presenter.i == TRASH else presenter).queue.append(i)

    def drop(self, presenter, items, asker):
        if not items:
            return
        if presenter.i == TRASH:                                          # R21: #TRASH never drops refuse
            for i in items:
                presenter.bodies[0].queue.append(i)
            self.check_split(presenter); return
        b = presenter.bodies[0]
        for i in items:                                                   # R18: refuse in the street where the meeting was
            rx, ry = b.x + self.r.uniform(-20, 20), b.y + self.r.uniform(-20, 20); self.refuse.append({"item": i, "x": rx, "y": ry}); self.log("refuse dropped", item=i, by=presenter.tag, x=round(rx, 1), y=round(ry, 1))

    def act_on_answer(self, w, q, places):
        """C17: the asker goes to the first of the places the answer points to (the places tied at the top, in map order)"""
        b = w.bodies[0]
        if q["kind"] == "item" and w.carrying is None and q["about"] in w.queue:
            w.queue.remove(q["about"]); w.carrying = q["about"]; w.carrying_from = None
        self.go(b, places[0], q["kind"])

    # ---------------------------------------------------------------- #TRASH (R26 to R31)
    def check_split(self, w):
        base = self.trash_base
        if base is None:
            return
        for b in list(w.bodies):
            if len(b.queue) > 2 * base:
                if len(w.bodies) < 4:                                     # R27, C2: a new body; the queue is cut in order, the second half goes to it
                    nb = Body(b.x, b.y, b.node); q = list(b.queue); h = len(q) // 2
                    b.queue = deque(q[:h]); nb.queue = deque(q[h:]); w.bodies.append(nb); self.log("trash body created", bodies=len(w.bodies))
                else:
                    b.overfull = True                                     # R30: at four bodies, over the limit again: it will force items on those it meets

    def force(self, trash_body, other):
        if getattr(trash_body, "overfull", False) and trash_body.queue:
            it = trash_body.queue.popleft(); other.queue.appendleft(it); self.log("item forced", item=it, onto=other.tag)
            trash_body.overfull = len(trash_body.queue) > 2 * (self.trash_base or 0)

    def trash_target(self, body):
        if not self.refuse:
            return None
        rf = min(self.refuse, key=lambda r: math.hypot(r["x"] - body.x, r["y"] - body.y))
        return min(range(len(self.places)), key=lambda i: math.hypot(self.places[i]["dx"] - rf["x"], self.places[i]["dy"] - rf["y"]))

    # ---------------------------------------------------------------- meetings
    def meet(self, a, ab, b, bb, scripted=None):
        """D5: the more uncertain asks first; a tie goes to the script's order, an unscripted meeting keeps the original coin flip"""
        ua, ub = self.uncertainty(a)["total"], self.uncertainty(b)["total"]
        if ua != ub:
            first, second = (a, b) if ua > ub else (b, a)
        elif scripted:
            first, second = (a, b) if scripted.index(a.tag) < scripted.index(b.tag) else (b, a)
        else:
            first, second = (a, b) if self.r.randrange(2) == 0 else (b, a)
        where = min(range(len(self.places)), key=lambda i: math.hypot(self.places[i]["dx"] - ab.x, self.places[i]["dy"] - ab.y))
        self.log("meeting", workers=[a.tag, b.tag], first=first.tag, uncertainty={a.tag: ua, b.tag: ub}, place=self.names[where], scripted=bool(scripted))
        for x, xb in ((a, ab), (b, bb)):                                  # R30: an overfull #TRASH body forces its top item onto the other
            if x.i == TRASH:
                self.force(xb, b if x is a else a)
        self.exchange(first, second, where); self.exchange(second, first, where)  # C11: each asks once, the first asker first
        for x, xb in ((a, ab), (b, bb)):
            xb.state = "talk"; xb.until = self.t + 2 * TURN_S
        self.cool[tuple(sorted((a.i, b.i)))] = self.t + COOL

    # ---------------------------------------------------------------- readouts (R39 to R46), never used to decide anything
    def readout(self):
        out = {"t": round(self.t, 2), "workers": {}}
        for w in self.W:
            tt, aa = self.produced(w); kinds = {}
            for g in self.levels(w):
                for r in g.extra:
                    kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
            out["workers"][w.tag] = {"document_derives": self.doc in tt if self.doc else None,
                                      "story_pieces_covered": sum(1 for it in self.items.values() if it["kind"] == "object" and self.fits(it, w)),
                                      "art_covered": sum(1 for it in self.items.values() if it["kind"] == "art" and self.fits(it, w)),
                                      "rules_personal": len(w.personal.extra), "rules_pending": len(w.pending), "rule_kinds": kinds,
                                      "queue": [len(b.queue) for b in w.bodies], "uncertainty": self.uncertainty(w)}
        rd = [x[3] for v in self.readings.values() for x in v]; mm = [len(v) for v in getattr(self, "art_members", {}).values() if len(v) > 1]
        out["art_read"] = {"pieces": len(self.readings), "readings": len(rd), "object": rd.count("object"), "path": rd.count("path"), "inside": rd.count("inside"),
                           "combined_machines": len(mm), "largest_machine": max(mm, default=1), "pieces_in_combined": sum(mm)}
        out.update(refuse=len(self.refuse), trash_bodies=len(self.W[TRASH].bodies), tokens_placed=len(self.tokens), extended_rules=len(self.GX.extra),
                   town_dimensions=self.town.dims(), keys={w.tag: len(w.keys) for w in self.W}, opened=len(self.opened),
                   newcomer=(None if self.newcomer is None else {"state": self.newcomer.state, "house": self.newcomer.house_stage, "opened": self.newcomer.opened, "guesses": self.newcomer.guesses}), slice_point=self.town.point.round(4).tolist(), belief_gap=self.engine.gap(), master_key=self.holder())
        self.readouts.append(out)

    def log(self, event_name, **kw):
        self.events.append({"t": round(self.t, 3), "event": event_name, **{k.rstrip("_"): v for k, v in kw.items()}})

    # ---------------------------------------------------------------- the run
    def run(self):
        dt = 1.0 / FPS
        for w in self.W:
            self.wander(w, w.bodies[0])
        for f in range(self.NF):
            self.t = f * dt
            while self._next_script < len(self.script) and self.script[self._next_script]["time"] <= self.t:
                m = self.script[self._next_script]; self._next_script += 1; pi = self.names.index(m["place"])
                for tg in m["workers"]:
                    self.go(self.W[WORKERS.index(tg)].bodies[0], pi, "scripted"); self.W[WORKERS.index(tg)].bodies[0].script = m
            for w in self.W:
                acting = w.bodies if w.i != TRASH else [w.bodies[f % len(w.bodies)]]      # C3, D23: #TRASH's bodies take turns, so each body moves only on its turn: #TRASH gets slower the more it is split
                for b in acting:
                    if b.state == "talk" and self.t < b.until:
                        continue
                    if b.state == "talk":
                        b.state = "idle"
                    if b.state == "idle" and self.t >= b.until:
                        if w.i == TRASH:
                            if not self.go_to_refuse(w, b):
                                self.wander(w, b)
                        else:
                            self.wander(w, b)
                    if self.step_body(w, b, dt, SPEED[w.i] * 0.55):
                        self.arrive(w, b)
            bodies = [(w, b) for w in self.W for b in w.bodies]
            for x in range(len(bodies)):
                for y in range(x + 1, len(bodies)):
                    (a, ab), (c, cb) = bodies[x], bodies[y]
                    if a is c or ab.state == "talk" or cb.state == "talk":
                        continue
                    if math.hypot(ab.x - cb.x, ab.y - cb.y) < MEET_R and self.cool.get(tuple(sorted((a.i, c.i))), 0) <= self.t and self.t > 4:
                        sc = getattr(ab, "script", None) if getattr(ab, "script", None) is getattr(cb, "script", 0) else None
                        self.meet(a, ab, c, cb, sc["workers"] if sc else None)
            for k, w in enumerate(self.W):
                self.pos[k, f] = (w.bodies[0].x, w.bodies[0].y); self.carry_track[k][f] = w.carrying
            for j, b in enumerate(self.W[TRASH].bodies[1:]):
                self.pos[5 + j, f] = (b.x, b.y)
            if self.newcomer is not None:
                self.newcomer.step(self.t, dt)
                if self.newcomer.x is not None:
                    self.pos[8, f] = (self.newcomer.x, self.newcomer.y)
            if f % FPS == 0:                                                 # #TRASH organizes its queue a little every second (C18)
                tq = [self.items[i] for b in self.W[TRASH].bodies for i in b.queue]; self.trash_space.step(tq, 1)
            if f % (FPS * 10) == 0:
                self.readout(); self.trash_snap.append({"t": round(self.t, 2), "pos": {k: [round(float(x), 4) for x in v] for k, v in self.trash_space.pos.items()}})
            if f % FPS == 0:
                self.art_track.append([w.art_at for w in self.W])
        self.t = self.seconds; self.readout()

    def _levels(self, k):
        from .machines import object_levels
        return object_levels(k, self.items, self.parent_of)

    def export(self):
        from .trash_grammar import trash_grammar
        tg = trash_grammar(self)
        return {"format": "pawne.queue-government.v1", "seconds": self.seconds, "seed": self.seed, "ledger": ledger.export(),
                "items": self.items, "start_layout": self.pairs, "events": self.events, "readouts": self.readouts,
                "grammars": {w.tag: {"personal": w.personal.extra, "pending": sorted(w.pending)} for w in self.W},
                "extended_grammar": self.GX.extra, "trash_grammar": tg, "tokens": {k: self.names[v] for k, v in self.tokens.items()},
                "refuse": self.refuse, "carry": self.carry_track, "town": self.town.export(), "invitations": self.invites.history, "unlocked": [self.names[k] for k in sorted(self.unlocked)],
                "out_of_place": {self.names[k]: self.town.out_of_place(k) for k in range(len(self.names)) if self.town.out_of_place(k)}, "master_key": {"placed_at": self._master_start, "holder": self.holder()},
                "object_levels": {k: self._levels(k) for k in self.items}, "outcomes": {w.tag: w.outcome for w in self.W},
                "cards": {self.names[k]: v for k, v in self.card_of.items()}, "newcomer_lot": (self.names[self.newcomer.lot] if self.newcomer else None), "newcomer_lot_index": (self.newcomer.lot if self.newcomer else None),
                "newcomer_name": (self.newcomer.name if self.newcomer else None), "start_art_at": self._start_art, "trash_arrangement_over_time": self.trash_snap, "art_track": self.art_track, "place_names": self.names,
                "art_readings": {k: [list(x) for x in v] for k, v in self.readings.items()},
                "art_machines": [sorted(v) for v in getattr(self, "art_members", {}).values() if len(v) > 1]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--town", required=True); ap.add_argument("--main-street", required=True); ap.add_argument("--story", required=True); ap.add_argument("--grammar", required=True)
    ap.add_argument("--art", nargs=3, required=True); ap.add_argument("--structures", nargs="+", required=True)
    ap.add_argument("--seconds", type=float, required=True); ap.add_argument("--seed", type=int, default=88); ap.add_argument("--script", default=None)
    ap.add_argument("--out", required=True); ap.add_argument("--ledger", default=None); ap.add_argument("--participation", default=None, help="folder holding the package's participation/ code")
    ap.add_argument("--newcomer", default=None, help="name of the newcomer who opens locks (project data); omit for none")
    ap.add_argument("--art-detail", type=int, default=560, help="the long side, in pixels, the art is read at; finer keeps thin pen lines (the film reads the same value from the record)")
    a = ap.parse_args(); ledger.load(a.ledger)
    if a.participation:
        os.environ["PAWNE_PARTICIPATION"] = str(Path(a.participation).resolve())
    os.environ["PAWNE_MAIN_STREET"] = str(Path(a.main_street).resolve()); sys.path.insert(0, str(Path(a.town).resolve()))
    import town as T
    from ..characters.extract import read_page
    from ..characters.dynamics import Page
    from ..pipeline.story_film import _structure
    from ..pipeline.math_scene import doodle_graph
    pages, pobjs = [], []
    for k, path in enumerate(a.art):
        art = read_page(path, a.seed, side=a.art_detail, need=5)
        graphs = [doodle_graph(_structure(sp)) for sp in a.structures]       # owner D64: every structure page is interpreted and used on every picture
        pages.append((f"art_{k + 1}", art)); pobjs.append(Page(art, graphs, a.seed, 5))
    W = World(T, Path(a.story).read_text(encoding="utf-8"), a.grammar, pages, pobjs, a.seconds, a.seed, a.script)
    if a.newcomer:
        from .ron import Newcomer
        W.newcomer = Newcomer(W, a.newcomer, a.seconds / 2)
    W.run(); out = W.export(); out["art_detail"] = a.art_detail
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)), encoding="utf-8")
    np.save(a.out + ".pos.npy", W.pos)
    ev = {}
    for e in W.events:
        ev[e["event"]] = ev.get(e["event"], 0) + 1
    print(json.dumps({"events": ev, "final": W.readouts[-1]}, ensure_ascii=False)[:3000])


if __name__ == "__main__":
    main()

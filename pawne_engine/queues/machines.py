# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The three machines on the town the workers walk (owner: D25 to D28, D34 to D36), and the engine they form.

The story (the owner's): three higher-dimensional beings live in Pawn-E, hidden in three jugs labelled water, acid and beer. Whenever
anyone reaches for one, they swap what is inside, so nobody gets what the label says; the town is literal and believes the label. Once the
town tried the acid and the machines chose to give it, every use of the town became a jug: using the path may give the path, the object or
the inside; the same for the object and the inside. Together the object, the path and the inside are this engine, so the engine decides.

  object machine   fires when a worker interacts with an object (a story closure or endpoint, or an art unit). Every object has a place in
                   the town's higher dimensions: its street spot, and one more level for every closure or character it sits inside.
                   The move it makes on the place of the interaction depends on the kind of object (D36 and the owner's approval):
                     ring     a bracket, quote, comment or sentence (a closure), or an art character (it holds parts)
                     isolate  an emoji
                     consume  an endpoint, or an art part
                     turn     a joined unit (word.word, word-word, bit(1), touching emoji)
                   The sixteen combinations of the four moves are the corners of a tesseract; the town walked is the slice at a point in it,
                   and every firing moves that point a third of the way along its move's axis toward the far end (the package's rule).
  path machine     fires when a worker walks a road segment. The first walk of a segment opens a new axis of the town; places get a
                   coordinate on it in the order the route met them. Order is kept.
  inside           fires when a worker opens a door with a key and goes in to place an object: the object goes into that building's
                   inside, one level deeper than the street.
  the engine       decides what a worker actually gets when it reaches for one of the three (C22, story's motive: never let their nature be
                   found out). Every worker keeps a tally per label of what really happened. The engine gives the outcome that leaves that
                   tally least predictable (highest entropy); a tie goes to what was reached for. What the worker believes is always the label."""
import math
from collections import defaultdict
import numpy as np

MACHINES = ("path", "object", "inside")
MOVES = ("isolate", "consume", "ring", "turn")


def move_for(kind):
    if kind in ("sentence", "quote", "comment", "character") or kind.startswith("bracket"):
        return "ring"
    if kind == "emoji":
        return "isolate"
    if kind in ("endpoint", "part"):
        return "consume"
    return "turn"                                                         # joined, dotted


def _entropy(counts):
    n = sum(counts.values())
    return 0.0 if n == 0 else -sum(c / n * math.log(c / n) for c in counts.values() if c)


class Town:
    """the town as an object in growing dimensions"""
    def __init__(self, places):
        self.names = [p["name"] for p in places]; self.base = np.array([[p["x"], p["y"]] for p in places], float) / 1000.0
        self.n = len(places); self.axes = []                               # path axes: road segments, in the order first walked
        self.coord = np.zeros((self.n, 0)); self.point = np.zeros(4)       # slice point in the tesseract of the four moves
        self.ring = np.zeros(self.n, int); self.lift = np.zeros(self.n); self.pull = np.ones(self.n); self.turned = np.zeros(self.n, bool)
        self.spot = list(range(self.n)); self.swaps = np.zeros(self.n, int); self.hooks = {}   # D52: spot[i] = where label i now stands
        self.inside = defaultdict(list); self.objects = {}                 # place -> objects inside; object id -> its position record

    def name(self, i):
        return self.names[i][::-1] if self.turned[i] else self.names[i]   # turn: the place mirrored, its name read backwards

    def apply(self, move, i):
        k = MOVES.index(move); self.point[k] += (1.0 - self.point[k]) / 3.0
        if move == "isolate":
            self.lift[i] += 1.0
        elif move == "consume":                                            # D52, D54, D57: a swap, decided by the world (it knows the live mixtures)
            if "consume" in self.hooks:
                self.hooks["consume"](i)
        elif move == "ring":                                               # D51: protection, a lock even if it was unlocked
            self.ring[i] += 1
            if "ring" in self.hooks:
                self.hooks["ring"](i)
        elif move == "turn":
            self.turned[i] = not self.turned[i]

    def swap(self, i, j):
        """two labels trade spots; each keeps its name"""
        self.spot[i], self.spot[j] = self.spot[j], self.spot[i]; self.swaps[i] += 1; self.swaps[j] += 1

    def out_of_place(self, i):
        return int(self.spot[i] != i) * int(self.swaps[i])

    def open_axis(self, seg, route_places):
        if seg in self.axes:
            return False
        self.axes.append(seg); col = np.zeros((self.n, 1))
        for order, p in enumerate(route_places):
            col[p, 0] = order + 1
        self.coord = np.hstack([self.coord, col]); return True

    def position(self, i):
        """a place's position in all the town's dimensions: street spot (pulled in by consume), lift, ring, then one per path axis"""
        c = self.base.mean(0); xy = c + (self.base[self.spot[i]] - c) * self.pull[i]
        return np.concatenate([xy, [self.lift[i], self.ring[i]], self.coord[i]])

    def dims(self):
        return 4 + len(self.axes)

    def export(self):
        return {"names_now": [self.name(i) for i in range(self.n)], "axes": [list(a) for a in self.axes], "slice_point": self.point.round(4).tolist(),
                "ring": self.ring.tolist(), "lift": self.lift.tolist(), "spot": list(self.spot), "swaps": self.swaps.tolist(), "pull": self.pull.round(4).tolist(), "turned": self.turned.tolist(),
                "inside": {self.names[k]: v for k, v in self.inside.items()}, "positions": {self.names[i]: self.position(i).round(4).tolist() for i in range(self.n)},
                "dimensions": self.dims()}


class Engine:
    """the three machines together, deciding"""
    def __init__(self, town, log):
        self.town = town; self.log = log; self.tally = defaultdict(lambda: defaultdict(lambda: defaultdict(int))); self.uses = defaultdict(lambda: [0, 0])
        self.last = defaultdict(dict); self.cond = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(int))))

    def decide(self, worker, reached):
        """C22, D59: the outcome that leaves this worker least able to predict, both from its totals for the label and from what came last
        after the same label (so a rotation cannot be learned either); a tie goes to what was reached for"""
        t = self.tally[worker][reached]; prev = self.last[worker].get(reached); c = self.cond[worker][reached][prev]; best, top = reached, None
        for m in (reached,) + tuple(x for x in MACHINES if x != reached):
            trial = dict(t); trial[m] = trial.get(m, 0) + 1; tc = dict(c); tc[m] = tc.get(m, 0) + 1
            h = _entropy(trial) + _entropy(tc)
            if top is None or h > top + 1e-12:
                best, top = m, h
        t[best] += 1; c[best] += 1; self.last[worker][reached] = best; u = self.uses[worker]; u[0] += 1; u[1] += int(best != reached)
        return best

    def gap(self):
        return {w: round(u[1] / u[0], 4) if u[0] else 0.0 for w, u in self.uses.items()}

    def use(self, worker, reached, ctx):
        """a worker reaches for one machine. ctx: place index, object (id, kind), road segment, route places. Returns what really happened."""
        actual = self.decide(worker, reached); done = self._run(actual, ctx)
        self.log("machine", worker=worker, believed=reached, actual=actual, swapped=actual != reached, **done)
        return actual, done

    def _run(self, m, ctx):
        T = self.town; i = ctx.get("place")
        if m == "object":
            if ctx.get("object") is None:                                 # C25: nothing carried and nothing lying here: the object machine has nothing to act on
                return {"machine_did": "nothing to act on", "place": T.names[i] if i is not None else None, "object": None}
            kind = ctx.get("kind") or "endpoint"; mv = move_for(kind)
            if i is not None:
                T.apply(mv, i)
            return {"machine_did": mv, "place": T.names[i] if i is not None else None, "object": ctx.get("object")}
        if m == "path":
            seg = ctx.get("segment")
            if seg is None and i is not None:
                seg = (i, i)
            opened = T.open_axis(tuple(seg), ctx.get("route", [i] if i is not None else [])) if seg is not None else False
            return {"machine_did": "new axis" if opened else "path already an axis", "segment": list(seg) if seg is not None else None, "dimensions": T.dims(),
                    "route": [int(x) for x in ctx.get("route", []) if x is not None], "place": T.names[i] if i is not None else None}
        if ctx.get("path_object"):                                         # inside handed a walk: the worker is taken inside the place it walks to; nothing is placed
            return {"machine_did": "taken inside", "place": T.names[i] if i is not None else None, "object": None}
        if i is not None and ctx.get("object") is not None:                # inside: the object goes into the building's inside
            T.inside[i].append(ctx["object"])
        return {"machine_did": "inside", "place": T.names[i] if i is not None else None, "object": ctx.get("object")}


def object_levels(obj_id, items, parent_of):
    """how many closures (or the character, for an art part) an object sits inside: its height over the street (D26, D36)"""
    d, cur = 0, parent_of.get(obj_id)
    while cur is not None and d < 64:
        d += 1; cur = parent_of.get(cur)
    return d

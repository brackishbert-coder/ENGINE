# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Walkers in a town. Each picks a place, follows the roads, and stops to talk when it meets another.

Everything is decided by the seed, so the same town, walkers, seed and settings always give the same run.
Recorded per frame: where each walker is, which way it faces, whether it idles, walks or talks, what it carries.
A camera plan follows the next meeting's walker through the gaps and the pair during a talk.
"""
from dataclasses import dataclass, field
import hashlib
import json
import math
import random

import numpy as np

from .dialogue import converse as default_dialogue, ITEMS
from ..speech import Voice, say, SAMPLE_RATE

STATE = {"idle": 0, "walk": 1, "talk": 2}


@dataclass(frozen=True)
class AgentSpec:
    name: str
    speed: float = 100.0                  # map pixels per second
    voice: Voice = Voice()
    colour: tuple = (57, 255, 20)


DEFAULT_AGENTS = (
    AgentSpec("Ash", 105, Voice(f0=105, rate=1.0, tract=1.0, seed=1), (57, 255, 20)),
    AgentSpec("Birch", 100, Voice(f0=150, rate=1.0, tract=0.9, seed=2), (255, 140, 30)),
    AgentSpec("Cedar", 135, Voice(f0=85, rate=0.9, tract=1.15, seed=3), (120, 190, 255)),
    AgentSpec("Dune", 95, Voice(f0=190, rate=1.05, tract=0.8, seed=4), (230, 210, 60)),
    AgentSpec("Elm", 80, Voice(f0=120, rate=0.95, tract=1.05, seed=5), (200, 120, 255)),
)


@dataclass
class Simulation:
    town_name: str
    seed: int
    fps: int
    seconds: float
    agents: list
    pos: np.ndarray                       # (agents, frames, 2)
    face: np.ndarray
    state: np.ndarray
    carry: np.ndarray                     # item index, or -1
    placed: np.ndarray                    # (places, frames), item index at a building, or -1
    cam: np.ndarray
    cam_focus: np.ndarray
    conversations: list = field(default_factory=list)
    items: list = field(default_factory=list)
    colours: list = field(default_factory=list)
    item_events: list = field(default_factory=list)

    def fingerprint(self):
        h = hashlib.sha256()
        for a in (self.pos, self.face, self.state, self.carry, self.placed, self.cam): h.update(np.ascontiguousarray(a).tobytes())
        for c in self.conversations: h.update(json.dumps([c["start"], c["end"], c["place"], [(l["spk"], l["text"]) for l in c["lines"]]]).encode())
        return h.hexdigest()

    def events(self):
        """The conversations as plain data (no audio), for saving as JSON."""
        return [{"start": round(c["start"], 3), "end": round(c["end"], 3), "place": c["place"], "pair": list(c["pair"]),
                 "transfer": list(c["transfer"]) if c["transfer"] else None,
                 "lines": [{"t": round(l["t"], 3), "dur": round(l["dur"], 3), "speaker": self.agents[l["spk"]], "text": l["text"], "op": l["op"]} for l in c["lines"]]}
                for c in self.conversations]


class _Walker:
    def __init__(self, i, spec, town, rng, real):
        self.i = i; self.speed = spec.speed; self.item = None
        p = town.places[rng.choice(real)]
        self.x, self.y = p["dx"], p["dy"]; self.node = p["door"]; self.state = "idle"
        self.until = rng.uniform(.5, 3); self.route = []; self.goal = None; self.face = 1

    def go(self, town, pi):
        P = town.places[pi]
        self.route = [(P["dx"], P["dy"])] if self.node == P["door"] else town.path(self.node, P["door"])
        self.goal = pi; self.state = "walk"

    def step(self, town, dt, t, rng):
        if self.state != "walk": return False
        d = self.speed * dt
        while d > 0 and self.route:
            tx, ty = self.route[0]; L = math.hypot(tx - self.x, ty - self.y)
            if L <= d: self.x, self.y = tx, ty; d -= L; self.route.pop(0)
            else:
                self.face = 1 if tx > self.x else -1 if tx < self.x else self.face
                self.x += (tx - self.x) / L * d; self.y += (ty - self.y) / L * d; d = 0
        if not self.route:
            P = town.places[self.goal]
            self.state = "idle"; self.until = t + rng.uniform(1, 3); self.node = P["door"]; self.x, self.y = P["dx"], P["dy"]
            return True
        return False


def simulate(town, agents=DEFAULT_AGENTS, seed=1, seconds=120.0, fps=12, seek=0.15, rendezvous=22.0,
             speak=True, dialogue=default_dialogue, meet_distance=75.0, log=None):
    """Run the town. Returns a Simulation.

    seek: chance a walker heads for where another walker is going.
    rendezvous: seconds without a meeting before two walkers set out to meet.
    speak: render each line to audio (kept in the conversation lines under "audio").
    """
    rng = random.Random(seed)
    nf = int(seconds * fps); na = len(agents)
    if na < 2: raise ValueError("at least two walkers are needed")
    real = [i for i, p in enumerate(town.places) if p["kind"] != "empty"]
    if not real: raise ValueError("the town has no places to visit")
    walkers = [_Walker(i, a, town, rng, real) for i, a in enumerate(agents)]
    place_item = {p["name"]: rng.choice(ITEMS) for p in town.places if p["kind"] != "empty"}
    items = sorted(set(place_item.values()))
    at_place = {i: place_item[p["name"]] for i, p in enumerate(town.places) if p["kind"] != "empty"}

    pos = np.zeros((na, nf, 2), np.float32); face = np.zeros((na, nf), np.int8)
    st = np.zeros((na, nf), np.int8); carry = -np.ones((na, nf), np.int8)
    placed = -np.ones((len(town.places), nf), np.int16); item_events = []

    def pick_goal(w):
        if rng.random() < seek:
            o = rng.choice([a for a in walkers if a is not w])
            g = o.goal if (o.state == "walk" and o.goal is not None) else town.nearest_place(o.x, o.y)
            if town.places[g]["kind"] != "empty": return g
        for _ in range(9):
            g = rng.choice(real if rng.random() > .06 else range(len(town.places)))
            if town.places[g]["door"] != w.node: return g
        return rng.choice(real)

    convos = []; lock = None; cool = {}; last_end = 0.0
    for w in walkers: w.go(town, pick_goal(w))
    for f in range(nf):
        t = f / fps
        if log and f % (fps * 120) == 0: log(f"simulated {t:.0f} s, {len(convos)} conversations")
        if lock and t >= lock["end"]:
            i, j = lock["pair"]
            if lock["transfer"]:
                g, k = lock["transfer"]; walkers[k].item, walkers[g].item = walkers[g].item, None
            cool[(i, j)] = t + 50
            for q in (i, j):
                w = walkers[q]; w.state = "idle"; w.until = 0; w.node = town.nearest_node(w.x, w.y); w.go(town, pick_goal(w))
            lock = None; last_end = t
        changed_places = set()
        for w in walkers:
            if w.state == "talk": continue
            if w.state == "idle" and t >= w.until: w.go(town, pick_goal(w))
            arrived = w.step(town, 1 / fps, t, rng)
            if arrived and w.goal not in changed_places:
                pi = w.goal; item = at_place.get(pi)
                if w.item is not None and item is None:
                    at_place[pi] = w.item; ii = items.index(w.item)
                    item_events.append({"event": "item dropped", "time": t, "frame": f, "place": pi,
                                        "item": ii, "item_name": w.item, "worker": w.i})
                    w.item = None; changed_places.add(pi)
                elif w.item is None and item is not None:
                    w.item = item; del at_place[pi]; ii = items.index(item)
                    item_events.append({"event": "item picked up", "time": t, "frame": f, "place": pi,
                                        "item": ii, "item_name": item, "worker": w.i})
                    changed_places.add(pi)
        if lock is None:
            pairs = sorted((math.hypot(walkers[i].x - walkers[j].x, walkers[i].y - walkers[j].y), i, j) for i in range(na) for j in range(i + 1, na))
            for d, i, j in pairs:
                if d < meet_distance and cool.get((i, j), 0) <= t and t > 4:
                    mx, my = (walkers[i].x + walkers[j].x) / 2, (walkers[i].y + walkers[j].y) / 2
                    P = town.places[town.nearest_place(mx, my)]
                    transfer = None
                    if walkers[i].item and not walkers[j].item and rng.random() < .6: transfer = (i, j)
                    elif walkers[j].item and not walkers[i].item and rng.random() < .6: transfer = (j, i)
                    order = list(transfer) if transfer else [i, j]
                    rr = random.Random(rng.random())
                    lines = dialogue(rr, P, [agents[order[0]].name, agents[order[1]].name], walkers[transfer[0]].item if transfer else None, bool(transfer))
                    tl = []; tt = 0.5
                    for s, txt, op in lines:
                        who = order[s]
                        if speak: x, sr = say(txt, agents[who].voice); dur = len(x) / sr
                        else: x = None; dur = 0.075 * len(txt) + 0.4
                        tl.append({"t": t + tt, "dur": dur, "spk": who, "text": txt, "op": op, "audio": x})
                        tt += dur + rr.choice([.3, .45, .6, .8, 1.0])
                    lock = {"pair": (i, j), "start": t, "end": t + tt, "place": P["name"], "transfer": transfer, "lines": tl, "mid": (mx, my)}
                    convos.append(lock)
                    lo, hi = (i, j) if walkers[i].x <= walkers[j].x else (j, i)
                    walkers[lo].x, walkers[lo].y, walkers[hi].x, walkers[hi].y = mx - 62, my, mx + 62, my
                    for q, o in ((i, j), (j, i)):
                        walkers[q].state = "talk"; walkers[q].face = 1 if walkers[o].x >= walkers[q].x else -1
                    break
            else:
                if t - last_end > rendezvous and t > 8:
                    ok = [(d, i, j) for d, i, j in pairs if cool.get((i, j), 0) <= t]
                    if ok:
                        d, i, j = ok[0]
                        g = town.nearest_place((walkers[i].x + walkers[j].x) / 2, (walkers[i].y + walkers[j].y) / 2)
                        if town.places[g]["kind"] == "empty": g = rng.choice(real)
                        for q in (i, j):
                            if not (walkers[q].goal == g and walkers[q].state == "walk"): walkers[q].go(town, g)
                        last_end = t - 4
        for k, w in enumerate(walkers):
            pos[k, f] = (w.x, w.y); face[k, f] = w.face; st[k, f] = STATE[w.state]
            carry[k, f] = items.index(w.item) if w.item in items else -1
        for pi, item in at_place.items():
            placed[pi, f] = items.index(item)

    cam, focus = _camera(town, pos, st, convos, fps, nf)
    return Simulation(town_name=town.name, seed=seed, fps=fps, seconds=seconds,
                      agents=[a.name for a in agents], pos=pos, face=face, state=st,
                      carry=carry, placed=placed, cam=cam, cam_focus=focus,
                      conversations=convos, items=items, colours=[tuple(a.colour) for a in agents],
                      item_events=item_events)


def _camera(town, pos, st, convos, fps, nf):
    cam = np.zeros((nf, 2), np.float32); focus = -np.ones(nf, np.int16)
    ev = [(int(c["start"] * fps), int(c["end"] * fps), c) for c in convos]
    cur = np.array(pos[0, 0], float)
    for f in range(nf):
        tg, q = None, -1
        for a, b, c in ev:
            if a <= f < b:
                i, j = c["pair"]; tg = (pos[i, f] + pos[j, f]) / 2; break
        if tg is None:
            nxt = next((e for e in ev if e[0] > f), None)
            if nxt is None: tg = pos[0, f]
            else:
                c = nxt[2]; i, j = c["pair"]
                prev = [e for e in ev if e[1] <= f]
                prevpair = set(prev[-1][2]["pair"]) if prev else set()
                cands = [q_ for q_ in (i, j) if q_ in prevpair] or [i, j]
                q = max(cands, key=lambda q_: math.dist(pos[q_, f], c["mid"])); tg = pos[q, f]
        tg = np.array(tg, float)
        cur = tg.copy() if math.dist(cur, tg) > 1200 else cur + (tg - cur) * .14
        cam[f] = cur; focus[f] = q
    return cam, focus


def mix_audio(sim, sr=SAMPLE_RATE, tail=0.5, offset=0.0):
    """Place every spoken line at its time, plus offset seconds. Returns a mono float32 array.
    Needs simulate(..., speak=True)."""
    n = int((offset + sim.seconds + tail) * sr)
    mix = np.zeros(n, np.float32)
    for c in sim.conversations:
        for l in c["lines"]:
            if l["audio"] is None: raise ValueError("this run was made with speak=False, so it has no audio")
            a = int((offset + l["t"]) * sr); x = l["audio"][: max(0, n - a)]
            mix[a:a + len(x)] += x
    peak = float(np.abs(mix).max())
    if peak > 0.95: mix *= 0.95 / peak
    return mix

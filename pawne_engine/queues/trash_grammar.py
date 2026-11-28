# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The trash grammar (R32, D1). #TRASH organizes what is in its own queues (for now; the owner may later have it organize the whole art space)
by rearranging and changing it in the higher-dimensional art space; the trash grammar is read off the arrangement.
CHOICE C18 (the plainest mechanism I could find): every item in #TRASH's queues sits at its paired art unit's place in the art space (all axes
the art space has). Each step, two items are pulled together when they are related: a relationship line joins their art units, or their texts
share a closure; every other pair is pushed apart a little. The grammar is read off what has come together: items closer than a fixed fraction
of their spread form a group, and each group is one rule: <trash-k> ::= "text" | "text" | ...  (a choice between its members: a new kind of
rule; grammar_001 has none). Groups are listed with the relations that held them."""
import numpy as np
from .closures import extract


class TrashSpace:
    def __init__(self, art_pos, rel_pairs):
        self.art_pos = art_pos; self.rel = rel_pairs; self.pos = {}; self.D = max((len(v) for v in art_pos.values()), default=5)

    def _at(self, art):
        v = np.zeros(self.D); p = self.art_pos.get(art)
        if p is not None:
            v[:len(p)] = p
        return v

    def step(self, items, n=1, rate=0.05):
        ids = [i["id"] for i in items]
        for i in items:
            if i["id"] not in self.pos:
                self.pos[i["id"]] = self._at(i["art"])
        for gone in [k for k in self.pos if k not in set(ids)]:
            del self.pos[gone]
        if len(ids) < 2:
            return
        subs = {i["id"]: {o["text"] for o in extract(i["text"])["objects"]} | {i["text"]} for i in items}
        art = {i["id"]: i["art"] for i in items}
        for _ in range(n):
            P = np.array([self.pos[k] for k in ids]); F = np.zeros_like(P)
            for a in range(len(ids)):
                for b in range(a + 1, len(ids)):
                    d = P[b] - P[a]; L = np.linalg.norm(d) + 1e-9
                    related = (art[ids[a]], art[ids[b]]) in self.rel or (art[ids[b]], art[ids[a]]) in self.rel or bool(subs[ids[a]] & subs[ids[b]])
                    f = (d * 0.5) if related else (-0.02 * d / L / (L + 0.2))
                    F[a] += f; F[b] -= f
            P = P + rate * F
            for k, v in zip(ids, P):
                self.pos[k] = v

    def read(self, items, frac=0.15):
        ids = [i["id"] for i in items if i["id"] in self.pos]
        if not ids:
            return []
        P = np.array([self.pos[k] for k in ids]); spread = float(np.linalg.norm(P - P.mean(0), axis=1).mean()) + 1e-9
        parent = list(range(len(ids)))
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]; x = parent[x]
            return x
        for a in range(len(ids)):
            for b in range(a + 1, len(ids)):
                if np.linalg.norm(P[a] - P[b]) < frac * spread:
                    parent[find(a)] = find(b)
        groups = {}
        for k in range(len(ids)):
            groups.setdefault(find(k), []).append(ids[k])
        return sorted(groups.values(), key=lambda g: -len(g))


def trash_grammar(world):
    w = world.W[4]; items = [world.items[i] for b in w.bodies for i in b.queue]
    sp = world.trash_space; sp.step(items, 0)
    groups = sp.read(items); rules = []
    for k, g in enumerate(groups):
        texts = sorted({world.items[i]["text"] for i in g})
        rules.append({"id": f"trash-{k}", "kind": "choice", "members": g, "produces": texts, "art": sorted({world.items[i]["art"] for i in g}),
                      "bnf": f'<trash-{k}> ::= ' + " | ".join('"' + t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"' for t in texts)})
    return {"items": len(items), "dimensions": sp.D, "rules": rules, "arrangement": {k: [round(float(x), 4) for x in v] for k, v in sp.pos.items()}}

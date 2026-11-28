# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Find the story in structures. Each structure is {nodes:[{id,...}], edges:[{from,to}]} (what the doodle interpreter writes,
or a hand reading). A page's motif is its most telling shape, by this order of rules (only links that were drawn count; the interpreter's "close by" guesses do not):
  tangle   three or more independent loops          hub      a place joined to four or more
  cycle    a loop                                   branch   a place joined to exactly three
  chain    links but no loop or branch              scatter  almost no links at all
A story is present when at least two pages have a motif other than scatter."""
from __future__ import annotations
from collections import Counter, defaultdict

MOTIFS = ("scatter", "chain", "branch", "hub", "cycle", "tangle")


def _graph(structure):
    ids = [n["id"] for n in structure.get("nodes", [])]
    adj = defaultdict(set)
    for e in structure.get("edges", []):
        if e.get("why") == "close by":                       # a guess from nearness, not something drawn: it does not make a story shape
            continue
        a, b = e.get("from"), e.get("to")
        if a in ids and b in ids and a != b:
            adj[a].add(b); adj[b].add(a)
    return ids, adj


def _components(ids, adj):
    seen, count = set(), 0
    for i in ids:
        if i in seen:
            continue
        count += 1; stack = [i]
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x); stack.extend(adj[x] - seen)
    return count


def page_motif(structure) -> dict:
    ids, adj = _graph(structure)
    edges = sum(len(v) for v in adj.values()) // 2
    comps = _components(ids, adj) if ids else 0
    loops = edges - len(ids) + comps if ids else 0
    deg = max((len(v) for v in adj.values()), default=0)
    if not ids or edges == 0 or (comps >= 3 and edges < len(ids) / 3):
        motif = "scatter"
    elif loops >= 3: motif = "tangle"
    elif deg >= 4: motif = "hub"
    elif loops >= 1: motif = "cycle"
    elif deg == 3: motif = "branch"
    else: motif = "chain"
    return {"motif": motif, "nodes": len(ids), "edges": edges, "loops": max(0, loops), "widest": deg, "pieces": comps,
            "weight": round(0.5 + len(ids) * 0.05 + max(0, loops) * 0.5 + deg * 0.2, 2),
            "title": structure.get("title", "")}


def read_story(structures: list) -> dict:
    """structures: a list of structure dicts, one per page, in page order. Returns the pages' motifs and the verdict."""
    pages = [page_motif(s) for s in structures]
    told = [p["motif"] for p in pages if p["motif"] != "scatter"]
    found = len(told) >= 2
    dominant = Counter(told).most_common(1)[0][0] if told else None
    problem = max(range(len(pages)), key=lambda i: pages[i]["weight"]) if pages else None
    return {"found": found, "dominant": dominant, "pages": pages, "problem": problem,
            "readouts": {"pages": len(pages), "pages_with_a_motif": len(told),
                         "loops_total": sum(p["loops"] for p in pages), "motif_counts": dict(Counter(p["motif"] for p in pages))}}

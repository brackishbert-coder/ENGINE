# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The computation is the picture, and the art is what it is drawn on.

What runs, exactly: Life carried up to N dimensions by the exact lift (pawne_engine.dimensions), run for real on a ring.
Two copies of the world run together from the same start, the clean one and the touched one. The touches are made by the cast
walking the doodle page's graph: a character stands on a node, the node's place on the page is a cell, and the character's job
does one exact thing to that cell (draw: make it alive; consume: make it dead; carry: move a live cell from the last node to this
one; inspect, observe, follow, listen, wait: read it and change nothing). Every touch is written to a ledger. With more than one
layer, the extra axes carry a touch from the layer it was made in to the others, and the difference between the two worlds is
the visible consequence of the extra dimension.

What is drawn: the art's own traced strokes. Each stroke stands for the cells nearest to it (analogy, labelled on screen); the
fraction of its cells that are alive is how much of the stroke is inked. Cells that differ between the clean world and the touched
one turn their strokes hot. N = 2 is one page; 3 is three copies of the page side by side; 4 is nine, three by three.
Every number on the screen is read from the run. One generation is one beat of the scene's clock (labelled).
"""
from __future__ import annotations
import math, random
import numpy as np

from ..dimensions import run as life_run, step as life_step, rule_at
from .world_scene import make_world, layers_of, SIZE
from ..ingest.film import CANVAS, _glow

DISPLAY_STROKES = {2: 120, 3: 44, 4: 26}


def doodle_graph(structure):
    """Nodes with their place on the page (0..1) and the edges that were drawn (never the guesses from nearness)."""
    nodes = structure.get("nodes", [])
    boxes = [n.get("box", [0, 0, 1, 1]) for n in nodes]
    W = max([b[2] for b in boxes] + [1]); H = max([b[3] for b in boxes] + [1])
    xy = {n["id"]: (((b[0] + b[2]) / 2) / W, ((b[1] + b[3]) / 2) / H) for n, b in zip(nodes, boxes)}
    adj = {i: [] for i in xy}
    for e in structure.get("edges", []):
        if e.get("why") == "close by":
            continue
        a, b = e.get("from"), e.get("to")
        if a in adj and b in adj and a != b:
            adj[a].append(b)
            if not (e.get("directed") or e.get("why") in ("arrow", "directed", "points to")):
                adj[b].append(a)
    return xy, adj


def run_touched(N, structure, who, jobs_of, scene, generations, seed):
    """Run the world clean and touched. Returns {"clean","touched" boards, "ledger", "rule", "agrees_at_start"}."""
    w = make_world(N, seed=seed, generations=generations)
    born, stays = w["rule"]["born"], w["rule"]["stays"]
    start = w["boards"][0]
    xy, adj = doodle_graph(structure)
    rng = random.Random(seed * 7919 + N)
    nodes = sorted(xy, key=str) or []
    pos = {n: (rng.choice([i for i in nodes if adj[i]] or nodes) if nodes else None) for n in who}
    last = {n: None for n in who}
    A = start.copy(); T = start.copy(); clean = [start]; touched = [start]; ledger = []
    L = layers_of(T).shape[0]
    for g in range(1, generations + 1):
        A = life_step(A, born, stays); T = life_step(T, born, stays)
        for k, name in enumerate(who):
            node = pos[name]
            if node is None:
                continue
            job = jobs_of(name, scene)
            layer = k % L; r = min(SIZE - 1, int(xy[node][1] * SIZE)); c = min(SIZE - 1, int(xy[node][0] * SIZE))
            flat = T.reshape((-1, SIZE, SIZE)); before = int(flat[layer, r, c]); did = "read"
            if job == "draw":                                                  # a mark: the cell and its four neighbours become alive
                for dr, dc in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                    flat[layer, (r + dr) % SIZE, (c + dc) % SIZE] = 1
                did = "made alive (a mark of five cells)"
            elif job == "consume":                                             # a bite: the three-by-three around the cell become dead
                flat[layer, max(0, r - 1):r + 2, max(0, c - 1):c + 2] = 0; did = "made dead (a bite of nine cells)"
            elif job == "carry" and last[name] is not None:
                r0, c0 = last[name]
                if flat[layer, r0, c0] and not flat[layer, r, c]:
                    flat[layer, r0, c0] = 0; flat[layer, r, c] = 1; did = "moved a live cell here"
            last[name] = (r, c)
            ledger.append({"generation": g, "who": name, "job": job, "node": node, "layer": layer, "cell": [r, c], "did": did,
                           "before": before, "after": int(flat[layer, r, c])})
            nxt = adj.get(node) or []
            if nxt:
                pos[name] = rng.choice(nxt)                                  # walk one drawn edge
        clean.append(A); touched.append(T)
    differ = [int((layers_of(a) != layers_of(b)).sum()) for a, b in zip(clean, touched)]
    return {"N": N, "rule": w["rule"], "clean": clean, "touched": touched, "ledger": ledger, "differ": differ,
            "layers": L, "agrees": w["agrees"], "pops": [int(t.sum()) for t in touched], "seed_used": w["seed_used"]}


def _prepare_art(art, n_strokes):
    """Which strokes stand for which cells; a spread-out sample of the strokes; the page box."""
    st = art["strokes"]; w, h = art["size"]
    cen = np.array([[sum(p[0] for p in s["points"]) / len(s["points"]), sum(p[1] for p in s["points"]) / len(s["points"])] for s in st])
    idx = np.linspace(0, len(st) - 1, min(n_strokes, len(st))).astype(int)
    keep = sorted(set(idx.tolist()))
    gx = (np.arange(SIZE) + 0.5) / SIZE * w; gy = (np.arange(SIZE) + 0.5) / SIZE * h
    cells = np.array([[x, y] for y in gy for x in gx])
    d = ((cells[:, None, :] - cen[None, keep, :]) ** 2).sum(2)
    owner = d.argmin(1)                                                          # each cell belongs to its nearest kept stroke
    share = np.bincount(owner, minlength=len(keep)).astype(float)
    return keep, owner, np.maximum(share, 1.0)


def _layout(L, box):
    x0, y0, x1, y1 = box
    n = 1 if L == 1 else 3 if L == 3 else 3
    rows = 1 if L <= 3 else 3
    cols = L if L <= 3 else 3
    cw = (x1 - x0) / cols; ch = (y1 - y0) / rows
    out = []
    for i in range(L):
        r, c = divmod(i, cols) if L > 3 else (0, i)
        out.append((x0 + c * cw, y0 + r * ch, cw, ch))
    return out


def math_scene(tk, scene, art, structure, jobs_of, order, look, fps, seed, N, show_story=False):
    """One scene. Returns (director, run, ledger_lines). The run holds the real boards, so the sound can be made from them."""
    ms = int(round((scene["end"] - scene["start"]) * 1000 / 10.0)) * 10
    step = max(10, int(round(1000.0 / fps / 10.0)) * 10); frames = max(1, ms // step)
    seconds = ms / 1000.0
    G = int(max(6, min(60, round(seconds / 0.5))))                                # one generation per half second of the scene (the film's clock)
    who = [n for n in scene["who"] if n in order] or list(order[:2])
    runr = run_touched(N, structure, who, jobs_of, scene, G, seed)
    keep, owner, share = _prepare_art(art, DISPLAY_STROKES.get(N, 26))
    rule = runr["rule"]
    b0 = f"{rule['born'][0]}" + (f" to {rule['born'][1]}" if rule['born'][1] != rule['born'][0] else "")
    exact = f"exact: {N} dimensions, born {b0}, stays {rule['stays'][0]} to {rule['stays'][1]}"
    d = tk.Director(exact, subtitle="analogy: strokes stand for cells; ink is the share alive; red differs from the clean world", seed=seed)
    w, h = art["size"]; box = (50, 60, CANVAS[0] - 50, CANVAS[1] - 70)
    slots = _layout(runr["layers"], box)
    base = []
    for si in keep:
        s = art["strokes"][si]; base.append((s["points"], tuple(s["colour"]), s["kind"]))
    for f in range(frames):
        u = f / max(1, frames - 1); g = min(G, int(u * G))
        Cl = layers_of(runr["clean"][g]); To = layers_of(runr["touched"][g])
        items = []
        for li, (sx, sy, cw, ch) in enumerate(slots):
            sc = min(cw / w, ch / h) * 0.92
            offx = sx + (cw - w * sc) / 2; offy = sy + (ch - h * sc) / 2
            alive = To[li].astype(bool).ravel(); diff = (Cl[li] != To[li]).ravel()
            act = np.bincount(owner[alive], minlength=len(keep)) / share
            hot = np.bincount(owner[diff], minlength=len(keep)) / share
            if N <= 3:                                                            # the art itself, faint, so the page can be read under the computation
                for j, (pts, col, kind) in enumerate(base):
                    g_ = _glow(col); items.append(tk.Stroke(f"g{li}_{j}", [(offx + x * sc, offy + y * sc) for x, y in pts], tuple(int(v * 0.16) for v in g_), 2.4, seed + j))
            for j, (pts, col, kind) in enumerate(base):
                a = float(act[j]); hh = float(hot[j])
                if a <= 0.02 and hh <= 0.02:
                    continue
                n = max(2, int(math.ceil(len(pts) * min(1.0, max(a, hh)))))
                colour = _glow(col)
                if hh > 0.02:                                                     # a cell where the touched world differs from the clean one
                    mix = min(1.0, 0.35 + hh)
                    colour = (int(colour[0] * (1 - mix) + 255 * mix), int(colour[1] * (1 - mix) + 70 * mix), int(colour[2] * (1 - mix) + 40 * mix))
                items.append(tk.Stroke(f"m{li}_{j}", [(offx + x * sc, offy + y * sc) for x, y in pts[:n]], colour, 3.6 if sc > 0.6 else 2.8, seed + j))
        name = f"f{f}"
        d.group(name, items, layer="ink")
        d.state["reveal"][name] = d.total(name)
        d.caption(f"generation {g}  alive {runr['pops'][g]}  layers {runr['layers']}  differ from clean {runr['differ'][g]}  touches {sum(1 for x in runr['ledger'] if x['generation'] <= g)}")
        d.push(step)
        d.state["reveal"][name] = 0
    return d, runr

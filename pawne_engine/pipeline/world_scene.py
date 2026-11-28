# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The deeper room: one scene where a Life world in N dimensions actually runs, and the film shows it.
The rule is Conway's Life carried up from two dimensions by the exact fraction lift (pawne_engine.dimensions), the world is run for real, and
the picture is every layer of the world side by side.
Each layer has its own colour from the theme. The births, axis by axis, become quiet notes (dimensions.sound). The scene is drawn
by the doodle director, like every other scene."""
from __future__ import annotations
import math
import numpy as np
from ..dimensions import seed as world_seed, run, rule_at, lifted, score_from_run

SIZE = 20


def make_world(N, seed=0, generations=14, tries=60):
    """Returns {"N","rule","boards","pops","seed_used","agrees"}. A living two-dimensional world is found first (a seed still alive and moving at the end).
    It is lifted to N dimensions by stacking three copies, one axis at a time, and then the N-dimensional world is RUN under the exact lifted rule;
    `agrees` is True when every generation of that run, flattened back, is the two-dimensional world three-to-the-(N-2) times over."""
    from ..dimensions import CONWAY, stack_copies
    if not 2 <= N <= 5:
        raise ValueError("dimensions must be 2, 3, 4 or 5 here")
    best = None
    for k in range(tries):
        A = world_seed(2, SIZE, np.random.default_rng(seed + 1000 * k), density=0.35)
        boards2, pops2 = run(A, (3, 3), (2, 3), generations)
        if best is None or min(pops2) > min(best[1]):
            best = (boards2, pops2, seed + 1000 * k, A)
        if min(pops2) >= 8 and len({tuple(map(int, np.argwhere(b).ravel()[:8])) for b in boards2[-6:]}) > 1:
            best = (boards2, pops2, seed + 1000 * k, A); break
    boards2, pops2, used, A = best
    born, stays = rule_at(N)
    rule = ((int(born[0]), int(born[1])), (int(stays[0]), int(stays[1])))
    W = A
    for _ in range(N - 2):
        W = stack_copies(W, axis=0, copies=3)
    boards, pops = run(W, rule[0], rule[1], generations)
    reps = 3 ** (N - 2)
    agrees = all(int(b.sum()) == int(b2.sum()) * reps and np.array_equal(shadow(b) // reps, b2) for b, b2 in zip(boards, boards2))
    return {"N": N, "rule": {"born": rule[0], "stays": rule[1]}, "boards": boards, "pops": pops, "seed_used": used, "agrees": bool(agrees)}


def shadow(board):
    """The world's shadow on a page: counts of live cells behind each (row, column), shape (size, size)."""
    b = np.asarray(board).astype(int)
    while b.ndim > 2:
        b = b.sum(axis=0)                                              # the page's two axes are the last two; the lifted axes are in front
    return b


def world_caption(w):
    r = w["rule"]
    born = f"{r['born'][0]}" + (f" to {r['born'][1]}" if r["born"][1] != r["born"][0] else "")
    return f"{w['N']} dimensions: born {born}, stays {r['stays'][0]} to {r['stays'][1]}"


def world_audio(w, seconds, sr=48000, tempo=120.0):
    """The births as notes, stretched over the scene (loops if the world is shorter than the scene)."""
    from ..music import render
    step_beats = max(0.25, (seconds * tempo / 60.0) / max(1, len(w["boards"]) - 1))
    sc = score_from_run(w["boards"], tempo=tempo, step_beats=step_beats)
    a = render(sc)
    n = int(seconds * sr)
    return np.pad(a, ((0, 0), (0, max(0, n - a.shape[1]))))[:, :n]


def layers_of(board):
    """The world as its stacked layers: shape (layers, rows, columns). A 2D world is one layer; each added dimension multiplies by three."""
    b = np.asarray(board)
    return b.reshape((-1,) + b.shape[-2:])


def world_scene(tk, scene, look, fps, w, circle, clock_cls, grade):
    """A director for the scene. Every layer of the world is drawn as its own small panel, side by side, so the copies are all visible moving
    together. Each generation is drawn once, off the page, then brought on one at a time."""
    import random
    ms = int(round((scene["end"] - scene["start"]) * 1000 / 10.0)) * 10
    d = tk.Director(scene["place"], seed=7); clk = Clock_(clock_cls, d, fps)
    d.caption(scene["caption"])
    gens = [layers_of(b) for b in w["boards"]]
    reps = gens[0].shape[0]; shown = min(reps, 9)
    cols = int(math.ceil(math.sqrt(shown))); rows = int(math.ceil(shown / cols))
    P = min(440.0 / cols, 350.0 / rows) - 8.0; cell = P / gens[0].shape[1]
    colours = [grade(c, look) for c in look["colours"]] or [tk.CYAN]
    rng = random.Random(3); names = []
    for gi, g in reversed(list(enumerate(gens))):                       # drawn last-to-first so the first generation is already on the page when the scene opens
        items = []
        for li in range(shown):
            px = 360.0 - cols * (P + 8) / 2 + (li % cols) * (P + 8); py = 50.0 + (li // cols) * (P + 8)
            for r, c in zip(*np.nonzero(g[li])):
                items.append(tk.Stroke(f"g{gi}_{li}_{r}_{c}", circle(px + (c + 0.5) * cell, py + (r + 0.5) * cell, max(1.5, cell * 0.36), rng, 6),
                                       colours[li % len(colours)], 2, gi * 977 + li * 131 + r * 31 + c))
        if not items:
            items = [tk.Stroke(f"g{gi}_x", circle(-500, -500, 2, rng, 6), colours[0], 1, gi)]
        name = f"gen{gi}"; names.insert(0, name)
        d.state["offset"][name] = (0.0, 0.0) if gi == 0 else (9999.0, 9999.0)
        d.group(name, items, layer="ink"); d.draw(name, frames=1, ms=10); clk.t += 10
    per = max(clk.step * 2, (ms - clk.t) // len(gens))
    for gi, name in enumerate(names):
        if gi: d.state["offset"][names[gi - 1]] = (9999.0, 9999.0)
        d.state["offset"][name] = (0.0, 0.0)
        end = min(ms, clk.t + per)
        while clk.t + clk.step <= end:
            clk.push()
    clk.until(ms)
    return d


def Clock_(clock_cls, d, fps):
    return clock_cls(d, fps)

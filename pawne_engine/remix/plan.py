# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Rules that turn the analysis into an arrangement. The plan is a plain list of steps, so it can be read, saved and tested.
A step: {"bar": n, "part": [from, to] as fractions of the bar, "reverse": bool, "gain": number}."""
from __future__ import annotations
import numpy as np


def _step(bar, a=0.0, b=1.0, reverse=False, gain=1.0):
    return {"bar": int(bar), "part": [float(a), float(b)], "reverse": bool(reverse), "gain": float(gain)}


def make_plan(analysis, mode="remix", seed=0, intensity=0.5):
    """mode 'whole' plays every bar once in order. mode 'remix' keeps the first and last sections where they are, deals the
    middle sections in a seeded new order (a section may come back once), and decorates: stutters at section ends, a
    reversed bar now and then, and doubled bars. `intensity` (0 to 1) scales how much is decorated."""
    if mode not in ("whole", "remix", "both"):
        raise ValueError("mode must be 'whole', 'remix' or 'both'")
    nbars = len(analysis["bars"])
    if nbars == 0:
        raise ValueError("No bars were found; the recording is too short or has no steady beat.")
    if mode == "whole":
        return [_step(i) for i in range(nbars)]
    # mode 'both': the plan is the remix half only; the original is played through whole before it (see render.py)
    rng = np.random.default_rng(seed)
    secs = [tuple(s["bars"]) for s in analysis["sections"]] or [(0, nbars)]
    first, last, middle = secs[0], secs[-1], secs[1:-1] if len(secs) > 2 else []
    order = [first]
    if len(secs) == 1:
        a, b = first
        cut = max(1, (b - a) // 2)
        order = [(a, a + cut), (a + cut, b), (a, a + cut)]
    else:
        pool = list(middle)
        rng.shuffle(pool)
        if pool and rng.random() < 0.5 + 0.4 * intensity:
            pool.insert(int(rng.integers(len(pool) + 1)), middle[int(rng.integers(len(middle)))])
        order += pool + [last]
    steps = []
    for k, (a, b) in enumerate(order):
        for i in range(a, b):
            if rng.random() < 0.08 * intensity and i - a >= 2:
                steps.append(_step(i, reverse=True, gain=0.95))
            else:
                steps.append(_step(i))
            if rng.random() < 0.1 * intensity and i - a >= 2 and i < b - 1:
                steps.append(_step(i))                                           # a bar doubled
        if k < len(order) - 1 and b - a >= 2:
            for q in range(4):                                                   # stutter: last quarter bar, four times
                steps.append(_step(b - 1, 0.75, 1.0, gain=0.9 + 0.025 * q))
    return steps

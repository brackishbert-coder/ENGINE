# HIGH-LEVEL, OUT-OF-SYSTEM WORK
from __future__ import annotations
import copy
import numpy as np


def _blend(themes, t):
    """Weights of each theme at film position t (0 to 1): picture one at the start, two in the middle, three at the end."""
    n = len(themes)
    if n == 1:
        return [1.0]
    x = t * (n - 1); i = min(n - 2, int(x)); f = x - i
    w = [0.0] * n; w[i], w[i + 1] = 1 - f, f
    return w


def apply_theme(script: dict, themes: list, base_cut_seconds: float = 6.0) -> dict:
    """Give every scene a look from the theme dials. Returns a new script. Dials stay separate: each look field comes from one dial.
        colours     the palette of the picture that weighs most at that moment
        cut_seconds how long a shot lasts: a busier picture cuts faster
        swirl       0 to 1 how much things turn instead of going straight: from the turbulence dial
        drift       the direction things drift, in degrees, from the lean dial
        brightness  from the brightness dial        warmth  from the warmth dial        mirror  from the symmetry dial"""
    if not themes:
        raise ValueError("at least one theme is needed")
    out = copy.deepcopy(script); total = script["seconds"]
    for s in out["scenes"]:
        t = ((s["start"] + s["end"]) / 2) / total
        w = _blend(themes, min(1.0, max(0.0, t)))
        mix = lambda key: float(sum(wi * th["dials"][key] for wi, th in zip(w, themes)))
        lean = float(np.degrees(np.angle(sum(wi * np.exp(2j * np.radians(th["dials"]["lean_degrees"])) for wi, th in zip(w, themes)))) / 2) % 180
        main = themes[int(np.argmax(w))]
        s["look"] = {"colours": main["palette"], "background": main["background"],
                     "cut_seconds": round(base_cut_seconds / (0.5 + 4 * mix("busyness")), 2), "swirl": round(mix("turbulence"), 3),
                     "drift": round(lean, 1), "brightness": round(mix("brightness"), 3), "warmth": round(mix("warmth"), 3),
                     "mirror": round(mix("symmetry"), 3), "weights": [round(x, 2) for x in w]}
    return out

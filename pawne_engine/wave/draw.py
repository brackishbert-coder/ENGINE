"""The pen: turn a finished simulation into a drawn timeline.

Layers:
  ink     walls   two wall lines, drawn once by the pen
          ledger  the score the collisions write: a baseline in quarter-second
                  pieces, a tick per strike (taller for two teeth), a tall
                  bar per release, a warm dash over each silence gate. Its
                  budget only grows, in time order.
  sticky  page_i  one flip-book page per GIF frame: the string (height),
                  the dim depth strand, sparks of recent strikes, and the
                  ratchet gauge.
The first page is drawn stroke by stroke with the pen head; after that the
pages flip, like the pages of a flip book.
"""
import math

import numpy as np


X0, X1 = 40.0, 680.0
YC, HALF = 254.0, 150.0              # walls at YC - HALF = 104 and YC + HALF = 404
LEDGER_Y = 428.0
GAUGE_X, GAUGE_Y = 470.0, 24.0


def sx(xn):
    return X0 + xn * (X1 - X0)


def caption_for(f, sim, cfg, state):
    """Captions follow the simulation; event captions take priority, others hold 1.5 s."""
    t = f["t"]
    recent_drop = any(0 <= t - d["t"] < 1.2 for d in sim["drops"])
    if f["gate"]:
        want, urgent = "The Rest: one beat of digital silence.", True
    elif recent_drop:
        want, urgent = "Release: the view turns to a new pair of dimensions.", True
    elif f["latched"]:
        want, urgent = "The ratchet is full. It lets go on the next bar line.", True
    else:
        hard = [s for s in sim["strikes"] if 0 <= t - s["t"] < 0.6 and s["teeth"] == 2 and s["charging"]]
        soft = [s for s in sim["strikes"] if 0 <= t - s["t"] < 0.6 and s["charging"]]
        if hard:
            want = "A hard hit moves the ratchet two teeth."
        elif soft:
            want = "A crest hits a wall: the ratchet moves one tooth."
        else:
            want = f"A {cfg.dims}-dimensional wave, two dimensions at a time."
        urgent = False
    if want != state["text"] and (urgent or t - state["since"] >= 1.5):
        state["text"], state["since"] = want, t
    return state["text"]


def page_items(dd, cfg, sim, f, i):
    Stroke, Label = dd.Stroke, dd.Label
    sd = cfg.scene_seed
    xs = sim["x"]
    ys = YC - HALF * f["h"]
    gs = YC - HALF * 0.55 * f["g"]
    pts = [(sx(a), b) for a, b in zip(xs, ys)]
    depth = np.abs(f["g"])

    def wfn(tt, k):
        dpt = float(np.interp(tt, np.linspace(0, 1, len(depth)), depth))
        return dd.pen_width(2.0 + 1.6 * dpt, tt, k, 0.0)

    name = f"page_{i}"
    items = [Stroke(f"{name}.string", pts, dd.INK, 2.6, sd, wobble=0.6, width_fn=wfn),
             Stroke(f"{name}.depth", [(sx(a), b) for a, b in zip(xs, gs)], dd.DIM, 1.4, sd, wobble=0.5,
                    dashed=True)]

    t = f["t"]

    # sparks where recent crests hit a wall
    for j, s in enumerate(sim["strikes"]):
        age = t - s["t"]
        if 0 <= age < 0.35:
            cx, cy = sx(s["x"]), YC - HALF * s["sign"]
            rays = 5 if s["teeth"] == 2 else 3
            col = dd.YELLOW if s["charging"] else dd.DIM
            for r in range(rays):
                a = math.pi * (0.2 + 0.6 * r / max(1, rays - 1))
                dy = -math.sin(a) * s["sign"]
                ln = 9 + 5 * (1 - age / 0.35)
                items.append(Stroke(f"{name}.spark{j}.{r}", [(cx + 4 * math.cos(a), cy + 4 * dy),
                                    (cx + ln * math.cos(a), cy + ln * dy)], col, 1.6, sd, wobble=0.2))

    # the ratchet gauge: one tooth per unit of capacity
    for k in range(f["cap"]):
        x0 = GAUGE_X + 18 * k
        on = k < f["q"] or f["latched"]
        items.append(Stroke(f"{name}.tooth{k}", [(x0, GAUGE_Y + 12), (x0 + 12, GAUGE_Y), (x0 + 12, GAUGE_Y + 12)],
                            dd.INK if on else dd.GHOST, 1.8 if on else 1.2, sd, wobble=0.2, step=2.0))
    text = "full: release on the bar" if f["latched"] else f"ratchet {f['q']}/{f['cap']}"
    items.append(Label(f"{name}.gauge", (GAUGE_X, GAUGE_Y + 20), text, dd.DIM, kind="small"))
    return items


def ledger_items(dd, cfg, sim):
    """(time, item) pairs in time order: the score, written as ink."""
    Stroke = dd.Stroke
    sd = cfg.scene_seed
    tx = lambda t: X0 + (t / cfg.seconds) * (X1 - X0)
    out = []
    piece = 0.25
    n = int(math.ceil(cfg.seconds / piece))
    for k in range(n):
        a, b = k * piece, min(cfg.seconds, (k + 1) * piece)
        out.append((b, Stroke(f"ledger.base{k}", [(tx(a), LEDGER_Y), (tx(b), LEDGER_Y)], dd.GHOST, 1.2, sd,
                              wobble=0.3)))
    for j, s in enumerate(sim["strikes"]):
        hgt = 11 if s["teeth"] == 2 else 6
        col = dd.YELLOW if s["charging"] else dd.DIM
        out.append((s["t"], Stroke(f"ledger.hit{j}", [(tx(s["t"]), LEDGER_Y), (tx(s["t"]), LEDGER_Y - hgt)],
                                   col, 1.6, sd, wobble=0.2, step=1.5)))
    for j, g in enumerate(sim["gates"]):
        out.append((g["end"], Stroke(f"ledger.gate{j}", [(tx(g["start"]), LEDGER_Y + 4), (tx(g["end"]), LEDGER_Y + 4)],
                                     dd.WARM, 2.2, sd, wobble=0.2, step=1.5)))
    for j, d in enumerate(sim["drops"]):
        out.append((d["t"], Stroke(f"ledger.drop{j}", [(tx(d["t"]), LEDGER_Y + 6), (tx(d["t"]), LEDGER_Y - 18)],
                                   dd.CYAN, 2.0, sd, wobble=0.2, step=1.5)))
    out.sort(key=lambda p: p[0])
    return out


def build_director(cfg, sim, toolkit=None):
    """Returns (director, timeline). timeline holds the millisecond layout the
    sound must follow: intro_ms, the piece's frame_ms per page, credits_ms.
    toolkit: the pen classes to draw with (see pawne_engine.director.toolkit); default is the Doodle Director."""
    from ..director.toolkit import get_toolkit
    dd = get_toolkit("doodle" if toolkit is None else toolkit)
    d = dd.Director(cfg.title, subtitle=cfg.subtitle, seed=cfg.scene_seed, ms=110)
    sd = cfg.scene_seed

    d.group("walls", [dd.Stroke("wall.top", [(X0, YC - HALF), (X1, YC - HALF)], dd.DIM, 1.6, sd, wobble=0.5),
                      dd.Stroke("wall.bottom", [(X0, YC + HALF), (X1, YC + HALF)], dd.DIM, 1.6, sd, wobble=0.5)])
    led = ledger_items(dd, cfg, sim)
    d.group("ledger", [it for _, it in led])
    led_times = [t for t, _ in led]
    led_costs = np.cumsum([it.cost for _, it in led])

    pages = []
    for i, f in enumerate(sim["frames"]):
        pages.append(d.group(f"page_{i}", page_items(dd, cfg, sim, f, i), layer="sticky"))

    # ---- intro: the pen draws the walls, then the first string -------------
    d.draw("walls", 10, head=False)
    d.draw(pages[0], cfg.intro_draw_frames, caption=f"The pen draws one string of a {cfg.dims}-dimensional wave.")
    d.hold(cfg.intro_hold_ms, "Its crests can hit the two walls.")
    intro_ms = sum(ms for _, ms in d.specs)

    # ---- the piece: one page per frame, the ledger ink only grows ----------
    cap_state = {"text": None, "since": -99.0}
    ledger_budget = []
    for i, f in enumerate(sim["frames"]):
        for j, g in enumerate(pages):
            d.state["reveal"][g] = d.total(g) if j == i else 0
        k = int(np.searchsorted(led_times, f["t"] + 1e-9, side="right"))
        budget = int(led_costs[k - 1]) if k > 0 else 0
        budget = max(budget, d.state["reveal"]["ledger"])
        d.state["reveal"]["ledger"] = budget
        ledger_budget.append(budget)
        d.state["caption"] = caption_for(f, sim, cfg, cap_state)
        d.push(cfg.frame_ms)
    piece_ms = len(sim["frames"]) * cfg.frame_ms

    # ---- credits -----------------------------------------------------------
    d.card([cfg.title, "",
            "Drawing: the pen module",
            "Wave engine and sound: an AI collaborator",
            "Ratchet and rules: the 96969 engine"], cfg.credits_ms)

    timeline = {"intro_ms": intro_ms, "piece_ms": piece_ms, "credits_ms": cfg.credits_ms,
                "total_ms": sum(ms for _, ms in d.specs), "ledger_budget": ledger_budget,
                "ledger_total": int(led_costs[-1]), "pages": len(pages)}
    return d, timeline

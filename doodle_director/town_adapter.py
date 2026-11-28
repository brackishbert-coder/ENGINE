# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The bundled town director: draws a town simulation with the Doodle Director.

The map is ink, laid once and never moved. Each walker is a sticky note that slides over the map.
The camera pans over the sheet. Every frame is a stored spec, so any director that meets
pawne_engine.director.api can replace this one.
"""
import copy
import math

from . import doodle_director as dd
from pawne_engine.director.credits import credit_lines

OFFSCREEN = (-100000.0, -100000.0)
VIEW_W, VIEW_H = dd.W, dd.H


def _circle(name, x, y, r, colour, seed):
    return dd.Stroke(name, dd.ell(x, y, r, r), color=colour, width=3.0, scene_seed=seed, step=2.5)


def _map_items(town, seed):
    items = []
    for k, poly in enumerate(town.spec.get("land", [])):
        pts = [tuple(p) for p in poly]
        items.append(dd.Stroke(f"land{k}", pts + [pts[0]], color=dd.BLUE, width=2.4, scene_seed=seed, step=6))
    for k, line in enumerate(town.spec.get("water", [])):
        items.append(dd.Stroke(f"water{k}", [tuple(p) for p in line], color=dd.CYAN, width=3.0, scene_seed=seed, step=6))
    for k, (a, b) in enumerate(town.roads):
        items.append(dd.Stroke(f"road{k}", [town.nodes[a], town.nodes[b]], color=dd.DIM, width=2.2,
                               scene_seed=seed, step=8))
    for k, p in enumerate(town.places):
        w, h = (150, 76) if p["kind"] != "empty" else (96, 60)
        x0, y0, x1, y1 = p["x"] - w / 2, p["y"] - h / 2, p["x"] + w / 2, p["y"] + h / 2
        colour = {"park": dd.LEAF, "square": dd.YELLOW, "empty": dd.DIM}.get(p["kind"], dd.INK)
        items.append(dd.Stroke(f"place{k}", dd.rect(x0, y0, x1, y1), color=colour, width=2.6, scene_seed=seed, step=6))
        items.append(dd.Label(f"name{k}", (p["x"], p["y"] - 8), p["name"], color=colour, kind="small", cost=4, anchor="ma"))
    return items


def build_town_director(town, sim, fps=None, credits=None, seed=1, credits_ms=6000, **options):
    """Return a Doodle Director whose timeline plays sim, one spec per frame.

    credits: None or False for no end card, or a sequence of credit lines for one.
    """
    fps = fps or sim.fps
    d = dd.Director(town.name, seed=seed)
    d.group("map", _map_items(town, seed), layer="ink")
    d.state["reveal"]["map"] = d.total("map")
    names = list(sim.agents)
    for k, n in enumerate(names):
        col = tuple(sim.colours[k]) if k < len(sim.colours) else dd.INK
        r = 11
        d.group(f"walker:{n}", [_circle(f"body{k}", 0, 0, r, col, seed),
                                dd.Label(f"tag{k}", (0, -r - 4), n, color=col, kind="small", cost=4, anchor="ms")],
                layer="sticky")
        d.state["reveal"][f"walker:{n}"] = d.total(f"walker:{n}")
    for k, it in enumerate(sim.items):
        d.group(f"item:{it}", [dd.Label(f"item{k}", (0, 14), it, color=dd.YELLOW, kind="small", cost=4, anchor="ma")],
                layer="sticky")
        d.state["reveal"][f"item:{it}"] = d.total(f"item:{it}")
        d.state["offset"][f"item:{it}"] = OFFSCREEN
    placed_groups = []
    for pi, p in enumerate(town.places):
        for item in sorted(set(int(x) for x in sim.placed[pi] if x >= 0)):
            key = f"placed:{pi}:{item}"; placed_groups.append((key, pi, item))
            d.group(key, [_circle(f"placed-dot:{pi}:{item}", 0, 12, 4, dd.YELLOW, seed),
                          dd.Label(f"placed-label:{pi}:{item}", (0, 22), sim.items[item], color=dd.YELLOW,
                                   kind="small", cost=4, anchor="ma")], layer="sticky")
            d.state["reveal"][key] = d.total(key); d.state["offset"][key] = OFFSCREEN
    nf = sim.pos.shape[1]
    for f in range(nf):
        for k, n in enumerate(names):
            d.state["offset"][f"walker:{n}"] = (float(sim.pos[k, f, 0]), float(sim.pos[k, f, 1]))
        for it in sim.items:
            d.state["offset"][f"item:{it}"] = OFFSCREEN
        for key, pi, item in placed_groups:
            d.state["offset"][key] = OFFSCREEN
            if int(sim.placed[pi, f]) == item:
                p = town.places[pi]; d.state["offset"][key] = (float(p["x"]), float(p["y"]))
        for k, n in enumerate(names):
            c = int(sim.carry[k, f])
            if c >= 0:
                d.state["offset"][f"item:{sim.items[c]}"] = (float(sim.pos[k, f, 0]), float(sim.pos[k, f, 1]))
        cx, cy = sim.cam[f]
        x0 = min(max(float(cx) - VIEW_W / 2, 0.0), max(0.0, town.width - VIEW_W))
        y0 = min(max(float(cy) - VIEW_H / 2, 0.0), max(0.0, town.height - VIEW_H))
        d.state["camera"]["pan"] = (x0, y0)
        t = f / sim.fps
        d.state["caption"] = None
        for c in sim.conversations:
            if c["start"] <= t < c["end"]:
                for l in c["lines"]:
                    if l["t"] <= t < l["t"] + l["dur"]:
                        d.state["caption"] = f'{sim.agents[l["spk"]]}: {l["text"]}'
                break
        ms = int(round((f + 1) * 1000 / fps)) - int(round(f * 1000 / fps))
        d.specs.append((copy.deepcopy(d.state), ms))
    lines = [] if credits is False else credit_lines(credits or ())
    if lines:
        d.card(lines, credits_ms)
    d.time_offset_s = 0.0
    return d

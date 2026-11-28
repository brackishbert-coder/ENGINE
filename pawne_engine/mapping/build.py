# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Ways to make a map and a walk: from a JSON description, or straight from a doodle's structure.

JSON map (all parts optional except places):
  {"places": {"name": [x, y]},            metres
   "roads": [["a", "b"]],
   "walls": [[x1, y1, x2, y2, absorb]],   absorb 0..1
   "movers": [{"name": "m", "route": ["a", "b"], "speed": 1.4, "loop": false}],
   "sources": [{"name": "s", "at": "a" or [x, y], "mover": "m", "gain": 8,
                "sound": {"file": "x.wav"} | {"note": 57, "every": 1.0} | {"compose": seed}}],
   "listener": {"route": ["a", "b"], "speed": 1.4, "loop": false}}
A source's sound is a recording (a path, relative to the map file), a plucked note repeated at an interval (a MIDI pitch), or a composed piece (a seed).
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from .world import MapWorld, Mover, Source

RATE = 48000
PX_PER_METRE = 20.0


def _note_loop(pitch, every, seconds):
    from ..music import Score, render
    sc = Score(tempo=60.0); tr = sc.track("n", "pluck", 0.8)
    t = 0.0
    while t < seconds:
        tr.add(t, min(every, 1.0) * 0.9, int(pitch), 0.8); t += every
    a = render(sc)
    return a[:, : int(seconds * RATE)]


def _sound(spec, base, seconds):
    if "file" in spec:
        from ..readers.formats import read_audio
        from ..ingest.sync import to_48k
        s, r = read_audio(str(Path(base) / spec["file"])); a = to_48k(s, r)
        return a if a.shape[0] == 2 else a.T
    if "note" in spec:
        return _note_loop(spec["note"], float(spec.get("every", 1.0)), seconds)
    if "compose" in spec:
        from ..music import compose, render
        return render(compose(int(spec["compose"]), 8, 96.0))
    raise ValueError("a source's sound needs one of: file, note, compose")


def world_from_json(desc, base=".", seconds=30.0):
    """Returns (world, listener_route, listener_speed, listener_loop)."""
    w = MapWorld()
    for name, (x, y) in desc["places"].items():
        w.add_place(name, x, y)
    for a, b in desc.get("roads", []):
        w.add_road(a, b)
    for x1, y1, x2, y2, *ab in desc.get("walls", []):
        w.add_wall(x1, y1, x2, y2, ab[0] if ab else 0.8)
    for m in desc.get("movers", []):
        w.add_mover(Mover(m["name"], m["route"], float(m.get("speed", 1.4)), bool(m.get("loop", False))))
    for s in desc.get("sources", []):
        w.add_source(Source(s["name"], _sound(s.get("sound", {"note": 57}), base, seconds), s.get("at"), s.get("mover"), float(s.get("gain", 8.0))))
    li = desc.get("listener", {})
    route = li.get("route") or list(desc["places"])
    return w, route, float(li.get("speed", 1.4)), bool(li.get("loop", False))


def world_from_structure(structure, seed=0, seconds=30.0, px_per_metre=PX_PER_METRE):
    """A doodle page as a map. Each place the interpreter found is a place on the map (its box centre, in metres), each link a road, and each place
    sounds its own plucked note: higher on the page is higher in pitch, and a place's note repeats at its own rate. The listener walks the graph
    depth first, at the pace that covers the whole route in the time given, from the place nearest the top left, so every place is visited. Returns (world, listener_route, speed, loop)."""
    from ..music import scale_pitches
    nodes = [n for n in structure["nodes"] if "box" in n]
    if not nodes:
        raise ValueError("The structure has no places with a position to build a map from.")
    cx = lambda n: (n["box"][0] + n["box"][2]) / 2 / px_per_metre
    cy = lambda n: (n["box"][1] + n["box"][3]) / 2 / px_per_metre
    top = min(n["box"][1] for n in nodes); bottom = max(n["box"][3] for n in nodes)
    pool = scale_pitches(57, "minor", 57, 57 + 36)
    rng = np.random.default_rng(seed)
    w = MapWorld(); name = {n["id"]: f"place {n['id']}" for n in nodes}
    for n in nodes:
        w.add_place(name[n["id"]], cx(n), cy(n))
    nbr = {n["id"]: [] for n in nodes}
    for e in structure.get("edges", []):
        if e["from"] in nbr and e["to"] in nbr and e["from"] != e["to"]:
            w.add_road(name[e["from"]], name[e["to"]]); nbr[e["from"]].append(e["to"]); nbr[e["to"]].append(e["from"])
    for n in nodes:
        height = 1.0 - ((n["box"][1] + n["box"][3]) / 2 - top) / max(1.0, bottom - top)        # 1 at the top of the page
        pitch = pool[int(round(height * (len(pool) - 1)))]
        w.add_source(Source(f"note {n['id']}", _note_loop(pitch, 0.8 + 0.7 * rng.random(), seconds), name[n["id"]], gain=8.0))
    start = min(nodes, key=lambda n: (n["box"][0] + n["box"][1]))["id"]
    seen, order, stack = set(), [], [start]
    while stack:
        i = stack.pop()
        if i in seen:
            continue
        seen.add(i); order.append(i)
        stack.extend(sorted((j for j in nbr[i] if j not in seen), key=str, reverse=True))
    order += [n["id"] for n in nodes if n["id"] not in seen]                                    # places no link reaches are visited last
    route = [name[i] for i in order]
    pts = np.array([w.point(r) for r in route]); length = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()) if len(pts) > 1 else 0.0
    return w, route, max(1.4, length / (0.9 * seconds)), False             # fast enough to visit every place within the time given

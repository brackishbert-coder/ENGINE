# HIGH-LEVEL, OUT-OF-SYSTEM WORK
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np


@dataclass
class Source:
    name: str
    audio: np.ndarray                  # mono (n,) or stereo (2, n), 48000 hertz
    at: object = None                  # a place name, or an (x, y) pair; ignored if `mover` is set
    mover: str = None                  # name of a mover this source rides on
    gain: float = 1.0


@dataclass
class Mover:
    name: str
    route: list                        # place names, visited in order
    speed: float = 1.4                 # metres per second
    loop: bool = False
    path: object = None                # optional: a function of time (array) -> (2, len) positions, used instead of the route


class MapWorld:
    def __init__(self):
        self.places, self.roads, self.walls, self.movers, self.sources = {}, [], [], {}, []

    def add_place(self, name, x, y, kind="place"):
        if name in self.places:
            raise ValueError(f"place {name!r} already exists")
        self.places[name] = {"x": float(x), "y": float(y), "kind": kind}
        return self

    def add_road(self, a, b):
        for p in (a, b):
            if p not in self.places:
                raise ValueError(f"unknown place {p!r}")
        self.roads.append((a, b)); return self

    def add_wall(self, x1, y1, x2, y2, absorb=0.8):
        """absorb (0 to 1): how much sound a wall stops; 1 is a solid wall, 0 is not there."""
        self.walls.append((float(x1), float(y1), float(x2), float(y2), float(absorb))); return self

    def add_mover(self, mover: Mover):
        for p in (mover.route if mover.path is None else []):
            if p not in self.places:
                raise ValueError(f"unknown place {p!r}")
        self.movers[mover.name] = mover; return self

    def add_source(self, src: Source):
        if src.mover is None and src.at is None:
            raise ValueError("a source needs a place, a point or a mover")
        if src.mover is not None and src.mover not in self.movers:
            raise ValueError(f"unknown mover {src.mover!r}")
        self.sources.append(src); return self

    def point(self, where):
        if isinstance(where, str):
            p = self.places[where]; return (p["x"], p["y"])
        return (float(where[0]), float(where[1]))

    def route_of(self, route, speed, loop=False):
        return route_points(self, route, speed, loop)

    def position_of(self, who, t):
        """Where a mover is at time t, as (x, y). A mover that has arrived stays at its last place."""
        m = self.movers[who]
        if m.path is not None:
            return np.asarray(m.path(np.asarray(t, float)), float)
        return self.route_of(m.route, m.speed, m.loop)(np.asarray(t, float))


def route_points(world, route, speed, loop=False):
    """A function of time (array) -> (2, len) positions along a route of place names or points, at a steady speed."""
    pts = [world.point(p) for p in route]
    if len(pts) == 1:
        return lambda t: np.array([[pts[0][0]], [pts[0][1]]]).repeat(np.size(t), 1)
    if loop:
        pts = pts + [pts[0]]
    P = np.array(pts)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = cum[-1]

    def at(t):
        d = np.asarray(t, float) * speed
        d = np.mod(d, total) if loop else np.minimum(d, total)
        x = np.interp(d, cum, P[:, 0]); y = np.interp(d, cum, P[:, 1])
        return np.stack([x, y])
    return at

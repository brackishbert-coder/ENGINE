# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Several directors played one after another, as one director.

Each scene keeps its own drawing, so a long film does not repaint everything it ever drew on every frame.
The chain follows the director contract: `specs`, `render(spec)`, `frames()`, `state`, `problems`.
"""
from __future__ import annotations


class ChainDirector:
    def __init__(self, title="Chain"):
        self.title = title
        self.scenes = []
        self.specs = []
        self.state = {}
        self.problems = []

    def add(self, director, gap_ms: int = 0):
        """Append a finished director. Returns its scene number."""
        index = len(self.scenes)
        self.scenes.append(director)
        for spec, ms in director.specs:
            tagged = dict(spec)
            tagged["_scene"] = index
            self.specs.append((tagged, ms))
        self.problems += list(getattr(director, "problems", []))
        return index

    def render(self, spec, check=True):
        index = spec["_scene"]
        inner = {k: v for k, v in spec.items() if k != "_scene"}
        return self.scenes[index].render(inner, check=check)

    def frames(self, check=False):
        return [self.render(s, check=check) for s, _ in self.specs]

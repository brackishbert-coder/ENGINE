# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""How many axes of the art space a worker has earned, and when.

A worker does not begin able to see the world it is in. It begins flat: the two axes of the page, and
nothing past them. Every piece of art it reads, and every interpretation it opens, earns it one more axis.

The axes it has not earned are still there -- the world is not smaller for it. It simply cannot tell them
apart: two things that differ only along an axis it has not earned look like one thing to it, until the
day it earns that axis and they come apart in front of it. That is the owner's reading; the slice in
firstperson_scene is therefore taken over the earned axes only, never over fewer axes of a smaller world.

The rule is the owner's choice (2026-11-28: pieces read and interpretations opened, both):

    read   one axis for each distinct piece of art the worker has read
    open   one axis for each interpretation it has opened
    axis   one axis for each it opened itself, walking a segment

    curve = earned(record)                       # {worker: [(t, how many), ...]}
    n = axes_at(curve["#io+"], 412.0)            # how many it had earned by then
"""
from __future__ import annotations

import bisect

RULES = {
    "read": lambda e: ("piece", e.get("art")) if e["event"] == "art read" else None,
    "open": lambda e: ("open", e.get("item") or e.get("text")) if e["event"] == "interpretation opened" else None,
    "axis": lambda e: ("axis", tuple(e.get("segment") or ())) if e["event"] == "machine" and e.get("machine_did") == "new axis" else None,
}
DEFAULT = ("read", "open")


def earned(record, rule=DEFAULT):
    """-> {worker: [(t, how many axes it has earned by then), ...]}, one step up each time it earns one.
    Every worker starts at nought earned, which is the flat page."""
    tests = [RULES[r] for r in rule]
    events = sorted((e for e in record.get("events", []) if e.get("worker")), key=lambda e: e["t"])
    seen, curve = {}, {}
    for e in events:
        who = e["worker"]
        for test in tests:
            got = test(e)
            if got is None or got[1] is None:
                continue
            bag = seen.setdefault(who, set())
            if got in bag:
                continue
            bag.add(got)
            curve.setdefault(who, []).append((float(e["t"]), len(bag)))
    return curve


def axes_at(steps, t):
    """How many were earned by time `t`. Nothing earned yet is nought: the two axes of the page alone."""
    if not steps:
        return 0
    i = bisect.bisect_right([s[0] for s in steps], float(t))
    return steps[i - 1][1] if i else 0


def summary(record, rule=DEFAULT, workers=None):
    """A line per worker: where it starts, where it ends, when it last earned one."""
    curve = earned(record, rule)
    out = []
    for who in (workers or sorted(curve)):
        steps = curve.get(who) or []
        out.append({"worker": who, "earned": steps[-1][1] if steps else 0,
                    "axes": 2 + (steps[-1][1] if steps else 0),
                    "last_at": steps[-1][0] if steps else None})
    return out

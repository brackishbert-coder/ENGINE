# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The pen, for sprite drawing: a stroke and a fill with names given out automatically.

Restored 2026-11-28. The original was lost; ron_sprites.py is a complete worked example of how it was
used (`from puppets import S, F`, then `S(path, colour, width)` and `F(polygon, colour)`), so this
matches that use exactly. The Doodle Director wants every mark in a group to have its own name, which
the callers never passed, so the names are counted out here.
"""
from __future__ import annotations

import itertools

import doodle_director as dd

_names = itertools.count()
SEED = 7                      # a sprite is one fixed drawing: the same wobble every time it is built


def S(path, colour=dd.INK, width=2.4, seed=SEED, **kw):
    """One pen stroke along `path`."""
    return dd.Stroke("p%d" % next(_names), list(path), colour, width, seed, **kw)


def F(polygon, colour, cost=6):
    """One filled shape."""
    return dd.Fill("p%d" % next(_names), list(polygon), colour, cost)

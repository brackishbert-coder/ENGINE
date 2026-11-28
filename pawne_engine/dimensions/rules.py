# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Rules move between dimensions exactly. Three stacked copies give every cell the count 3n + 2A (n: old count, A: alive),
so born at B and stays at S in N dimensions become born at 3B and stays at 3S + 2 in N + 1. Down is the same step backward.
All numbers are exact fractions, so below zero dimensions nothing is rounded."""
from __future__ import annotations
from fractions import Fraction as Fr

CONWAY = ((Fr(3), Fr(3)), (Fr(2), Fr(3)))        # Life in two dimensions: born at 3, stays at 2 or 3


def up(rule):
    (b0, b1), (s0, s1) = rule
    return ((3 * b0, 3 * b1), (3 * s0 + 2, 3 * s1 + 2))


def down(rule):
    (b0, b1), (s0, s1) = rule
    return ((b0 / 3, b1 / 3), ((s0 - 2) / 3, (s1 - 2) / 3))


def rule_at(N, top=2, rule=CONWAY):
    """The rule in N dimensions, carried from `rule` which lives in `top` dimensions (up or down, one axis at a time)."""
    r = rule
    for _ in range(abs(N - top)):
        r = up(r) if N > top else down(r)
    return r


def lifted(born, stays, from_N, to_N):
    """Whole-number lift for running: raises ValueError if the answer is not a whole number (going down)."""
    r = rule_at(to_N, from_N, ((Fr(born[0]), Fr(born[1])), (Fr(stays[0]), Fr(stays[1]))))
    flat = [x for pair in r for x in pair]
    if any(x.denominator != 1 for x in flat):
        raise ValueError("that rule has no whole-number form in that dimension")
    return tuple(int(x) for x in r[0]), tuple(int(x) for x in r[1])


def live_point_count(N):
    """A live cell alone in N dimensions has a box of 3^N cells, itself among them: its neighbour count is 3^N - 1."""
    return Fr(3) ** N - 1

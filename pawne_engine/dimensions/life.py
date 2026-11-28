# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Life in any number of dimensions. A cell's neighbour count is the sum over its 3x3x...x3 box (3^N cells) minus itself.
A box sum is separable, so adding each axis's two neighbours in turn gives it in N passes. The board wraps round (a ring)."""
from __future__ import annotations
import numpy as np


def box_sum(A):
    """Neighbour count of every cell. Works for any number of axes, including zero (a single cell: count 0)."""
    s = np.asarray(A).astype(np.int32)
    for ax in range(s.ndim):
        s = s + np.roll(s, 1, ax) + np.roll(s, -1, ax)
    return s - A


def step(A, born, stays):
    """One generation. born and stays are (low, high) inclusive ranges of the neighbour count."""
    n = box_sum(A)
    b = (A == 0) & (n >= born[0]) & (n <= born[1])
    k = (A == 1) & (n >= stays[0]) & (n <= stays[1])
    return (b | k).astype(np.uint8)


def seed(N, size, rng, density=0.35, side=None):
    """A random blob in the middle of an empty N-dimensional board of `size` cells along every axis."""
    if N < 0 or size < 2:
        raise ValueError("N must be at least 0 and size at least 2")
    if N == 0:
        return np.array(1, np.uint8)
    A = np.zeros((size,) * N, np.uint8)
    side = side or max(2, size // 2)
    lo = size // 2 - side // 2
    sl = tuple(slice(lo, lo + side) for _ in range(N))
    A[sl] = rng.random((side,) * N) < density
    return A


def run(A, born, stays, steps):
    """Run the world; return (boards list, population list). boards[0] is the start."""
    boards, pops = [A], [int(A.sum())]
    for _ in range(steps):
        A = step(A, born, stays)
        boards.append(A); pops.append(int(A.sum()))
    return boards, pops


def stack_copies(A, axis=0, copies=3):
    """The lift: `copies` identical layers along a new axis. Three layers on a ring is the 'N plus 1' world."""
    return np.stack([A] * copies, axis=axis)

# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The remix side: cut a recorded song on its beats, then lay the pieces out in any order. The beat times come from
pawne_engine.ingest.sync.find_beats (milliseconds). Pieces are joined with a short crossfade so no join clicks."""
from __future__ import annotations
import numpy as np

RATE = 48000


def cut_on_beats(pcm, beats_ms, per_slice: int = 4, rate: int = RATE):
    """(2, n) sound and beat times in milliseconds -> a list of (2, m) pieces, each `per_slice` beats long.
    The first piece starts at sample 0 and the last runs to the end."""
    marks = [int(round(b * rate / 1000.0)) for b in beats_ms]
    marks = [m for m in marks if 0 < m < pcm.shape[1]]
    cuts = [0] + marks[per_slice - 1::per_slice]
    cuts = sorted(set(cuts)) + [pcm.shape[1]]
    pieces = [pcm[:, a:b] for a, b in zip(cuts[:-1], cuts[1:]) if b - a > 0]
    return pieces


def arrange(pieces, order, crossfade_ms: float = 12.0, rate: int = RATE, reverse=()):
    """Join pieces in the given order (indices; repeats allowed). Indices listed in `reverse` are played backward."""
    if not order:
        raise ValueError("The order is empty.")
    k = int(rate * crossfade_ms / 1000.0)
    parts = []
    for i in order:
        x = pieces[i]
        parts.append(x[:, ::-1] if i in reverse else x)
    total = sum(p.shape[1] for p in parts) - k * (len(parts) - 1)
    out = np.zeros((2, max(total, 1)))
    at = 0
    for j, p in enumerate(parts):
        p = p.copy()
        kk = min(k, p.shape[1] // 2)
        if j > 0 and kk:
            p[:, :kk] *= np.linspace(0.0, 1.0, kk)
        if j < len(parts) - 1 and kk:
            p[:, -kk:] *= np.linspace(1.0, 0.0, kk)
        end = min(out.shape[1], at + p.shape[1])
        out[:, at:end] += p[:, : end - at]
        at += p.shape[1] - k
    return out

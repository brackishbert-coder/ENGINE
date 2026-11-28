# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Births become notes. Each axis is a voice: on a step, axis k sounds when the births on one side of the board along that
axis outnumber the other side; the more lopsided, the louder. Total births are the hats."""
from __future__ import annotations
import numpy as np
from ..music import Score, scale_pitches


def births(prev, now):
    return (prev == 0) & (now == 1)


def births_by_axis(prev, now):
    """Return a list: for each axis, (births in the first half) - (births in the second half) along that axis."""
    b = births(prev, now)
    out = []
    for ax in range(b.ndim):
        h = b.shape[ax] // 2
        first = int(np.take(b, range(0, h), axis=ax).sum()); second = int(np.take(b, range(b.shape[ax] - h, b.shape[ax]), axis=ax).sum())
        out.append(first - second)
    return out


def score_from_run(boards, tempo=140.0, root=57, scale="minor", step_beats=0.25, max_voices=12):
    """A score from a list of boards: one pluck voice per axis, hats from the total births."""
    sc = Score(tempo=tempo)
    N = boards[0].ndim
    voices = min(N, max_voices)
    pool = scale_pitches(root, scale, root, root + 12 * 3 - 1)
    tracks = [sc.track(f"axis {k}", "pluck" if k % 2 else "keys", 0.5, (k / max(1, voices - 1)) * 1.6 - 0.8, reverb=0.2) for k in range(voices)]
    hats = sc.track("births", "drums", 0.35)
    for i in range(1, len(boards)):
        t = (i - 1) * step_beats
        d = births_by_axis(boards[i - 1], boards[i])
        total = int(births(boards[i - 1], boards[i]).sum())
        peak = max(1, max((abs(x) for x in d), default=1))
        for k in range(voices):
            if d[k] != 0:
                tracks[k].add(t, step_beats * 0.9, pool[(k * 2 + (0 if d[k] > 0 else 1)) % len(pool)], 0.3 + 0.6 * abs(d[k]) / peak)
        if total:
            hats.add(t, 0.1, 42, min(0.9, 0.2 + total / 200))
    return sc

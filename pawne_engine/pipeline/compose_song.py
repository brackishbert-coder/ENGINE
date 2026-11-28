# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A song written from the pages, for when no recording is given. Each page's structure is walked by the composer (a walker moves along the
links, each place it lands on plays a note), so each page becomes one section of the song: a busier page goes a little faster, a quieter page
slower, and the seeded band plays underneath. The sections are joined with a short crossfade. Returns 48000 hertz stereo sound, (2, n)."""
from __future__ import annotations
import numpy as np

RATE = 48000


def compose_song(structures, seconds=90.0, seed=0, scale="minor"):
    """structures: a list of structure dicts (nodes and edges). Returns (pcm, sections) where sections lists, per page, its start second and tempo."""
    from ..music import compose_from_structure, render
    from ..remix.render import _join
    usable = [s for s in structures if s.get("nodes")]
    if not usable:
        raise ValueError("No page has anything to walk; give a recording instead.")
    per = seconds / len(usable)
    pieces, sections, t0 = [], [], 0.0
    for k, st in enumerate(usable):
        probe = compose_from_structure(st, seed + k, steps=8, scale=scale)
        tempo = probe.tempo
        bars = max(2, int(round(per * tempo / 240.0)))
        sc = compose_from_structure(st, seed + k, steps=bars * 4, scale=scale, tempo=tempo)
        pcm = render(sc)
        pcm = pcm[:, : int(per * RATE) + 4800]
        pieces.append(pcm)
        sections.append({"page": k + 1, "start": round(t0, 2), "tempo": round(float(tempo), 1), "bars": bars})
        t0 += per
    out = _join(pieces)
    peak = float(np.abs(out).max())
    return (out * (0.92 / peak) if peak > 0.92 else out), sections

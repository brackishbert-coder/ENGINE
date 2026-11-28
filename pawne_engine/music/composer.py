# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Writing music from scratch. compose() builds a short piece from a seed by fixed rules. notes_from_counts() is the door
for any other source: a list of whole numbers (births in a cell, hits in a bin, steps of a walk) becomes notes, so a
simulation can be heard."""
from __future__ import annotations
import numpy as np

from .score import Score, SCALES, scale_pitches

# chord roots as steps of the scale (0 is the first note); each chord is root, third, fifth by stacking scale steps
PROGRESSIONS = [(0, 5, 2, 6), (0, 3, 4, 0), (0, 6, 5, 4), (0, 4, 5, 3), (0, 2, 5, 4)]


def _chord(scale_notes, degree, octave_low):
    n = len(scale_notes)
    return [scale_notes[(degree + k) % n] + 12 * ((degree + k) // n) + octave_low for k in (0, 2, 4)]


def compose(seed: int = 1, bars: int = 16, tempo: float = 96.0, root: int = 57, scale: str = "minor", density: float = 0.6) -> Score:
    """A piece in four voices plus drums. The same seed always gives the same piece."""
    rng = np.random.default_rng(seed)
    steps = SCALES[scale]
    prog = PROGRESSIONS[int(rng.integers(len(PROGRESSIONS)))]
    sc = Score(tempo=tempo)
    drums = sc.track("drums", "drums", 0.85, 0.0, reverb=0.08)
    bass = sc.track("bass", "bass", 0.8, -0.1)
    pad = sc.track("pad", "pad", 0.5, 0.0, reverb=0.5)
    arp = sc.track("arp", "pluck", 0.55, 0.35, reverb=0.2, echo=0.25)
    lead = sc.track("lead", "lead", 0.55, -0.3, reverb=0.3, echo=0.2)
    melody_pool = scale_pitches(root, scale, root + 12, root + 31)
    pos = len(melody_pool) // 2
    for bar in range(bars):
        b0 = bar * sc.beats_per_bar
        deg = prog[bar % len(prog)]
        base = root - 12 + steps[deg % len(steps)] + 12 * (deg // len(steps))
        chord = [root + steps[(deg + k) % len(steps)] + 12 * ((deg + k) // len(steps)) for k in (0, 2, 4)]
        section_b = (bar // 8) % 2 == 1
        for c in chord:
            pad.add(b0, 4.0, c, 0.5)
        for beat, pitch in ((0, base), (2, base), (3.5, base + 12 if rng.random() < density else base)):
            bass.add(b0 + beat, 1.5 if beat < 3 else 0.5, pitch, 0.85)
        for k in range(8):
            arp.add(b0 + k * 0.5, 0.5, chord[(k * 2 + (k // 4)) % 3] + 12 * (1 + (k % 3 == 2)), 0.55 + 0.1 * (k % 2 == 0))
        for beat in (0, 2):
            drums.add(b0 + beat, 0.25, 36, 0.9)
        for beat in (1, 3):
            drums.add(b0 + beat, 0.25, 38, 0.8)
        for k in range(8):
            drums.add(b0 + k * 0.5, 0.2, 46 if k == 7 else 42, 0.5 + 0.2 * (k % 2 == 0))
        if section_b and bar % 4 == 3:
            for k in range(4):
                drums.add(b0 + 3 + k * 0.25, 0.2, 38, 0.5 + 0.12 * k)
        t = 0.0
        while t < 4.0:
            length = float(rng.choice([0.5, 1.0, 1.0, 1.5, 2.0] if not section_b else [0.5, 0.5, 1.0, 1.0]))
            length = min(length, 4.0 - t)
            if rng.random() < density:
                pos = int(np.clip(pos + int(rng.integers(-2, 3)), 0, len(melody_pool) - 1))
                lead.add(b0 + t, length * 0.95, melody_pool[pos] + (12 if section_b and pos < len(melody_pool) // 2 else 0), 0.7)
            t += length
    return sc


def notes_from_counts(counts, scale: str = "minor", root: int = 57, step_beats: float = 0.5, instrument: str = "bell",
                      octaves: int = 2, name: str = "counts", volume: float = 0.6, pan: float = 0.0, score: Score = None) -> Score:
    """Whole numbers in, notes out. Each count is one step of time. Zero is a rest. A count picks a note of the scale
    (it wraps over the number of octaves given), and a larger count is played louder. Add the notes to `score` if one is given."""
    sc = score or Score()
    track = sc.track(name, instrument, volume, pan)
    pool = scale_pitches(root, scale, root, root + 12 * octaves - 1)
    peak = max(1, max(int(c) for c in counts)) if len(counts) else 1
    for i, c in enumerate(counts):
        c = int(c)
        if c <= 0:
            continue
        track.add(i * step_beats, step_beats * 0.9, pool[(c - 1) % len(pool)], 0.4 + 0.5 * c / peak)
    return sc


COLOUR_VOICE = {"black": "keys", "purple": "pad", "blue": "bell", "teal": "bell", "green": "lead", "yellow": "pluck",
                "orange": "pluck", "red": "bass", "pink": "bell", "grey": "keys"}


def compose_from_structure(structure: dict, seed: int = 1, steps: int = 64, tempo: float = None, root: int = 57,
                           scale: str = "minor", under: bool = True) -> Score:
    """Music from a doodle's structure (the JSON the doodle interpreter writes, or any nodes-and-edges graph).
    A walker moves along the links; each place it lands on plays one note.
      pitch     higher on the page is higher in pitch (when the node has a box), otherwise from the node's number
      left/right  the node's place across the page sets the stereo position
      voice     the ink colour picks the instrument; writing plays a short run of quick notes, one per mark
      tempo     busier drawings (more links) go a little faster
    With under=True the seeded band (drums, bass, pad) plays beneath, so the walk has something to stand on."""
    rng = np.random.default_rng(seed)
    nodes = structure.get("nodes", [])
    if not nodes:
        raise ValueError("The structure has no nodes to walk.")
    ids = [n["id"] for n in nodes]
    nbr = {i: [] for i in ids}
    for e in structure.get("edges", []):
        if e["from"] in nbr and e["to"] in nbr:
            nbr[e["from"]].append(e["to"]); nbr[e["to"]].append(e["from"])
    if tempo is None:
        tempo = float(np.clip(80 + 2.0 * len(structure.get("edges", [])), 72, 124))
    bars = max(2, steps // 4)
    sc = compose(seed, bars, tempo, root, scale, 0.5) if under else Score(tempo=tempo)
    sc.tracks = [t for t in sc.tracks if t.name != "lead"] if under else []
    pool = scale_pitches(root, scale, root + 12, root + 36)
    boxes = [n["box"] for n in nodes if "box" in n]
    top = min((b[1] for b in boxes), default=0); bottom = max((b[3] for b in boxes), default=1)
    left = min((b[0] for b in boxes), default=0); right = max((b[2] for b in boxes), default=1)
    tracks = {}

    def voice(v, pan):
        bucket = int(round((max(-1.0, min(1.0, pan)) + 1.0) * 2))           # five places from left to right
        if (v, bucket) not in tracks:
            tracks[(v, bucket)] = sc.track(f"walk {v} {bucket}", v, 0.55, bucket / 2.0 - 1.0, reverb=0.3, echo=0.15)
        return tracks[(v, bucket)]
    by_id = {n["id"]: (k, n) for k, n in enumerate(nodes)}
    cur = ids[int(rng.integers(len(ids)))]
    visited = {cur: 1}
    beat = 0.0
    for _ in range(steps):
        k, n = by_id[cur]
        if "box" in n and bottom > top:
            height = 1.0 - ((n["box"][1] + n["box"][3]) / 2 - top) / max(1.0, bottom - top)
            pitch = pool[int(round(height * (len(pool) - 1)))]
            pan = ((n["box"][0] + n["box"][2]) / 2 - left) / max(1.0, right - left) * 2 - 1
        else:
            pitch = pool[(k * 3) % len(pool)]; pan = 0.0
        if n.get("kind") == "writing":
            marks = 3 + (k % 4)
            base_i = pool.index(pitch)
            for j in range(marks):
                voice("pluck", pan).add(beat + j * 0.25, 0.22, pool[min(len(pool) - 1, base_i + [0, 2, 1, 3][j % 4])], 0.55)
        else:
            v = COLOUR_VOICE.get(n.get("colour", ""), "keys")
            voice(v, pan).add(beat, 1.9 if v in ("pad", "bell") else 0.9, pitch, 0.7)
        beat += 1.0
        options = nbr[cur]
        if options:
            fresh = [o for o in options if o not in visited]
            cur = (fresh or options)[int(rng.integers(len(fresh or options)))]
        else:
            cur = ids[int(rng.integers(len(ids)))]
        visited[cur] = visited.get(cur, 0) + 1
    return sc

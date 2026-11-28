# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Notes, tracks, scores. Time is counted in beats; the tempo map turns beats into seconds."""
from __future__ import annotations
from dataclasses import dataclass, field, replace

SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "pentatonic": (0, 2, 4, 7, 9),
    "minor pentatonic": (0, 3, 5, 7, 10),
    "whole tone": (0, 2, 4, 6, 8, 10),
    "chromatic": tuple(range(12)),
}


def midi_to_hz(p: float) -> float:
    return 440.0 * 2.0 ** ((p - 69.0) / 12.0)


def scale_pitches(root: int, name: str = "minor", low: int = 36, high: int = 96):
    """Every pitch of the scale from low to high, as MIDI numbers."""
    steps = SCALES[name]
    return [p for p in range(low, high + 1) if (p - root) % 12 in steps]


@dataclass(frozen=True)
class Note:
    start: float            # beats from the start of the score
    length: float           # beats
    pitch: float            # MIDI number; for drums it picks the drum (36 kick, 38 snare, 42 hat ...)
    velocity: float = 0.8   # 0 to 1

    def shifted(self, beats: float) -> "Note":
        return replace(self, start=self.start + beats)


@dataclass
class Track:
    name: str
    instrument: str
    notes: list = field(default_factory=list)
    volume: float = 0.8
    pan: float = 0.0        # -1 left, 0 centre, 1 right
    reverb: float = 0.0     # how much of this track is sent to the room, 0 to 1
    echo: float = 0.0       # how much is sent to the echo, 0 to 1

    def add(self, start, length, pitch, velocity=0.8):
        self.notes.append(Note(float(start), float(length), float(pitch), float(velocity)))
        return self

    def end(self) -> float:
        return max((n.start + n.length for n in self.notes), default=0.0)


@dataclass
class Score:
    tempo: float = 100.0                                   # beats per minute at the start
    tempo_changes: list = field(default_factory=list)      # [(beat, beats per minute)]
    tracks: list = field(default_factory=list)
    beats_per_bar: int = 4
    room: float = 1.4                                      # length of the room's reverb tail in seconds

    def track(self, name, instrument, volume=0.8, pan=0.0, reverb=0.0, echo=0.0) -> Track:
        t = Track(name, instrument, [], volume, pan, reverb, echo)
        self.tracks.append(t)
        return t

    def end(self) -> float:
        return max((t.end() for t in self.tracks), default=0.0)

    def _map(self):
        pts = [(0.0, float(self.tempo))] + sorted((float(b), float(t)) for b, t in self.tempo_changes if b > 0)
        return pts

    def seconds_at(self, beat: float) -> float:
        """Seconds from the start to a beat, through every tempo change before it."""
        pts, s = self._map(), 0.0
        for i, (b0, bpm) in enumerate(pts):
            b1 = pts[i + 1][0] if i + 1 < len(pts) else float("inf")
            if beat <= b1:
                return s + (beat - b0) * 60.0 / bpm
            s += (b1 - b0) * 60.0 / bpm
        return s

    def duration(self) -> float:
        return self.seconds_at(self.end())

    # ---- cutting and joining (the remix side works on these) ----
    def slice(self, start: float, end: float) -> "Score":
        """The part of the score between two beats, moved to start at beat 0. Notes that begin inside are kept whole."""
        out = Score(self.tempo, [], [], self.beats_per_bar, self.room)
        for t in self.tracks:
            nt = out.track(t.name, t.instrument, t.volume, t.pan, t.reverb, t.echo)
            nt.notes = [n.shifted(-start) for n in t.notes if start <= n.start < end]
        return out

    def shifted(self, beats: float) -> "Score":
        out = Score(self.tempo, [(b + beats, t) for b, t in self.tempo_changes], [], self.beats_per_bar, self.room)
        for t in self.tracks:
            nt = out.track(t.name, t.instrument, t.volume, t.pan, t.reverb, t.echo)
            nt.notes = [n.shifted(beats) for n in t.notes]
        return out

    def joined(self, other: "Score", at: float = None) -> "Score":
        """This score with another laid on top of it, the other starting at beat `at` (default: where this one ends)."""
        at = self.end() if at is None else at
        out = Score(self.tempo, list(self.tempo_changes), [], self.beats_per_bar, self.room)
        for t in self.tracks:
            nt = out.track(t.name, t.instrument, t.volume, t.pan, t.reverb, t.echo)
            nt.notes = list(t.notes)
        by = {(t.name, t.instrument): t for t in out.tracks}
        for t in other.tracks:
            key = (t.name, t.instrument)
            if key not in by:
                by[key] = out.track(t.name, t.instrument, t.volume, t.pan, t.reverb, t.echo)
            by[key].notes += [n.shifted(at) for n in t.notes]
        return out

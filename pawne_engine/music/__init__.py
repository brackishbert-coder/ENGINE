# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Music for the engine: one shared core.

score.py        notes, tracks and a score, with a tempo map; cut, shift and join scores
instruments.py  in-house voices made from arithmetic: keys, pluck, pad, bass, bell, lead and drums
player.py       turns a score into 48000 hertz stereo sound; writes WAV
composer.py     writes a score from scratch from a seed, from a doodle's structure, or from any list of counts
effects.py      a room (reverb) and an echo, from arithmetic
slicer.py       cuts a recorded song on its beats and lays the pieces out in a new order (remix)

Writing from scratch and remixing meet here: both end as sound the film maker can take.
"""
from .score import Note, Track, Score, SCALES, scale_pitches, midi_to_hz
from .player import render, write_wav, levels
from .composer import compose, compose_from_structure, notes_from_counts
from .slicer import cut_on_beats, arrange

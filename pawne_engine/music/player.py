# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Score in, 48000 hertz stereo sound out. Identical notes are made once and reused. Nothing is random between runs."""
from __future__ import annotations
import math
import wave
import zlib

import numpy as np

from .effects import reverb as _reverb, echo as _echo
from .instruments import INSTRUMENTS
from .score import Score, midi_to_hz

RATE = 48000
ROOM_GAIN = 5.0         # the room is made with unit energy; this brings it to a level where a send of 0.5 is clearly heard


def _voice(instrument, pitch, dur_s, vel, sr):
    fn = INSTRUMENTS[instrument]
    seed = zlib.crc32(f"{instrument}:{pitch}:{round(dur_s, 4)}:{round(vel, 3)}".encode())
    rng = np.random.default_rng(seed)
    if instrument == "drums":
        return fn(0.0, dur_s, vel, sr, rng, pitch=int(round(pitch)))
    return fn(midi_to_hz(pitch), dur_s, vel, sr, rng)


def render(score: Score, sr: int = RATE, tail: float = 1.0, ceiling: float = 0.92):
    """Returns a (2, n) float array. If the mix would pass the ceiling it is scaled down to it; a quiet mix is left alone."""
    uses_room = any(t.reverb > 0 for t in score.tracks)
    uses_echo = any(t.echo > 0 for t in score.tracks)
    total = score.duration() + tail + (score.room * 1.15 if uses_room else 0.0) + (4 * 60.0 / score.tempo if uses_echo else 0.0)
    n = int(math.ceil(total * sr))
    out = np.zeros((2, n))
    send_room = np.zeros((2, n)) if uses_room else None
    send_echo = np.zeros((2, n)) if uses_echo else None
    cache = {}
    for track in score.tracks:
        pan = max(-1.0, min(1.0, track.pan))
        gl, gr = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        for note in track.notes:
            a = score.seconds_at(note.start)
            dur = max(0.02, score.seconds_at(note.start + note.length) - a)
            key = (track.instrument, note.pitch, round(dur, 4), round(note.velocity, 3))
            if key not in cache:
                cache[key] = _voice(track.instrument, note.pitch, dur, note.velocity, sr)
            x = cache[key]
            i = int(round(a * sr))
            if i >= n:
                continue
            m = min(len(x), n - i)
            out[0, i:i + m] += x[:m] * track.volume * gl
            out[1, i:i + m] += x[:m] * track.volume * gr
            if track.reverb > 0:
                send_room[0, i:i + m] += x[:m] * track.volume * track.reverb
                send_room[1, i:i + m] += x[:m] * track.volume * track.reverb
            if track.echo > 0:
                send_echo[0, i:i + m] += x[:m] * track.volume * track.echo * gl
                send_echo[1, i:i + m] += x[:m] * track.volume * track.echo * gr
    if uses_room:
        wet = _reverb(send_room, sr, score.room)
        out[:, :min(n, wet.shape[1])] += ROOM_GAIN * wet[:, :n]
    if uses_echo:
        wet = _echo(send_echo, sr, 0.75 * 60.0 / score.tempo)
        out[:, :min(n, wet.shape[1])] += wet[:, :n]
    peak = float(np.abs(out).max())
    if peak > ceiling:
        out *= ceiling / peak
    return out


def levels(pcm):
    """The numbers worth watching: peak and loudness in decibels, and the share of samples near the top."""
    peak = float(np.abs(pcm).max())
    rms = float(np.sqrt(np.mean(pcm ** 2)))
    db = lambda v: -120.0 if v <= 1e-9 else 20 * math.log10(v)
    return {"peak_db": round(db(peak), 2), "rms_db": round(db(rms), 2), "near_top": float(np.mean(np.abs(pcm) > 0.98))}


def write_wav(path, pcm, sr: int = RATE):
    x = np.clip(pcm.T, -1.0, 1.0)
    data = (x * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[0]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(data.tobytes())

# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Voices made from arithmetic only: sine sums, decays, swept tones and filtered noise. Each voice takes
(frequency, seconds, velocity, sample rate, random generator) and returns a mono array that includes its own tail.
The random generator is seeded from the note, so the same note always sounds the same."""
from __future__ import annotations
import numpy as np


def _t(n, sr):
    return np.arange(n) / sr


def _fade(x, sr, ms=3.0):
    """A very short fade at the very end so nothing ends on a click."""
    k = min(len(x), max(2, int(sr * ms / 1000)))
    x[-k:] *= np.linspace(1.0, 0.0, k)
    return x


def _harmonics(f, t, weights, decays, sr, detune_cents=0.0):
    out = np.zeros_like(t)
    f = f * 2.0 ** (detune_cents / 1200.0)
    for h, (w, d) in enumerate(zip(weights, decays), start=1):
        if f * h >= sr * 0.45:
            break
        out += w * np.exp(-t * d) * np.sin(2 * np.pi * f * h * t)
    return out


def keys(f, dur, vel, sr, rng):
    """A soft electric piano: a few harmonics with the upper ones fading faster."""
    n = int((dur + 0.6) * sr); t = _t(n, sr)
    x = _harmonics(f, t, [1.0, 0.45, 0.2, 0.1, 0.05], [1.6, 2.6, 4.0, 6.0, 9.0], sr)
    env = np.minimum(1.0, t / 0.004)
    rel = np.where(t > dur, np.exp(-(t - dur) * 14.0), 1.0)
    return _fade(x * env * rel * vel, sr)


def pluck(f, dur, vel, sr, rng):
    """A plucked string: bright at the start, then the upper harmonics die away first."""
    n = int((dur + 0.4) * sr); t = _t(n, sr)
    x = _harmonics(f, t, [1.0 / h for h in range(1, 13)], [2.2 + 1.8 * h for h in range(12)], sr)
    rel = np.where(t > dur, np.exp(-(t - dur) * 18.0), 1.0)
    return _fade(x * np.minimum(1.0, t / 0.002) * rel * vel * 0.8, sr)


def pad(f, dur, vel, sr, rng):
    """A slow, warm pad: two detuned stacks of harmonics with a long swell."""
    n = int((dur + 1.2) * sr); t = _t(n, sr)
    w = [1.0 / h for h in range(1, 9)]
    x = (_harmonics(f, t, w, [0.0] * 8, sr, -7) + _harmonics(f, t, w, [0.0] * 8, sr, 7)) * 0.5
    env = np.minimum(1.0, t / 0.35) * np.where(t > dur, np.exp(-(t - dur) * 3.2), 1.0)
    return _fade(x * env * vel * 0.55, sr)


def bass(f, dur, vel, sr, rng):
    n = int((dur + 0.25) * sr); t = _t(n, sr)
    x = _harmonics(f, t, [1.0, 0.5, 0.25], [0.8, 3.0, 5.0], sr)
    x = np.tanh(1.6 * x) / np.tanh(1.6)
    env = np.minimum(1.0, t / 0.006) * np.where(t > dur, np.exp(-(t - dur) * 20.0), 1.0)
    return _fade(x * env * vel, sr)


def bell(f, dur, vel, sr, rng):
    """Two-operator frequency modulation: a bright strike that settles into a bell."""
    n = int((dur + 1.0) * sr); t = _t(n, sr)
    index = 3.2 * np.exp(-t * 4.0)
    x = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t * 2.2)
    return _fade(x * np.minimum(1.0, t / 0.002) * vel * 0.7, sr)


def lead(f, dur, vel, sr, rng):
    """A singing line: harmonics with a little vibrato that arrives after the first moment."""
    n = int((dur + 0.3) * sr); t = _t(n, sr)
    vib = 0.004 * np.minimum(1.0, np.maximum(0.0, t - 0.12) / 0.3) * np.sin(2 * np.pi * 5.2 * t)
    phase = 2 * np.pi * f * np.cumsum(1.0 + vib) / sr
    x = np.zeros(n)
    for h in range(1, 9):
        if f * h >= sr * 0.45:
            break
        x += (0.9 ** h / h * 1.6) * np.sin(h * phase)
    env = np.minimum(1.0, t / 0.02) * np.where(t > dur, np.exp(-(t - dur) * 16.0), 1.0)
    return _fade(x * env * vel * 0.5, sr)


def _noise(n, rng):
    return rng.standard_normal(n)


def _highpass(x, times=1):
    for _ in range(times):
        x = np.diff(x, prepend=0.0)
    return x


def drums(pitch_hz, dur, vel, sr, rng, pitch=36):
    """General MIDI drum numbers: 36 kick, 38 snare, 39 clap, 42 closed hat, 46 open hat, 41 to 50 toms."""
    if pitch == 36:
        n = int(0.5 * sr); t = _t(n, sr)
        f = 45 + 110 * np.exp(-t * 28.0)
        x = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 7.5) + 0.25 * _noise(n, rng) * np.exp(-t * 300.0)
        return _fade(x * vel, sr)
    if pitch in (38, 40):
        n = int(0.32 * sr); t = _t(n, sr)
        x = 0.7 * _highpass(_noise(n, rng)) * np.exp(-t * 20.0) * 0.36 + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 26.0)
        return _fade(x * vel, sr)
    if pitch == 39:
        n = int(0.3 * sr); t = _t(n, sr)
        gate = sum(np.exp(-np.maximum(0.0, t - d) * 90.0) * (t >= d) for d in (0.0, 0.011, 0.023)) * np.exp(-t * 12.0)
        return _fade(_highpass(_noise(n, rng)) * gate * 0.24 * vel, sr)
    if pitch in (42, 44):
        n = int(0.09 * sr); t = _t(n, sr)
        return _fade(_highpass(_noise(n, rng), 2) * np.exp(-t * 60.0) * 0.2 * vel, sr)
    if pitch == 46:
        n = int(0.45 * sr); t = _t(n, sr)
        return _fade(_highpass(_noise(n, rng), 2) * np.exp(-t * 9.0) * 0.15 * vel, sr)
    if 41 <= pitch <= 50:
        n = int(0.45 * sr); t = _t(n, sr)
        base = 70 + (pitch - 41) * 14
        f = base * (1 + 0.8 * np.exp(-t * 18.0))
        return _fade(np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 9.0) * vel, sr)
    n = int(0.1 * sr); t = _t(n, sr)
    return _fade(_highpass(_noise(n, rng)) * np.exp(-t * 40.0) * 0.2 * vel, sr)


INSTRUMENTS = {"keys": keys, "pluck": pluck, "pad": pad, "bass": bass, "bell": bell, "lead": lead, "drums": drums}

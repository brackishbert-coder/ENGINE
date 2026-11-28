# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Bring sound to the encoder's rate, find where it hits, and stretch a director's timeline to match."""
from __future__ import annotations
import copy
import numpy as np

RATE = 48000


def to_48k(samples: np.ndarray, rate: int) -> np.ndarray:
    """(frames, channels) at any rate -> (2, n) at 48000, band-limited by spectrum resizing. Mono is doubled."""
    x = np.asarray(samples, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    n = x.shape[0]
    if n == 0:
        raise ValueError("The audio is empty.")
    if rate != RATE:
        m = int(round(n * RATE / rate))
        out = np.empty((m, 2))
        for c in range(2):
            spec = np.fft.rfft(x[:, c])
            k = m // 2 + 1
            new = np.zeros(k, dtype=complex)
            take = min(len(spec), k)
            new[:take] = spec[:take]
            out[:, c] = np.fft.irfft(new, m) * (m / n)
        x = out
    return np.clip(x.T, -1.0, 1.0)


def find_beats(pcm: np.ndarray, min_gap_ms: int = 180):
    """Return (beat times in ms, loudness every 10 ms). A beat is a sharp local rise in loudness."""
    hop = RATE // 100
    n = pcm.shape[1] // hop
    if n < 3:
        return [], np.zeros(max(n, 1))
    lev = np.sqrt((pcm[:, :n * hop].reshape(2, n, hop) ** 2).mean(axis=(0, 2)))
    flux = np.maximum(0.0, np.diff(lev, prepend=lev[0]))
    pos = flux[flux > 0]
    if not len(pos):
        return [], lev
    thr = np.sort(pos)[max(0, int(len(pos) * 0.82) - 1)]
    gap = max(1, min_gap_ms // 10)
    beats = []
    for i in range(1, n - 1):
        if flux[i] >= thr and flux[i] > flux[i - 1] and flux[i] >= flux[i + 1]:
            if beats and i - beats[-1] < gap:
                if flux[i] > flux[beats[-1]]:
                    beats[-1] = i
            else:
                beats.append(i)
    return [b * 10 for b in beats], lev


def retime(director, target_ms: int, beats=(), snap_ms: int = 70):
    """Return a copy of the director whose spec durations add up to target_ms.
    Order and content are kept; each boundary moves to a nearby beat when one is within snap_ms."""
    specs = director.specs
    if not specs:
        raise ValueError("The director has an empty timeline.")
    if target_ms < len(specs):
        raise ValueError("The audio is too short for this timeline.")
    original = sum(max(0, int(ms)) for _, ms in specs)
    if original <= 0:
        raise ValueError("The timeline has no duration.")
    b = np.asarray(sorted(beats), dtype=np.int64)
    bounds, total, last = [], 0, 0
    for j, (_, ms) in enumerate(specs[:-1]):
        total += max(0, int(ms))
        base = int(round(target_ms * total / original))
        cand = base
        if len(b):
            near = int(b[np.argmin(np.abs(b - base))])
            if abs(near - base) <= snap_ms:
                cand = near
        cand = max(last + 1, min(target_ms - (len(specs) - j - 1), cand))
        bounds.append(cand)
        last = cand
    bounds.append(target_ms)
    new = copy.copy(director)
    new.specs = [(s, bounds[i] - (bounds[i - 1] if i else 0)) for i, (s, _) in enumerate(specs)]
    return new

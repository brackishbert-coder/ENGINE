# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Find the steady beat, the bars and the sections of a recording. 48000 hertz stereo in (2, n); numbers out."""
from __future__ import annotations
import numpy as np

RATE = 48000
HOP = 480                       # 10 milliseconds
BANDS = ((30, 150), (150, 400), (400, 1000), (1000, 2500), (2500, 6000), (6000, 16000))


def band_frames(pcm, sr=RATE):
    """Energy in six bands every 10 ms (frames x 6), from windowed FFTs."""
    x = pcm.mean(0)
    win = 2048
    n = (len(x) - win) // HOP
    if n < 4:
        return np.zeros((1, len(BANDS)))
    idx = np.arange(win)[None, :] + HOP * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(x[idx] * np.hanning(win), axis=1)) ** 2
    f = np.fft.rfftfreq(win, 1 / sr)
    return np.stack([spec[:, (f >= a) & (f < b)].sum(1) for a, b in BANDS], axis=1)


def onset_strength(frames):
    """A rise in any band counts. Each band is compressed (log) so quiet and loud parts count alike."""
    lg = np.log1p(frames / (np.median(frames, axis=0) + 1e-9))
    rise = np.maximum(0.0, np.diff(lg, axis=0, prepend=lg[:1]))
    o = rise.sum(1)
    return o / (o.std() + 1e-9)


def tempo_from(o, lo=58, hi=180):
    """Beats per minute from the repeat pattern of the onset strength. Prefers a tempo whose double and half also repeat."""
    o = o - o.mean()
    n = len(o)
    size = 1 << int(np.ceil(np.log2(2 * n)))
    ac = np.fft.irfft(np.abs(np.fft.rfft(o, size)) ** 2, size)[:n]
    ac /= ac[0] + 1e-12
    lags = np.arange(int(6000 / hi), int(6000 / lo) + 1)                 # lag in frames of 10 ms
    score = []
    for L in lags:
        s = ac[L]
        if 2 * L < n:
            s += 0.5 * ac[2 * L]
        if L % 2 == 0:
            s += 0.25 * ac[L // 2]
        score.append(s)
    L = int(lags[int(np.argmax(score))])
    return 6000.0 / L, L


def track_beats(o, period, tightness=60.0):
    """Dynamic programming beat tracker: every onset is worth its strength, and each gap between beats is charged for
    straying from the period. Returns beat frame numbers."""
    n = len(o)
    score = o.copy().astype(float)
    back = np.full(n, -1, int)
    lo, hi = int(round(period / 2)), int(round(period * 2))
    taus = np.arange(lo, hi + 1)
    penalty = tightness * np.log(taus / period) ** 2 * 0.02
    for t in range(lo, n):
        a = t - taus
        ok = a >= 0
        cand = score[a[ok]] - penalty[ok]
        k = int(np.argmax(cand))
        if cand[k] > 0:
            score[t] = o[t] + cand[k]
            back[t] = a[ok][k]
    tail = np.arange(max(0, n - int(period * 1.5)), n)
    t = int(tail[np.argmax(score[tail])])
    beats = [t]
    while back[t] >= 0:
        t = int(back[t]); beats.append(t)
    return np.array(beats[::-1])


def bars_from(beats, frames, per_bar=4):
    """Pick which of the beats starts a bar: the one position (out of per_bar) where the lowest band is strongest."""
    low = frames[:, 0] / (frames[:, 0].max() + 1e-9)
    strength = [float(np.mean([low[min(len(low) - 1, b)] for b in beats[k::per_bar]])) for k in range(per_bar)]
    phase = int(np.argmax(strength))
    starts = list(range(phase, len(beats) - per_bar + 1, per_bar))
    return phase, starts, strength


def sections_from(bar_features, k_neighbours=4, min_bars=4, threshold=1.5):
    """Where the music changes: compare the average of the bars before with the average after, at every bar. Peaks above
    `threshold` times the typical change are section boundaries. Returns a list of (first bar, last bar + 1)."""
    n = len(bar_features)
    if n < 2 * min_bars:
        return [(0, n)]
    z = (bar_features - bar_features.mean(0)) / (bar_features.std(0) + 1e-9)
    nov = np.zeros(n)
    for i in range(k_neighbours, n - k_neighbours + 1):
        nov[i] = np.linalg.norm(z[i - k_neighbours:i].mean(0) - z[i:i + k_neighbours].mean(0))
    cut = threshold * np.median(nov[nov > 0]) if (nov > 0).any() else np.inf
    marks = [0]
    for i in range(1, n):
        if nov[i] > cut and nov[i] >= nov[max(0, i - 1)] and nov[i] >= nov[min(n - 1, i + 1)] and i - marks[-1] >= min_bars:
            marks.append(i)
    if n - marks[-1] < min_bars and len(marks) > 1:
        marks.pop()
    return [(a, b) for a, b in zip(marks, marks[1:] + [n])]


def label_sections(bar_features, sections, same=1.6):
    """Letters for sections: the same letter when two sections sound alike (close average colour)."""
    z = (bar_features - bar_features.mean(0)) / (bar_features.std(0) + 1e-9)
    means = [z[a:b].mean(0) for a, b in sections]
    letters, reps = [], []
    for m in means:
        for j, r in enumerate(reps):
            if np.linalg.norm(m - r) < same:
                letters.append(chr(65 + j)); break
        else:
            reps.append(m); letters.append(chr(65 + len(reps) - 1))
    return letters


def analyse(pcm, per_bar=4, sr=RATE):
    """Everything the planner needs. Positions are in samples."""
    frames = band_frames(pcm, sr)
    o = onset_strength(frames)
    bpm, period = tempo_from(o)
    beats = track_beats(o, period)
    phase, starts, strength = bars_from(beats, frames, per_bar)
    beat_s = (beats * HOP + 1024).astype(int)                       # centre of each analysis window
    bar_edges = [int(beat_s[i]) for i in starts] + ([int(beat_s[starts[-1] + per_bar])] if starts and starts[-1] + per_bar < len(beat_s) else [])
    bars = list(zip(bar_edges[:-1], bar_edges[1:]))
    feats = []
    for a, b in bars:
        fa, fb = a // HOP, max(a // HOP + 1, b // HOP)
        seg = frames[fa:fb]
        feats.append(np.log1p(seg.mean(0)) if len(seg) else np.zeros(len(BANDS)))
    feats = np.array(feats) if feats else np.zeros((0, len(BANDS)))
    secs = sections_from(feats) if len(feats) else []
    letters = label_sections(feats, secs) if secs else []
    rms = [float(np.sqrt(np.mean(pcm[:, a:b] ** 2))) if b > a else 0.0 for a, b in bars]
    return {"bpm": round(float(bpm), 2), "beats": beat_s.tolist(), "bar_phase": phase, "bars": [list(map(int, x)) for x in bars],
            "sections": [{"bars": [int(a), int(b)], "letter": l} for (a, b), l in zip(secs, letters)], "bar_rms": rms,
            "length_samples": int(pcm.shape[1]), "per_bar": per_bar,
            "readouts": {"beats_found": int(len(beats)), "bars": len(bars), "sections": len(secs),
                         "beat_gap_spread_ms": round(float(np.std(np.diff(beat_s)) * 1000 / sr), 1) if len(beat_s) > 2 else 0.0,
                         "downbeat_clarity": round(float(max(strength) / (np.mean(strength) + 1e-9)), 2)}}

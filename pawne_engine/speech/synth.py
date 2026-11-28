# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""A small formant speech synthesiser.

A glottal pulse train (voiced sounds) and noise (breath and friction) are
passed through resonators placed at each sound's formant frequencies.
Everything is computed from the text and the voice settings; the same input
always gives the same samples. Only numpy is required. scipy is used for
speed when it is installed.
"""
from dataclasses import dataclass
import math
import re
import numpy as np

from .phonemes import VOWELS, SONORANTS, FRICATIVES, STOPS, AFFRICATES, text_to_phonemes

try:                                                   # optional, only for speed
    from scipy.signal import lfilter as _lfilter
except ImportError:
    _lfilter = None

SAMPLE_RATE = 22050
# Fixed settings found by measuring against a reference voice (see README, "Speech"): glottal closing time, noise levels,
# and how much the highs of the voice are lifted.
TUNE = {"close": 0.02, "fric": 0.22, "f45": 1.0, "burst": 1.0, "hiss": 0.3, "pre": 0.6, "passes": 1, "ramp": 5, "smooth": 1}
FRAME = 110                                            # 5 ms of samples


@dataclass(frozen=True)
class Voice:
    f0: float = 110.0          # pitch in Hz
    rate: float = 1.0          # speed; 1.0 is normal, 1.5 is faster
    tract: float = 1.0         # vocal tract scale; below 1 is a smaller head, above 1 a larger one
    breath: float = 0.04       # amount of breath noise on voiced sounds
    jitter: float = 0.008      # small random pitch wobble
    seed: int = 1
    pause: float = 1.0         # length of pauses at commas and sentence ends; 0 removes them, 2 doubles them
    intonation: float = 1.0    # depth of the pitch fall and the question rise; 0 is flat, 2 is lively
    volume: float = 0.7        # loudest sample, 0 to 1
    whisper: float = 0.0       # 0 normal voice, 1 all breath with no pitch


def _res_coeffs(f, bw, sr):
    r = math.exp(-math.pi * bw / sr); th = 2 * math.pi * f / sr
    b = 2 * r * math.cos(th); c = -r * r
    return 1.0 - b - c, b, c


def _filter(x, f, bw, state, sr):
    """One resonator over a block, carrying its two memory values between blocks."""
    a, b, c = _res_coeffs(f, bw, sr)
    if _lfilter is not None:
        y, zf = _lfilter([a], [1.0, -b, -c], x, zi=state)
        return y, zf
    y = np.empty_like(x); y1, y2 = state[0] * -1.0, 0.0
    # state layout for the fallback: previous two outputs
    y1, y2 = state
    for k in range(len(x)):
        v = a * x[k] + b * y1 + c * y2
        y[k] = v; y2 = y1; y1 = v
    return y, (y1, y2)


def _zero_state():
    return np.zeros(2) if _lfilter is not None else (0.0, 0.0)


def _segments(tokens, voice):
    """Turn tokens into timed segments with targets. Each segment is a dict."""
    segs = []
    k = 1.0 / voice.rate
    def add(**kw): segs.append(kw)
    stress_next = True
    for ti, t in enumerate(tokens):
        nxt = tokens[ti + 1] if ti + 1 < len(tokens) else "."
        stretch = 1.3 if nxt in (",", ".", "?", "!") else 1.1 if nxt == "|" else 1.0     # the last sound of a word or phrase is drawn out
        if t == "|": add(kind="pause", ms=30 * k); stress_next = True; continue
        if t == ",": add(kind="pause", ms=170 * voice.pause); stress_next = True; continue
        if t in ".?!": add(kind="pause", ms=300 * voice.pause, end=t); stress_next = True; continue
        if t in VOWELS:
            tg = VOWELS[t]
            add(kind="vowel", ms=(130 if len(tg) == 1 else 200) * k * stretch * (1.15 if stress_next else 1.0), targets=tg, stress=stress_next, vol=1.0); stress_next = False
        elif t in SONORANTS:
            f, v = SONORANTS[t]; add(kind="sonorant", ms=85 * k * stretch, targets=[f], vol=v, nasal=t in ("M", "N", "NG"))
        elif t in FRICATIVES:
            vd, fc, bw, lv = FRICATIVES[t]
            if t == "HH": add(kind="aspirate", ms=70 * k)
            else: add(kind="fric", ms=95 * k, voiced=vd, fc=fc, bw=bw, level=lv)
        elif t in STOPS:
            vd, fc, locus = STOPS[t]; add(kind="stop", voiced=vd, fc=fc, locus=locus, ms=(55 + 12 + (0 if vd else 28)) * k)
        elif t in AFFRICATES:
            a, b = AFFRICATES[t]
            vd, fc, locus = STOPS[a]; add(kind="stop", voiced=vd, fc=fc, locus=locus, ms=40 * k)
            vd2, fc2, bw2, lv2 = FRICATIVES[b]; add(kind="fric", ms=80 * k, voiced=vd2, fc=fc2, bw=bw2, level=lv2)
    return segs


_MARK = re.compile(r"\{pause\s+(\d{1,5})\}")


def say(text, voice=Voice(), sr=SAMPLE_RATE):
    """Speak text. Returns (samples as float32 in [-1, 1], sample rate).

    Write {pause 400} anywhere in the text for a silence of that many milliseconds.
    """
    parts = _MARK.split(text)
    if len(parts) == 1:
        return say_phonemes(text_to_phonemes(text), voice, sr)
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            out.append(np.zeros(int(sr * int(part) / 1000), np.float32))
        elif part.strip():
            out.append(say_phonemes(text_to_phonemes(part), voice, sr)[0])
    return (np.concatenate(out) if out else np.zeros(int(0.1 * sr), np.float32)), sr


def say_phonemes(tokens, voice=Voice(), sr=SAMPLE_RATE):
    """Speak a list of phoneme tokens (see phonemes.text_to_phonemes)."""
    FRAME = int(round(sr * 0.005))                     # five milliseconds of samples at any rate
    segs = _segments(tokens, voice)
    if not segs:
        return np.zeros(int(0.1 * sr), np.float32), sr
    frames = []                       # per frame: F1 F2 F3 av ah af fc fbw f0mul
    centers = []                      # (frame index, F1, F2, F3) formant anchors
    n_words = 0
    def push(count, f, av, ah, af, fc, fbw, pm):
        for _ in range(max(1, count)): frames.append([f[0], f[1], f[2], av, ah, af, fc, fbw, pm])
    last_f = (500.0, 1500.0, 2500.0)
    for s in segs:
        nfr = max(1, int(round(s["ms"] / 5.0)))
        kind = s["kind"]
        if kind == "pause": push(nfr, last_f, 0, 0, 0, 0, 1, 1.0); continue
        if kind == "vowel":
            tg = s["targets"]; start = len(frames)
            for j in range(nfr):
                u = j / max(1, nfr - 1)
                if len(tg) == 1: f = tg[0]
                else: f = tuple(tg[0][q] + (tg[1][q] - tg[0][q]) * min(1.0, u * 1.3) for q in range(3))
                env = min(1.0, (j + 1) / 3.0) * min(1.0, (nfr - j) / 3.0)
                frames.append([f[0], f[1], f[2], 1.0 * env, voice.breath, 0, 0, 1, 1.0 + (0.08 if s["stress"] else 0.0) - 0.05 * u])
                if len(tg) == 2 or 0.3 <= u <= 0.7:        # only the middle is held on target; the edges glide to the neighbours
                    centers.append((len(frames) - 1, f))
            last_f = frames[-1][:3]
        elif kind == "sonorant":
            f = s["targets"][0]
            for j in range(nfr):
                env = min(1.0, (j + 1) / 3.0) * min(1.0, (nfr - j) / 3.0)
                frames.append([f[0], f[1], f[2], s["vol"] * env, voice.breath, 0, 0, 1, 0.98])
                if 0.3 <= j / max(1, nfr - 1) <= 0.7:
                    centers.append((len(frames) - 1, f))
            last_f = f
        elif kind == "fric":
            ramp = float(TUNE.get("ramp", 3))
            for j in range(nfr):
                env = min(1.0, (j + 1) / ramp) * min(1.0, (nfr - j) / ramp)
                frames.append([last_f[0], last_f[1], last_f[2], (0.35 if s["voiced"] else 0.0) * env, 0.0, s["level"] * env, s["fc"], s["bw"], 0.98])
        elif kind == "aspirate":
            for j in range(nfr):
                env = min(1.0, (j + 1) / 3.0) * min(1.0, (nfr - j) / 3.0)
                frames.append([last_f[0], last_f[1], last_f[2], 0.0, 0.35 * env, 0.0, 0, 1, 1.0])
        elif kind == "stop":
            closure = max(1, int(round(55 / 5.0 / voice.rate))) if s["ms"] > 40 else 2
            burst = 2; asp = max(0, nfr - closure - burst)
            for j in range(closure):
                frames.append([250.0, s["locus"], 2500.0, 0.12 if s["voiced"] else 0.0, 0.0, 0.0, 0, 1, 0.97])
                centers.append((len(frames) - 1, (250.0, s["locus"], 2500.0)))
            for j in range(burst):                         # a short puff of noise at the place of closure
                frames.append([300.0, s["locus"], 2500.0, 0.2 if s["voiced"] else 0.0, 0.0,
                               TUNE["burst"] * (0.04 if s["voiced"] else 0.08), s["fc"], max(600, 0.6 * s["fc"]), 1.0])
            for j in range(asp):
                frames.append([last_f[0], last_f[1], last_f[2], 0.0, 0.3, 0.0, 0, 1, 1.0])
    fr = np.array(frames, float)
    nf = len(fr)
    # formants glide between anchors (vowels, sonorants, stop closures)
    if centers:
        idx = np.array([c[0] for c in centers]); F = np.array([c[1] for c in centers], float)
        for q in range(3): fr[:, q] = np.interp(np.arange(nf), idx, F[:, q])
    fr[:, :3] *= voice.tract
    # pitch contour: gentle fall over the utterance, a rise at a question mark
    rng = np.random.default_rng(voice.seed)
    f0 = voice.f0 * fr[:, 8] * (1.0 - 0.12 * voice.intonation * np.arange(nf) / max(1, nf))
    if tokens and tokens[-1] == "?":
        tail = min(nf, 50); f0[-tail:] *= np.linspace(1.0, 1.0 + 0.3 * voice.intonation, tail)
    f0 *= 1.0 + voice.jitter * rng.standard_normal(nf)
    total = nf * FRAME
    f0s = np.repeat(f0, FRAME)
    phase = np.cumsum(f0s / sr)
    x = phase % 1.0
    # glottal flow: a slow opening then a quick closing. The quick closing is what gives voiced sound its high pitches.
    g = np.where(x < 0.6, 0.5 * (1 - np.cos(np.pi * x / 0.6)), np.where(x < 0.6 + TUNE["close"], np.cos(np.pi / 2 * (x - 0.6) / TUNE["close"]), 0.0))
    src = np.diff(g, prepend=0.0)
    for _ in range(int(TUNE.get("passes", 1))):
        if TUNE["pre"]:
            src = src - TUNE["pre"] * np.concatenate(([0.0], src[:-1]))      # lift the highs of the voice
    src = src / max(1e-9, float(np.abs(src).max())) * 0.45           # flow derivative, a fixed loudness
    noise = rng.standard_normal(total)
    hiss = np.diff(noise, prepend=0.0) * TUNE["hiss"]                  # noise tilted toward the highs, for s, sh, f and bursts
    if TUNE.get("smooth", 1):                      # loudness tracks glide between frame centres instead of stepping every 5 ms
        centres = (np.arange(nf) + 0.5) * FRAME; at = np.arange(total)
        av, ah, af = (np.interp(at, centres, fr[:, c]) for c in (3, 4, 5))
    else:
        av = np.repeat(fr[:, 3], FRAME); ah = np.repeat(fr[:, 4], FRAME); af = np.repeat(fr[:, 5], FRAME)
    w = min(1.0, max(0.0, voice.whisper))
    excite = src * av * (1.0 - w) + noise * (ah * 0.35 + av * w * 0.35)
    out = np.zeros(total)
    s1, s2, s3, s4, s5, sf = (_zero_state() for _ in range(6))
    for k in range(nf):
        a, b = k * FRAME, (k + 1) * FRAME
        f1, f2, f3 = fr[k, 0], fr[k, 1], fr[k, 2]
        y, s1 = _filter(excite[a:b], f1, 60 + 0.05 * f1, s1, sr)
        y, s2 = _filter(y, f2, 90 + 0.04 * f2, s2, sr)
        y, s3 = _filter(y, f3, 150, s3, sr)
        if TUNE["f45"]:
            y, s4 = _filter(y, 3300.0 * voice.tract, 250, s4, sr)
            y, s5 = _filter(y, 3750.0 * voice.tract, 200, s5, sr)
        if af[a:b].max() > 0 and fr[k, 6] > 0:
            z, sf = _filter(hiss[a:b] * af[a:b], fr[k, 6], min(fr[k, 7], 0.5 * fr[k, 6]), sf, sr)
            y = y + z * TUNE["fric"]
        out[a:b] = y
    # level by the body of the sound, not by its single loudest sample, then round off any rare peak
    ref = float(np.percentile(np.abs(out), 99.5))
    vol = min(1.0, max(0.0, voice.volume))
    if ref > 0:
        out = np.tanh(out / ref * 0.9)
        out = out / max(1e-9, float(np.abs(out).max())) * vol
    # short fades so there are no clicks at the ends
    fade = min(len(out) // 2, int(0.005 * sr)); out[:fade] *= np.linspace(0, 1, fade); out[-fade:] *= np.linspace(1, 0, fade)
    return out.astype(np.float32), sr

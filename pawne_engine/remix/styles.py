# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Electronic styles for the remixer. A style lays synthesized drums on the recording's own bar grid and treats the recording itself
(ducking under the kick, a wobbling filter, a darker or brighter tone). Everything is a plain table below, so a style can be read,
edited or added to without touching code. Only numpy is used.

A pattern has sixteen steps per bar; a number is how hard that step is hit (0 means silent)."""
from __future__ import annotations
import numpy as np

RATE = 48000
_ = 0.0
STYLES = {
    "heavy-beats": {"about": "huge kicks, backbeat snare, driving eighth hats, the song ducked under every kick",
        "kick": [1, _, _, _, 1, _, _, .4, 1, _, _, _, 1, _, .5, _], "snare": [_, _, _, _, 1, _, _, _, _, _, _, _, 1, _, _, .4],
        "hat": [.5, _, .5, _, .5, _, .5, _, .5, _, .5, _, .5, _, .5, .3], "clap": [], "duck": 0.55, "kick_len": 0.32, "kick_low": 42, "drive": 1.0, "tone": 0.0},
    "house": {"about": "four on the floor, off-beat open hats, clap on two and four, a steady pump",
        "kick": [1, _, _, _, 1, _, _, _, 1, _, _, _, 1, _, _, _], "snare": [], "hat": [_, _, .7, _, _, _, .7, _, _, _, .7, _, _, _, .7, _],
        "clap": [_, _, _, _, .8, _, _, _, _, _, _, _, .8, _, _, _], "duck": 0.5, "kick_len": 0.22, "kick_low": 52, "drive": 0.8, "tone": 0.1},
    "techno": {"about": "hard relentless kick, rolling sixteenth hats, no melody-friendly softness",
        "kick": [1, _, _, _, 1, _, _, _, 1, _, _, _, 1, _, _, _], "snare": [], "hat": [.3, .5, .3, .5, .3, .5, .3, .5, .3, .5, .3, .5, .3, .5, .3, .7],
        "clap": [_, _, _, _, .5, _, _, _, _, _, _, _, .5, _, _, .3], "duck": 0.4, "kick_len": 0.26, "kick_low": 48, "drive": 1.2, "tone": -0.2},
    "breakbeat": {"about": "syncopated broken kick and snare, shuffled hats",
        "kick": [1, _, _, _, _, _, .8, _, _, .7, _, _, _, _, _, _], "snare": [_, _, _, _, 1, _, _, .3, _, _, .4, _, 1, _, _, .5],
        "hat": [.6, _, .4, .4, .6, _, .4, _, .6, _, .4, .4, .6, _, .4, _], "clap": [], "duck": 0.3, "kick_len": 0.2, "kick_low": 55, "drive": 0.7, "tone": 0.0},
    "drum-and-bass": {"about": "double-time broken drums over the song, bright and fast",
        "kick": [1, _, _, _, _, _, _, _, _, _, 1, _, _, _, _, _], "snare": [_, _, _, _, 1, _, _, _, _, _, _, _, 1, _, _, .5],
        "hat": [.5, .3, .5, .3, .5, .3, .5, .3, .5, .3, .5, .3, .5, .3, .5, .3], "clap": [], "duck": 0.35, "kick_len": 0.16, "kick_low": 60, "drive": 0.9, "tone": 0.25, "double": True},
    "dubstep": {"about": "half-time weight, a huge snare on three, a wobbling filter on the song",
        "kick": [1, _, _, _, _, _, _, _, _, _, .6, _, _, _, _, _], "snare": [_, _, _, _, _, _, _, _, 1, _, _, _, _, _, _, _],
        "hat": [_, _, .4, _, _, _, .4, _, _, _, .4, _, _, _, .4, _], "clap": [], "duck": 0.5, "kick_len": 0.4, "kick_low": 38, "drive": 1.1, "tone": -0.3, "wobble": 2.0},
    "trance": {"about": "four on the floor, rolling off-beat hats, a gated pulse that opens up with the bar",
        "kick": [1, _, _, _, 1, _, _, _, 1, _, _, _, 1, _, _, _], "snare": [], "hat": [_, _, 1, _, _, _, 1, _, _, _, 1, _, _, _, 1, _],
        "clap": [_, _, _, _, .7, _, _, _, _, _, _, _, .7, _, _, _], "duck": 0.65, "kick_len": 0.2, "kick_low": 50, "drive": 0.8, "tone": 0.3, "gate": True},
    "lofi": {"about": "soft dusty kick and snare, lazy swing, the song darkened and gently ducked",
        "kick": [.9, _, _, _, _, _, .5, _, _, _, .8, _, _, _, _, _], "snare": [_, _, _, _, .7, _, _, _, _, _, _, _, .7, _, _, _],
        "hat": [.3, _, .2, _, .3, _, .2, _, .3, _, .2, _, .3, _, .2, .15], "clap": [], "duck": 0.15, "kick_len": 0.18, "kick_low": 58, "drive": 0.35, "tone": -0.6},
    "ambient": {"about": "no drums; the song is softened, darkened and washed in slow echoes",
        "kick": [], "snare": [], "hat": [], "clap": [], "duck": 0.0, "kick_len": 0.2, "kick_low": 50, "drive": 0.0, "tone": -0.7, "wash": True},
}


def list_styles():
    return {k: v["about"] for k, v in STYLES.items()}


def _kick(style, rng):
    n = int(RATE * style["kick_len"]); t = np.arange(n) / RATE
    f = style["kick_low"] + 110 * np.exp(-t * 38)
    ph = 2 * np.pi * np.cumsum(f) / RATE
    return np.sin(ph) * np.exp(-t * (7 / max(style["kick_len"], 0.05)) * 0.35) * (1 + 0.6 * style["drive"] * np.exp(-t * 60))


def _noise(ms, hp, rng, decay):
    n = int(RATE * ms / 1000); x = rng.standard_normal(n)
    for _ in range(hp):
        x = np.diff(x, prepend=0.0)                                       # each difference tilts the noise bright
    x /= (np.abs(x).max() + 1e-9)
    return x * np.exp(-np.arange(n) / RATE * decay)


def _snare(style, rng):
    t = np.arange(int(RATE * 0.22)) / RATE
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28)
    nz = _noise(220, 1, rng, 20)
    return 0.55 * tone + 0.8 * nz


def _box(x, w):
    c = np.cumsum(np.pad(x, ((0, 0), (w, 0))), axis=1)
    return (c[:, w:] - c[:, :-w]) / w


def _tone(pcm, amount):
    """amount below 0 darkens (blend toward a smoothed copy); above 0 brightens (adds the difference signal)."""
    if amount < 0:
        w = int(4 + 28 * -amount)
        return pcm * (1 + amount) + _box(pcm, w)[:, : pcm.shape[1]] * -amount
    if amount > 0:
        hi = np.diff(pcm, axis=1, prepend=0.0)
        return pcm + 0.8 * amount * hi
    return pcm


def apply_style(pcm, bars, style_name, seed=0, intensity=0.5):
    """pcm is (2, n). bars is a list of (start, end) sample positions. Returns a new array the same length."""
    if style_name not in STYLES:
        raise ValueError(f"unknown style {style_name!r}; choose from {', '.join(STYLES)}")
    st = STYLES[style_name]; rng = np.random.default_rng(seed)
    n = pcm.shape[1]
    out = _tone(pcm, st["tone"])
    drums = np.zeros_like(out); duck = np.ones(n)
    kick, snare = _kick(st, rng), _snare(st, rng)
    clap = _noise(140, 1, rng, 26) * 0.8
    hat = _noise(60, 2, rng, 70) * 0.35
    ohat = _noise(180, 2, rng, 18) * 0.35
    lay = lambda arr, pos, g, pan=0.0: _lay(drums, arr, pos, g, pan)
    dl = int(RATE * 0.12); env = 1 - (1 - st["duck"] * (0.4 + 1.2 * intensity)) * np.exp(-np.arange(dl) / dl * 4)
    edges = list(bars) or [(0, n)]
    for bi, (a, b) in enumerate(edges):
        step = (b - a) / 16.0
        passes = 2 if st.get("double") else 1
        span = (b - a) / passes
        for p in range(passes):
            for s in range(16):
                pos = int(a + p * span + s * span / 16.0)
                v = lambda row: row[s] if row else 0.0
                if v(st["kick"]):
                    lay(kick, pos, v(st["kick"]) * 0.9)
                    e = min(len(env), n - pos)
                    if e > 0: duck[pos:pos + e] = np.minimum(duck[pos:pos + e], env[:e])
                if v(st["snare"]): lay(snare, pos, v(st["snare"]) * 0.7, 0.1)
                if v(st["clap"]): lay(clap, pos, v(st["clap"]) * 0.6, -0.1)
                if v(st["hat"]):
                    big = style_name in ("house", "trance") and s % 4 == 2
                    lay(ohat if big else hat, pos, v(st["hat"]) * (0.9 if rng.random() > 0.15 else 0.6), 0.2 * (1 if s % 2 else -1))
        if st.get("gate"):                                                   # sixteen small gates per bar that open wider as the bar count rises
            m = min(b, n) - a
            g = np.ones(m); sixteenth = m / 16.0; open_frac = 0.45 + 0.4 * (bi % 4) / 3.0
            for q in range(16):
                g[int(q * sixteenth + open_frac * sixteenth):int((q + 1) * sixteenth)] = 0.55
            out[:, a:a + m] *= g
    if st.get("wobble"):
        beat = (edges[0][1] - edges[0][0]) / 4.0 if edges else RATE / 2
        lfo = 0.5 + 0.5 * np.sin(2 * np.pi * np.arange(n) / (beat / st["wobble"]))
        dark = _box(out, 90)[:, :n]
        out = out * lfo + dark * (1 - lfo)
    if st.get("wash"):
        wet = np.zeros_like(out)
        for d, g in ((0.37, 0.5), (0.61, 0.35), (0.93, 0.25), (1.31, 0.18)):
            k = int(RATE * d)
            if k < n: wet[:, k:] += out[:, : n - k] * g
        out = out * 0.8 + _box(wet, 12)[:, :n]
    mixed = out * duck + drums * (0.6 + 0.8 * intensity)
    peak = float(np.abs(mixed).max())
    return mixed * (0.92 / peak) if peak > 0.92 else mixed


def _lay(buf, arr, pos, gain, pan):
    if pos >= buf.shape[1]: return
    m = min(len(arr), buf.shape[1] - pos)
    buf[0, pos:pos + m] += arr[:m] * gain * (1 - max(0.0, pan))
    buf[1, pos:pos + m] += arr[:m] * gain * (1 + min(0.0, pan))

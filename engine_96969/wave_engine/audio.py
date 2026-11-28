"""The sound: the same simulation, heard.

Every control signal comes from the simulation; nothing is placed by hand.

  voices    one sung voice per dimension d. Pitch = chord root of the current
            release cycle * ratios[d], with vibrato from that dimension's own
            phase phi_d. Loudness = P_d^2, the share of dimension d that the
            current view puts on the screen, so a dimension fades in as the
            view turns toward it. Vowel = Q_d^2 / (P_d^2 + Q_d^2): a dimension
            that sits in the depth strand sings 'ah', one on the screen sings
            'oo'. Each voice is 12 harmonics weighted by three vowel formants.
  strikes   a plucked note per wall strike at the strike's time. Pitch from
            where on the string the crest hit (a pentatonic step per eighth of
            the string); a two-tooth hit adds the octave; a hit that did not
            charge the ratchet is quieter. Pan follows the hit's position.
  The Rest  every silence gate is set to exactly zero, after mixing and after
            the final level change, so it is digital silence in the WAV.
  release   a glide at each release: glide_hz up an octave and back to
            1.5 times, under a soft low thump.
  intro     the voices of the first simulated step fade in while the pen draws.
  credits   the voices of the last step fade out under the credits card.
"""
import math
import wave

import numpy as np

VOWELS = {  # formant centre (Hz), bandwidth (Hz), gain
    "oo": [(300, 90, 1.0), (870, 110, 0.35), (2240, 170, 0.12)],
    "ah": [(730, 110, 1.0), (1090, 120, 0.6), (2440, 170, 0.2)],
}
PENTA = [1.0, 9 / 8, 5 / 4, 3 / 2, 5 / 3, 2.0, 9 / 4, 5 / 2]


def formant_gain(freq, mix):
    g = 0.0
    for name, wgt in (("oo", 1 - mix), ("ah", mix)):
        for fc, bw, a in VOWELS[name]:
            g = g + wgt * a * np.exp(-((freq - fc) / bw) ** 2)
    return g + 0.04


def synth(cfg, sim, timeline):
    sr = cfg.sample_rate
    total = int(round(timeline["total_ms"] * sr / 1000))
    t_audio = np.arange(total) / sr
    off = timeline["intro_ms"] / 1000.0
    piece_end = off + timeline["piece_ms"] / 1000.0
    ts = np.clip(t_audio - off, 0, cfg.seconds - 1.0 / cfg.sim_hz)

    c = sim["ctrl"]
    D = cfg.dims
    mix = np.zeros((total, 2))

    # ---- envelope for intro and credits ---------------------------------
    env = np.ones(total)
    intro = t_audio < off
    env[intro] = (t_audio[intro] / off) ** 2
    tail = t_audio >= piece_end
    tail_len = timeline["credits_ms"] / 1000.0
    env[tail] = np.clip(1 - (t_audio[tail] - piece_end) / tail_len, 0, 1) ** 1.5

    # ---- chord root per release cycle, with a short glide ---------------
    roots = np.array(cfg.roots_hz)
    cyc = np.interp(ts, c["t"], c["cycle"].astype(float))
    root = roots[np.floor(cyc).astype(int) % len(roots)]
    k = max(1, int(0.06 * sr))
    root = np.convolve(np.pad(root, (k, k), mode="edge"), np.ones(k) / k, mode="same")[k:-k]

    # ---- voices -----------------------------------------------------------
    for d in range(D):
        P2 = np.interp(ts, c["t"], c["P"][:, d] ** 2)
        Q2 = np.interp(ts, c["t"], c["Q"][:, d] ** 2)
        ph = np.interp(ts, c["t"], c["phi"][:, d])
        vowel = Q2 / (P2 + Q2 + 1e-9)
        f0 = root * cfg.ratios[d] * (1 + 0.007 * np.sin(ph))
        phase = 2 * np.pi * np.cumsum(f0) / sr
        v = np.zeros(total)
        for h in range(1, 13):
            fh = f0 * h
            v += formant_gain(fh, vowel) * np.sin(h * phase) / (h ** 0.5) * (fh < sr / 2 - 500)
        v *= P2 * env
        pan = -0.7 + 1.4 * d / max(1, D - 1)
        mix[:, 0] += v * (1 - pan) * 0.5
        mix[:, 1] += v * (1 + pan) * 0.5
    mix *= cfg.voice_level / max(1e-9, np.abs(mix).max())

    # ---- strikes ------------------------------------------------------------
    def place(sig, at, pan):
        i = int(round(at * sr))
        n = min(len(sig), total - i)
        if n > 0 and i >= 0:
            mix[i:i + n, 0] += sig[:n] * (1 - pan) * 0.5
            mix[i:i + n, 1] += sig[:n] * (1 + pan) * 0.5

    pl = np.arange(int(0.6 * sr)) / sr
    for s in sim["strikes"]:
        r = cfg.roots_hz[0]
        f = 2 * r * PENTA[min(7, int(s["x"] * 8))]
        sig = np.sin(2 * np.pi * f * pl) * np.exp(-pl * 7) + 0.3 * np.sin(4 * np.pi * f * pl) * np.exp(-pl * 14)
        if s["teeth"] == 2:
            sig += 0.6 * np.sin(4 * np.pi * f * pl + 0.3) * np.exp(-pl * 5)
        sig *= (1.0 if s["charging"] else 0.4) * cfg.strike_level
        sig[: int(0.002 * sr)] *= np.linspace(0, 1, int(0.002 * sr))
        place(sig, off + s["t"], -0.8 + 1.6 * s["x"])

    # ---- glide at each release -------------------------------------
    wl = np.arange(int(1.8 * sr)) / sr
    for dr in sim["drops"]:
        f = cfg.glide_hz * np.where(wl < 0.6, 2 ** (wl / 0.6), 2 ** (1 - 0.415 * (wl - 0.6) / 1.2))
        ph = 2 * np.pi * np.cumsum(f) / sr
        body = np.sin(ph + 1.1 * np.sin(2 * ph)) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)
        shape = np.minimum(wl / 0.08, 1) * np.exp(-wl * 1.3)
        thump = np.sin(2 * np.pi * 48 * wl * np.exp(-wl * 3)) * np.exp(-wl * 9)
        place((body * shape * 0.55 + thump * 0.6) * cfg.glide_level, off + dr["t"], 0.0)

    # ---- level, then The Rest: exact zeros ---------------------------------
    mix *= 0.89 / max(1e-9, np.abs(mix).max())
    fade = int(0.01 * sr)
    for g in sim["gates"]:
        a = int(round((off + g["start"]) * sr))
        b = int(round((off + g["end"]) * sr))
        a0 = max(0, a - fade)
        mix[a0:a] *= np.linspace(1, 0, a - a0)[:, None]
        mix[a:b] = 0.0
    return mix


def write_wav(path, mix, sr):
    pcm = np.round(np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return pcm

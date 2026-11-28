# HIGH-LEVEL, OUT-OF-SYSTEM WORK
from __future__ import annotations
import numpy as np

RATE = 48000
SPEED_OF_SOUND = 343.0
BLOCK = 480                            # the listener's place is re-read every 10 milliseconds
NEAR = 1.0                             # closer than a metre is not louder


def _crosses(p, q, wall):
    """Does the line from p to q cross the wall segment? Returns the wall's stopping amount or 0."""
    x1, y1, x2, y2, ab = wall
    d1 = (q[0] - p[0], q[1] - p[1]); d2 = (x2 - x1, y2 - y1)
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12:
        return 0.0
    t = ((x1 - p[0]) * d2[1] - (y1 - p[1]) * d2[0]) / den
    u = ((x1 - p[0]) * d1[1] - (y1 - p[1]) * d1[0]) / den
    return ab if 0 <= t <= 1 and 0 <= u <= 1 else 0.0


def _wall_loss(walls, P, L):
    """Fraction of sound that gets past all walls between each source point P (2, k) and listener points L (2, k)."""
    k = P.shape[1]
    out = np.ones(k)
    for i in range(k):
        for w in walls:
            a = _crosses((P[0, i], P[1, i]), (L[0, i], L[1, i]), w)
            if a:
                out[i] *= (1.0 - a)
    return out


def _soft(x, width=24):
    """A fixed dull copy of the sound (a moving average): what is left of a sound after distance or a wall."""
    pad = np.concatenate([np.zeros((x.shape[0], width - 1)), x], axis=1)
    c = np.cumsum(np.concatenate([np.zeros((x.shape[0], 1)), pad], axis=1), axis=1)
    return (c[:, width:] - c[:, :-width]) / width


def hear(world, listener_path, seconds=None, air=0.004, sr=RATE):
    """What a listener hears. `listener_path(t)` gives (2, len) positions for time array t. Returns stereo (2, n) and a
    readout dict (levels per source, closest approach)."""
    total = seconds if seconds is not None else max(len(s.audio if s.audio.ndim == 1 else s.audio[0]) for s in world.sources) / sr
    n = int(total * sr)
    out = np.zeros((2, n))
    tb = (np.arange(0, n, BLOCK) + BLOCK / 2) / sr
    nb = len(tb)
    L = listener_path(tb)
    ahead = np.gradient(L, axis=1)
    ahead_len = np.linalg.norm(ahead, axis=0)
    face = np.where(ahead_len > 1e-9, ahead / np.maximum(ahead_len, 1e-9), np.array([[1.0], [0.0]]))
    for k in range(1, nb):                                                       # a standing listener keeps the way they faced
        if ahead_len[k] <= 1e-9:
            face[:, k] = face[:, k - 1]
    readout = {}
    for src in world.sources:
        a = src.audio if src.audio.ndim == 2 else np.stack([src.audio, src.audio])
        mono = a.mean(0)
        P = world.position_of(src.mover, tb) if src.mover else np.array(world.point(src.at))[:, None].repeat(nb, 1)
        d = np.linalg.norm(P - L, axis=0)
        gain = src.gain / np.maximum(d, NEAR)
        gain = gain * _wall_loss(world.walls, P, L)
        dull = 1.0 - np.exp(-air * d)                                              # how much of the high notes is gone
        dull = np.clip(dull + (1.0 - _wall_loss(world.walls, P, L)) * 0.7, 0, 1)
        delay = d / SPEED_OF_SOUND * sr
        # per sample curves by interpolating the block values
        tt = np.arange(n) / sr
        g = np.interp(tt, tb, gain); dl = np.interp(tt, tb, delay); du = np.interp(tt, tb, dull)
        src_pos = np.arange(n) - dl
        valid = (src_pos >= 0) & (src_pos < len(mono) - 1)
        i0 = np.clip(np.floor(src_pos).astype(int), 0, len(mono) - 2); fr = src_pos - i0
        clear = np.where(valid, mono[i0] * (1 - fr) + mono[i0 + 1] * fr, 0.0)
        soft = _soft(clear[None, :])[0]
        sig = (clear * (1 - du) + soft * du) * g
        rel = P - L
        side = face[0] * rel[1] - face[1] * rel[0]                                  # positive: source is on the left
        pan = np.clip(side / np.maximum(d, 1e-6), -1, 1)
        pan_s = np.interp(tt, tb, pan)
        ang = np.pi / 4 - pan_s * np.pi / 4                                         # equal power: pan +1 is fully left, -1 fully right
        out[0] += sig * np.cos(ang)
        out[1] += sig * np.sin(ang)
        readout[src.name] = {"closest_m": round(float(d.min()), 2), "farthest_m": round(float(d.max()), 2),
                             "loudest": round(float(np.abs(sig).max()), 4)}
    return out, readout


def listen_along(world, route, speed=1.4, seconds=None, loop=False, **kw):
    """The listener walks `route` (place names or points). A convenience over `hear`."""
    path = world.route_of(route, speed, loop)
    return hear(world, path, seconds, **kw)

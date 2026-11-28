# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""Room and echo, from arithmetic. The room is a tail of shaped noise (different for the left and right ear) that the
sound is convolved with by FFT; the echo is a few spaced, fading copies that alternate sides."""
from __future__ import annotations
import numpy as np


def room_response(seconds: float, sr: int, seed: int = 11, brightness_hz: float = 5500.0):
    """Two impulse responses (left, right). Starts with a few sparse early reflections, then a dense tail that fades by 60 dB
    after `seconds`, with the highs dying faster than the lows."""
    n = int(sr * seconds * 1.15)
    rng = np.random.default_rng(seed)
    t = np.arange(n) / sr
    out = []
    for ch in range(2):
        tail = rng.standard_normal(n) * np.exp(-6.9078 * t / max(seconds, 0.05))
        tail[: int(0.012 * sr)] *= np.linspace(0.0, 1.0, int(0.012 * sr))          # no hard start
        for k in range(6):                                                         # early reflections
            i = int(sr * (0.007 + 0.011 * k + 0.003 * ch + 0.002 * rng.random()))
            if i < n:
                tail[i] += (0.9 - 0.12 * k) * (1 if rng.random() < 0.5 else -1)
        spec = np.fft.rfft(tail)
        f = np.fft.rfftfreq(n, 1 / sr)
        spec *= 1.0 / (1.0 + (f / brightness_hz) ** 2)
        ir = np.fft.irfft(spec, n)
        out.append(ir / (np.sqrt(np.sum(ir ** 2)) + 1e-12))
    return out


def convolve(x, ir):
    n = len(x) + len(ir) - 1
    size = 1 << int(np.ceil(np.log2(n)))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:n]
    return y


def reverb(send, sr, seconds, seed=11):
    """send is (2, n); returns (2, n + tail). The two ears get different rooms, so the sound is wide."""
    left_ir, right_ir = room_response(seconds, sr, seed)
    mono = send.mean(0)
    return np.stack([convolve(mono, left_ir), convolve(mono, right_ir)])


def echo(send, sr, delay_s, taps=5, feedback=0.5):
    """Spaced copies, each quieter, alternating sides (ping-pong). Returns (2, n + taps * delay)."""
    d = int(round(delay_s * sr))
    out = np.zeros((2, send.shape[1] + taps * d))
    mono = send.mean(0)
    for k in range(1, taps + 1):
        g = feedback ** k
        side = k % 2
        out[side, k * d:k * d + len(mono)] += mono * g
        out[1 - side, k * d:k * d + len(mono)] += mono * g * 0.35
    return out

"""Deterministic audio/video proof: 3.2s exactly, 32 RGB frames + 150 AAC frames.
All encoding and MP4 serialization is project-owned pure Python.
"""
from __future__ import annotations
import math
from pathlib import Path
from av_engine import AVSpec, encode_av

FPS = 10
WIDTH = 128
HEIGHT = 80
DURATION = 3.2
RATE = 48000


def drawing(index: int) -> bytes:
    out = bytearray(WIDTH * HEIGHT * 3)
    cx = 18 + index * 3
    cy = 39 + round(8 * math.sin(index * 0.3))
    for y in range(HEIGHT):
        for x in range(WIDTH):
            r2 = (x-cx)**2 + (y-cy)**2
            if 95 < r2 < 230:
                color = (255, 210, 50)
            elif (x//12 + y//12 + index//3)%2:
                color = (25, 42, 95)
            else:
                color = (68, 133, 183)
            p = 3 * (y * WIDTH+x)
            out[p:p+3] = bytes(color)
    return bytes(out)


def audio():
    out = [[], []]
    for j in range(int(DURATION * RATE)):
        t = j / RATE
        beat = (t * 2.5) % 1.0
        kick = 0.13 * math.exp(-30*beat)*math.sin(2*math.pi*95*t)
        out[0].append(0.13*math.sin(2*math.pi*220*t)+kick)
        out[1].append(0.13*math.sin(2*math.pi*330*t)+kick)
    return out


def main():
    output=Path(__file__).with_name('pawne_step04_synchronized_av.mp4')
    result=encode_av(output, AVSpec(WIDTH, HEIGHT, FPS, channels=2, max_sfb=12),
                     [drawing(i) for i in range(int(FPS*DURATION))], audio())
    print(result)

if __name__ == '__main__':
    main()

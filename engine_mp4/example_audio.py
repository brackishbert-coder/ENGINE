"""Optional example PCM provider. No audio asset required."""
import math

def make_pcm(sample_count: int):
    return [[0.11 * math.sin(2 * math.pi * hz * i / 48000) for i in range(sample_count)]
            for hz in (220, 330)]
